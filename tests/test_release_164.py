"""Release 1.6.4: version numbers agree and the changelog says the shell fix is in.

Proves: the app version, the VERSION file and the newest changelog heading are all 1.6.4,
and the 1.6.4 changelog section mentions that shell commands failing with file protection
on is fixed.
"""
import re
from pathlib import Path

import app

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = "1.6.4"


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


def test_app_version_is_1_6_4():
    assert app.__version__ == EXPECTED


def test_version_file_is_1_6_4():
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == EXPECTED


def test_newest_changelog_heading_is_1_6_4():
    newest, _ = _newest_changelog_heading()
    assert newest == EXPECTED


def test_changelog_164_mentions_shell_file_protection_fix():
    section = _changelog_section(EXPECTED).lower()
    assert "file protection" in section, "1.6.4 section does not mention 'file protection'"
    assert "shell" in section, "1.6.4 section does not mention 'shell'"
