"""REQ-4 (Prior-art check): the Scout's findings become a card and reports/PRIOR_ART.md with links. (The web search
itself is done by the live Scout and cannot be proven offline; the recording and the on-switch can.)"""
import asyncio

from app import engine as engine_mod, projects, prompts, settings, tools
from app.events import EventHub
from fakeclaude import FakeClient


def test_req4_findings_make_a_card_and_a_prior_art_file_with_links(isolated):
    p = projects.create("Req4")
    slug = p["slug"]
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    _, chosen = tools.build_server(eng.session(slug))
    handler = {t.name: t.handler for t in chosen}["record_prior_art"]
    items = [{"name": "ToolA", "url": "https://example.com/a", "what": "does it", "closeness": "similar",
              "cost_licence": "free", "reuse": "yes"},
             {"name": "Bad", "url": "javascript:alert(1)", "what": "x", "closeness": "different"}]
    asyncio.run_coroutine_threadsafe(handler({"items": items, "recommendation": "Reuse ToolA"}), eng.loop).result(5)
    md = (projects.project_dir(slug) / "reports" / "PRIOR_ART.md").read_text(encoding="utf-8")
    assert "[ToolA](https://example.com/a)" in md and "Reuse ToolA" in md
    assert "javascript:" not in md, "only web links are kept"
    card = [e for e in hub.history(slug) if e["type"] == "prior_art"][-1]
    assert len(card["items"]) == 2 and card["recommendation"] == "Reuse ToolA"
    assert projects.load(slug)["prior_art_done"] is True
    eng.shutdown()


def test_req4_when_the_option_is_on_mat_is_not_called_before_the_check(isolated):
    settings.save({"prior_art": True})
    slug = projects.create("Req4gate")["slug"]
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    _, chosen = tools.build_server(eng.session(slug))
    handler = {t.name: t.handler for t in chosen}["handoff_to_architect"]
    out = asyncio.run_coroutine_threadsafe(handler({"summary": "x"}), eng.loop).result(5)
    assert "Prior-art check first" in out["content"][0]["text"]
    assert "record_prior_art" in prompts.PROJECT
    eng.shutdown()
