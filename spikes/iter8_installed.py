"""Proof of 2.0 iteration 8: the installed preview, beside 1.x. Nothing is downloaded and no Claude tokens are used.

  python spikes/iter8_installed.py <installed 2.0 folder> <installed 1.x folder> <speech.wav (16 kHz mono)> <before.json> <output folder>

Run by a Python that has Playwright; everything of the app runs with the installed copy's own Python. before.json holds the
fingerprint of the 1.x folder made before the installation (python spikes/iter8_installed.py --fingerprint <folder> <file>).
"""
import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
import winreg
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def fingerprint(folder):
    """Program files of 1.x (without Python's caches) and its registry entries."""
    h = hashlib.sha256()
    for f in sorted(Path(folder).rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            h.update(f"{f.relative_to(folder)}|{f.stat().st_size}|{f.stat().st_mtime_ns}\n".encode())
    reg = [reg_value(r"Software\AITeamLite", "InstallDir"),
           *(reg_value(UNINST + "AITeamLite", v) for v in ("DisplayName", "DisplayVersion", "InstallLocation", "UninstallString"))]
    return {"files": h.hexdigest(), "registry": reg}


def reg_value(key, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


UNINST = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
if sys.argv[1] == "--fingerprint":
    Path(sys.argv[3]).write_text(json.dumps(fingerprint(sys.argv[2])))
    sys.exit()

APP, ONE, WAV, BEFORE, OUT = (Path(a) for a in sys.argv[1:6])
PY, NAME = APP / "python" / "python.exe", "AI Team Lite 2 Preview"
OUT.mkdir(parents=True, exist_ok=True)
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({extra})" if extra else ""), flush=True)
    if not cond:
        fails.append(name)


def run(code, *args, env=None, timeout=120):
    r = subprocess.run([str(PY), "-c", f"import sys; sys.path.insert(0, {str(APP)!r})\n" + code, *map(str, args)], cwd=OUT,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})}, capture_output=True, text=True, encoding="utf-8",
                       timeout=timeout)
    if r.returncode:
        print(r.stderr[-1500:])
    return r.stdout.strip()


# ---------------------------------------------------------------- side by side
check("registered under its own name", reg_value(UNINST + "AITeamLite2Preview", "DisplayName") == NAME
      and reg_value(UNINST + "AITeamLite2Preview", "InstallLocation") == str(APP), str(reg_value(UNINST + "AITeamLite2Preview", "InstallLocation")))
check("1.x is exactly as it was", fingerprint(ONE) == json.loads(BEFORE.read_text()), str(reg_value(UNINST + "AITeamLite", "DisplayVersion")))
menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
check("both in the Start menu", (menu / NAME / f"{NAME}.lnk").exists() and (menu / "AI Team Lite" / "AI Team Lite.lnk").exists())

# ---------------------------------------------------------------- voice: spoken words from a file instead of the microphone
VOICE = r"""
import json, time, wave
import numpy as np
from app import paths, voice
print(json.dumps({"where": str(paths.install_dir()), "data": str(paths.data_dir()), "packages": voice.packages_available(), "model": voice.model_ready()}))
w = wave.open(sys.argv[1]); assert (w.getframerate(), w.getnchannels()) == (16000, 1)
audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
audio = np.concatenate([np.zeros(8000, np.float32), audio, np.zeros(8000, np.float32)])
events, now = [], [0.0]
def blocks():
    for i in range(0, len(audio), 4000):
        now[0] += 0.25
        yield audio[i:i + 4000]
t = time.time()
l = voice.Listener(events.append, source=blocks(), clock=lambda: now[0]); l.start(); l.thread.join(90)
print(json.dumps({"text": events[-1].get("text"), "state": events[-1]["state"], "live": sum(e["state"] == "partial" for e in events), "s": round(time.time() - t, 1)}))
print(json.dumps({"microphone": voice.device_name()}))
"""
lines = [json.loads(x) for x in run(VOICE, WAV).splitlines()]
check("the installed copy runs, with its own data", Path(lines[0]["where"]) == APP and lines[0]["data"].endswith(NAME), lines[0]["data"].split("\\")[-1])
check("voice parts and speech model are there", lines[0]["packages"] and lines[0]["model"])
heard = lines[1]
words = heard["text"].lower()
check("speech becomes text", heard["state"] == "final" and all(x in words for x in ("add", "dark mode", "invoice")), f"\"{heard['text']}\" in {heard['s']} s")
check("the end word stops it and is left out", "copy" not in words and heard["live"] > 0, f"{heard['live']} live updates")
print("microphone Windows offers: " + ("found" if lines[2]["microphone"] else "none"))

# ---------------------------------------------------------------- the installed window pages: spelling, usage, memory
home, now = OUT / "home", time.time()
home.mkdir(exist_ok=True)
(home / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription", "subscription_signed_in": True, "pipeline_auto": False,
                                                "workspace_dir": str(OUT / "projects"), "spell_languages": ["en", "fr"], "user_name": "Sam"}))
row = lambda who, out, cost, model="claude-opus-5-5": {"t": now - 600, "day": time.strftime("%Y-%m-%d"), "project": "invoice-tracker", "who": who, "model": model,
                                                       "in": 1000, "out": out, "cache_read": 50000, "cache_write": 4000, "cost": cost, "stage": "build", "phase": "execute"}
(home / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [row("Fred", 2000, 0.2), row("Developer", 30000, 1.4), row("Council", 1500, 0.1)]))
SERVE = """
import time
from app import projects
from app.server import App, serve
if not projects.load("invoice-tracker"): projects.create("Invoice tracker")
app = App(); httpd, url = serve(app); print(url, flush=True); time.sleep(120)
"""
srv = subprocess.Popen([str(PY), "-c", f"import sys; sys.path.insert(0, {str(APP)!r})\n" + SERVE], cwd=OUT, stdout=subprocess.PIPE, text=True,
                       env={**os.environ, "AITEAM_HOME": str(home), "AITEAM_SECRETS_FILE": str(OUT / "s.json")}, stderr=(OUT / "server.log").open("w"))
try:
    from playwright.sync_api import sync_playwright
    url = srv.stdout.readline().strip()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        page = b.new_page(viewport={"width": 1360, "height": 880})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.locator("#plist li", has_text="Invoice tracker").first.click()
        page.fill("#input", "")
        page.locator("#input").press_sequentially("Please recieve the facture from teh supplier", delay=10)
        page.wait_for_timeout(2500)
        marks = page.evaluate("[...document.querySelectorAll('#spellLayer mark, #spellLayer .bad, #spellLayer span')].map(x => x.textContent.trim()).filter(Boolean)")
        check("spelling marks the typos only (English and French)", marks == ["recieve", "teh"], str(marks))
        page.screenshot(path=str(OUT / "v2-installed-spelling.png"))
        page.click("#usageMeter")
        page.wait_for_timeout(1500)
        txt = page.locator("#useDlg").inner_text()
        check("the Usage window opens with its figures", "Overview" in txt and "By project" in txt and not errors, str(errors))
        data = page.evaluate("api('/api/usage?scope=invoice-tracker')")
        check("usage knows each role and the council", all(x in json.dumps(data) for x in ("Fred", "Developer", "Council")))
        mem = page.evaluate("api('/api/memory')")
        mine = next((r for r in mem.get("projects", []) if r["slug"] == "invoice-tracker"), None)
        check("memory is measured for the app and per project", mem.get("app_mb", 0) > 20 and mine is not None, f"app {mem.get('app_mb'):.0f} MB")
        page.screenshot(path=str(OUT / "v2-installed-usage.png"))
        b.close()
finally:
    srv.kill()

# ---------------------------------------------------------------- the real thing, started as its shortcut does
u32 = ctypes.windll.user32


def window():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        t = ctypes.create_unicode_buffer(200)
        u32.GetWindowTextW(h, t, 200)
        if t.value.startswith(f"{NAME} 2.0.0") and u32.IsWindowVisible(h):
            found.append((h, t.value))
        return True
    u32.EnumWindows(each, 0)
    return found


already = bool(window())
t = time.time()
app = subprocess.Popen([str(APP / "python" / f"{NAME}.exe"), str(APP / "app" / "main.py")], cwd=APP)
while not window() and time.time() - t < 40:
    time.sleep(0.2)
win = window()
check("the app opens its own window", bool(win), f"\"{win[0][1]}\" after {time.time() - t:.1f} s" if win else "no window")
time.sleep(4)
check("and keeps running", already or app.poll() is None)
if win and not already:   # close the window this check opened, as a user does
    u32.PostMessageW(ctypes.c_void_p(win[0][0]), 0x0010, 0, 0)
    try:
        app.wait(25)
    except subprocess.TimeoutExpired:
        pass
    check("closing the window ends it", app.poll() is not None)
    if app.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(app.pid)], capture_output=True)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(bool(fails))
