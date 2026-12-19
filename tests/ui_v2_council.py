"""Browser check of 2.0 iteration 6: the council's cards (a decision and a judged picture), its line on the hard-part
card, and its settings. The members answer with fixed texts, the window and the team's tools are the real ones."""
import json, os, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Sam", "workspace_dir": str(tmp / "ws"), "pipeline_auto": False}))
os.environ.update(AITEAM_HOME=str(tmp / "d"), AITEAM_SECRETS_FILE=str(tmp / "s.json"))
sys.path[:0] = [str(HERE.parent), str(HERE)]
from app import council, engine as engine_mod, projects, secrets_store, settings   # noqa: E402
from app.events import EventHub   # noqa: E402
from app.server import App, serve   # noqa: E402
from fakeclaude import FakeClient   # noqa: E402
from test_v2_proof import Team   # noqa: E402

secrets_store.set_secret("gemini_api_key", "k")
hold, fails, errs = threading.Event(), [], []


def ask(b, system, user, pictures=()):
    hold.wait(30)
    who, u = council.label(b), {"input_tokens": 3000, "output_tokens": 400}
    if system == council.JUDGE:
        return json.dumps({"good_enough": who != "Haiku", "why": "The sky is clear and the lake is sharp." if who != "Haiku" else
                           "The left edge is smeared and I would see it every day.", "worst": "a smeared left edge"}), u
    if system == council.REVIEW:
        return "ok\nFINAL RANKING: B, A, C, D, E, F", u
    return f"**Use one SQLite file.** It keeps the recipes together. Risk: the file gets damaged. {b['role']}", u


council.ask_member = ask
hub = EventHub(projects.history_file)
eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
httpd, url = serve(App(engine=eng, hub=hub))
t = Team(eng, hub)


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)


def later(fn):
    th = threading.Thread(target=fn, daemon=True); th.start(); return th


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1500, "height": 1000})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url); page.wait_for_function("typeof S === 'object' && S", timeout=8000)
        page.locator("#plist li", has_text="Photos").click(); page.wait_for_timeout(600)
        th = later(lambda: t.call("ask_council", {"question": "Where do we keep the recipes?", "context": "300 recipes, one person",
                                                  "your_answer": "One SQLite file", "scout_report": "", "topic": ""}))
        card = page.locator(".card.council").first; card.wait_for(timeout=8000)
        s = card.inner_text()
        check("the estimated cost is shown before the answers", "Estimated cost: about $" in s, s)
        check("five members with their places", all(x in s for x in ("Opus, the architect", "Haiku, the user's voice", "Gemini")), s)
        check("warns about Google", "Google" in s, s)
        hold.set(); th.join(20)
        rec = council.log(t.slug)[0]
        t.call("council_decision", {"id": rec["id"], "decision": "One SQLite file", "reason": "Easy to search and to back up"})
        page.wait_for_timeout(600); s = card.inner_text()
        check("every position is on the card", card.locator(".op").count() == 6, card.locator(".op").count())
        check("decision and real cost", "Fred decided:" in s and "One SQLite file" in s and "(estimated $" in s, s)
        card.locator(".op summary").nth(1).click()
        check("a position opens in full", card.locator(".op .doc").nth(1).is_visible())
        page.screenshot(path=OUT / "v2-council-decision.png")
        th = later(lambda: t.settle(answer={"decision": "go"}))
        hard = page.locator(".card", has_text="The council looked at it").last; hard.wait_for(timeout=20000); th.join(20)
        judged = page.locator(".card.council").nth(1); s = judged.inner_text()
        check("a picture is judged with votes and reasons", "2 of 3 say good enough" in s and "smeared" in s and judged.locator("img").count() >= 1, s)
        check("Gemini did not see the picture", "Not asked: Gemini Pro" in s and "pictures stay with Claude" in s, s)
        judged.scroll_into_view_if_needed(); page.wait_for_timeout(300)
        page.screenshot(path=OUT / "v2-council-picture.png")
        hard.locator(".councilline summary").click()
        check("the hard-part card shows the council's view", hard.locator(".councilline .op").count() == 3)
        page.click("#settingsBtn"); page.click(".stab[data-s=brains]"); page.wait_for_timeout(500)
        pane = page.locator("[data-sp=brains]")
        check("settings: three Claude members on, Gemini pictures off", page.locator("#setCouncilClaude input:checked").count() == 3
              and not page.locator("#setGeminiPics").is_checked(), pane.inner_text())
        page.screenshot(path=OUT / "v2-council-settings.png")
        page.locator("#setCouncilClaude input[value=sonnet]").uncheck(); page.fill("#setCouncilCap", "0.5"); page.check("#setGeminiPics")
        page.click("#setSave"); page.wait_for_timeout(800)
        st = settings.load()
        check("settings are saved", (st["council_claude"], st["council_cap"], st["council_gemini_pictures"]) == (["opus", "haiku"], 0.5, True), st)
        page.set_viewport_size({"width": 960, "height": 520}); page.wait_for_timeout(300)
        check("quarter screen: the cards fit", page.evaluate("[...document.querySelectorAll('.card.council')].every(c => c.scrollWidth <= c.clientWidth + 1)"))
        b.close()
finally:
    eng.shutdown(); httpd.shutdown()
check("no JavaScript errors", not errs, errs[:3])
print("\nALL CHECKS PASSED" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
