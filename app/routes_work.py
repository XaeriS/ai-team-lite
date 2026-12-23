"""Buttons that steer the work: pause and resume, messages, interrupted projects, answers to cards, the council.

Each function handles its own paths for the local web server (app/server.py) and returns NO_ROUTE for any other
path (L46). `self` is the request handler, `app` the running App."""
from __future__ import annotations

import asyncio
import base64
from pathlib import Path
import re
import threading

from . import auth, brains, care, council, ideas, journal, packaging, projects, proof, safefile, secrets_store, tooling, usage, winhelpers
from .server_common import ADOPTED_KICKOFF, EXISTING_KICKOFF, MAX_UPLOAD, NO_ROUTE, _ollama_get_and_add, _scan_text


APPROVAL_TIMEOUT = 600   # seconds the build-tools card waits; no answer counts as "no"


def get_installer_state(self, slug: str):
    """GET /api/projects/{slug}/installer-state (CR-6)."""
    if not projects.load(slug):
        raise KeyError(slug)
    return self._json({**packaging.installer_state(slug), "installing": packaging.is_installing(slug)})


def _ask_build_tools(app, slug: str, missing: list[str]) -> bool:
    """The normal approval card, asked from the button's worker thread; the project's session is not woken."""
    async def card() -> bool:
        item_id = app.engine.new_id()
        fut = asyncio.get_running_loop().create_future()
        app.engine.pending[item_id] = (fut, slug, "approval")
        card = {
            "who": "Installer", "tool": "installer",
            "title": "Install the tools that make the installer",
            "explanation": "The installer cannot be built yet. These tools are missing on this PC:",
            "details": "\n".join(missing),
            "what": "Installs PyInstaller into this project's own .venv (made with the bundled Python if it is missing), "
                    "nothing system-wide. Then the project's own code is started once to test the installer. "
                    "Nothing is built if you say no.",
            "risk": "medium", "risk_reason": "installs a package and starts the project's own code once"}
        app.hub.publish(slug, {"type": "approval", "id": item_id, "status": "pending", **card})
        app.hub.publish(slug, {"type": "project_list", "transient": True})
        app.engine.notify("card", slug=slug, item_id=item_id, kind="approval", payload=card)
        answer: dict = {}
        try:
            answer = await asyncio.wait_for(fut, APPROVAL_TIMEOUT)
            return bool(answer.get("approved"))
        except asyncio.TimeoutError:
            return False
        finally:
            app.engine.pending.pop(item_id, None)
            app.engine.notify("answered", slug=slug, item_id=item_id, via=answer.get("via"),
                              outcome="answered" if answer and not answer.get("cancelled") else "cancelled")
    return asyncio.run_coroutine_threadsafe(card(), app.engine.loop).result()


def _build_installer(app, slug: str) -> None:
    say = lambda text: app.hub.publish(slug, {"type": "notice", "text": text})
    try:
        say("Making the installer. This can take a few minutes.")
        res = packaging.generate_installer(slug, ask=lambda missing: _ask_build_tools(app, slug, missing))
        say(res["message"])
    except Exception as e:  # noqa: BLE001
        say(f"The installer could not be made: {e}")
    finally:
        packaging.release_installer(slug)
        app.hub.publish(slug, {"type": "project_list", "transient": True})


def post_installer(self, app, slug: str):
    """POST /api/projects/{slug}/installer: build in the background; refused with the plain reason when not ready."""
    if not projects.load(slug):
        raise KeyError(slug)
    state = packaging.installer_state(slug)
    if not state["enabled"]:
        return self._error(400, "The installer cannot be made yet: " + "; ".join(state["missing"]) + ".")
    if not packaging.claim_installer(slug):
        return self._error(409, "The installer is already being made.")
    try:
        threading.Thread(target=_build_installer, args=(app, slug), daemon=True, name=f"installer-{slug}").start()
    except BaseException:
        packaging.release_installer(slug)
        raise
    return self._json({"ok": True, "started": True})


def post_work(self, app, path: str, body: dict):
    """Work control: interrupted and broken projects, pause/resume, messages, usage refresh."""
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/installer", path)
    if m:
        return post_installer(self, app, m.group(1))
    m = re.fullmatch(r"/api/interrupted/([a-z0-9-]+)/(resume|restart|dismiss)", path)
    if m:
        slug, action = m.groups()
        if not projects.load(slug):
            journal.resolve(slug)
            return self._json({"ok": True})
        folder = projects.project_dir(slug)
        if action == "restart":
            try:
                name = journal.safety_stash(folder)
                app.hub.publish(slug, {"type": "notice", "text": f"Your unfinished changes were set aside ({name}); "
                                       "recover them with Git stash if needed."})
            except Exception as e:  # noqa: BLE001
                return self._error(400, str(e))
        journal.resolve(slug)
        if action in ("resume", "restart"):
            note = ("[App] The app was interrupted and restarted. Start the current step again from the last "
                    "commit." if action == "restart" else
                    "[App] The app was interrupted and reopened. Check the project files for half-finished "
                    "changes, re-run the tests, then continue where you stopped.")
            app.engine.send_message(slug, note, hidden=True)
        return self._json({"ok": True})
    if path == "/api/usage/refresh":
        # the real session / week figures from Claude's own usage command (item 69); no tokens used
        got = usage.fetch_plan(force=bool(body.get("manual"))) if auth.mode() == "subscription" else None
        return self._json({"ok": bool(got), "plan": usage.plan() if auth.mode() == "subscription" else {},
                           "source": "claude" if got else "reports"})
    m = re.fullmatch(r"/api/broken/([a-z0-9-]+)/(remove|reload)", path)
    if m:
        slug, action = m.groups()
        try:
            if action == "remove":
                projects.forget_broken(slug)
                app.hub.publish(slug, {"type": "project_list", "transient": True})
                return self._json({"ok": True, "message": "Removed from AI Team Lite. Nothing on your disk was changed."})
            p = projects.moved_to(slug, str(body.get("folder") or ""))
            if p:   # V2-10: the same project, only its folder moved: nothing to read again
                app.engine.forget(slug)
                care.look(slug)
                app.hub.publish(slug, {"type": "notice", "text": f"This project now continues in {projects.project_dir(slug)}."})
                return self._json({**p, "moved": True})
            p = projects.reload_broken(slug, str(body.get("folder") or ""))
        except ValueError as e:
            return self._error(400, str(e))
        kickoff = (ADOPTED_KICKOFF if p.get("adopted") else EXISTING_KICKOFF).replace("{name}", p["name"]) \
            .replace("{folder}", p.get("source") or str(projects.project_dir(p["slug"]))) \
            .replace("{scan}", _scan_text(p.get("scan") or {})).replace("{diagram}", "")
        app.engine.send_message(p["slug"], kickoff, hidden=True)
        return self._json(p)
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(repair|backup|backup-mute)", path)   # V2-9, V2-10
    if m:
        slug, action = m.groups()
        if not projects.load(slug) or slug in projects.SPECIAL:
            raise KeyError(slug)
        try:
            if action == "repair":
                care.repair(app, slug)
            elif action == "backup":
                care.back_up(app, slug, str(body.get("name") or ""))
            else:
                care.mute(slug, bool(body.get("muted")))
        except ValueError as e:
            return self._error(409, str(e))
        return self._json({"ok": True})
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/reload", path)
    if m:
        slug = m.group(1)
        p = projects.load(slug)
        if not p or slug in projects.SPECIAL:
            raise KeyError(slug)
        if app.engine.project_state(slug, p) in ("working", "needs you", "waiting"):
            return self._error(409, "The team is working on this project. Pause it first, then reload it.")
        folder = projects.project_dir(slug)
        p = projects.update(slug, scan=projects.scan_folder(folder))
        kickoff = ADOPTED_KICKOFF.replace("{name}", p["name"]).replace("{folder}", str(folder)) \
            .replace("{scan}", _scan_text(p["scan"]))
        app.engine.send_message(slug, kickoff, hidden=True)
        return self._json({"ok": True})
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(hide|unhide|delete)", path)
    if m:
        slug, action = m.groups()
        p = projects.load(slug)
        if not p or slug in projects.SPECIAL:
            raise KeyError(slug)
        if action in ("hide", "unhide"):
            projects.set_hidden(slug, action == "hide")
            app.hub.publish(slug, {"type": "project_list", "transient": True})
            return self._json({"ok": True})
        mode = str(body.get("mode", ""))
        if app.engine.project_state(slug, p) in ("working", "needs you", "waiting"):
            return self._error(409, "The team is working on this project. Stop or pause it first, then delete it.")
        if mode == "all" and str(body.get("confirm", "")).strip() != p["name"]:
            return self._error(400, f"Type the project name ({p['name']}) to confirm.")
        app.engine.forget(slug)
        message = projects.delete(slug, mode)
        app.hub.publish(slug, {"type": "project_list", "transient": True})
        return self._json({"ok": True, "message": message})
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(pause|resume|restart|priority|limit-continue|"
                     r"limit-cancel|open-reports|wake|restart-step|watch-check)", path)
    if m:
        slug, action = m.groups()
        if not projects.load(slug):
            raise KeyError(slug)
        if action == "pause":
            app.engine.pause(slug)
        elif action in ("resume", "restart"):
            return self._json({"result": app.engine.resume(slug, restart=action == "restart")})
        elif action == "priority":
            app.engine.set_priority(slug, str(body.get("priority", "")))
        elif action == "limit-continue":
            return self._json({"result": app.engine.limit_continue(slug)})
        elif action == "limit-cancel":
            app.engine.cancel_auto_continue(slug)
        elif action == "wake":   # L8: "Wake Fred up"
            return self._json({"result": app.engine.wake(slug)})
        elif action == "restart-step":   # L8: "Stop and restart this step"
            return self._json({"result": app.engine.restart_step(slug)})
        elif action == "watch-check":   # L8: the team graph shows "no activity": check now
            found = app.engine.watch_check(slug, asked=True)
            return self._json({"state": found.get("state"), "quiet": found.get("quiet", 0)})
        elif action == "open-reports":
            d = projects.project_dir(slug) / "reports"
            d.mkdir(exist_ok=True)
            winhelpers.open_folder(d)
        return self._json({"ok": True})
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/proof", path)
    if m:
        return _judge_proof(self, app, m.group(1), body)
    m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(message|stop|attach|open-folder)", path)
    if m:
        slug, action = m.groups()
        if not projects.load(slug):
            raise KeyError(slug)
        if action == "message":
            text = str(body.get("text", "")).strip()
            if not text:
                return self._error(400, "Empty message")
            return self._json({"ok": True, "result": app.engine.send_message(slug, text)})
        if action == "stop":
            app.engine.stop(slug)
            return self._json({"ok": True})
        if action == "open-folder":
            folder = projects.project_dir(slug)
            sub = folder / "delivery" if body.get("sub") == "delivery" and (folder / "delivery").is_dir() else folder   # L52b
            rec = re.fullmatch(r"reports/proof/(REQ-\d+|hard-part)/([\dx-]+)", str(body.get("proof") or ""))   # V2-4
            if rec and (folder / rec.group(0)).is_dir():
                sub = folder / rec.group(0)
            winhelpers.open_folder(sub)
            return self._json({"ok": True})
        if action == "attach":
            name = re.sub(r"[^\w.\- ]", "_", Path(str(body.get("name", "file"))).name)[:80] or "file"
            data = base64.b64decode(body.get("data_b64", ""), validate=True)
            if len(data) > MAX_UPLOAD:
                return self._error(400, "File too large (15 MB maximum).")
            dest = projects.project_dir(slug) / "inputs" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return self._json({"ok": True, "path": f"inputs/{name}"})
    return NO_ROUTE


def _draft_file(slug: str) -> Path:
    return projects.project_dir(slug) / ".aiteam" / "draft.json"


def _safe_attachment(root: Path, a: str):
    """The path of an uploaded file ("inputs/<name>") when it is safely inside the project's inputs folder, else None."""
    if not a.startswith("inputs/") or "\\" in a or ":" in a or ".." in a.split("/") or chr(0) in a:
        return None
    try:
        full = (root / a).resolve()
        if not full.is_relative_to((root / "inputs").resolve()) or not full.is_relative_to(root.resolve()):
            return None
    except (OSError, ValueError):
        return None
    return full


def get_draft(slug: str) -> dict:
    """REQ-29: the unsent message of a project. Attachments whose file is gone are left out and named in "dropped"."""
    if not projects.load(slug):
        raise KeyError(slug)
    saved = safefile.read_json(_draft_file(slug), {})
    saved = saved if isinstance(saved, dict) else {}
    root = projects.project_dir(slug)
    kept, dropped = [], []
    for a in saved.get("attachments") or []:
        full = _safe_attachment(root, a) if isinstance(a, str) else None
        if full is None:
            continue   # not an uploaded file of this project: dropped silently, nothing is revealed
        if full.is_file():
            kept.append(a)
        else:
            dropped.append(Path(a).name)
    return {"text": str(saved.get("text") or ""), "attachments": kept, "dropped": dropped}


def put_draft(slug: str, body: dict) -> dict:
    """REQ-29: save the unsent message (nothing is kept when both text and attachments are empty)."""
    if not projects.load(slug):
        raise KeyError(slug)
    if not isinstance(body, dict):
        raise ValueError("A draft must be a JSON object.")
    text = body.get("text", "")
    atts = body.get("attachments", [])
    if not isinstance(text, str) or not isinstance(atts, list) or not all(isinstance(a, str) for a in atts):
        raise ValueError("A draft is text and a list of attached files.")
    if len(text.encode("utf-8")) > 100_000 or len(atts) > 50 or any(len(a) > 260 for a in atts):
        raise ValueError("The draft is too big (text up to 100 KB, 50 attached files, 260 characters per file name).")
    f = _draft_file(slug)
    if not text.strip() and not atts:
        with safefile.lock_for(f):
            f.unlink(missing_ok=True)
    else:
        safefile.write_json(f, {"text": text, "attachments": atts})
    return {"ok": True}


_ideas_lock = threading.Lock()


def _judge_proof(self, app, slug: str, body: dict):
    """V2-4: the owner looked at a proof and says whether it is good enough. A no goes back to Fred."""
    if not projects.load(slug):
        raise KeyError(slug)
    key = str(body.get("requirement") or "")
    if not re.fullmatch(r"REQ-\d+", key):
        return self._error(400, "Unknown requirement.")
    try:
        rec = proof.owner_verdict(slug, key, str(body.get("id") or ""), str(body.get("verdict") or ""), str(body.get("note") or ""))
    except ValueError as e:
        return self._error(400, str(e))
    app.hub.publish(slug, {"type": "docs_changed", "transient": True})
    council.note_result(slug, key, rec["owner"]["verdict"] == "yes")
    if rec["owner"]["verdict"] == "no":
        note = rec["owner"]["note"] or "(no reason given: ask what is wrong)"
        app.engine.send_message(slug, f"[App] The user looked at the real proof of {key} ({rec['folder']}) and says it is NOT good "
                                f"enough: {note}\nThe requirement counts as not proven. If its iteration is still being built, have "
                                "it fixed and proven again now; otherwise propose a short fix iteration with "
                                "request_plan_approval. Tell the user in one line what you do.", hidden=True)
    return self._json({"ok": True})


def _ideas_card(app, slug: str, item_id: str) -> dict | None:
    return next((e for e in app.hub.history(slug) if e.get("id") == item_id and e.get("type") == "ideas"), None)


def _settle_ideas(app, item_id: str, rows: list[dict]) -> None:
    """The card stops waiting once every row is answered here or handled in Ideas (rows carry ideas.card_rows'
    "handled"). Call with _ideas_lock held."""
    entry = app.engine.pending.get(item_id)
    if entry and entry[2] == "ideas" and all(r.get("decision") or r.get("handled") for r in rows):
        app.engine.respond(item_id, {"decisions": [{"idea": r["id"], "decision": r["decision"], "reason": r.get("reason", "")}
                                                   for r in rows if r.get("decision")],
                                     "handled": [r.get("title", "") for r in rows if not r.get("decision")]})


def _answer_idea(self, app, body: dict):
    """REQ-30: one Yes/No row of an ideas card. The card stays open until every row has an answer (or is handled on
    the Ideas page, which owns those rows: a late Yes/No on one is refused)."""
    item_id, idea_id = str(body.get("id", "")), str(body.get("idea", ""))
    decision, reason = body.get("decision"), str(body.get("reason") or "")[:500]
    if decision not in ideas.DECISIONS:
        return self._error(400, "The decision must be yes or no.")
    with _ideas_lock:
        entry = app.engine.pending.get(item_id)
        if not entry or entry[2] != "ideas":
            return self._error(409, "This request is no longer waiting for an answer.")
        slug = entry[1]
        folder = projects.project_dir(slug)
        rows, _ = ideas.card_rows(folder, (_ideas_card(app, slug, item_id) or {}).get("ideas") or [])
        row = next((r for r in rows if r.get("id") == idea_id), None)
        if row is None:
            return self._error(400, "Unknown idea.")
        if row.get("decision"):
            return self._error(409, "This idea was already answered.")
        if row.get("handled"):
            return self._error(409, "This idea is already handled on the Ideas page.")
        ideas.add_decision(folder, row, decision, reason)
        rows = [{**r, "decision": decision, "reason": reason} if r.get("id") == idea_id else r for r in rows]
        app.hub.update(slug, item_id, ideas=[{k: v for k, v in r.items() if k != "handled"} for r in rows])
        _settle_ideas(app, item_id, rows)
    return self._json({"ok": True})


def _ideas_card_rows(self, app, body: dict):
    """REQ-30/31: an ideas card's rows as the inbox sees them (the card asks after a Send, on focus and when drawn);
    a waiting card whose rows are all answered or handled stops waiting."""
    slug, item_id = str(body.get("slug", "")), str(body.get("id", ""))
    if slug in projects.SPECIAL or not projects.valid_slug(slug) or not projects.load(slug):
        return self._error(404, "That project was not found.")
    with _ideas_lock:
        card = _ideas_card(app, slug, item_id)
        if card is None:
            return self._error(404, "That ideas card was not found.")
        rows, inbox_ok = ideas.card_rows(projects.project_dir(slug), card.get("ideas") or [])
        _settle_ideas(app, item_id, rows)
    return self._json({"rows": rows, "inbox_ok": inbox_ok})


def post_answers(self, app, path: str, body: dict):
    """Answers to cards and the council's brains."""
    if path == "/api/respond":
        item_id = str(body.get("id", ""))
        payload = {k: v for k, v in body.items() if k != "id"}
        if not app.engine.respond(item_id, payload):
            return self._error(409, "This request is no longer waiting for an answer.")
        return self._json({"ok": True})
    if path == "/api/ideas/answer":
        return _answer_idea(self, app, body)
    if path == "/api/ideas/card":
        return _ideas_card_rows(self, app, body)
    if path.startswith("/api/brains/"):
        action = path.rsplit("/", 1)[1]
        provider = str(body.get("provider", ""))
        if action in ("models", "add") and provider not in brains.PROVIDERS:
            return self._error(400, "Unknown provider")
        if action in ("models", "add") and body.get("key") and brains.PROVIDERS[provider]["key"]:
            secrets_store.set_secret(brains.PROVIDERS[provider]["key"], str(body["key"]).strip())
        try:
            if action == "models":
                if provider == "ollama":
                    cat = brains.ollama_catalog()
                    return self._json({"models": [r["model"] for r in cat["models"]],
                                       "tiered": cat["models"], "catalog": True, **{k: v for k, v in cat.items()
                                                                                     if k != "models"}})
                return self._json({"models": brains.list_models(provider),
                                   "tiered": brains.list_models_tiered(provider)})
            if action == "add":
                model = str(body.get("model", ""))
                if not model.strip():
                    return self._error(400, "Choose a model first.")
                # A local model you don't have yet: offer to download it instead of failing the test (item 55)
                if provider == "ollama" and brains._norm(model) not in brains.ollama_installed_names():
                    row = next((c for c in brains.OLLAMA_CATALOG if c["model"] == model), {})
                    return self._json({"added": False, "needs_download": True, "model": model,
                                       "size_gb": row.get("size_gb"),
                                       "ollama_installed": bool(tooling.ollama_exe())})
                # Test BEFORE adding: a brain that does not work is not saved (item 39)
                ok, msg = brains.test_config(provider, model)
                if not ok and not body.get("force"):
                    return self._json({"added": False, "test_ok": False, "test": msg,
                                       "tier": brains.model_tier(provider, model)})
                b = brains.add(provider, model)
                if not ok:  # user chose "add anyway": keep it switched off so it is never used
                    brains.update(b["id"], enabled=False)
                return self._json({"added": True, "brain": b, "test_ok": ok, "test": msg, **brains.summary()})
            if action == "ollama-get":
                model = str(body.get("model", "")).strip()
                if not re.fullmatch(r"[\w.:/\-]{1,80}", model):
                    return self._error(400, "Choose a model first.")
                threading.Thread(target=_ollama_get_and_add, args=(app, model), daemon=True).start()
                return self._json({"ok": True})
            if action == "test":
                b = brains.get(str(body.get("id", "")))
                if not b:
                    raise KeyError("brain")
                ok, msg = brains.test(b)
                return self._json({"ok": ok, "message": msg})
            if action == "remove":
                brains.remove(str(body.get("id", "")))
            elif action == "toggle":
                brains.update(str(body.get("id", "")), enabled=bool(body.get("enabled")))
            else:
                return self._error(404, "not found")
            return self._json(brains.summary())
        except brains.BrainError as e:
            return self._error(400, f"Could not reach the provider: {e}")
    return NO_ROUTE


def get_memory(self, app):
    """GET /api/memory (CR-9): memory of the app and of each project; a snapshot younger than 10 s is reused."""
    from . import projects
    data = app.memory.get(10.0)
    names = {p["slug"]: p["name"] for p in projects.list_projects()}
    rows = [{**r, "name": names.get(r["slug"], r["slug"])} for r in data["projects"]]
    return self._json({**data, "projects": rows})


def get_usage(self):
    """GET /api/usage?scope=all|<slug>&base=day|week|month|year|all (CR-5)."""
    from . import analytics
    q = self._query()
    try:
        return self._json(analytics.usage_overview(q.get("scope") or "all", q.get("base") or "all"))
    except ValueError as e:
        return self._error(400, str(e))
