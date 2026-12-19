"""The engine reports one token total per turn, workers included; each role gets its own share (2.0, iteration 2).
Before, the whole turn was booked to the lead, so the Usage window showed Fred doing nearly everything."""
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from app import engine as engine_mod, projects, usage
from app.events import EventHub
from fakeclaude import FakeClient

OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-5-5"


def _msg(mid, model, blocks, tokens_in, parent=None):
    return AssistantMessage(content=blocks, model=model, message_id=mid, parent_tool_use_id=parent,
                            usage={"input_tokens": tokens_in, "output_tokens": 1})


def test_a_turn_is_shared_among_the_roles_that_did_the_work(isolated):
    slug = projects.create("Shares")["slug"]
    eng = engine_mod.Engine(EventHub(projects.history_file), client_factory=lambda o: FakeClient(o, None))
    s = eng.session(slug)
    s.handle(_msg("m1", OPUS, [ToolUseBlock("a1", "Agent", {"subagent_type": "developer"})], 100))
    s.handle(_msg("m2", OPUS, [TextBlock("x" * 900)], 300, parent="a1"))
    s.handle(_msg("m3", OPUS, [ToolUseBlock("a2", "Agent", {"subagent_type": "tester"})], 100))
    s.handle(_msg("m4", SONNET, [TextBlock("y" * 50)], 10, parent="a2"))
    s.handle(ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                           session_id="s", total_cost_usd=0.1, model_usage={
                               OPUS: {"inputTokens": 1001, "outputTokens": 500}, SONNET: {"inputTokens": 20, "outputTokens": 70}}))
    rows = [r for r in usage.project_rows(slug) if r.get("src") == "result"]
    eng.shutdown()
    by = {(r["who"], r["model"]): r for r in rows}
    assert set(by) == {("Fred", OPUS), ("Developer", OPUS), ("Tester", SONNET)}
    assert by["Developer", OPUS]["out"] > 400 and by["Tester", SONNET]["out"] == 70
    assert by["Developer", OPUS]["in"] in (600, 601)                      # 300 of the 500 input tokens
    assert sum(r["in"] for r in rows) == 1021 and sum(r["out"] for r in rows) == 570   # the engine's totals, exactly
    assert not s.unreported and not s.written


def test_without_any_message_the_turn_is_the_leads():
    figures = {"in": 5, "out": 7, "cache_read": 0, "cache_write": 1}
    assert usage.split_by_role({OPUS: figures}, [], {}, "Mat") == {"Mat": {OPUS: figures}}
