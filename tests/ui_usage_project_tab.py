"""Browser test of the Usage window, By project tab (CR-5): dropdown of all projects (default: the open one),
the same layout for the chosen project only (no by-project breakdown), figures differ per project, changing the
dropdown reloads, a project without records shows 'No records yet', placeholder gone, Overview shows all again."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Fred", "advanced_mode": True, "workspace_dir": str(tmp / "ws")}))
now = time.time()
def urow(project, who, secs_ago, tok, stage):
    return {"t": now - secs_ago, "day": time.strftime("%Y-%m-%d"), "project": project, "who": who,
            "model": "claude-sonnet-5-5", "in": tok, "out": 0, "cache_read": 0, "cache_write": 0, "cost": 0,
            "phase": "execute", "stage": stage}
# Expense tracker: 1.5 M tokens (Developer first); Garden planner: 300 k (Tester first); Empty project: nothing
(tmp / "d" / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
    urow("expense-tracker", "Developer", 200, 1_000_000, "build"), urow("expense-tracker", "Reviewer", 100, 500_000, "review"),
    urow("garden-planner", "Tester", 300, 200_000, "test"), urow("garden-planner", "Developer", 250, 100_000, "build")]))
env = {**os.environ, "AITEAM_HOME": str(tmp / "d"), "AITEAM_SECRETS_FILE": str(tmp / "s.json")}
proc = subprocess.Popen([sys.executable, str(HERE / "demo_server.py")], env=env, stdout=subprocess.PIPE, text=True)
url = proc.stdout.readline().strip()
fails, errs = [], []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)
def safe(fn, default="<missing>"):
    try: return fn()
    except Exception: return default
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.set_default_timeout(3000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        for name in ("Empty project", "Expense tracker", "Garden planner"):
            page.click("#newBtn"); page.fill("#newName", name); page.click("#newForm button[type=submit]")
            expect(page.locator(".m.fred").last).to_contain_text("What would you like to build", timeout=10000)
        # The demo chat logs a small greeting row ("Fred", "total") for every new project, a moment after the greeting
        # shows. Wait for those rows, then drop them so only the seeded records remain (an empty project is empty).
        log = tmp / "d" / "usage-log.jsonl"
        for _ in range(100):
            if log.read_text().count('"who": "total"') >= 3: break
            time.sleep(0.1)
        time.sleep(1)
        keep = [l for l in log.read_text().splitlines() if json.loads(l)["who"] not in ("Fred", "total")]
        log.write_text("".join(l + "\n" for l in keep))
        for own in (tmp / "ws").glob("*/.aiteam/usage.jsonl"): own.unlink()   # each project's own copy of those rows
        page.click("#usageMeter")
        dlg = page.locator("#useDlg"); expect(dlg).to_be_visible()
        body = dlg.locator("#useBody")
        check("Overview has the by-project breakdown", body.locator("details.usebreak[data-sec=project]").count() == 1)
        dlg.get_by_role("tab", name="By project").click()
        time.sleep(0.8)
        sel = dlg.locator("select")
        check("a dropdown of projects is shown", sel.count() == 1, str(sel.count()))
        opts = [o.strip() for o in sel.first.locator("option").all_inner_texts()] if sel.count() else []
        check("dropdown lists all three projects", all(any(n in o for o in opts) for n in ("Empty project", "Expense tracker", "Garden planner")), str(opts))
        chosen = safe(lambda: sel.first.locator("option:checked").inner_text(), "")
        check("dropdown defaults to the open project", "Garden planner" in chosen, repr(chosen))
        txt = body.inner_text()
        check("placeholder 'coming next' is gone", "coming next" not in txt.lower())
        check("plan limits are not shown (they stay in Overview, CR-9)", body.locator("[data-plan]").count() == 0)
        check("three graphs (the new one is an empty hint without records)", body.locator("svg[role=img]").count() == 3, str(body.locator("svg[role=img]").count()))
        on = body.locator("[data-unit].on")
        check("time base starts on All time", on.count() == 1 and safe(lambda: on.inner_text().strip()) == "All time")
        for u in ("Today", "7 days", "30 days", "1 year", "All time"):
            check(f"time base has {u}", body.locator("[data-unit]", has_text=u).count() >= 1)
        det = body.locator("details.usebreak")
        heads = [safe(lambda d=d: d.locator("summary").inner_text().strip()) for d in det.all()]
        check("breakdowns are By agent and By phase only, no By project", heads == ["By agent", "By phase"], str(heads))
        check("breakdowns collapsed by default", det.count() > 0 and all(d.get_attribute("open") is None for d in det.all()))
        garden_totals = safe(lambda: body.locator("table.ut").first.inner_text(), "")
        if det.count(): det.nth(0).locator("summary").click()
        agents = [r.inner_text().split("\t")[0].strip() for r in det.nth(0).locator("tr:has(td)").all()] if det.count() else []
        check("Garden planner agents only, by tokens", agents == ["Tester", "Developer"], str(agents))
        page.screenshot(path=str(OUT / "usage-by-project-garden.png"))
        # change the dropdown
        if sel.count(): safe(lambda: sel.first.select_option(label=next(o for o in opts if "Expense tracker" in o)))
        time.sleep(1)
        exp_totals = safe(lambda: body.locator("table.ut").first.inner_text(), "")
        check("changing the dropdown reloads the figures", exp_totals != garden_totals and "1.5 M" in exp_totals, f"{garden_totals!r} -> {exp_totals!r}")
        check("Garden figures show 300 k", "300 k" in garden_totals, repr(garden_totals))
        d2 = body.locator("details.usebreak")
        if d2.count(): d2.nth(0).locator("summary").click()
        agents2 = [r.inner_text().split("\t")[0].strip() for r in d2.nth(0).locator("tr:has(td)").all()] if d2.count() else []
        check("Expense tracker agents only, by tokens", agents2 == ["Developer", "Reviewer"], str(agents2))
        page.screenshot(path=str(OUT / "usage-by-project-expense.png"))
        # project without records
        if sel.count(): safe(lambda: sel.first.select_option(label=next(o for o in opts if "Empty project" in o)))
        time.sleep(1)
        t3 = body.inner_text()
        check("project without records says 'No records yet'", "No records yet" in t3)
        d3 = body.locator("details.usebreak")
        check("empty project: two sections, still collapsed", d3.count() == 2 and all(d.get_attribute("open") is None for d in d3.all()))
        check("no error shown for the empty project", "error" not in t3.lower())
        page.screenshot(path=str(OUT / "usage-by-project-empty.png"))
        # back to Overview
        dlg.get_by_role("tab", name="Overview").click(); time.sleep(0.8)
        check("Overview shows all projects again", body.locator("details.usebreak[data-sec=project]").count() == 1
              and "coming next" not in body.inner_text().lower())
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs)
for e in errs: print("  JS:", e)
print("FAILED: " + ", ".join(fails) if fails else "ALL BY-PROJECT TAB UI CHECKS PASSED")
sys.exit(1 if fails else 0)
