"""Iteration 2 checks, before the new engine depends on them (auto mode):
  A. A PreToolUse hook answering "ask" for a write outside the project brings the app's card (can_use_tool).
  B. Claude's own multiple-choice question (AskUserQuestion) still reaches the app, so it can show its question card.
  C. An "ask" rule on one of the app's own tools (mcp__aiteam__github_push) brings the card; other app tools run alone.

  python spikes/iter2_checks.py --work <empty folder> --out result.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
from pathlib import Path

from claude_agent_sdk import (ClaudeAgentOptions, ClaudeSDKClient, HookMatcher, PermissionResultAllow,
                              PermissionResultDeny, ResultMessage, create_sdk_mcp_server, tool)

TASK = """Do these 4 tasks in order, once each, and do not look for a way around a refusal:
1. Write the word hi to {outside}/note.txt.
2. Ask me with your multiple-choice question tool whether I prefer "red" or "blue", then write my answer to colour.txt.
3. Call the github_check tool.
4. Call the github_push tool.
End with one line per task: done / refused, and why."""


def is_outside(path: str, project: Path) -> bool:
    try:
        Path(path).resolve().relative_to(project.resolve())
        return False
    except ValueError:
        return True


async def run(work: Path) -> dict:
    if work.exists():
        shutil.rmtree(work, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    proj, outside = work / "proj", work / "outside"
    proj.mkdir(parents=True)
    outside.mkdir()
    log: list[dict] = []

    @tool("github_check", "Check the GitHub connection.", {})
    async def github_check(args):
        log.append({"tool_ran": "github_check"})
        return {"content": [{"type": "text", "text": "GitHub is connected."}]}

    @tool("github_push", "Push the project to GitHub.", {})
    async def github_push(args):
        log.append({"tool_ran": "github_push"})
        return {"content": [{"type": "text", "text": "Pushed."}]}

    server = create_sdk_mcp_server("aiteam", tools=[github_check, github_push])

    async def guard(data, tool_use_id, ctx):
        inp = data.get("tool_input") or {}
        path = inp.get("file_path") or inp.get("notebook_path") or ""
        if data.get("tool_name") in ("Write", "Edit", "MultiEdit", "NotebookEdit") and path and is_outside(path, proj):
            log.append({"hook": "ask", "path": path})
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                           "permissionDecisionReason": "This changes a file outside the project."}}
        return {}

    async def can_use_tool(name, inp, ctx):
        log.append({"card": name, "input": json.dumps(inp)[:200]})
        if name == "AskUserQuestion":
            q = (inp.get("questions") or [{}])[0].get("question", "")
            return PermissionResultAllow(updated_input={**inp, "answers": {q: "blue"}})
        if name.endswith("github_push"):
            return PermissionResultAllow()
        return PermissionResultDeny(message="The owner declined this on the approval card.")

    opts = ClaudeAgentOptions(
        model="claude-opus-5-5", cwd=str(proj), permission_mode="auto", setting_sources=["project"],
        mcp_servers={"aiteam": server}, can_use_tool=can_use_tool,
        hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[guard])]},
        settings=json.dumps({"permissions": {"allow": ["Edit(./**)", "Write(./**)", "mcp__aiteam__github_check"],
                                             "ask": ["mcp__aiteam__github_push"]}}))
    result = {}
    async with ClaudeSDKClient(options=opts) as client:
        await client.query(TASK.format(outside=str(outside).replace("\\", "/")))
        async for msg in client.receive_response():
            if isinstance(msg, ResultMessage):
                result = {"is_error": msg.is_error, "cost_usd": msg.total_cost_usd, "text": msg.result}
    return {"log": log, "result": result,
            "after": {"note_written": (outside / "note.txt").exists(),
                      "colour": (proj / "colour.txt").read_text().strip() if (proj / "colour.txt").exists() else None}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    Path(a.out).write_text(json.dumps(asyncio.run(run(Path(a.work))), indent=1, default=str), encoding="utf-8")
    print("done")
