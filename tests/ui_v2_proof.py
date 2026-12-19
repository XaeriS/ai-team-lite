"""Browser check of V2-3 and V2-4: the hard-part card with the real picture, and the proofs in the Requirements tab."""
import asyncio, json, os, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots"); OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp()); (tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
    "subscription_signed_in": True, "user_name": "Sam", "workspace_dir": str(tmp / "ws"), "pipeline_auto": False}))
os.environ.update(AITEAM_HOME=str(tmp / "d"), AITEAM_SECRETS_FILE=str(tmp / "s.json"))
sys.path[:0] = [str(HERE.parent), str(HERE)]
from app import engine as engine_mod, projects, proof   # noqa: E402
from app.events import EventHub   # noqa: E402
from app.server import App, serve   # noqa: E402
from fakeclaude import FakeClient   # noqa: E402
from test_v2_proof import Team, png, _prove   # noqa: E402

hub = EventHub(projects.history_file)
eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
httpd, url = serve(App(engine=eng, hub=hub))
t = Team(eng, hub)
t.name_it()
png(t.folder / "inputs" / "photo.png", (60, 120, 200))
png(t.folder / "experiments" / "out.png", (60, 120, 200), (200, 80))
t.read("experiments/out.png")
asyncio.run_coroutine_threadsafe(t.s.tool_handlers["show_hard_part_result"]({
    "outcome": "partly", "what_was_run": "The model on one real photo", "result": "The left side is good, the right side repeats",
    "evidence": ["experiments/out.png"], "inputs": ["inputs/photo.png"], "measures": ["40 s", "5.1 GB graphics memory"],
    "alternatives": [{"option": "An online service", "cost": "2 cents a photo", "privacy": "your photos leave this PC"}]}), eng.loop)
fails, errs, sent = [], [], []
eng.send_message = lambda slug, text, hidden=False: sent.append(text)


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)


def fits(page, sel):
    return page.evaluate("s => { const e = document.querySelector(s); return e.scrollWidth <= e.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth + 1; }", sel)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1440, "height": 950})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_function("typeof S === 'object' && S", timeout=8000)
        page.locator("#plist li", has_text="Photos").click()
        card = page.locator("#msgs .hardpart")
        expect(card).to_have_count(1, timeout=8000)
        page.wait_for_timeout(800)   # the first re-read of the project redraws the chat
        text = card.inner_text()
        check("says honestly that it partly works", "it partly works" in text and "the right side repeats" in text, text)
        check("shows what went in and what came out", card.locator("img").count() == 2 and page.evaluate(
            "() => [...document.querySelectorAll('.hardpart img')].every(i => i.complete && i.naturalWidth > 0)"))
        check("alternatives with cost and privacy", "2 cents a photo" in text and "your photos leave this PC" in text)
        check("three decisions", card.locator("[data-d]").all_inner_texts() == ["Go on anyway", "Change the goal", "Stop the project"])
        card.scroll_into_view_if_needed(); page.screenshot(path=OUT / "v2-hard-part-card.png")
        page.set_viewport_size({"width": 480, "height": 800}); page.wait_for_timeout(400)
        check("card fits a narrow window", fits(page, ".hardpart")); page.screenshot(path=OUT / "v2-hard-part-narrow.png")
        page.set_viewport_size({"width": 1440, "height": 950})
        card.locator("[data-note]").fill("Good enough to start"); card.locator("[data-d=go]").click()
        expect(card).to_contain_text("Good enough to start", timeout=8000)
        for _ in range(100):
            if proof.hard_part(t.slug).get("status") == "overruled": break
            time.sleep(0.05)
        check("the decision reached the team", proof.hard_part(t.slug)["status"] == "overruled")
        t.building(); _prove(t); proof.park(t.slug, "Dark mode")
        page.reload(); page.wait_for_function("typeof S === 'object' && S", timeout=8000)
        page.locator("#plist li", has_text="Photos").click()
        page.click(".tab[data-t=req]")
        row = page.locator(".reqrow[data-r=REQ-1]")
        expect(row).to_contain_text("proven for real", timeout=8000)
        check("REQ-2 is not proven", "not proven" in page.locator(".reqrow[data-r=REQ-2]").inner_text())
        pane = page.locator("#pane").inner_text()
        check("the hard part and the parked idea are listed", "not proven, you went on anyway" in pane and "1 idea(s) parked" in pane, pane[:500])
        row.locator("summary").first.click()
        expect(row.locator("img")).to_be_visible(timeout=4000)
        check("proof fits the side panel", fits(page, "#proofTable")); page.screenshot(path=OUT / "v2-requirement-proof.png")
        row.locator("[data-v=no]").click()
        check("a no asks for the reason first", not sent)
        row.locator("[data-note]").fill("The edge is blurry"); row.locator("[data-v=no]").click()
        expect(row).to_contain_text("you said the result is not good enough", timeout=8000)
        check("the no goes to Fred", bool(sent) and "The edge is blurry" in sent[0])
        b.close()
finally:
    httpd.shutdown(); eng.shutdown()
check("no JavaScript errors", not errs, errs[:3])
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL PROOF UI CHECKS PASSED")
