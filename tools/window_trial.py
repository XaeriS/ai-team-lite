"""CR-8 step 1 trial (Windows only): can the app's window be destroyed and rebuilt with webview.start called again?

  python tools/window_trial.py --cycles 5 --json

Runs the REAL server and page with a throw-away data folder (AITEAM_HOME), opens the window, waits until the page has
received a live-stream event, destroys the window, checks that no WebView2 process of ours is left and that memory
dropped, then does it again. Prints ONE JSON object as the last stdout line. Exit 0 only when every cycle worked.
Needs pywebview (run it with the app's bundled Python if the project .venv has none).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ process tree and memory (no extra packages)
class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


class _PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def _processes() -> dict[int, tuple[int, str]]:
    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    out: dict[int, tuple[int, str]] = {}
    pe = _PE()
    pe.dwSize = ctypes.sizeof(_PE)
    ok = k32.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        out[pe.th32ProcessID] = (pe.th32ParentProcessID, pe.szExeFile)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    return out


def descendants(pid: int | None = None) -> list[int]:
    pid = pid or os.getpid()
    procs = _processes()
    found, todo = [], [pid]
    while todo:
        cur = todo.pop()
        for p, (parent, _name) in procs.items():
            if parent == cur and p not in found and p != pid:
                found.append(p)
                todo.append(p)
    return found


def _ws_mb(pid: int) -> float:
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    h = k32.OpenProcess(0x1000 | 0x0010, False, pid)   # QUERY_LIMITED_INFORMATION | VM_READ
    if not h:
        return 0.0
    try:
        pmc = _PMC()
        pmc.cb = ctypes.sizeof(_PMC)
        if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
            return pmc.WorkingSetSize / 1048576
        return 0.0
    finally:
        k32.CloseHandle(h)


def memory_mb() -> float:
    return round(sum(_ws_mb(p) for p in [os.getpid(), *descendants()]), 1)


def webview_children() -> int:
    procs = _processes()
    return sum(1 for p in descendants() if procs.get(p, (0, ""))[1].lower() == "msedgewebview2.exe")


# ------------------------------------------------------------------ the trial
def run(cycles: int) -> dict:
    home = tempfile.mkdtemp(prefix="aiteam-trial-")
    os.environ["AITEAM_HOME"] = home
    sys.path.insert(0, str(ROOT))
    import webview
    from app.server import App, serve

    app = App()
    httpd, url = serve(app)
    results: list[dict] = []
    mem = {"before": memory_mb(), "open": 0.0}
    error: list[str] = []

    for n in range(1, cycles + 1):
        rec = {"cycle": n, "load_seconds": 0.0, "children_left": -1, "stream_event": False}
        t0 = time.time()
        window = webview.create_window(f"Trial {n}", url, width=1000, height=700)

        def work(window=window, rec=rec, t0=t0, n=n):
            try:
                deadline = time.time() + 55
                while time.time() < deadline:   # the page script defines lastSeq once it has loaded
                    try:
                        if window.evaluate_js("typeof lastSeq") == "number":
                            break
                    except Exception:  # noqa: BLE001
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError("page did not load")
                rec["load_seconds"] = round(time.time() - t0, 2)
                time.sleep(2)
                seq = app.hub.publish("trial-project", {"type": "trial", "n": n})["seq"]
                end = time.time() + 15
                while time.time() < end:
                    try:
                        if (window.evaluate_js("lastSeq") or 0) >= seq:
                            rec["stream_event"] = True
                            break
                    except Exception:  # noqa: BLE001
                        pass
                    time.sleep(0.2)
                if n == 1:
                    mem["open"] = memory_mb()
            except Exception as e:  # noqa: BLE001
                error.append(f"cycle {n}: {e!r}")
            finally:
                window.destroy()

        try:
            webview.start(work, gui="edgechromium", private_mode=False, storage_path=str(Path(home) / "webview"))
        except Exception as e:  # noqa: BLE001
            error.append(f"cycle {n}: webview.start raised {e!r}")
            results.append(rec)
            break
        end = time.time() + 20
        while time.time() < end and webview_children():
            time.sleep(0.5)
        rec["children_left"] = webview_children()
        results.append(rec)
        print(f"cycle {n}: {rec}", file=sys.stderr, flush=True)
    time.sleep(2)
    mb_after = memory_mb()
    try:
        httpd.shutdown()
        app.engine.shutdown()
    except Exception:  # noqa: BLE001
        pass
    ok = (not error and len(results) == cycles and all(r["children_left"] == 0 and r["stream_event"] for r in results))
    out = {"ok": ok, "cycles": len(results), "mb_before": mem["before"], "mb_open": mem["open"], "mb_after": mb_after,
           "results": results}
    if error:
        out["errors"] = error
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if sys.platform != "win32":
        print("Windows only", file=sys.stderr)
        return 2
    out = run(a.cycles)
    print(json.dumps(out) if a.json else json.dumps(out, indent=2))
    sys.stdout.flush()
    os._exit(0 if out["ok"] else 1)   # no lingering non-daemon threads from the GUI loop


if __name__ == "__main__":
    sys.exit(main())
