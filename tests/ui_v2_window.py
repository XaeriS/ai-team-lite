"""Browser check of 2.0 iteration 4: one status everywhere, running step, proof and Fred's share in the pipeline, and
Mermaid diagrams, at full, half and quarter of a 1920 x 1080 screen."""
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
from app import diagrams, engine as engine_mod, iterations, projects   # noqa: E402
from app.events import EventHub   # noqa: E402
from app.server import App, serve   # noqa: E402
from fakeclaude import FakeClient   # noqa: E402
from test_v2_proof import Team, _prove   # noqa: E402

FLOW = """flowchart TD
  P["Photo on this PC"] -->|"is opened by"| A["Photo window"]
  A -->|"asks"| M["Picture model"]
  M -->|"uses"| G["Graphics card"]
  M -->|"gives back"| W["Wider photo"]
  W -->|"is saved in"| F[("Results folder")]
  A --> S["Settings"]"""
SCREENS = {"full": (1920, 1040), "half": (960, 1040), "quarter": (960, 520)}
hub = EventHub(projects.history_file)
eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
httpd, url = serve(App(engine=eng, hub=hub))
t = Team(eng, hub)
t.building(); _prove(t)
diagrams.record(t.slug, "How Photos works", "architecture", FLOW.replace("Wider photo", "New photo"), "What are the main parts?")
hub.publish(t.slug, {"type": "diagram", **diagrams.record(t.slug, "How Photos works", "architecture", FLOW, "What are the main parts?")})
its = iterations.load(t.slug); its[0].update(status="done", commit="abc1234", lead_share=0.42); iterations._save(t.slug, its)
fails, errs = [], []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond: fails.append(name)


def states(page):
    """The status in the sidebar, the header and the Team tab (read as shown, also when a panel is folded away)."""
    return page.evaluate("""() => [document.querySelector('#plist .sel .state'), document.getElementById('stateP'),
        document.querySelector('#pane .state')].map(e => e ? e.textContent : null)""")


def refresh(page):
    page.evaluate("loadState().then(pollTeam)"); page.wait_for_timeout(500)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1920, "height": 1040})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url); page.wait_for_function("typeof S === 'object' && S", timeout=8000)
        page.locator("#plist li", has_text="Photos").click(); page.wait_for_timeout(800)
        page.click(".tab[data-t=team]")

        # the same words in three places, in every situation
        def situation(name, want):
            refresh(page)
            got = states(page)
            check(f"{name}: sidebar, header and Team tab say '{want}'", got == [want] * 3, got)
        situation("nothing running", "Idle")
        t.s.busy = True; t.s.set_role("Developer", status="working", task="Building the photo window")
        t.s.open_tools["x"] = {"who": "Developer", "line": "Install the picture model", "t": time.time() - 75}
        situation("the Developer works", "Developing")
        page.wait_for_timeout(1100)
        step = page.locator("#longStep").inner_text()
        check("says what is running and for how long", "Developer: Install the picture model" in step and "1:" in step, step)
        for size, (w, h) in SCREENS.items():
            page.set_viewport_size({"width": w, "height": h}); page.wait_for_timeout(350)
            wide = page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            seen = page.locator("#stateP").is_visible() and page.locator("#plist .sel .state").is_visible()
            check(f"{size} screen: nothing sticks out, status in view", wide and seen and states(page) == ["Developing"] * 3, (wide, seen))
            page.screenshot(path=OUT / f"v2-window-{size}.png")
        page.set_viewport_size({"width": 1920, "height": 1040})
        t.s.open_tools.clear(); t.s.set_role("Developer", status="idle"); t.s.busy = False
        fut = asyncio.run_coroutine_threadsafe(t.s.ask_user("choice", {"title": "Which size?", "options": ["Big", "Small"]}), eng.loop)
        page.wait_for_timeout(300)
        situation("a question is open", "Needs you")
        check("Fred is the one with the question", "has a question" in page.locator("#pane .trow", has_text="Fred").first.inner_text())
        for item in eng.pending_for(t.slug): eng.respond(item, {"value": "Big"})
        fut.result(10)
        projects.update(t.slug, paused=True); situation("paused", "Paused"); projects.update(t.slug, paused=False)

        # diagrams: drawn in the tab, big on request, with what changed
        refresh(page); page.click(".tab[data-t=diagrams]")
        frame = page.frame_locator("#dgFrame")
        expect(frame.locator("svg").first).to_be_visible(timeout=15000)
        check("the overview is drawn in the Diagrams tab", "Picture model" in frame.locator("#d").inner_text())
        pane = page.locator("#pane").inner_text()
        check("says what changed, older version folded", "New: Wider photo" in pane and "Gone: New photo" in pane and "Earlier versions (1)" in pane, pane)
        page.screenshot(path=OUT / "v2-diagrams-tab.png")
        page.locator("#pane [data-open]").first.click()
        big = page.frame_locator("#graphFrame")
        expect(big.locator("svg").first).to_be_visible(timeout=15000); page.wait_for_timeout(300)
        box = big.locator("svg").first.bounding_box()
        check("big view fits the window", box and box["width"] <= 1860 and box["height"] <= 960, box)
        page.screenshot(path=OUT / "v2-diagram-big.png"); page.locator("#graphDlg button[type=submit]").click()
        reach = page.frames[-1].evaluate("() => { try { return String(parent.TOKEN) } catch (e) { return 'blocked' } }")
        check("the diagram cannot reach the app", reach == "blocked", reach)
        check("the frame is not redrawn when nothing changed", page.evaluate("""async () => { const f = document.getElementById('dgFrame');
            await renderDiagrams(); return f === document.getElementById('dgFrame'); }"""))

        # pipeline and plan: proof and Fred's share
        page.click("#workBtn"); page.wait_for_timeout(600)
        pipe = page.locator("#pipeBody").inner_text()
        check("pipeline shows the proof", "1 of 2 proven for real" in pipe, pipe)
        check("pipeline shows Fred's share when it is high", "Fred wrote 42% (target: under 30%)" in pipe, pipe)
        page.screenshot(path=OUT / "v2-pipeline.png")
        b.close()
finally:
    httpd.shutdown(); eng.shutdown()
check("no JavaScript errors", not errs, errs[:3])
if fails:
    print("FAILED:", ", ".join(fails)); sys.exit(1)
print("ALL WINDOW CHECKS PASSED")
