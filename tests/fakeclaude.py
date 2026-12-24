"""A stand-in for ClaudeSDKClient that plays scripted turns, including real calls into the app's
permission callback and custom tools, so the whole app can be tested without an API key."""
from __future__ import annotations

import asyncio
import itertools
import json
import re
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

_ids = itertools.count(1)


def say(text, parent=None):
    return AssistantMessage(content=[TextBlock(text)], model="claude-sonnet-5-5", parent_tool_use_id=parent,
                            usage={"input_tokens": 1200, "output_tokens": 300}, message_id=f"m{next(_ids)}")


class FakeClient:
    """script(turn_index, prompt, client) -> async generator of SDK messages."""

    instances: list["FakeClient"] = []

    def __init__(self, options, script):
        self.options = options
        self.script = script
        self.prompts: list[str] = []
        self.queue: asyncio.Queue = asyncio.Queue()
        self.connected = False
        self.interrupted = False
        self.permission_log: list[tuple[str, str]] = []
        self.stopped_tasks: list[str] = []
        FakeClient.instances.append(self)

    async def connect(self):
        self.connected = True

    async def disconnect(self):
        self.connected = False

    async def interrupt(self):
        self.interrupted = True

    async def query(self, prompt):
        self.prompts.append(prompt)

    async def receive_messages(self):
        """Messages the engine sends between turns (a test puts them in .queue)."""
        while True:
            yield await self.queue.get()

    async def stop_task(self, task_id):
        self.stopped_tasks.append(task_id)

    async def receive_response(self):
        yield SystemMessage("init", {"session_id": "sess-1"})
        async for m in self.script(len(self.prompts) - 1, self.prompts[-1], self):
            yield m
        yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                            session_id="sess-1", total_cost_usd=0.01)

    # ---- helpers for scripts --------------------------------------------------------------
    async def use_tool(self, name, inp, parent=None):
        """Ask permission like Claude Code does, then run the tool (custom tools really execute).
        Returns (allowed, result_text, messages_to_yield)."""
        tid = f"tu{next(_ids)}"
        # Like the real engine: the tool-use message arrives BEFORE the permission request
        session = self.options.can_use_tool.__self__
        session.handle(AssistantMessage(content=[ToolUseBlock(tid, name, inp)], model="claude-sonnet-5-5", parent_tool_use_id=parent,
                                        usage={"input_tokens": 2000, "output_tokens": 400}, message_id=f"m{tid}"))
        msgs = []
        ctx = type("Ctx", (), {"agent_id": "a1" if parent else None, "title": None, "description": None})()
        verdict = await self.engine_verdict(name, inp, agent_id="a1" if parent else None)
        if verdict == "ask":
            decision = await self.options.can_use_tool(name, inp, ctx)
        elif verdict == "allow":
            decision = PermissionResultAllow()
        else:
            decision = PermissionResultDeny(message=verdict.removeprefix("deny:"))
        allowed = isinstance(decision, PermissionResultAllow)
        self.permission_log.append((name, "allow" if allowed else "deny"))
        result = getattr(decision, "message", "")
        if allowed and name.startswith("mcp__aiteam__"):
            out = await session.tool_handlers[name.removeprefix("mcp__aiteam__")](inp)
            result = out["content"][0]["text"]
        elif allowed:
            result = "ok"
        msgs.append(UserMessage(content=[ToolResultBlock(tid, result, is_error=not allowed)]))
        return allowed, result, msgs, tid

    async def engine_verdict(self, name, inp, agent_id=None) -> str:
        """What Claude's engine does before it asks the app (V2-6), simplified: the PreToolUse hooks, then the
        deny / ask / allow rules from the settings, then the mode (auto mode's safety model is taken as "allow").
        Returns "allow", "ask" or "deny:<message>"."""
        for matcher in (self.options.hooks or {}).get("PreToolUse", []):
            for hook in matcher.hooks:
                out = (await hook({"tool_name": name, "tool_input": inp, **({"agent_id": agent_id} if agent_id else {})}, None, None) or {}).get("hookSpecificOutput") or {}
                d = out.get("permissionDecision")
                if out.get("updatedInput"):
                    inp.clear()
                    inp.update(out["updatedInput"])
                if d == "allow":
                    return "allow"
                if d == "deny":
                    return "deny:" + str(out.get("permissionDecisionReason") or "")
                if d == "ask":
                    return "ask"
        perms = json.loads(self.options.settings or "{}").get("permissions", {})
        for kind in ("deny", "ask", "allow"):
            if any(rule_matches(r, name, inp, self.options.cwd) for r in perms.get(kind, [])):
                return "deny:denied by a rule" if kind == "deny" else kind
        return "allow" if self.options.permission_mode == "auto" else "ask"


def rule_matches(rule: str, name: str, inp: dict, cwd) -> bool:
    """The engine's permission-rule syntax, as far as the app's rules use it."""
    m = re.fullmatch(r"([\w-]+)(?:\((.*)\))?", rule)
    if not m:
        return False
    tool, spec = m.group(1), m.group(2)
    if spec is None:
        return name == tool or (tool.startswith("mcp__") and tool.count("__") == 1 and name.startswith(tool + "__"))
    if name != tool:
        return False
    if spec.endswith(":*"):
        return " ".join(str(inp.get("command") or "").split()).lower().startswith(spec[:-2].lower())
    path = str(inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "")
    if not path:
        return False
    if not spec.endswith("**") or not spec.startswith(("./", "//")):
        return False
    folder = spec[2:-2].rstrip("/")   # "./**" -> "", "//C:/x/**" -> "C:/x"
    if spec.startswith("//") and not re.match(r"[A-Za-z]:", folder):
        folder = "/" + folder   # "//tmp/x/**" is the absolute path /tmp/x (no drive letter on Linux)
    base = (Path(cwd) / folder) if spec.startswith("./") else Path(folder)
    try:
        Path(path if Path(path).is_absolute() else Path(cwd) / path).resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False
