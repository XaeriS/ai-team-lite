"""2.0 iteration 9: programs the team started end with the engine that started them, not after the app was closed."""
import sys
import time

import anyio
import pytest

from app import paths, winhelpers  # noqa: E402

pytestmark = pytest.mark.skipif(not paths.IS_WINDOWS, reason="Windows job objects")

# an "engine" that starts a long run and tells its pid
ENGINE = ("import subprocess,sys,time;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
          "print(p.pid,flush=True);time.sleep(60)")


def alive(pid):
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code)) if h else None
    k.CloseHandle(ctypes.c_void_p(h)) if h else None
    return bool(h) and code.value == 259


def gone(pid):
    end = time.time() + 10
    while alive(pid) and time.time() < end:
        time.sleep(0.05)
    return not alive(pid)


def test_what_an_engine_started_ends_with_it():
    winhelpers.hide_engine_console()

    async def run():
        async def engine():
            proc = await anyio.open_process([sys.executable, "-c", ENGINE])
            return proc, int((await proc.stdout.receive()).split()[0])
        (a, child_a), (b, child_b) = await engine(), await engine()
        assert alive(child_a) and alive(child_b)
        a.kill()
        await a.wait()
        winhelpers.end_leftovers()                       # engine a was let go: its run ends, b goes on working
        assert gone(child_a) and alive(child_b) and b.returncode is None
        winhelpers.end_leftovers(everything=True)        # the app closes
        assert gone(child_b)
        await b.wait()
    anyio.run(run)


def test_an_engine_with_a_running_program_is_told_apart_from_an_idle_one(tmp_path):
    winhelpers.hide_engine_console()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()

    async def run():
        idle = await anyio.open_process([sys._base_executable, "-c", "print(1,flush=True);import time;time.sleep(60)"], cwd=tmp_path / "a")
        busy = await anyio.open_process([sys._base_executable, "-c", ENGINE], cwd=tmp_path / "b")
        await idle.stdout.receive()
        await busy.stdout.receive()
        assert not winhelpers.engine_runs_programs(tmp_path / "a") and winhelpers.engine_runs_programs(tmp_path / "b")
        winhelpers.end_leftovers(everything=True)
        await idle.wait()
        await busy.wait()
    anyio.run(run)
