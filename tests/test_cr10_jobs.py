"""CR-10: no test process (pytest, its workers, grandchildren) is left running after a test run times out or ends,
on the sandbox path and on the plain fallback path. Written BEFORE the code. Windows only."""
import ctypes
import subprocess
import sys
import time

import pytest

from app import sandbox, settings, testrun

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="job objects are a Windows feature")

PARENT = """
import subprocess, sys, time
g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x00000008 | 0x00000200)
open(sys.argv[1], "w").write(str(g.pid))
if sys.argv[2] == "wait":
    time.sleep(60)
"""


def alive(pid: int) -> bool:
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000 | 0x0010_0000, False, pid)   # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        return code.value == 259   # STILL_ACTIVE
    finally:
        k.CloseHandle(ctypes.c_void_p(h))


def _kill(pid: int):
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)


def _gone_within(pid: int, seconds: float = 5) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if not alive(pid):
            return True
        time.sleep(0.2)
    return not alive(pid)


def _command(tmp_path, mode):
    script = tmp_path / "parent.py"
    script.write_text(PARENT, encoding="utf-8")
    pidfile = tmp_path / "pid.txt"
    return f'"{sys.executable}" "{script}" "{pidfile}" {mode}', pidfile


def _fallback(monkeypatch):
    real = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**real, "tests_hidden_desktop": False})
    monkeypatch.setattr(sandbox, "enabled", lambda: False)


def _boxed(monkeypatch):
    real = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**real, "tests_hidden_desktop": False})
    monkeypatch.setattr(sandbox, "enabled", lambda: True)
    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(sandbox, "shell_line", lambda c: c)
    monkeypatch.setattr(sandbox, "note_unprotected", lambda *a, **k: None)

    def start(line, *a, **k):
        return subprocess.Popen(line, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                creationflags=0x08000000)
    monkeypatch.setattr(sandbox, "start_process", start)


def _check(tmp_path, mode, timeout):
    cmd, pidfile = _command(tmp_path, mode)
    ok, out = testrun.run(cmd, tmp_path, timeout=timeout)
    pid = int(pidfile.read_text())
    try:
        assert _gone_within(pid), "a grandchild process is still running after the test run"
    finally:
        _kill(pid)
    return ok, out


def test_fallback_timeout_leaves_no_grandchild(tmp_path, monkeypatch):
    _fallback(monkeypatch)
    ok, out = _check(tmp_path, "wait", 5)
    assert ok is False and "timed out" in out


def test_fallback_normal_finish_leaves_no_grandchild(tmp_path, monkeypatch):
    _fallback(monkeypatch)
    ok, _ = _check(tmp_path, "exit", 30)
    assert ok is True


def test_sandbox_timeout_leaves_no_grandchild(tmp_path, monkeypatch):
    _boxed(monkeypatch)
    ok, out = _check(tmp_path, "wait", 5)
    assert ok is False and "timed out" in out


def test_sandbox_normal_finish_leaves_no_grandchild(tmp_path, monkeypatch):
    _boxed(monkeypatch)
    ok, _ = _check(tmp_path, "exit", 30)
    assert ok is True
