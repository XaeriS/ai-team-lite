"""CR-13 (server side): approval cards describe THIS exact change in plain words, with one consistent risk.

Contract the developer must provide:
  policy.explain_command(command, project_dir) -> {"sentence": str, "risk": "low"|"medium"|"high", "reason": str}
  risk.explain(...) for Bash/PowerShell uses it: card["what"] == sentence, card["risk"], card["risk_reason"] == reason
  risk.explain(...) for Edit/Write: "what" names the file and says "Adds N lines and removes M" (singular ok)
  telegram.card_message(...) shows the same sentence and risk (secrets still masked)."""
import re
from pathlib import Path

import pytest

from app import policy, risk, telegram
from app.engine_text import approval_card

GIT = 'git status --short | Select-String " D|^D"; $p="S'
GIT_SIMPLE = 'git status --short | Select-String " D"'
GENERIC = ("Prepares or inspects the project's history", "Creates a folder or file", "Copies, moves or renames files")
LEVELS = ("low", "medium", "high")


@pytest.fixture
def proj(tmp_path):
    d = tmp_path / "proj"
    d.mkdir()
    return d


def _explain(cmd, proj):
    assert hasattr(policy, "explain_command"), "policy.explain_command is missing"
    r = policy.explain_command(cmd, str(proj))
    assert set(r) >= {"sentence", "risk", "reason"}, r
    assert r["risk"] in LEVELS
    assert r["sentence"].strip() and r["reason"].strip()
    return r


def _card(cmd, proj, tool="PowerShell"):
    inside = lambda p: str(Path(p).resolve()).startswith(str(proj.resolve()))
    return risk.explain(tool, {"command": cmd}, proj, inside, [str(proj)])


def _contradicts(text):
    t = text.lower()
    return "outside the project" in t and ("read-only" in t or "easily undone" in t)


# ---- check 1: one plain sentence about THIS command ------------------------------------------------------------
def test_git_status_sentence_says_read_only_listing_of_changed_files(proj):
    r = _explain(GIT_SIMPLE, proj)
    s = r["sentence"].lower()
    assert "git" in s and ("changed" in s or "modified" in s) and "read-only" in s, r
    assert not any(g.lower() in s for g in GENERIC), r
    assert s.count(";") == 0, "one sentence, not a category list"


def test_pip_install_sentence_names_the_package(proj):
    r = _explain("pip install requests", proj)
    assert "requests" in r["sentence"] and "install" in r["sentence"].lower()
    assert r["risk"] in ("medium", "high")


def test_card_what_is_the_command_sentence_not_the_category_list(proj):
    c = _card(GIT_SIMPLE, proj)
    assert c["what"] == _explain(GIT_SIMPLE, proj)["sentence"]
    assert c["risk_reason"] == _explain(GIT_SIMPLE, proj)["reason"]
    assert not any(g in c["what"] for g in GENERIC)


# ---- check 3: one consistent risk -------------------------------------------------------------------------------
def test_read_only_command_inside_project_is_low(proj):
    assert _explain(GIT_SIMPLE, proj)["risk"] == "low"
    assert _explain("Get-ChildItem", proj)["risk"] == "low"


def test_copy_outside_project_is_high_and_does_not_contradict_itself(proj):
    r = _explain(r"copy x ..\y", proj)
    assert r["risk"] == "high", r
    assert "outside" in (r["sentence"] + r["reason"]).lower()
    assert not _contradicts(r["sentence"] + " " + r["reason"])
    assert "easily undone" not in r["reason"].lower()


def test_remove_item_recurse_is_not_low(proj):
    r = _explain("Remove-Item -Recurse build", proj)
    assert r["risk"] in ("medium", "high")
    assert "delet" in r["sentence"].lower() or "remov" in r["sentence"].lower()


def test_any_writing_part_makes_the_whole_command_not_low(proj):
    r = _explain(GIT_SIMPLE + "; Remove-Item old.txt", proj)
    assert r["risk"] != "low", r


def test_the_real_card_for_the_reported_command_never_contradicts(proj):
    for cmd in (GIT, GIT + r'; copy x ..\y', r"copy x ..\y"):
        c = _card(cmd, proj)
        assert not _contradicts(c["risk_reason"] + " " + c["what"]), c
        assert c["risk"] in LEVELS


# ---- check 5: cannot be explained -------------------------------------------------------------------------------
@pytest.mark.parametrize("cmd", [
    "powershell -EncodedCommand SQBFAFgAIAAoAE4AZQB3AC0ATwBiAGoAZQBjAHQAKQA=",
    "iex ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('aGVsbG8=')))",
    "; ".join(f'$a{i}="x{i}"' for i in range(80)),
])
def test_unexplainable_command_is_high_risk_and_says_so(proj, cmd):
    r = _explain(cmd, proj)
    assert r["risk"] == "high", r
    assert re.search(r"could not|cannot|can't|not understand|unable", r["sentence"], re.I), r


# ---- check 2 (server part): the card carries the full command ---------------------------------------------------
def test_card_details_hold_the_full_long_command(proj):
    cmd = GIT_SIMPLE + "; " + "; ".join(f"Write-Output {i}" for i in range(400))
    assert len(cmd) > 3000
    card = approval_card("PowerShell", {"command": cmd}, None, proj)
    assert card["details"] == cmd


# ---- check 4: file changes ----------------------------------------------------------------------------------------
def test_edit_card_names_file_and_counts_added_and_removed_lines(proj):
    f = proj / "app" / "x.py"
    f.parent.mkdir()
    old = "\n".join(f"old{i}" for i in range(3))
    f.write_text("a\n" + old + "\nz\n", encoding="utf-8")
    new = "\n".join(f"new{i}" for i in range(12))
    inside = lambda p: True
    c = risk.explain("Edit", {"file_path": str(f), "old_string": old, "new_string": new}, proj, inside, [str(proj)])
    assert re.search(r"Adds 12 lines and removes 3 lines in app/x\.py", c["what"]), c["what"]


def test_write_of_a_new_file_says_how_many_lines_are_added(proj):
    f = proj / "n.py"
    c = risk.explain("Write", {"file_path": str(f), "content": "a\nb\nc\n"}, proj, lambda p: True, [str(proj)])
    assert "n.py" in c["what"] and re.search(r"Adds 3 lines", c["what"]), c["what"]


# ---- check 6: phone card -------------------------------------------------------------------------------------------
def test_phone_card_uses_same_sentence_and_risk(proj):
    cmd = r"copy x ..\y"
    c = _card(cmd, proj)
    card = {"title": "Run a command", "who": "Developer", "tool": "PowerShell", "details": cmd, **c}
    text, _ = telegram.card_message("approval", card, "P", True)
    assert c["what"] in text and c["risk_reason"] in text
    assert "high risk" in text


def test_phone_card_still_masks_secrets(proj):
    secret = "ghp_" + "A1b2C3d4E5" * 3 + "abcdef"
    cmd = f"git push https://x:{secret}@github.com/a/b.git"
    c = _card(cmd, proj)
    card = {"title": "Run a command", "tool": "PowerShell", "details": cmd, **c}
    text, _ = telegram.card_message("approval", card, "P", True)
    assert secret not in text
