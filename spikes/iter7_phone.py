"""Proof of 2.0 iteration 7 with the real app in its own process and a stand-in for Telegram on this PC (real network calls, nothing leaves the PC).

  python spikes/iter7_phone.py <empty folder> [screenshot.png]

1. A card waits, the app is closed normally and started again; then the same after a hard kill.
2. Telegram cannot be reached for 60 seconds while a card, an alert and an answer at the PC happen.
"""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
REPO, BASE = Path(__file__).resolve().parent.parent, Path(sys.argv[1]).resolve()
OUTAGE = 60
ENV = {**os.environ, "AITEAM_HOME": str(BASE / "data"), "AITEAM_SECRETS_FILE": str(BASE / "s.json"), "PYTHONIOENCODING": "utf-8"}
APP = r"""
import asyncio, json, sys, threading
sys.path.insert(0, sys.argv[1])
from app import projects, secrets_store, settings, telegram
telegram.API = "http://127.0.0.1:" + sys.argv[2] + "/bot{token}/{method}"
secrets_store.set_secret("telegram_bot_token", "123:abc")
settings.save({"telegram_chat_id": 4242, "telegram_bot": "stand_in_bot", "setup_complete": True, "pipeline_auto": False,
               "workspace_dir": sys.argv[3]})
slug = (projects.list_projects() or [None])[0]
slug = slug["slug"] if slug else projects.create("Invoice tracker")["slug"]
from app.server import App, serve
app = App(); httpd, url = serve(app); eng = app.engine
say = lambda **k: print(json.dumps(k), flush=True)
say(url=url, slug=slug)
for line in sys.stdin:
    c = json.loads(line)
    if c["do"] == "ask":
        card = {"title": c["title"], "who": "Developer", "tool": "Bash", "details": c["command"], "what": "Installs a package.",
                "risk": "medium", "risk_reason": "It installs software.", "grant": c["title"]}
        asyncio.run_coroutine_threadsafe(eng.session(slug).ask_user("approval", card), eng.loop)
    elif c["do"] == "limit":
        eng.notify("limit", slug=slug, text="Your Claude plan's usage limit was reached, so the work stopped.")
    elif c["do"] == "pc":
        eng.respond(next(e["id"] for e in app.hub.history(slug) if e.get("title") == c["title"] and e["status"] == "pending"), {"approved": True})
    elif c["do"] == "cards":
        say(cards={e["title"]: e["status"] for e in app.hub.history(slug) if e["type"] == "approval"},
            grants=list(eng.sessions[slug].grants) if slug in eng.sessions else [], phone=app.telegram.status())
    elif c["do"] == "quit":
        eng.shutdown(); httpd.shutdown(); break
"""


class Phone:
    """What the phone shows: message number -> {text, buttons}. Runs as a small web server that can be unplugged."""

    def __init__(self):
        self.messages, self.updates, self.toasts, self.next, self.log = {}, [], [], 100, []
        self.server, self.port, self.lock = None, 0, threading.Lock()
        self.plug()

    def plug(self):
        phone = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                params = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                out = json.dumps({"ok": True, "result": phone.answer(self.path.rsplit("/", 1)[1], params)}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

            def log_message(self, *a): pass

        class S(ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, *a): pass
        self.server = S(("127.0.0.1", self.port), H)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()

    def unplug(self):
        self.server.shutdown(); self.server.server_close()

    def answer(self, method, p):
        if method == "getUpdates":
            for _ in range(10):   # a short long-poll
                with self.lock:
                    self.updates = [u for u in self.updates if u["update_id"] >= p["offset"]]
                    if self.updates: return self.updates
                time.sleep(0.1)
            return []
        with self.lock:
            rows = (p.get("reply_markup") or {}).get("inline_keyboard") or []
            if method == "sendMessage":
                self.next += 1
                self.messages[self.next] = {"text": p["text"], "buttons": [b["callback_data"] for r in rows for b in r]}
                self.log.append((time.time(), "sent", p["text"]))
                return {"message_id": self.next}
            if method == "editMessageText":
                self.messages[p["message_id"]] = {"text": p["text"], "buttons": []}
                self.log.append((time.time(), "edited", p["text"]))
            if method == "answerCallbackQuery":
                self.toasts.append(p["text"])
            return {}

    def press(self, data):
        n = len(self.toasts)
        with self.lock:
            self.updates.append({"update_id": time.time_ns() // 1000, "callback_query": {"id": "q", "data": data, "from": {"id": 4242},
                                                                                    "message": {"chat": {"id": 4242}}}})
        wait(lambda: len(self.toasts) > n)
        return self.toasts[-1] if len(self.toasts) > n else ""

    def with_text(self, word):
        return [m for m in list(self.messages.values()) if word in m["text"]]


class Run:
    def __init__(self, phone):
        self.p = subprocess.Popen([sys.executable, "-c", APP, str(REPO), str(phone.port), str(BASE / "projects")], env=ENV, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=(BASE / "app.log").open("a"), text=True, encoding="utf-8")
        self.url = self.read()["url"]

    def read(self):
        while True:
            line = self.p.stdout.readline()
            if not line: raise SystemExit("the app stopped: see app.log")
            if line.startswith("{"): return json.loads(line)

    def do(self, what, **k):
        self.p.stdin.write(json.dumps({"do": what, **k}) + "\n"); self.p.stdin.flush()
        return self.read() if what == "cards" else None


def wait(cond, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if cond(): return True
        time.sleep(0.05)
    return False


fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({extra})" if extra else ""), flush=True)
    if not cond: fails.append(name)


(BASE / "data").mkdir(parents=True, exist_ok=True); (BASE / "projects").mkdir(exist_ok=True)
phone = Phone()
app = Run(phone)
try:
    app.do("ask", title="Install rich", command="pip install rich")
    check("the card reaches the phone", wait(lambda: phone.with_text("Install rich")))
    links = [phone.with_text("Install rich")[0]["buttons"][0]]
    for how in ("closed normally", "killed"):
        time.sleep(0.5)
        if how == "killed": app.p.kill()
        else: app.do("quit")
        app.p.wait(20)
        before = len(phone.messages)
        check(f"{how}: nothing false on the phone", not phone.with_text("Answered at the PC"))
        t = time.time(); app = Run(phone)
        check(f"{how}: the card comes again", wait(lambda: len(phone.messages) == before + 1), f"{time.time() - t:.1f} s after the start")
        check(f"{how}: the old message says it moved", wait(lambda: len(phone.with_text("moved to a newer message")) == len(links)))
        links.append(list(phone.messages.values())[-1]["buttons"][0])
        toast = phone.press(links[-2])
        check(f"{how}: the old button says it moved", "moved" in toast, toast)
    check("not approved by an old button", app.do("cards")["cards"] == {"Install rich": "pending"})
    toast = phone.press(links[-1])
    got = app.do("cards")
    check("the new button approves exactly that action", got["cards"] == {"Install rich": "approved"} and got["grants"] == ["Install rich"], toast)

    print(f"Telegram is unplugged for {OUTAGE} seconds", flush=True)
    app.do("ask", title="Before the cut", command="git push")
    wait(lambda: phone.with_text("Before the cut")); time.sleep(0.5)
    phone.unplug(); cut = time.time(); seen = len(phone.log)
    app.do("ask", title="During the cut", command="pip install pillow")
    app.do("ask", title="Answered meanwhile", command="pip install numpy")
    app.do("limit")
    app.do("pc", title="Before the cut"); app.do("pc", title="Answered meanwhile")
    time.sleep(8)
    st = app.do("cards")["phone"]
    check("the window knows what waits and why", st["waiting"] == 2 and "Could not reach Telegram" in st["problem"], f"{st['waiting']} waiting: {st['problem']}")
    if len(sys.argv) > 2:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="msedge"); page = b.new_page(viewport={"width": 1100, "height": 800}); page.goto(app.url)
            page.wait_for_timeout(1200); page.evaluate("document.getElementById('onboard').hidden = true; document.getElementById('onboard').style.display = 'none'"); page.click("#settingsBtn"); page.click('.stab[data-s="setup"]'); page.wait_for_timeout(800)
            page.evaluate("document.querySelectorAll('#setDlg details').forEach(d => d.open = true)")
            el = page.locator("#phoneState"); el.scroll_into_view_if_needed(); check("Settings shows it", "waiting to be sent" in el.inner_text(), el.inner_text())
            page.screenshot(path=sys.argv[2]); b.close()
    time.sleep(max(0, cut + OUTAGE - time.time()))
    phone.plug(); back = time.time()
    check("everything arrives after the cut", wait(lambda: phone.with_text("During the cut") and phone.with_text("usage limit") and
                                                  any("Answered at the PC" in m["text"] for m in phone.with_text("Before the cut")), 35), f"{time.time() - back:.1f} s after the network came back")
    check("a card answered meanwhile is not sent", not phone.with_text("Answered meanwhile"))
    time.sleep(1)
    check("nothing arrives twice", len(phone.log) - seen == 3, f"{len(phone.log) - seen} messages or changes")
    toast = phone.press(phone.with_text("During the cut")[0]["buttons"][1])
    check("its button works", app.do("cards")["cards"]["During the cut"] == "declined", toast)
    app.do("quit"); app.p.wait(20)
finally:
    if app.p.poll() is None: app.p.kill()
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(bool(fails))
