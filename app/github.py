"""Minimal GitHub support with a personal access token: check it, create a repository, push a project."""
from __future__ import annotations

import base64
import json
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import paths, secrets_store

API = "https://api.github.com"


class GitHubError(RuntimeError):
    pass


def _request(method: str, url: str, token: str, body: dict | None = None) -> tuple[dict, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "AI-Team-Lite-App"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"{}"), dict(r.headers)
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("message", "")
        except Exception:
            msg = ""
        raise GitHubError(f"GitHub said {e.code}: {msg or e.reason}") from None
    except urllib.error.URLError as e:
        raise GitHubError(f"Could not reach GitHub: {e.reason}") from None


def token() -> str:
    t = secrets_store.get_secret("github_token")
    if not t:
        raise GitHubError("GitHub is not connected yet (no token saved).")
    return t


def check() -> dict:
    user, headers = _request("GET", f"{API}/user", token())
    scopes = headers.get("X-OAuth-Scopes") or headers.get("x-oauth-scopes") or ""
    return {"login": user.get("login"), "name": user.get("name") or user.get("login"),
            "id": user.get("id"), "scopes": scopes}


def create_repo(name: str, private: bool = True, description: str = "") -> dict:
    repo, _ = _request("POST", f"{API}/user/repos", token(),
                       {"name": name, "private": private, "description": description[:300], "auto_init": False})
    return {"full_name": repo["full_name"], "url": repo["html_url"], "clone_url": repo["clone_url"]}


def repo_full_name(url: str) -> str:
    """'owner/repo' for an https or ssh address on exactly github.com (no password, no port), else ''."""
    u = (url or "").strip()
    m = re.fullmatch(r"git@github\.com:(.+)", u, re.I)       # the short ssh form
    if m:
        path = m.group(1)
    else:
        try:
            s = urllib.parse.urlsplit(u)
            ok = (s.scheme.lower(), s.netloc.lower()) in (("https", "github.com"), ("ssh", "git@github.com"))
        except ValueError:
            return ""
        if not ok or s.query or s.fragment:
            return ""
        path = s.path.lstrip("/")
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+?)(?:\.git)?/?", path)
    return f"{m.group(1)}/{m.group(2)}" if m else ""


def create_issue(repo_full: str, title: str, body: str) -> dict:
    issue, _ = _request("POST", f"{API}/repos/{repo_full}/issues", token(),
                        {"title": title[:200] or "Feedback", "body": body[:8000], "labels": ["feedback"]})
    return {"number": issue.get("number"), "url": issue.get("html_url")}


def list_issues(repo_full: str, since_number: int = 0) -> list[dict]:
    """Open issues labelled 'feedback' (the owner imports these into the feature queue)."""
    items, _ = _request("GET", f"{API}/repos/{repo_full}/issues?state=all&labels=feedback&per_page=100", token())
    out = []
    for it in items if isinstance(items, list) else []:
        if it.get("number", 0) > since_number and "pull_request" not in it:
            out.append({"number": it["number"], "title": it.get("title", ""), "body": it.get("body", "") or "",
                        "author": (it.get("user") or {}).get("login", ""), "url": it.get("html_url", ""),
                        "state": it.get("state", "open")})
    return out


def _git(args: list[str], cwd: Path, extra_config: list[str] | None = None, timeout: int = 180,
         env: dict | None = None, stdin: str | None = None, strip: bool = True) -> str:
    exe = paths.git_exe()
    if not exe:
        raise GitHubError("Git is not available.")
    cfg = list(paths.GIT_SAFE)
    for c in extra_config or []:
        cfg += ["-c", c]
    r = subprocess.run([exe, *cfg, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                       env={**paths.git_env(), **(env or {})}, encoding="utf-8", errors="replace", input=stdin or "",
                       creationflags=0x08000000 if paths.IS_WINDOWS else 0)
    if r.returncode != 0:
        raise GitHubError((r.stderr or r.stdout).strip()[-600:])
    return r.stdout.strip() if strip else r.stdout


SITE = "https://github.com/"   # F-26: the only place files and the token are sent to


def address(clone_url: str) -> str:
    """F-26: the address files go to, built from the repository's name. Anything not on github.com is refused."""
    full = repo_full_name(clone_url)
    if not full:
        raise GitHubError(f"{clone_url or 'This address'} is not a GitHub repository. Nothing was sent.")
    return f"{SITE}{full}.git"


def _auth(login: str) -> list[str]:
    """The token header, for GitHub only (never for another server an address or a redirect points to)."""
    basic = base64.b64encode(f"{login}:{token()}".encode()).decode()
    return [f"http.{SITE}.extraHeader=Authorization: Basic {basic}"]


def _same_repo(a: str, b: str) -> bool:
    return repo_full_name(a).lower() == repo_full_name(b).lower() != ""


def _check_origin(folder: Path, clone_url: str) -> None:
    """M-2: files and the token go only to the recorded repository, never to an address found in the folder's .git."""
    clone_url = address(clone_url)   # F-26: and that repository is on GitHub
    remotes = _git(["remote"], folder).split()
    if "origin" not in remotes:
        _git(["remote", "add", "origin", clone_url], folder)
        return
    # fetch address, push address(es) and every address of the remote: all must be the recorded repository
    seen = [_git(["remote", "get-url", "origin"], folder)]
    for extra in (["--push", "--all"], ["--all"]):
        seen += _git(["remote", "get-url", *extra, "origin"], folder).splitlines()
    now = next((u for u in seen if not _same_repo(u, clone_url)), "")
    if now:
        raise GitHubError(f"This folder's Git points to {now}, not to the saved repository {clone_url}. "
                          "Nothing was sent. Fix or remove the remote called origin first.")


def origin_url(folder: Path) -> str:
    """Where this folder's Git would really send files ('' when there is no origin yet)."""
    try:
        return _git(["remote", "get-url", "origin"], folder) if (folder / ".git").exists() else ""
    except GitHubError:
        return ""


def _prepare(folder: Path, clone_url: str) -> tuple[list[str], list[str]]:
    """What every sender does first: (ident, auth) for the GitHub account, with the folder's Git made if missing
    and its origin checked (M-2, F-26)."""
    clone_url = address(clone_url)
    info = check()
    ident = [f"user.name={info['name']}", f"user.email={info['id']}+{info['login']}@users.noreply.github.com"]
    auth = _auth(info["login"])
    if not (folder / ".git").exists():
        _git(["init", "-b", "main"], folder)
    _check_origin(folder, clone_url)
    return ident, auth


def push(folder: Path, message: str, clone_url: str) -> str:
    ident, auth = _prepare(folder, clone_url)
    _git(["add", "-A"], folder)
    if _git(["status", "--porcelain"], folder):
        _git(["commit", "-m", message or "Update"], folder, ident)
    _git(["push", "-u", "origin", "HEAD:main"], folder, auth)
    return _git(["log", "-1", "--format=%h %s"], folder)


# ---------------------------------------------------------------------------- V2-10: a copy of everything, also unfinished work
BACKUP_BRANCH = "ai-team-backup"
TOO_BIG = 95 * 1024 * 1024   # GitHub refuses files over 100 MB
KEY_FILE = re.compile(r"(?i)(^|/)(\.env(\.(?!example|sample|template)[^/]*)?|id_(rsa|ed25519|ecdsa)|[^/]*\.(pem|pfx|p12|key|ppk)|"
                      r"[^/]*(token|secret|credential|password)s?[^/]*\.(txt|json|ya?ml|ini|cfg|toml))$")


def _changed(folder: Path) -> list[str]:
    """Files that are not committed yet (Git's own ignore list applies)."""
    out = _git(["status", "--porcelain=v1", "-z", "-uall", "--no-renames"], folder, strip=False)
    return [x[3:] for x in out.split("\0") if len(x) > 3]


def unsaved(folder: Path, since: float = 0) -> dict:
    """{files, commits, oldest, any_work}: work that is on no server. `since`: when the last copy was made."""
    if not (folder / ".git").exists():
        files = [f for f in folder.iterdir() if f.name not in (".aiteam", ".gitignore", "reports")]
        return {"files": len(files), "commits": 0, "oldest": None, "any_work": bool(files)}
    times, changed = [], _changed(folder)
    for name in changed:
        try:
            times.append((folder / name).stat().st_mtime)
        except OSError:   # deleted: the last commit still has it
            continue
    files = [t for t in times if t > since]
    try:
        commits = [t for t in map(float, _git(["log", "--format=%ct", "HEAD", "--not", "--remotes"], folder).split()) if t > since]
        head = True
    except GitHubError:   # no commit yet
        commits, head = [], False
    return {"files": len(files), "commits": len(commits), "oldest": min(files + commits, default=None),
            "any_work": head or any(x != ".gitignore" for x in changed)}


def _too_big_in_history(folder: Path, head: str, sent: str) -> list[str]:
    """Files in the saved steps that GitHub refuses (it checks every step, also files that were deleted later)."""
    known = [f"^{sent}"] if sent else []
    objects = _git(["rev-list", "--objects", head, *known, "--not", "--remotes=origin"], folder, timeout=600)
    sizes = _git(["cat-file", "--batch-check=%(objecttype) %(objectsize) %(rest)"], folder, stdin=objects + "\n", timeout=600)
    rows = [x.split(" ", 2) for x in sizes.splitlines()]
    return sorted({r[2] for r in rows if len(r) == 3 and r[0] == "blob" and int(r[1]) > TOO_BIG})


def back_up(folder: Path, clone_url: str, fresh: bool = False) -> dict:
    """Send everything, unfinished work included, to the branch ai-team-backup. Your own branches, your files and what
    is staged stay exactly as they are, and main is never touched (a new, still empty repository gets it once).
    When an earlier step holds a file GitHub refuses, only today's state is sent, without the steps before it.
    Returns {commit, left_out, history_too_big}."""
    ident, auth = _prepare(folder, clone_url)
    left_out, send = [], []
    for name in _changed(folder):
        f = folder / name
        big = f.is_file() and f.stat().st_size > TOO_BIG
        (left_out if big or KEY_FILE.search(name) else send).append(name)

    def rev(what: str) -> str:
        try:
            return _git(["rev-parse", "--verify", "-q", what], folder)
        except GitHubError:
            return ""
    head, before = rev("HEAD"), ""
    if not fresh:
        try:
            _git(["fetch", "--no-tags", "origin", f"refs/heads/{BACKUP_BRANCH}"], folder, auth)
            before = rev("FETCH_HEAD")
        except GitHubError as e:
            if "couldn't find remote ref" not in str(e).lower():
                raise
    with tempfile.TemporaryDirectory() as tmp:   # its own list of files: never the project's
        index = {"GIT_INDEX_FILE": str(Path(tmp) / "index"), "GIT_LITERAL_PATHSPECS": "1"}
        _git(["read-tree", head] if head else ["read-tree", "--empty"], folder, env=index)
        if send:
            _git(["add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul"], folder, env=index, stdin="\0".join(send), timeout=900)
        tree = _git(["write-tree"], folder, env=index)
        heavy = _too_big_in_history(folder, head, before) if head else []
        if heavy:
            rows = [x.split("\t", 1) for x in _git(["ls-tree", "-r", "-l", "-z", tree], folder, strip=False).split("\0") if x]
            still = [name for meta, name in rows if meta.split()[3].isdigit() and int(meta.split()[3]) > TOO_BIG]
            if still:
                _git(["rm", "--cached", "-q", "--pathspec-from-file=-", "--pathspec-file-nul"], folder, env=index, stdin="\0".join(still))
                left_out += still
                tree = _git(["write-tree"], folder, env=index)
    parents = [c for c in dict.fromkeys(("" if heavy else head, before)) if c]
    commit = _git(["commit-tree", tree, *(x for c in parents for x in ("-p", c)), "-m", "Backup by AI Team Lite"], folder, ident)
    if fresh and not heavy:   # main first, so it becomes the repository's main branch
        _git(["push", "origin", f"{head or commit}:refs/heads/main"], folder, auth, timeout=900)
    _git(["push", "origin", f"{commit}:refs/heads/{BACKUP_BRANCH}"], folder, auth, timeout=900)
    return {"commit": commit, "left_out": left_out, "history_too_big": heavy}


def repo_info(full_name: str) -> dict:
    """{full_name, url, clone_url, can_push, private, empty} for an existing repository."""
    repo, _ = _request("GET", f"{API}/repos/{full_name}", token())
    perms = repo.get("permissions") or {}
    return {"full_name": repo.get("full_name", full_name), "url": repo.get("html_url", ""),
            "clone_url": repo.get("clone_url", ""), "can_push": bool(perms.get("push") or perms.get("admin")),
            "private": bool(repo.get("private")), "empty": not repo.get("pushed_at") or repo.get("size", 0) == 0}


def publish(folder: Path, message: str, clone_url: str, tag: str = "") -> str:
    """Publish the files in `folder` as the next version on the repository's main branch: it builds on what is
    already there (so every update is a normal step forward, never rejected), and tags the version."""
    ident, auth = _prepare(folder, clone_url)
    try:  # build on the latest published version, if there is one
        _git(["fetch", "--depth", "1", "origin", "main"], folder, auth)
        _git(["reset", "--soft", "FETCH_HEAD"], folder)
    except GitHubError:
        pass  # empty repository: this is the first version
    _git(["add", "-A"], folder)
    if _git(["status", "--porcelain"], folder):
        _git(["commit", "-m", message or "Update"], folder, ident)
    _git(["push", "origin", "HEAD:main"], folder, auth)
    if tag:
        try:
            _git(["tag", "-a", tag, "-m", message or tag], folder, ident)
            _git(["push", "origin", tag], folder, auth)
        except GitHubError:
            pass  # the tag already exists (same version published again): the code itself is up to date
    return _git(["log", "-1", "--format=%h %s"], folder)


def needs_workflow_scope() -> bool:
    """L52c: GitHub refuses a push that adds .github/workflows unless a classic token has the "workflow" scope.
    Fine-grained tokens do not list scopes: then we cannot know, and the push says so if it fails."""
    scopes = [x.strip() for x in str(check().get("scopes") or "").split(",") if x.strip()]
    return bool(scopes) and "workflow" not in scopes


def create_release(repo_full: str, tag: str, title: str, notes: str, asset: Path, target: str = "main") -> str:
    """L52d: publish a release with the installer attached. Returns the release page."""
    tok = token()
    rel, _ = _request("POST", f"{API}/repos/{repo_full}/releases", tok,
                      {"tag_name": tag, "name": title, "body": notes, "target_commitish": target})
    upload = str(rel.get("upload_url") or "").split("{")[0]
    if not upload:
        raise GitHubError("GitHub did not return where to upload the installer.")
    data = asset.read_bytes()
    req = urllib.request.Request(f"{upload}?name={urllib.parse.quote(asset.name)}", data=data, method="POST", headers={
        "Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "Content-Type": "application/octet-stream",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "AI-Team-Lite-App"})
    try:
        with urllib.request.urlopen(req, timeout=600):
            pass
    except urllib.error.HTTPError as e:
        raise GitHubError(f"GitHub refused the installer upload ({e.code}). The release page exists: "
                          f"{rel.get('html_url', '')}") from None
    except urllib.error.URLError as e:
        raise GitHubError(f"Could not upload the installer: {e.reason}") from None
    return str(rel.get("html_url") or "")
