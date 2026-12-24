"""What the team may do alone and what asks you first (V2-6).

Claude's engine decides, with these rules plus its auto mode (a safety model that judges each action in context):
- allowed rules run without a card;
- "ask" rules, and the guard hook below, bring an approval card to the AI Team Lite window (and the phone);
- denied rules are refused.
Every shell rule exists for Bash and for PowerShell: on Windows the engine uses both (spike, iteration 1).
The guard hook only looks at file paths and the test-tool rule, never at command text: commands are judged by
auto mode and the ask rules.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .engine_const import SHELLS


# command prefix -> (why it asks, risk). Each one asks before it runs, whatever the mode.
ASK_COMMANDS: dict[str, tuple[str, str]] = {
    "git push": ("it publishes to GitHub or another remote", "medium"),
    "winget": ("it installs or removes software on the PC", "high"),
    "choco": ("it installs or removes software on the PC", "high"),
    "scoop": ("it installs or removes software on the PC", "high"),
    "msiexec": ("it installs or removes software on the PC", "high"),
    "pip install": ("it installs a Python package", "medium"),
    "python -m pip install": ("it installs a Python package", "medium"),
    "npm install -g": ("it installs a program for the whole PC", "high"),
    "setx": ("it changes a Windows setting (environment variable)", "high"),
    "reg add": ("it changes the Windows registry", "high"),
    "reg delete": ("it changes the Windows registry", "high"),
    "Set-ItemProperty": ("it changes a Windows setting", "high"),
    "New-ItemProperty": ("it changes a Windows setting", "high"),
    "Remove-ItemProperty": ("it changes a Windows setting", "high"),
    "Set-ExecutionPolicy": ("it changes Windows security settings", "high"),
    "schtasks": ("it changes scheduled tasks", "high"),
    "sc config": ("it changes a Windows service", "high"),
    "sc create": ("it changes a Windows service", "high"),
    "sc delete": ("it changes a Windows service", "high"),
    "icacls": ("it changes who may use files", "high"),
    "takeown": ("it changes who owns files", "high"),
    "runas": ("it runs a program as another user or administrator", "high"),
}
# the app's own tools that always ask (publishing)
ASK_TOOLS = {"mcp__aiteam__github_create_repo": ("it creates a repository on your GitHub account", "medium"),
             "mcp__aiteam__github_push": ("it uploads the project to GitHub", "medium"),
             "mcp__aiteam__github_release": ("it publishes a version on GitHub", "medium")}
READ_ONLY = ["Read", "Glob", "Grep", "LS", "NotebookRead", "TodoWrite", "WebSearch", "WebFetch", "ToolSearch",
             "BashOutput"]
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
PROVERS = {"developer", "tester"}   # V2-3: may work on the hard part, in experiments/, before there is a plan
# the app's own tools that start or package the project: only once a plan is approved (L52b-c, L65)
PLAN_TOOLS = {"mcp__aiteam__launch_for_user", "mcp__aiteam__package_app", "mcp__aiteam__add_ci"}


def private_paths() -> list[Path]:
    """What the team must never read or change: Claude's sign-in and the saved-keys fallback file."""
    from . import auth, secrets_store
    out = [auth.claude_config_dir(), Path.home() / ".ai-team-lite" / "secrets.json"]
    f = secrets_store._fallback_file()
    if f:
        out.append(Path(f))
    return out


def _rule_path(p: Path) -> str:
    """An absolute path in the engine's rule syntax: //C:/folder/**."""
    return "//" + str(p).replace("\\", "/").lstrip("/") + "/**"


# Continuing a finished worker runs it in the background, where the app cannot follow it: the project looked idle and the
# work stalled (live run of iteration 3). The lead starts a fresh worker instead.
NO_RESUME = "SendMessage"
# REQ-31: the Ideas chat reads untrusted text (imported GitHub issues): no built-in tool at all, only these two
IDEAS_TOOLS = ["mcp__aiteam__record_idea_review", "mcp__aiteam__ask_choice"]
IDEAS_DENY = [*SHELLS, "Read", "Glob", "Grep", "LS", "Write", "Edit", "MultiEdit", "NotebookEdit", "NotebookRead",
              "WebFetch", "WebSearch", "Task", "Agent", "TodoWrite", "BashOutput", "Skill", NO_RESUME]


def permission_settings(strict: bool) -> dict:
    """The engine settings for one session. strict: every change asks (setup, or approval mode "Always")."""
    ask = [f"{s}({c}:*)" for s in SHELLS for c in ASK_COMMANDS] + list(ASK_TOOLS)
    deny = [f"{t}({_rule_path(p)})" for p in private_paths() for t in ("Read", "Edit", "Write")]
    # the app's own tools run alone (they check the approved plan themselves); the publishing ones above still ask,
    # because "ask" wins over "allow" in the engine
    allow = [*READ_ONLY, "mcp__aiteam"]
    if not strict:
        allow += ["Edit(./**)", "Write(./**)", "MultiEdit(./**)", "NotebookEdit(./**)"]
    return {"permissions": {"allow": allow, "ask": ask, "deny": deny}, "includeCoAuthoredBy": False}


def settings_json(strict: bool) -> str:
    return json.dumps(permission_settings(strict))


def why_asked(tool: str, tool_input: dict) -> tuple[str, str]:
    """(reason, risk) for a card: which rule asked. Used only to word the card, never to decide."""
    if tool in ASK_TOOLS:
        return ASK_TOOLS[tool]
    if tool in SHELLS:
        cmd = " ".join(str(tool_input.get("command") or "").split())
        for prefix, why in ASK_COMMANDS.items():
            if cmd.lower().startswith(prefix.lower()):
                return why
        return "it runs a command that needs your approval", "medium"
    return "it needs your approval", "medium"


def _inside(path: str, roots: list[Path]) -> bool:
    try:
        p = Path(os.path.expandvars(path)).resolve()
    except (OSError, ValueError, RuntimeError):
        return False
    for r in roots:
        try:
            p.relative_to(r.resolve())
            return True
        except (ValueError, OSError):
            continue
    return False


def safe_write_roots(project: Path, install: Path) -> list[Path]:
    """Places the team may change without asking: the project, Windows' temp folder, AI Team Lite's own folder."""
    return [project, Path(tempfile.gettempdir()), install]


LEAD_WRITES = (".md", ".txt")   # the lead keeps the documents; everything else is the builder's work


def _is_document(path: str, project: Path) -> bool:
    flat = path.replace("\\", "/")
    return path.lower().endswith(LEAD_WRITES) or "/.aiteam/" in flat or not _inside(path, [project])


def guard(tool: str, tool_input: dict, *, project: Path, install: Path, plan_approved: bool,
          lead: bool = False, proving: bool = False) -> tuple[str, str] | None:
    """The guard hook's decision for one tool call: None (let the engine decide), ("ask", why) or ("deny", why).
    lead: the call comes from the lead (Fred or Mat), not from a worker agent.
    proving: the user agreed to prove the hard part, so experiments/ may be built before there is a plan."""
    from . import policy
    if tool == NO_RESUME:
        return "deny", ("A finished worker is not continued. Start a new one with the Agent tool and put what it needs in the "
                        "brief: the earlier report, the files and what must change.")
    if tool in WRITE_TOOLS:
        path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        if not path:
            return "ask", "it changes a file the app cannot see"
        if any(_inside(path, [p]) for p in private_paths()):
            return "deny", "Claude's sign-in and the saved keys are never changed by the team."
        if not _inside(path, safe_write_roots(project, install)):
            return "ask", "it changes a file outside the project folder"
        if not plan_approved and not _is_document(path, project) \
                and not (proving and _inside(path, [project / "experiments"])):
            return "ask", "no plan is approved yet, so nothing is built"
        if lead and not _is_document(path, project):   # V2-2: the lead manages, the builder builds
            return "deny", ("You are the lead: you do not change the project's code or files yourself. Brief the "
                            "\"developer\" worker with the Agent tool (the task, its files, its test, the acceptance "
                            "criteria) and check its report. You keep the documents (.md) up to date.")
    if tool in SHELLS:
        refusal = policy.test_runner_in_shell(str(tool_input.get("command") or ""))
        if refusal:
            return "deny", refusal
    if policy.fetch_leaks_key(tool, tool_input):
        return "ask", "the web address contains one of your saved keys"
    if tool == "mcp__aiteam__take_screenshot" and str(tool_input.get("kind") or "") != "web":
        if not (plan_approved and policy.is_plain_app_start(str(tool_input.get("target") or ""))):
            return "ask", "it starts a program that is not clearly the project's own app"
    if tool in PLAN_TOOLS and not plan_approved:
        return "ask", "no plan is approved yet"
    if tool in ("Agent", "Task") and not plan_approved \
            and str(tool_input.get("subagent_type") or "").lower() not in policy.EARLY_WORKERS | (PROVERS if proving else set()):
        return "ask", "no plan is approved yet, so no builder starts"
    return None


def hook_output(decision: tuple[str, str] | None) -> dict:
    if not decision:
        return {}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision[0],
                                   "permissionDecisionReason": decision[1]}}
