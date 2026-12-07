"""Browser test of CR-8: while live messages keep arriving, the page keeps at most 300 messages.
Older ones leave the PAGE only and come back with "Show earlier messages". Pending cards are never removed;
nothing is removed while the user is scrolled up. Usage: python tests/ui_cr8_trim.py <screenshot folder>"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Fred", "workspace_dir": str(tmp / "ws"), "pipeline_auto": False}))
os.environ.update(AITEAM_HOME=str(tmp / "d"), AITEAM_SECRETS_FILE=str(tmp / "s.json"))
sys.path[:0] = [str(HERE.parent), str(HERE)]
from app import projects   # noqa: E402
from test_l59 import _long_chat   # noqa: E402

names = {"Trim A": (300, None), "Trim B": (300, None), "Trim C": (300, None), "Short D": (20, None)}
for n, (count, pend) in names.items():
    slug = projects.create(n)["slug"]; _long_chat(slug, count)

proc = subprocess.Popen([sys.executable, str(HERE / "demo_server.py")], env=dict(os.environ), stdout=subprocess.PIPE, text=True)
url = proc.stdout.readline().strip()
fails, errs = [], []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)
SEL = "#msgs .m.fred"
msgs = lambda page: page.evaluate(f"[...document.querySelectorAll('{SEL}')].map(m => m.innerText.trim())")
def live(page, start, n):
    """Deliver n live messages the way the event stream does (through the page's own onEvent)."""
    page.evaluate("""([start, n]) => { for (let i = 0; i < n; i++) onEvent({type: 'message', role: 'assistant',
        text: 'live ' + (start + i), slug: cur, seq: 50000 + start + i, ts: 50000 + start + i}); }""", [start, n])
def open_project(page, name, count_hint):
    page.locator("#plist li", has_text=name).click()
    page.wait_for_function("document.querySelectorAll('#msgs .m.fred').length >= 1", timeout=8000)
    page.wait_for_timeout(400)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1280, "height": 860})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url); page.wait_for_function("typeof S === 'object' && S && S.projects.length == 4", timeout=8000)

        # 1 + 2: trim, then bring back
        open_project(page, "Trim A", 300)
        check("CR-8 opens with 300 messages and no button", len(msgs(page)) == 300 and page.locator("#msgs .earlier button").count() == 0)
        live(page, 0, 60); page.wait_for_timeout(300)
        shown = msgs(page)
        check("CR-8 page keeps exactly 300 messages after 60 live ones", len(shown) == 300, len(shown))
        check("CR-8 newest message is last", shown and shown[-1].endswith("live 59"), shown[-1:])
        check("CR-8 oldest message was removed from the page", not any(s.endswith("message 0") for s in shown) and "message 0" not in shown[:1], shown[:1])
        check("CR-8 'Show earlier messages' button is visible", page.locator("#msgs .earlier button").is_visible())
        page.screenshot(path=OUT / "cr8-trimmed.png")
        page.evaluate("$('msgs').scrollTop = 0")
        if page.locator("#msgs .earlier button").count():
            page.click("#msgs .earlier button"); page.wait_for_timeout(1000)
        got = msgs(page)
        check("CR-8 button brings back message 0", any(s.endswith("message 0") for s in got), got[:2])
        check("CR-8 nothing duplicated after bringing back", len(got) == len(set(got)), len(got) - len(set(got)))

        # 3: a pending card among old messages survives
        open_project(page, "Trim B", 300)
        page.evaluate("""onEvent({type: 'approval', id: 'ap-live', status: 'pending', title: 'Run a command', risk: 'low',
            slug: cur, seq: 49999, ts: 49999})""")    # a card still waiting for Fred (the server expires stale ones on reload)
        check("CR-8 pending card present before more messages", page.locator("#msgs .card.pending").count() == 1)
        live(page, 1000, 80); page.wait_for_timeout(300)
        check("CR-8 pending card is never trimmed away", page.locator("#msgs .card.pending").count() == 1)
        check("CR-8 other old messages are still trimmed", not any(s.endswith("message 5") for s in msgs(page)) and page.locator("#msgs .earlier button").count() == 1)

        # 4: scrolled up -> nothing removed; back at the bottom -> trimmed on the next message
        open_project(page, "Trim C", 300)
        page.evaluate("$('msgs').scrollTop = 0"); page.wait_for_timeout(200)
        live(page, 2000, 80); page.wait_for_timeout(300)
        check("CR-8 nothing removed while scrolled up", len(msgs(page)) == 380, len(msgs(page)))
        page.evaluate("$('msgs').scrollTop = $('msgs').scrollHeight"); page.wait_for_timeout(200)
        live(page, 3000, 1); page.wait_for_timeout(300)
        check("CR-8 trimmed to 300 once back at the bottom", len(msgs(page)) == 300, len(msgs(page)))

        # 5: short chat untouched
        open_project(page, "Short D", 20)
        live(page, 4000, 5); page.wait_for_timeout(300)
        check("CR-8 chat under 300 is never trimmed", len(msgs(page)) == 25, len(msgs(page)))
        check("CR-8 chat under 300 shows no button", page.locator("#msgs .earlier").count() == 0)
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs, errs[:3])
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL CR-8 UI CHECKS PASSED")
