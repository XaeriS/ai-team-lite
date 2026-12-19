"""V2 iteration 4: Mermaid diagrams, one status everywhere, what is still running, and the lead's share."""
import http.client
import json
import time

import pytest
from claude_agent_sdk import AssistantMessage, TextBlock

from app import analytics, diagrams, iterations, projects, settings, usage, winhelpers
import test_server
import test_v2_proof

srv, team = test_server.srv, test_v2_proof.team
FLOW = 'flowchart TD\n  A["Import screen"] -->|"reads"| B[("Accounts file")]\n  B --> C["Report maker"]'
needs_browser = pytest.mark.skipif(not winhelpers.find_headless_browser(), reason="no Edge or Chrome here")


@pytest.fixture
def no_browser(monkeypatch):
    monkeypatch.setattr(winhelpers, "find_headless_browser", lambda: None)


# ---- V2-11: diagrams
def test_a_diagram_is_saved_with_the_project_and_says_what_changed(isolated, no_browser):
    slug = projects.create("Bank")["slug"]
    a = diagrams.record(slug, "How it works", "architecture", "```mermaid\n" + FLOW + "\n```", "Main parts?")
    b = diagrams.record(slug, "How it works", "architecture", FLOW.replace("Report maker", "PDF maker"))
    assert a["source"] == "docs/diagrams/architecture-v1.mmd" and b["source"].endswith("-v2.mmd") and a["kind"] == "flow"
    assert (projects.project_dir(slug) / a["source"]).read_text(encoding="utf-8").startswith("flowchart TD")
    assert not a["added"] and b["added"] == ["PDF maker"] and b["removed"] == ["Report maker"]


@pytest.mark.parametrize("bad", ["", "pie title x", "%%{init: {}}%%\nflowchart TD\nA-->B", FLOW + "\n  click A href \"https://x\"",
                                 FLOW + "\n  D[\"<img src=x onerror=alert(1)>\"]", FLOW + "\n  D[\"<script>x</script>\"]",
                                 "flowchart TD\n" + "A-->B\n" * 3000])
def test_settings_links_html_and_other_texts_are_refused(isolated, no_browser, bad):
    slug = projects.create("Bank")["slug"]
    with pytest.raises(ValueError):
        diagrams.record(slug, "x", "architecture", bad)
    assert not diagrams.items(slug)


@needs_browser
def test_the_app_draws_it_first_and_returns_the_error(isolated):
    assert diagrams.draws(FLOW) == (True, "")
    ok, error = diagrams.draws("flowchart TD\n  A[\"Import\" --> B")
    assert ok is False and "error" in error.lower()
    with pytest.raises(ValueError, match="could not draw it"):
        diagrams.record(projects.create("Bank")["slug"], "x", "architecture", "flowchart TD\n  A[\"Import\" --> B")


def test_the_page_can_reach_nothing(srv, isolated, no_browser):
    slug = projects.create("Bank")["slug"]
    e = diagrams.record(slug, "x", "architecture", FLOW.replace("Report maker", "</tag> & co"))
    c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
    c.request("GET", f"/diagram/{slug}/{e['id']}", headers={"Host": "127.0.0.1", "X-Token": srv.app.token})
    r = c.getresponse()
    body, policy = r.read().decode("utf-8"), r.getheader("Content-Security-Policy")
    assert r.status == 200 and "sandbox allow-scripts;" in policy and "default-src 'none'" in policy
    assert "allow-same-origin" not in policy and "'unsafe-inline'" not in policy.split("script-src")[1].split(";")[0]
    nonce = policy.split("'nonce-")[1].split("'")[0]
    assert body.count(f'nonce="{nonce}"') == 2 and "</tag>" not in body and srv.app.token not in body


def test_the_diagrammer_is_read_only_and_can_be_switched_off(isolated):
    from app import tools
    assert "diagrammer" in tools.diagram_hint("architecture")
    settings.save({"skills": {"diagrams": False}})
    assert tools.diagram_hint("architecture") == "" and not tools.diagrams_on()


# ---- one status, and what is still running
def test_the_lead_has_a_question_when_the_project_needs_you(team):
    import asyncio
    asyncio.run_coroutine_threadsafe(team.s.tool_handlers["name_hard_part"]({"what": "w", "why": "y", "check": "c", "requirements": ["REQ-1"]}),
                                     team.eng.loop)
    end = time.time() + 5
    while not team.eng.pending_for(team.slug) and time.time() < end:
        time.sleep(0.02)
    assert team.eng.project_state(team.slug) == "needs you"
    assert next(r for r in team.s.team_snapshot() if r["name"] == "Fred")["status"] == "question"


def test_a_command_that_takes_long_is_shown(team):
    team.s.open_tools["a"] = {"who": "Developer", "line": "Install the packages", "t": time.time() - 5}
    assert team.eng.current_step(team.slug) is None                     # short commands do not flicker by
    team.s.open_tools["a"]["t"] = time.time() - 60
    assert team.eng.current_step(team.slug)["label"] == "Developer: Install the packages"
    assert team.eng.long_step(team.slug) is None                        # the watchdog still sees a normal command
    team.eng.begin_long_step(team.slug, "Running the tests")
    assert team.eng.current_step(team.slug)["label"] == "Running the tests"


# ---- V2-2: the lead's share
def _say(team, size, parent=None):
    team.s.handle(AssistantMessage(content=[TextBlock("x" * size)], model="claude-opus-5-5", parent_tool_use_id=parent))


def test_the_leads_share_of_an_iteration(team):
    team.building()
    assert team.s.lead_share(1) is None                                 # not followed from its start: no guess
    team.s.iter_n, team.s.iter_written = 1, {}
    team.s.agents["w1"] = "Developer"
    _say(team, 4000)
    _say(team, 6000, "w1")
    assert team.s.lead_share(1) == pytest.approx(0.4) and team.s.lead_share(2) is None
    iterations.note_share(team.slug, 1, 0.4)
    row = team.eng.pipeline_overview()["projects"][0]["iterations"][0]
    assert row["lead_share"] == 0.4 and row["proven"] == []


def test_usage_says_who_wrote_how_much(isolated):
    slug = projects.create("Bank")["slug"]
    for who, out in (("Fred", 300), ("Developer", 700)):
        usage.record_result(slug, who, {"claude-opus-5-5": {"in": 10, "out": out, "cache_read": 0, "cache_write": 0}})
    rows = {r["name"]: r for r in analytics.usage_overview(slug, "all")["by_agent"]}
    assert rows["Fred"]["wrote"] == 0.3 and rows["Developer"]["wrote"] == 0.7
    json.dumps(rows)
