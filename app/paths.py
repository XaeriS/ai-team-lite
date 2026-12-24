"""Where things live: the install folder (read-only app files) and the data folder (your settings)."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from app import identity

APP_NAME = identity.APP_NAME
IS_WINDOWS = sys.platform == "win32"


def install_dir() -> Path:
    """Folder chosen in the installer. It contains app/, python/ and git/."""
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    if os.environ.get("AITEAM_HOME"):
        base = Path(os.environ["AITEAM_HOME"])
    elif IS_WINDOWS and os.environ.get("APPDATA"):
        base = Path(os.environ["APPDATA"]) / APP_NAME
    else:
        base = Path.home() / ".ai-team-lite"
    base.mkdir(parents=True, exist_ok=True)
    return base


def state_dir() -> Path:
    """The app's own record of each project (M-1, F-25): approvals, GitHub addresses, open approval cards."""
    d = data_dir() / "project-state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_workspace() -> Path:
    docs = Path.home() / "Documents"
    return (docs if docs.exists() else Path.home()) / f"{APP_NAME} Projects"


def bundled_python() -> Path:
    """The Python shipped with the app. Agents use it to create each project's virtual environment."""
    exe = install_dir() / "python" / ("python.exe" if IS_WINDOWS else "bin/python3")
    return exe if exe.exists() else Path(sys.executable)


def projects_python_dir() -> Path:
    """V2-9: where the Python of the projects' environments lives: not in the app's folder and not in its settings
    folder. The same place for every version of the app, because projects keep pointing at it."""
    if not os.environ.get("AITEAM_HOME") and IS_WINDOWS and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "AI Team Lite Projects Python"
    return data_dir() / "projects-python"


def python_homes() -> list[str]:
    """Folders of the Pythons a project command may name."""
    return [str(bundled_python().parent), str(projects_python_dir())]


def git_exe() -> str | None:
    bundled = install_dir() / "git" / "cmd" / "git.exe"
    if bundled.exists():
        return str(bundled)
    return shutil.which("git")


# M-2: the project folder (and its .git) can be written by project code, so the app's own git calls run no hooks,
# no file-system monitor program and no system-wide git config.
GIT_SAFE = ["-c", "core.hooksPath=NUL", "-c", "core.fsmonitor=false", "-c", "core.sshCommand=ssh",
            "-c", "credential.helper=", "-c", "core.askpass=", "-c", "http.proxy=", "-c", "protocol.ext.allow=never"]


def git_env() -> dict:
    return {**os.environ, "GIT_CONFIG_NOSYSTEM": "1"}


def tool_path() -> str:
    """PATH for agents: the bundled Git and the projects' Python first, then the normal PATH."""
    extra: list[Path] = []
    git_root = install_dir() / "git"
    if git_root.exists():
        extra += [git_root / "cmd", git_root / "mingw64" / "bin", git_root / "usr" / "bin"]
    from . import envs
    py = envs.python().parent   # V2-9: a .venv made with plain "python" does not depend on the app's folder either
    extra += [py, py / "Scripts"]
    parts = [str(p) for p in extra if p.exists()] + [os.environ.get("PATH", "")]
    return os.pathsep.join(parts)
