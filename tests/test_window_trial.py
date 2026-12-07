"""CR-8 step 1 trial (Windows only, real window): destroy the window, WebView2 processes go away, reopen 5 times.
Written BEFORE the script. Interface: python tools/window_trial.py --cycles 5 --json
prints ONE JSON object as its last stdout line and exits 0 when every cycle worked:
  {"ok": true, "cycles": 5,
   "mb_before": float, "mb_open": float, "mb_after": float,   # working set of this process + children (MB)
   "results": [{"cycle": 1, "load_seconds": float, "children_left": 0, "stream_event": true}, ...]}
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "window_trial.py"

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="real WebView2 window: Windows only")


def _desktop_available():
    import ctypes
    return bool(ctypes.windll.user32.GetShellWindow())


def _trial_python():
    """The project's python if it has pywebview, else AITEAM_TRIAL_PYTHON, else the app's bundled python."""
    import os
    for c in (sys.executable, os.environ.get("AITEAM_TRIAL_PYTHON"), r"C:\ZZ - Projects\AI Team Lite\python\python.exe"):
        if c and Path(c).exists() and subprocess.run([c, "-c", "import webview"], capture_output=True).returncode == 0:
            return c
    return None


@pytest.fixture(scope="module")
def trial():
    py = _trial_python()
    if not py:
        pytest.skip("pywebview not installed")
    if not _desktop_available():
        pytest.skip("no desktop session")
    if not SCRIPT.exists():
        pytest.fail("tools/window_trial.py does not exist yet")
    return subprocess.run([py, str(SCRIPT), "--cycles", "5", "--json"], capture_output=True, text=True,
                          timeout=600, cwd=str(ROOT))


def _data(p):
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        pytest.fail(f"no JSON on stdout. exit={p.returncode}\nstdout={p.stdout[-800:]}\nstderr={p.stderr[-800:]}")


def test_cr8_trial_exits_zero(trial):
    assert trial.returncode == 0, trial.stderr[-1500:] + trial.stdout[-500:]


def test_cr8_trial_ran_five_cycles_with_load_times(trial):
    d = _data(trial)
    assert d["cycles"] == 5 and len(d["results"]) == 5
    for r in d["results"]:
        assert 0 < r["load_seconds"] < 60


def test_cr8_trial_no_webview_children_left_after_each_destroy(trial):
    d = _data(trial)
    assert [r["children_left"] for r in d["results"]] == [0] * 5


def test_cr8_trial_page_worked_after_each_reopen(trial):
    d = _data(trial)
    assert all(r["stream_event"] is True for r in d["results"])
    assert d["ok"] is True


def test_cr8_trial_memory_drops_after_destroy(trial):
    d = _data(trial)
    for k in ("mb_before", "mb_open", "mb_after"):
        assert d[k] > 0
    assert d["mb_open"] > d["mb_before"]
    assert d["mb_after"] < d["mb_open"] - 100     # several hundred MB expected; 100 MB is the test's floor
