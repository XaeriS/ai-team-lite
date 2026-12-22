"""Iteration 9, acceptance test 1: the installed 2.0 does a real job (Emberpane's "expand photo").

Run from the user's terminal with the INSTALLED copy's own Python, so its engine, rules and tools are what is tested:
    "<installed>\\python\\python.exe" iter9_emberpane.py <installed> <project folder> <work folder> <brief.txt>

Nothing is answered by itself: every card is written to <work>/cards/<id>.json and waits for <work>/answers/<id>.json
(the payload the window would send). A text in <work>/say/*.txt is sent as the user's next message. <work>/stop ends it.
The job has its own settings folder; the sign-in is the installed copy's. Pushing is blocked for this process.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

INSTALLED, PROJECT, WORK, BRIEF = (Path(a).resolve() for a in sys.argv[1:5])
for d in ("cards", "answers", "say", "said"):
    (WORK / d).mkdir(parents=True, exist_ok=True)
os.environ["AITEAM_HOME"] = str(WORK / "data")
os.environ["AITEAM_SECRETS_FILE"] = str(WORK / "secrets.json")
# git refuses to push, whatever the team tries; nothing in the repository's own settings changes
os.environ.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.pushurl",
                   "GIT_CONFIG_VALUE_0": "no-push-in-this-test", "PYTHONUTF8": "1"})
sys.path.insert(0, str(INSTALLED))

from app import auth, engine as engine_mod, projects, settings, usage, winhelpers  # noqa: E402
from app.events import EventHub  # noqa: E402

SIGNIN = Path(os.environ["APPDATA"]) / "AI Team Lite 2 Preview" / "claude"
LOG = WORK / "run.log"


def say(text: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {text}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line.encode("ascii", "replace").decode()[:200], flush=True)


def summary(slug: str, started: float) -> dict:
    rows = [r for r in usage.project_rows(slug) if float(r.get("t") or 0) >= started]
    by: dict[str, dict] = {}
    for r in rows:
        w = by.setdefault(r.get("who") or "?", {"tokens": 0, "out": 0, "cost": 0.0, "models": []})
        w["tokens"] += usage.tokens(r)
        w["out"] += int(r.get("out") or 0)
        w["cost"] = round(w["cost"] + usage.est_cost(r), 3)
        if usage.row_model(r) not in w["models"]:
            w["models"].append(usage.row_model(r))
    out = sum(w["out"] for w in by.values()) or 1
    for w in by.values():
        w["share_output"] = round(w["out"] / out, 3)
    return {"minutes": round((time.time() - started) / 60, 1), "rows": len(rows), "roles": by,
            "cost": round(sum(w["cost"] for w in by.values()), 2)}


def main() -> None:
    auth.claude_config_dir = lambda: SIGNIN
    settings.save({"setup_complete": True, "auth_mode": "subscription", "subscription_signed_in": True,
                   "pipeline_auto": False, "version_cleanup": False, "workspace_dir": str(WORK / "ws")})
    winhelpers.hide_engine_console()
    p = projects.create_from_folder(str(PROJECT))
    slug, started = p["slug"], time.time()
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub)
    kinds: dict[str, int] = {}
    waiting: dict[str, Path] = {}

    def watch() -> None:
        since = 0
        while not (WORK / "stop").exists():
            for ev in hub.wait(since, timeout=0.5):
                since = ev["seq"]
                kind, key = ev.get("type"), ev.get("id")
                if ev.get("status") == "pending" and key and key not in waiting:
                    kinds[kind] = kinds.get(kind, 0) + 1
                    waiting[key] = WORK / "answers" / f"{key}.json"
                    (WORK / "cards" / f"{key}.json").write_text(json.dumps(ev, indent=1, default=str), encoding="utf-8")
                    say(f"CARD {kind} {key}: {ev.get('title') or ev.get('question') or ''}")
                elif kind == "message" and ev.get("role") != "user" and not ev.get("transient"):
                    say(f"MESSAGE {str(ev.get('text'))[:1500]}")
                elif kind in ("activity", "agent", "iteration", "proof", "error", "hardpart", "notice", "system"):
                    say(f"{kind} {ev.get('who') or ev.get('name') or ''} {ev.get('status') or ''} "
                        f"{str(ev.get('text') or ev.get('description') or ev.get('requirement') or '')[:220]}")

    threading.Thread(target=watch, daemon=True).start()
    say(f"start {slug} with {INSTALLED}")
    say("sent: " + str(eng.send_message(slug, BRIEF.read_text(encoding="utf-8"))))
    quiet, told = None, False
    while not (WORK / "stop").exists():
        for key, f in list(waiting.items()):
            if f.exists():
                payload = json.loads(f.read_text(encoding="utf-8-sig"))
                f.rename(f.with_suffix(".sent"))
                say(f"ANSWER {key} {json.dumps(payload)[:300]} -> {eng.respond(key, payload)}")
        for f in sorted((WORK / "say").glob("*.txt")):
            text = f.read_text(encoding="utf-8-sig")
            f.replace(WORK / "said" / f.name)
            say(f"USER {text[:300]} -> {eng.send_message(slug, text)}")
            quiet, told = None, False
        busy = eng.is_busy(slug) or bool(eng.pending_for(slug))
        quiet = None if busy else (quiet or time.time())
        if busy:
            told = False
        elif not told and time.time() - quiet > 30:   # the engine may wake Fred again: 30 s without work is "idle"
            told = True
            say("IDLE " + json.dumps(summary(slug, started)))
        (WORK / "result.json").write_text(json.dumps({**summary(slug, started), "cards": kinds}, indent=1),
                                          encoding="utf-8")
        time.sleep(2)
    eng.shutdown()
    say("END " + json.dumps({**summary(slug, started), "cards": kinds}))


if __name__ == "__main__":
    main()
