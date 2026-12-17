"""CR-12: long steps (the full test run inside commit_iteration, test runs) show progress and are not interrupted
by "Wake Fred up" or the automatic 5-minute nudge (server side)."""
import asyncio
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import engine as engine_mod, projects, tools_building
from app.events import EventHub
from fakeclaude import FakeClient

APP = Path(__file__).resolve().parents[1] / "app"


def _engine():
    hub = EventHub(projects.history_file)
    return engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, lambda i, p, c: iter(())))


def _busy_sess(slug):
    calls = []
    client = SimpleNamespace(interrupt=lambda: calls.append("interrupt"))
    sess = SimpleNamespace(slug=slug, persona="Fred", busy=True, background={}, bg_reports=[], turn_started=time.time() - 60,
                           last_activity=time.time() - 400, client=client, user_stopped=False,
                           watch={"since": 0.0, "noted": 0.0, "stuck": None},
                           auto_help={"times": [], "wake_at": 0.0, "restart_at": 0.0},
                           team_snapshot=lambda: [], running_now=lambda: [])
    return sess, calls


def _setup(isolated):
    p = projects.create("Long")
    eng = _engine()
    sess, calls = _busy_sess(p["slug"])
    eng.sessions[p["slug"]] = sess
    scheduled = []
    eng.loop = SimpleNamespace(call_soon_threadsafe=lambda f, *a: scheduled.append(f),
                               create_task=lambda c: scheduled.append(c))
    return eng, p["slug"], sess, scheduled


# ---- check 1: the long-step record -------------------------------------------------------------------------------

def test_no_long_step_by_default(isolated):
    eng, slug, *_ = _setup(isolated)
    assert eng.long_step(slug) is None


def test_begin_sets_label_and_start_time_end_clears(isolated):
    eng, slug, *_ = _setup(isolated)
    t0 = time.time()
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    ls = eng.long_step(slug)
    assert ls["label"] == "Running the tests, about 5 minutes"
    assert t0 - 1 <= ls["started"] <= time.time() + 1
    eng.end_long_step(slug)
    assert eng.long_step(slug) is None


def test_end_without_begin_is_harmless(isolated):
    eng, slug, *_ = _setup(isolated)
    eng.end_long_step(slug)
    assert eng.long_step(slug) is None


def test_long_step_is_per_project(isolated):
    eng, slug, *_ = _setup(isolated)
    eng.begin_long_step(slug, "x")
    assert eng.long_step("another-project") is None


def test_work_overview_rows_expose_long_step(isolated):
    eng, slug, *_ = _setup(isolated)
    row = next(r for r in eng.work_overview() if r["slug"] == slug)
    assert "long_step" in row and row["long_step"] is None
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    row = next(r for r in eng.work_overview() if r["slug"] == slug)
    assert row["long_step"]["label"] == "Running the tests, about 5 minutes"


def test_server_state_and_project_view_carry_long_step():
    src = (APP / "server.py").read_text(encoding="utf-8")
    assert src.count('"long_step"') >= 2          # the project list entry and the single-project view
    assert "engine.long_step(" in src


def _fake_session(eng, slug, fn_result=None, raises=None):
    async def run_blocking(fn, *a):
        assert eng.long_step(slug) is not None, "the long step must be set while the run is in progress"
        if raises:
            raise raises
        return fn(*a)
    return SimpleNamespace(engine=eng, slug=slug, run_blocking=run_blocking)


def test_marked_sets_long_step_during_the_run_and_clears_after(isolated):
    eng, slug, *_ = _setup(isolated)
    sess = _fake_session(eng, slug)
    assert asyncio.run(tools_building._marked(sess, lambda: 42)) == 42
    assert eng.long_step(slug) is None


def test_long_step_older_than_the_test_limit_is_ignored(isolated):
    from app import testrun
    eng, slug, *_ = _setup(isolated)
    eng.begin_long_step(slug, "x")
    eng.long_steps[slug]["started"] = time.time() - testrun.full_timeout() - 30
    assert eng.long_step(slug) is not None            # still inside the limit + 60 s
    eng.long_steps[slug]["started"] = time.time() - testrun.full_timeout() - 120
    assert eng.long_step(slug) is None                # stuck thread: no longer hides a hang


def test_marked_label_uses_the_real_time_limit(isolated):
    from app import testrun
    eng, slug, *_ = _setup(isolated)
    seen = []
    sess = _fake_session(eng, slug)
    orig = sess.run_blocking

    async def spy(fn, *a):
        seen.append(eng.long_step(slug)["label"])
        return await orig(fn, *a)
    sess.run_blocking = spy
    asyncio.run(tools_building._marked(sess, lambda: 1))
    assert seen[0] == f"Running the tests, up to {testrun.full_timeout() // 60} minutes"


def test_marked_resets_last_activity_when_the_step_ends(isolated):
    eng, slug, *_ = _setup(isolated)
    sess = _fake_session(eng, slug)
    sess.last_activity = time.time() - 1500
    asyncio.run(tools_building._marked(sess, lambda: 1))
    assert time.time() - sess.last_activity < 5


def test_marked_clears_long_step_even_when_the_run_raises(isolated):
    eng, slug, *_ = _setup(isolated)
    sess = _fake_session(eng, slug, raises=RuntimeError("boom"))
    with pytest.raises(RuntimeError):
        asyncio.run(tools_building._marked(sess, lambda: 1))
    assert eng.long_step(slug) is None
    assert slug not in eng.tests_running


# ---- check 2: wake-up never interrupts a long step ---------------------------------------------------------------

def test_wake_during_long_step_does_not_interrupt(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    result = eng.wake(slug)
    assert scheduled == [], "the running turn must not be interrupted"
    assert eng.queued.get(slug, []) == []
    assert "running" in str(result).lower()
    assert eng.long_step(slug) is not None


def test_wake_during_long_step_tells_the_user_it_is_still_running(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    seen = []
    eng.hub.publish = lambda s, ev, *a, **k: seen.append(ev)
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    eng.wake(slug)
    assert any("still running" in str(e.get("text", "")).lower() for e in seen), seen


def test_automatic_nudge_during_long_step_does_not_interrupt(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    eng._auto_wake(sess, 5, [], time.time())
    assert scheduled == []
    assert eng.queued.get(slug, []) == []


def test_watchdog_stuck_check_during_long_step_does_not_interrupt(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    eng.begin_long_step(slug, "Running the tests, about 5 minutes")
    eng.watch_check(slug, now=time.time() + 3600)
    assert scheduled == []
    assert eng.queued.get(slug, []) == []


def test_wake_without_long_step_still_interrupts_a_busy_turn(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    assert eng.wake(slug) == "queued"
    assert len(scheduled) == 1
    assert len(eng.queued[slug]) == 1


def test_wake_after_the_long_step_ended_interrupts_as_before(isolated):
    eng, slug, sess, scheduled = _setup(isolated)
    eng.begin_long_step(slug, "x")
    eng.end_long_step(slug)
    assert eng.wake(slug) == "queued"
    assert len(scheduled) == 1
