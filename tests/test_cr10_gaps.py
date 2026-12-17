"""CR-10 gaps not covered by test_cr10_sweep.py / test_cr10_guard.py:
- the sweep runs after EVERY path of testrun.run (pass, fail, timeout, exception; plain and boxed)
- a timed-out run really leaves no child process behind
- the sweep is robust and its log names what it stopped
- every worker brief says: tests only through run_tests, and a timeout is never worked around from a shell
- the shell guard is applied to the Bash and PowerShell tools alike."""
import asyncio
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app import paths, policy, prompts, session_approvals, settings, testrun

PROJECT = Path("C:/proj/demo")
VENV_PY = str(PROJECT / ".venv" / "Scripts" / "python.exe")
WORKER = '"{exe}" -u -c "import sys;exec(eval(sys.stdin.readline()))" -c "import execnet; xdist.remote"'


def proc(pid, exe, cmdline, name="python.exe"):
    return {"pid": pid, "name": name, "exe": exe, "cmdline": cmdline}


def _fake(monkeypatch, procs):
    stopped = []
    monkeypatch.setattr(testrun, "_list_processes", lambda: procs)
    monkeypatch.setattr(testrun, "_stop_process", lambda pid: stopped.append(pid))
    return stopped


@pytest.fixture
def plain(monkeypatch):
    """No hidden desktop, no sandbox: the normal Popen path."""
    real = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**real, "tests_hidden_desktop": False})
    monkeypatch.setattr(testrun.sandbox, "enabled", lambda: False)


@pytest.fixture
def sweeps(monkeypatch):
    calls = []
    monkeypatch.setattr(testrun, "sweep_leftover_workers", lambda project_dir=None: calls.append(project_dir) or [])
    return calls


# ---- the sweep after every path of run() ---------------------------------------------------------------------

def test_sweep_after_failing_run(plain, sweeps, tmp_path):
    ok, _ = testrun.run("exit 1", tmp_path, timeout=30)
    assert ok is False
    assert sweeps


def test_sweep_after_timeout(plain, sweeps, tmp_path):
    ok, out = testrun.run(f'"{sys.executable}" -c "import time; time.sleep(30)"', tmp_path, timeout=2)
    assert ok is False and "timed out" in out
    assert sweeps


def test_sweep_after_exception_in_run(monkeypatch, sweeps, tmp_path):
    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(testrun, "_run", boom)
    with pytest.raises(RuntimeError):
        testrun.run("x", tmp_path, timeout=5)
    assert sweeps, "the sweep must also run when the run itself blows up"


def test_sweep_after_boxed_run_and_boxed_timeout(monkeypatch, sweeps, tmp_path):
    class P:
        pid = 0
        returncode = 0
        def __init__(self, timeout_first): self.first = timeout_first
        def communicate(self, timeout=None):
            if self.first:
                self.first = False
                raise subprocess.TimeoutExpired("x", timeout)
            return ("", "")
        def kill(self): pass
    for timed_out in (False, True):
        sweeps.clear()
        monkeypatch.setattr(testrun.sandbox, "enabled", lambda: True)
        monkeypatch.setattr(testrun.sandbox, "available", lambda: True)
        monkeypatch.setattr(testrun.sandbox, "shell_line", lambda c: c)
        monkeypatch.setattr(testrun.sandbox, "start_process", lambda *a, **k: P(timed_out))
        testrun.run("x", tmp_path, timeout=5)
        assert sweeps, f"boxed run (timeout={timed_out}) must be followed by a sweep"


def test_sweep_after_boxed_start_refused(monkeypatch, sweeps, tmp_path):
    def refuse(*a, **k):
        raise OSError("no box")
    monkeypatch.setattr(testrun.sandbox, "enabled", lambda: True)
    monkeypatch.setattr(testrun.sandbox, "available", lambda: True)
    monkeypatch.setattr(testrun.sandbox, "shell_line", lambda c: c)
    monkeypatch.setattr(testrun.sandbox, "start_process", refuse)
    monkeypatch.setattr(testrun.sandbox, "note_unprotected", lambda *a: None)
    ok, _ = testrun.run("x", tmp_path, timeout=5)
    assert ok is False and sweeps


def test_sweep_is_given_the_project_folder(plain, sweeps, tmp_path):
    testrun.run("exit 0", tmp_path, timeout=30)
    assert sweeps == [tmp_path]


def test_timed_out_run_leaves_no_child_process(plain, tmp_path):
    """The real thing: a test command that starts a grandchild and then hangs must not leave the grandchild."""
    pidfile = tmp_path / "child.pid"
    script = tmp_path / "hang.py"
    script.write_text(
        "import subprocess, sys, time\n"
        "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open(r'{pidfile}', 'w').write(str(c.pid))\n"
        "time.sleep(120)\n", encoding="utf-8")
    ok, out = testrun.run(f'"{sys.executable}" "{script}"', tmp_path, timeout=4)
    assert ok is False
    assert pidfile.exists(), "the test command never started its child"
    pid = int(pidfile.read_text())
    time.sleep(1)
    tl = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
    assert str(pid) not in tl, "a grandchild of a timed-out test run is still running"


# ---- the sweep itself ----------------------------------------------------------------------------------------

def test_sweep_survives_process_listing_failure(monkeypatch):
    def boom():
        raise OSError("no powershell")
    monkeypatch.setattr(testrun, "_list_processes", boom)
    assert testrun.sweep_leftover_workers(PROJECT) == []


def test_sweep_continues_when_one_stop_fails(monkeypatch):
    procs = [proc(201, VENV_PY, WORKER.format(exe=VENV_PY)), proc(202, VENV_PY, WORKER.format(exe=VENV_PY))]
    stopped = []
    monkeypatch.setattr(testrun, "_list_processes", lambda: procs)

    def stop(pid):
        if pid == 201:
            raise OSError("access denied")
        stopped.append(pid)
    monkeypatch.setattr(testrun, "_stop_process", stop)
    assert testrun.sweep_leftover_workers(PROJECT) == [202]
    assert stopped == [202]


def test_sweep_log_names_every_stopped_pid_and_only_those(monkeypatch, caplog):
    other = "C:/Other/python.exe"
    _fake(monkeypatch, [
        proc(301, VENV_PY, WORKER.format(exe=VENV_PY)),
        proc(302, str(paths.bundled_python()), WORKER.format(exe=str(paths.bundled_python()))),
        proc(399, other, WORKER.format(exe=other)),
    ])
    with caplog.at_level(logging.INFO):
        testrun.sweep_leftover_workers(PROJECT)
    assert "301" in caplog.text and "302" in caplog.text
    assert "399" not in caplog.text


def test_sweep_writes_nothing_when_nothing_stopped(monkeypatch, caplog):
    _fake(monkeypatch, [proc(5, VENV_PY, f'"{VENV_PY}" main.py')])
    with caplog.at_level(logging.INFO):
        testrun.sweep_leftover_workers(PROJECT)
    assert "stopped leftover" not in caplog.text


def test_sweep_ignores_other_programs_that_mention_xdist(monkeypatch):
    stopped = _fake(monkeypatch, [
        proc(401, "C:/Program Files/Git/usr/bin/grep.exe", "grep xdist", name="grep.exe"),
        proc(402, "C:/Windows/System32/cmd.exe", "cmd /c pip install pytest-xdist", name="cmd.exe"),
    ])
    assert testrun.sweep_leftover_workers(PROJECT) == []
    assert stopped == []


def test_sweep_stops_workers_of_another_projects_venv(monkeypatch):
    """CR-10: 'program is a project .venv Python' - any project's, not only the one that was just tested."""
    other_venv = "C:/proj/other/.venv/Scripts/python.exe"
    stopped = _fake(monkeypatch, [proc(501, other_venv, WORKER.format(exe=other_venv))])
    assert testrun.sweep_leftover_workers(PROJECT) == [501]
    assert stopped == [501]


def test_sweep_at_app_start_finds_any_projects_venv_worker(monkeypatch):
    """At start no project is known (project_dir=None): a venv worker must still be found."""
    stopped = _fake(monkeypatch, [proc(601, VENV_PY, WORKER.format(exe=VENV_PY))])
    assert testrun.sweep_leftover_workers() == [601]
    assert stopped == [601]


def test_sweep_matches_exe_case_and_slash_insensitively(monkeypatch):
    exe = VENV_PY.replace("/", "\\").upper()
    stopped = _fake(monkeypatch, [proc(701, exe, WORKER.format(exe=exe))])
    assert testrun.sweep_leftover_workers(PROJECT) == [701]


# ---- the briefs ----------------------------------------------------------------------------------------------

BRIEFS = {"developer": prompts.DEVELOPER, "tester": prompts.TESTER, "reviewer": prompts.REVIEWER}


@pytest.mark.parametrize("name", list(BRIEFS))
def test_worker_brief_says_use_run_tests_not_shell(name):
    text = BRIEFS[name]
    assert "run_tests" in text
    low = text.lower()
    assert "not the shell" in low or "never the shell" in low


@pytest.mark.parametrize("name", list(BRIEFS) + ["fred"])
def test_brief_forbids_working_around_a_timeout_from_a_shell(name):
    text = (BRIEFS.get(name) or prompts.PROJECT).lower()
    assert "timeout" in text or "time limit" in text or "timed out" in text, "brief never mentions a timeout"
    assert "background" in text and "shell" in text
    i = text.find("timed out") if "timed out" in text else max(text.find("timeout"), text.find("time limit"))
    window = text[max(0, i - 400): i + 600]
    assert "background" in window, "brief must say a timeout is never worked around with a background run"


def test_fred_brief_says_use_run_tests_not_shell():
    low = prompts.PROJECT.lower()
    assert "run_tests" in low and "never the shell" in low


# ---- the shell guard for Bash and PowerShell alike -----------------------------------------------------------

class _Stub(session_approvals.ApprovalsMixin):
    slug = "demo"


def _call(tool, command):
    return asyncio.run(_Stub()._can_use_tool(tool, {"command": command}, None))


@pytest.mark.parametrize("tool", sorted(policy.SHELL_TOOLS))
def test_guard_denies_test_runs_for_every_shell_tool(tool):
    res = _call(tool, ".venv\\Scripts\\python -m pytest -q")
    assert type(res).__name__ == "PermissionResultDeny"
    assert "run_tests" in res.message


def test_shell_tools_are_bash_and_powershell():
    assert {"Bash", "PowerShell"} <= set(policy.SHELL_TOOLS)


@pytest.mark.parametrize("cmd", [
    "cd tests && python -m pytest -q",
    "git status; python -m pytest",
    "(python -m pytest -q)",
    "echo hi | pytest",
    "python -m pytest -n 4 &",
    "Start-Process python -ArgumentList '-m pytest'",
    "$env:X=1; .venv\\Scripts\\pytest.exe -q",
    "python -m pytest\npython main.py",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest",
    "nohup python -m pytest > out.log 2>&1 &",
    "npm test",
    "cmd /c python -m pytest",
    "powershell -Command \"python -m pytest\"",
])
def test_guard_refuses_chained_or_backgrounded_test_runs(cmd):
    assert policy.test_runner_in_shell(cmd), f"not refused: {cmd!r}"
