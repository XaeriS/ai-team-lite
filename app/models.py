"""Claude models for the team, who uses which, and the price list used for cost estimates.

Only Claude models can drive the engine that edits files and runs commands (Fred, Mat, Developer, Tester,
Reviewer). Claude picks the model for each step; other brains (brains.py) only sit on the council.
"""
from __future__ import annotations

import time

from . import settings

CLAUDE = {
    "opus": {"id": "claude-opus-5-5", "label": "Claude Opus 5.5", "rank": 3,
             "good_for": "the hardest thinking: architecture, tricky debugging, big refactors"},
    "sonnet": {"id": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5", "rank": 2,
               "good_for": "everyday coding, testing and planning"},
    "haiku": {"id": "claude-haiku-5-5", "label": "Claude Haiku 5.5", "rank": 1,
              "good_for": "simple, quick steps: small fixes, re-running tests, checks, summaries"},
}
ROLES = ["Fred", "Mat", "Developer", "Tester", "Reviewer"]
# V2-1 (owner, 2026-12-17): the most capable model for the lead, the builder, the reviewer and the challenger
AUTO_DEFAULTS = {"Fred": "opus", "Mat": "opus", "Developer": "opus", "Tester": "sonnet", "Reviewer": "opus",
                 "Challenger": "opus", "Scout": "sonnet"}
WORKER_KEYS = {"developer": "Developer", "tester": "Tester", "reviewer": "Reviewer"}

# USD per million tokens: input, output, cache read, cache write. Checked 2026-10-10 against the providers'
# published prices (Claude: platform.claude.com pricing page; Gemini: published API rates).
PRICES_CHECKED = "2026-10-10"
DEFAULT_PRICES = {
    "claude-opus-5-5": {"in": 4.0, "out": 20.0, "cache_read": 0.20, "cache_write": 5.0},
    "claude-sonnet-5-5": {"in": 2.0, "out": 10.0, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "cache_read": 0.01, "cache_write": 0.125},
    "gemini:gemini-2.5-flash": {"in": 0.30, "out": 2.50, "cache_read": 0.0, "cache_write": 0.0},
    "gemini:gemini-2.5-flash-lite": {"in": 0.10, "out": 0.40, "cache_read": 0.0, "cache_write": 0.0},
    # these names move to the newest model, so the price is a guess from the last one seen (2026-12-19), not a promise
    "gemini:gemini-pro-latest": {"in": 2.0, "out": 12.0, "cache_read": 0.20, "cache_write": 0.0},
    "gemini:gemini-flash-latest": {"in": 0.75, "out": 3.75, "cache_read": 0.075, "cache_write": 0.0},
    "ollama:*": {"in": 0.0, "out": 0.0, "cache_read": 0.0, "cache_write": 0.0},
}


def nearest(alias: str | None) -> str:
    """A Claude model alias from a name ("sonnet", "claude-sonnet-5-5"...); unknown names fall back to Sonnet."""
    alias = (alias or "").lower()
    return next((k for k in CLAUDE if k in alias), "sonnet")


def for_role(role: str) -> str:
    """The model a role starts with. Fred picks another one per brief when a step needs it."""
    return AUTO_DEFAULTS.get(role, "sonnet")


def model_id(alias: str) -> str:
    return CLAUDE[nearest(alias)]["id"]


def guide() -> str:
    """Instructions for Fred about which model to give each brief."""
    return "\n".join([
        "- Claude models: " + ", ".join(f'"{k}" ({v["good_for"]})' for k, v in CLAUDE.items()) + ".",
        "- Defaults: Developer " f'"{for_role("Developer")}", Tester "{for_role("Tester")}", Reviewer '
        f'"{for_role("Reviewer")}". Keep them: quality first. Only a purely mechanical step (re-running a check, '
        "renaming) may go to a cheaper model with the Agent tool's model parameter.",
    ])


# ---------------------------------------------------------------------------- prices and cost
_PRICES: tuple[float, dict] = (0.0, {})


def prices() -> dict:
    """The price table. Kept for 5 seconds: a cost estimate asks for it once per usage line, thousands of times
    on a long project, and reading the settings file each time made opening a project slow on Windows (L59)."""
    global _PRICES
    now = time.monotonic()
    if now - _PRICES[0] > 5 or not _PRICES[1]:
        _PRICES = (now, {**DEFAULT_PRICES, **(settings.load().get("prices") or {})})
    return _PRICES[1]


def forget_prices() -> None:
    global _PRICES
    _PRICES = (0.0, {})


def price_for(model: str) -> dict | None:
    if not model:
        return None
    table = prices()
    if model in table:
        return table[model]
    provider = model.split(":", 1)[0] if ":" in model else ""
    if provider and f"{provider}:*" in table:
        return table[f"{provider}:*"]
    keys = sorted((k for k in table if model.startswith(k.rstrip("*")) or k in model), key=len, reverse=True)
    return table[keys[0]] if keys else None


def cost(row: dict) -> float | None:
    p = price_for(row.get("model") or "")
    if p is None:
        return None
    return (row.get("in", 0) * p["in"] + row.get("out", 0) * p["out"] + row.get("cache_read", 0) * p["cache_read"]
            + row.get("cache_write", 0) * p["cache_write"]) / 1_000_000


def label(model: str) -> str:
    for k, v in CLAUDE.items():
        if v["id"] in model or model == k:
            return v["label"]
    if ":" in model:
        provider, name = model.split(":", 1)
        return {"gemini": "Gemini", "ollama": "Ollama"}.get(provider, provider) + " · " + name
    return model or "Unknown model"
