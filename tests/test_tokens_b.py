"""CR-7 step B (change of REQ-14): per-worker limits.

Interface the tests expect (all in Session.build_options(), app/session.py, and auth.cli_env):
  opts.agents[name] is an AgentDefinition with
    effort   == "low" for scout and diagrammer; "high" for the developer; None for tester, reviewer, challenger (V2-1)
    tools    == an explicit list of tool names for every worker (never None); never contains "Agent" or "Task"
               (no worker spawns helpers today: the prompts only let Fred use the Agent tool)
    maxTurns == None for the builder, tester, reviewer and challenger (V2-1: no turn cap); 30 for scout, diagrammer
  auth.cli_env(mode) contains CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="1" and CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS="1"
  in both auth modes; opts.env carries them too.
Developer and Tester lists are checked as "must contain what they use today" (not exact equality), so the Developer
may choose extra harmless tools; the forbidden ones are Agent / Task.
"""
import pytest

from app import auth, projects, skills as skills_mod, tooling
from app import engine as engine_mod
from app.events import EventHub
from fakeclaude import FakeClient

LOW = ("scout", "diagrammer")
FILES = {"Read", "Glob", "Grep", "Write", "Edit"}
SHELL = {"Bash", "PowerShell"}
NEEDS = {   # what each worker uses today (prompts + the old tool lists in app/session.py)
    "developer": FILES | SHELL | {"mcp__aiteam__run_tests", "mcp__aiteam__complete_task"},
    "tester": FILES | SHELL | {"mcp__aiteam__run_tests", "mcp__aiteam__record_test_result",
                               "mcp__aiteam__take_screenshot"},
    "reviewer": {"Read", "Glob", "Grep", "Write", "Bash", "PowerShell", "mcp__aiteam__run_tests"},
    "challenger": {"Read", "Glob", "Grep"},
    "scout": {"Read", "Glob", "Grep", "Write", "WebSearch", "WebFetch"},
    "diagrammer": {"Read", "Glob", "Grep", "Write", "Bash", "PowerShell", "mcp__aiteam__record_diagram"},
}


@pytest.fixture
def agents(isolated, monkeypatch):
    monkeypatch.setattr(tooling, "archify_ready", lambda: True)
    monkeypatch.setattr(tooling, "archify_cmd", lambda: "archify")
    monkeypatch.setattr(tooling, "archify_dir", lambda: isolated)
    real = skills_mod.enabled
    monkeypatch.setattr(skills_mod, "enabled", lambda: {**real(), "archify": True})
    slug = projects.create("Limits")["slug"]
    eng = engine_mod.Engine(EventHub(projects.history_file), client_factory=lambda o: FakeClient(o, None))
    opts = eng.session(slug).build_options()
    yield opts
    eng.shutdown()


def test_all_six_workers_exist(agents):
    assert set(agents.agents) == set(NEEDS)


@pytest.mark.parametrize("name", LOW)
def test_light_workers_use_low_effort(agents, name):
    assert agents.agents[name].effort == "low"


@pytest.mark.parametrize("name", ("tester", "reviewer", "challenger"))
def test_tester_reviewer_challenger_have_no_effort_override(agents, name):
    assert agents.agents[name].effort is None


def test_the_builder_thinks_hard(agents):   # V2-1
    assert agents.agents["developer"].effort == "high" and agents.agents["developer"].model == "opus"


@pytest.mark.parametrize("name", sorted(NEEDS))
def test_every_worker_has_an_explicit_tool_list(agents, name):
    tools = agents.agents[name].tools
    assert isinstance(tools, list) and tools, f"{name} has no explicit tools list: {tools!r}"
    missing = NEEDS[name] - set(tools)
    assert not missing, f"{name} would lose tools it uses today: {sorted(missing)}"


@pytest.mark.parametrize("name", ("reviewer", "challenger", "scout"))
def test_read_only_workers_do_not_get_edit_tools(agents, name):
    assert not ({"Edit", "MultiEdit", "NotebookEdit"} & set(agents.agents[name].tools or ["Edit"]))


def test_challenger_stays_read_only(agents):
    assert set(agents.agents["challenger"].tools or ["Write"]) <= {"Read", "Glob", "Grep"}


@pytest.mark.parametrize("name", sorted(NEEDS))
def test_no_worker_can_start_helpers(agents, name):
    tools = agents.agents[name].tools
    assert tools is not None and not ({"Agent", "Task"} & set(tools))


@pytest.mark.parametrize("name,turns", [("developer", None), ("tester", None), ("reviewer", None), ("challenger", None),
                                        ("scout", 30), ("diagrammer", 30)])
def test_max_turns_per_worker(agents, name, turns):
    assert agents.agents[name].maxTurns == turns


@pytest.mark.parametrize("mode", ("api_key", "subscription"))
def test_engine_env_limits_helper_depth_and_drops_builtin_helpers(isolated, mode):
    env = auth.cli_env(mode)
    assert env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] == "1"
    assert env["CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS"] == "1"


def test_engine_env_is_passed_to_the_engine(agents):
    assert agents.env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] == "1"
    assert agents.env["CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS"] == "1"


def test_step_a_environment_still_there(isolated):
    assert auth.cli_env("api_key")["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] == "200000"


def test_max_turns_result_shows_a_plain_message(isolated):
    from claude_agent_sdk import ResultMessage
    slug = projects.create("Turns")["slug"]
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    eng.session(slug).handle(ResultMessage(subtype="error_max_turns", duration_ms=1, duration_api_ms=1, is_error=True,
                                           num_turns=60, session_id="s", result=None))
    texts = [e["text"] for e in hub.history(slug) if e["type"] == "error"]
    eng.shutdown()
    assert len(texts) == 1 and "stopped after 60 steps without finishing" in texts[0]
    assert "Fred will split the task" in texts[0] and "error_max_turns" not in texts[0]
