"""Approve from the phone (L17): a private Telegram bot sends the cards that wait for the user, with buttons.

- Only outgoing connections: the app asks Telegram for new button presses (long polling). No port is opened on the PC.
- Only the owner's own chat is accepted. It is linked once: the user sends a one-time code to the bot.
- The bot key is kept in Windows Credential Manager (secrets_store "telegram_bot_token"), never shown to the AI.
- Messages never carry secrets or file contents: the title, Fred's short explanation, the risk and the buttons.
- High-risk approvals (installing software, outside the project folder) can be kept for the PC only (setting).
- V2-8: nothing is lost. What the phone should show is kept on disk (app/phone_outbox.py) and sent until it gets
  through; after a restart an open card is sent again with a new link and the old message says it moved.
"""
from __future__ import annotations

import http.client
import json
import logging
import re
import secrets as _secrets
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from . import engine_const as const, projects, secrets_store, settings
from .phone_outbox import Outbox

API = "https://api.telegram.org/bot{token}/{method}"
LINK_SECONDS = 600        # a linking code is valid for 10 minutes
POLL_SECONDS = 25         # long-poll wait at Telegram
MAX_WAIT = 30             # V2-8: never longer than this between two tries
TOKEN_NAME = "telegram_bot_token"
log = logging.getLogger("telegram")


class TelegramError(Exception):
    """code: Telegram's answer (0: not reached). refused: the same message would be refused again."""

    def __init__(self, text: str, code: int = 0, retry_after: float = 0):
        super().__init__(text)
        self.code, self.retry_after = code, retry_after
        self.refused = code in (400, 413)


def call(token: str, method: str, params: dict | None = None, timeout: float = 15) -> Any:
    """One Bot API call. Raises TelegramError with a plain reason."""
    req = urllib.request.Request(API.format(token=token, method=method), data=json.dumps(params or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 404):
            raise TelegramError("Telegram refused this bot key. Copy the whole key from @BotFather again.", e.code) from e
        if e.code == 403:
            raise TelegramError("Your phone blocked the bot. Open the bot in Telegram and tap Start.", 403) from e
        if e.code == 409:
            raise TelegramError("Another program is using this Telegram bot (for example another AI Team Lite). Give "
                                "each one its own bot.", 409) from e
        try:
            body = json.loads(e.read())
            after = float((body.get("parameters") or {}).get("retry_after") or 0)
            why = f" ({_short(body.get('description'), 150)})" if body.get("description") else ""
        except (OSError, ValueError, AttributeError, TypeError, http.client.HTTPException):
            after, why = 0, ""
        raise TelegramError(f"Telegram answered with error {e.code}{why}.", e.code, after) from e
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException, ValueError) as e:
        log.info("Telegram not reached: %s", getattr(e, "reason", e))
        raise TelegramError("Could not reach Telegram. Check the internet connection.") from e
    if not data.get("ok"):
        raise TelegramError(str(data.get("description") or "Telegram refused the request."))
    return data.get("result")


def _short(text: Any, limit: int) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


_ASSIGNED = re.compile(r"""(?i)(\w*(?:token|secret|password|passwd|key)\w*\s*[=:]\s*)("[^"]*"|'[^']*'|\S+)""")
_OTHER = re.compile(r"""(?ix)(?<=://)[^/\s:@]+:[^/\s@]+@          # ://user:pw@
    |(?<=\s-u\s)\S+                                              # -u user:pass
    |(?<=Basic\s)[A-Za-z0-9+/=_-]+ | (?<=Bearer\s)\S+
    |sk-[\w-]{20,} | AKIA[0-9A-Z]{16} | xox[a-z]-\S+""")


def _masked(text: str) -> str:
    """M-5: what is shown on the phone never carries a key or password that sits inside a command."""
    from .updates import SECRET_RE
    text = SECRET_RE.sub("***", text)
    return _OTHER.sub("***", _ASSIGNED.sub(lambda m: m.group(1) + "***", text))


CMD_LIMIT, CMD_TAIL = 1500, 200   # Telegram allows 4096 characters for the whole card


def _command_text(cmd: str) -> str:
    """F-17: the whole command up to CMD_LIMIT; a longer one shows its start AND its last CMD_TAIL characters."""
    s = " ".join(cmd.split())
    if len(s) <= CMD_LIMIT:
        return s
    head_n = CMD_LIMIT - CMD_TAIL - 100
    head = s[:head_n]
    if not s[head_n].isspace() and " " in head:
        head = head[:head.rindex(" ")]   # not cut in the middle of a word
    tail = s[-CMD_TAIL:]
    if not s[-CMD_TAIL - 1].isspace() and " " in tail:
        tail = tail[tail.index(" ") + 1:]
    return (f"(command is {len(s)} characters, showing the first {len(head)} and the LAST {CMD_TAIL})\n"
            f"{head} […] {tail}")


def _what_is_done(payload: dict) -> str:
    """M-5: the command, or the file that is changed (never the content written into it), short and masked."""
    details = str(payload.get("details") or "")
    tool = payload.get("tool")
    if tool in ("Bash", "PowerShell"):
        return _command_text(_masked(details))
    if tool in ("Write", "Edit", "MultiEdit"):
        return _short(_masked(details.split("\n", 1)[0]), 200)
    return ""


# ---------------------------------------------------------------------------- what a card looks like on the phone
RISK_WORD = {"low": "🟢 low risk", "medium": "🟠 medium risk", "high": "🔴 high risk"}


def card_message(kind: str, payload: dict, project: str, high_risk_on_phone: bool) -> tuple[str, list[list[dict]]]:
    """(text, buttons) for a card waiting for the user. Buttons carry a short code (b0, b1...) per choice."""
    title = _short(payload.get("title") or {"plan": "Plan of action", "architecture": "Architecture"}.get(kind, ""), 120)
    head = f"⏳ {project}: Fred is waiting for you\n\n"
    if kind == "approval":
        who = payload.get("who") or "Fred"
        lines = [f"🔐 {who} wants to: {title}"]
        if payload.get("what"):
            lines.append(_short(_masked(str(payload["what"])), 300))   # the sentence can quote the command
        elif payload.get("explanation"):
            lines.append(_short(_masked(str(payload["explanation"])), 300))
        done = _what_is_done(payload)
        if done:
            lines.append(done)
        if payload.get("risk"):
            lines.append(RISK_WORD.get(payload["risk"], payload["risk"]) +
                         (f": {_short(_masked(str(payload['risk_reason'])), 200)}" if payload.get("risk_reason") else ""))
        if payload.get("quality"):   # L49
            lines.append("⚠ Quality check: " + _short(payload["quality"], 200))
        if payload.get("sandbox_note"):   # REQ-22
            lines.append("⚠ Not protected: " + _short(payload["sandbox_note"], 200))
        if payload.get("risk") == "high" and not high_risk_on_phone:
            return head + "\n".join(lines) + "\n\nThis one needs you at the PC (high risk).", []
        return head + "\n".join(lines), [[{"text": "✅ Approve", "data": "b0"}, {"text": "✋ Decline", "data": "b1"}]]
    if kind in ("plan", "architecture"):
        what = "the plan" if kind == "plan" else "Mat's architecture"
        return (head + f"🗺 Approve {what}? {title}\n\nTo ask for changes, answer at the PC.",
                [[{"text": "✅ Approve", "data": "b0"}]])
    if kind == "change":
        return (head + f"🔁 Change request: {title}\n{_short(payload.get('description'), 300)}",
                [[{"text": "✅ Approve", "data": "b0"}, {"text": "✋ Reject", "data": "b1"}]])
    if kind == "choice":
        opts = [str(o) for o in (payload.get("options") or [])][:5]
        return (head + f"❓ {title}" + ("" if opts else "\n\nAnswer at the PC."),
                [[{"text": _short(o, 40), "data": f"b{i}"}] for i, o in enumerate(opts)])
    return head + f"{title or 'A question'}\n\nThis one needs you at the PC.", []


def answer_payload(kind: str, payload: dict, button: str) -> dict | None:
    """What a button press means for the card, in the same shape as an answer from the screen."""
    i = int(button[1:]) if button[:1] == "b" and button[1:].isdigit() else -1
    if kind == "approval" and i in (0, 1):
        return {"approved": i == 0, "note": "", "via": "phone"}
    if kind == "plan" and i == 0:
        return {"approved": True, "after": {}, "via": "phone"}
    if kind == "architecture" and i == 0:
        return {"approved": True, "via": "phone"}
    if kind == "change" and i in (0, 1):
        return {"approved": i == 0, "note": "", "via": "phone"}
    opts = [str(o) for o in (payload.get("options") or [])][:5]
    if kind == "choice" and 0 <= i < len(opts):
        return {"value": opts[i], "via": "phone"}
    return None


# ---------------------------------------------------------------------------- the bridge
MOVED = "➡ This request moved to a newer message."
CLOSED = {"paused": "⏸ You asked Fred something at the PC first. He asks again if he still needs this.",
          "cancelled": "✖ Closed: the step was stopped. If it is still needed, you get a new message.",
          "answered": "✔ Answered at the PC."}


class Bridge:
    """While a bot is linked, one thread listens to the phone and one sends. `engine` is the app's Engine; `api` can be
    replaced in tests."""

    def __init__(self, engine, api: Callable[..., Any] = call):
        self.engine = engine
        self.api = api
        self.out = Outbox()
        self.lock = self.out.lock
        self.link: dict | None = None        # {"code", "until"} while the user links their phone
        self.offset = 0
        self.restored = False                # the messages from before the restart were read
        self.problem = ""                    # why the last try failed, in plain words ("" when all is well)
        self.thread: threading.Thread | None = None
        self.sender: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.wake = threading.Event()        # something to send
        self.back = threading.Event()        # Telegram answers again: do not wait for the next try
        engine.listeners.append(self.on_engine)

    # ------------------------------------------------------------------ state
    @property
    def cards(self) -> dict[str, dict]:
        """Open cards, by their id in the chat."""
        with self.lock:
            return {m["item"]: m for m in self.out.items if m["kind"] == "card" and m["open"]}

    @staticmethod
    def token() -> str:
        return secrets_store.get_secret(TOKEN_NAME) or ""

    @staticmethod
    def chat_id() -> int | None:
        return settings.load().get("telegram_chat_id") or None

    def connected(self) -> bool:
        return bool(self.token() and self.chat_id())

    def status(self) -> dict:
        s = settings.load()
        connected = self.connected()
        return {"connected": connected, "bot": s.get("telegram_bot", ""), "key_saved": bool(self.token()),
                "high_risk_on_phone": bool(s.get("telegram_high_risk_on_phone")),
                "linking": bool(self.link and self.link["until"] > time.time()),
                "waiting": len([m for m in self.out.todo() if m["open"]]) if connected else 0,
                "problem": self.problem if connected else ""}

    def start(self) -> None:
        """Start both threads. Each keeps its own stop signal: after Disconnect, a thread that still waits for
        Telegram ends on its own and a new link gets new threads."""
        with self.lock:
            if self.stop_event.is_set():
                self.stop_event, self.thread, self.sender = threading.Event(), None, None
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._run, args=(self.stop_event,), name="telegram", daemon=True)
                self.thread.start()
        self._start_sender()

    def _start_sender(self) -> None:
        with self.lock:
            if not self.stop_event.is_set() and (self.sender is None or not self.sender.is_alive()):
                self.sender = threading.Thread(target=self._send_loop, args=(self.stop_event,), name="telegram-send",
                                               daemon=True)
                self.sender.start()
        self.wake.set()

    def stop(self) -> None:
        self.stop_event.set()
        self.wake.set()
        self.back.set()

    # ------------------------------------------------------------------ sending
    def _post(self, text: str, buttons: list[list[dict]] | None = None, prefix: str = "") -> int | None:
        """One message to the linked chat. Button data is prefixed with what it answers. Raises TelegramError."""
        params = {"chat_id": self.chat_id(), "text": text[:3900], "disable_web_page_preview": True}
        if buttons:
            params["reply_markup"] = {"inline_keyboard": [[{"text": b["text"], "callback_data": f"{prefix}:{b['data']}"}
                                                           for b in row] for row in buttons]}
        return (self.api(self.token(), "sendMessage", params) or {}).get("message_id")

    def send(self, text: str) -> int | None:
        """A direct answer (the test message, the linking): tried once, None when it failed."""
        if not self.connected():
            return None
        try:
            return self._post(text)
        except TelegramError as e:
            log.warning("send failed: %s", e)
            return None

    def _send_loop(self, stop: threading.Event) -> None:
        """Bring the phone up to date; a failed try is repeated after 2, 4, 8, 16 and then every 30 seconds."""
        wait = 2.0
        while not stop.is_set():
            self.wake.clear()
            try:
                self.restore()
                self._sweep()
                error = self._deliver(stop)
            except Exception:  # noqa: BLE001  (an odd message or file must not end the sending)
                log.exception("sending failed")
                error = TelegramError("A message could not be prepared.")
            if error is None:
                wait = 2.0
                self.wake.wait(60)
                continue
            log.warning("not sent yet: %s", error)
            self.back.clear()
            self.back.wait(min(max(wait, error.retry_after), MAX_WAIT))
            wait = min(wait * 2, MAX_WAIT)

    def _deliver(self, stop: threading.Event) -> TelegramError | None:
        """Send and edit everything that is waiting, oldest first. Returns the error that should be tried again."""
        if not self.connected():
            return None
        for m in self.out.todo():
            if stop.is_set():
                return None
            with self.lock:
                if m not in self.out.items:
                    continue
                text, mid, m["sending"] = m["text"], m["mid"], True
            try:
                if mid is None:
                    if not m["open"]:
                        self.out.remove(m)
                        continue
                    mid = self._post(text, m["buttons"], prefix=f"{'c' if m['kind'] == 'card' else 's'}:{m['link']}")
                else:
                    self.api(self.token(), "editMessageText", {"chat_id": self.chat_id(), "message_id": mid, "text": text[:3900]})
            except TelegramError as e:
                m.pop("sending", None)
                if not e.refused:
                    self.problem = str(e)
                    return e
                log.warning("Telegram refused a message: %s", e)   # trying the same again cannot help
                if mid is None:
                    self.problem = str(e)
                    self.out.remove(m)
                    continue
            else:
                self.problem = ""
            with self.lock:
                m.pop("sending", None)
                m["mid"], m["shown"] = mid or 0, text
                done = m["text"] == text and (not m["open"] or m["kind"] == "note")
            if done:
                self.out.remove(m)
            else:
                self.out.save(m["slug"])
                if m["text"] != text:
                    self.wake.set()   # closed while it was on its way: the phone must hear that too
        return None

    # ------------------------------------------------------------------ after a restart
    def restore(self) -> None:
        """Read what was open when the app closed, for every project (once, as soon as a phone is linked)."""
        if self.restored or not self.connected():
            return
        for slug in [projects.SETUP_SLUG, *(p["slug"] for p in projects.list_projects())]:
            try:
                with self.lock:
                    self._load(slug)
            except Exception:  # noqa: BLE001  (one damaged project must not silence the others)
                log.exception("could not restore the phone messages of %s", slug)
        self.restored = True

    def _load(self, slug: str) -> None:
        """Once per project. A card that can still be answered is sent again with a new link; the old message says it
        moved. Anything else from before the restart is closed."""
        if slug in self.out.loaded:
            return
        saved = self.out.read(slug)
        self.out.items.extend(saved)
        hist = projects.history_file(slug)
        recent = hist.exists() and time.time() - hist.stat().st_mtime < const.SAVED_CARD_HOURS * 3600
        events = {ev["id"]: ev for ev in self.engine.hub.history(slug) if ev.get("id")} if recent or saved else {}
        waiting = {i: ev for i, ev in events.items() if self.engine.answerable(ev)}
        for m in [m for m in saved if m["open"]]:
            if m["kind"] == "note":
                continue   # not sent yet: it still goes out
            if m["kind"] == "alert":
                self.out.close(m, "(Out of date: AI Team Lite was restarted.)")
            elif m["item"] in waiting:
                self.out.close(m, MOVED, "moved")
            else:
                status = (events.get(m["item"]) or {}).get("status", "pending")
                self.out.close(m, CLOSED["answered"] if status in ("approved", "declined", "answered") else
                               "✖ Closed: AI Team Lite was restarted. If it is still needed, Fred asks again.")
        for item, ev in waiting.items():
            self._add_card(slug, item, ev["type"], ev, again=True)

    def _sweep(self) -> None:
        """Cards from before a restart can be answered for a day; those of a removed project not at all."""
        with self.lock:
            for m in list(self.cards.values()):
                if m["item"] in self.engine.pending:
                    continue
                if time.time() - m["ts"] > const.SAVED_CARD_HOURS * 3600:
                    self.out.close(m, "✖ Closed: it waited for more than a day. Continue at the PC.")
                elif m["slug"] != projects.SETUP_SLUG and not projects.load(m["slug"]):
                    self.out.close(m, "✖ Closed: the project was removed.")

    # ------------------------------------------------------------------ linking the phone (setup)
    def check_key(self) -> dict:
        """Ask Telegram who the bot is (also proves the key works). Returns {username, name}."""
        me = self.api(self.token(), "getMe", {})
        settings.save({"telegram_bot": me.get("username", "")})
        return {"username": me.get("username", ""), "name": me.get("first_name", "")}

    def begin_link(self) -> dict:
        me = self.check_key()
        code = f"{_secrets.randbelow(900000) + 100000}"
        with self.lock:
            self.link = {"code": code, "until": time.time() + LINK_SECONDS}
        self.start()
        return {"code": code, "bot": me["username"], "url": f"https://t.me/{me['username']}"}

    def disconnect(self) -> None:
        settings.save({"telegram_chat_id": None, "telegram_bot": ""})
        secrets_store.delete_secret(TOKEN_NAME)
        self.stop()
        with self.lock:
            self.link, self.problem, self.restored = None, "", False
            self.out.clear()

    # ------------------------------------------------------------------ engine events -> phone
    def _project(self, slug: str) -> str:
        return (projects.load(slug) or {}).get("name") or ("Setup" if slug == projects.SETUP_SLUG else slug)

    def _add_card(self, slug: str, item: str, kind: str, payload: dict, again: bool = False) -> None:
        text, buttons = card_message(kind, payload, self._project(slug), self._high_risk_ok())
        key = str(payload.get("grant") or f"{kind}:{payload.get('title') or ''}")
        for m in list(self.cards.values()):   # the same request from before a restart gives way to this one
            if m["slug"] == slug and m["key"] == key and m["item"] != item and m["item"] not in self.engine.pending:
                self.out.close(m, MOVED, "moved")
        self.out.moved(slug, key)
        self.out.add(slug, "card", item, ("🔁 Sent again: AI Team Lite was restarted.\n\n" if again else "") + text, buttons,
                     key=key, link="" if again else item, ts=float(payload.get("ts") or 0),
                     extra={"kind": kind, "options": [str(o) for o in (payload.get("options") or [])][:5],
                            "risk": payload.get("risk") or ""})

    @staticmethod
    def _high_risk_ok() -> bool:
        return bool(settings.load().get("telegram_high_risk_on_phone"))

    def on_engine(self, event: str, **kw) -> None:
        """Note (and save) what the phone should show; the sending thread does the rest."""
        if not self.connected():
            return
        try:
            with self.lock:
                self._load(kw.get("slug", ""))
                self._note(event, kw.get("slug", ""), kw)
        except Exception:  # noqa: BLE001
            log.exception("phone event %s failed", event)
        self._start_sender()

    def _note(self, event: str, slug: str, kw: dict) -> None:
        name, text = self._project(slug), kw.get("text", "")
        if event == "card":
            self._add_card(slug, kw["item_id"], kw["kind"], kw["payload"])
        elif event == "answered":
            m = self.out.find(kind="card", item=kw["item_id"])
            if m and kw.get("via") != "phone":   # from the phone: _button says it
                why = kw.get("outcome") or "answered"
                self.out.close(m, CLOSED[why], "answered" if why == "answered" else "closed")
        elif event == "stuck":
            self.out.add(slug, "alert", kw["card_id"], f"⏱ {name}: {text}",
                         [[{"text": "⏰ Wake Fred up", "data": "wake"}, {"text": "↻ Restart this step", "data": "restart"}]])
        elif event == "unstuck":
            m = self.out.find(kind="alert", item=kw["card_id"])
            if m:
                self.out.close(m, f"✔ {text}")
        elif event in ("limit", "signin"):   # L37: an expired sign-in is told like a limit
            m = self.out.find(slug=slug, kind="alert", item="stopped")
            if m:
                self.out.remove(m)   # one notice of this kind at a time
            self.out.add(slug, "alert", "stopped", f"⏸ {name}: {text}")
        elif event == "resumed":   # nothing to do for the owner: the earlier notice changes, no new message
            m = self.out.find(slug=slug, kind="alert", item="stopped")
            if m:
                self.out.close(m, f"▶ {text}")
        elif event == "finished":
            self.out.add(slug, "note", "", f"✅ {name}: {text}")

    # ------------------------------------------------------------------ phone -> app
    def _run(self, stop: threading.Event) -> None:
        backoff, failed = 2, False
        while not stop.is_set():
            token = self.token()
            linking = self.link and self.link["until"] > time.time()
            if not token or not (self.chat_id() or linking):
                if stop.wait(5):
                    return
                continue
            try:
                self.restore()   # first, so a button pressed while the app was closed finds its request
                updates = self.api(token, "getUpdates", {"offset": self.offset, "timeout": POLL_SECONDS,
                                                         "allowed_updates": ["message", "callback_query"]},
                                   timeout=POLL_SECONDS + 10) or []
            except Exception as e:  # noqa: BLE001  (whatever happens, the phone must keep being heard)
                log.warning("polling failed: %s", e)
                failed = True
                if isinstance(e, TelegramError):
                    self.problem = str(e)
                if stop.wait(min(max(backoff, getattr(e, "retry_after", 0)), MAX_WAIT)):
                    return
                backoff = min(backoff * 2, MAX_WAIT)
                continue
            if stop.is_set():
                return   # disconnected meanwhile: these presses are not ours any more
            if failed:   # Telegram can be reached again: send what waits now, not at the next try
                backoff, failed, self.problem = 2, False, ""
                self.back.set()
            for u in updates:
                self.offset = max(self.offset, int(u.get("update_id", 0)) + 1)
                try:
                    self.handle_update(u)
                except Exception:  # noqa: BLE001  (one odd update must not stop the bridge)
                    log.exception("update failed")

    def handle_update(self, u: dict) -> None:
        msg = u.get("message")
        if msg:
            self._message(msg)
            return
        cq = u.get("callback_query")
        if cq:
            self._button(cq)

    def _message(self, msg: dict) -> None:
        chat = (msg.get("chat") or {})
        text = str(msg.get("text") or "").strip()
        with self.lock:
            link = self.link
        if link and link["until"] > time.time() and chat.get("type") == "private" and link["code"] in text.split():
            settings.save({"telegram_chat_id": chat["id"]})
            with self.lock:
                self.link = None
            self.wake.set()
            self.send("✅ Your phone is linked to AI Team Lite. When Fred waits for your approval, you get a message "
                      "here with buttons.")
            self.engine.hub.publish(projects.SETUP_SLUG, {"type": "telegram", "state": "linked", "transient": True})
            return
        if chat.get("id") == self.chat_id():
            self.send("I only send approvals and alerts. To talk to Fred, use AI Team Lite on your PC.")

    def _button(self, cq: dict) -> None:
        owner = self.chat_id()
        chat = ((cq.get("message") or {}).get("chat") or {}).get("id")
        if not owner or chat != owner or (cq.get("from") or {}).get("id") != owner:
            return   # not the owner's chat: ignored, never answered
        kind, _, rest = str(cq.get("data") or "").partition(":")
        link, _, button = rest.partition(":")
        if kind == "c":
            reply = self._answer_card(link, button)
        elif kind == "s":
            reply = self._answer_alert(link, button)
        else:
            reply = "This button is out of date."
        self.wake.set()
        try:
            self.api(self.token(), "answerCallbackQuery", {"callback_query_id": cq.get("id"), "text": reply})
        except TelegramError:
            pass   # pressed too long ago for Telegram: the message itself is changed as well

    def _answer_card(self, link: str, button: str) -> str:
        m = self.out.find(kind="card", link=link)
        if not m:
            if (self.out.old.get(link) or {}).get("why") == "moved":
                return "This request moved. Please use the newest message."
            return "This request is no longer waiting."
        if m["extra"].get("risk") == "high" and not self._high_risk_ok():
            return "High risk: please answer this one at the PC."
        pay = answer_payload(m["extra"].get("kind", ""), m["extra"], button)
        if not pay:
            return "This button is out of date."
        if not self.engine.respond(m["item"], pay):
            self.out.close(m, CLOSED["answered"], "answered")
            return "This request was already answered."
        word = ("approved" if pay.get("approved") else "declined") if "approved" in pay else f"answered: {pay.get('value')}"
        self.out.close(m, f"✔ You {word} from your phone.", "answered")
        return "Sent to Fred."

    def _answer_alert(self, link: str, action: str) -> str:
        m = self.out.find(kind="alert", link=link)
        if not m or not projects.load(m["slug"]):
            return "This alert is out of date."
        if action == "wake":
            self.out.close(m, "✔ You woke Fred up from your phone.")
            self.engine.wake(m["slug"])
            return "Fred was woken up."
        if action == "restart":
            self.out.close(m, "✔ You restarted this step from your phone.")
            self.engine.restart_step(m["slug"])
            return "The step is starting again."
        return "This button is out of date."
