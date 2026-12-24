"""Act on it (REQ-31): one idea of the Ideas inbox (app/features.py) becomes work in its project.

Uses the inbox's one writer: everything goes through the features module (features.load, features._save,
features._LOCK...), never a copy of its names, so a test that patches features._save also covers this path.
"""
from __future__ import annotations

import copy
import time

from . import features, projects

NOT_STARTED = ("queued", "waiting", "paused")   # F-19: engine.send_message only holds the message (Stop loses it)


class SaveFailed(OSError):
    """Act on it: the ideas list could not be saved before sending, so nothing was sent."""


class SendFailed(RuntimeError):
    """Act on it: the message could not be handed to the project's chat (the idea is put back as it was)."""

    def __init__(self, slug: str, cause: BaseException):
        super().__init__(str(cause) or type(cause).__name__)
        self.slug = slug


def act(item_id: str, prepare, send, held=lambda slug, message: False) -> tuple[dict, str]:
    """Act on it (REQ-31), as one step under the lock, so acting twice cannot happen. prepare(item, slug) returns
    (slug, message) or (slug, message, outcome) for the project that gets the work (slug None: a new app, prepare
    makes the project); the idea is saved as acted BEFORE send(slug, message), and put back exactly as it was if the
    send fails.
    F-19: send returns the engine's answer; one of NOT_STARTED means the message is only held (Stop or closing the
    app loses it), so the idea is put back with an "act_waiting" note and becomes acted by mark_started when the
    message really starts. Acting again on a waiting idea re-sends the same message to the same project, unless
    held(slug, message) says the engine still holds it. LookupError: unknown idea. ValueError: already acted on or
    dropped, an outside idea not reviewed yet, its project was deleted (the target is kept, never moved to AI Team
    Lite), or it is still waiting. SaveFailed: the ideas file could not be saved (nothing sent). SendFailed: the
    send raised (the idea is as it was)."""
    with features._LOCK:
        items = features.load()
        it = features._find(items, item_id)
        if it is None:
            raise LookupError("No such idea.")
        features._check(it, "act")
        if it.get("source") in ("imported", "feedback") and not isinstance(it.get("challenge"), dict):
            raise ValueError("Press Review first: this idea came from someone else (feedback or a GitHub issue), "
                             "so Fred checks it before any work starts.")
        t = it.get("target", features.APP_TARGET)
        if t == features.NEW_TARGET:
            slug = None
        elif t == features.APP_TARGET:
            slug = features.app_project_slug()
        else:
            p = projects.by_stable_id().get(t)
            if p is None:
                raise ValueError("Project not found. This idea's project is no longer in AI Team Lite. Link it to "
                                 "another project or make it a new app.")
            slug = p["slug"]
        before = copy.deepcopy(it)   # F-23: the exact earlier item, restored as it was
        w = it.get("act_waiting") if isinstance(it.get("act_waiting"), dict) else {}
        old = str(w.get("slug") or "")
        if w.get("message") and old and (old == slug if slug else t == features.NEW_TARGET
                                         and features._project_exists(old)):
            slug, message, outcome = old, str(w["message"]), str(w.get("outcome") or "")
            if held(slug, message):
                raise ValueError("This idea is already waiting in its project: it starts as soon as Fred is free "
                                 "there (see Work queue), and then counts as acted on.")
        else:
            slug, message, *what = prepare(it, slug)   # what: [outcome], the words the Ideas page shows afterwards
            outcome = str(what[0]) if what else ""
        it.update(status="acted", outcome_ref=slug, outcome=outcome, updated=time.time())
        it.pop("act_waiting", None)
        try:
            features._save(items)
        except OSError as e:
            raise SaveFailed(str(e)) from e
        try:
            result = send(slug, message)
        except Exception as e:   # nothing reached the project: the idea is as it was
            features._put_back(items, it, before)
            raise SendFailed(slug, e) from e
        if result in NOT_STARTED:   # F-19: only held for now; it counts as acted once it really starts
            before.pop("act_waiting", None)
            features._put_back(items, it, {**before, "act_waiting": {"slug": slug, "message": message,
                                                                     "outcome": outcome, "since": time.time()}})
        return it, slug


def mark_started(item_id: str, message: str) -> None:
    """F-19: the held message of a waiting idea has really started in its project's chat: the idea is acted on.
    Anything else (no such idea, not waiting, another message) changes nothing."""
    with features._LOCK:
        items = features.load()
        it = features._find(items, item_id)
        w = it.get("act_waiting") if it is not None else None
        if not isinstance(w, dict) or w.get("message") != message:
            return
        state = {k: v for k, v in it.items() if k != "act_waiting"}
        state.update(status="acted", outcome_ref=str(w.get("slug") or ""), outcome=str(w.get("outcome") or ""),
                     updated=time.time())
        features._put_back(items, it, state)
