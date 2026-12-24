"""F-25: what an open approval card really approves, kept in the app's data folder next to the projects' state
(projects._state_file), never in the project. The chat (<project>/.aiteam/events.jsonl) can be written by the team
without a card, so a card read back from it is only believed through the record kept here, by card id."""
from __future__ import annotations

import time
from pathlib import Path

from . import engine_const as const, paths, safefile


def _file() -> Path:
    return paths.state_dir() / "open-cards.json"


def _fresh(rec, now: float) -> bool:
    return isinstance(rec, dict) and now - float(rec.get("ts") or 0) < const.SAVED_CARD_HOURS * 3600


def _read() -> dict:
    data = safefile.read_json(_file())
    return data if isinstance(data, dict) else {}


def keep(item_id: str, slug: str, card: dict) -> None:
    """Called when the app shows an approval card: its grant and its words, as the app made them."""
    with safefile.lock_for(_file()):
        now = time.time()
        data = {k: v for k, v in _read().items() if _fresh(v, now)}
        data[item_id] = {"slug": slug, "ts": now, "grant": str(card.get("grant") or ""),
                         "card": {k: v for k, v in card.items() if k != "grant"}}
        safefile.write_json(_file(), data)


def drop(item_id: str) -> None:
    with safefile.lock_for(_file()):
        data = _read()
        if data.pop(item_id, None) is not None:
            safefile.write_json(_file(), data)


def get(item_id: str, slug: str = "") -> dict | None:
    """{slug, ts, grant, card} of a card the app showed in the last day, or None (then it cannot be approved)."""
    rec = _read().get(str(item_id or ""))
    if not _fresh(rec, time.time()) or not rec.get("grant") or (slug and rec.get("slug") != slug):
        return None
    return rec
