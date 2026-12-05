"""CR-5 (change of REQ-14): the Usage window's data. analytics.usage_overview(scope, base, now=None) and
GET /api/usage?scope=all|<slug>&base=day|week|month|year|all.

Interface the tests expect: usage_overview returns a dict with
  scope, base, no_records (bool), plan (usage.plan(): has five_hour and seven_day),
  series: {minutes: 60 items, hours: 24 items, weeks: one item per week with records, oldest first};
          every item {"t": start (epoch seconds), "tokens": n}
  totals: {tokens, seconds_running, cost} for the chosen time base
  by_agent, by_project (scope all only, else []), by_phase: lists of
          {name, tokens, cost, seconds_running, seconds_waiting} sorted by tokens, highest first
          (by_project rows also have slug, by_phase rows also have stage)
An unknown base raises ValueError with a plain message; the route answers 400 {"error": ...}.
"""
import http.client
import json
import time
from datetime import datetime

import pytest

from app import engine as engine_mod
from app import paths, projects
from app.events import EventHub
from app.server import App, serve
from fakeclaude import FakeClient, say

DAY = 86400
NOW = datetime(2026, 6, 15, 12, 30, 30).timestamp()
SONNET = "claude-sonnet-5-5"   # $2 per million in, $10 per million out


def urow(project, who, t, tok_in, tok_out=0, stage="build"):
    return {"t": t, "day": datetime.fromtimestamp(t).date().isoformat(), "project": project, "who": who,
            "model": SONNET, "in": tok_in, "out": tok_out, "cache_read": 0, "cache_write": 0, "cost": 0,
            "phase": "execute", "stage": stage}


def trow(project, kind, who, t0, secs, stage="build"):
    return {"t0": t0, "t1": t0 + secs, "project": project, "kind": kind, "who": who, "stage": stage}


def write_logs(usage_rows, time_rows=()):
    d = paths.data_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in usage_rows), encoding="utf-8")
    (d / "time-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in time_rows), encoding="utf-8")


@pytest.fixture()
def two_projects(isolated):
    a = projects.create("Alpha")["slug"]
    b = projects.create("Beta")["slug"]
    write_logs(
        [urow(a, "Developer", NOW - 10, 1_000_000, 0, "build"),            # 2.00 USD, in the last minute
         urow(a, "Tester", NOW - 90 * 60, 300_000, 0, "test"),             # 0.60 USD, 90 minutes ago
         urow(b, "Fred", NOW - 3600 - 10, 200_000, 0, "problem"),          # 0.40 USD, about 1 hour ago
         urow(a, "Developer", NOW - 40 * DAY, 500_000, 0, "build"),        # 1.00 USD, 40 days ago
         urow(b, "Developer", NOW - 400 * DAY, 100_000, 0, "build")],      # 0.20 USD, 400 days ago
        [trow(a, "worker", "Developer", NOW - 600, 300),
         trow(a, "lead", "Fred", NOW - 500, 100, "coordination"),
         trow(a, "wait", "Fred", NOW - 300, 50, "coordination"),
         trow(b, "lead", "Fred", NOW - 3000, 20, "problem"),
         trow(a, "worker", "Developer", NOW - 40 * DAY, 1000)])
    return a, b


def ov(scope, base="all"):
    from app import analytics
    return analytics.usage_overview(scope, base, now=NOW)


# ------------------------------------------------------------------ plan limits
def test_overview_has_plan_limits(two_projects):
    r = ov("all")
    assert "five_hour" in r["plan"] and "seven_day" in r["plan"]
    assert r["scope"] == "all" and r["base"] == "all" and r["no_records"] is False


# ------------------------------------------------------------------ three series
def test_series_sizes_and_order(two_projects):
    s = ov("all")["series"]
    assert len(s["minutes"]) == 60 and len(s["hours"]) == 24
    for name in ("minutes", "hours", "weeks"):
        ts = [x["t"] for x in s[name]]
        assert ts == sorted(ts), f"{name} not in time order"


def test_series_put_tokens_in_the_right_bucket(two_projects):
    s = ov("all")["series"]
    assert s["minutes"][-1]["tokens"] == 1_000_000                  # the row 10 seconds ago
    assert sum(x["tokens"] for x in s["minutes"]) == 1_000_000      # nothing else in the last 60 minutes
    assert s["hours"][-1]["tokens"] == 1_000_000
    assert s["hours"][-2]["tokens"] == 500_000                      # 90 minutes and 61 minutes ago
    assert sum(x["tokens"] for x in s["hours"]) == 1_500_000        # the 40-day-old rows are not in 24 hours


def test_weeks_cover_all_records_oldest_first(two_projects):
    w = ov("all")["series"]["weeks"]
    assert sum(x["tokens"] for x in w) == 2_100_000
    assert w[0]["tokens"] == 100_000 and w[-1]["tokens"] >= 1_000_000   # 400 days ago ... this week


def test_series_for_one_project_only(two_projects):
    a, _ = two_projects
    w = ov(a)["series"]["weeks"]
    assert sum(x["tokens"] for x in w) == 1_800_000


# ------------------------------------------------------------------ totals per time base
@pytest.mark.parametrize("base,tokens,cost", [
    ("day", 1_500_000, 3.0),
    ("week", 1_500_000, 3.0),
    ("month", 1_500_000, 3.0),
    ("year", 2_000_000, 4.0),
    ("all", 2_100_000, 4.2),
])
def test_totals_for_each_time_base(two_projects, base, tokens, cost):
    t = ov("all", base)["totals"]
    assert t["tokens"] == tokens
    assert t["cost"] == pytest.approx(cost)


def test_totals_time_running_counts_lead_and_worker_not_waiting(two_projects):
    t = ov("all", "month")["totals"]
    assert t["seconds_running"] == pytest.approx(300 + 20)   # the lead turn overlaps the worker run: counted once
    assert ov("all", "all")["totals"]["seconds_running"] == pytest.approx(300 + 20 + 1000)


def test_unknown_base_is_refused_in_plain_words(two_projects):
    from app import analytics
    with pytest.raises(ValueError) as e:
        analytics.usage_overview("all", "fortnight", now=NOW)
    assert "fortnight" in str(e.value) and "day" in str(e.value)


# ------------------------------------------------------------------ breakdowns
def rows_by_name(rows):
    return {r["name"]: r for r in rows}


def test_by_agent_has_tokens_cost_running_and_waiting_sorted(two_projects):
    rows = ov("all", "month")["by_agent"]
    assert [r["tokens"] for r in rows] == sorted((r["tokens"] for r in rows), reverse=True)
    by = rows_by_name(rows)
    assert by["Developer"]["tokens"] == 1_000_000 and by["Developer"]["cost"] == pytest.approx(2.0)
    assert by["Developer"]["seconds_running"] == pytest.approx(300)
    assert by["Fred"]["seconds_running"] == pytest.approx(20)   # his turn inside the worker run is not counted twice
    assert by["Fred"]["seconds_waiting"] == pytest.approx(50)       # waiting is counted for the agent who asked
    assert by["Developer"]["seconds_waiting"] == 0
    assert rows[0]["name"] == "Developer"


def test_by_project_only_for_all_and_sorted(two_projects):
    a, b = two_projects
    rows = ov("all", "all")["by_project"]
    assert [r["slug"] for r in rows] == [a, b]
    assert rows[0]["tokens"] == 1_800_000 and rows[1]["tokens"] == 300_000
    assert rows[0]["cost"] == pytest.approx(3.6) and rows[0]["seconds_waiting"] == pytest.approx(50)
    assert ov(a, "all")["by_project"] == []


def test_by_phase_rows(two_projects):
    rows = ov("all", "month")["by_phase"]
    by = {r["stage"]: r for r in rows}
    assert by["build"]["tokens"] == 1_000_000 and by["build"]["seconds_running"] == pytest.approx(300)
    assert by["coordination"]["seconds_waiting"] == pytest.approx(50)
    assert [r["tokens"] for r in rows] == sorted((r["tokens"] for r in rows), reverse=True)


def test_scope_slug_keeps_only_that_project(two_projects):
    a, b = two_projects
    r = ov(b, "all")
    assert r["totals"]["tokens"] == 300_000 and r["scope"] == b
    assert [x["name"] for x in r["by_agent"]] == ["Fred", "Developer"]


def test_scope_slug_has_no_by_project_and_only_its_rows(two_projects):
    a, b = two_projects
    for slug, tokens in ((a, 1_800_000), (b, 300_000)):
        r = ov(slug, "all")
        assert r["by_project"] == [] and r["totals"]["tokens"] == tokens
        assert r["by_agent"] and r["by_phase"]
    assert sum(x["tokens"] for x in ov(b, "all")["by_phase"]) == 300_000


# ------------------------------------------------------------------ no records
def test_project_without_records_gives_empty_tables_not_an_error(isolated):
    slug = projects.create("Empty one")["slug"]
    write_logs([urow("other", "Developer", NOW - 10, 1000)])
    r = ov(slug, "all")
    assert r["no_records"] is True
    assert r["by_agent"] == [] and r["by_project"] == [] and r["by_phase"] == []
    assert r["totals"]["tokens"] == 0 and r["totals"]["cost"] == 0
    assert sum(x["tokens"] for x in r["series"]["minutes"]) == 0
    assert "five_hour" in r["plan"]


# ------------------------------------------------------------------ the route
@pytest.fixture()
def srv():
    async def hello(i, prompt, c):
        yield say("hi")
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, hello))
    app = App(engine=eng, hub=hub)
    httpd, url = serve(app)
    port = httpd.server_address[1]

    def call(path, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": "127.0.0.1"}
        if token:
            headers["X-Token"] = app.token
        conn.request("GET", path, headers=headers)
        r = conn.getresponse()
        data = r.read()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data
    yield type("S", (), {"call": call})
    eng.shutdown()
    httpd.shutdown()


def test_route_returns_the_overview(srv):
    a = projects.create("Gamma")["slug"]
    now = time.time()
    write_logs([urow(a, "Developer", now - 5, 100_000)], [trow(a, "worker", "Developer", now - 60, 30)])
    status, data = srv.call("/api/usage?scope=all&base=all")
    assert status == 200
    assert data["scope"] == "all" and data["totals"]["tokens"] == 100_000
    assert data["by_agent"][0]["name"] == "Developer" and "five_hour" in data["plan"]
    status, data = srv.call(f"/api/usage?scope={a}&base=day")
    assert status == 200 and data["scope"] == a and data["by_project"] == []


def test_route_needs_the_token(srv):
    assert srv.call("/api/usage?scope=all&base=all", token=False)[0] == 403


def test_route_refuses_unknown_base_in_plain_words(srv):
    status, data = srv.call("/api/usage?scope=all&base=fortnight")
    assert status == 400 and "fortnight" in data["error"]


def test_route_project_without_records(srv):
    slug = projects.create("Nothing yet")["slug"]
    status, data = srv.call(f"/api/usage?scope={slug}&base=all")
    assert status == 200 and data["no_records"] is True and data["by_agent"] == []


# ------------------------------------------------------------------ time running is never counted twice
def test_wait_inside_a_lead_turn_is_not_running_time(isolated):
    a = projects.create("Waiter")["slug"]
    write_logs([urow(a, "Fred", NOW - 10, 1000, 0, "coordination")],
               [trow(a, "lead", "Fred", NOW - 1000, 100, "coordination"),
                trow(a, "wait", "Fred", NOW - 970, 60, "coordination")])
    r = ov(a, "all")
    assert r["totals"]["seconds_running"] == pytest.approx(40)
    assert rows_by_name(r["by_agent"])["Fred"]["seconds_running"] == pytest.approx(40)
    assert rows_by_name(r["by_agent"])["Fred"]["seconds_waiting"] == pytest.approx(60)
    assert r["by_phase"][0]["seconds_running"] == pytest.approx(40)


def test_span_starting_before_the_window_counts_the_part_inside(isolated):
    a = projects.create("Straddle")["slug"]
    midnight = datetime(2026, 6, 15).timestamp()
    write_logs([urow(a, "Developer", NOW - 10, 1000)],
               [trow(a, "worker", "Developer", midnight - 100, 400)])     # 100 s before midnight, 300 s after
    assert ov(a, "day")["totals"]["seconds_running"] == pytest.approx(300)
    assert ov(a, "all")["totals"]["seconds_running"] == pytest.approx(400)
