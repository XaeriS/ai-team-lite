"""V2-6: an approval card left open when the app closes can be answered after the restart."""
import time

import pytest

from app import engine as engine_mod, projects, secrets_store, settings
from app.events import EventHub
from fakeclaude import FakeClient

PUSH = {"command": "git push origin main", "description": "Publish"}


def _wait(cond, secs=10):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.03)
    return False


@pytest.fixture
def left_open(isolated):
    """A project whose 'git push' card was open when the app closed, and the engine after the restart."""
    secrets_store.set_secret("anthropic_api_key", "sk-ant-x")
    settings.save({"setup_complete": True})
    slug = projects.create("Restart")["slug"]
    done = []

    async def script(i, prompt, c):
        for inp in getattr(c, "todo", [PUSH]):
            ok, _, msgs, _ = await c.use_tool("Bash", dict(inp))
            done.append((inp["command"], ok))
            for m in msgs:
                yield m

    def start(todo):
        def factory(o):
            c = FakeClient(o, script)
            c.todo = todo
            return c
        hub = EventHub(projects.history_file)
        return hub, engine_mod.Engine(hub, client_factory=factory)
    hub, eng = start([PUSH])
    eng.send_message(slug, "go")
    assert _wait(lambda: eng.pending_for(slug))
    card = next(iter(eng.pending_for(slug)))
    eng.shutdown()
    done.clear()
    yield slug, card, start, done


def _status(hub, slug, card):
    return next(e for e in hub.history(slug) if e.get("id") == card)["status"]


def test_yes_after_a_restart_runs_that_action_once(left_open):
    slug, card, start, done = left_open
    hub, eng = start([{**PUSH, "description": "worded differently"}, PUSH])
    assert _status(hub, slug, card) == "pending"
    assert eng.respond(card, {"approved": True}) and not eng.respond(card, {"approved": True}), "one answer only"
    assert _wait(lambda: eng.pending_for(slug)), "the second push asks again"
    assert done == [("git push origin main", True)] and _status(hub, slug, card) == "approved"
    eng.shutdown()


def test_yes_does_not_cover_another_command(left_open):
    slug, card, start, done = left_open
    hub, eng = start([{"command": "git push --force origin main"}])
    assert eng.respond(card, {"approved": True})
    assert _wait(lambda: eng.pending_for(slug)) and done == []
    eng.shutdown()


def test_no_after_a_restart_tells_fred(left_open):
    slug, card, start, done = left_open
    hub, eng = start([])
    assert eng.respond(card, {"approved": False, "note": "not today"})
    assert _wait(lambda: FakeClient.instances[-1].prompts and not eng.is_busy(slug))
    prompt = FakeClient.instances[-1].prompts[-1]
    assert "DECLINED" in prompt and "not today" in prompt and "git push origin main" in prompt
    assert not eng.session(slug).grants
    eng.shutdown()


def test_asking_the_same_again_replaces_the_old_card_and_old_cards_expire(left_open, monkeypatch):
    slug, card, start, done = left_open
    hub, eng = start([PUSH])
    ev = next(e for e in hub.history(slug) if e.get("id") == card)
    assert eng.answerable(ev) and not eng.answerable({**ev, "ts": ev["ts"] - 25 * 3600})
    eng.send_message(slug, "continue")
    assert _wait(lambda: eng.pending_for(slug)) and _status(hub, slug, card) == "expired"
    eng.shutdown()
