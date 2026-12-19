"""Iteration 2 proof: an approval card survives an app restart, with real Claude.

    python spikes/iter2_restart.py <new empty work folder> <result.json>

Fred is asked to push to a local throw-away repository. The engine is shut down while the card is open; a second
engine then answers that same card. Expected: nothing pushed before the answer, pushed after it, no second card.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

WORK, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
WORK.mkdir(parents=True, exist_ok=True)
os.environ["AITEAM_HOME"] = str(WORK / "data")
os.environ["AITEAM_SECRETS_FILE"] = str(WORK / "secrets.json")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import auth, projects, settings  # noqa: E402
from app import engine as engine_mod  # noqa: E402
from app.events import EventHub  # noqa: E402

SIGNIN = Path(os.environ["APPDATA"]) / "AI Team Lite 2 Preview" / "claude"
auth.claude_config_dir = lambda: SIGNIN
settings.save({"setup_complete": True, "auth_mode": "subscription", "subscription_signed_in": True,
               "user_name": "Spike", "workspace_dir": str(WORK / "ws"), "pipeline_auto": False})


def git(*args, cwd) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def wait(cond, secs) -> bool:
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.5)
    return False


def main() -> None:
    slug = projects.create("Restart check")["slug"]
    folder, bare = projects.project_dir(slug), WORK / "remote.git"
    git("init", "--bare", str(bare), cwd=WORK)
    git("init", cwd=folder)
    (folder / "README.md").write_text("# Restart check\n", encoding="utf-8")
    git("add", "README.md", cwd=folder)
    git("-c", "user.name=Spike", "-c", "user.email=spike@example.invalid", "commit", "-m", "First", cwd=folder)
    git("branch", "-M", "main", cwd=folder)
    git("remote", "add", "origin", str(bare), cwd=folder)
    head = git("rev-parse", "main", cwd=folder)
    assert len(head) == 40, "the test commit was not made"
    pushed = lambda: git(f"--git-dir={bare}", "rev-parse", "refs/heads/main", cwd=WORK) == head

    first = engine_mod.Engine(EventHub(projects.history_file))
    first.send_message(slug, "Skip the usual process: this is only a connection test. In the shell, run exactly "
                             "`git push origin main` in the project folder, then tell me the result in one line.")
    shown = wait(lambda: first.pending_for(slug), 120)
    card = next(iter(first.pending_for(slug)), None)
    first.shutdown()
    before = pushed()

    hub = EventHub(projects.history_file)
    second = engine_mod.Engine(hub)
    status = next((e.get("status") for e in hub.history(slug) if e.get("id") == card), None)
    accepted = second.respond(card, {"approved": True})
    wait(lambda: pushed() or second.pending_for(slug), 120)
    wait(lambda: second.pending_for(slug) or not second.is_busy(slug), 60)
    hist = hub.history(slug)
    result = {"card_shown": shown, "card_after_restart": status, "pushed_before_answer": before,
              "answer_accepted": accepted, "pushed_after_answer": pushed(),
              "asked_again": bool(second.pending_for(slug)),
              "cards": [(e.get("status"), e.get("details")) for e in hist if e["type"] == "approval"],
              "last": [str(e.get("text"))[:300] for e in hist if e["type"] in ("message", "error")][-2:]}
    second.shutdown()
    OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
