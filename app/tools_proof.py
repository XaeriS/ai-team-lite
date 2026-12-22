"""Tools for real proof: the hard part first, real runs and proof records (V2-3, V2-4; the rules are in app/proof.py)."""
from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from claude_agent_sdk import tool

from . import council, iterations, projects, proof, tracking

if TYPE_CHECKING:
    from .session import Session

from .tools_common import interrupted, text
from .tools_council import judge_result

OUTCOMES = ("works", "partly", "fails")


def _dot(s: str) -> str:
    """A sentence inside a card always ends like one."""
    return s if s.endswith((".", "!", "?")) else s + "."


def _evidence(session: "Session", args: dict, since: float) -> tuple[list, list, list[str]]:
    """(files, runs, problems) of one call: at least one app-made run or one opened file."""
    slug = session.slug
    files, problems = proof.check_evidence(slug, proof.as_list(args.get("evidence")), session.looked, since)
    runs = []
    for rid in proof.as_list(args.get("runs")):
        run = proof.load_run(slug, rid)
        if not run:
            problems.append(f"run {rid}: unknown. Use the run id that real_run returned.")
        elif run["time"] < since - 1:
            problems.append(f"run {rid}: older than this work. Run it again now.")
        else:
            runs.append(run)
    if not problems and not runs and not any(f.suffix.lower() in proof.READABLE for f in files):
        problems.append("There is nothing anyone can look at. Pass a run made with real_run, or a picture, render, text or "
                        "PDF of the result as evidence.")
    return files, runs, problems


MAX_WORDS = 500   # characters per part of the hard-part card


def make(session: "Session") -> dict:
    slug = session.slug

    @tool("name_hard_part", "Fred: when the problem and the requirements are agreed, name the RISKIEST capability the "
          "project depends on (what = e.g. 'turn one photo into a printable 3D model on this PC'), why it may fail, check = "
          "how everyone will see that it works (real input, real output, measures), requirements = [REQ-n] it carries. The user "
          "agrees, then the Developer proves it in experiments/ before anything else is built. Only when truly nothing is "
          "uncertain: needed=false with the reason in why; the user confirms that too.",
          {"what": str, "why": str, "check": str, "requirements": list, "needed": bool})
    async def name_hard_part(args):
        what, why, check = (" ".join(str(args.get(k) or "").split()) for k in ("what", "why", "check"))
        # iteration 9: cutting a long text ended the user's card, and the goal the council judges by, in the middle of a word
        long = [k for k, v in (("what", what), ("why", why), ("check", check)) if len(v) > MAX_WORDS]
        if long:
            return text(f"Too long for the user's card: {', '.join(long)}. Say each in plain words, at most {MAX_WORDS} characters; "
                        "put the details in the Developer's brief.", True)
        needed = args.get("needed") is not False and str(args.get("needed")).lower() != "false"
        if not why or (needed and not (what and check)):
            return text("Give what, why and check (or needed=false with the reason in why).", True)
        if needed:
            card = {"title": f"The hardest part of this project: {_dot(what)} Why it may fail: {_dot(why)} It works when: {_dot(check)} "
                             "Prove this on your PC first, before anything else is built?",
                    "options": ["Prove it first", "Something else is harder"],
                    "hints": ["The team tries it with real data and shows you the real result. You then decide: go, change the "
                              "goal, or stop.", "Type what worries you more in the box below."]}
        else:
            card = {"title": f"Fred sees no hard part in this project: {_dot(why)} Skip the early proof?",
                    "options": ["Agree, skip it", "No, prove something first"],
                    "hints": ["Each requirement is still proven with a real run when it is built.",
                              "Type what should be proven first in the box below."]}
        answer = await session.ask_user("choice", card)
        if interrupted(answer):
            return interrupted(answer)
        value = str(answer.get("value") or "")
        if value != card["options"][0]:
            return text(f"The user did not agree: \"{value or '(closed the question)'}\". Talk it through, then call "
                        "name_hard_part again.")
        reqs = [str(r).strip().upper() for r in args.get("requirements") or []][:12]
        hp = proof.save_hard_part(slug, what=what or "none", why=why, check=check, requirements=reqs, started=time.time(), show_first=False,
                                  status="proving" if needed else "none")
        session.hub.publish(slug, {"type": "docs_changed", "transient": True})
        if not needed:
            return text("Agreed: no hard part. Continue (hand over to Mat, or the plan).")
        return text(f"The user agreed: prove it first. Brief the \"developer\" worker now: the smallest experiment in "
                    f"{proof.EXPERIMENTS}/ that does exactly this with REAL input (ask the user for a real file if you have "
                    f"none), no screens, no app around it. It is proven when: {_dot(hp['check'])} Then open the results yourself with "
                    "Read and call show_hard_part_result. If it does not work after honest tries, show that too, with "
                    "alternatives.")

    @tool("show_hard_part_result", "Fred: show the user the REAL result of the hard-part experiment; they decide go, change "
          "the goal, or stop. outcome: works | partly | fails (be honest). what_was_run and result in plain words; evidence = "
          "output files in the project folder (pictures, renders, files; open them with Read first); runs = ids from real_run; "
          "inputs = the real input files used; measures = ['3 min per photo', ...]; alternatives = [{option, cost, privacy}] "
          "(other models, an online service...), required unless it works.",
          {"outcome": str, "what_was_run": str, "result": str, "evidence": list, "runs": list, "inputs": list,
           "measures": list, "alternatives": list})
    async def show_hard_part_result(args):
        hp = proof.hard_part(slug)
        if hp.get("status") not in ("proving", "overruled"):
            return text("No hard part is being proven. Call name_hard_part first.", True)
        outcome = str(args.get("outcome") or "").lower().strip()
        what, result = (" ".join(str(args.get(k) or "").split())[:1500] for k in ("what_was_run", "result"))
        alternatives = proof.normalize_alternatives(args.get("alternatives"))
        if outcome not in OUTCOMES or not what or not result:
            return text("Give outcome (works, partly or fails), what_was_run and result.", True)
        if outcome != "works" and not alternatives:
            return text("It does not fully work, so give the user a way forward: alternatives = [{option, cost, privacy}].", True)
        files, runs, problems = _evidence(session, args, hp.get("started") or 0)
        if problems:
            return text("Not shown to the user yet:\n- " + "\n- ".join(problems), True)
        measures = proof.as_list(args.get("measures"))
        rec = proof.write(slug, proof.HARD, files, runs, proof.as_list(args.get("inputs")), {
            "who": session.persona, "what_was_run": what, "result": result, "measures": measures,
            "meets": {"works": "yes", "partly": "partly", "fails": "no"}[outcome]})
        judged = await judge_result(session, hp["what"], hp.get("check", ""), rec, proof.HARD, always=True)   # V2-7
        if judged:
            rec = proof.amend(slug, proof.HARD, rec["id"], council=judged) or rec
        answer = await session.ask_user("hardpart", {"title": hp["what"], "check": hp.get("check", ""), "outcome": outcome,
                                                     "alternatives": alternatives, "proof": rec})
        if interrupted(answer):
            return interrupted(answer)
        decision = str(answer.get("decision") or "")
        if decision not in ("go", "change", "stop"):
            return text("The user closed the card without deciding. Ask what they think of the result, then show it again.")
        note = " ".join(str(answer.get("note") or "").split())[:proof.NOTE_MAX]
        proof.owner_verdict(slug, proof.HARD, rec["id"], "yes" if decision == "go" else "no", note)
        rounds = list(hp.get("rounds") or []) + [{
            "time": time.time(), "outcome": outcome, "what_was_run": what, "result": result, "measures": measures,
            "alternatives": alternatives, "decision": {"go": "go", "change": "change the goal", "stop": "stop"}[decision],
            "note": note, "folder": rec["folder"]}]
        status = {"go": "proven" if outcome == "works" else "overruled", "change": "changing", "stop": "stopped"}[decision]
        proof.save_hard_part(slug, status=status, rounds=rounds)
        session.hub.publish(slug, {"type": "docs_changed", "transient": True})
        said = f" The user's note: \"{note}\"." if note else ""
        if judged:
            said += f" The council's view: {council.verdict_text(judged)}"
        if status == "proven":
            waiting = [p["title"] for p in proof.parked(slug)]
            return text("The user saw the real result and said GO. The hard part is proven." + said +
                        " Continue (hand over to Mat, or the plan); the app must reuse what the experiment proved."
                        + (f" Parked ideas you may now raise again: {'; '.join(waiting)}." if waiting else ""))
        if status == "overruled":
            return text("The user chose to GO ON although the hard part is not proven." + said + " Record their reason under "
                        "Decisions in REQUIREMENTS.md. Plan the core first; new ideas stay parked, and call "
                        "show_hard_part_result again as soon as it really works.")
        if status == "changing":
            return text("The user wants to CHANGE THE GOAL." + said + " Agree on the new goal, update REQUIREMENTS.md, then call "
                        "name_hard_part again for it.")
        return text("The user decided to STOP this project." + said + " Write in STATUS.md what was tried and learned, thank "
                    "them in two sentences, and build nothing more.")

    @tool("real_run", "Run the project's own program for real, the way the user would: the app runs it, keeps the output and "
          "lists the files it made. command = one plain command with real inputs from the project folder, e.g. "
          "'.venv\\Scripts\\python.exe main.py inputs/photo.jpg'. Returns a run id for record_proof or show_hard_part_result. "
          "minutes = the longest it may take (default 5, at most 60).", {"command": str, "minutes": float})
    async def real_run(args):
        command = str(args.get("command") or "")
        if not (projects.load(slug) or {}).get("plan_approved") and not proof.proving(slug):
            return text("Nothing is built before the plan is approved (or the user agreed to prove the hard part).", True)
        refusal = proof.run_refusal(command, projects.project_dir(slug))
        if refusal:
            return text(refusal, True)
        try:
            minutes = float(args.get("minutes") or 5)
        except (TypeError, ValueError):
            minutes = 5
        session.engine.begin_long_step(slug, "Running your app for real")
        try:
            run = await session.run_blocking(proof.real_run, slug, command, minutes)
        finally:
            session.last_activity = time.time()
            session.engine.end_long_step(slug)
        out = run["output"].strip()
        return text(f"Run id: {run['id']} ({run['seconds']} s, {'ended normally' if run['ok'] else 'ended with an error code'}).\n"
                    f"It printed:\n{out[-3000:] or '(nothing)'}\n"
                    + (f"Files it made or changed: {', '.join(run['made'])}. Open the results with Read before you judge them."
                       if run["made"] else "It made no files."))

    @tool("record_proof", "Record the REAL proof of ONE requirement: the app was run with real inputs and you looked at the "
          "result. requirement = 'REQ-2'; what_was_run and result in plain words (what you SAW); meets = yes | partly | no "
          "against its 'When ..., then ...' checks (honest); runs = ids from real_run; evidence = result files in the project "
          "folder (screenshots, pictures, output files; open each with Read first); inputs = the real input files; measures = "
          "['12 s', ...]; used_fakes = true when anything was faked, mocked or sample-only. A test run is not a proof.",
          {"requirement": str, "what_was_run": str, "result": str, "meets": str, "runs": list, "evidence": list, "inputs": list,
           "measures": list, "used_fakes": bool})
    async def record_proof(args):
        rid = str(args.get("requirement") or "").strip().upper()
        texts = tracking.parse_requirements(projects.read_doc(slug, "REQUIREMENTS.md"))
        if not re.fullmatch(r"REQ-\d+", rid) or rid not in texts:
            return text("requirement must be ONE requirement of REQUIREMENTS.md, e.g. REQ-2 (one call for each).", True)
        if args.get("used_fakes") is True or str(args.get("used_fakes")).lower() == "true":
            return text("Something was faked, so this is a test, not a proof: keep it with record_test_result. A proof needs "
                        "the real thing with real inputs. If that is impossible here, tell Fred exactly why.", True)
        meets = str(args.get("meets") or "").lower().strip()
        what, result = (" ".join(str(args.get(k) or "").split())[:1500] for k in ("what_was_run", "result"))
        if meets not in proof.MEETS or not what or not result:
            return text("Give what_was_run, result (what you saw) and meets (yes, partly or no).", True)
        it = next((x for x in reversed(iterations.load(slug)) if rid in (x.get("requirements") or []) and x.get("started")), None)
        files, runs, problems = _evidence(session, args, max((it or {}).get("started") or 0, proof.code_changed(slug)))
        if problems:
            return text("Not recorded:\n- " + "\n- ".join(problems), True)
        rec = proof.write(slug, rid, files, runs, proof.as_list(args.get("inputs")), {
            "who": session._current_worker() or session.persona, "iteration": (it or {}).get("n"), "requirement_text": texts[rid],
            "what_was_run": what, "result": result, "meets": meets, "measures": proof.as_list(args.get("measures"))})
        judged = await judge_result(session, texts[rid], "", rec, rid) if meets == "yes" else None   # V2-7
        if judged:
            meets = "yes" if judged["good"] else "partly"
            rec = proof.amend(slug, rid, rec["id"], council=judged, meets=meets) or rec
        fails = council.note_result(slug, rid, meets == "yes")
        session.hub.publish(slug, {"type": "proof", "requirement": rid, "text": texts[rid], "proof": rec})
        session.hub.publish(slug, {"type": "docs_changed", "transient": True})
        if judged and not judged["good"]:
            return text(f"Recorded in {rec['folder']}, but the council looked at the result and does not find it good enough, so {rid} is "
                        f"NOT proven. {council.verdict_text(judged)}\nReport this to Fred word for word. He is the chairman: have it fixed "
                        f"and proven again, or, if the council is wrong, call council_decision(id=\"{judged['id']}\", \"good enough\", reason). "
                        + council.stuck(slug))
        if meets != "yes":
            return text(f"Recorded in {rec['folder']}: {rid} is NOT met yet. Fix it, run it again and record the new proof."
                        + (f" ({fails} times in a row now.) {council.stuck(slug)}" if fails > 1 else ""))
        return text(f"Recorded in {rec['folder']}: {rid} is proven for real. The user can open it.")

    return {"name_hard_part": name_hard_part, "show_hard_part_result": show_hard_part_result, "real_run": real_run,
            "record_proof": record_proof}
