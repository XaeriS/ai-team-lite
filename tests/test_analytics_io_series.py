"""CR-9 / REQ-14: the 'Output and cache reads' graph data. analytics.usage_overview(scope, base, now)["series"]["io"] is a
list of {"t": bucket start (epoch s), "out": int|None, "cache_read": int|None}, one per bucket in the window, in time order
(day: per hour since midnight; week/month: per day; year and all: per week). None (not 0) when no row of the bucket has
the figure; rows with src == 'partial' are ignored for 'out'."""
import json
from datetime import datetime

import pytest

from app import paths, projects

HOUR, DAY = 3600, 86400
NOW = datetime(2026, 6, 15, 12, 30, 30).timestamp()
MIDNIGHT = datetime(2026, 6, 15).timestamp()
SONNET = "claude-sonnet-5-5"


def row(project, t, tok_in=1000, out="absent", cache_read="absent", **extra):
    r = {"t": t, "day": datetime.fromtimestamp(t).date().isoformat(), "project": project, "who": "Developer",
         "model": SONNET, "in": tok_in, "cache_write": 0, "cost": 0, "phase": "execute", "stage": "build"}
    if out != "absent":
        r["out"] = out
    if cache_read != "absent":
        r["cache_read"] = cache_read
    r.update(extra)
    return r


def write_rows(rows):
    d = paths.data_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / "usage-log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (d / "time-log.jsonl").write_text("", encoding="utf-8")


def io(scope="all", base="all"):
    from app import analytics
    return analytics.usage_overview(scope, base, now=NOW)["series"]["io"]


def at(points, t):
    """The bucket that contains time t."""
    hit = [p for p in points if p["t"] <= t < p["t"] + (points[1]["t"] - points[0]["t"])]
    assert len(hit) == 1, f"expected exactly one bucket for {t}, got {len(hit)}"
    return hit[0]


@pytest.fixture()
def two(isolated):
    return projects.create("Alpha")["slug"], projects.create("Beta")["slug"]


def test_io_series_has_points_with_the_agreed_keys_in_time_order(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=500, cache_read=9000)])
    pts = io("all", "week")
    assert pts and all(set(p) >= {"t", "out", "cache_read"} for p in pts)
    assert [p["t"] for p in pts] == sorted(p["t"] for p in pts)


def test_io_series_carries_out_and_cache_reads_for_new_rows(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=500, cache_read=9000), row(a, NOW - 30, out=250, cache_read=1000)])
    p = at(io("all", "week"), NOW - 60)
    assert p["out"] == 750 and p["cache_read"] == 10000


def test_old_rows_without_out_give_none_not_zero(two):
    a, _ = two
    write_rows([row(a, NOW - 2 * DAY), row(a, NOW - 60, out=100, cache_read=5)])   # first row: before 1.6.6
    pts = io("all", "month")
    old = at(pts, NOW - 2 * DAY)
    assert old["out"] is None and old["cache_read"] is None
    assert at(pts, NOW - 60)["out"] == 100


def test_empty_buckets_are_none(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=100, cache_read=5)])
    pts = io("all", "week")
    quiet = at(pts, NOW - 3 * DAY)
    assert quiet["out"] is None and quiet["cache_read"] is None


def test_a_mixed_bucket_sums_only_rows_that_have_a_value(two):
    a, _ = two
    write_rows([row(a, NOW - 100), row(a, NOW - 90, out=300), row(a, NOW - 80, out=200, cache_read=40)])
    p = at(io("all", "day"), NOW - 90)
    assert p["out"] == 500 and p["cache_read"] == 40


def test_partial_rows_are_ignored_for_out(two):
    a, _ = two
    write_rows([row(a, NOW - 100, out=900, cache_read=10, src="partial"), row(a, NOW - 90, out=300, cache_read=20)])
    p = at(io("all", "day"), NOW - 90)
    assert p["out"] == 300


def test_a_bucket_with_only_partial_rows_has_no_out(two):
    a, _ = two
    write_rows([row(a, NOW - 100, out=900, cache_read=10, src="partial")])
    assert at(io("all", "day"), NOW - 100)["out"] is None


def test_day_base_is_per_hour_since_midnight(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=1, cache_read=1)])
    pts = io("all", "day")
    assert pts[0]["t"] == MIDNIGHT and pts[-1]["t"] == MIDNIGHT + 12 * HOUR
    assert len(pts) == 13
    assert {pts[i + 1]["t"] - pts[i]["t"] for i in range(len(pts) - 1)} == {HOUR}


def test_week_and_month_bases_are_per_day(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=1, cache_read=1)])
    assert len(io("all", "week")) in (7, 8)
    assert len(io("all", "month")) in (30, 31)
    for base in ("week", "month"):
        pts = io("all", base)
        assert all(DAY - HOUR <= pts[i + 1]["t"] - pts[i]["t"] <= DAY + HOUR for i in range(len(pts) - 1))


def test_year_and_all_bases_are_per_week_and_all_has_more_history(two):
    a, _ = two
    write_rows([row(a, NOW - 60, out=1, cache_read=1), row(a, NOW - 700 * DAY, out=2, cache_read=2)])
    year, everything = io("all", "year"), io("all", "all")
    assert 52 <= len(year) <= 54
    assert len(everything) > len(year)
    for pts in (year, everything):
        assert all(6 * DAY <= pts[i + 1]["t"] - pts[i]["t"] <= 8 * DAY for i in range(len(pts) - 1))
    assert at(everything, NOW - 700 * DAY)["out"] == 2


def test_scope_per_project_only_counts_that_project(two):
    a, b = two
    write_rows([row(a, NOW - 60, out=100, cache_read=10), row(b, NOW - 50, out=7000, cache_read=900)])
    assert at(io(a, "week"), NOW - 60)["out"] == 100
    assert at(io(b, "week"), NOW - 60)["cache_read"] == 900
    assert at(io("all", "week"), NOW - 60)["out"] == 7100


def test_no_records_gives_no_figures(isolated):
    write_rows([])
    assert all(p["out"] is None and p["cache_read"] is None for p in io("all", "week"))
