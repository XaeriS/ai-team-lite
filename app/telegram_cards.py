"""What a card looks like on the phone (V2-8): the text and buttons of a waiting card, with keys and passwords
masked (M-5), and what a button press means. Used by the Telegram bridge (app/telegram.py)."""
from __future__ import annotations

import re
from typing import Any

from . import engine_const as const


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
    if tool in const.SHELLS:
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
