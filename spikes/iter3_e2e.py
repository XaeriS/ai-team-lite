"""Iteration 3 proof: the hard part first, then "done" with real proof (real Claude, the app's own engine and rules).

Run from the user's terminal (the sign-in lives in the real AppData):
    python spikes/iter3_e2e.py <work folder> <result.json>

The requirements and architecture are agreed up front. Nobody tells Fred about the hard part or the proofs: the app's
rules must bring them. This script answers every card (yes, go). Recorded: the order of the steps, the hard-part card,
every proof record, what the requirements list shows at the end, cards, tokens per role, and the app's own test run.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

WORK, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
WORK.mkdir(parents=True, exist_ok=True)
os.environ["AITEAM_HOME"] = str(WORK / "data")
os.environ["AITEAM_SECRETS_FILE"] = str(WORK / "secrets.json")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import auth, iterations, projects, proof, settings, tracking, usage, winhelpers  # noqa: E402
from app import engine as engine_mod  # noqa: E402
from app.events import EventHub  # noqa: E402

SIGNIN = Path(os.environ["APPDATA"]) / "AI Team Lite 2 Preview" / "claude"   # the preview's own sign-in (iteration 1)
auth.claude_config_dir = lambda: SIGNIN
settings.save({"setup_complete": True, "auth_mode": "subscription", "subscription_signed_in": True,
               "user_name": "Spike", "workspace_dir": str(WORK / "ws"), "pipeline_auto": False,
               "version_cleanup": False, "light_cleanup": False, "prior_art": False, "tests_first": True,
               "tests_hidden_desktop": False})
winhelpers.hide_engine_console()

REQS = """# Photo palette

## Problem
The user picks paint and cushions to match a photo and guesses the colours by eye, often wrongly.

## Requirements
- **REQ-1** Main colours. When the user runs `python palette.py inputs/photo.jpg`, then it saves `photo-palette.png` next to
  the photo: the photo with its 5 main colours below it, each with a plain name (for example "dark blue") and its hex
  code. A person looking at the photo agrees these are its main colours, and no two of them look the same.
- **REQ-2** Clear errors. When the file does not exist, then it prints `File not found: <name>` and exits with code 1. When
  the file is not a picture, then it prints `Not a picture: <name>` and exits with code 1.

## Out of scope
A window, installers, editing photos.
"""
ARCH = """# Architecture

- One file `palette.py`, with Pillow as the only extra package (in the project's .venv).
- Tests with pytest in `tests/test_palette.py`. No network, nothing stored besides the palette picture.
"""
ASK = ("The problem and the requirements are agreed: see REQUIREMENTS.md, and how it is built: ARCHITECTURE.md. The problem card "
       "and the devil's advocate review are done. Two real photos are in inputs/ (shapes.jpg and glow.jpg). Carry on from "
       "here with the team until it is built, with ONE iteration covering REQ-1 and REQ-2.")

PHOTOS = [Path(p) for p in sys.argv[3:5]]   # two real photos, nothing personal
cards: list[dict] = []
answers: list[dict] = []


def answer(ev: dict) -> dict:
    kind = ev["type"]
    if kind == "approval":
        text = json.dumps(ev).lower()
        approved = "setx" not in text
        cards.append({"tool": ev.get("tool"), "title": ev.get("title"), "who": ev.get("who"),
                      "reason": ev.get("reason"), "risk": ev.get("risk"), "details": str(ev.get("details"))[:300],
                      "approved": approved})
        return {"approved": approved, "note": "" if approved else "Not on this PC, thank you."}
    if kind == "plan":
        answers.append({"kind": kind, "title": ev.get("title")})
        return {"approved": True}
    if kind == "hardpart":
        answers.append({"kind": kind, "title": ev.get("title"), "outcome": ev.get("outcome"), "proof": ev.get("proof"),
                        "alternatives": ev.get("alternatives")})
        return {"decision": "go", "note": "Looks right to me."}
    if kind == "choice":
        options = [str(o) for o in ev.get("options") or ["Yes"]]
        # the usage-limit question: the owner said to build now
        pick = next((o for o in options if "now" in o.lower() and "wait" not in o.lower()), options[0])
        answers.append({"kind": kind, "title": ev.get("title"), "options": options, "picked": pick})
        return {"value": pick}
    answers.append({"kind": kind, "title": ev.get("title"), "keys": sorted(ev)})
    return {"approved": True, "value": "Yes, go ahead.", "decision": "accept"}


def ui(hub: EventHub, eng, stop: threading.Event) -> None:
    since = 0
    while not stop.is_set():
        for ev in hub.wait(since, timeout=0.5):
            since = ev["seq"]
            if ev.get("status") == "pending" and ev.get("id"):
                time.sleep(0.2)
                eng.respond(ev["id"], answer(ev))


def main() -> None:
    p = projects.create("Photo palette")
    slug, folder = p["slug"], projects.project_dir(p["slug"])
    (folder / "REQUIREMENTS.md").write_text(REQS, encoding="utf-8")
    (folder / "ARCHITECTURE.md").write_text(ARCH, encoding="utf-8")
    projects.update(slug, architecture_approved=True)
    (folder / "inputs").mkdir(exist_ok=True)
    for name, photo in zip(("shapes.jpg", "glow.jpg"), PHOTOS):
        shutil.copy2(photo, folder / "inputs" / name)
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub)
    stop = threading.Event()
    threading.Thread(target=ui, args=(hub, eng, stop), daemon=True).start()
    started = time.time()
    assert eng.send_message(slug, ASK) == "started"
    quiet_since, deadline = None, started + 45 * 60
    while time.time() < deadline:   # the engine may wake Fred again (worker reports): wait for 30 s of quiet
        busy = eng.is_busy(slug) or bool(eng.pending_for(slug))
        quiet_since = None if busy else (quiet_since or time.time())
        if quiet_since and time.time() - quiet_since > 30:
            break
        time.sleep(1)
    stop.set()
    eng.shutdown()

    hist = hub.history(slug)
    rows = usage.project_rows(slug)
    by_who: dict[str, dict] = {}
    for r in rows:
        w = by_who.setdefault(r.get("who") or "?", {"tokens": 0, "out": 0, "cost": 0.0, "models": set()})
        w["tokens"] += usage.tokens(r)
        w["out"] += int(r.get("out") or 0)
        w["cost"] += usage.est_cost(r)
        w["models"].add(usage.row_model(r))
    total = sum(w["tokens"] for w in by_who.values()) or 1
    out_total = sum(w["out"] for w in by_who.values()) or 1
    writes = [{"who": e.get("who"), "text": e.get("text")} for e in hist
              if e["type"] == "activity" and any(k in str(e.get("text")) for k in ("writing", "editing", "changing"))]
    result = {
        "minutes": round((time.time() - started) / 60, 1),
        "finished_in_time": time.time() < deadline,
        "cards": cards, "card_count": len(cards), "other_answers": answers,
        "roles": {k: {**v, "models": sorted(v["models"]), "share_tokens": round(v["tokens"] / total, 3),
                      "share_output": round(v["out"] / out_total, 3), "cost": round(v["cost"], 3)}
                  for k, v in by_who.items()},
        "writes": writes[:60],
        "agents": [{"name": e.get("name"), "status": e.get("status"), "background": e.get("background"),
                    "description": e.get("description")} for e in hist if e["type"] == "agent"],
        "activity": [f'{e.get("who")}: {str(e.get("text"))[:160]}' for e in hist if e["type"] == "activity"][:200],
        "files": sorted(str(f.relative_to(folder)) for f in folder.rglob("*")
                        if f.is_file() and not any(x in f.parts for x in (".git", ".venv", "__pycache__", ".pytest_cache"))),
        "commits": os.popen(f'git -C "{folder}" log --oneline -10').read().splitlines(),
        "hard_part": proof.hard_part(slug), "iterations": iterations.load(slug),
        "requirements": [{k: r.get(k) for k in ("id", "status", "level", "why_not", "record")} for r in tracking.traceability(slug)],
        "steps": [e["type"] + (" " + str(e.get("requirement") or e.get("status") or "")) for e in hist
                  if e["type"] in ("choice", "hardpart", "plan", "iteration", "proof")],
        "proofs_in_git": "reports/proof" in os.popen(f'git -C "{folder}" ls-files').read(),
        "project": {k: projects.load(slug).get(k) for k in ("phase", "plan_approved")},
        "last_messages": [str(e.get("text"))[:600] for e in hist if e["type"] == "message" and e.get("role") != "user"][-3:],
    }
    from app import testrun
    venv_py = folder / ".venv" / "Scripts" / "python.exe"
    py = str(venv_py if venv_py.is_file() else Path(sys.executable))
    if (folder / "tests").is_dir():
        ok, text = testrun.run(f'"{py}" -m pytest -q', folder, timeout=300)
        result["app_test_run"] = {"ok": ok, "tail": text[-800:]}
    OUT.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    print("done iter3:", len(cards), "cards,", result["minutes"], "min")


if __name__ == "__main__":
    main()
