"""Browser test of the Usage window in two tabs (CR-5, Overview tab): tabs, no scope switch, plan limits,
three graphs, time base starting on All time, three collapsed breakdowns that open on click, rows by tokens."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Fred", "advanced_mode": True, "workspace_dir": str(tmp / "ws")}))
now = time.time()
def urow(who, secs_ago, tok, stage):
    return {"t": now - secs_ago, "day": time.strftime("%Y-%m-%d"), "project": "expense-tracker", "who": who,
            "model": "claude-sonnet-5-5", "in": tok, "out": 0, "cache_read": 0, "cache_write": 0, "cost": 0,
            "phase": "execute", "stage": stage}
(tmp / "d" / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
    urow("Tester", 300, 100_000, "test"), urow("Developer", 200, 1_000_000, "build"), urow("Reviewer", 100, 400_000, "review")]))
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
        expect(page.locator("#useDlg")).to_be_visible()
        dlg = page.locator("#useDlg")
        tabs = dlg.get_by_role("tab")
        names = [t.strip() for t in tabs.all_inner_texts()]
        check("two tabs: Overview and By project", names == ["Overview", "By project"], str(names))
        txt = dlg.inner_text()
        check("the This project / All projects switch is gone", "This project" not in txt and "All projects" not in txt)
        body = dlg.locator("#useBody")
        check("plan limits shown (5-hour and weekly)", "5" in txt and "week" in txt.lower() and body.locator("[data-plan]").count() >= 2)
        check("three graphs", body.locator("svg[role=img]").count() == 3, str(body.locator("svg[role=img]").count()))
        on = body.locator("[data-unit].on")
        check("time base starts on All time", on.count() == 1 and on.inner_text().strip() == "All time")
        for u in ("Today", "7 days", "30 days", "1 year", "All time"):
            check(f"time base has {u}", body.locator("[data-unit]", has_text=u).count() >= 1)
        det = body.locator("details.usebreak")
        check("three breakdown sections", det.count() == 3 and
              [d.locator("summary").inner_text().strip() for d in det.all()] == ["By agent", "By project", "By phase"])
        check("breakdowns collapsed by default", all(d.get_attribute("open") is None for d in det.all()))
        if det.count():
            det.nth(0).locator("summary").click()
        check("a breakdown opens on click", det.count() > 0 and det.nth(0).get_attribute("open") is not None)
        agents = [r.inner_text().split("\t")[0].strip() for r in det.nth(0).locator("tr:has(td)").all()] if det.count() else []
        check("agent rows in order of tokens", agents[:3] == ["Developer", "Reviewer", "Tester"], str(agents))
        page.screenshot(path=str(OUT / "usage-tabs-overview.png"))
        bp = dlg.get_by_role("tab", name="By project")
        if bp.count():
            bp.click()
        check("By project tab can be opened", bp.count() == 1 and bp.get_attribute("aria-selected") == "true")
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs)
for e in errs: print("  JS:", e)
print("FAILED: " + ", ".join(fails) if fails else "ALL USAGE TABS UI CHECKS PASSED")
sys.exit(1 if fails else 0)
