"""Proof of 2.0 iteration 5 with a real copy of the app: make projects, move the app's folder, break an environment,
click Repair in the window. No Claude tokens and no internet are used.

  python spikes/iter5_move.py <folder that holds a copy of the app as "AI Team Lite" (app + python)> <folder for screenshots>
"""
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

BASE, SHOTS = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
OLD, NEW, DATA, WS = BASE / "AI Team Lite", BASE / "Moved somewhere else", BASE / "data", BASE / "projects"
ENV = {**os.environ, "AITEAM_HOME": str(DATA), "AITEAM_SECRETS_FILE": str(BASE / "s.json"), "PYTHONIOENCODING": "utf-8"}
MAKE = """
import subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from app import envs, projects
for name, how in (("Photos", "2.0"), ("Notes", "2.0"), ("Older one", "1.x")):
    p = projects.create(name); f = projects.project_dir(p["slug"])
    (f / "requirements.txt").write_text("--no-index\\n--find-links ../wheels\\nminigreet==1.0\\n")
    (f / "main.py").write_text("import ssl, sqlite3, minigreet; print('hello', minigreet.VERSION)")
    (f / "run.bat").write_text("@.venv\\\\Scripts\\\\python main.py\\n")
    if how == "1.x": subprocess.run([sys.executable, "-m", "venv", str(f / ".venv")], check=True)
    else: envs.make(f)
    envs._install(f, f / ".venv", {})
    projects.update(p["slug"], phase="review")
print(envs.python())
"""
SERVE = """
import sys, threading, time
sys.path.insert(0, sys.argv[1])
from app import care, engine
from app.server import App, serve
app = App(); httpd, url = serve(app)
threading.Thread(target=care.loop, args=(app,), daemon=True).start()
print(url, flush=True); time.sleep(300)
"""
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"), flush=True)
    if not cond: fails.append(name)


def runs(slug):
    r = subprocess.run(["cmd", "/c", str(WS / slug / "run.bat")], cwd=WS / slug, capture_output=True, text=True, timeout=60)
    return "hello 1.0" in r.stdout


DATA.mkdir(parents=True, exist_ok=True); (WS / "wheels").mkdir(parents=True, exist_ok=True); SHOTS.mkdir(parents=True, exist_ok=True)
(DATA / "settings.json").write_text(json.dumps({"setup_complete": True, "workspace_dir": str(WS), "auth_mode": "subscription",
                                                "subscription_signed_in": True, "pipeline_auto": False}))
with zipfile.ZipFile(WS / "wheels" / "minigreet-1.0-py3-none-any.whl", "w") as z:
    z.writestr("minigreet.py", "VERSION = '1.0'\n")
    z.writestr("minigreet-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: minigreet\nVersion: 1.0\n")
    z.writestr("minigreet-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nGenerator: t\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
    z.writestr("minigreet-1.0.dist-info/RECORD", "")
r = subprocess.run([str(OLD / "python" / "python.exe"), "-c", MAKE, str(OLD)], env=ENV, capture_output=True, text=True, timeout=300)
assert r.returncode == 0, r.stderr[-2000:]
kept = Path(r.stdout.strip().splitlines()[-1])
check("projects get a Python outside the app's folder", not kept.is_relative_to(OLD) and kept.exists(), kept)
print("size of that Python:", sum(f.stat().st_size for f in kept.parent.rglob("*") if f.is_file()) // 2**20, "MB")
check("all three projects start", all(map(runs, ("photos", "notes", "older-one"))))

OLD.rename(NEW)
check("app folder moved: both 2.0 projects still start", runs("photos") and runs("notes"))
check("app folder moved: the project made the 1.x way stopped", not runs("older-one"))
(WS / "notes" / ".venv" / "Scripts" / "python.exe").unlink()
(WS / "notes" / ".venv" / "pyvenv.cfg").write_text("home = C:\\nowhere\nversion = 3.9.1\n")
check("one environment broken on purpose", not runs("notes"))

app = subprocess.Popen([str(NEW / "python" / "python.exe"), "-c", SERVE, str(NEW)], env=ENV, stdout=subprocess.PIPE, text=True)
try:
    url = app.stdout.readline().strip()
    from playwright.sync_api import expect, sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1280, "height": 850}); errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        expect(page.locator("#plist .careline")).to_have_count(2, timeout=40000)
        check("the app found both by itself at the start", "cannot start" in page.locator("#plist").inner_text())
        page.screenshot(path=SHOTS / "v2-care-list.png")
        for name, slug in (("Older one", "older-one"), ("Notes", "notes")):
            t0 = time.time()
            page.locator("#plist li", has_text=name).locator(".careline").click()
            page.locator("#careRepair").wait_for(timeout=15000)
            if slug == "notes": page.screenshot(path=SHOTS / "v2-care-repair.png")
            page.click("#careRepair")
            expect(page.locator("#plist li", has_text=name).locator(".careline")).to_have_count(0, timeout=120000)
            print("   said:", page.locator("#msgs").inner_text().strip().splitlines()[-1], f"({time.time() - t0:.0f} s)")
            check(f"Repair fixed {name}", runs(slug))
        page.screenshot(path=SHOTS / "v2-care-repaired.png")
        check("no JavaScript errors", not errs, errs)
        b.close()
finally:
    app.kill()
NEW.rename(OLD)
check("app folder moved back: all three start", all(map(runs, ("photos", "notes", "older-one"))))
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL CHECKS PASSED")
