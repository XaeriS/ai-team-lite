"""Browser test of the "Generate the installer" button (CR-6): it sits next to Pause in the project header, is greyed
out with a tooltip naming what is missing (iteration open / not pushed to GitHub), is clickable when all is good, and
Settings has the 'Folder for installers' setting with a field and a folder picker button.
Interface expected: the button contains the text 'Generate the installer' (id installerBtn), its `title` is the tooltip,
it is disabled while GET /api/projects/<slug>/installer-state says enabled=false."""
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
GIT = ["git", "-c", "user.name=T", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
def git(folder, *a): subprocess.run([*GIT, *a], cwd=str(folder), check=True, capture_output=True)
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)
def safe(fn, default="<missing>"):
    try: return fn()
    except Exception: return default
def set_iterations(folder, statuses):
    f = folder / ".aiteam" / "project.json"
    p = json.loads(f.read_text(encoding="utf-8"))
    p["plan_approved"] = True
    p["iterations"] = [{"n": i, "name": f"Feature {i}", "goal": "", "requirements": [], "kind": "feature", "status": s}
                       for i, s in enumerate(statuses, 1)]
    f.write_text(json.dumps(p), encoding="utf-8")
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.click("#newBtn"); page.fill("#newName", "Shop app"); page.click("#newForm button[type=submit]")
        expect(page.locator(".m.fred").last).to_contain_text("What would you like to build", timeout=10000)
        folder = next(p for p in (tmp / "ws").iterdir() if p.is_dir())
        btn = page.locator("#installerBtn")
        check("the button 'Generate the installer' exists", btn.count() == 1 and "Generate the installer" in safe(lambda: btn.inner_text(), ""))
        pause = page.locator("#pauseBtn")
        near = False
        if btn.count():
            bb, pb = btn.bounding_box(), pause.bounding_box()
            near = bool(bb and pb and abs((bb["y"] + bb["height"] / 2) - (pb["y"] + pb["height"] / 2)) < 15
                        and abs(bb["x"] - (pb["x"] + pb["width"])) < 60 or abs(pb["x"] - (bb["x"] + bb["width"])) < 60)
        check("the button sits next to Pause in the header", near)
        # state 1: an iteration is still open and nothing is pushed
        set_iterations(folder, ["done", "planned"])
        page.reload(); time.sleep(1.0)
        if not btn.is_visible():
            page.locator("text=Shop app").first.click(); time.sleep(0.8)
        check("greyed out when an iteration is open", btn.count() == 1 and btn.is_disabled())
        tip = safe(lambda: btn.get_attribute("title") or "", "")
        check("tooltip says 'Iteration 2 is not finished'", "Iteration 2 is not finished" in tip, tip)
        check("tooltip says 'Not pushed to GitHub yet'", "Not pushed to GitHub yet" in tip, tip)
        page.screenshot(path=str(OUT / "installer-button-disabled.png"))
        # state 2: all done, committed and pushed to a local bare repository
        bare = tmp / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
        (folder / "main.py").write_text("print('hi')\n")
        if not (folder / ".git").exists(): git(folder, "init", "-b", "main")
        git(folder, "add", "-A"); git(folder, "commit", "-m", "first")
        git(folder, "remote", "add", "origin", str(bare)); git(folder, "push", "-u", "origin", "main")
        set_iterations(folder, ["done", "done"]); time.sleep(5.5)   # the server keeps the Git answer for 5 s
        page.reload(); time.sleep(1.0)
        if not btn.is_visible():
            page.locator("text=Shop app").first.click(); time.sleep(0.8)
        check("clickable when everything is done and pushed", btn.count() == 1 and btn.is_enabled())
        page.screenshot(path=str(OUT / "installer-button-enabled.png"))
        # state 3: a tracked file changed after the push
        (folder / "main.py").write_text("print('changed')\n"); time.sleep(5.5)   # Git answer is kept 5 s
        page.reload(); time.sleep(1.0)
        if not btn.is_visible():
            page.locator("text=Shop app").first.click(); time.sleep(0.8)
        check("greyed out again with an uncommitted change", btn.count() == 1 and btn.is_disabled())
        # while a build runs the server says installing=true: the button stays 'Building...' and not clickable,
        # also after the transient project_list event; it is released only when the state says so
        state = {"installing": True}
        def fake_state(route):
            route.fulfill(content_type="application/json", body=json.dumps({"enabled": True, "missing": [], **state}))
        page.route("**/installer-state", fake_state)
        page.evaluate("installerDone()"); page.wait_for_timeout(600)
        check("'Building...' and disabled while installing", btn.is_disabled() and "Building" in btn.inner_text())
        page.evaluate("loadState().then(installerDone)"); page.wait_for_timeout(600)
        check("still disabled after the transient project_list event", btn.is_disabled() and "Building" in btn.inner_text())
        state["installing"] = False
        page.evaluate("installerDone()"); page.wait_for_timeout(600)
        check("clickable again once the state says installing=false", btn.is_enabled() and "Generate" in btn.inner_text())
        page.unroute("**/installer-state")
        # settings
        page.click("#settingsBtn")
        dlg = page.locator("#setDlg"); expect(dlg).to_be_visible()
        check("Settings has 'Folder for installers'", "Folder for installers" in dlg.inner_text())
        field = dlg.locator("#setInstallerDir")
        check("with a folder field", field.count() == 1)
        check("and a folder picker button", dlg.locator("#pickInstallerDir").count() == 1)
        page.screenshot(path=str(OUT / "installer-settings.png"))
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs)
for e in errs: print("  JS:", e)
print("FAILED: " + ", ".join(fails) if fails else "ALL INSTALLER BUTTON UI CHECKS PASSED")
sys.exit(1 if fails else 0)
