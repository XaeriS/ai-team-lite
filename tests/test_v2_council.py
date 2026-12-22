"""V2 iteration 6: the council with Claude and Gemini, its moments, and judging real pictures (V2-7)."""
import asyncio
import json
import threading

import pytest
from PIL import Image

from app import auth, brains, council, projects, proof, secrets_store, settings, usage
import test_server
import test_v2_proof

srv, team, png = test_server.srv, test_v2_proof.team, test_v2_proof.png
U = {"input_tokens": 1000, "output_tokens": 200}


@pytest.fixture
def sit(isolated, monkeypatch):
    """Claude is signed in and the council is on; the members answer from `said`."""
    settings.save({"council_auto": True})
    monkeypatch.setattr(auth, "ready", lambda: True)
    calls, lock = [], threading.Lock()

    class Said:
        good = {}            # member -> list of votes, the last one repeats
        fail = set()

    def ask(b, system, user, pictures=()):
        who = council.label(b)
        with lock:
            calls.append({"who": who, "system": system, "user": user, "pictures": list(pictures or ())})
            n = sum(1 for c in calls if c["who"] == who)
        if who in Said.fail:
            raise brains.BrainError("timed out")
        if system == council.JUDGE:
            votes = Said.good.get(who, [True])
            return json.dumps({"good_enough": votes[min(n, len(votes)) - 1], "why": f"{who} looked", "worst": "a blurry edge"}), U
        return ("fine\nFINAL RANKING: A, B, C, D" if system == council.REVIEW else "I say SQLite."), U
    monkeypatch.setattr(council, "ask_member", ask)
    Said.calls = calls
    return Said


def gemini():
    secrets_store.set_secret("gemini_api_key", "k")


# ---- who sits there
def test_claude_alone_and_with_gemini(sit):
    assert [council.label(b) for b in council.members()] == ["Opus", "Sonnet", "Haiku"]
    gemini()
    ms = council.members()
    assert [b["provider"] for b in ms] == ["claude"] * 3 + ["gemini"] * 2 and len({b["role"] for b in ms}) == 5
    assert "Google" in council.privacy_warnings(ms)[0]
    for b in brains.all_brains():
        brains.remove(b["id"])
    assert len(council.members()) == 3                                # removed stays removed


def test_members_can_be_switched_off_and_the_limit_holds(srv, sit):
    gemini()
    ms = council.members()
    settings.save({"council_cap": 0.05})
    kept, out = council.within_cap(ms, 4000)
    assert council.estimate(kept, 4000)["cost"] <= 0.05 and council.label(out[0]) == "Opus" and len(kept) + len(out) == 5
    status, s = srv.call("POST", "/api/settings", {"council_claude": ["haiku", "x"], "council_cap": 2, "council_auto": False})
    assert status == 200 and s["settings"]["council_claude"] == ["haiku"] and s["settings"]["council_cap"] == 2
    assert [council.label(b) for b in council.members()][0] == "Haiku" and not council.automatic()
    assert srv.call("POST", "/api/settings", {"council_cap": 0})[0] == 400


# ---- a decision
def test_a_decision_is_asked_reviewed_decided_and_kept(team, sit):
    assert "Opus" not in [r["name"] for r in team.s.team_snapshot()]
    out, err = team.call("ask_council", {"question": "Which storage?", "context": "One user", "your_answer": "SQLite", "scout_report": "",
                                         "topic": "architecture"})
    assert not err and "Opus, the architect" in out and "council_decision" in out
    assert [r["kind"] for r in team.s.team_snapshot() if r["name"] in ("Opus", "Haiku")] == ["brain"] * 2
    rec = council.log(team.slug)[0]
    assert len(sit.calls) == 6 and len({c["user"].split("\n")[0] for c in sit.calls[:3]}) == 3     # three places, then three reviews
    assert all("Answer D" in c["user"] and "Opus" not in c["user"] for c in sit.calls[3:])          # nobody knows who wrote what
    out, err = team.call("council_decision", {"id": rec["id"], "decision": "Use SQLite", "reason": "One file, nothing to install"})
    card = next(e for e in team.hub.history(team.slug) if e["type"] == "council")
    assert not err and card["decision"] == "Use SQLite" and card["cost"] > 0 and card["estimate"]["cost"] > 0
    report = (team.folder / "reports" / "COUNCIL.md").read_text(encoding="utf-8")
    assert "Use SQLite" in report and "One file, nothing to install" in report
    rows = [r for r in usage.project_rows(team.slug) if r["who"].startswith("Council · ")]
    assert len(rows) == 6 and {r["model"] for r in rows} == {"claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"}


def test_the_architecture_waits_for_the_council(team, sit):
    projects.update(team.slug, phase="architecture", architecture_started=1)
    team.s.build_options()
    ask = {"title": "A", "architecture_markdown": "# A", "decisions": [{"topic": "Storage", "decision": "SQLite", "reason": "simple"}]}
    out, err = team.call("request_architecture_approval", ask)
    assert err and 'topic="architecture"' in out
    team.call("ask_council", {"question": "Good design?", "context": "c", "your_answer": "yes"})
    out, err = team.call("request_architecture_approval", ask)
    assert err and "council_decision" in out
    team.call("council_decision", {"id": council.log(team.slug)[0]["id"], "decision": "Keep it", "reason": "All agree"})
    out, err = team.call("request_architecture_approval", ask, {"approved": True})
    assert not err and "APPROVED" in out


def test_a_council_that_cannot_answer_never_stops_the_project(team, sit):
    sit.fail = {"Opus", "Sonnet", "Haiku"}
    projects.update(team.slug, architecture_started=1)
    out, _ = team.call("ask_council", {"question": "q", "context": "c", "your_answer": "mine", "topic": "architecture"})
    assert "Decide yourself" in out and council.undecided(team.slug, "architecture", 1) == ""
    settings.save({"council_auto": False})
    assert council.undecided(team.slug, "architecture", 9e9) == ""


# ---- real pictures
def test_the_council_sees_the_hard_part_before_you_do(team, sit):
    sit.good = {"Haiku": [False, True]}
    out, _ = team.settle(inputs=[])
    card = next(e for e in team.hub.history(team.slug) if e["type"] == "hardpart")
    c = card["proof"]["council"]
    assert c["yes"] == 3 and c["no"] == 0 and c["votes"][2]["changed"] and "Haiku" in c["agreement"]
    assert len(sit.calls) == 6 and all(len(x["pictures"]) == 1 for x in sit.calls)               # split: everyone looked twice
    assert "The council's view: 3 of 3" in out
    assert "Opus" not in sit.calls[-1]["user"].split("verdicts")[-1].replace("Opus looked", "")  # others stay anonymous


def test_pictures_go_to_google_only_when_allowed(team, sit):
    gemini()
    team.settle()
    card = next(e for e in team.hub.history(team.slug) if e["type"] == "council")
    assert not any("Gemini" in c["who"] for c in sit.calls) and sum("stay with Claude" in x for x in card["left_out"]) == 2
    settings.save({"council_gemini_pictures": True})
    assert len(council.may_see_files(council.members())[0]) == 5


def _prove(team, rid="REQ-1"):
    png(team.folder / "out.png")
    team.read("out.png")
    return team.call("record_proof", {"requirement": rid, "what_was_run": "w", "result": "r", "meets": "yes", "evidence": ["out.png"]})


def test_a_no_from_the_council_means_not_proven_until_fred_decides(team, sit):
    team.building(["REQ-1"])
    sit.good = {"Opus": [False], "Sonnet": [False]}
    out, _ = _prove(team)
    assert "NOT proven" in out and "Opus looked" in out and proof.missing(team.slug, 1)
    rec = council.log(team.slug)[0]
    assert not rec["good"] and rec["topic"] == "REQ-1"
    out, err = team.call("council_decision", {"id": rec["id"], "decision": "It is fine", "reason": "x"})
    assert err and "good enough" in out
    team.call("council_decision", {"id": rec["id"], "decision": "Good enough", "reason": "The blur is in the original photo"})
    assert not proof.missing(team.slug, 1)


# ---- the same trouble again and again
def test_after_repeated_failures_the_council_comes_first(team, sit):
    team.building(["REQ-1"])
    sit.good = {m: [False] for m in ("Opus", "Sonnet", "Haiku")}
    _prove(team)
    brief = {"tool_name": "Agent", "tool_input": {"subagent_type": "developer", "prompt": "again"}}

    def send():
        out = asyncio.run_coroutine_threadsafe(team.s.guard_hook(brief, None, None), team.eng.loop).result(10)
        return out["hookSpecificOutput"]
    assert send()["permissionDecision"] != "deny"
    out, _ = _prove(team)
    assert "failed 2 times in a row" in out
    assert send()["permissionDecision"] == "deny" and "REQ-1" in send()["permissionDecisionReason"]
    team.call("ask_council", {"question": "Why?", "context": "c", "your_answer": "a", "topic": "REQ-1"})
    assert send()["permissionDecision"] != "deny"
    for _ in range(2):
        council.note_result(team.slug, "tests", False)
    assert council.stuck(team.slug) == ""
    council.note_result(team.slug, "tests", False)
    assert "full test run failed 3 times" in council.stuck(team.slug)
    council.note_result(team.slug, "tests", True)
    assert council.stuck(team.slug) == ""


# ---- details
def test_a_picture_is_made_small_and_loses_its_hidden_data(tmp_path):
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (48.0, 51.0, 24.0)}
    exif[0x010F] = "SecretCamera"
    Image.new("RGB", (4000, 1000), "red").save(tmp_path / "p.jpg", exif=exif)
    mime, data = council.picture(tmp_path / "p.jpg")
    (tmp_path / "o.jpg").write_bytes(data)
    with Image.open(tmp_path / "o.jpg") as out:
        assert mime == "image/jpeg" and max(out.size) == council.MAX_SIDE and not out.getexif() and b"SecretCamera" not in data


@pytest.mark.parametrize("said,good", [('{"good_enough": true, "why": "ok"}', True), ('```json\n{"good_enough": false}\n```', False),
                                       ("I think it is fine", None), ('{"good_enough": "yes"}', None)])
def test_only_a_clear_verdict_counts(said, good):
    v = council.parse_verdict(said)
    assert (v and v["good"]) == good


def test_gemini_gets_the_picture_in_its_own_format(isolated, monkeypatch):
    gemini()
    sent = {}
    monkeypatch.setattr(brains, "_http", lambda m, url, key, body=None, timeout=0: sent.update(body) or {
        "choices": [{"message": {"content": "hi"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 1}})
    text, u = council.ask_member({"id": "g", "provider": "gemini", "model": "m"}, "s", "look", [("image/jpeg", b"abc")])
    parts = sent["messages"][1]["content"]
    assert text == "hi" and u["input_tokens"] == 5
    assert parts[0]["image_url"]["url"] == "data:image/jpeg;base64,YWJj" and parts[1]["text"] == "look"


def test_a_busy_google_is_asked_again_and_errors_are_plain(isolated, monkeypatch):
    gemini()
    monkeypatch.setattr(brains, "BUSY_PAUSES", (0, 0))
    said = ["HTTP 503: [{...}]", "HTTP 503: [{...}]", None]
    seen = []

    def http(m, url, key, body=None, timeout=0):
        seen.append(1)
        e = said[min(len(seen), len(said)) - 1]
        if e:
            raise brains.BrainError(e)
        return {"choices": [{"message": {"content": "hi"}}]}
    monkeypatch.setattr(brains, "_http", http)
    flash = {"id": "f", "provider": "gemini", "model": "gemini-flash-latest"}
    assert brains.chat(flash, "s", "u")[0] == "hi" and len(seen) == 3
    said[:], n = ["HTTP 503: x"], len(seen)
    with pytest.raises(brains.BrainError, match="too busy right now"):
        brains.chat(flash, "s", "u", timeout=4)
    assert len(seen) == n + 1                                         # no time left for another try
    with pytest.raises(brains.BrainError, match="too busy right now"):
        brains.chat(flash, "s", "u")
    said[:], n = ["HTTP 429: x"], len(seen)
    with pytest.raises(brains.BrainError, match="paid Google key"):
        brains.chat({"id": "p", "provider": "gemini", "model": "gemini-pro-latest"}, "s", "u")
    assert len(seen) == n + 1 and brains.exhausted_until("p")


def test_the_council_sees_every_result_by_name_and_what_was_measured(team, sit):
    """Iteration 9, live: with 3 inputs and 9 results the members saw 4 unnamed results and voted on 'the missing ones'."""
    seen = []

    def ask(b, system, user, pictures=()):
        seen.append((user, len(pictures)))
        return '{"good_enough": true, "why": "fine", "worst": "none"}', {}
    ms = council.members()[:1]
    ins = [png(team.folder / f"in{i}.png") for i in range(3)]
    outs = [png(team.folder / f"case{i}.png") for i in range(9)]
    council.judge("Widen photos", "natural", outs, ins, ask=ask, ms=ms, about="Left: the original\n- 0 pixels changed")
    prompt, n = seen[-1]
    assert n == 11 and all(f"RESULT (case{i}.png)" in prompt for i in range(9))
    assert "0 pixels changed" in prompt and "not shown" not in prompt
    council.judge("Widen photos", "natural", outs * 2, ins, ask=ask, ms=ms)
    assert seen[-1][1] == council.MAX_PICTURES and "6 more results exist" in seen[-1][0]
