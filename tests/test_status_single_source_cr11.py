"""CR-11: sidebar, header and Team panel get the status from ONE shared helper; the Team panel is not 5-minute-only."""
import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "app" / "ui" / "js"


def _src(name):
    return (JS / name).read_text(encoding="utf-8")


def test_sidebar_header_and_team_panel_use_the_same_helper():
    core, side = _src("core.js"), _src("side.js")
    sidebar = re.search(r"li\.innerHTML\s*=.*", core).group(0)
    header = re.search(r"function updateStateP\(\).*?\n}\n", core, re.S).group(0)
    team = re.search(r"function renderTeam\(\).*?\n}\n", side, re.S).group(0)
    for name, part in (("sidebar", sidebar), ("header", header), ("team panel", team)):
        assert "liveState(" in part or "stateHtml(" in part, f"{name} does not call the shared state helper"
    helper = re.search(r"(?:const|function)\s+(\w*[sS]tate\w*)\b", team)
    assert re.search(r"liveState\(", sidebar) and re.search(r"liveState\(", header) and re.search(r"liveState\(", team), \
        "all three must read the state through liveState()"


def test_team_panel_is_not_governed_by_a_5_minute_only_refresh():
    side = _src("side.js")
    assert "300000" not in side and "5 * 60 * 1000" not in re.search(r"setInterval\(.*", side).group(0), \
        "the Team panel still refreshes only every 5 minutes"
    assert "re-checked every 5 minutes" not in side
