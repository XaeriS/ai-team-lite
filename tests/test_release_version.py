"""Release version check: the version numbers agree and the 1.6.4 changelog section is kept.

Proves: the app version, the VERSION file and the newest changelog heading all match each other,
and the changelog still has a 1.6.4 section mentioning 'file protection' and 'shell'.
"""
import re
from pathlib import Path

import app

ROOT = Path(__file__).resolve().parent.parent


def _newest_changelog_heading():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## (\d+\.\d+\.\d+) \([^)]*\)", text, re.MULTILINE)
    assert match, "CHANGELOG.md has no '## x.y.z (date)' heading"
    return match.group(1), text


def _changelog_section(version):
    _, text = _newest_changelog_heading()
    start = re.search(r"^## " + re.escape(version) + r" \(", text, re.MULTILINE)
    assert start, f"CHANGELOG.md has no '## {version} (date)' section"
    rest = text[start.end():]
    nxt = re.search(r"^## ", rest, re.MULTILINE)
    return rest[: nxt.start()] if nxt else rest


def test_app_version_matches_version_file():
    version_file = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert app.__version__ == version_file


def test_newest_changelog_heading_matches_app_version():
    newest, _ = _newest_changelog_heading()
    assert newest == app.__version__


def test_changelog_164_section_mentions_shell_file_protection_fix():
    section = _changelog_section("1.6.4").lower()
    assert "file protection" in section, "1.6.4 section does not mention 'file protection'"
    assert "shell" in section, "1.6.4 section does not mention 'shell'"
