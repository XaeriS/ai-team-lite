"""Running a project's tests for the team (L21, L22).

- The model gets a compact result: totals plus only the failing tests and their error lines. The full log is saved in
  reports/test-logs/ for the user and IT. Long passing logs no longer fill the AI's context.
- While building, only the tests related to the changed files run (pytest); the full suite still runs before every
  commit (commit_iteration), so nothing is saved without all tests passing.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shlex
import subprocess
import time
from pathlib import Path

from . import paths, procmem, sandbox, settings, winhelpers

log = logging.getLogger(__name__)
LOG_DIR = Path("reports") / "test-logs"
KEEP_LOGS = 20
SKIP_DIRS = {".git", ".aiteam", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist", ".pytest_cache"}
NO_WINDOW = 0x08000000 if paths.IS_WINDOWS else 0
SHORT_TIMEOUT = 300   # runs while building
TIMEOUT_HINT = (" Do not run the tests from a shell: use the run_tests tool, which stops every test process when the "
                "run ends. If the suite is simply long, ask the user to raise the time limit in Settings.")


def full_timeout() -> int:
    """Seconds allowed for a full test run (setting 'full_test_timeout_min', 5..240 minutes, default 20)."""
    v = settings.load().get("full_test_timeout_min", 20)
    if isinstance(v, bool) or not isinstance(v, int):
        v = 20
    return max(5, min(240, v)) * 60


def _norm_exe(p) -> str:
    return str(p or "").replace("\\", "/").rstrip("/").lower()


def _list_processes() -> list[dict]:
    """Every process as {pid, name, exe, cmdline} (seam for tests)."""
    if not paths.IS_WINDOWS:
        return []
    ps = ("Get-CimInstance Win32_Process | Select-Object @{n='pid';e={$_.ProcessId}},@{n='name';e={$_.Name}},"
          "@{n='exe';e={$_.ExecutablePath}},@{n='cmdline';e={$_.CommandLine}} | ConvertTo-Json -Compress")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30,
                         creationflags=NO_WINDOW, encoding="utf-8", errors="replace").stdout
    data = json.loads(out) if out.strip() else []
    return [d for d in ([data] if isinstance(data, dict) else data) if isinstance(d, dict)]


def _stop_process(pid: int) -> None:
    """Stop one process (seam for tests)."""
    subprocess.run(["taskkill", "/F", "/PID", str(int(pid))], capture_output=True, timeout=30, creationflags=NO_WINDOW)


def sweep_leftover_workers(project_dir=None) -> list[int]:
    """CR-10: stop leftover pytest-xdist workers (a project .venv Python or the bundled Python running the xdist
    bootstrap). Returns the stopped pids and logs them. Never stops this process; never raises."""
    stopped: list[int] = []
    try:
        bundled = _norm_exe(paths.bundled_python())
        venv = _norm_exe(Path(project_dir) / ".venv" / "Scripts" / "python.exe") if project_dir else ""
        for pr in _list_processes():
            pid = pr.get("pid")
            cmd = str(pr.get("cmdline") or "").lower()
            exe = _norm_exe(pr.get("exe"))
            if not isinstance(pid, int) or pid == os.getpid() or not ("xdist" in cmd or "execnet" in cmd):
                continue
            ours = exe == bundled or exe == venv or exe.endswith("/.venv/scripts/python.exe")   # any project's .venv
            if not ours:
                continue
            try:
                _stop_process(pid)
                stopped.append(pid)
            except Exception:  # noqa: BLE001
                log.exception("could not stop leftover test worker %s", pid)
        if stopped:
            log.info("stopped leftover test workers: %s", stopped)
    except Exception:  # noqa: BLE001
        log.exception("sweep of leftover test workers failed")
    return stopped


def run(command: str, cwd: Path, timeout: int = 300) -> tuple[bool, str]:
    """Run a test command; returns (passed, full output). Leftover workers are swept afterwards (CR-10)."""
    try:
        return _run(command, cwd, timeout)
    finally:
        sweep_leftover_workers(cwd)


def _run(command: str, cwd: Path, timeout: int) -> tuple[bool, str]:
    env = {**os.environ, "PATH": paths.tool_path(), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    hidden_desktop = settings.load().get("tests_hidden_desktop", True)
    if sandbox.enabled() and sandbox.available():
        return _run_boxed(command, cwd, env, timeout, hidden_desktop)
    if hidden_desktop:
        # L32: out of sight, on a desktop the user never sees; the normal way if Windows does not allow it
        try:
            hidden = winhelpers.run_on_hidden_desktop(command, cwd, env, timeout)
        except OSError:
            hidden = None
        if hidden is not None:
            code, output = hidden
            return (False, output + f"\nTests timed out after {timeout} s.") if code == -1 else (code == 0, output)
    with subprocess.Popen(command, cwd=str(cwd), shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          env=env, creationflags=NO_WINDOW, encoding="utf-8", errors="replace") as p:
        procmem.register_folder(cwd, p.pid, "tests")
        job = winhelpers.KillJob(p.pid)   # CR-10
        try:
            out, err = p.communicate(timeout=timeout)
            return p.returncode == 0, (out or "") + (err or "")
        except subprocess.TimeoutExpired:
            job.kill()
            p.communicate()
            return False, f"Tests timed out after {timeout} s." + TIMEOUT_HINT
        finally:
            job.close()
            procmem.forget(p.pid)


def _run_boxed(command: str, cwd: Path, env: dict, timeout: int, hidden_desktop: bool) -> tuple[bool, str]:
    """REQ-22: the test command inside the project's container (on the hidden desktop when that is on).
    When the container cannot be set up the run is refused (never run unboxed while the sandbox is on)."""
    try:
        proc = sandbox.start_process(sandbox.shell_line(command), cwd, cwd, env=env, merge=True,
                                     desktop=winhelpers.TEST_DESKTOP if hidden_desktop else None)
    except OSError as e:
        sandbox.note_unprotected(cwd, str(e))
        return False, ("The tests were not run: the safe box (sandbox) could not be started, and the sandbox is on. "
                       "Fix the sandbox or turn it off in the settings.")
    job = winhelpers.KillJob(getattr(proc, "pid", 0))   # CR-10
    procmem.register_folder(cwd, getattr(proc, "pid", 0), "tests")
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        job.kill()
        proc.kill()
        out, err = proc.communicate()
        return False, (out or "") + (err or "") + f"\nTests timed out after {timeout} s." + TIMEOUT_HINT
    finally:
        job.close()
        procmem.forget(getattr(proc, "pid", 0))
    return proc.returncode == 0, (out or "") + (err or "")


def save_log(folder: Path, label: str, command: str, output: str) -> str:
    """Keep the full output for people (the AI only gets the summary). Returns the path relative to the project."""
    d = folder / LOG_DIR
    try:
        d.mkdir(parents=True, exist_ok=True)
        name = time.strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:30] + ".log"
        (d / name).write_text(f"$ {command}\n\n{output}", encoding="utf-8")
        for old in sorted(d.glob("*.log"))[:-KEEP_LOGS]:
            old.unlink(missing_ok=True)
        return (LOG_DIR / name).as_posix()
    except OSError:
        return ""


_TOTALS = re.compile(r"(\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|warnings?|deselected)(?:, )?)+ in [\d.]+s")
_FAILED = re.compile(r"^(FAILED|ERROR) \S+.*$", re.M)
_ELINE = re.compile(r"^E +.+$", re.M)
_WHERE = re.compile(r"^[\w./\\-]+\.py:\d+: \w+.*$", re.M)


def summarize(output: str, passed: bool, log: str = "", limit: int = 2500) -> str:
    """Totals plus only what failed, in a few lines."""
    lines = (output or "").strip().splitlines()
    total_line = next((ln.strip(" =") for ln in reversed(lines) if _TOTALS.search(ln)), "")
    parts = [("Tests passed." if passed else "Tests FAILED.") + (f" {total_line}" if total_line else "")]
    if not passed:
        failed = [m.group(0) for m in _FAILED.finditer(output or "")]
        if failed:
            more = f"\n… and {len(failed) - 15} more" if len(failed) > 15 else ""
            parts.append("Failing:\n" + "\n".join(failed[:15]) + more)
            where = [m.group(0) for m in _WHERE.finditer(output)][:10]
            errors = [m.group(0) for m in _ELINE.finditer(output)][:25]
            if where:
                parts.append("Where:\n" + "\n".join(where))
            if errors:
                parts.append("Errors:\n" + "\n".join(errors))
        else:  # not pytest, or it stopped before running tests: the end of the output says what happened
            parts.append("\n".join(lines[-30:]))
    elif not total_line:
        parts.append("\n".join(lines[-3:]))
    if log:
        parts.append(f"Full log: {log}")
    text = "\n\n".join(x for x in parts if x)
    return text if len(text) <= limit else text[: limit - 60] + f"\n… (cut here; full log: {log or 'not saved'})"


# ---------------------------------------------------------------------------- L22: only the related tests
def _changed_files(folder: Path, since: float | None) -> list[str]:
    exe = paths.git_exe()
    if exe and (folder / ".git").exists():
        try:
            r = subprocess.run([exe, *paths.GIT_SAFE, "status", "--porcelain", "--untracked-files=all"], cwd=str(folder),
                               capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW,
                               env=paths.git_env())
            files = [line[3:].strip().strip('"').split(" -> ")[-1] for line in r.stdout.splitlines() if len(line) > 3]
            return [f for f in files if f.endswith(".py")]
        except (OSError, subprocess.SubprocessError):
            pass
    out = []
    for f in folder.rglob("*.py"):
        if SKIP_DIRS & set(f.relative_to(folder).parts):
            continue
        try:
            if since is None or f.stat().st_mtime >= since:
                out.append(f.relative_to(folder).as_posix())
        except OSError:
            pass
    return out


def _test_files(folder: Path) -> list[Path]:
    out = []
    for f in folder.rglob("*.py"):
        rel = f.relative_to(folder)
        if SKIP_DIRS & set(rel.parts):
            continue
        if f.name.startswith("test_") or f.name.endswith("_test.py"):
            out.append(f)
    return sorted(out)


def affected(folder: Path, command: str, since: float | None = None) -> tuple[str, str]:
    """(command to run, plain note). Adds only the test files related to what changed; falls back to all tests."""
    if "pytest" not in command:
        return command, "all tests (only pytest projects can pick the related tests)"
    changed = _changed_files(folder, since)
    if not changed:
        return command, "all tests (no changed files found)"
    tests = _test_files(folder)
    pick: list[str] = []
    stems = {Path(c).stem for c in changed if not (Path(c).name.startswith("test_") or Path(c).name.endswith("_test.py"))}
    for t in tests:
        rel = t.relative_to(folder).as_posix()
        if rel in changed:
            pick.append(rel)
            continue
        try:
            body = t.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(re.search(rf"\b(?:import|from)\s+[\w.]*\b{re.escape(s)}\b", body) or s in t.stem for s in stems):
            pick.append(rel)
    if not pick:
        return command, "all tests (no test is related to the changed files)"
    try:
        words = shlex.split(command, posix=not paths.IS_WINDOWS)
    except ValueError:
        words = command.split()
    base = [w for w in words if not (folder / w.strip('"')).exists()]   # drop paths the command already names
    quoted = [f'"{p}"' if " " in p else p for p in pick]
    return " ".join(base + quoted), f"{len(pick)} related test file(s) of {len(tests)}"
