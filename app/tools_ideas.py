"""Fred's tool in the Ideas chat (REQ-31): save his review of one inbox idea.

make(session) returns this group's tools by name; app/tools.py puts the groups together (L46)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from claude_agent_sdk import tool

from . import features
from .tools_common import text

if TYPE_CHECKING:
    from .session import Session


def make(session: "Session") -> dict:

    @tool("record_idea_review", "Ideas chat: save your review of ONE inbox idea. id = the idea's id the app gave you; "
          "recommendation = do-it | simpler | drop; text = your reasons in a few plain sentences (for simpler, "
          "say which simpler way). The idea becomes 'reviewed'; the user still decides.",
          {"id": str, "recommendation": str, "text": str})
    async def record_idea_review(args):
        try:
            item = await session.run_blocking(features.record_idea_review, str(args.get("id") or ""),
                                              str(args.get("recommendation") or "").strip().lower(),
                                              str(args.get("text") or ""))
        except ValueError as e:   # answered to Fred in plain words, nothing saved
            return text(f"Not saved: {e}", True)
        return text(f"Review saved for \"{item['title']}\" ({item['challenge']['recommendation']}). "
                    "The user decides on the Ideas page.")

    return {"record_idea_review": record_idea_review}
