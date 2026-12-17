"""REQ-11 (Work keeps moving): 3 minutes quiet -> a "still working" line; 5 minutes -> wake Fred, then restart the
step, then ask the user; never while a question waits; a reached plan limit resumes after the reset."""
import time

from app import engine as engine_mod, projects, secrets_store, settings
from app.events import EventHub
from fakeclaude import FakeClient


def _setup():
    secrets_store.set_secret("anthropic_api_key", "sk-ant-x")
    settings.save({"setup_complete": True})
    p = projects.create("Req11")
    projects.update(p["slug"], plan_approved=True, architecture_approved=True, phase="execute")
    return p["slug"]


def _engine(slug):
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    sess = eng.session(slug)
    sess.busy = True
    sess.turn_started = time.time()
    return hub, eng, sess


def test_req11_three_minutes_quiet_says_what_runs(isolated):
    slug = _setup()
    hub, eng, sess = _engine(slug)
    now = time.time()
    sess.last_activity = now - 185
    assert eng.watch_check(slug, now=now)["state"] == "quiet"
    assert [e for e in hub.history(slug) if e["type"] == "watch"][-1]["text"].startswith("Still working")
    eng.shutdown()


def test_req11_five_minutes_wakes_then_restarts_then_asks_the_user(isolated, monkeypatch):
    slug = _setup()
    hub, eng, sess = _engine(slug)
    restarts = []
    monkeypatch.setattr(eng, "restart_step", lambda s: restarts.append(s) or "started")
    t0 = time.time()
    sess.last_activity = t0 - 305
    assert eng.watch_check(slug, now=t0)["auto"] == "wake"
    assert eng.queued[slug], "Fred is woken with a note"
    assert eng.watch_check(slug, now=t0 + 310)["auto"] == "restart" and restarts == [slug]
    sess.last_activity = t0 + 310
    found = eng.watch_check(slug, now=t0 + 640)
    assert found["state"] == "stuck" and found["auto"] is None and restarts == [slug]   # now the user decides
    eng.shutdown()


def test_req11_never_nudges_while_a_question_waits(isolated):
    slug = _setup()
    hub, eng, sess = _engine(slug)
    sess.last_activity = time.time() - 1000
    eng.pending["q"] = (None, slug, "approval")
    assert eng.watch_check(slug)["state"] == "waiting"
    assert not [e for e in hub.history(slug) if e["type"] in ("stuck", "watch")]
    eng.pending.clear()
    eng.shutdown()


def test_req11_plan_limit_waits_and_resumes_after_the_reset(isolated):
    slug = _setup()
    hub, eng, sess = _engine(slug)
    resets = time.time() + 3600
    eng.on_limit(slug, {"type": "five_hour", "resets_at": resets, "label": "5-hour limit"})
    card = [e for e in hub.history(slug) if e["type"] == "limit"][-1]
    assert card["status"] == "waiting" and card["auto"] is True and card["continue_at"] >= resets
    assert slug in eng.limit_timers, "work is held until the reset"
    eng.shutdown()
