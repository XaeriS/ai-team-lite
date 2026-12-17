"""CR-11: the status always matches the real work (server side: Engine.project_detail_state)."""
from types import SimpleNamespace

from app import engine as engine_mod, projects
from app.events import EventHub
from fakeclaude import FakeClient, say

WORKING_KINDS = {"planning", "developing", "testing", "reviewing"}


def _engine():
    hub = EventHub(projects.history_file)
    return engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, lambda i, p, c: iter(())))


def _sess(busy=False, background=False, working=()):
    team = [{"name": n, "kind": "worker", "status": "working" if n in working else "idle", "task": "", "last": ""}
            for n in ("Developer", "Tester", "Reviewer")]
    team.insert(0, {"name": "Fred", "kind": "lead", "status": "working" if busy else "idle", "task": "", "last": ""})
    return SimpleNamespace(busy=busy, background=background, turn_started=None, team_snapshot=lambda: team)


def _setup(isolated, **sess_kw):
    p = projects.create("State")
    eng = _engine()
    if sess_kw is not None:
        eng.sessions[p["slug"]] = _sess(**sess_kw)
    return eng, p["slug"]


def test_busy_turn_with_tester_working_is_testing(isolated):
    eng, slug = _setup(isolated, busy=True, working=("Tester",))
    assert eng.project_detail_state(slug) == "testing"


def test_busy_turn_with_developer_working_is_developing(isolated):
    eng, slug = _setup(isolated, busy=True, working=("Developer",))
    assert eng.project_detail_state(slug) == "developing"


def test_busy_turn_with_reviewer_working_is_reviewing(isolated):
    eng, slug = _setup(isolated, busy=True, working=("Reviewer",))
    assert eng.project_detail_state(slug) == "reviewing"


def test_busy_turn_without_worker_is_planning(isolated):
    eng, slug = _setup(isolated, busy=True)
    assert eng.project_detail_state(slug) == "planning"


def test_working_kinds_all_count_as_working(isolated):
    eng, slug = _setup(isolated, busy=True, working=("Tester",))
    assert eng.project_detail_state(slug) in WORKING_KINDS
    assert eng.project_state(slug) == "working"      # the old function keeps working


def test_test_run_started_by_a_tool_between_turns_is_testing_not_idle(isolated):
    eng, slug = _setup(isolated)                       # no turn is busy
    assert eng.project_detail_state(slug) == "idle"
    eng.mark_tests_running(slug)
    assert eng.project_detail_state(slug) == "testing"
    eng.unmark_tests_running(slug)
    assert eng.project_detail_state(slug) == "idle"


def test_two_overlapping_test_runs_stay_testing_until_both_end(isolated):
    eng, slug = _setup(isolated)
    eng.mark_tests_running(slug)
    eng.mark_tests_running(slug)
    eng.unmark_tests_running(slug)
    assert eng.project_detail_state(slug) == "testing"
    eng.unmark_tests_running(slug)
    assert eng.project_detail_state(slug) == "idle"


def test_unmark_without_mark_is_harmless(isolated):
    eng, slug = _setup(isolated)
    eng.unmark_tests_running(slug)
    assert eng.project_detail_state(slug) == "idle"


def test_paused_wins_even_if_a_turn_is_busy(isolated):
    eng, slug = _setup(isolated, busy=True, working=("Developer",))
    projects.update(slug, paused=True)
    assert eng.project_detail_state(slug) == "paused"


def test_limit_timer_is_limit(isolated):
    eng, slug = _setup(isolated)
    eng.limit_timers[slug] = (None, None, None)
    assert eng.project_detail_state(slug) == "limit"


def test_nothing_running_and_all_iterations_done_is_completed(isolated):
    eng, slug = _setup(isolated)
    projects.update(slug, phase="review", iterations=[{"n": 1, "name": "a", "status": "done"}])
    assert eng.project_detail_state(slug) == "completed"


def test_nothing_running_with_work_left_is_idle(isolated):
    eng, slug = _setup(isolated)
    projects.update(slug, phase="execute", iterations=[{"n": 1, "name": "a", "status": "planned"}])
    assert eng.project_detail_state(slug) == "idle"


def test_accepts_a_project_dict(isolated):
    eng, slug = _setup(isolated)
    assert eng.project_detail_state(slug, projects.load(slug)) == "idle"


def test_work_overview_rows_expose_detail(isolated):
    eng, slug = _setup(isolated)
    eng.mark_tests_running(slug)
    row = next(r for r in eng.work_overview() if r["slug"] == slug)
    assert row["detail"] == "testing"
    assert row["state"] in ("working", "idle") and "state" in row
