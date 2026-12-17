"""CR-12 (window): while the project has a long step, a progress line shows its label and the elapsed time; it goes
away when long_step is null. Real core.js runs in a browser page (skipped without Playwright's Chromium)."""
from pathlib import Path
import re
import pytest

UI = Path(__file__).resolve().parents[1] / "app" / "ui"
CORE = UI / "js" / "core.js"
LABEL = "Running the tests, about 5 minutes"


def _all_js():
    return "\n".join(p.read_text(encoding="utf-8") for p in (UI / "js").glob("*.js"))


def _page_eval(script, arg):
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
            return page.evaluate(script, arg)
        finally:
            b.close()


def test_window_reads_long_step_from_the_project_state():
    assert "long_step" in _all_js()


def test_window_has_a_progress_line_element_for_the_long_step():
    html = (UI / "index.html").read_text(encoding="utf-8") if (UI / "index.html").exists() else ""
    assert "longStep" in html + _all_js()


def test_progress_line_updates_every_second_or_with_the_12s_poll():
    js = _all_js()
    assert re.search(r"longStep\w*\s*\(", js)
    assert re.search(r"setInterval\([^;]*(longStep|renderLongStep)", js) or "pollTeam" in js


def test_long_step_line_shows_label_and_elapsed_time():
    # contract: core.js defines longStepLine(step, nowSeconds) -> "" when step is null, else text with label + elapsed
    got = _page_eval("([l]) => [longStepLine({label: l, started: 1000}, 1000 + 125), longStepLine({label: l, started: 1000}, 1000 + 5)]",
                     [LABEL])
    assert LABEL in got[0] and re.search(r"2\s*(:\s*05|min)", got[0]), got[0]
    assert LABEL in got[1] and re.search(r"5\s*s|0:05", got[1]), got[1]


def test_long_step_line_is_empty_when_there_is_no_long_step():
    got = _page_eval("() => [longStepLine(null, 5000), longStepLine(undefined, 5000)]", None)
    assert got == ["", ""]
