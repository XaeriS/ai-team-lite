"""CR-7 step A (change of REQ-14): measure tokens properly, compact earlier, slim worker briefs.

Interface the tests expect:
  A1  session_messages: a ResultMessage with model_usage ({model: {inputTokens, outputTokens, cacheReadInputTokens,
      cacheCreationInputTokens, ...}}) records ONE usage row for the run: who = the lead's name (sess.persona),
      project, phase and stage as for other rows, in/out/cache_read/cache_write = sums over all models, src="result".
      The per-message output figures of that run are not recorded again (sum of 'out' over the log == the result's).
      usage.cache_read(row) -> int, or None when the row has no 'cache_read' field ("not recorded", never 0).
      usage.tokens(row) and usage.est_cost(row) keep working for rows without the new fields (same totals as before).
      analytics.usage_overview: totals and every by_agent / by_project / by_phase row get
        "cache_read" (sum of the rows that have it, None when none has) and
        "output_share" (sum of out / sum of tokens as usage.tokens counts them, 0..1, None when no row has 'out').
  A2  settings default "compact_earlier" True; auth.cli_env adds CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000" only when on.
  A3  prompts.DEVELOPER / TESTER stop saying "Read ... first"; PROJECT (Fred) says to quote what applies in each brief.
"""
import json
from datetime import datetime

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock

from app import analytics, auth, engine as engine_mod, paths, projects, prompts, settings, usage
from app.events import EventHub
from fakeclaude import FakeClient

NOW = datetime(2026, 6, 15, 12, 30, 30).timestamp()
SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-4-5"


def row(project, who, t, tok_in, tok_out=0, stage="build", **extra):
    r = {"t": t, "day": datetime.fromtimestamp(t).date().isoformat(), "project": project, "who": who,
         "model": SONNET, "in": tok_in, "out": tok_out, "cost": 0, "phase": "execute", "stage": stage}
    r.update(extra)
    return r


def write_log(rows):
    d = paths.data_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (d / "time-log.jsonl").write_text("", encoding="utf-8")


def ov(scope="all"):
    return analytics.usage_overview(scope, "all", now=NOW)


def agent(r, name):
    return next(x for x in r["by_agent"] if x["name"] == name)


# ------------------------------------------------------------------ A1: one row per run from the final result
def _session():
    slug = projects.create("Measured")["slug"]
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    return slug, eng.session(slug), eng


def _result(**kw):
    mu = {SONNET: {"inputTokens": 1000, "outputTokens": 400, "cacheReadInputTokens": 50_000,
                   "cacheCreationInputTokens": 3000, "webSearchRequests": 0, "costUSD": 0.1,
                   "contextWindow": 200000, "maxOutputTokens": 64000},
          HAIKU: {"inputTokens": 200, "outputTokens": 100, "cacheReadInputTokens": 7000,
                  "cacheCreationInputTokens": 500, "webSearchRequests": 0, "costUSD": 0.01,
                  "contextWindow": 200000, "maxOutputTokens": 64000}}
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=2,
                         session_id="s1", total_cost_usd=0.11, model_usage=mu, **kw)


def test_result_message_records_one_row_with_all_models(isolated):
    slug, sess, eng = _session()
    sess.handle(_result())
    rows = [r for r in usage.all_rows() if r.get("src") == "result"]
    assert len(rows) == 2, usage.all_rows()   # one row per model (delta approach)
    r = {k: sum(x[k] for x in rows) for k in ("out", "in", "cache_read", "cache_write")}
    assert (r["out"], r["in"], r["cache_read"], r["cache_write"]) == (500, 1200, 57_000, 3500)
    r = rows[0]
    assert r["project"] == slug and r["who"] == sess.persona
    assert "phase" in r and "stage" in r and r.get("t") and r.get("day")
    eng.shutdown()


def test_per_message_output_is_not_added_again(isolated):
    slug, sess, eng = _session()
    msg = AssistantMessage(content=[TextBlock(text="hello")], model=SONNET, message_id="m1",
                           usage={"input_tokens": 10, "output_tokens": 77, "cache_read_input_tokens": 5,
                                  "cache_creation_input_tokens": 1})
    sess.handle(msg)
    sess.handle(_result())
    rows = usage.all_rows()
    assert sum(r.get("out", 0) for r in rows) == 500, rows       # not 577
    assert [r.get("src") for r in rows if usage.tokens(r)] == ["result", "result"], rows
    eng.shutdown()


def test_result_without_model_usage_adds_no_token_row(isolated):
    slug, sess, eng = _session()
    sess.handle(ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                              session_id="s", total_cost_usd=0.05))
    assert not [r for r in usage.all_rows() if r.get("src") == "result"]
    eng.shutdown()


# ------------------------------------------------------------------ A1: old rows
def test_old_rows_without_new_fields_still_load_and_count(isolated):
    old = {"t": NOW - 5, "day": "2026-06-15", "project": "p", "who": "Developer", "model": SONNET,
           "in": 1000, "out": 200, "cost": 0}
    write_log([old])
    rows = usage.all_rows()
    assert len(rows) == 1
    assert usage.tokens(rows[0]) == 1200
    assert usage.est_cost(rows[0]) > 0
    assert usage.cache_read(rows[0]) is None
    assert usage.cache_read({**old, "cache_read": 0}) == 0
    assert usage.cache_read({**old, "cache_read": 900}) == 900


def test_overview_old_rows_say_not_recorded_and_totals_unchanged(isolated):
    write_log([row("p", "Developer", NOW - 10, 1_000_000, 100_000)])
    r = ov()
    assert r["totals"]["tokens"] == 1_100_000
    assert r["totals"]["cache_read"] is None
    assert agent(r, "Developer")["cache_read"] is None
    assert agent(r, "Developer")["tokens"] == 1_100_000
    assert r["totals"]["output_share"] == pytest.approx(100_000 / 1_100_000, abs=0.01)


def test_overview_mixed_log_sums_known_fields(isolated):
    write_log([row("a", "Developer", NOW - 10, 1000, 100),                                       # old
               row("a", "Developer", NOW - 9, 2000, 300, cache_read=40_000, cache_write=500, src="result"),
               row("b", "Tester", NOW - 8, 500, 500, cache_read=10_000, cache_write=0, src="result"),
               row("b", "Reviewer", NOW - 7, 400, 100)])                                         # old
    r = ov()
    assert r["totals"]["tokens"] == 1100 + 2800 + 1000 + 500
    assert r["totals"]["cache_read"] == 50_000
    assert r["totals"]["output_share"] == pytest.approx(1000 / 5400, abs=0.01)
    assert agent(r, "Developer")["cache_read"] == 40_000
    assert agent(r, "Tester")["cache_read"] == 10_000
    assert agent(r, "Reviewer")["cache_read"] is None
    by_p = {x["slug"]: x for x in r["by_project"]}
    assert by_p["a"]["cache_read"] == 40_000 and by_p["b"]["cache_read"] == 10_000
    for key in ("by_agent", "by_project", "by_phase"):
        for x in r[key]:
            assert "cache_read" in x and "output_share" in x, (key, x)
    assert agent(r, "Tester")["output_share"] == pytest.approx(500 / 1000, abs=0.01)


def test_overview_new_figures_present_for_one_project_scope(isolated):
    write_log([row("a", "Developer", NOW - 10, 1000, 100, cache_read=7)])
    r = ov("a")
    assert r["totals"]["cache_read"] == 7 and "output_share" in r["totals"]
    assert all("cache_read" in x and "output_share" in x for x in r["by_agent"] + r["by_phase"])


def test_overview_without_records_has_none_figures(isolated):
    write_log([])
    r = ov()
    assert r["totals"]["cache_read"] is None and r["totals"]["output_share"] is None


# ------------------------------------------------------------------ A2: compact earlier
def test_compact_earlier_default_on():
    assert settings.load()["compact_earlier"] is True
    assert settings.DEFAULTS["compact_earlier"] is True


@pytest.mark.parametrize("mode", ["subscription", "api"])
def test_cli_env_has_compact_window_when_on(mode):
    settings.save({"compact_earlier": True})
    assert auth.cli_env(mode)["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] == "200000"


@pytest.mark.parametrize("mode", ["subscription", "api"])
def test_cli_env_has_no_compact_window_when_off(mode):
    settings.save({"compact_earlier": False})
    assert "CLAUDE_CODE_AUTO_COMPACT_WINDOW" not in auth.cli_env(mode)


# ------------------------------------------------------------------ A3: slim briefs
@pytest.mark.parametrize("name", ["DEVELOPER", "TESTER"])
def test_worker_prompts_do_not_tell_to_read_whole_documents(name):
    text = " ".join(getattr(prompts, name).split())
    assert "REQUIREMENTS.md, ARCHITECTURE.md and PLAN.md in the project folder first" not in text
    assert "Read REQUIREMENTS.md and PLAN.md." not in text
    low = text.lower()
    assert "brief quotes" in low
    assert "only when the brief points" in low


def test_fred_quotes_applicable_text_in_every_worker_brief():
    low = " ".join(prompts.PROJECT.split()).lower()
    assert "quote" in low
    i = low.index("quote")
    window = low[max(0, i - 250): i + 450]
    assert "requirement" in window and "decision" in window and "file" in window
    assert "every" in window and "brief" in window


# ------------------------------------------------------------------ cumulative figures: only the increment
def _cum(n, cost):
    mu = {SONNET: {"inputTokens": 100 * n, "outputTokens": 50 * n, "cacheReadInputTokens": 1000 * n,
                   "cacheCreationInputTokens": 10 * n}}
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                         session_id="s", total_cost_usd=cost, model_usage=mu)


def _res_rows():
    return [r for r in usage.all_rows() if r.get("src") == "result"]


def test_second_cumulative_result_records_only_the_increment(isolated):
    slug, sess, eng = _session()
    sess.handle(_cum(1, 0.10))
    sess.handle(_cum(3, 0.30))
    a, b = _res_rows()
    assert (a["in"], a["out"], a["cache_read"], a["cache_write"]) == (100, 50, 1000, 10)
    assert (b["in"], b["out"], b["cache_read"], b["cache_write"]) == (200, 100, 2000, 20)
    assert projects.load(slug)["cost_usd"] == pytest.approx(0.30, abs=1e-4)
    eng.shutdown()


def test_figure_going_down_counts_in_full(isolated):
    slug, sess, eng = _session()
    sess.handle(_cum(5, 0.50))
    sess.handle(_cum(1, 0.10))
    assert _res_rows()[1]["in"] == 100
    assert projects.load(slug)["cost_usd"] == pytest.approx(0.60, abs=1e-4)
    eng.shutdown()


def test_a_resumed_conversation_is_not_counted_again(isolated):
    """Iteration 9, live: 45 dollars' worth showed as 159 after three restarts; the engine's totals go on after a resume."""
    import asyncio
    slug, sess, eng = _session()
    sess.handle(_cum(2, 0.2))
    asyncio.run(sess._drop_client())
    sess.handle(_cum(3, 0.3))
    assert [r["in"] for r in _res_rows()] == [200, 100]
    assert projects.load(slug)["cost_usd"] == pytest.approx(0.30, abs=1e-4)
    asyncio.run(sess._drop_client())
    other = _cum(4, 0.4)
    other.session_id = "another conversation"
    sess.handle(other)                                   # a fresh conversation starts from 0
    assert [r["in"] for r in _res_rows()] == [200, 100, 400]
    assert projects.load(slug)["cost_usd"] == pytest.approx(0.70, abs=1e-4)
    eng.shutdown()


def test_one_row_per_model_with_own_model(isolated):
    slug, sess, eng = _session()
    sess.handle(_result())
    assert sorted(r["model"] for r in _res_rows()) == sorted([SONNET, HAIKU])
    eng.shutdown()


def test_failed_run_rows_are_partial_and_not_in_output_share(isolated):
    slug, sess, eng = _session()
    sess.handle(AssistantMessage(content=[TextBlock(text="x")], model=SONNET, message_id="m9",
                                 usage={"input_tokens": 10, "output_tokens": 77}))
    sess.flush_usage()
    rows = [r for r in usage.all_rows() if usage.tokens(r)]
    assert [r.get("src") for r in rows] == ["partial"]
    r = analytics.usage_overview("all", "all", now=datetime.now().timestamp())
    assert r["totals"]["output_share"] is None
    eng.shutdown()


def test_compaction_setting_text_mentions_next_start():
    html = (paths.APP_DIR / "ui" / "index.html").read_text(encoding="utf-8") if hasattr(paths, "APP_DIR") else \
        open("app/ui/index.html", encoding="utf-8").read()
    assert "takes effect the next time a project's team starts" in html
