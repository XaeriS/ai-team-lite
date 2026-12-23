"""REQ-30: improvement ideas after each iteration, and what the user decided about each.

.aiteam/ideas.jsonl is the append-only log (one decision per line); reports/IDEAS.md is rebuilt from it as a plain table.
An idea that was decided (yes or no) is never proposed again."""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

from . import safefile

MAX_IDEAS = 3
DECISIONS = ("yes", "no")


def _log(folder: Path) -> Path:
    return Path(folder) / ".aiteam" / "ideas.jsonl"


def norm(title) -> str:
    """Lower case, no punctuation, single spaces: 'Export  to Excel!' and 'export to excel' are the same idea."""
    return " ".join(re.sub(r"[\W_]+", " ", str(title or "").lower()).split())


def decisions(folder: Path) -> list[dict]:
    f = _log(folder)
    with safefile.lock_for(f):
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def decided_titles(folder: Path) -> set[str]:
    return {norm(r.get("title")) for r in decisions(folder)} - {""}


def add_decision(folder: Path, idea: dict, decision: str, reason: str = "") -> dict:
    if decision not in DECISIONS:
        raise ValueError("The decision must be yes or no.")
    row = {"id": str(idea.get("id") or uuid.uuid4().hex[:12]), "title": " ".join(str(idea.get("title", "")).split())[:200],
           "why": " ".join(str(idea.get("why", "")).split())[:500], "effort": " ".join(str(idea.get("effort", "")).split())[:40],
           "source": str(idea.get("source") or idea.get("source_link") or "")[:300], "decision": decision,
           "date": time.strftime("%Y-%m-%d"), "reason": " ".join(str(reason or "").split())[:500]}
    f = _log(folder)
    with safefile.lock_for(f):
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        _write_md(folder)
    return row


def _cell(v) -> str:
    return " ".join(str(v or "").split()).replace("|", "/")


def _write_md(folder: Path) -> None:
    lines = ["# Improvement ideas", "", "What was suggested after each iteration and what the user decided.", "",
             "| Idea | Why | Effort | Decision | Date | Reason |", "|---|---|---|---|---|---|"]
    for r in decisions(folder):
        lines.append("| " + " | ".join(_cell(r.get(k)) for k in ("title", "why", "effort", "decision", "date", "reason")) + " |")
    out = Path(folder) / "reports" / "IDEAS.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


_RANK = {"sent": 0, "dropped": 1, "acted": 2}


def _inbox_read(folder: Path, read) -> list | None:
    """REQ-30/31: read(target) for the inbox targets of the project in this folder (its stable id, plus AI Team
    Lite for the app's own project), joined. None when read gives None (inbox unreadable)."""
    from . import features, projects   # here, so loading this module does not load the project store
    folder = Path(folder)
    slug = projects.slug_for_folder(folder) or folder.name
    p = projects.load(slug) if projects.valid_slug(slug) else None
    sid = p.get("stable_id") if isinstance(p, dict) else None
    targets = [sid] if sid else []   # no stable id yet: no item points at it by id
    if slug == features.app_project_slug():   # AI Team Lite's own project: ideas "for AI Team Lite" too
        targets.append(features.APP_TARGET)
    got: list = []
    for t in targets:
        one = read(t)
        if one is None:
            return None
        got += one
    return got


def _inbox_titles(folder: Path, read) -> set[str] | None:
    """_inbox_read's titles, normalised. None when the inbox is unreadable."""
    got = _inbox_read(folder, read)
    return None if got is None else {norm(t) for t in got} - {""}


def _dropped_in_inbox(folder: Path) -> set[str]:
    """Titles the owner dropped in the Ideas inbox for the project in this folder (read only)."""
    from . import features
    return _inbox_titles(folder, features.dropped_titles) or set()


def card_rows(folder: Path, rows: list[dict]) -> tuple[list[dict], bool]:
    """REQ-30/31: an ideas card's rows as the inbox (the one status owner) sees them: a row not answered here whose
    title is dropped, acted on or was sent from a card in the Ideas page gets handled = "dropped" | "acted" | "sent"
    ("Handled in Ideas"; "" when not handled). The bool is False when the inbox could not be read (then no row is
    marked)."""
    from . import features
    got = _inbox_read(folder, features.handled_states)
    state: dict[str, str] = {}
    for title, st in got or []:   # an acted idea beats a dropped one, which beats one only sent
        k = norm(title)
        if k and (k not in state or _RANK[st] > _RANK[state[k]]):
            state[k] = st
    out = [{**r, "handled": "" if r.get("decision") else state.get(norm(r.get("title")), "")}
           for r in rows if isinstance(r, dict)]
    return out, got is not None


def filter_new(folder: Path, ideas, known_texts) -> list[dict]:
    """At most 3 ideas that were not decided before, not dropped in the Ideas inbox for this project, and not
    already in the given documents."""
    seen = decided_titles(folder) | _dropped_in_inbox(folder)
    hay = " " + " ".join(norm(t) for t in known_texts or []) + " "
    out = []
    for i in ideas or []:
        if not isinstance(i, dict):
            continue
        n = norm(i.get("title"))
        if not n or n in seen or f" {n} " in hay:
            continue
        seen.add(n)
        out.append(i)
        if len(out) == MAX_IDEAS:
            break
    return out
