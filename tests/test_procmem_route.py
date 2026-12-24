"""CR-9: GET /api/memory. Interface the tests expect: the route answers
{at, total_mb, app_mb, unreadable, projects: [{slug, name, total_mb, engine_mb, tests_mb, other_mb}]}.
It takes its figures from procmem.snapshot() (replaced here by a fake) and reuses a snapshot younger than 10 seconds.
The clock used for that age is procmem._now() (a function returning epoch seconds), replaced here too."""
import http.client
import json
import threading

import pytest

from app import engine as engine_mod
from app import procmem, projects
from app.events import EventHub
from app.server import App, serve
from fakeclaude import FakeClient, say


@pytest.fixture()
def srv(isolated, monkeypatch):
    clock = {"t": 1000.0}
    calls = []
    slug = projects.create("Memory Route")["slug"]

    def fake_snapshot(*a, **k):
        # F-24: the 60 s "memory" loop of a server another test left running calls this module function too
        if threading.current_thread().name != "memory":
            calls.append(clock["t"])
        return {"total_mb": 700 + len(calls), "app_mb": 200, "unreadable": 1,
                "projects": [{"slug": slug, "total_mb": 500 + len(calls), "engine_mb": 150,
                              "tests_mb": 300, "other_mb": 50}]}
    monkeypatch.setattr(procmem, "snapshot", fake_snapshot, raising=False)
    monkeypatch.setattr(procmem, "_now", lambda: clock["t"], raising=False)

    async def hello(i, prompt, c):
        yield say("hi")
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, hello))
    app = App(engine=eng, hub=hub)
    httpd, url = serve(app)
    port = httpd.server_address[1]

    def call(path="/api/memory", token=True):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": "127.0.0.1"}
        if token:
            headers["X-Token"] = app.token
        conn.request("GET", path, headers=headers)
        r = conn.getresponse()
        data = r.read()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data
    yield type("S", (), {"call": call, "clock": clock, "calls": calls})
    eng.shutdown()
    httpd.shutdown()


def test_cr9_route_needs_the_token(srv):
    assert srv.call(token=False)[0] == 403


def test_cr9_route_answer_shape(srv):
    status, d = srv.call()
    assert status == 200
    assert {"at", "total_mb", "app_mb", "unreadable", "projects"} <= set(d)
    row = d["projects"][0]
    assert {"slug", "name", "total_mb", "engine_mb", "tests_mb", "other_mb"} <= set(row)
    assert row["name"] == "Memory Route" and row["tests_mb"] == 300
    assert d["app_mb"] == 200 and d["unreadable"] == 1


def test_cr9_snapshot_younger_than_10_seconds_is_reused(srv):
    srv.call()
    srv.clock["t"] += 9
    srv.call()
    assert len(srv.calls) == 1


def test_cr9_snapshot_older_than_10_seconds_is_retaken(srv):
    _, first = srv.call()
    srv.clock["t"] += 11
    _, second = srv.call()
    assert len(srv.calls) == 2 and second["total_mb"] != first["total_mb"]


def test_f24_memory_loop_ends_with_the_app(srv):
    """F-24: the background snapshot loop stops once the app closes, instead of reading forever."""
    cache = procmem.Cache()
    t = threading.Thread(target=cache.loop, kwargs={"every": 0.01, "done": lambda: True}, name="memory-test")
    t.start()
    t.join(5)
    assert not t.is_alive() and srv.calls == [] and cache.last() is None
