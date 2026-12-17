"""CR-13 (window): the approval card shows the full command (never cut) and offers a copy button.
Source checks always run; the browser check is skipped without Playwright's Chromium."""
import re
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "app" / "ui"
CHAT = UI / "js" / "chat.js"


def _card_src():
    src = CHAT.read_text(encoding="utf-8")
    m = re.search(r"function approvalCard\(ev\) \{.*?\n\}\n", src, re.S)
    assert m, "approvalCard not found"
    return m.group(0)


def test_card_has_a_copy_button_for_the_full_command():
    assert re.search(r"data-a=\"?copy|data-copy|class=\"copy", _card_src()), "no copy button in approvalCard"
    assert "clipboard" in _card_src()


def test_full_command_is_set_as_text_and_never_shortened():
    s = _card_src()
    assert "textContent = ev.details" in s
    assert not re.search(r"ev\.details\s*\.\s*(slice|substring|substr)|short\(\s*ev\.details", s)


def test_command_text_is_in_an_always_open_or_wrapping_block():
    s = _card_src()
    # open for a pending card (as before) and the text must wrap, not be clipped on one line
    assert "details ${pend ? 'open'" in s or "<details open" in s
    css = "\n".join(p.read_text(encoding="utf-8") for p in UI.rglob("*.css"))
    assert not re.search(r"\.card\s+pre[^}]*(text-overflow\s*:\s*ellipsis|white-space\s*:\s*nowrap)", css)


def test_browser_renders_the_whole_long_command_and_a_copy_button():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright is not installed")
    long_cmd = 'git status --short | Select-String " D|^D"; ' + "; ".join(f"Write-Output {i}" for i in range(200))
    stubs = """
      const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
      const el = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstElementChild; };
      const md = esc, inline = esc, statusPill = s => '', respond = () => {};
    """
    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).exists():
            pytest.skip("playwright chromium browser is not installed")
        b = pw.chromium.launch()
        try:
            page = b.new_page()
            page.set_content("<html><body></body></html>")
            page.add_script_tag(content=stubs + _card_src() + "\nwindow.__c = approvalCard;")
            got = page.evaluate("""(cmd) => { const n = window.__c({status:'pending', title:'Run a command', details: cmd});
                document.body.appendChild(n); const pre = n.querySelector('pre');
                return {text: pre.textContent, copy: !!n.querySelector('[data-a=copy],[data-copy],.copy'), open: pre.offsetParent !== null}; }""",
                            long_cmd)
        finally:
            b.close()
    assert got["text"] == long_cmd and got["open"] and got["copy"], {k: v for k, v in got.items() if k != "text"}
