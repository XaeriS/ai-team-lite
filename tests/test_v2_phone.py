"""2.0 iteration 7 (V2-8): nothing sent to the phone is lost, after a restart or without internet."""
import asyncio
import json
import time

import pytest

from app import engine as engine_mod, phone_outbox, projects, secrets_store, settings, telegram
from app.events import EventHub
from test_v100 import FakeTelegram, _bg_project, _press, _wait
from helpers_v2_phone import CARD, buttons


class Net(FakeTelegram):
    """A Telegram that can be unplugged (down), or refuse one message (refuse: a word in it)."""

    def __init__(self):
        super().__init__()
        self.down, self.refuse, self.tries = False, "", 0

    def __call__(self, token, method, params, timeout=15):
        if method in ("sendMessage", "editMessageText"):
            self.tries += 1
        if self.down:
            raise telegram.TelegramError("Could not reach Telegram (unplugged).")
        if self.refuse and self.refuse in params.get("text", ""):
            raise telegram.TelegramError("Telegram answered with error 400.", 400)
        return super().__call__(token, method, params, timeout)


class App:
    """One run of the app. The projects on disk and the phone stay when it ends."""

    def __init__(self, net):
        self.hub = EventHub(projects.history_file)
        self.eng = engine_mod.Engine(self.hub, client_factory=lambda o: None)
        self.phone = telegram.Bridge(self.eng, api=net)

    def ask(self, slug, kind="approval", payload=CARD):
        return asyncio.run_coroutine_threadsafe(self.eng.session(slug).ask_user(kind, dict(payload)), self.eng.loop)

    def close(self):
        self.eng.shutdown()
        self.phone.stop()


@pytest.fixture
def net(isolated, monkeypatch):
    monkeypatch.setattr(telegram, "MAX_WAIT", 0.1)   # the real waits (2 to 30 s) are checked on their own below
    secrets_store.set_secret("telegram_bot_token", "123:abc")
    settings.save({"telegram_chat_id": 4242})
    return Net()


def _saved(slug):
    return json.loads(phone_outbox.file_of(slug).read_text(encoding="utf-8"))


def test_card_survives_a_restart_with_a_new_link(net, monkeypatch):
    slug = _bg_project("Again")
    one = App(net)
    one.ask(slug)
    assert _wait(lambda: net.sent and _saved(slug)["items"][0]["mid"])
    old = buttons(net.sent[0])[0]
    one.close()
    time.sleep(0.2)
    assert not net.edits, "closing the app is not an answer"

    two = App(net)
    told = []
    monkeypatch.setattr(two.eng, "send_message", lambda s, text, hidden=False: told.append(text) or "started")
    two.phone.start()
    assert _wait(lambda: len(net.sent) == 2 and net.edits)
    assert "Sent again" in net.sent[1]["text"] and "pip install rich" in net.sent[1]["text"]
    assert net.edits[0]["message_id"] == 101 and "moved to a newer message" in net.edits[0]["text"]
    new = buttons(net.sent[1])[0]
    assert new != old
    _press(two.phone, old)
    assert net.answers[-1]["text"] == "This request moved. Please use the newest message." and not told
    _press(two.phone, new)
    assert net.answers[-1]["text"] == "Sent to Fred." and len(told) == 1 and "APPROVED" in told[0]
    card = next(e for e in two.hub.history(slug) if e["type"] == "approval")
    assert card["status"] == "approved"
    _press(two.phone, new)
    assert len(told) == 1, "one yes is one yes"
    assert _wait(lambda: not _saved(slug)["items"])
    two.close()

    three = App(net)   # nothing is open any more: a third start is silent
    three.phone.start()
    time.sleep(0.3)
    assert len(net.sent) == 2
    three.close()


def test_question_from_before_a_restart_is_closed_plainly(net):
    """Only approvals can be answered after a restart (V2-6): a question is closed on the phone and Fred asks again."""
    slug = _bg_project("Question")
    one = App(net)
    one.ask(slug, "choice", {"title": "Blue or red?", "options": ["Blue", "Red"]})
    assert _wait(lambda: net.sent and _saved(slug)["items"][0]["mid"])
    one.close()
    two = App(net)
    two.phone.start()
    assert _wait(lambda: net.edits and "Fred asks again" in net.edits[-1]["text"])
    assert len(net.sent) == 1
    two.ask(slug, "choice", {"title": "Blue or red?", "options": ["Blue", "Red"]})
    assert _wait(lambda: len(net.sent) == 2)
    _press(two.phone, buttons(net.sent[0])[0])
    assert "moved" in net.answers[-1]["text"]
    two.close()


def test_step_restart_moves_the_card(net):
    slug = _bg_project("Step")
    app = App(net)
    fut = app.ask(slug)
    assert _wait(lambda: net.sent)
    app.eng._interrupt(slug)
    assert fut.result(5)["cancelled"]
    assert _wait(lambda: net.edits and "the step was stopped" in net.edits[-1]["text"])
    again = app.ask(slug)
    assert _wait(lambda: len(net.sent) == 2)
    _press(app.phone, buttons(net.sent[0])[0])
    assert "moved" in net.answers[-1]["text"] and not again.done()
    _press(app.phone, buttons(net.sent[1])[0])
    assert again.result(5)["approved"] is True
    app.close()


def test_nothing_is_lost_without_internet(net):
    slug = _bg_project("Offline")
    app = App(net)
    net.down = True
    first, second = app.ask(slug), app.ask(slug, payload={**CARD, "title": "Second", "grant": "g2"})
    assert _wait(lambda: len(app.phone.cards) == 2)
    app.eng.notify("limit", slug=slug, text="The limit was reached.")
    assert _wait(lambda: net.tries >= 3)
    st = app.phone.status()
    assert st["waiting"] == 3 and "unplugged" in st["problem"] and not net.sent
    app.eng.respond(next(iter(app.phone.cards)), {"approved": True})   # answered at the PC meanwhile
    assert first.result(5)["approved"]
    net.down = False
    assert _wait(lambda: len(net.sent) == 2)
    time.sleep(0.3)
    assert [("Second" in m["text"], "limit" in m["text"]) for m in net.sent] == [(True, False), (False, True)]
    assert app.phone.status()["waiting"] == 0 and not app.phone.status()["problem"]
    net.down = True   # an answer at the PC while the phone cannot be reached: the message is changed later
    app.eng.respond(next(iter(app.phone.cards)), {"approved": False})
    assert second.result(5)["approved"] is False
    time.sleep(0.2)
    net.down = False
    assert _wait(lambda: net.edits and "Answered at the PC" in net.edits[-1]["text"])
    app.close()


def test_unsent_card_goes_out_after_a_restart(net):
    slug = _bg_project("Both")
    net.down = True
    one = App(net)
    one.ask(slug)
    one.eng.notify("finished", slug=slug, text="iteration 1 is finished.")
    assert _wait(lambda: net.tries)
    one.close()
    net.down = False
    two = App(net)
    two.phone.start()
    assert _wait(lambda: len(net.sent) == 2)
    time.sleep(0.2)
    assert len(net.sent) == 2 and not net.edits
    assert any("iteration 1 is finished" in m["text"] for m in net.sent) and any("pip install" in m["text"] for m in net.sent)
    two.close()


def test_one_refused_message_does_not_block_the_others(net):
    slug = _bg_project("Refused")
    net.refuse = "Bad one"
    app = App(net)
    app.ask(slug, payload={**CARD, "title": "Bad one", "grant": "b"})
    app.ask(slug, payload={**CARD, "title": "Good one", "grant": "g"})
    assert _wait(lambda: net.sent and "Good one" in net.sent[-1]["text"])
    app.close()


def test_waits_grow_but_never_pass_30_seconds(isolated, monkeypatch):
    secrets_store.set_secret("telegram_bot_token", "123:abc")
    settings.save({"telegram_chat_id": 4242})
    net = Net()
    net.down = True
    app = App(net)
    waits = []

    class Back:
        def wait(self, s):
            waits.append(s)
            time.sleep(0.01)
            return len(waits) >= 7 and app.phone.stop_event.set()

        clear = set = lambda self: None
    app.phone.back = Back()
    app.ask(_bg_project("Waits"))
    assert _wait(lambda: len(waits) >= 7)
    assert waits[:7] == [2, 4, 8, 16, 30, 30, 30]
    app.close()


def test_only_what_needs_the_owner(net):
    slug = _bg_project("Few")
    app = App(net)
    app.eng.notify("limit", slug=slug, text="The limit was reached.")
    assert _wait(lambda: len(net.sent) == 1 and _saved(slug)["items"][0]["mid"])
    app.eng.notify("resumed", slug=slug, text="The usage limit has reset: the work continues.")
    assert _wait(lambda: net.edits and "has reset" in net.edits[-1]["text"])
    app.eng.notify("stuck", slug=slug, card_id="s1", text="Nothing has moved for 5 minutes.")
    assert _wait(lambda: len(net.sent) == 2 and _saved(slug)["items"][0]["mid"])
    app.eng.notify("unstuck", slug=slug, card_id="s1", text="Work started moving again.")
    assert _wait(lambda: "moving again" in net.edits[-1]["text"])
    assert len(net.sent) == 2, "good news changes the old message, it does not ring the phone"
    app.close()


def test_high_risk_stays_at_the_pc_even_with_an_old_button(net):
    slug = _bg_project("High")
    settings.save({"telegram_high_risk_on_phone": True})
    app = App(net)
    fut = app.ask(slug, payload={**CARD, "risk": "high"})
    assert _wait(lambda: net.sent)
    settings.save({"telegram_high_risk_on_phone": False})
    _press(app.phone, buttons(net.sent[0])[0])
    assert "at the PC" in net.answers[-1]["text"] and not fut.done()
    app.close()


def test_disconnect_then_link_again_at_once(net):
    slug = _bg_project("Relink")
    app = App(net)
    app.phone.start()
    app.ask(slug)
    assert _wait(lambda: net.sent)
    app.phone.disconnect()
    assert not phone_outbox.file_of(slug).exists() and not app.phone.cards
    secrets_store.set_secret("telegram_bot_token", "123:abc")
    code = app.phone.begin_link()["code"]
    net.updates.append({"update_id": 9, "message": {"chat": {"id": 4242, "type": "private"}, "text": code}})
    assert _wait(lambda: app.phone.chat_id() == 4242), "the new listening thread runs"
    app.close()


def test_damaged_file_and_deleted_project(net):
    slug = _bg_project("Damaged")
    f = phone_outbox.file_of(slug)
    f.parent.mkdir(exist_ok=True)
    f.write_text('{"items": [1, {"link": "x"}], "old": [3]}', encoding="utf-8")
    app = App(net)
    app.phone.start()
    app.ask(slug)
    assert _wait(lambda: net.sent)
    app.close()


def test_errors_from_telegram_are_plain(monkeypatch):
    import http.client
    import io
    import urllib.error
    import urllib.request

    def fails(exc):
        def go(*a, **k):
            raise exc
        monkeypatch.setattr(urllib.request, "urlopen", go)
        with pytest.raises(telegram.TelegramError) as e:
            telegram.call("SECRETKEY", "sendMessage")
        assert "SECRETKEY" not in str(e.value)
        return e.value
    http_error = lambda code, body: urllib.error.HTTPError("https://x/botSECRETKEY/", code, "x", {}, io.BytesIO(body))
    busy = fails(http_error(429, b'{"description": "Too Many Requests", "parameters": {"retry_after": 7}}'))
    assert busy.retry_after == 7 and not busy.refused
    assert fails(http_error(400, b"<html>")).refused
    assert "blocked the bot" in str(fails(http_error(403, b""))) and "own bot" in str(fails(http_error(409, b"")))
    assert not fails(http.client.IncompleteRead(b"")).refused   # a cut connection is tried again
