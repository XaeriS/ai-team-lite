"""Plain-English "what this does" for every approval card (bug #7, V2-6).

This is the app's own check, so a risk level is always shown even if Fred forgets to explain. Fred's own
explanation and (optionally) a free brain's explanation are shown next to it.
"""
from __future__ import annotations

from pathlib import Path

from .engine_const import SHELLS


HIGH, MEDIUM, LOW = "high", "medium", "low"


def _n(count: int) -> str:
    return f"{count} line" if count == 1 else f"{count} lines"


def _lines(text) -> int:
    return len(str(text or "").splitlines())


def _line_counts(tool: str, inp: dict, path: str) -> tuple[int, int]:
    """(lines added, lines removed) by this change."""
    if tool == "Write":
        old = 0
        try:
            if Path(path).is_file():
                old = sum(1 for _ in open(path, encoding="utf-8", errors="ignore"))
        except OSError:
            pass
        return _lines(inp.get("content")), old
    edits = inp.get("edits") if tool == "MultiEdit" else [inp]
    edits = [e for e in (edits or []) if isinstance(e, dict)]
    return (sum(_lines(e.get("new_string") or e.get("new_source")) for e in edits),
            sum(_lines(e.get("old_string")) for e in edits))


def _rel(path: str, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return path


def explain(tool: str, inp: dict, root: Path, inside_project) -> dict:
    """Return {"what": str, "risk": low|medium|high, "risk_reason": str}. Wording only: whether a card is shown is
    decided by Claude's engine and app/rules.py (V2-6); the card's risk then comes from the rule that asked."""
    if tool in SHELLS:
        said = str(inp.get("description") or "").strip()
        return {"what": (said.rstrip(".") + "." if said else "Runs the command shown below.") +
                " Read the exact command below before you approve.", "risk": MEDIUM,
                "risk_reason": "It runs a command on your PC."}
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        rel = _rel(path, root)
        inside = inside_project(path)
        exists = Path(path).exists()
        if not inside:
            return {"what": f"{'Changes' if exists else 'Creates'} {path} (outside the project folder).", "risk": HIGH,
                    "risk_reason": "It changes a file that does not belong to this project."}
        add, rem = _line_counts(tool, inp, path)
        counts = f"Adds {_n(add)} and removes {_n(rem)}" if rem else f"Adds {_n(add)}"
        if tool == "Write" and exists:
            return {"what": f"Replaces the whole file {rel} ({_n(rem)} today) with a new version. {counts}.", "risk": MEDIUM,
                    "risk_reason": "The old content is overwritten (recoverable from Git if the project is saved there)."}
        if tool == "Write":
            return {"what": f"Creates a new file {rel}. {counts}.", "risk": LOW, "risk_reason": "It only adds a file inside the project."}
        return {"what": f"{counts} in {rel}.", "risk": LOW, "risk_reason": "A small change inside the project; easy to undo."}
    if tool in ("Agent", "Task"):
        return {"what": "Starts a worker agent with the brief shown below.", "risk": LOW,
                "risk_reason": "The worker's own actions still follow the approval rules."}
    if tool == "mcp__aiteam__github_create_repo":
        private = inp.get("private", True)
        return {"what": f"Creates a {'private' if private else 'PUBLIC'} repository on your GitHub account.",
                "risk": LOW if private else MEDIUM,
                "risk_reason": "Private: only you can see it." if private else "Public: anyone on the internet can see the code."}
    if tool == "mcp__aiteam__github_push":
        return {"what": "Uploads the current project files to its GitHub repository.", "risk": MEDIUM,
                "risk_reason": "Make sure no passwords or private data are in the files."}
    if tool == "mcp__aiteam__github_release":
        return {"what": "Publishes the installer of this version on the project's GitHub repository.", "risk": MEDIUM,
                "risk_reason": "Anyone who can see the repository can download it (public repository: anyone)."}
    if tool == "mcp__aiteam__launch_for_user":
        return {"what": f"Starts your app ({inp.get('command', '')}) so you can try it.", "risk": LOW,
                "risk_reason": "It runs the project's own program with your user rights."}
    if tool == "mcp__aiteam__take_screenshot":
        return {"what": "Starts the app briefly to take a picture of it, then closes it.", "risk": LOW,
                "risk_reason": "Runs the project's own program for a few seconds."}
    return {"what": f"Uses the tool '{tool}'.", "risk": MEDIUM, "risk_reason": "The app does not know this action; check the details."}
