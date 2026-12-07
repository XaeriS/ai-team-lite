"""Browser test (CR-7 step A): the Usage window shows a 'Cache reads' column in the totals and the breakdowns,
an 'Output share' figure in the totals, '-' for old rows without the figure; Settings > General has the checkbox
'Compact the conversation earlier' (id setCompact), ticked by default."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Fred", "advanced_mode": True, "workspace_dir": str(tmp / "ws")}))
now = time.time()
def urow(who, secs_ago, tin, tout, stage, **extra):
    r = {"t": now - secs_ago, "day": time.strftime("%Y-%m-%d"), "project": "expense-tracker", "who": who,
         "model": "claude-sonnet-5-5", "in": tin, "out": tout, "cost": 0, "phase": "execute", "stage": stage}
    r.update(extra)
    return r
(tmp / "d" / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
    urow("Tester", 300, 100_000, 0, "test"),                                               # old row: no cache_read
    urow("Developer", 200, 1_000_000, 250_000, "build", cache_read=4_321_000, cache_write=0, src="result"),
    urow("Reviewer", 100, 400_000, 0, "review")]))
env = {**os.environ, "AITEAM_HOME": str(tmp / "d"), "AITEAM_SECRETS_FILE": str(tmp / "s.json")}
proc = subprocess.Popen([sys.executable, str(HERE / "demo_server.py")], env=env, stdout=subprocess.PIPE, text=True)
url = proc.stdout.readline().strip()
fails, errs = [], []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.click("#newBtn"); page.fill("#newName", "Expense tracker"); page.click("#newForm button[type=submit]")
        expect(page.locator(".m.fred").last).to_contain_text("What would you like to build", timeout=10000)
        page.click("#usageMeter")
        dlg = page.locator("#useDlg"); expect(dlg).to_be_visible()
        body = dlg.locator("#useBody")
        txt = body.inner_text()
        totals = txt.split("By agent")[0]
        check("totals show 'Cache reads'", "Cache reads" in totals, totals[:300])
        check("totals show 'Output share'", "Output share" in totals, totals[:300])
        check("totals show the cache reads figure", "4,321,000" in totals or "4.3" in totals, totals[:400])
        det = body.locator("details.usebreak")
        check("three breakdowns", det.count() == 3, str(det.count()))
        for i, label in enumerate(("By agent", "By project", "By phase")):
            if det.count() > i:
                det.nth(i).locator("summary").click()
                head = det.nth(i).locator("tr").first.inner_text()
                check(f"{label} has a 'Cache reads' column", "Cache reads" in head, head)
        if det.count():
            heads = [h.strip() for h in det.nth(0).locator("tr").first.inner_text().split("	")]
            ci = heads.index("Cache reads") if "Cache reads" in heads else -1
            rows = {r.locator("td").first.inner_text().strip(): [c.strip() for c in r.inner_text().split("	")]
                    for r in det.nth(0).locator("tr:has(td)").all()}
            for who in ("Tester", "Reviewer"):
                cells = rows.get(who, [])
                check(f"old row ({who}) shows '-' in the Cache reads column, not 0",
                      ci >= 0 and len(cells) > ci and cells[ci] in ("-", "–"), str(cells))
            dev = rows.get("Developer", [])
            check("new row (Developer) shows its cache reads in that column",
                  ci >= 0 and len(dev) > ci and ("4,321,000" in dev[ci] or "4.3" in dev[ci]), str(dev))
        page.screenshot(path=str(OUT / "tokens-a-usage.png"))
        page.keyboard.press("Escape")
        page.click("#settingsBtn")
        sd = page.locator("#setDlg"); expect(sd).to_be_visible()
        cb = sd.locator("#setCompact")
        check("Settings has the checkbox 'Compact the conversation earlier'",
              cb.count() == 1 and "Compact the conversation earlier" in sd.inner_text())
        check("it is ticked by default", cb.count() == 1 and cb.is_checked())
        page.screenshot(path=str(OUT / "tokens-a-settings.png"))
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs)
for e in errs: print("  JS:", e)
print("FAILED: " + ", ".join(fails) if fails else "ALL TOKENS A UI CHECKS PASSED")
sys.exit(1 if fails else 0)
