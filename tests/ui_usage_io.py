"""Browser test of CR-9 / REQ-14: the Usage graph 'Output and cache reads'. Checks: the graph (container data-graph="io",
heading 'Output and cache reads') is on Overview and By project; the plan-limit bars ([data-plan]) stay on Overview and are gone
from By project; an empty-state hint shows without records; markers are circle[data-series="out"] / circle[data-series="cache"]
inside the container, drawn only for buckets that have a figure (old rows without 'out' leave a gap, never a marker at 0); the
output share (%) is shown; the graph follows the Today / 7 days / 30 days / 1 year / All time buttons.
Usage: python tests/ui_usage_io.py <screenshot folder>"""
import json, os, subprocess, sys, tempfile, time
from datetime import date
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

def write_rows(slug):
    now = time.time(); rows = []
    def r(t, **kw):
        return {"t": t, "day": date.fromtimestamp(t).isoformat(), "project": slug, "who": "Developer", "model": "claude-sonnet-5-5",
                "in": 2000, "cache_write": 0, "cost": 0, "phase": "execute", "stage": "build", **kw}
    rows.append(r(now - 20 * 86400))                                 # before 1.6.6: no out, no cache_read (days chosen so "All time" weeks never merge)
    rows.append(r(now - 14 * 86400, out=400, cache_read=8000))
    rows.append(r(now - 60, out=600, cache_read=12000))
    with open(tmp / "d" / "usage-log.jsonl", "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(x) + "\n" for x in rows))
    for own in (tmp / "ws").rglob("usage.jsonl"):   # a project with its own ledger reads that, not the app's log
        with open(own, "a", encoding="utf-8") as f:
            f.write("".join(json.dumps(x) + "\n" for x in rows))

G ='[data-graph="io"]'
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.click("#newBtn"); page.fill("#newName", "Graph test"); page.click("#newForm button[type=submit]")
        expect(page.locator(".m.fred").last).to_contain_text("What would you like to build", timeout=10000)
        slug = "graph-test"
        dlg = page.locator("#useDlg"); body = dlg.locator("#useBody")

        # no records: empty-state hint
        page.click("#usageMeter"); expect(dlg).to_be_visible(); page.wait_for_timeout(800)
        check("Overview shows the graph container", body.locator(G).count() == 1)
        check("graph has the heading 'Output and cache reads'", "Output and cache reads" in body.locator(G).inner_text())
        check("graph shows an empty-state hint without records",
              any(w in body.locator(G).inner_text().lower() for w in ("no records", "nothing", "no tokens", "no data")), body.locator(G).inner_text())
        check("no markers drawn without records", body.locator(G + " circle[data-series]").count() == 0)
        page.screenshot(path=OUT / "usage-io-empty.png")
        page.keyboard.press("Escape")
        if dlg.is_visible(): dlg.locator("button", has_text="Close").first.click()

        # with records
        write_rows(slug)
        page.click("#usageMeter"); expect(dlg).to_be_visible(); page.wait_for_timeout(800)
        dlg.locator("[data-unit=month]").click(); page.wait_for_timeout(800)
        check("Overview keeps the plan-limit bars ([data-plan])", body.locator("[data-plan]").count() >= 1)
        g = body.locator(G)
        check("Overview graph is there with records", g.count() == 1)
        check("out markers only for the 2 days that have 'out' (old row = gap, none at 0)",
              g.locator("circle[data-series=out]").count() == 2, g.locator("circle[data-series=out]").count())
        check("cache-read markers only for the 2 days that have the figure", g.locator("circle[data-series=cache]").count() == 2)
        check("no marker is drawn for a value of 0", g.locator("circle[data-v='0']").count() == 0)
        check("the output share is shown in %", "%" in g.inner_text(), g.inner_text())
        check("empty hint is gone when there are records", "no records" not in g.inner_text().lower())
        page.screenshot(path=OUT / "usage-io-overview.png")

        # follows the time buttons
        for key in ("day", "week", "year", "all"):
            dlg.locator(f"[data-unit={key}]").click(); page.wait_for_timeout(700)
            check(f"graph still present after the '{key}' button", body.locator(G).count() == 1)
        dlg.locator("[data-unit=day]").click(); page.wait_for_timeout(700)
        check("Today: only the 'now' row has a point (1 out marker)", body.locator(G + " circle[data-series=out]").count() == 1,
              body.locator(G + " circle[data-series=out]").count())
        page.screenshot(path=OUT / "usage-io-today.png")
        dlg.locator("[data-unit=all]").click(); page.wait_for_timeout(700)
        check("All time: 2 out markers (old row is a gap)", body.locator(G + " circle[data-series=out]").count() == 2)

        # By project
        dlg.get_by_role("tab", name="By project").click(); page.wait_for_timeout(1000)
        check("By project shows the graph", body.locator(G).count() == 1)
        check("By project has the heading", "Output and cache reads" in body.locator(G).inner_text())
        check("By project has NO [data-plan] elements", body.locator("[data-plan]").count() == 0, body.locator("[data-plan]").count())
        check("By project has no 'Plan limits' text", "Plan limits" not in body.inner_text() and "Your Claude plan" not in body.inner_text())
        n_=body.locator(G + " circle[data-series=out]").count(); check("By project markers follow the project's rows", n_ == 2, (n_, page.evaluate("[UQ.scope, cur, (S.projects||[]).map(p=>p.slug)]"), dlg.locator("[data-unit].on").inner_text()))
        page.screenshot(path=OUT / "usage-io-by-project.png")
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs, errs[:3])
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL USAGE-IO UI CHECKS PASSED")
