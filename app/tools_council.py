"""Tools of the council (V2-7): asking it, letting it judge a real result, and saving what was decided (see app/council.py)."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING

from claude_agent_sdk import tool

from . import council, projects, proof, usage

if TYPE_CHECKING:
    from .session import Session

from .tools_common import text

log = logging.getLogger(__name__)


async def _sit(session: "Session", ms: list, card: dict, work) -> tuple[str, dict]:
    """Show the card with the estimated cost, let the members work, and fill the card in. Returns (card id, result)."""
    slug, card_id = session.slug, council.new_id()
    names = [council.label(b) for b in ms]
    session.hub.publish(slug, {"type": "council", "id": card_id, "status": "working", "members": names, "chairman": session.persona,
                               "roles": {council.label(b): b.get("role", "") for b in ms}, "warnings": council.privacy_warnings(ms), **card})
    for n in names:
        session.set_role(n, status="working", task="Council: " + card["question"][:60], last="answering the council")

    def record(who, u, extra):
        usage.record_tokens(slug, "Council · " + who, u, model=extra.get("model", ""))
    session.engine.begin_long_step(slug, "The council is looking at it")
    try:
        result = await session.run_blocking(work, record)
    except Exception as e:
        session.hub.update(slug, card_id, status="failed", error=str(e)[:300])
        raise
    finally:
        session.last_activity = time.time()
        session.engine.end_long_step(slug)
        for n in names:
            session.set_role(n, status="idle", task="", last="answered the council")
    return card_id, result


def _left(card: dict, costly: list, private: list) -> dict:
    out = [f"{council.label(b)} (over your cost limit)" for b in costly] + [f"{council.label(b)} (pictures stay with Claude)" for b in private]
    return {**card, "left_out": out}


async def judge_result(session: "Session", asked: str, check: str, rec: dict, topic: str, always: bool = False) -> dict | None:
    """The council looks at the real result in a proof record and votes. Without pictures only when `always` (then it
    reads what the program printed). None when there is nobody to ask, or nothing to look at."""
    if not council.automatic():
        return None
    slug, folder = session.slug, projects.project_dir(session.slug)
    pics = lambda rows: [folder / r["file"] for r in rows if r.get("picture") and r.get("file")]
    results, inputs = pics(rec["evidence"]), pics(rec["inputs"])
    output = "\n\n".join(r["output"] for r in rec["runs"])
    for r in rec["evidence"]:   # small text results are part of what came out
        f = folder / r.get("file", "")
        if r.get("file") and f.suffix.lower() in (".txt", ".md", ".csv", ".json", ".log"):
            output += f"\n\n{r['name']}:\n" + f.read_text(encoding="utf-8", errors="replace")[:3000]
    if not results and not (always and output.strip()):
        return None
    ms, private = council.may_see_files(council.members())
    size, n = len(asked) + len(check) + min(len(output), 6000), min(council.MAX_PICTURES, len(results) + len(inputs[:2]))
    about = "\n".join([str(rec.get("what_was_run") or ""), *(f"- {m}" for m in rec.get("measures") or [])])
    ms, costly = council.within_cap(ms, size, n)
    if not ms:
        return None
    card = _left({"kind": "judge", "question": f"Is this good enough? {asked}", "estimate": council.estimate(ms, size, n),
                  "pictures": [Path(p).relative_to(folder).as_posix() for p in (*inputs[:2], *results)][:council.MAX_PICTURES]}, costly, private)
    try:
        card_id, j = await _sit(session, ms, card, lambda record: council.judge(asked, check, results, inputs, output, record=record, ms=ms,
                                                                                          about=about))
    except Exception:  # noqa: BLE001  (the work goes on without the council's opinion)
        log.exception("the council could not judge %s", topic)
        return None
    if not j["votes"]:
        session.hub.update(slug, card_id, status="failed", failed=j["failed"], error="No member could answer.")
        return None
    session.hub.update(slug, card_id, status="done", **{k: j[k] for k in ("votes", "yes", "no", "good", "agreement", "failed", "cost")})
    council.save(slug, {"id": card_id, "kind": "judge", "topic": topic, "question": card["question"], "proof": rec["id"],
                        **{k: j[k] for k in ("votes", "yes", "no", "good", "agreement", "cost", "members")}})
    return {"id": card_id, **{k: j[k] for k in ("votes", "yes", "no", "good", "agreement", "cost")}}


def make(session: "Session") -> dict:
    slug = session.slug

    @tool("ask_council", "Ask the council about a big decision: Claude models in different roles and other models answer on their "
          "own, review each other anonymously, and you get everything back to decide as chairman. Write your own answer first "
          "(your_answer). context: the facts they need (they see no files). scout_report: the Scout's findings if any. topic: "
          "\"architecture\", \"tests\" or \"REQ-n\" when the app asked for it, else empty.",
          {"question": str, "context": str, "your_answer": str, "scout_report": str, "topic": str})
    async def ask_council(args):
        q, context, mine = (str(args.get(k) or "").strip() for k in ("question", "context", "your_answer"))
        if not q or not mine:
            return text("Give the question and your own answer first (your_answer).", True)
        topic = str(args.get("topic") or "").strip() or ("architecture" if session.persona == "Mat" else "")
        ms, costly = council.within_cap(council.members(), len(context) + len(q))
        if not ms:
            return text("Nobody can sit on the council right now (see Settings > Council). Decide yourself and tell the user.")
        card = _left({"kind": "decision", "question": q[:2000], "estimate": council.estimate(ms, len(context) + len(q))}, costly, [])
        card_id, r = await _sit(session, ms, card, lambda record: council.run(
            q[:2000], context, mine, session.persona, str(args.get("scout_report") or ""), record=record, ms=ms))
        answered = any(o["who"] in r["members"] for o in r["opinions"])
        keys = ("opinions", "reviews", "scores", "ranked", "agreement", "failed", "cost")
        session.hub.update(slug, card_id, status="done" if answered else "failed", **{k: r[k] for k in keys},
                           **({} if answered else {"error": "No member could answer."}))
        if topic and topic != "architecture":
            council.note_result(slug, topic, True)   # asked: the team may try again
        if not answered:
            if topic == "architecture":   # never stop the project because the council is away
                council.save(slug, {"id": card_id, "topic": topic, "question": q[:500], "opinions": [], "agreement": "No member could answer.",
                                    "decision": mine[:600], "reason": "The council could not be reached.", "decided_by": session.persona})
            return text("No council member could answer: " + "; ".join(f"{f['who']}: {f.get('error', '')}" for f in r["failed"])
                        + ". Decide yourself and tell the user.")
        council.save(slug, {"id": card_id, "kind": "decision", "topic": topic, "question": q[:500], "agreement": r["agreement"],
                            "cost": r["cost"], "members": r["members"], "scores": r["scores"],
                            "opinions": [{"who": o["who"], "answer": o["answer"][:3000]} for o in r["opinions"]]})
        return text(council.for_chairman({**r, "id": card_id}))

    @tool("council_decision", "Chairman (Fred or Mat): save what you decided after the council answered, in plain words for the user. "
          "id = the council id; decision; reason (also why you did not follow a member who disagreed). After a vote on a real "
          "result: decision must start with \"good enough\" or \"not good enough\".", {"id": str, "decision": str, "reason": str})
    async def council_decision(args):
        rec_id, decision, reason = (" ".join(str(args.get(k) or "").split()) for k in ("id", "decision", "reason"))
        rec = next((r for r in council.log(slug) if r["id"] == rec_id), None)
        judged = bool(rec and rec.get("votes"))
        if judged and not decision.lower().startswith(("good enough", "not good enough")):
            return text("Start the decision with \"good enough\" or \"not good enough\".", True)
        try:
            rec = council.decide(slug, rec_id, decision, reason, session.persona)
        except ValueError as e:
            return text(str(e), True)
        session.hub.update(slug, rec_id, decision=rec["decision"], reason=rec["reason"], decided_by=session.persona)
        if judged and proof.council_overruled(slug, rec["topic"], rec["proof"], decision.lower().startswith("good enough"), reason):
            session.hub.publish(slug, {"type": "docs_changed", "transient": True})
        return text("Saved with the project (reports/COUNCIL.md). Continue.")

    return {"ask_council": ask_council, "council_decision": council_decision}
