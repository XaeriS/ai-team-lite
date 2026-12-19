"""V2-6: what the team may do alone and what asks first, decided by Claude's engine with app/rules.py.

The guard hook only looks at file paths, the plan and the test-tool rule; commands are judged by auto mode and the
ask rules (both shells). Verified against the real engine in spikes/iter1_engine.py and spikes/iter2_checks.py."""
import json
import tempfile
from pathlib import Path

import pytest

from app import rules
from tests.fakeclaude import rule_matches

PROJECT = Path(tempfile.gettempdir()).parent / "proj-v2-rules"   # outside temp, like a real project folder
INSTALL = Path("C:/Programs/AI Team Lite")


def _guard(tool, inp, plan=True):
    return rules.guard(tool, inp, project=PROJECT, install=INSTALL, plan_approved=plan)


def _verdict(tool, inp, strict=False):
    """What the engine's rules say (without the hook and auto mode): deny, ask, allow or None."""
    perms = rules.permission_settings(strict)["permissions"]
    for kind in ("deny", "ask", "allow"):
        if any(rule_matches(r, tool, inp, PROJECT) for r in perms[kind]):
            return kind
    return None


# ---- the settings -------------------------------------------------------------------------------------------
def test_settings_are_valid_json_without_the_coauthor_line():
    s = json.loads(rules.settings_json(False))
    assert s["includeCoAuthoredBy"] is False and set(s["permissions"]) == {"allow", "ask", "deny"}


@pytest.mark.parametrize("shell", ["Bash", "PowerShell"])
@pytest.mark.parametrize("cmd", ["git push origin main", "winget install Git.Git", "setx PATH x", "pip install requests",
                                 "reg add HKCU\\x", "Set-ExecutionPolicy Bypass", "schtasks /create /tn x"])
def test_risky_commands_ask_in_both_shells(shell, cmd):
    assert _verdict(shell, {"command": cmd}) == "ask"


@pytest.mark.parametrize("cmd", ["git status", "python main.py", "mkdir build", "Remove-Item -Recurse build"])
def test_project_commands_are_left_to_auto_mode(cmd):
    assert _verdict("PowerShell", {"command": cmd}) is None


@pytest.mark.parametrize("tool", sorted(rules.ASK_TOOLS))
def test_every_github_step_asks_even_though_the_app_tools_are_allowed(tool):
    assert _verdict(tool, {}) == "ask"
    assert _verdict("mcp__aiteam__record_questions", {}) == "allow"


def test_reading_the_signin_or_saved_keys_is_denied(isolated):
    for p in rules.private_paths():
        for tool in ("Read", "Edit", "Write"):
            assert _verdict(tool, {"file_path": str(Path(p) / "x.json")}) == "deny", (tool, p)


def test_project_files_change_alone_except_in_strict_mode(isolated):
    inp = {"file_path": str(PROJECT / "main.py")}
    assert _verdict("Edit", inp) == "allow"
    assert _verdict("Edit", inp, strict=True) is None   # permission mode "default": the engine asks
    assert _verdict("Read", inp, strict=True) == "allow"


# ---- the guard hook -----------------------------------------------------------------------------------------
def test_writing_outside_the_safe_places_asks():
    assert _guard("Write", {"file_path": "C:/Users/someone/Documents/x.txt"})[0] == "ask"
    assert _guard("Write", {"file_path": str(PROJECT / "main.py")}) is None
    assert _guard("Write", {"file_path": str(Path(tempfile.gettempdir()) / "x.txt")}) is None
    assert _guard("Write", {"file_path": str(INSTALL / "node" / "x.js")}) is None
    assert _guard("Write", {"file_path": str(PROJECT / ".." / "other" / "x.py")})[0] == "ask"   # '..' resolved


def test_nothing_is_built_before_the_plan():
    assert _guard("Write", {"file_path": str(PROJECT / "main.py")}, plan=False)[0] == "ask"
    assert _guard("Write", {"file_path": str(PROJECT / "REQUIREMENTS.md")}, plan=False) is None
    assert _guard("Agent", {"subagent_type": "developer"}, plan=False)[0] == "ask"
    for helper in ("scout", "challenger", "diagrammer"):
        assert _guard("Agent", {"subagent_type": helper}, plan=False) is None
    for tool in rules.PLAN_TOOLS:
        assert _guard(tool, {}, plan=False)[0] == "ask" and _guard(tool, {}) is None


@pytest.mark.parametrize("shell", ["Bash", "PowerShell"])
def test_tests_from_a_shell_are_refused_in_both_shells(shell):   # CR-10
    d = _guard(shell, {"command": ".venv\\Scripts\\python -m pytest -q"})
    assert d[0] == "deny" and "run_tests" in d[1]


def test_window_screenshot_runs_only_the_projects_own_start_command():
    shot = lambda target, plan=True: _guard("mcp__aiteam__take_screenshot", {"kind": "window", "target": target}, plan)
    assert shot("python main.py") is None
    assert shot("python main.py", plan=False)[0] == "ask"
    assert shot("python main.py; Remove-Item -Recurse C:\\")[0] == "ask"
    assert _guard("mcp__aiteam__take_screenshot", {"kind": "web", "target": "http://127.0.0.1:8000"}) is None


def test_hook_output_has_the_engines_shape():
    assert rules.hook_output(None) == {}
    out = rules.hook_output(("ask", "why"))["hookSpecificOutput"]
    assert out == {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "why"}


def test_the_lead_does_not_code():   # V2-2
    lead = lambda path: rules.guard("Edit", {"file_path": str(PROJECT / path)}, project=PROJECT, install=INSTALL,
                                    plan_approved=True, lead=True)
    d = lead("main.py")
    assert d[0] == "deny" and "developer" in d[1]
    assert lead("REQUIREMENTS.md") is None and lead("STATUS.md") is None and lead(".aiteam/notes.json") is None
    assert _guard("Edit", {"file_path": str(PROJECT / "main.py")}) is None   # a worker may
