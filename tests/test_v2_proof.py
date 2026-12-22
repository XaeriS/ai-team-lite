"""V2-3, V2-4, V2-5: the hard part first, "done" means a real proof, and nothing is planned around an unproven core."""
import asyncio
import json
import os
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest

from app import engine as engine_mod, iterations, paths, projects, proof, rules, scorecard, settings, tools, tracking
from app.events import EventHub
from fakeclaude import FakeClient
import test_server

srv = test_server.srv

REQS = "# App\n\n## Requirements\n- **REQ-1** When a photo is given, then it is made wider.\n- **REQ-2** When it is missing, then it says so.\n"


def png(path: Path, color=(200, 80, 40), size=(120, 80)) -> Path:
    w, h = size
    raw = b"".join(b"\0" + bytes(color) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return path


class Team:
    """One project with its tools, and a user who answers the cards."""

    def __init__(self, eng, hub, name="Photos"):
        self.eng, self.hub = eng, hub
        self.slug = projects.create(name)["slug"]
        self.folder = projects.project_dir(self.slug)
        (self.folder / "REQUIREMENTS.md").write_text(REQS, encoding="utf-8")
        self.s = eng.session(self.slug)
        self.s.build_options()

    def call(self, tool, args, answer=None):
        """(text, is_error); answer: what the user replies to the card this call shows."""
        fut = asyncio.run_coroutine_threadsafe(self.s.tool_handlers[tool](args), self.eng.loop)
        if answer is not None:
            end = time.time() + 10
            while not self.eng.pending_for(self.slug) and not fut.done() and time.time() < end:
                time.sleep(0.02)
            for item in self.eng.pending_for(self.slug):
                self.eng.respond(item, answer)
        out = fut.result(30)
        return out["content"][0]["text"], bool(out.get("is_error"))

    def read(self, rel):
        """An agent opens a file: the engine passes every tool call through the guard hook."""
        asyncio.run_coroutine_threadsafe(self.s.guard_hook({"tool_name": "Read", "agent_id": "a1", "tool_input": {
            "file_path": str(self.folder / rel)}}, None, None), self.eng.loop).result(10)

    def name_it(self, answer="Prove it first"):
        return self.call("name_hard_part", {"what": "Widen one photo", "why": "No model was tried on this PC.",
                                            "check": "the wider photo looks natural", "requirements": ["REQ-1"]}, {"value": answer})

    def show(self, decision="go", outcome="works", note="nice", **more):
        args = {"outcome": outcome, "what_was_run": "The model on one photo", "result": "The sides were filled in",
                "evidence": ["experiments/out.png"], "measures": ["40 s"], **more}
        return self.call("show_hard_part_result", args, {"decision": decision, "note": note})

    def settle(self, decision="go", outcome="works", **more):
        self.name_it()
        png(self.folder / "experiments" / "out.png")
        self.read("experiments/out.png")
        return self.show(decision, outcome, **more)

    def building(self, reqs=("REQ-1", "REQ-2")):
        projects.update(self.slug, plan_approved=True, phase="execute", architecture_approved=True)
        iterations.propose(self.slug, [{"name": "One", "requirements": list(reqs)}])
        iterations.approve(self.slug)
        return iterations.start(self.slug, 1, [{"title": "t"}])


@pytest.fixture
def team(isolated):
    settings.save({"hard_part_first": True, "real_proof": True})
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    yield Team(eng, hub)
    eng.shutdown()


# ---- V2-3: the hard part first -----------------------------------------------------------------------------------
def test_no_architecture_and_no_plan_before_the_hard_part(team):
    out, err = team.call("handoff_to_architect", {"summary": "s", "challenge_skipped_because": "test"})
    assert err and "name_hard_part" in out and projects.load(team.slug)["phase"] != "architecture"
    projects.update(team.slug, architecture_approved=True)
    out, err = team.call("request_plan_approval", {"title": "P", "plan_markdown": "p", "iterations": [{"name": "Screens"}]})
    assert err and "Hard part first" in out and not iterations.load(team.slug)
    out, _ = team.name_it()
    assert "Brief the \"developer\"" in out and proof.proving(team.slug)
    out, err = team.call("handoff_to_architect", {"summary": "s", "challenge_skipped_because": "test"})
    assert err and "not proven yet" in out


def test_the_user_can_disagree_with_the_hard_part(team):
    out, _ = team.name_it("The colours worry me more")
    assert "The colours worry me more" in out and not proof.hard_part(team.slug)


def test_a_long_hard_part_is_said_shorter_not_cut(team):
    """Iteration 9, live: the card ended with "It works when: ... the user judges by ey."."""
    args = {"what": "Widen one photo", "why": "Never tried.", "check": "word " * 120}
    out, err = team.call("name_hard_part", args, {"value": "Prove it first"})
    assert err and "check" in out and not proof.hard_part(team.slug)


def test_the_owners_note_reaches_the_team_whole(team):
    """Iteration 9, live: a note with five points arrived cut at "(4) beach: extra coo"."""
    assert proof.NOTE_MAX >= 4000
    rec_note = "a point to fix, " * 60 + "the last one"
    out, err = team.settle(decision="change", note=rec_note)
    assert not err and "the last one" in out
    assert "the last one" in (team.folder / "reports" / "HARD_PART.md").read_text(encoding="utf-8")
    js = (Path(proof.__file__).parent / "ui" / "js" / "chat.js").read_text(encoding="utf-8")
    assert js.count('<textarea data-note rows="2" maxlength="4000"') == 2


def test_another_long_round_waits_until_the_user_has_seen_the_result(team):
    """Iteration 9, live: a third round of hours began and the user had not seen the second."""
    def launch():
        out = asyncio.run_coroutine_threadsafe(team.s.guard_hook({"tool_name": "Agent", "tool_input": {
            "subagent_type": "developer", "prompt": "again"}}, None, None), team.eng.loop).result(10)
        return out["hookSpecificOutput"]
    team.name_it()
    assert launch()["permissionDecision"] == "allow"
    proof.save_hard_part(team.slug, started=time.time() - 3 * 3600)
    no = launch()
    assert no["permissionDecision"] == "deny" and "3 hours ago" in no["permissionDecisionReason"]
    assert launch()["permissionDecision"] == "allow"      # nothing to show yet: said once, not stuck
    team.name_it()
    assert not proof.hard_part(team.slug)["show_first"]    # a new goal starts again


def test_no_hard_part_is_confirmed_by_the_user(team):
    args = {"needed": False, "why": "Only adding numbers."}
    assert "did not agree" in team.call("name_hard_part", args, {"value": "No, prove something first"})[0]
    assert "no hard part" in team.call("name_hard_part", args, {"value": "Agree, skip it"})[0]
    assert proof.blocked(team.slug) == "" and not proof.core_open(team.slug)


def test_the_user_sees_the_real_result_and_says_go(team):
    out, err = team.settle()
    assert not err and "proven" in out and '"nice"' in out
    card = next(e for e in team.hub.history(team.slug) if e["type"] == "hardpart")
    assert card["status"] == "approved" and card["proof"]["evidence"][0]["picture"]
    copy = team.folder / card["proof"]["evidence"][0]["file"]
    assert copy.is_file() and (copy.parent / "proof.json").is_file()
    doc = (team.folder / "reports" / "HARD_PART.md").read_text(encoding="utf-8")
    assert "Widen one photo" in doc and "40 s" in doc and "The user decided: go" in doc
    out, err = team.call("handoff_to_architect", {"summary": "s", "challenge_skipped_because": "test"})
    assert not err and "HARD_PART.md" in team.s.pending_kickoff


def test_a_result_nobody_opened_or_that_is_old_is_not_shown(team):
    team.name_it()
    f = png(team.folder / "experiments" / "out.png")
    out, err = team.show()
    assert err and "nobody has looked at it" in out
    team.read("experiments/out.png")
    os.utime(f, (time.time() - 9999,) * 2)
    assert "older than this work" in team.show()[0]
    assert "no such file" in team.show(evidence=["../secret.png"])[0]
    assert "nothing anyone can look at" in team.show(evidence=[])[0]
    assert not [e for e in team.hub.history(team.slug) if e["type"] == "hardpart"]


def test_a_failure_needs_alternatives_and_the_user_decides(team):
    out, err = team.settle(outcome="fails")
    assert err and "alternatives" in out
    alt = [{"option": "An online service", "cost": "2 cents a photo", "privacy": "photos leave the PC"}]
    out, _ = team.show("change", "fails", alternatives=alt)
    assert "CHANGE THE GOAL" in out and proof.hard_part(team.slug)["status"] == "changing" and proof.blocked(team.slug)
    assert "2 cents" in (team.folder / "reports" / "HARD_PART.md").read_text(encoding="utf-8")
    team.settle("stop", "partly", alternatives=alt)
    assert proof.hard_part(team.slug)["status"] == "stopped" and "stopped this project" in proof.blocked(team.slug)


# ---- V2-5: nothing around an unproven core -----------------------------------------------------------------------
def test_going_on_without_proof_is_marked_and_ideas_are_parked(team):
    team.settle("go", "partly", alternatives=["another model"])
    assert proof.hard_part(team.slug)["status"] == "overruled" and proof.blocked(team.slug) == ""
    projects.update(team.slug, architecture_approved=True)
    team.call("request_plan_approval", {"title": "P", "plan_markdown": "p", "iterations": [{"name": "Core"}]}, {"approved": True})
    plan = next(e for e in team.hub.history(team.slug) if e["type"] == "plan")
    assert "hardest part is not proven" in plan["objections"][0]["objection"]
    out, _ = team.call("propose_ideas", {"ideas": [{"title": "Dark mode", "why": "nicer"}]})
    assert "Parked" in out
    assert "Parked" in team.call("record_change_request", {"title": "Share button"})[0]
    assert [p["title"] for p in proof.parked(team.slug)] == ["Dark mode", "Share button"]
    assert "Dark mode" in (team.folder / "reports" / "PARKED.md").read_text(encoding="utf-8")
    out, _ = team.call("record_change_request", {"title": "Faster model", "do_now_because": "it proves the core"}, {"approved": True})
    assert "APPROVED" in out
    out, _ = team.show()          # later it really works: the parked ideas come back
    assert "proven" in out and "Dark mode" in out and not proof.core_open(team.slug)


def test_experiments_may_be_built_before_the_plan_but_only_there():
    root = Path("C:/proj-x")
    def g(tool, inp, **kw):
        return rules.guard(tool, inp, project=root, install=Path("C:/app"), plan_approved=False, **kw)
    inside, outside = {"file_path": str(root / "experiments" / "try.py")}, {"file_path": str(root / "app" / "main.py")}
    assert g("Write", inside)[0] == "ask" and g("Write", inside, proving=True) is None
    assert g("Write", outside, proving=True)[0] == "ask"
    assert g("Write", inside, proving=True, lead=True)[0] == "deny"          # V2-2 still holds
    assert g("Write", {"file_path": str(root / "experiments" / ".." / "app" / "x.py")}, proving=True)[0] == "ask"
    assert g("Agent", {"subagent_type": "developer"})[0] == "ask" and g("Agent", {"subagent_type": "developer"}, proving=True) is None
    assert g("Agent", {"subagent_type": "reviewer"}, proving=True)[0] == "ask"


# ---- V2-4: done means real proof ---------------------------------------------------------------------------------
def _python():
    return paths.bundled_python()


def test_an_iteration_is_not_saved_without_real_proof(team):
    team.building()
    commit = {"n": 1, "summary": "s", "test_command": "python -m pytest -q", "light_cleanup": "done"}
    projects.update(team.slug, iterations=[{**iterations.load(team.slug)[0], "tasks": []}])
    (team.folder / "STATUS.md").write_text("x", encoding="utf-8")
    tools.add_test_result(team.folder, {"name": "a", "requirement": "REQ-1, REQ-2", "status": "passed"})
    out, err = team.call("commit_iteration", commit)
    assert err and "REQ-1: no real run" in out and "REQ-2" in out
    out, err = team.call("commit_iteration", {**commit, "not_proven_because": "needs a printer"}, {"value": "No, prove it first"})
    assert err and "Prove it first" in out
    card = next(e for e in team.hub.history(team.slug) if e["type"] == "choice")
    assert "needs a printer" in card["title"]
    row = {r["id"]: r for r in tracking.traceability(team.slug)}["REQ-1"]
    assert row["tested"] and not row["proven"] and row["level"] == "tested"


def test_the_app_runs_it_for_real_and_keeps_the_proof(team, monkeypatch):
    team.building()
    (team.folder / "main.py").write_text("print('wider: 200 px')\nopen('out.txt', 'w').write('200')\n", encoding="utf-8")
    monkeypatch.setattr(proof.testrun, "run", lambda cmd, cwd, timeout: (lambda r: (r.returncode == 0, r.stdout + r.stderr))(
        subprocess.run([sys.executable, *cmd.split()[1:]], cwd=cwd, capture_output=True, text=True)))
    out, err = team.call("real_run", {"command": "python main.py"})
    assert not err and "wider: 200 px" in out and "out.txt" in out
    run = out.split("Run id: ")[1].split()[0]
    say = {"requirement": "REQ-1", "what_was_run": "main.py on a photo", "result": "200 px wide", "meets": "yes", "runs": [run]}
    assert team.call("record_proof", {**say, "used_fakes": True})[1]
    assert team.call("record_proof", {**say, "requirement": "REQ-9"})[1]
    assert "unknown" in team.call("record_proof", {**say, "runs": ["20200101-000000-aaaa"]})[0]
    out, err = team.call("record_proof", say)
    assert not err and "proven for real" in out and proof.missing(team.slug, 1) == ["REQ-2: no real run was recorded"]
    rec = proof.records(team.slug, "REQ-1")[0]
    assert "wider: 200 px" in (team.folder / rec["folder"] / "run-1.log").read_text(encoding="utf-8")
    team.call("record_proof", {**say, "requirement": "REQ-2", "meets": "partly"})
    assert "does not meet it yet" in proof.missing(team.slug, 1)[0]


@pytest.mark.parametrize("cmd", ["python main.py | more", "python main.py & calc", "python C:\\Windows\\x.py", "python ..\\x.py",
                                 "python -m pytest", "python tests/test_a.py", "winget install x", "python -c print(1)", ""])
def test_only_the_projects_own_program_is_run(team, cmd):
    team.building()
    assert proof.run_refusal(cmd, team.folder)
    assert team.call("real_run", {"command": cmd})[1]


def test_nothing_runs_before_the_plan_or_the_hard_part(team):
    assert "before the plan" in team.call("real_run", {"command": "python main.py"})[0]


def _prove(team, rid="REQ-1"):
    png(team.folder / "out.png")
    team.read("out.png")
    return team.call("record_proof", {"requirement": rid, "what_was_run": "w", "result": "r", "meets": "yes", "evidence": ["out.png"]})


def test_a_proof_stops_counting_when_things_change(team):
    team.building()
    assert not _prove(team)[1]
    row = lambda: next(r for r in tracking.traceability(team.slug) if r["id"] == "REQ-1")
    assert row()["proven"] and row()["level"] == "real"
    (team.folder / "REQUIREMENTS.md").write_text(REQS.replace("made wider", "made wider and sharper"), encoding="utf-8")
    assert row()["why_not"] == "the requirement changed after the proof" and not row()["proven"]
    (team.folder / "REQUIREMENTS.md").write_text(REQS, encoding="utf-8")
    tools.add_test_result(team.folder, {"name": "a", "requirement": "REQ-1", "status": "failed"})
    assert not row()["proven"]                                   # a failing test always wins
    its = iterations.load(team.slug)
    its[0]["started"] = time.time() + 60
    iterations._save(team.slug, its)
    assert "older than the latest work" in row()["why_not"]


def test_proofs_stay_out_of_git(team):
    team.building()
    iterations._git(team.folder, "init", "-b", "main")
    _prove(team)
    assert "reports/proof" not in iterations._git(team.folder, "status", "--porcelain", "-uall").stdout


def test_the_scorecard_counts_only_real_proof(team):
    team.settle("go", "partly", alternatives=["another model"])
    team.building()
    tracking.snapshot(team.slug, "v1", git=False)
    tracking.mark_approved(team.slug, "requirements")
    tools.add_test_result(team.folder, {"name": "a", "requirement": "REQ-1, REQ-2", "status": "passed"})
    _prove(team)
    its = iterations.load(team.slug)
    its[0]["status"] = "done"
    iterations._save(team.slug, its)
    c = scorecard.check_requirements(team.slug)
    assert c["level"] == "attention" and c["summary"].startswith("1 of 2 built requirements proven for real; tested only: REQ-2")
    assert "you chose to go on anyway" in c["details"][0]


def test_the_owner_judges_a_proof(srv, isolated):
    t = Team(srv.app.engine, srv.app.hub)
    t.building()
    _prove(t)
    rec = proof.records(t.slug, "REQ-1")[0]
    sent = []
    srv.app.engine.send_message = lambda slug, text, hidden=False: sent.append(text)
    url = f"/api/projects/{t.slug}/proof"
    assert srv.call("POST", url, {"requirement": "../x", "id": rec["id"], "verdict": "no"})[0] == 400
    assert srv.call("POST", url, {"requirement": "REQ-1", "id": "nope", "verdict": "no"})[0] == 400
    assert srv.call("POST", url, {"requirement": "REQ-1", "id": rec["id"], "verdict": "no", "note": "blurry"})[0] == 200
    assert "blurry" in sent[0] and not proof.latest(t.slug, "REQ-1")["real"]
    rows = srv.call("GET", f"/api/projects/{t.slug}/traceability")[1]["rows"]
    assert rows[0]["why_not"] == "you said the result is not good enough" and json.dumps(rows)
    assert srv.call("POST", url, {"requirement": "REQ-1", "id": rec["id"], "verdict": "yes"})[0] == 200
    assert proof.latest(t.slug, "REQ-1")["real"] and len(sent) == 1


# ---- found by the live run: workers the app could not follow ------------------------------------------------------
def test_a_finished_worker_is_not_continued_out_of_sight(team):
    assert "SendMessage" in team.s.build_options().disallowed_tools
    d = rules.guard("SendMessage", {"to": "a1"}, project=team.folder, install=Path("C:/app"), plan_approved=True, lead=True)
    assert d[0] == "deny" and "Agent tool" in d[1]


def test_the_worker_card_shows_the_report_it_handed_back(team):
    from claude_agent_sdk import AssistantMessage, ToolResultBlock, ToolUseBlock, UserMessage
    use = lambda tid, name, inp, parent=None: team.s.handle(AssistantMessage(
        content=[ToolUseBlock(tid, name, inp)], model="claude-opus-5-5", parent_tool_use_id=parent))
    use("w1", "Agent", {"subagent_type": "developer", "description": "Try it"})
    use("h1", "SubagentHandback", {"message": "It works: 5 colours."}, "w1")
    team.s.handle(UserMessage(content=[ToolResultBlock("w1", "This agent's report was delivered to you as a message", False)]))
    ev = next(e for e in team.hub.history(team.slug) if e["type"] == "agent")
    assert ev["summary"] == "It works: 5 colours." and ev["status"] == "done"
    assert not [e for e in team.hub.history(team.slug) if "Handback" in str(e.get("text"))]


def test_a_proof_made_before_the_last_code_change_does_not_count(team):
    team.building()
    code = team.folder / "main.py"
    code.write_text("x = 1", encoding="utf-8")
    os.utime(code, (time.time() - 5, time.time() - 5))
    assert not _prove(team)[1]
    assert not [m for m in proof.missing(team.slug, 1) if m.startswith("REQ-1")]
    for same in ("tests/test_a.py", "experiments/try.py", "README.md"):    # none of these is the program
        (team.folder / same).parent.mkdir(exist_ok=True)
        (team.folder / same).write_text("x", encoding="utf-8")
    assert not [m for m in proof.missing(team.slug, 1) if m.startswith("REQ-1")]
    later = time.time() + 5
    os.utime(code, (later, later))                                         # the review led to a fix
    assert "changed after this proof" in proof.missing(team.slug, 1)[0]
    out, err = team.call("record_proof", {"requirement": "REQ-1", "what_was_run": "w", "result": "r", "meets": "yes",
                                          "evidence": ["out.png"]})
    assert err and "older" in out                                          # the old result cannot be recorded again


def test_files_the_program_makes_are_not_code_changes(team):
    team.building()
    page = team.folder / "report.html"
    page.write_text("<p>", encoding="utf-8")
    assert proof.code_changed(team.slug) > 0
    now = page.stat().st_mtime
    d = proof._runs_dir(team.slug)
    d.mkdir(parents=True, exist_ok=True)
    (d / "20260101-000000-aaaa.json").write_text(json.dumps({"time": now - 1, "seconds": 1, "made": ["report.html"]}), encoding="utf-8")
    assert proof.code_changed(team.slug) == 0


def test_a_requirement_is_read_to_its_last_line():
    got = tracking.parse_requirements("""# App
- **REQ-1** When a photo is given, then it is
  made `wider`, like REQ-3 wants,
and stays sharp.
  - When it is tiny, then it says so.
- **REQ-2** Errors.

Other text.
- A note
### REQ-3 Heading
Body
| REQ-4 | a row |
REQ-5 plain
REQ-6 plain too
""")
    assert got["REQ-1"] == ("When a photo is given, then it is made wider, like REQ-3 wants, and stays sharp. "
                            "- When it is tiny, then it says so.")
    assert got["REQ-2"] == "Errors." and got["REQ-3"] == "Heading" and got["REQ-5"] == "plain" and got["REQ-6"] == "plain too"
    assert "REQ-4" in got


def test_finished_work_is_never_planned_again(isolated):
    """Iteration 9, live: "Iterations 1 to 5 ... and its clean-up" (already done) came back as new work to do."""
    slug = projects.create("Old app")["slug"]
    old = {"name": "Everything up to 1.0 and its clean-up", "already_done": True}
    its = iterations.propose(slug, [old, {"name": "New method"}])
    assert [(i["name"], i["status"]) for i in its][0] == (old["name"], "done") and its[1]["status"] == "planned"
    its = iterations.propose(slug, [old, {"name": "Better method"}])
    assert [i["name"] for i in its if i["status"] != "done"][0] == "Better method"
    assert sum(i["name"] == old["name"] for i in its) == 1
