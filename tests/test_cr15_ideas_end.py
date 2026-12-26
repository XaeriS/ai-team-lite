"""REQ-30 (CR-15): improvement ideas are proposed only when the LAST iteration of the plan is finished.

Expected seam (Developer): app/tools_building.py
    _ideas_step(it: dict, its: list[dict]) -> str
`it` is the iteration just committed (status already "done"); `its` is the plan's full list as returned by
iterations.load(slug) after the commit (it included). Returns "" or text containing "propose_ideas".
commit_iteration must pass iterations.load(slug) as `its`."""
from app import tools_building, usage

IDEAS = "propose_ideas"


def _it(n, name, status="planned", **kw):
    d = {"n": n, "name": name, "status": status, "kind": "feature"}
    d.update(kw)
    return d


def _cleanup(n, status="planned"):
    return _it(n, "Clean-up before the version", status, kind="cleanup")


def _step(it, its, monkeypatch, usage_note=""):
    monkeypatch.setattr(usage, "warning_note", lambda: usage_note)
    return tools_building._ideas_step(it, its)


def test_middle_iteration_gives_no_ideas(monkeypatch):
    its = [_it(1, "A", "done"), _it(2, "B", "planned"), _cleanup(3)]
    assert IDEAS not in _step(its[0], its, monkeypatch)
    its = [_it(1, "A", "done"), _it(2, "B", "done"), _cleanup(3)]
    assert IDEAS not in _step(its[1], its, monkeypatch)


def test_last_iteration_cleanup_gives_ideas(monkeypatch):
    its = [_it(1, "A", "done"), _it(2, "B", "done"), _cleanup(3, "done")]
    out = _step(its[2], its, monkeypatch)
    assert IDEAS in out and "idea" in out.lower()


def test_cleanup_turned_off_last_planned_iteration_gives_ideas(monkeypatch):
    its = [_it(1, "A", "done"), _it(2, "B", "planned"), _it(3, "C", "planned")]
    assert IDEAS not in _step(its[0], its, monkeypatch)
    its = [_it(1, "A", "done"), _it(2, "B", "done"), _it(3, "C", "planned")]
    assert IDEAS not in _step(its[1], its, monkeypatch)
    its = [_it(1, "A", "done"), _it(2, "B", "done"), _it(3, "C", "done")]
    assert IDEAS in _step(its[2], its, monkeypatch)


def test_plan_extended_after_old_last_one(monkeypatch):
    # old plan finished (ideas then), then two new iterations were added
    its = [_it(1, "A", "done"), _cleanup(2, "done"), _it(3, "New 1", "planned"), _it(4, "New 2", "planned")]
    its[2]["status"] = "done"
    assert IDEAS not in _step(its[2], its, monkeypatch)       # new middle one
    its[3]["status"] = "done"
    assert IDEAS in _step(its[3], its, monkeypatch)           # new last one


def test_high_plan_usage_on_last_iteration_gives_no_ideas_request(monkeypatch):
    its = [_it(1, "A", "done"), _cleanup(2, "done")]
    out = _step(its[1], its, monkeypatch, usage_note="[App] Plan usage is high: 5-hour: 90% used")
    assert IDEAS not in out


def test_existing_or_already_done_iteration_gives_no_ideas(monkeypatch):
    its = [_it(1, "A", "done", already_done=True)]
    assert IDEAS not in _step(its[0], its, monkeypatch)
    its = [_it(1, "A", "done", existing=True)]
    assert IDEAS not in _step(its[0], its, monkeypatch)
