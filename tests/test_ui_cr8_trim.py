"""Runs the browser check of the page trimming of long chats (tests/ui_cr8_trim.py, CR-8
) under pytest. Skipped when Playwright or its Chromium browser is not installed."""
import subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "ui_cr8_trim.py"
SHOTS = ROOT / "reports" / "screenshots-cr8"


def _require_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright is not installed")
    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).exists():
            pytest.skip("playwright chromium browser is not installed")


def test_cr8_trim_long_chat_browser_checks_pass():
    _require_playwright()
    SHOTS.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(SCRIPT), str(SHOTS)], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=600)
    output = (r.stdout + r.stderr).splitlines()
    tail = "\n".join(output[-30:])
    assert r.returncode == 0, f"ui_cr8_trim.py exited {r.returncode}; last 30 lines:\n{tail}"
