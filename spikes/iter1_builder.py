"""Iteration 1 spike, part 2: the v2 team setup works through the engine.

Checks: a lead (Opus) hands one task to a "builder" sub-agent (Opus, high effort, no turn limit); a project skill in
.claude/skills is found and used; the result reports tokens per model, so the Usage window can show who did the work.

  python spikes/iter1_builder.py --work <empty folder> --out result.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import time
from pathlib import Path

from claude_agent_sdk import (AgentDefinition, AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, ResultMessage,
                              SystemMessage, ToolUseBlock)

SKILL = """---
name: proof-record
description: Use when a requirement is finished, to record the real proof of it in reports/proof/.
---
Write reports/proof/<requirement>/proof.json with: requirement, what was run (the exact command), the real output,
and a one-line verdict "meets the check" or "does not meet the check". Never use a fake or a mock as the proof.
"""

LEAD = ("You are Fred, the project manager. You never edit files yourself. Hand every build task to the builder "
        "sub-agent with a short brief, then report back in two lines.")
BUILDER = ("You are the builder. Do the task in the brief completely: code, a real run that proves it, and the "
           "proof record (use the proof-record skill).")
TASK = ("REQ-1: When I run `python slug.py \"Hello World!\"`, then it prints `hello-world`. "
        "Get it built and proven by the builder.")


async def run(work: Path) -> dict:
    if work.exists():
        shutil.rmtree(work, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    skill = work / ".claude" / "skills" / "proof-record" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(SKILL)
    calls: list[dict] = []
    opts = ClaudeAgentOptions(
        model="claude-opus-5-5", cwd=str(work), permission_mode="auto", setting_sources=["project"],
        system_prompt={"type": "preset", "preset": "claude_code", "append": LEAD},
        agents={"builder": AgentDefinition(description="Builds and proves one task from Fred's brief.",
                                           prompt=BUILDER, model="opus", effort="high")},
        settings=json.dumps({"permissions": {"allow": ["Edit(./**)", "Write(./**)"]}}))
    t0, init, result = time.time(), {}, {}
    async with ClaudeSDKClient(options=opts) as client:
        await client.query(TASK)
        async for msg in client.receive_response():
            if isinstance(msg, SystemMessage) and msg.subtype == "init":
                init = {k: msg.data.get(k) for k in ("permissionMode", "model", "skills", "agents")}
            if isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, ToolUseBlock):
                        calls.append({"by": "sub-agent" if msg.parent_tool_use_id else "lead", "tool": b.name,
                                      "input": json.dumps(b.input)[:160]})
            if isinstance(msg, ResultMessage):
                result = {"is_error": msg.is_error, "turns": msg.num_turns, "cost_usd": msg.total_cost_usd,
                          "usage": msg.usage, "model_usage": getattr(msg, "model_usage", None), "text": msg.result}
    proof = list(work.glob("reports/proof/**/proof.json"))
    return {"seconds": round(time.time() - t0), "init": init, "calls": calls, "result": result,
            "after": {"slug_py": (work / "slug.py").exists(), "proof_files": [str(p.relative_to(work)) for p in proof],
                      "proof": proof[0].read_text()[:600] if proof else None}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = asyncio.run(run(Path(a.work)))
    Path(a.out).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("done")
