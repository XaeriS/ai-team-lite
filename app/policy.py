"""Workflow checks the engine's rules cannot express (V2-6). Not a security guard: what the team may do is decided
by Claude's engine with app/rules.py (auto mode, ask rules and the guard hook).

- CR-10: tests run only through the run_tests tool, never from an agent's own shell.
- What counts as a plain test command or the project's own start command (run_tests, take_screenshot).
- A web address must never carry one of the saved keys.
"""
from __future__ import annotations

import posixpath
import re
from urllib.parse import unquote

from . import paths

# helpers that only read, search the web or draw diagrams: they may start before a plan is approved
EARLY_WORKERS = {"scout", "challenger", "diagrammer"}
ABS_PATH = re.compile(r"""(?i)(?<![\w/])([a-z]:[\\/][^\s"'|;&]*|/[a-z]/[^\s"'|;&]*)""")


QUOTED_PATH = re.compile(r"""(?i)(["'])((?:[a-z]:[\\/]|/[a-z]/)[^"']*)\1""")


def _abs_paths_outside(command: str, allowed_roots: list[str]) -> list[str]:
    roots = [r.replace("\\", "/").lower().rstrip("/") for r in allowed_roots if r]
    found = [m.group(2) for m in QUOTED_PATH.finditer(command)]
    rest = QUOTED_PATH.sub(" ", command)
    found += [m.group(1) for m in ABS_PATH.finditer(rest)]
    out = []
    base = roots[0] if roots else ""
    for tok in re.split(r"""[\s"'=]+""", rest):   # relative parts that climb out of the project folder ('..\x')
        t = tok.replace("\\", "/")
        if base and not re.match(r"(?i)^([a-z]:)?/", t) and "://" not in t and ".." in t.split("/"):
            full = posixpath.normpath(posixpath.join(base, t))
            if not any(full == r or full.startswith(r + "/") for r in roots):
                out.append(tok)
    for raw in found:
        p = raw.replace("\\", "/").lower()
        if re.match(r"^/[a-z]/", p):  # git-bash style /c/Users -> c:/users
            p = p[1] + ":" + p[2:]
        if not any(p == r or p.startswith(r + "/") for r in roots):
            out.append(raw)
    return out


_PY = r"""(?:"[^"\n]*[\\/]|'[^'\n]*[\\/]|(?:[\w.\-:]+[\\/])*)?(?:python3?|py)(?:\.exe)?["']?"""
TEST_RUNNER = re.compile(
    r"(?i)^\s*(?:" + _PY + r"\s+(?:-3(?:\.\d+)?\s+)?-m\s+(?:pytest|unittest)"
    r"|(?:(?:[\w.\-]+[\\/])*)pytest(?:\.exe)?"
    r"|(?:npm|yarn|pnpm)\s+(?:run\s+)?test)(?:\s+[^\s].*)?\s*$")
TEST_META = re.compile(r"""[;&|<>`\r\n]|\$\(|\$\{|%|(?:^|[\s"'=\\/])\.\.(?:[\\/\s"']|$)""")   # also '..' (leaving the project)


def is_test_command(command: str) -> bool:
    """Only a plain test-runner call (python -m pytest/unittest, pytest, npm/yarn/pnpm test): one command, no chaining."""
    c = command or ""
    return bool(c.strip()) and not TEST_META.search(c) and bool(TEST_RUNNER.match(c))


def test_command_ok(command: str, folder) -> bool:
    """The guard of every tests run (run_tests, tests first, before commit): a plain test command whose absolute
    paths all stay inside the project folder or the Python homes."""
    return is_test_command(command) and not _abs_paths_outside(command, [str(folder), *paths.python_homes()])


SHELL_WRAPPER = re.compile(
    r"(?i)^\s*(?:\$env:\w+\s*=\s*\S+\s+|\w+=\S*\s+|nohup\s+|start\s+/b\s+|cmd(?:\.exe)?\s+/[ck]\s+|"
    r"(?:powershell|pwsh)(?:\.exe)?\s+(?:-\w+\s+)*?-(?:command|c)\s+)")
START_PROCESS_TEST = re.compile(r"(?i)^\s*start-process\b.*(?:-m\s+(?:pytest|unittest)\b|\bpytest(?:\.exe)?\b)")


def test_runner_in_shell(command: str) -> str:
    """CR-10: an agent must not run pytest/unittest from its own shell. '' = fine, else the refusal text."""
    for seg in re.split(r"&&|\|\||[;&|\n]", command or ""):
        seg = seg.strip().strip("()")
        for _ in range(6):   # peel wrappers: VAR=x, nohup, cmd /c, powershell -Command "..."
            peeled = SHELL_WRAPPER.sub("", seg, count=1).strip().strip("()\"'")
            if peeled == seg:
                break
            seg = peeled
        if TEST_RUNNER.match(seg) or START_PROCESS_TEST.search(seg):
            return ("Do not run tests from the shell: it can leave test processes running. "
                    "Use the run_tests tool instead (it stops every test process when the run ends).")
    return ""


SAFE_START = re.compile(r"""(?ix)^\s*(?:\.?[\\/])?(?:run\.bat|run\.cmd|main\.py|app\.py|(?:\.venv[\\/]Scripts[\\/])?(?:python|pythonw|py)(?:\.exe)?\s+[\w./\\-]+\.py|npm\s+(?:run\s+)?start)(?:\s+[\w./\\=:-]+)*\s*$""")


def is_plain_app_start(command: str) -> bool:
    """A single clearly-the-project's-own start command (run.bat, python main.py, npm start)."""
    c = command or ""
    return bool(c.strip()) and not TEST_META.search(c) and bool(SAFE_START.match(c))


def fetch_leaks_key(tool: str, tool_input: dict) -> bool:
    """H-4: a web address that contains one of the saved keys would send it to a stranger."""
    if tool == "WebFetch":
        url = str(tool_input.get("url") or "")
    elif tool == "mcp__aiteam__take_screenshot" and str(tool_input.get("kind") or "") == "web":
        url = str(tool_input.get("target") or "")
    else:
        return False
    from . import secrets_store
    seen = url + " " + unquote(url)
    for name in ("anthropic_api_key", "github_token"):
        key = secrets_store.get_secret(name)
        if key and len(key) >= 8 and (key in seen or key[:12] in seen):
            return True
    return False
