"""CR-10: the full-suite time limit is a setting (default 20 minutes), short runs keep 300 s, the timeout message
tells the agent what to do, and the setting is saved by POST /api/settings (integer 5..240). Written BEFORE the code."""
import asyncio
import http.client
import json
import sys

import pytest

from app import engine as engine_mod, iterations, projects, secrets_store, settings, testrun, tools
from app.events import EventHub
from app.server import App, serve
from fakeclaude import FakeClient


def test_default_is_20_minutes_and_short_runs_keep_300():
    assert settings.load()["full_test_timeout_min"] == 20
    assert testrun.full_timeout() == 1200
    assert testrun.SHORT_TIMEOUT == 300


def test_full_timeout_follows_setting_and_is_clamped():
    settings.save({"full_test_timeout_min": 30})
    assert testrun.full_timeout() == 1800
    settings.save({"full_test_timeout_min": 1})
    assert testrun.full_timeout() == 5 * 60
    settings.save({"full_test_timeout_min": 9999})
    assert testrun.full_timeout() == 240 * 60
    settings.save({"full_test_timeout_min": "garbage"})
    assert testrun.full_timeout() == 1200


@pytest.fixture()
def env(isolated, monkeypatch):
    secrets_store.set_secret("anthropic_api_key", "sk-ant-x")
    settings.save({"setup_complete": True, "full_test_timeout_min": 7})
    slug = projects.create("T")["slug"]
    projects.update(slug, plan_approved=True, architecture_approved=True, phase="execute")
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    sess = eng.session(slug)
    _, chosen = tools.build_server(sess)
    seen = []
    monkeypatch.setattr(iterations, "run_tests",
                        lambda cmd, cwd, timeout=300, label="tests": (seen.append(timeout) or (True, "ok")))
    h = {t.name: t.handler for t in chosen}

    def call(name, args):
        return asyncio.run_coroutine_threadsafe(h[name](args), eng.loop).result(20)
    yield type("E", (), {"slug": slug, "call": call, "seen": seen})
    eng.shutdown()


def test_run_tests_scope_all_uses_the_full_limit(env):
    env.call("run_tests", {"test_command": "python -m pytest -q", "scope": "all"})
    assert env.seen == [7 * 60]


def test_run_tests_scope_affected_keeps_300(env):
    env.call("run_tests", {"test_command": "python -m pytest -q", "scope": "affected"})
    assert env.seen == [300]


def test_commit_iteration_uses_the_full_limit(env, monkeypatch):
    got = []
    monkeypatch.setattr(iterations, "run_tests", lambda cmd, cwd, timeout=300, label="tests": (
        got.append(timeout) or (False, "boom")))
    monkeypatch.setattr(iterations, "load", lambda slug: [{"n": 1, "name": "x", "status": "building"}])
    monkeypatch.setattr(iterations, "_save", lambda *a, **k: None)
    iterations.commit(env.slug, 1, "s", "python -m pytest -q")
    assert got and got[0] == 7 * 60


def test_timeout_message_tells_the_agent_what_to_do(tmp_path, monkeypatch):
    real = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**real, "tests_hidden_desktop": False})
    from app import sandbox
    monkeypatch.setattr(sandbox, "enabled", lambda: False)
    ok, out = testrun.run(f'"{sys.executable}" -c "import time; time.sleep(20)"', tmp_path, timeout=2)
    assert ok is False
    assert "Do not run the tests from a shell" in out


def _serve():
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    app = App(engine=eng, hub=hub)
    httpd, _ = serve(app)
    port = httpd.server_address[1]

    def call(method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        c.request(method, path, json.dumps(body) if body is not None else None,
                  {"Content-Type": "application/json", "Host": "127.0.0.1", "X-Token": app.token})
        r = c.getresponse(); raw = r.read()
        return r.status, (json.loads(raw) if raw else {})
    return app, httpd, call


def test_setting_saved_by_route_and_bad_values_refused():
    app, httpd, call = _serve()
    try:
        assert call("POST", "/api/settings", {"full_test_timeout_min": 45})[0] == 200
        assert settings.load()["full_test_timeout_min"] == 45
        for bad in (4, 241, "x", 2.5, True):
            status, data = call("POST", "/api/settings", {"full_test_timeout_min": bad})
            assert status == 400 and data.get("error"), f"accepted {bad!r}"
            assert settings.load()["full_test_timeout_min"] == 45
    finally:
        app.engine.shutdown(); httpd.shutdown()
