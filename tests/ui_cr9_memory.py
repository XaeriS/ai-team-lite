"""Browser test of CR-9: memory per project. The page's /api/memory answer is replaced (Playwright route) by a fake
one, so the figures are known. Checks: Usage > Overview table "Memory now by project" with an "AI Team Lite itself"
line; Usage > By project "Memory now" section; the project header line "Memory 6.4 GB (tests 6.0 GB)" only when the
project's total is above 1024 MB. Usage: python tests/ui_cr9_memory.py <screenshot folder>"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Fred", "advanced_mode": True, "workspace_dir": str(tmp / "ws")}))
env = {**os.environ, "AITEAM_HOME": str(tmp / "d"), "AITEAM_SECRETS_FILE": str(tmp / "s.json")}
proc = subprocess.Popen([sys.executable, str(HERE / "demo_server.py")], env=env, stdout=subprocess.PIPE, text=True)
url = proc.stdout.readline().strip()
fails, errs = [], []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)

state = {"big": True}
def answer():
    rows = []
    for slug, name in state["slugs"].items():
        if slug == state["target"]:
            tot, eng, tst, oth = (6554, 400, 6144, 10) if state["big"] else (700, 300, 300, 100)
        else:
            tot, eng, tst, oth = 300, 200, 50, 50
        rows.append({"slug": slug, "name": name, "total_mb": tot, "engine_mb": eng, "tests_mb": tst, "other_mb": oth})
    return {"at": time.time(), "total_mb": 900 + sum(r["total_mb"] for r in rows), "app_mb": 900, "unreadable": 0, "projects": rows}
def handle(route):
    route.fulfill(status=200, content_type="application/json", body=json.dumps(answer()))
state["slugs"] = {}
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.route("**/api/memory*", handle)
        page.goto(url)
        for name in ("Heavy tests", "Light one"):
            page.click("#newBtn"); page.fill("#newName", name); page.click("#newForm button[type=submit]")
            expect(page.locator(".m.fred").last).to_contain_text("What would you like to build", timeout=10000)
            state["slugs"][name.lower().replace(" ", "-")] = name
        state["target"] = "heavy-tests"
        page.locator("#plist li", has_text="Heavy tests").click()
        header = page.locator("#cost").locator("xpath=..")

        # header line above 1 GB
        page.click("#usageMeter"); page.wait_for_timeout(1200); page.keyboard.press("Escape")
        page.locator("#useDlg [data-close], #useDlg .x, #useDlg button", has_text="Close").first.click() if page.locator("#useDlg").is_visible() else None
        page.wait_for_function("document.body.innerText.includes('Memory 6.4 GB')", timeout=8000)
        check("CR-9 header shows 'Memory 6.4 GB (tests 6.0 GB)' above 1 GB",
              "Memory 6.4 GB (tests 6.0 GB)" in header.inner_text(), header.inner_text())
        page.screenshot(path=OUT / "cr9-header-warning.png")

        # Overview table
        page.click("#usageMeter")
        dlg = page.locator("#useDlg"); expect(dlg).to_be_visible()
        body = dlg.locator("#useBody"); page.wait_for_timeout(800)
        txt = body.inner_text()
        check("CR-9 Overview has 'Memory now by project'", "Memory now by project" in txt)
        check("CR-9 Overview table lists both projects", "Heavy tests" in txt and "Light one" in txt)
        check("CR-9 Overview has the 'AI Team Lite itself' line", "AI Team Lite itself" in txt)
        check("CR-9 Overview table has a table element", body.locator("table", has_text="Heavy tests").count() >= 1)
        page.screenshot(path=OUT / "cr9-overview-table.png")

        # By project
        dlg.get_by_role("tab", name="By project").click(); page.wait_for_timeout(1000)
        txt = body.inner_text()
        check("CR-9 By project has a 'Memory now' section", "Memory now" in txt, txt[:300])
        check("CR-9 By project shows the project's figures (6.4 GB total, 6.0 GB tests)", "6.4 GB" in txt and "6.0 GB" in txt, txt[:400])
        check("CR-9 By project names engine, tests and launch, other",
              all(w in txt for w in ("engine", "ests and launch", "ther")) or all(w in txt.lower() for w in ("engine", "tests and launch", "other")))
        page.screenshot(path=OUT / "cr9-by-project.png")
        dlg.locator("select").first.select_option(label=next(o.strip() for o in dlg.locator("select option").all_inner_texts() if "Light one" in o))
        page.wait_for_timeout(1000)
        check("CR-9 By project follows the chosen project (Light one has no 6.4 GB)", "6.4 GB" not in body.inner_text())
        page.keyboard.press("Escape")
        if dlg.is_visible(): page.locator("#useDlg button", has_text="Close").first.click()

        # header line below 1 GB: hidden
        state["big"] = False
        page.locator("#plist li", has_text="Light one").click(); page.locator("#plist li", has_text="Heavy tests").click()
        page.click("#usageMeter"); page.wait_for_timeout(1500)
        page.keyboard.press("Escape")
        if dlg.is_visible(): page.locator("#useDlg button", has_text="Close").first.click()
        page.wait_for_function("!document.body.innerText.includes('Memory 6.4 GB')", timeout=8000)
        check("CR-9 header line hidden at 700 MB", "Memory" not in header.inner_text(), header.inner_text())
        page.screenshot(path=OUT / "cr9-header-hidden.png")
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs, errs[:3])
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL CR-9 UI CHECKS PASSED")
