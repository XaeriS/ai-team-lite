"""CR-11: the window re-reads the state of all projects on a timer and after the live stream reconnects."""
import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "app" / "ui" / "js"


def _src(name):
    return (JS / name).read_text(encoding="utf-8")


def _all():
    return "\n".join(f.read_text(encoding="utf-8") for f in sorted(JS.glob("*.js")))


def test_timer_rereads_projects_every_10_to_15_seconds():
    js = _all()
    hits = []
    for m in re.finditer(r"setInterval\((.{0,200}?),\s*(\d[\d_ *]*)\s*\)", js, re.S):
        body, ms = m.group(1), eval(m.group(2).replace("_", ""))
        if re.search(r"loadState\(|/api/projects'|/api/work", body):
            hits.append(ms)
    assert any(10000 <= ms <= 15000 for ms in hits), f"no 10-15 s refresh of the project state (found {hits})"


def test_stream_reconnect_rereads_state_immediately():
    chat = _src("chat.js")
    m = re.search(r"es\.onopen\s*=\s*(.{0,300})", chat, re.S)
    assert m, "the stream has no onopen handler"
    assert "loadState" in m.group(1) or "refreshView" in m.group(1), "onopen does not re-read the state"
