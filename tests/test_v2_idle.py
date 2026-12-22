"""2.0: an engine without work gives its memory back; the next message goes on in the same conversation."""
import time

import pytest

from app import engine as engine_mod, engine_const as const, projects, winhelpers
from app.events import EventHub
from test_v100 import FakeClient, _bg_project, _wait, say


class Client(FakeClient):
    async def disconnect(self):
        self.gone = True


@pytest.fixture
def talked(isolated):
    slug, made = _bg_project("Quiet"), []

    async def script(i, prompt, c):
        yield say("Done.")

    def factory(o):
        made.append(Client(o, script))
        return made[-1]
    eng = engine_mod.Engine(EventHub(projects.history_file), client_factory=factory)
    eng.send_message(slug, "hello")
    assert _wait(lambda: made and not eng.session(slug).busy and eng.session(slug).turn_ended)
    projects.update(slug, session_id="conversation-1")
    yield eng, slug, eng.session(slug), made
    eng.shutdown()


def test_an_idle_engine_closes_and_the_conversation_goes_on(talked):
    eng, slug, sess, made = talked
    now = time.time()
    eng.watch_check(slug, now=now + const.IDLE_CLOSE - 60)
    time.sleep(0.2)
    assert sess.client is made[0]                                  # not yet
    eng.watch_check(slug, now=now + const.IDLE_CLOSE + 60)
    assert _wait(lambda: sess.client is None) and made[0].gone
    eng.send_message(slug, "and now this")
    assert _wait(lambda: len(made) == 2 and not sess.busy)
    assert made[1].options.resume == "conversation-1"


def test_a_paused_project_gives_its_memory_back_too(talked):
    eng, slug, sess, made = talked
    projects.update(slug, paused=True)
    eng.watch_check(slug, now=time.time() + const.IDLE_CLOSE + 60)
    assert _wait(lambda: sess.client is None)


@pytest.mark.parametrize("why", ["busy", "worker", "message waiting", "program running"])
def test_an_engine_that_is_needed_stays(talked, monkeypatch, why):
    eng, slug, sess, made = talked
    if why == "busy":
        sess.busy = True
    elif why == "worker":
        sess.background["x"] = {"card": "c", "label": "Reviewer", "started": time.time()}
    elif why == "message waiting":
        sess.pending_kickoff = "go on"
    else:
        monkeypatch.setattr(winhelpers, "engine_runs_programs", lambda folder: True)
    eng._close_idle(sess, time.time() + const.IDLE_CLOSE + 60)
    time.sleep(0.5)
    assert sess.client is made[0]
    sess.busy, sess.pending_kickoff = False, None
    sess.background.clear()


def test_only_the_last_chats_stay_in_memory(isolated):
    hub = EventHub(projects.history_file)
    slugs = [_bg_project(f"Chat {i}") for i in range(5)]
    for s in slugs:
        hub.publish(s, {"type": "notice", "text": s})
        assert hub.history(s)[-1]["text"] == s
    assert list(hub._parsed) == slugs[-3:] and hub.history(slugs[0])[-1]["text"] == slugs[0]
