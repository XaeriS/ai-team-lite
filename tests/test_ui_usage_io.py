"""Runs the browser check of the 'Output and cache reads' graph (tests/ui_usage_io.py, CR-9 / REQ-14) under pytest.
Skipped when Playwright or its Chromium browser is not installed."""
import subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "ui_usage_io.py"
SHOTS = ROOT / "reports" / "screenshots-usage-io"


def _require_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright is not installed")
    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).exists():
            pytest.skip("playwright chromium browser is not installed")


def test_usage_output_and_cache_reads_graph_browser_checks_pass():
    _require_playwright()
    SHOTS.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(SCRIPT), str(SHOTS)], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=600)
    tail = "\n".join((r.stdout + r.stderr).splitlines()[-30:])
    assert r.returncode == 0, f"ui_usage_io.py exited {r.returncode}; last 30 lines:\n{tail}"
