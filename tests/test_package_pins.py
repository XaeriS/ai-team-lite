"""Dependency pins and Dependabot setup (requirements files, .github/dependabot.yml)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["requirements.txt", "requirements-dev.txt"]
PIN = re.compile(r"^[A-Za-z0-9_.\-]+==\d[\w.]*(\s+#.*)?$")
SHARED = ["claude-agent-sdk", "keyring", "pillow", "pyspellchecker", "pyflakes"]


def _lines(name):
    out = []
    for raw in (ROOT / name).read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#"):
            out.append(s)
    return out


def _names(name):
    return {re.split(r"[=<>!~\[; ]", l, 1)[0].lower() for l in _lines(name)}


def test_every_package_line_has_exact_version():
    bad = []
    for f in FILES:
        bad += [f"{f}: {l}" for l in _lines(f) if not PIN.match(l)]
    assert not bad, "Not pinned with ==: " + "; ".join(bad)


def test_dependabot_config_has_pip_and_github_actions_weekly():
    p = ROOT / ".github" / "dependabot.yml"
    assert p.is_file(), "missing .github/dependabot.yml"
    text = p.read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml:
        data = yaml.safe_load(text)
        assert data["version"] == 2
        ups = {u["package-ecosystem"]: u for u in data["updates"]}
        assert set(ups) == {"pip", "github-actions"}
        for u in ups.values():
            assert u["directory"] == "/"
            assert u["schedule"]["interval"] == "weekly"
            assert u["open-pull-requests-limit"] == 5
    else:
        assert re.search(r"^version:\s*2\s*$", text, re.M)
        assert re.search(r"package-ecosystem:\s*[\"']?pip[\"']?\s*$", text, re.M)
        assert re.search(r"package-ecosystem:\s*[\"']?github-actions[\"']?\s*$", text, re.M)
        assert len(re.findall(r"directory:\s*[\"']/[\"']\s*$", text, re.M)) == 2
        assert len(re.findall(r"interval:\s*[\"']weekly[\"']\s*$", text, re.M)) == 2
        assert len(re.findall(r"open-pull-requests-limit:\s*5\s*$", text, re.M)) == 2


def test_shared_packages_listed_in_both_files():
    a, b = _names("requirements.txt"), _names("requirements-dev.txt")
    for pkg in SHARED:
        assert pkg in a, f"{pkg} missing from requirements.txt"
        assert pkg in b, f"{pkg} missing from requirements-dev.txt"
