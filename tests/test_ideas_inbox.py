"""Ideas inbox (CR-14, REQ-31): targets, new statuses, migration with backup, duplicates, safe saving,
stable project ids. Written before the code exists.

Names the tests expect (developer: implement exactly these):
  features.add(title, body="", source="me", author="", ref="", target="ai-team-lite") -> item
  features.load() -> list of items (migrates an old file once, with a backup next to it)
  features.set_status(id, status, reason="")  statuses: inbox reviewed acted not-now dropped
  features.resolved() -> list of items, each with "target_name" and "target_missing" (bool)
  projects.stable_id(slug) -> str (stored in the project's .aiteam folder, same value every call)
  file format: {"schema_version": n, "items": [...]}; backup: feature-requests.backup-*.json
  POST /api/features/add {title, body, target} -> 200 {"item": ...}; 400 on refusal
"""
import http.client
import json
import threading

import pytest

from app import features, paths, projects
from app.events import EventHub
from app.server import App, serve
from app import engine as engine_mod
from fakeclaude import FakeClient

OLD = [
    {"id": "a1", "title": "Old new", "body": "", "source": "me", "author": "", "ref": "", "status": "new",
     "reason": "", "created": 1.0, "updated": 1.0},
    {"id": "a2", "title": "Old approved", "body": "", "source": "feedback", "author": "x", "ref": "issue-1",
     "status": "approved", "reason": "", "created": 2.0, "updated": 2.0},
    {"id": "a3", "title": "Old planned", "body": "", "source": "me", "author": "", "ref": "", "status": "planned",
     "reason": "", "created": 3.0, "updated": 3.0},
    {"id": "a4", "title": "Old built", "body": "", "source": "imported", "author": "y", "ref": "issue-2",
     "status": "built", "reason": "", "created": 4.0, "updated": 4.0},
    {"id": "a5", "title": "Old rejected", "body": "", "source": "me", "author": "", "ref": "", "status": "rejected",
     "reason": "too big", "created": 5.0, "updated": 5.0},
]


def _file():
    return paths.data_dir() / "feature-requests.json"


def _backups():
    return list(paths.data_dir().glob("feature-requests.backup-*.json"))


def _raw():
    return json.loads(_file().read_text(encoding="utf-8"))


# ------------------------------------------------------------------ file format and migration
def test_new_file_has_schema_version_and_new_fields(isolated):
    """REQ-31: the file carries schema_version; items get target, challenge, outcome_ref."""
    it = features.add("Dark mode")
    data = _raw()
    assert data["schema_version"] >= 2
    row = data["items"][0]
    assert row["id"] == it["id"] and row["target"] == "ai-team-lite"
    assert row["challenge"] == "" and row["outcome_ref"] == "" and row["status"] == "inbox"


def test_old_file_migrated_with_backup(isolated):
    """REQ-31: an old file is backed up once and its statuses converted; the reason is kept."""
    original = json.dumps(OLD, indent=2)
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(original, encoding="utf-8")
    items = {i["id"]: i for i in features.load()}
    assert items["a1"]["status"] == "inbox"
    assert items["a2"]["status"] == "acted" and items["a3"]["status"] == "acted" and items["a4"]["status"] == "acted"
    assert items["a5"]["status"] == "dropped" and items["a5"]["reason"] == "too big"
    assert all(i["target"] == "ai-team-lite" for i in items.values())
    assert items["a2"]["source"] == "feedback" and items["a4"]["source"] == "imported"
    b = _backups()
    assert len(b) == 1 and json.loads(b[0].read_text(encoding="utf-8")) == OLD
    assert _raw()["schema_version"] >= 2


def test_second_load_changes_nothing(isolated):
    """REQ-31: loading again makes no second backup and does not change the file."""
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps(OLD), encoding="utf-8")
    first = features.load()
    text = _file().read_text(encoding="utf-8")
    second = features.load()
    assert first == second and _file().read_text(encoding="utf-8") == text
    assert len(_backups()) == 1


# ------------------------------------------------------------------ add: validation and duplicates
@pytest.mark.parametrize("title", ["", "   ", "\n\t"])
def test_add_refuses_empty_title(isolated, title):
    """REQ-31: an empty or blank title is refused."""
    with pytest.raises(ValueError):
        features.add(title, target="ai-team-lite")
    assert features.load() == []


def test_add_refuses_duplicate_same_target(isolated):
    """REQ-31: same trimmed, lowercased title for the same target is refused."""
    features.add("Faster builds", target="ai-team-lite")
    with pytest.raises(ValueError, match="already"):
        features.add("  faster BUILDS ", target="ai-team-lite")


def test_duplicate_refused_even_if_earlier_dropped(isolated):
    """REQ-31: a dropped idea still blocks a duplicate."""
    it = features.add("Faster builds")
    features.set_status(it["id"], "dropped", "not useful")
    with pytest.raises(ValueError, match="already"):
        features.add("faster builds")


def test_same_title_other_target_allowed(isolated):
    """REQ-31: the same title for another target is fine."""
    p = projects.create("Shop")
    features.add("Search box", target="ai-team-lite")
    it = features.add("Search box", target=projects.stable_id(p["slug"]))
    assert it["target"] == projects.stable_id(p["slug"])
    assert len(features.load()) == 2


def test_new_project_target_allowed(isolated):
    """REQ-31: "new" is a valid target (an idea for a project not yet created)."""
    assert features.add("A recipe app", target="new")["target"] == "new"


def test_unknown_project_target_refused(isolated):
    """REQ-31: an unknown project id is refused."""
    with pytest.raises(ValueError):
        features.add("Something", target="nope-0000")
    assert features.load() == []


# ------------------------------------------------------------------ statuses
def test_not_now_keeps_item(isolated):
    """REQ-31: not-now keeps the idea."""
    it = features.add("Later maybe")
    features.set_status(it["id"], "not-now")
    row = features.load()[0]
    assert row["id"] == it["id"] and row["status"] == "not-now"


def test_reviewed_and_acted_allowed(isolated):
    """REQ-31: the inbox, reviewed and acted statuses exist."""
    it = features.add("X idea")
    for s in ("reviewed", "acted", "inbox"):
        assert features.set_status(it["id"], s)["status"] == s


def test_dropped_needs_reason(isolated):
    """REQ-31: dropping without a reason is refused; with one it is stored."""
    it = features.add("Bad idea")
    for r in ("", "   "):
        with pytest.raises(ValueError):
            features.set_status(it["id"], "dropped", r)
    assert features.load()[0]["status"] == "inbox"
    features.set_status(it["id"], "dropped", "duplicate of the roadmap")
    row = features.load()[0]
    assert row["status"] == "dropped" and row["reason"] == "duplicate of the roadmap"


def test_unknown_status_refused(isolated):
    """REQ-31: unknown statuses are refused (old ones too)."""
    it = features.add("Y idea")
    for s in ("bogus", "approved", "new"):
        with pytest.raises(ValueError):
            features.set_status(it["id"], s)


# ------------------------------------------------------------------ safe saving
def test_twenty_threads_no_lost_writes(isolated):
    """REQ-31: 20 simultaneous adds all land in the file, which stays valid JSON."""
    errors = []

    def work(n):
        try:
            features.add(f"Idea number {n}")
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=work, args=(n,)) for n in range(20)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors
    titles = {i["title"] for i in _raw()["items"]}
    assert titles == {f"Idea number {n}" for n in range(20)}


# ------------------------------------------------------------------ stable project id
def test_stable_id_same_each_call_and_stored(isolated):
    """REQ-31: a project gets a stable id, created on first use, kept in its .aiteam folder."""
    p = projects.create("Shop")
    a = projects.stable_id(p["slug"])
    assert a and projects.stable_id(p["slug"]) == a
    assert a != projects.stable_id(projects.create("Other")["slug"])
    assert any(a in f.read_text(encoding="utf-8", errors="ignore")
               for f in (projects.project_dir(p["slug"]) / ".aiteam").rglob("*") if f.is_file())


def test_target_follows_rename(isolated):
    """REQ-31: after a rename the idea shows the project's current name."""
    p = projects.create("Shop")
    features.add("Search box", target=projects.stable_id(p["slug"]))
    projects.update(p["slug"], name="Web Shop")
    row = features.resolved()[0]
    assert row["target_name"] == "Web Shop" and not row["target_missing"]


def test_target_missing_after_delete(isolated):
    """REQ-31: a deleted project is reported as not found, never silently moved to ai-team-lite."""
    p = projects.create("Shop")
    sid = projects.stable_id(p["slug"])
    features.add("Search box", target=sid)
    projects.delete(p["slug"], "all")
    row = features.resolved()[0]
    assert row["target_missing"] is True
    assert row["target"] == sid and features.load()[0]["target"] == sid


def test_builtin_target_resolves(isolated):
    """REQ-31: ai-team-lite and new resolve without being missing."""
    features.add("A", target="ai-team-lite")
    features.add("B", target="new")
    assert all(not r["target_missing"] for r in features.resolved())


# ------------------------------------------------------------------ sources
def test_feedback_and_imported_keep_target_and_source(isolated):
    """REQ-31: feedback/imported items target ai-team-lite and keep their source (Mine / Feedback filter)."""
    features.submit_feedback("Add export", "pls")
    features.add("From repo", source="imported", author="z", ref="issue-9")
    features.add("Mine")
    by = {i["title"]: i for i in features.load()}
    assert by["Add export"]["source"] == "feedback" and by["From repo"]["source"] == "imported"
    assert by["Mine"]["source"] == "me"
    assert all(i["target"] == "ai-team-lite" for i in by.values())


# ------------------------------------------------------------------ routes
class Client:
    def __init__(self, app, port):
        self.app, self.port = app, port

    def call(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        data = json.dumps(body) if body is not None else None
        c.request(method, path, data, {"Content-Type": "application/json", "Host": "127.0.0.1", "X-Token": self.app.token})
        r = c.getresponse()
        raw = r.read()
        return r.status, (json.loads(raw) if raw else {})


def _app():
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    app = App(engine=eng, hub=hub)
    httpd, _ = serve(app)
    return app, httpd, Client(app, httpd.server_address[1])


def test_route_add_with_target_and_drop_needs_reason(isolated):
    """REQ-31: the API adds an idea for a project, refuses a duplicate, and refuses dropping without a reason."""
    p = projects.create("Shop")
    sid = projects.stable_id(p["slug"])
    app, httpd, cli = _app()
    try:
        st, r = cli.call("POST", "/api/features/add", {"title": "Search box", "body": "", "target": sid})
        assert st == 200 and r["item"]["target"] == sid
        st, _ = cli.call("POST", "/api/features/add", {"title": "search box", "target": sid})
        assert st == 400
        st, _ = cli.call("POST", "/api/features/add", {"title": "  ", "target": sid})
        assert st == 400
        st, _ = cli.call("POST", "/api/features/status", {"id": r["item"]["id"], "status": "dropped", "reason": ""})
        assert st == 400
        st, r2 = cli.call("POST", "/api/features/status", {"id": r["item"]["id"], "status": "dropped", "reason": "no"})
        assert st == 200 and r2["item"]["status"] == "dropped"
        st, d = cli.call("GET", "/api/features")
        assert st == 200 and d["items"][0]["target_name"] == "Shop"
    finally:
        app.engine.shutdown(); httpd.shutdown()


# ------------------------------------------------------------------ review fixes (iteration 49)
def test_route_add_refused_for_friend_install(isolated, monkeypatch):
    """REQ-31: someone using a shared copy cannot add ideas through the API (403, like the status route)."""
    from app import updates
    monkeypatch.setattr(updates, "can_manage_features", lambda: False)
    app, httpd, cli = _app()
    try:
        st, _ = cli.call("POST", "/api/features/add", {"title": "Sneaky", "target": "ai-team-lite"})
        assert st == 403 and features.load() == []
    finally:
        app.engine.shutdown(); httpd.shutdown()


def test_locked_file_gives_empty_list_and_is_left_alone(isolated, monkeypatch):
    """REQ-31: a file that cannot be read right now gives [] with no backup and no save."""
    features.add("Keep me")
    before = _file().read_bytes()
    real = type(_file()).read_bytes

    def locked(self):
        if self.name == "feature-requests.json":
            raise PermissionError(13, "The process cannot access the file")
        return real(self)
    with monkeypatch.context() as m:   # not monkeypatch.undo(): that would also undo the isolated data folder
        m.setattr(type(_file()), "read_bytes", locked)
        assert features.load() == []
    assert _file().read_bytes() == before and _backups() == []


def test_file_with_bom_is_read_not_backed_up(isolated):
    """REQ-31: a file saved with a BOM (e.g. by Notepad) is read as it is, not treated as damaged."""
    _file().parent.mkdir(parents=True, exist_ok=True)
    data = {"schema_version": 2, "items": [{"id": "b1", "title": "With BOM", "status": "reviewed"}]}
    _file().write_bytes(b"\xef\xbb\xbf" + json.dumps(data).encode("utf-8"))
    items = features.load()
    assert [i["title"] for i in items] == ["With BOM"] and items[0]["status"] == "reviewed"
    assert _backups() == []


def test_feedback_already_listed_still_filed_on_github(isolated, monkeypatch):
    """REQ-31: feedback with a title already on the list is not an error: still filed on GitHub, no second item."""
    from app import github, settings
    features.add("Dark mode")
    settings.save({"app_repo": "https://github.com/someone/ai-team"})
    sent = []
    monkeypatch.setattr(github, "create_issue",
                        lambda full, title, body: sent.append(full) or {"number": 7, "url": "https://x/7"})
    r = features.submit_feedback("dark  MODE", "please")
    assert r["already"] is True and r["shared"] is True and "already" in r["message"]
    assert sent == ["someone/ai-team"] and len(features.load()) == 1
    assert features.load()[0]["ref"] == "issue-7"


def test_feedback_already_listed_without_repo(isolated):
    """REQ-31: without a shared repo, the duplicate feedback is answered with a clear message, not an error."""
    features.add("Dark mode")
    r = features.submit_feedback("Dark mode", "")
    assert r["already"] is True and r["shared"] is False and "already" in r["message"]
    assert len(features.load()) == 1
    with pytest.raises(ValueError):
        features.submit_feedback("   ", "")


def test_stable_id_refused_when_project_vanishes(isolated, monkeypatch):
    """REQ-31: if the project is gone before its id is saved, no unsaved id is handed out."""
    p = projects.create("Shop")
    monkeypatch.setattr(projects, "update", lambda slug, **changes: {})
    with pytest.raises(ValueError):
        projects.stable_id(p["slug"])
