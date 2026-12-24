"""Projects AI Team Lite knows about but cannot open (item 66, V2-10): list them, reload them, follow a folder that
moved, or remove them from the list. Uses the project list kept by app/projects.py."""
from __future__ import annotations

import json
from pathlib import Path

from . import projects, safefile, settings
from .projects import META


def broken() -> list[dict]:
    """Projects AI Team Lite knows about but cannot open (item 66), so they can still be reloaded or removed."""
    out = []
    for slug, other in projects.external().items():
        folder = Path(other)
        f = folder / META / "project.json"
        if not folder.exists():
            reason = "Its folder was not found (moved, renamed, deleted, or on a drive that is not connected)."
        elif not f.exists():
            reason = "Its AI Team Lite record (.aiteam folder) is missing."
        else:
            try:
                json.loads(f.read_text(encoding="utf-8"))
                continue
            except (OSError, ValueError):
                reason = "Its AI Team Lite record is damaged."
        out.append({"slug": slug, "name": folder.name or slug, "path": str(folder), "reason": reason,
                    "folder_exists": folder.exists()})
    for slug, k in projects.known().items():   # V2-10: a project of the projects folder whose own folder disappeared
        if slug not in projects.external() and projects.valid_slug(slug) and not Path(k["path"]).exists()                 and not projects.project_dir(slug).exists():
            out.append({"slug": slug, "name": k.get("name") or slug, "path": k["path"], "folder_exists": False,
                        "reason": "Its folder was not found (moved, renamed, deleted, or on a drive that is not connected)."})
    ws = settings.workspace()
    for d in ws.iterdir() if ws.exists() else []:
        if d.name in projects.external() or not projects.valid_slug(d.name) or not (d / META / "project.json").exists():
            continue
        if projects.load(d.name) is None:
            out.append({"slug": d.name, "name": d.name, "path": str(d), "reason": "Its AI Team Lite record is damaged.",
                        "folder_exists": True})
    return out


def forget_broken(slug: str) -> None:
    """Remove a project that cannot be opened from AI Team Lite's list. Nothing on disk is touched."""
    projects._forget_known(slug)
    reg = projects.external()
    if slug in reg:
        reg.pop(slug)
        projects._save_external(reg)
        return
    f = settings.workspace() / slug / META / "project.json"
    if f.exists():  # damaged record inside the projects folder: set it aside so the folder is ignored
        f.replace(f.with_suffix(".damaged"))


def moved_to(slug: str, folder: str) -> dict | None:
    """V2-10: the user points to where a project's folder is now. The same project (same id, made at the same moment)
    simply continues there, with its approvals and settings; None when that folder holds something else."""
    if not folder or not any(b["slug"] == slug for b in broken()):
        return None
    target = Path(folder).expanduser().resolve()
    was, rec = projects.known().get(slug) or {}, safefile.read_json(target / META / "project.json")
    if not (was.get("created") and isinstance(rec, dict) and rec.get("slug") == slug and rec.get("created") == was["created"]):
        return None
    reg = projects.external()
    reg.pop(slug, None)
    if not (target.parent == settings.workspace().resolve() and target.name == slug):
        reg[slug] = str(target)
    projects._save_external(reg)
    p = projects.load(slug)
    projects._remember([p])
    return p


def reload_broken(slug: str, folder: str = "") -> dict:
    """Reload a project that cannot be opened, from its folder or from the folder it was moved to."""
    item = next((b for b in broken() if b["slug"] == slug), None)
    if not item:
        raise ValueError("This project opens normally.")
    target = Path(folder or item["path"]).expanduser()
    if not target.is_dir():
        raise ValueError("That folder does not exist. Choose the folder where the project is now.")
    f = target / META / "project.json"
    if f.exists():
        try:
            json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            f.replace(f.with_suffix(".damaged"))  # start a fresh record; the files and docs are re-read
    reg = projects.external()
    if slug in reg:
        reg.pop(slug)
        projects._save_external(reg)
    projects._forget_known(slug)
    return projects.create_from_folder(str(target))
