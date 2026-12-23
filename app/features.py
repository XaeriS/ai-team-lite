"""Ideas inbox (REQ-31, CR-14; was "Requested features", items 50, 51).

Every idea - typed by you, sent through the in-app feedback button, or imported from the shared repo - is a row
here with a target (AI Team Lite, one of your projects by its stable id, or "new" for a project not yet made) and a
status you control: inbox -> reviewed -> acted, or not-now, or dropped (with a reason; a dropped idea still blocks
a duplicate, so it is never proposed again). Stored in the data folder, so nothing here is ever part of the
published app. One writer at a time (one lock around load-change-save) and every save is atomic.
"""
from __future__ import annotations

import json
import threading
import time
import uuid

from . import paths, projects, prompts_ideas, safefile, settings

SCHEMA_VERSION = 2
STATUSES = ("inbox", "reviewed", "acted", "not-now", "dropped")
APP_TARGET = "ai-team-lite"
NEW_TARGET = "new"
RECOMMENDATIONS = ("do-it", "simpler", "drop")   # Fred's verdict in the Ideas chat
_OLD_STATUS = {"new": "inbox", "approved": "acted", "planned": "acted", "built": "acted", "rejected": "dropped"}
_STATUS_WORDS = {"inbox": "new", "reviewed": "reviewed", "acted": "acted on", "not-now": "not now",
                 "dropped": "dropped"}   # the words the Ideas page shows
_LOCK = threading.RLock()   # the one writer: load-change-save happens as one step
ACTIONS = ("relink", "act", "review", "restore", "not-now", "drop")   # the Ideas page shows them in this order
_OPEN = frozenset({"relink", "act", "review", "not-now", "drop"})
# Council ee782c19: the one table of what each status allows. The routes refuse anything else (409) and the Ideas
# page builds each row's buttons from it (served with the list). An idea acted on allows nothing more.
ALLOWED = {"inbox": _OPEN, "reviewed": _OPEN, "not-now": _OPEN - {"not-now"},
           "dropped": frozenset({"restore", "relink"}), "acted": frozenset()}
STATUS_ACTION = {"inbox": "restore", "reviewed": "review", "acted": "act", "not-now": "not-now", "dropped": "drop"}


class NotAllowed(ValueError):
    """An action the idea's status does not allow (the routes answer 409)."""


def _file():
    return paths.data_dir() / "feature-requests.json"


def _norm_title(title) -> str:
    return " ".join(str(title).split())


def _defaults(item: dict) -> dict:
    """Fields every item has since schema 2 (an item written by hand may miss some)."""
    item.setdefault("target", APP_TARGET)
    item.setdefault("challenge", "")
    item.setdefault("outcome_ref", "")
    item.setdefault("reason", "")
    return item


def _backup(raw: bytes) -> None:
    """Keep the old file's exact bytes once, next to it, before it is converted."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = _file().with_name(f"feature-requests.backup-{stamp}.json")
    n = 1
    while dest.exists():
        dest = _file().with_name(f"feature-requests.backup-{stamp}-{n}.json")
        n += 1
    dest.write_bytes(raw)


def _migrate(old) -> list[dict]:
    items = []
    for it in old if isinstance(old, list) else []:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        it = dict(it)
        it["status"] = _OLD_STATUS.get(it.get("status"), it.get("status") if it.get("status") in STATUSES else "inbox")
        if not it.get("target"):
            it["target"] = APP_TARGET
        items.append(_defaults(it))
    return items


def load() -> list[dict]:
    """The items. An old file (a plain list, or damaged JSON) is backed up once and saved in the new format.
    A file that cannot be read right now (missing, or briefly locked by another program) gives [] and is left
    exactly as it is."""
    with _LOCK:
        try:
            raw = _file().read_bytes()
        except OSError:
            return []
        try:
            data = json.loads(raw.decode("utf-8-sig"))   # a file saved by Notepad may start with a BOM
        except (UnicodeDecodeError, ValueError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return [_defaults(i) for i in data["items"] if isinstance(i, dict)]
        _backup(raw)   # old format or damaged: never lose what was there
        items = _migrate(data)
        _save(items)
        return items


def _peek() -> list[dict] | None:
    """The items, only read (an old or damaged file is read as it is, never converted or backed up here). No file
    yet gives []; a file that cannot be read right now gives None."""
    try:
        raw = _file().read_bytes()
    except FileNotFoundError:
        return []
    except OSError:
        return None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        data = None
    items = data["items"] if isinstance(data, dict) and isinstance(data.get("items"), list) else _migrate(data)
    return [i for i in items if isinstance(i, dict)]


def dropped_titles(target: str) -> list[str]:
    """REQ-30 link: the titles of the ideas dropped for one target ([] when the file cannot be read)."""
    return [str(i.get("title", "")) for i in _peek() or []
            if i.get("status") == "dropped" and i.get("target") == target]


def handled_states(target: str) -> list[tuple[str, str]] | None:
    """REQ-30/31: (title, state) for what the Ideas page owns for one target: "acted", "dropped", or "sent" (sent there
    from an ideas card and still open). None when the file cannot be read right now."""
    items = _peek()
    if items is None:
        return None
    return [(str(i.get("title", "")), i["status"] if i.get("status") in ("dropped", "acted") else "sent")
            for i in items if i.get("target") == target
            and (i.get("status") in ("dropped", "acted") or i.get("from_card"))]


def _save(items: list[dict]) -> None:
    safefile.write_json(_file(), {"schema_version": SCHEMA_VERSION, "items": items})


def _same_idea(items: list[dict], title: str, target: str) -> dict | None:
    """The item with the same title (spaces and case ignored) for the same target, dropped ones included."""
    key = _norm_title(title).lower()
    return next((i for i in items if i.get("target") == target
                 and _norm_title(i.get("title", "")).lower() == key), None)


def _status_word(item: dict) -> str:
    return _STATUS_WORDS.get(item.get("status"), "new")


def _closed_text(item: dict) -> str:
    """Why a decided idea cannot be reviewed, acted on or moved any more."""
    return "You already acted on this idea." if item.get("status") == "acted" else "This idea was dropped."


def _check(item: dict, action: str) -> None:
    """NotAllowed (in plain words) when the idea's status does not allow this action (the ALLOWED table)."""
    status = item.get("status")
    if action in ALLOWED.get(status, ()):
        return
    if status in ("acted", "dropped"):
        raise NotAllowed(_closed_text(item))
    if action == "restore":
        raise NotAllowed("Only a dropped idea can be restored.")
    raise NotAllowed(f"This idea is already marked {_status_word(item)}.")


def _valid_target(target: str) -> bool:
    return target in (APP_TARGET, NEW_TARGET) or target in projects.by_stable_id()


def add(title: str, body: str = "", source: str = "me", author: str = "", ref: str = "",
        target: str = APP_TARGET, from_card: bool = False) -> dict:
    """source: me | feedback | imported. ref: e.g. github issue number, to avoid importing twice. from_card: sent
    with "Send to Ideas" from Fred's ideas card (that card row then shows "Handled in Ideas").
    Raises ValueError for a blank title, a duplicate (same title and target, dropped ones included) or an unknown
    project."""
    clean = _norm_title(title)[:200]
    if not clean:
        raise ValueError("Please write the idea in a few words.")
    target = str(target or APP_TARGET)
    if not _valid_target(target):
        raise ValueError("That project was not found. Pick another one.")
    with _LOCK:
        items = load()
        same_ref = next((i for i in items if ref and i.get("ref") == ref), None)
        if same_ref:
            return same_ref
        same = _same_idea(items, clean, target)
        if same:
            raise ValueError(f"This idea is already in your ideas (marked {_status_word(same)}).")
        now = time.time()
        item = {"id": uuid.uuid4().hex[:12], "title": clean, "body": str(body).strip()[:8000], "source": source,
                "author": str(author)[:80], "ref": ref, "target": target, "status": "inbox", "reason": "",
                "challenge": "", "outcome_ref": "", "created": now, "updated": now}
        if from_card:
            item["from_card"] = True
        items.insert(0, item)
        _save(items)
        return item


def set_status(item_id: str, status: str, reason: str = "", checked: bool = False) -> dict:
    """checked=True (the buttons of the Ideas page): the move must be allowed by ALLOWED (its action is
    STATUS_ACTION[status]), checked under the same lock as the save; NotAllowed otherwise, nothing saved."""
    if status not in STATUSES:
        raise ValueError("Unknown status.")
    reason = str(reason).strip()[:1000]
    if status == "dropped" and not reason:
        raise ValueError("Say in a few words why this idea is dropped.")
    with _LOCK:
        items = load()
        for it in items:
            if it["id"] == item_id:
                if checked:
                    _check(it, STATUS_ACTION[status])
                it["status"] = status
                it["updated"] = time.time()
                if reason or status == "dropped":
                    it["reason"] = reason
                _save(items)
                return it
    raise ValueError("No such idea.")


def record_idea_review(item_id: str, recommendation: str, text: str) -> dict:
    """Fred's verdict on one idea (the Ideas chat): do-it | simpler | drop, with his reasons. The idea becomes
    "reviewed"; the owner still decides. Same one-writer path as add and set_status."""
    if recommendation not in RECOMMENDATIONS:
        raise ValueError("The recommendation must be one of: " + ", ".join(RECOMMENDATIONS) + ".")
    text = str(text or "").strip()[:4000]
    if not text:
        raise ValueError("Give the reasons for the recommendation in a few plain sentences.")
    with _LOCK:
        items = load()
        for it in items:
            if it["id"] == item_id:
                _check(it, "review")   # decided (acted, dropped): a late review must not reopen it
                it["challenge"] = {"recommendation": recommendation, "text": text}
                it["status"] = "reviewed"
                it["updated"] = time.time()
                _save(items)
                return it
    raise ValueError("No such idea.")


def app_project_slug() -> str | None:
    """The user's own AI Team Lite project (where ideas for the app itself go), found by its name; None if absent."""
    for p in projects.list_projects():
        if p["slug"] == APP_TARGET or "".join(c for c in str(p.get("name", "")).lower() if c.isalnum()) == "aiteamlite":
            return p["slug"]
    return None


def act(item_id: str, prepare, send) -> tuple[dict, str]:
    """Act on it (REQ-31), as one step under the lock, so acting twice cannot happen. prepare(item, slug) returns
    (slug, message) or (slug, message, outcome) for the project that gets the work (slug None: a new app, prepare makes the project); the idea
    is saved as acted BEFORE send(slug, message), and put back as it was if the send fails. LookupError: unknown
    idea. ValueError: already acted on or dropped, an outside idea not reviewed yet, or its project was deleted
    (the target is kept, never moved to AI Team Lite). OSError: the ideas file could not be saved (nothing sent)."""
    with _LOCK:
        items = load()
        it = next((i for i in items if i["id"] == item_id), None)
        if it is None:
            raise LookupError("No such idea.")
        _check(it, "act")
        if it.get("source") in ("imported", "feedback") and not isinstance(it.get("challenge"), dict):
            raise ValueError("Press Review first: this idea came from someone else (feedback or a GitHub issue), "
                             "so Fred checks it before any work starts.")
        t = it.get("target", APP_TARGET)
        if t == NEW_TARGET:
            slug = None
        elif t == APP_TARGET:
            slug = app_project_slug()
        else:
            p = projects.by_stable_id().get(t)
            if p is None:
                raise ValueError("Project not found. This idea's project is no longer in AI Team Lite. Link it to "
                                 "another project or make it a new app.")
            slug = p["slug"]
        slug, message, *what = prepare(it, slug)   # what: [outcome], the words the Ideas page shows afterwards
        before = {k: it.get(k) for k in ("status", "outcome_ref", "outcome", "updated")}
        it.update(status="acted", outcome_ref=slug, outcome=str(what[0]) if what else "", updated=time.time())
        _save(items)
        try:
            send(slug, message)
        except Exception:   # nothing reached the project: the idea is as it was
            it.update(before)
            _save(items)
            raise
        return it, slug


def relink(item_id: str, target: str) -> dict:
    """Give an idea another target (a project's stable id, "new" or AI Team Lite), chosen by the owner.
    ValueError for an unknown idea or target, an idea already acted on, or a duplicate title for that target."""
    target = str(target or "")
    if not _valid_target(target):
        raise ValueError("That project was not found. Pick another one.")
    with _LOCK:
        items = load()
        it = next((i for i in items if i["id"] == item_id), None)
        if it is None:
            raise ValueError("No such idea.")
        _check(it, "relink")
        same = _same_idea([i for i in items if i is not it], it.get("title", ""), target)
        if same:
            raise ValueError(f"That project already has an idea with this title (marked {_status_word(same)}).")
        it.update(target=target, updated=time.time())
        _save(items)
        return it


def resolved() -> list[dict]:
    """The items with the target's current name; a project that no longer exists gives target_missing=True
    (the idea keeps its target and asks to be linked again, it never moves to AI Team Lite on its own).
    needs_plan=True: its project has no approved plan yet, so Act on it adds it to the requirements talk."""
    known = projects.by_stable_id()
    app_slug = app_project_slug()
    app_p = projects.load(app_slug) if app_slug else None
    out = []
    for it in load():
        t = it.get("target", APP_TARGET)
        p = known.get(t) if t not in (APP_TARGET, NEW_TARGET) else app_p if t == APP_TARGET else None
        if t == APP_TARGET:
            name, missing = "AI Team Lite", False
        elif t == NEW_TARGET:
            name, missing = "New project", False
        elif p:
            name, missing = p.get("name") or p["slug"], False
        else:
            name, missing = "Project not found", True
        out.append({**it, "target_name": name, "target_missing": missing,
                    "needs_plan": bool(p) and not p.get("plan_approved")})
    return out


def review_message(item_id: str) -> str:
    """What the Review button sends to Fred in the Ideas chat. LookupError for an unknown idea; ValueError for one
    that was already acted on or dropped (nothing left to review)."""
    it = next((i for i in resolved() if i["id"] == item_id), None)
    if it is None:
        raise LookupError("No such idea.")
    _check(it, "review")
    return prompts_ideas.review_request(it)


def targets() -> list[dict]:
    """The "For:" picker of the Ideas page: every visible project by name, with its stable id as the value."""
    out = []
    for p in projects.list_projects(include_hidden=False):
        try:
            out.append({"id": projects.stable_id(p["slug"]), "name": p.get("name") or p["slug"]})
        except (OSError, ValueError):   # a project that cannot be read right now is left out of the picker
            continue
    return sorted(out, key=lambda t: t["name"].lower())


def summary() -> dict:
    items = resolved()
    return {"items": items, "counts": {s: sum(1 for i in items if i["status"] == s) for s in STATUSES},
            "allowed": {s: [a for a in ACTIONS if a in ALLOWED[s]] for s in STATUSES}}   # the buttons per status


def submit_feedback(title: str, body: str) -> dict:
    """The in-app feedback button. Always recorded locally; if a shared repo + GitHub are available it is also
    filed there so the owner receives it. Feedback whose title is already on the list is not added a second time
    (it is still filed on GitHub). Returns {"local", "already"(bool), "shared"(bool), "channel"} plus "url" when
    shared, "error" when filing failed and "message" when it was already on the list.
    Raises ValueError for a blank title."""
    from . import github
    cfg = settings.load()
    try:
        item, already = add(title, body, source="feedback", author=cfg.get("user_name", "")), False
    except ValueError:
        item = _same_idea(load(), _norm_title(title)[:200], APP_TARGET)
        if item is None:   # not a duplicate: a blank title
            raise
        already = True
    out = {"local": item, "already": already, "shared": False, "channel": "local"}
    if already:
        out["message"] = (f"This idea was already on the list (marked {_status_word(item)}), "
                          "so it was not added a second time.")
    repo = cfg.get("app_repo") or ""
    if not repo:
        return out
    try:
        issue = github.create_issue(github.repo_full_name(repo), title,
                                    body + "\n\n— sent from AI Team Lite feedback")
    except github.GitHubError as e:
        return {**out, "error": str(e)}
    if not item.get("ref"):   # an idea already linked to an issue keeps its first link
        item["ref"] = f"issue-{issue['number']}"
        with _LOCK:
            items = load()
            for it in items:
                if it["id"] == item["id"]:
                    it["ref"] = item["ref"]
            _save(items)
    return {**out, "shared": True, "url": issue["url"], "channel": "github"}


def import_feedback() -> int:
    """Owner only: pull feedback issues from the shared repo into the inbox. Returns how many were new."""
    from . import github
    repo = settings.load().get("app_repo") or ""
    if not repo or not settings.load().get("is_owner"):
        return 0
    full = github.repo_full_name(repo)
    known = {i.get("ref") for i in load()}
    added = 0
    for iss in github.list_issues(full):
        ref = f"issue-{iss['number']}"
        if ref not in known:
            try:
                add(iss["title"], iss["body"], source="imported", author=iss["author"], ref=ref)
            except ValueError:   # blank or already in the list under that title
                continue
            added += 1
    return added
