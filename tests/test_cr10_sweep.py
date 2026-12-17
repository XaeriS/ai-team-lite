"""CR-10 part 2: leftover pytest workers are swept at app start and after every test run. Written BEFORE the code.
Assumed seams in app/testrun.py: sweep_leftover_workers(project_dir=None) -> list[int] of stopped pids,
_list_processes() -> list[dict(pid, name, exe, cmdline)], _stop_process(pid). No real process is touched."""
import logging
from pathlib import Path

from app import paths, settings, testrun

PROJECT = Path("C:/proj/demo")
VENV_PY = str(PROJECT / ".venv" / "Scripts" / "python.exe")


def _bundled() -> str:
    return str(paths.bundled_python())


def proc(pid, exe, cmdline, name="python.exe"):
    return {"pid": pid, "name": name, "exe": exe, "cmdline": cmdline}


WORKER = '"{exe}" -u -c "import sys;exec(eval(sys.stdin.readline()))" -c "import execnet; xdist.remote"'


def _fake(monkeypatch, procs):
    stopped = []
    monkeypatch.setattr(testrun, "_list_processes", lambda: procs)
    monkeypatch.setattr(testrun, "_stop_process", lambda pid: stopped.append(pid))
    return stopped


def test_sweep_stops_only_matching_workers(monkeypatch):
    procs = [
        proc(101, VENV_PY, WORKER.format(exe=VENV_PY)),
        proc(102, _bundled(), WORKER.format(exe=_bundled())),
        proc(103, VENV_PY, f'"{VENV_PY}" main.py'),                       # the user's own app: leave
        proc(104, "C:/Other/python.exe", WORKER.format(exe="C:/Other/python.exe")),   # not ours: leave
        proc(105, "C:/Windows/notepad.exe", "notepad xdist", name="notepad.exe"),
    ]
    stopped = _fake(monkeypatch, procs)
    result = testrun.sweep_leftover_workers(PROJECT)
    assert sorted(result) == [101, 102]
    assert sorted(stopped) == [101, 102]


def test_sweep_with_nothing_to_do_stops_nothing(monkeypatch):
    stopped = _fake(monkeypatch, [proc(7, VENV_PY, f'"{VENV_PY}" -m http.server')])
    assert testrun.sweep_leftover_workers() == []
    assert stopped == []


def test_sweep_logs_what_it_stopped(monkeypatch, caplog):
    _fake(monkeypatch, [proc(101, VENV_PY, WORKER.format(exe=VENV_PY))])
    with caplog.at_level(logging.INFO):
        testrun.sweep_leftover_workers(PROJECT)
    assert "101" in caplog.text


def test_sweep_never_stops_own_process(monkeypatch):
    import os
    stopped = _fake(monkeypatch, [proc(os.getpid(), VENV_PY, WORKER.format(exe=VENV_PY))])
    assert testrun.sweep_leftover_workers(PROJECT) == []
    assert stopped == []


def test_sweep_runs_after_a_test_run(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(testrun, "sweep_leftover_workers", lambda project_dir=None: calls.append(project_dir) or [])
    real = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**real, "tests_hidden_desktop": False})
    monkeypatch.setattr(testrun.sandbox, "enabled", lambda: False)
    testrun.run("exit 0", tmp_path, timeout=30)
    assert calls, "the sweep must run after every test run"


def test_sweep_runs_at_app_start():
    src = (Path(__file__).resolve().parent.parent / "app" / "main.py").read_text(encoding="utf-8")
    assert "sweep_leftover_workers" in src
