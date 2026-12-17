"""CR-11 / L60: the review phase shows "New version check" for every working kind. Runs the real
core.js in a browser page (skipped when Playwright or its Chromium is not installed)."""
from pathlib import Path
import pytest

CORE = Path(__file__).resolve().parents[1] / "app" / "ui" / "js" / "core.js"
WORKING = ["working", "planning", "developing", "testing", "reviewing", "limit"]
CALM = ["idle", "needs you", "completed", "paused", "waiting"]


def test_review_phase_label_for_every_state():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright is not installed")
    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).exists():
            pytest.skip("playwright chromium browser is not installed")
        b = pw.chromium.launch()
        try:
            page = b.new_page()
            page.set_content("<html><body></body></html>")
            page.add_script_tag(content=CORE.read_text(encoding="utf-8"))
            got = page.evaluate("([w, c]) => [w.map(s => phaseLabel('review', s)), c.map(s => phaseLabel('review', s)),"
                                " phaseLabel('execute', 'testing')]", [WORKING, CALM])
        finally:
            b.close()
    assert got[0] == ["New version check"] * len(WORKING)
    assert got[1] == ["Ready for your review"] * len(CALM)
    assert got[2] == "Building"
