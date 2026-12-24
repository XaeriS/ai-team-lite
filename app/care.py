"""V2-9 and V2-10: what needs your attention in each project, found when the app starts and every half hour:
a Python environment that does not work, no copy on GitHub, or work older than a day that is only on this PC."""
from __future__ import annotations

import logging
import threading
import time

from . import envs, github, projects, secrets_store

log = logging.getLogger(__name__)
DAY = 24 * 3600
EVERY = 1800
_found: dict[str, list[dict]] = {}
_working: set[str] = set()
_lock = threading.Lock()


def items(slug: str) -> list[dict]:
    """The last result: [{kind, text}] (kind: env | backup). Never slow: the window asks for it all the time."""
    return _found.get(slug, [])


def backup_state(slug: str) -> dict:
    """{copy, repo, clone, files, commits, oldest, muted}: what is only on this PC. No internet needed."""
    p, folder = projects.load(slug) or {}, projects.project_dir(slug)
    origin = github.origin_url(folder)
    saved = str(p.get("github_clone") or "")   # F-26: kept by the app (projects.GUARDED), and only ever on GitHub
    clone = next((u for u in (saved, origin) if github.repo_full_name(u)), "")
    last = (p.get("backup") or {}).get("at")
    return {"copy": bool(clone or origin), "repo": github.repo_full_name(clone), "clone": clone,
            "muted": bool(p.get("backup_muted")), "last": last, **github.unsaved(folder, last or 0)}


def _backup_item(slug: str, p: dict) -> dict | None:
    if p.get("backup_muted") or p.get("hidden") or time.time() - (p.get("created") or 0) < DAY:
        return None
    b = backup_state(slug)
    if not b["copy"]:
        return {"kind": "backup", "text": "No copy on GitHub: this project is only on this PC."} if b["any_work"] else None
    age = time.time() - (b["oldest"] or time.time())
    if age > DAY:
        days = int(age // DAY)
        return {"kind": "backup", "text": f"Work from {f'{days} days' if days > 1 else 'more than a day'} ago is only on this PC."}
    return None


def look(slug: str) -> list[dict]:
    """Check one project now and remember the result."""
    p = projects.load(slug)
    if not p:
        _found.pop(slug, None)
        return []
    out, folder = [], projects.project_dir(slug)
    try:
        env = envs.check(folder)
        if env:
            out.append({"kind": "env", "state": env["kind"], "text": env["text"]})
    except Exception:  # noqa: BLE001  (one odd project must not stop the others)
        log.exception("environment check of %s failed", slug)
    try:
        item = _backup_item(slug, p)
        if item:
            out.append(item)
    except Exception:  # noqa: BLE001
        log.exception("backup check of %s failed", slug)
    _found[slug] = out
    return out


def look_at_all(app) -> None:
    before = dict(_found)
    for p in projects.list_projects():
        if p["slug"] not in _working:
            look(p["slug"])
    if _found != before:
        app.hub.publish(projects.SETUP_SLUG, {"type": "project_list", "transient": True})


def loop(app) -> None:
    """Runs while the app is open."""
    try:
        envs.python()   # set the projects' Python apart right away
    except Exception:  # noqa: BLE001
        log.exception("the projects' Python could not be set apart")
    while True:
        try:
            look_at_all(app)
        except Exception:  # noqa: BLE001
            log.exception("project check failed")
        time.sleep(EVERY)


# ---------------------------------------------------------------------------- the buttons
def details(slug: str) -> dict:
    """For the "Needs attention" window: fresh, with what exactly would be sent and where."""
    found, b = look(slug), backup_state(slug)
    b.update(github=secrets_store.has("github_token"), suggested=slug)
    if b["clone"] and b["github"]:
        try:
            info = github.repo_info(b["repo"])
            b.update(private=info["private"], can_push=info["can_push"])
        except Exception as e:  # noqa: BLE001
            b["error"] = str(e)[:300]
    return {"items": found, "backup": b, "running": slug in _working}


def _claim(app, slug: str) -> None:
    if app.engine.is_busy(slug):
        raise ValueError("The team is working on this project. Try again when it has finished, or pause it first.")
    with _lock:
        if slug in _working:
            raise ValueError("This is already being done.")
        _working.add(slug)


def _in_background(app, slug: str, label: str, work) -> None:
    def run():
        say = lambda text: app.hub.publish(slug, {"type": "notice", "text": text})
        app.engine.begin_long_step(slug, label)
        app.hub.publish(slug, {"type": "project_list", "transient": True})
        try:
            say(work())
        except Exception as e:  # noqa: BLE001
            log.exception("%s failed for %s", label, slug)
            say(f"{label} did not work. {e}")
        finally:
            app.engine.end_long_step(slug)
            look(slug)
            _working.discard(slug)
            app.hub.publish(slug, {"type": "project_list", "transient": True})
    threading.Thread(target=run, name=f"care-{slug}", daemon=True).start()


def repair(app, slug: str) -> None:
    _claim(app, slug)
    _in_background(app, slug, "Repairing the Python environment", lambda: envs.repair(projects.project_dir(slug)))


def back_up(app, slug: str, new_repo: str = "") -> None:
    """Save everything to GitHub: the project's own repository, or a new private one."""
    if not secrets_store.has("github_token"):
        raise ValueError("Connect GitHub first (Settings > Setup & connections).")
    b = backup_state(slug)
    if b["copy"] and not b["clone"]:
        raise ValueError("This folder belongs to a Git server other than GitHub. Save it with the tool you use for that.")
    _claim(app, slug)

    def work() -> str:
        clone, fresh = b["clone"], False
        if not clone:
            name = "".join(c if c.isascii() and c.isalnum() or c in "._-" else "-" for c in new_repo.strip() or slug)[:90]
            repo = github.create_repo(name, True, (projects.load(slug) or {}).get("name", ""))
            projects.update(slug, github_repo=repo["url"], github_clone=repo["clone_url"])
            clone, fresh = repo["clone_url"], True
        at = time.time()
        got = github.back_up(projects.project_dir(slug), clone, fresh)
        projects.update(slug, backup={"at": at, "commit": got["commit"]})
        text = (f"Saved to GitHub: everything in this project is now also in {github.repo_full_name(clone)} "
                f"(branch {github.BACKUP_BRANCH}).")
        if got["left_out"]:
            text += (" Left out, because they look like keys or are too big for GitHub: "
                     f"{', '.join(got['left_out'][:10])}{' and more' if len(got['left_out']) > 10 else ''}.")
        if got["history_too_big"]:
            text += (" It holds everything as it is today, but not the earlier steps: one of them contains a file that is too "
                     f"big for GitHub ({got['history_too_big'][0]}). The earlier steps stay on this PC.")
        return text
    _in_background(app, slug, "Saving the project to GitHub", work)


def mute(slug: str, muted: bool) -> None:
    projects.update(slug, backup_muted=bool(muted))
    look(slug)
