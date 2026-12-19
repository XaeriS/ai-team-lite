"""Proof of 2.0 iteration 6 with real models. Run from the user's terminal (the sign-in lives in the real AppData).

  python spikes/iter6_council.py members <work folder> <picture>   one decision and one picture, judged by Claude and Gemini
  python spikes/iter6_council.py mat     <work folder>             Mat designs something small: does he ask the council by himself?

"members" sends exactly one test question and one given picture to Google, nothing else. "mat" uses Claude only.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

MODE, WORK = sys.argv[1], Path(sys.argv[2]).resolve()
WORK.mkdir(parents=True, exist_ok=True)
os.environ["AITEAM_HOME"] = str(WORK / "data")
if MODE == "mat":
    os.environ["AITEAM_SECRETS_FILE"] = str(WORK / "secrets.json")   # no Gemini key here
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import auth, brains, council, projects, proof, settings, usage, winhelpers  # noqa: E402
from app import engine as engine_mod, tools_council  # noqa: E402
from app.events import EventHub  # noqa: E402

SIGNIN = Path(os.environ["APPDATA"]) / "AI Team Lite 2 Preview" / "claude"
auth.claude_config_dir = lambda: SIGNIN
settings.save({"setup_complete": True, "auth_mode": "subscription", "subscription_signed_in": True, "user_name": "Spike",
               "workspace_dir": str(WORK / "ws"), "pipeline_auto": False, "council_auto": True,
               "council_gemini_pictures": MODE == "members"})
winhelpers.hide_engine_console()
hub = EventHub(projects.history_file)
eng = engine_mod.Engine(hub)
slug = projects.create("Recipe box")["slug"]
folder = projects.project_dir(slug)
sess = eng.session(slug)


def wait(coro, seconds=400):
    return asyncio.run_coroutine_threadsafe(coro, eng.loop).result(seconds)


def report(**more):
    rows = [r for r in usage.project_rows(slug)]
    out = {**more, "council": council.log(slug), "usage": [{k: r.get(k) for k in ("who", "model", "in", "out", "cost")} for r in rows]}
    (WORK / "result.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if MODE == "members":
    try:
        print("Gemini models this key can use:", ", ".join(brains.list_models("gemini")), flush=True)
    except brains.BrainError as e:
        print("Gemini list failed:", e, flush=True)
    sess.build_options()
    print("members:", [f"{council.label(b)} ({b['role']})" for b in council.members()], flush=True)
    t0 = time.time()
    out = wait(sess.tool_handlers["ask_council"]({
        "question": "Where should a small recipe app for one person on one Windows PC keep its recipes: one SQLite file or one text file per recipe?",
        "context": "About 300 recipes with a photo each. The user wants search by ingredient and an easy backup. Python, no server, no internet.",
        "your_answer": "One SQLite file for the recipes and a folder for the photos: search is easy and a backup is copying one folder.",
        "scout_report": "", "topic": ""}))
    print(f"decision: {time.time() - t0:.0f} s\n{out['content'][0]['text'][:6000]}\n", flush=True)
    rec = council.log(slug)[-1]
    wait(sess.tool_handlers["council_decision"]({"id": rec["id"], "decision": "One SQLite file plus a folder with the photos.",
                                                 "reason": "Search by ingredient is built in, and a backup is copying one folder."}))
    src = folder / "result.jpg"
    shutil.copy(sys.argv[3], src)
    prf = proof.write(slug, "REQ-1", [src], [], [], {"who": "Tester", "what_was_run": "w", "result": "r", "meets": "yes", "requirement_text": "t"})
    t0 = time.time()
    j = wait(tools_council.judge_result(sess, "A calm landscape picture to use as a desktop background.",
                                        "it shows a landscape, is sharp, has no text or logo, and leaves quiet room for desktop icons", prf, "REQ-1"))
    print(f"picture: {time.time() - t0:.0f} s\n{json.dumps(j, indent=1)}", flush=True)
    report()
else:
    (folder / "REQUIREMENTS.md").write_text("# Recipe box\n\n## Problem\nOne person keeps 300 recipes on paper and cannot find them by ingredient.\n\n"
                                            "## Requirements\n- **REQ-1** When the user types an ingredient, then all recipes with it are listed.\n"
                                            "- **REQ-2** When the user adds a recipe with a photo, then both are kept after a restart.\n\n"
                                            "## Agreed\nOne person, one Windows PC, no internet, backup by copying a folder.\n", encoding="utf-8")
    projects.update(slug, phase="architecture", architecture_started=time.time(), hard_part={"status": "none", "why": "nothing uncertain"})
    seen, done = [], threading.Event()
    ask = eng.respond

    def watch():
        answered = set()
        while not done.is_set():
            for ev in hub.history(slug):
                if ev.get("status") != "pending" or ev["id"] in answered:
                    continue
                answered.add(ev["id"])
                seen.append(ev["type"])
                print("card:", ev["type"], str(ev.get("title") or ev.get("question") or "")[:150], flush=True)
                if ev["type"] == "architecture":
                    ask(ev["id"], {"approved": False, "feedback": "Fine, I will approve it later. Stop here."})
                    done.set()
                elif ev["type"] == "choice":
                    ask(ev["id"], {"value": (ev.get("options") or ["You decide"])[0]})
                else:
                    ask(ev["id"], {"approved": True})
            time.sleep(0.5)
    threading.Thread(target=watch, daemon=True).start()
    t0 = time.time()
    eng.send_message(slug, "The requirements are in REQUIREMENTS.md and everything about how it is used is agreed there. I have no wishes about the "
                           "technique: do not ask me questions, choose what you recommend, and ask for the approval of the architecture now.")
    done.wait(600)
    eng.stop(slug)
    kinds = [e["type"] for e in hub.history(slug)]
    recs = council.log(slug)
    print("order of cards:", [k for k in kinds if k in ("council", "architecture", "choice", "approval")])
    print(f"{time.time() - t0:.0f} s; asked by himself: {bool(recs)}; decided: {[r.get('decision') for r in recs]}; reason: {[r.get('reason') for r in recs]}")
    report(order=kinds, seen=seen)
print("cost per row:", [(r["who"], r["in"], r["out"], round(usage.est_cost(r), 4)) for r in usage.project_rows(slug)], flush=True)
eng.shutdown()
