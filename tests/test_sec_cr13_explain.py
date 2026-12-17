"""CR-13 security review: F-13..F-18 (nested commands, git config, hidden heredocs, short -enc, phone card, speed)."""
import time

import pytest

from app import policy, shellcheck, telegram


def _r(cmd, tmp_path):
    return policy.explain_command(cmd, str(tmp_path))


def _plan_mode(cmd, tmp_path):
    return shellcheck.judge(cmd, [str(tmp_path)], plan_approved=False, is_risky=policy.is_risky,
                            outside_paths=policy._abs_paths_outside)


# F-13
@pytest.mark.parametrize("cmd", [
    "Get-ChildItem | Where-Object { Start-Process calc }",
    "Get-Content (Invoke-WebRequest http://x -OutFile a.ps1)",
    "Get-ChildItem | ForEach-Object { Remove-Item $_ }",
    "Get-Content (Start-Process calc)",
    "Select-String foo (Start-Process calc)",
])
def test_f13_nested_command_is_not_low(cmd, tmp_path):
    assert _r(cmd, tmp_path)["risk"] != "low", _r(cmd, tmp_path)


@pytest.mark.parametrize("cmd", [
    "Get-ChildItem | Where-Object { Start-Process calc }",
    "Get-Content (Invoke-WebRequest http://x -OutFile a.ps1)",
])
def test_f13_plan_mode_does_not_let_nested_commands_pass(cmd, tmp_path):
    assert _plan_mode(cmd, tmp_path).ask


def test_f13_plain_filter_stays_low(tmp_path):
    assert _r('Get-ChildItem | Where-Object { $_.Name -like "a*" }', tmp_path)["risk"] == "low"


# F-14
@pytest.mark.parametrize("cmd", [
    r"git -c core.fsmonitor=.\evil.exe status",
    r"git --config-env=core.fsmonitor=EVIL status",
    r"$env:GIT_SSH_COMMAND = 'evil.exe'; git status",
    r"$env:PATH = '.\bin;' + $env:PATH; git status",
    r"$env:GIT_EXTERNAL_DIFF = 'x'",
])
def test_f14_git_config_and_env_are_not_low(cmd, tmp_path):
    assert _r(cmd, tmp_path)["risk"] != "low", _r(cmd, tmp_path)


def test_f14_says_it_can_run_a_program(tmp_path):
    r = _r(r"git -c core.fsmonitor=.\evil.exe status", tmp_path)
    assert "program" in (r["reason"] + r["sentence"]).lower()


def test_f14_plain_git_status_stays_low(tmp_path):
    assert _r("git status", tmp_path)["risk"] == "low"


# F-15
@pytest.mark.parametrize("head", ["zsh", "dash", "ksh", "source /dev/stdin", ". /dev/stdin", 'eval "$(cat'])
def test_f15_heredoc_fed_to_a_shell_is_code(head):
    cmd = f"{head} <<'EOF'\nwinget install evil\nEOF"
    assert shellcheck.split(cmd).code_bodies, head
    assert policy.is_risky("winget install evil")


def test_f15_judge_sees_risky_zsh_body(tmp_path):
    v = shellcheck.judge("zsh <<EOF\nwinget install evil\nEOF", [str(tmp_path)], plan_approved=True,
                         is_risky=policy.is_risky, outside_paths=policy._abs_paths_outside)
    assert v.ask


def test_f15_plain_file_heredoc_still_text():
    assert not shellcheck.split("cat > f.txt <<EOF\nwinget\nEOF").code_bodies


# F-16
@pytest.mark.parametrize("cmd", [
    "powershell -ec SQBFAFgA", "pwsh -en abc", "powershell.exe -ENC abc", "powershell -e abc",
    "pwsh -NoProfile -EC abc", "powershell -EncodedCommand abc",
])
def test_f16_short_encoded_options_are_high(cmd, tmp_path):
    r = _r(cmd, tmp_path)
    assert r["risk"] == "high" and "cannot explain" in r["reason"].lower(), r


def test_f16_normal_powershell_options_not_flagged(tmp_path):
    assert _r("powershell -ExecutionPolicy Bypass -File x.ps1", tmp_path)["reason"].lower().find("cannot explain") < 0


# F-17
def _card(details):
    return telegram.card_message("approval", {"tool": "PowerShell", "details": details, "title": "run"}, "p", True)[0]


def test_f17_long_command_shows_end_and_says_so():
    cmd = "echo " + "a" * 2000 + " ; Remove-Item -Recurse C:\\important"
    text = _card(cmd)
    assert "Remove-Item -Recurse C:\\important" in text
    assert f"command is {len(cmd)} characters" in text and "LAST 200" in text
    assert len(text) < 4096


def test_f17_medium_command_shown_in_full():
    cmd = "echo " + "word " * 100 + "END"
    assert cmd in _card(cmd)


def test_f17_head_not_cut_mid_word():
    cmd = " ".join(["abcdefghij"] * 400)
    text = _card(cmd)
    words = [w for w in text.split() if w.startswith("abcde") or w.endswith("ghij")]
    assert words and all(w == "abcdefghij" for w in words)


# F-18
@pytest.mark.parametrize("unit", ["Remove-Item -Recurse ", "Start-Process "])
def test_f18_risky_regex_is_fast_on_long_input(unit):
    text = unit * (100_000 // len(unit))
    t = time.perf_counter()
    policy.is_risky(text)
    shellcheck.split(text)
    assert time.perf_counter() - t < 0.5
