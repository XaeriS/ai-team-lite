"""App settings, stored as JSON in the data folder. Secrets are NOT stored here (see secrets_store)."""
from __future__ import annotations

import threading
from pathlib import Path

from . import paths, safefile

DEFAULTS = {
    "setup_complete": False,
    "spell_check": True,       # L38: spelling help in the message box
    "spell_languages": None,   # None = English plus the language Windows is set to
    "spell_words": [],         # words the user added to their dictionary
    "scorecard_online": True,   # L49: ask osv.dev about known problems in the packages a project uses
    "docs_fresh": True,   # L41: STATUS.md (and a README once the app runs) must follow each iteration
    "tests_hidden_desktop": True,   # L32: test runs on a hidden Windows desktop, so their windows never flash on screen
    "workspace_dir": "",
    "approval_mode": "plan",   # "plan": after you approve a plan, agents may work inside the project freely
                               # "strict": every action outside reading files asks you first
    "github_login": "",
    "auth_mode": "",                 # "api_key" | "subscription" ("" = not chosen yet)
    "subscription_signed_in": False, # last result of `claude auth status`
    # hands-free talking
    "voice_end_mode": "both",        # "word" | "silence" | "both"
    "voice_end_word": "copy",
    "voice_silence_seconds": 3,
    "voice_review": False,           # True: put the text in the box instead of sending it
    "voice_auto_listen": True,       # listen again automatically when Fred has finished
    "voice_model": "base",           # "base" (fast) | "small" (more accurate, slower)
    "voice_language": "auto",
    # council brains and work scheduling
    "brains": [],                    # [{"id", "provider", "model", "enabled"}]
    "max_parallel": 2,               # how many projects may work at the same time
    "iteration_pause": False,        # default for new plans: pause for release after each iteration
    "pipeline_auto": True,           # continue approved iterations across projects when slots are free
    "pipeline_order": [],            # project slugs in master-plan order
    "cap_context": True,             # fresh, small context per iteration to save tokens (item 48)
    # 0.8.0
    "skills": {},                    # skill key -> on/off (default on), see skills.py
    "council_members": [],           # council brain ids ([] = every usable helper brain)
    "council_claude": ["opus", "sonnet", "haiku"],   # V2-7: Claude models on the council
    "council_auto": True,            # V2-7: asked by itself at the big moments
    "council_cap": 1.0,              # V2-7: USD per question at API prices; the dearest members stay out above it
    "council_gemini_pictures": False,  # V2-7: pictures and files of projects may go to Google
    "gemini_added": False,
    "prior_art": True,               # Scout checks the web for existing solutions before Mat
    "challenge_level": "normal",     # 0.14 (item 79): how hard Fred pushes back: gentle | normal | firm
    "tests_first": True,             # tests written and failing before the code (enforced at commit)
    "hard_part_first": True,         # V2-3: the riskiest capability is proven with real data before anything is planned
    "real_proof": True,              # V2-4: an iteration is saved only when each requirement has a real proof
    "light_cleanup": True,           # quick clean-up of changed files before each iteration commit
    "version_cleanup": True,         # add a whole-codebase "Clean-up" iteration to each plan
    "ollama_autostart": True,        # start Ollama when a local brain is needed
    "close_to_tray": False,          # the X button hides AI Team Lite to the tray instead of quitting (item 67)
    "flash_taskbar": True,           # REQ-28: flash the taskbar button while a project waits for me
    "full_test_timeout_min": 20,    # CR-10: time limit of a full test run, in minutes
    "compact_earlier": True,        # CR-7: the engine compacts the conversation earlier (fewer tokens)
    "ollama_stop_on_exit": False,    # stop Ollama when AI Team Lite closes (only if AI Team Lite started it)
    "auto_resume": False,            # resume interrupted work automatically at start
    "user_name": "",
    "installer_dir": str(Path.home() / "Downloads"),   # CR-6: where "Generate the installer" puts the setup file
    "telegram_chat_id": None,        # L17: the owner's own Telegram chat (linked once with a code)
    "telegram_bot": "",              # the bot's @username, to show in Settings
    "telegram_high_risk_on_phone": False,  # high-risk approvals only at the PC unless switched on
}
# Settings Fred is allowed to change through his save_setting tool.
AGENT_EDITABLE = {"workspace_dir", "approval_mode", "user_name"}

_lock = threading.Lock()


def _file() -> Path:
    return paths.data_dir() / "settings.json"


def load() -> dict:
    data = safefile.read_json(_file(), {})   # L34
    return {**DEFAULTS, **(data if isinstance(data, dict) else {})}


def save(changes: dict) -> dict:
    with _lock:
        data = load()
        data.update(changes)
        safefile.write_json(_file(), data)   # L34: retried if Windows briefly refuses the file
    if "prices" in changes:
        from . import models   # the price table is kept for a moment (L59): forget it when it changes
        models.forget_prices()
    return data


def workspace() -> Path:
    ws = load()["workspace_dir"] or str(paths.default_workspace())
    p = Path(ws).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p
