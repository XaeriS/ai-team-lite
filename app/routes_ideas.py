"""Buttons of the Ideas page (REQ-31): feedback, add, status, review, Act on it, relink, import, and "Send to Ideas"
from Fred's ideas cards (REQ-30).

Each function handles its own paths for the local web server (app/server.py) and returns NO_ROUTE for any other
path (L46). `self` is the request handler, `app` the running App."""
from __future__ import annotations

from . import features, features_act, ideas, projects, prompts_ideas, settings, updates, voice
from .server_common import NO_ROUTE

# Only the author changes the ideas list: the refusal each of these paths gives to anyone else
_OWNER_ONLY = {
    "/api/features/add": "Only the author can add ideas. Use \"Send feedback\" to suggest one.",
    "/api/features/status": "Only the author can change a request's status.",
    "/api/features/review": "Only the author can review ideas.",
    "/api/features/act": "Only the author can act on ideas.",
    "/api/features/relink": "Only the author can change an idea.",
    "/api/ideas/to-inbox": "Only the author can add ideas. Use \"Send feedback\" to suggest one.",
}

# outcome: what the app did (not what Fred will do), shown on the Ideas row after "Done:"
ACT_CHANGE = "Sent to Fred in {name} to open a change request"
ACT_REQUIREMENTS = "Sent to Fred in {name} to add to the requirements (or park it)"
ACT_NEW = "New project {name} created"


def _act_prepare(item: dict, slug: str | None, made: list) -> tuple[str, str, str]:
    """Act on it, inside features_act.act's lock: (slug, message, outcome) for the project that gets the work. slug
    None: a new app (target "new", the project is made here and noted in `made`), or AI Team Lite when its own project
    is not among the projects. ValueError (nothing made, the idea unchanged) when setup is not finished for a new app,
    or when AI Team Lite's own folder is not one of the projects."""
    if slug is not None:   # REQ-31: a change request only once the plan is approved, else the requirements talk
        proj = projects.load(slug) or {}
        name = proj.get("name") or slug
        if proj.get("plan_approved"):
            return slug, prompts_ideas.act_change_request(item), ACT_CHANGE.format(name=name)
        return slug, prompts_ideas.act_requirements(item), ACT_REQUIREMENTS.format(name=name)
    if item.get("target") != features.NEW_TARGET:   # an idea for AI Team Lite itself: never an empty project for it
        raise ValueError("AI Team Lite's own folder is not one of your projects. Add it with New project > Continue "
                         "an existing folder, then act on this idea again.")
    if not settings.load()["setup_complete"]:   # REQ-1: the same check as the New project button
        raise ValueError("Finish setup first (sign in to Claude, then the setup chat with Fred), then act on this "
                         "idea again.")
    p = projects.create(item["title"])   # the same step as the New project button, named from the idea
    made.append(p["slug"])
    return p["slug"], prompts_ideas.act_new_project(item), ACT_NEW.format(name=p.get("name") or p["slug"])


def _act(self, app, item_id: str):
    """POST /api/features/act: a new project, or a change request on the linked project (REQ-31)."""
    made: list[str] = []

    def send(slug: str, text: str) -> str:   # F-19: the idea counts as acted once the message really starts
        app.engine.watch_start(slug, text, lambda: features_act.mark_started(item_id, text))
        return app.engine.send_message(slug, text, hidden=True)
    try:
        it, slug = features_act.act(item_id, lambda item, slug: _act_prepare(item, slug, made), send,
                                    held=app.engine.holds)
    except Exception as e:
        for s in made:   # the idea was not acted on: no empty project is left behind
            try:
                projects.delete(s, "all")
            except (OSError, ValueError):
                pass
        return _act_error(self, e)
    app.hub.publish(slug, {"type": "project_list", "transient": True})
    return self._json({"ok": True, "item": it, "slug": slug, "waiting": "act_waiting" in it})


def _act_error(self, e: Exception):
    """F-20: say in plain words what went wrong; in every case nothing was started and the idea is as it was."""
    if isinstance(e, LookupError):
        return self._error(404, str(e))
    if isinstance(e, ValueError):   # already acted on / dropped, not reviewed, its project deleted, still waiting
        return self._error(409, str(e))
    if isinstance(e, features_act.SaveFailed):
        return self._error(503, "The ideas list could not be saved right now, so nothing was started. "
                                "Try again in a moment.")
    if isinstance(e, features_act.SendFailed):
        name = (projects.load(e.slug) or {}).get("name") if projects.valid_slug(e.slug) else ""
        return self._error(503, f"The idea could not be handed to Fred in {name or 'its project'} ({str(e)[:200]}), "
                                "so nothing was started and the idea is as it was. Try again in a moment.")
    return self._error(500, f"Act on it did not work ({str(e)[:200] or type(e).__name__}), so nothing was started "
                            "and the idea is as it was. Try again in a moment.")


def post_ideas(self, app, path: str, body: dict):
    """The Ideas inbox and Fred's ideas cards sent to it."""
    if path in _OWNER_ONLY and not updates.can_manage_features():
        return self._error(403, _OWNER_ONLY[path])
    if path == "/api/features/feedback":
        title = str(body.get("title", "")).strip()
        if not title:
            return self._error(400, "Please write a short title for your feedback.")
        text = str(body.get("body", ""))
        if body.get("voice_log"):   # L11: the latest microphone problems (error messages only, no audio)
            lines = voice.recent_problems(10)
            if lines:
                text += "\n\nRecent microphone problems:\n" + "\n".join(lines)
        try:
            return self._json(features.submit_feedback(title, text))
        except ValueError as e:   # a blank title
            return self._error(400, str(e))
    if path == "/api/features/add":   # REQ-31: instant, no AI
        try:
            it = features.add(str(body.get("title", "")), str(body.get("body", "")),
                              target=str(body.get("target") or features.APP_TARGET))
        except ValueError as e:
            return self._error(400, str(e))
        return self._json({"ok": True, "item": it})
    if path == "/api/features/status":
        try:
            it = features.set_status(str(body.get("id", "")), str(body.get("status", "")), str(body.get("reason", "")),
                                     checked=True)
        except features.NotAllowed as e:   # council ee782c19: e.g. Not now or Drop on an idea already acted on
            return self._error(409, str(e))
        except ValueError as e:
            return self._error(400, str(e))
        return self._json({"ok": True, "item": it})
    if path == "/api/features/review":   # REQ-31: the only place an idea reaches Fred (the Ideas chat)
        try:
            text = features.review_message(str(body.get("id", "")))
        except LookupError as e:
            return self._error(404, str(e))
        except ValueError as e:   # already acted on or dropped
            return self._error(409, str(e))
        if app.engine.waiting_user(projects.IDEAS_SLUG):   # F-28: it would become the answer to that question
            return self._error(409, "Fred is waiting for your answer to a question in the Ideas chat. "
                                    "Answer it there first, then press Review again.")
        result = app.engine.send_message(projects.IDEAS_SLUG, text)
        return self._json({"ok": True, "slug": projects.IDEAS_SLUG, "result": result})
    if path == "/api/features/act":   # REQ-31: a new project, or a change request on the linked project
        return _act(self, app, str(body.get("id", "")))
    if path == "/api/features/relink":   # REQ-31: the owner links an idea whose project was deleted
        try:
            it = features.relink(str(body.get("id", "")), str(body.get("target", "")))
        except features.NotAllowed as e:   # already acted on
            return self._error(409, str(e))
        except ValueError as e:
            return self._error(400, str(e))
        return self._json({"ok": True, "item": it})
    if path == "/api/ideas/to-inbox":   # REQ-30 -> REQ-31: one of Fred's ideas (or a parked one) into the inbox
        slug = str(body.get("slug", ""))
        idea = body.get("idea") if isinstance(body.get("idea"), dict) else {}
        if slug in projects.SPECIAL or not projects.valid_slug(slug) or not projects.load(slug):
            return self._error(404, "That project was not found.")
        if not body.get("parked") and ideas.norm(idea.get("title")) in ideas.decided_titles(projects.project_dir(slug)):
            return self._error(409, "You already answered this idea on the card.")   # its Yes/No is in IDEAS.md
        why, effort = " ".join(str(idea.get("why", "")).split()), " ".join(str(idea.get("effort", "")).split())
        text = "\n".join(x for x in (why, f"Effort: {effort}" if effort else "",
                                     "Parked until the hardest part was proven." if body.get("parked")
                                     else "Proposed by Fred after an iteration.") if x)
        try:
            target = features.APP_TARGET if slug == features.app_project_slug() else projects.stable_id(slug)
            it = features.add(str(idea.get("title", "")), text, source="me", target=target, from_card=True)
        except ValueError as e:   # blank title, or already in the inbox (dropped ones included)
            return self._error(400, str(e))
        return self._json({"ok": True, "item": it})
    if path == "/api/features/import":
        try:
            n = features.import_feedback()
        except Exception as e:  # noqa: BLE001
            return self._error(400, f"Could not import feedback: {str(e)[:300]}")
        return self._json({"ok": True, "added": n, **features.summary()})
    return NO_ROUTE
