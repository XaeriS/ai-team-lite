"""Asking the user: approval cards, questions, and the check every tool call goes through.

Part of a Session (app/session.py), kept in its own file so each file has one job (L46)."""
from __future__ import annotations

import asyncio
import hashlib
import json
import threading
import time
from typing import Any
import uuid

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

from . import engine_const as const, github, iterations, models, open_cards, projects, risk, rules, scorecard, timeline
from .engine_text import approval_card, interrupted_text


def worker_input(tool_input: dict) -> dict | None:
    """A worker launch as the app wants it, or None when it already is: the app follows each worker until it reports
    back, so workers always run in the foreground; the model is the one Fred chose or the role's default (V2-1).
    Applied by the guard hook (most launches never reach a card in auto mode) and again when a card approves one."""
    inp = dict(tool_input or {})
    role = models.WORKER_KEYS.get(str(inp.get("subagent_type", "")))
    changes = {"run_in_background": False}
    if role:
        changes["model"] = models.nearest(inp.get("model") or models.for_role(role))
    return {**inp, **changes} if any(inp.get(k) != v for k, v in changes.items()) else None


def action_key(tool_name: str, tool_input: dict) -> str:
    """One exact action. A command is its text (the agent words its description differently each time)."""
    what = {"command": tool_input.get("command")} if tool_name in rules.SHELLS else tool_input
    return hashlib.sha256((tool_name + json.dumps(what, sort_keys=True, default=str)).encode()).hexdigest()


class ApprovalsMixin:
    async def ask_user(self, kind: str, payload: dict) -> dict:
        """Show an interactive card and wait for the user's answer."""
        item_id = uuid.uuid4().hex[:12]
        fut = asyncio.get_running_loop().create_future()
        if kind == "approval" and payload.get("grant"):
            open_cards.keep(item_id, self.slug, payload)   # F-25: what it approves, kept by the app, not in the chat
        # the card is in the chat before it counts as waiting (anyone who sees it pending finds it in the history);
        # an answer arriving in between waits for this lock in engine.respond, so it still reaches this card
        with self.engine._send_lock:
            self.hub.publish(self.slug, {"type": kind, "id": item_id, "status": "pending", **payload})
            self.engine.pending[item_id] = (fut, self.slug, kind)
        self.hub.publish(self.slug, {"type": "project_list", "transient": True})
        self.engine.notify("card", slug=self.slug, item_id=item_id, kind=kind, payload=payload)
        # while this project waits for the user, its working slot goes to the next work in the master plan
        threading.Thread(target=self.engine._start_next, daemon=True).start()
        asked = time.time()
        answer: dict = {}
        try:
            answer = await fut
            return answer
        except asyncio.CancelledError:
            if not self.engine.closing:   # V2-6: the app is closing: the card can be answered after the restart
                self.hub.update(self.slug, item_id, status="cancelled")
            return {"cancelled": True}
        finally:
            self.engine.pending.pop(item_id, None)
            # council 7104f2dd: tell the window now that nobody waits, or it shows "has a question" / "Needs you"
            # until its next 12-second check
            self.hub.publish(self.slug, {"type": "team", "team": self.team_snapshot(), "transient": True})
            self.hub.publish(self.slug, {"type": "project_list", "transient": True})
            if answer or not self.engine.closing:   # V2-8: closing the app is no answer, the phone keeps the card
                open_cards.drop(item_id)
                self.engine.notify("answered", slug=self.slug, item_id=item_id, via=answer.get("via"),
                                   outcome="paused" if answer.get("interrupted") else
                                   "cancelled" if answer.get("cancelled") or not answer else "answered")
            self.last_activity = time.time()
            timeline.record(self.slug, "wait", self.persona, asked, time.time())   # L14: time waiting for you

    async def can_use_tool(self, tool_name: str, tool_input: dict, ctx: Any):
        result = await self._can_use_tool(tool_name, tool_input, ctx)
        if tool_name in const.AGENT_TOOLS and isinstance(result, PermissionResultAllow):
            fixed = worker_input(tool_input or {})
            if fixed is not None:
                result = PermissionResultAllow(updated_input=fixed)
        return result

    async def _ask_user_question(self, tool_input: dict):
        """Claude's built-in multiple-choice question (AskUserQuestion): shown as AI Team Lite's normal question card,
        one card per question, and the answers are handed back the way the engine expects (item 72)."""
        answers = {}
        for q in (tool_input.get("questions") or [])[:4]:
            if not isinstance(q, dict):
                continue
            text = str(q.get("question") or q.get("header") or "").strip()
            opts = [str(o.get("label") if isinstance(o, dict) else o) for o in (q.get("options") or [])][:5]
            hints = [str(o.get("description") or "") for o in (q.get("options") or []) if isinstance(o, dict)][:5]
            card = {"title": text, "options": opts}
            if any(hints):
                card["hints"] = hints
            if q.get("multiSelect"):
                card["note"] = "You can type several answers, separated by commas."
            answer = await self.ask_user("choice", card)
            if answer.get("interrupted") or answer.get("cancelled"):
                return PermissionResultDeny(message=interrupted_text(answer) if answer.get("interrupted") else
                                            "The user closed the question without answering.",
                                            interrupt=bool(answer.get("cancelled")))
            answers[text] = str(answer.get("value") or "").strip() or "(no answer)"
        return PermissionResultAllow(updated_input={**tool_input, "answers": answers})

    async def _can_use_tool(self, tool_name: str, tool_input: dict, ctx: Any):
        """V2-6: the engine calls this only when its rules, auto mode or the guard hook want the user: show a card.
        (Claude's own multiple-choice question arrives here too.)"""
        if tool_name == "AskUserQuestion":
            return await self._ask_user_question(tool_input or {})
        project = projects.load(self.slug) or {}
        from .session import _card_key
        hook_reason = self.ask_reasons.pop(_card_key(tool_name, tool_input or {}), "")
        reason, level = (hook_reason, "high" if "outside" in hook_reason else "medium") if hook_reason \
            else rules.why_asked(tool_name, tool_input or {})
        if tool_name in ("mcp__aiteam__github_push", "mcp__aiteam__github_release") and not (tool_input or {}).get("user_asked_now"):
            wait = iterations.cleanup_before_push(self.slug)   # L70: no card for a push that should wait
            if wait:
                return PermissionResultDeny(message=wait + " If the user explicitly asked to push now, call github_push "
                                            "again with user_asked_now=true.")
        grant = action_key(tool_name, tool_input or {})
        if time.time() - self.grants.pop(grant, 0) < const.GRANT_MINUTES * 60:
            return PermissionResultAllow()   # V2-6: this very action was approved on a card from before a restart
        for ev in self.hub.history(self.slug):   # the same action asked again: the old card gives way to the new one
            rec = self.engine.answerable(ev, self.slug)
            if rec and rec["grant"] == grant:
                open_cards.drop(ev["id"])
                self.hub.update(self.slug, ev["id"], status="expired")
        card = approval_card(tool_name, tool_input or {}, ctx, self.folder)
        card["grant"] = grant
        agent_id = getattr(ctx, "agent_id", None)
        who = self.persona if not agent_id else (self._current_worker() or "A worker agent")
        card["who"] = who
        card.update(risk.explain(tool_name, tool_input or {}, self.folder, lambda p: projects.inside(self.slug, p)))
        card["reason"] = f"it asks because {reason}"
        card["risk"], card["risk_reason"] = level, f"It asks you because {reason}."
        if tool_name == "mcp__aiteam__github_push":   # M-2: say where the files really go
            dest = github.origin_url(self.folder) or project.get("github_clone") or project.get("github_repo") or ""
            if dest:
                card["what"] = f"{card.get('what', '')} Destination: {dest}".strip()
        if tool_name == "mcp__aiteam__github_push":   # L49: red points of the scorecard are shown, not blocking
            warn = scorecard.push_warning(self.slug)
            if warn:
                card["quality"] = warn
        said = (self.says_for_tool.pop(who, "") or self.last_text.pop(who, "")).strip()
        if said:
            card["says"] = said[-700:]
        self.set_role(who, status="question", last=f"waiting for your approval: {card['title'].lower()}")
        answer = await self.ask_user("approval", card)
        self.set_role(who, status="working")   # L27: approved or not, the agent carries on (it was shown idle before)
        if answer.get("interrupted"):
            return PermissionResultDeny(message=interrupted_text(answer))
        if answer.get("approved"):
            return PermissionResultAllow()
        note = (answer.get("note") or "").strip()
        msg = "The user declined this action." + (f" Their note: {note}" if note else "") + \
              " Do not retry it. Ask the user how they would like to proceed."
        return PermissionResultDeny(message=msg, interrupt=bool(answer.get("cancelled")))

    def _current_worker(self) -> str | None:
        return next(reversed(self.agents.values()), None) if self.agents else None
