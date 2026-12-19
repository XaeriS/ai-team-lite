"""V2-9: projects do not depend on the app. Their Python environments are made from a Python kept apart from the app's
own folder, and this module checks an environment and repairs a broken one."""
from __future__ import annotations

import logging
import os
import platform
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)
ENV_NAMES = (".venv", "venv", "env")
NO_WINDOW = 0x08000000 if paths.IS_WINDOWS else 0
_copy_lock = threading.Lock()


class EnvError(Exception):
    """A repair that did not work, in plain words."""


# ---------------------------------------------------------------------------- the Python kept apart
def _shipped() -> Path | None:
    d = paths.install_dir() / "python"
    return d if (d / "python.exe").exists() else None


def _version_of(home: Path) -> str:
    try:
        m = re.search(r'#define PY_VERSION\s+"([^"]+)"', (home / "include" / "patchlevel.h").read_text(encoding="utf-8"))
    except OSError:
        m = None
    return m.group(1) if m else platform.python_version()


def python() -> Path:
    """The Python that project environments are made from. It lives outside the app's folder and outside the app's
    settings, so moving, updating, resetting or uninstalling the app leaves every project working."""
    src = _shipped()
    if src is None:   # running from source: the Python this runs on
        return paths.bundled_python()
    home = paths.projects_python_dir() / _version_of(src)
    exe = home / "python.exe"
    ready = lambda: (home / ".complete").exists() and exe.exists()
    if ready():
        return exe
    with _copy_lock:
        if not ready():
            try:
                _copy(src, home)
            except OSError as e:
                log.warning("could not set the projects' Python apart: %s", e)
                return src / "python.exe"
    return exe


def _copy(src: Path, home: Path) -> None:
    """Python itself with pip, without the app's own packages. Put together next to its place, then moved in one go."""
    tmp = home.with_name(f"{home.name}.part{os.getpid()}")
    shutil.rmtree(tmp, ignore_errors=True)
    site = src / "Lib" / "site-packages"

    def skip(folder: str, names: list[str]) -> set[str]:
        here, out = Path(folder), {n for n in names if n == "__pycache__"}
        if here == src:   # the app's own start file and tools stay behind
            out |= {n for n in names if n == "Scripts" or (n.lower().endswith(".exe") and n.lower() not in ("python.exe", "pythonw.exe"))}
        if here == site:
            out |= {n for n in names if n != "pip" and not re.match(r"pip-[\d.]+\.dist-info$", n)}
        return out
    home.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, tmp, ignore=skip)
    (tmp / ".complete").write_text("Python for the projects of AI Team Lite. Projects need this folder.\n", encoding="utf-8")
    if home.exists():   # damaged: put the good copy over it (projects point at this very folder)
        shutil.copytree(tmp, home, dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        tmp.rename(home)


# ---------------------------------------------------------------------------- checking
def _config(env: Path) -> dict[str, str]:
    try:
        lines = (env / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    return {k.strip().lower(): v.strip() for k, _, v in (x.partition("=") for x in lines) if v}


def exe_of(env: Path) -> Path:
    return env / ("Scripts/python.exe" if paths.IS_WINDOWS else "bin/python")


def _in_an_app_folder(home: Path) -> bool:
    """Is this the Python inside an installed AI Team Lite (this one, or the 1.x one)?"""
    return home.name.lower() == "python" and (home.parent / "app" / "main.py").exists() and (home.parent / "app" / "engine.py").exists()


def _run(cmd: list, cwd: Path, timeout: int) -> tuple[int, str]:
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=str(cwd), capture_output=True, text=True, timeout=timeout, encoding="utf-8",
                           errors="replace", creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, f"Stopped after {timeout} s."
    except OSError as e:
        return -2, str(e)


def env_folder(folder: Path) -> Path | None:
    return next((folder / n for n in ENV_NAMES if (folder / n / "pyvenv.cfg").exists() or exe_of(folder / n).exists()), None)


def check(folder: Path) -> dict | None:
    """None when the project's environment works (or it has none and needs none), else {kind, env, text}.
    kind: broken | missing | app (works today, but stops when the app's folder moves)."""
    env = env_folder(folder)
    if env is None:
        try:
            starts = (folder / "run.bat").read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            return None
        if ".venv" not in starts or "-m venv" in starts:   # a start file that makes its own environment is fine
            return None
        return {"kind": "missing", "env": ".venv", "text": "Its Python environment is missing, so the project cannot start."}
    found = lambda kind, text: {"kind": kind, "env": env.name, "text": text}
    home = _config(env).get("home", "")
    if not exe_of(env).exists():
        return found("broken", "Its Python environment is incomplete, so the project cannot start.")
    if not home or not Path(home).is_dir():
        return found("broken", "The Python this project was made with is gone, so the project cannot start.")
    code, out = _run([exe_of(env), "-I", "-S", "-c", "import ssl, sys; print(sys.version_info[0])"], folder, 30)
    if code != 0:
        log.info("environment of %s does not start: %s", folder, out[-300:])
        return found("broken", "Its Python environment does not start any more.")
    if _in_an_app_folder(Path(home)):
        return found("app", "It works today, but it uses the Python inside AI Team Lite's own folder: moving or removing the app "
                            "would break it.")
    return None


# ---------------------------------------------------------------------------- repairing
def _packages(env: Path) -> dict[str, str]:
    """What is installed, read from the files (also when the environment cannot start)."""
    out = {}
    for d in env.glob("Lib/site-packages/*.dist-info" if paths.IS_WINDOWS else "lib/*/site-packages/*.dist-info"):
        name, _, version = d.name[:-len(".dist-info")].rpartition("-")
        if name and name.lower() != "pip":
            out[re.sub(r"[-_.]+", "-", name).lower()] = version
    return out


def make(folder: Path, name: str = ".venv") -> None:
    code, out = _run([python(), "-I", "-m", "venv", folder / name], folder, 300)
    if code != 0:
        raise EnvError(f"The Python environment could not be made: {out[-400:]}")


def repair(folder: Path) -> str:
    """Make the project's environment work again. Returns what was done, in plain words; raises EnvError and leaves
    the old environment as it was when that does not work."""
    problem = check(folder)
    if not problem:
        return "The Python environment works: there was nothing to repair."
    env, base = folder / problem["env"], python()
    old, before = _config(env), _packages(env)
    minor = lambda v: v.split(".")[:2]
    was = old.get("version") or old.get("version_info") or ""
    if was and minor(was) == minor(_version_of(base.parent)):   # the same Python: point to the one kept apart
        extra = ["--system-site-packages"] if old.get("include-system-site-packages", "").lower() == "true" else []
        code, out = _run([base, "-I", "-m", "venv", "--upgrade", *extra, env], folder, 300)
        if code == 0 and check(folder) is None and _packages(env) == before:
            return "Repaired: the project now uses a Python kept apart from AI Team Lite. Its packages were kept."
        log.info("upgrade of %s did not help (%s): rebuilding", env, out[-300:])
    return _rebuild(folder, env, before)


def _rebuild(folder: Path, env: Path, before: dict[str, str]) -> str:
    aside = folder / f"{env.name}.before-repair-{int(time.time())}"
    if env.exists():
        try:
            env.rename(aside)
        except OSError:
            raise EnvError("Some files of the project's environment are in use. Close the project's app and try again.") from None
    try:
        make(folder, env.name)
        lost = _install(folder, env, before)
        left = check(folder)
        if left and left["kind"] != "app":
            raise EnvError("The new Python environment does not start either.")
    except (EnvError, OSError) as e:
        shutil.rmtree(env, ignore_errors=True)
        if aside.exists():
            aside.rename(env)
        raise EnvError(str(e)) from None
    if lost:
        return ("Repaired: a new Python environment was made. These packages of the old one could not be installed again: "
                f"{', '.join(lost)}. The old environment was kept as {aside.name}.")
    shutil.rmtree(aside, ignore_errors=True)
    return f"Repaired: a new Python environment was made with {len(_packages(env))} package(s)."


def _install(folder: Path, env: Path, before: dict[str, str]) -> list[str]:
    """The same packages again: requirements.txt with the versions that were there, then what it does not name.
    Returns the packages that could not be installed."""
    pip = [exe_of(env), "-I", "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    req = folder / "requirements.txt"
    if req.is_file():
        pins = paths.data_dir() / f"pins-{os.getpid()}-{threading.get_ident()}.txt"
        pins.write_text("".join(f"{n}=={v}\n" for n, v in before.items()), encoding="utf-8")
        try:
            code, out = _run([*pip, "-r", req, "-c", pins], folder, 1800)
            if code != 0:
                code, out = _run([*pip, "-r", req], folder, 1800)
        finally:
            pins.unlink(missing_ok=True)
        if code != 0:
            raise EnvError("The packages in requirements.txt could not be installed (is the PC online?): " + out.strip()[-400:])
    missing = {n: v for n, v in before.items() if n not in _packages(env)}
    if missing:
        _run([*pip, *(f"{n}=={v}" for n, v in missing.items())], folder, 1800)
    return sorted(n for n in missing if n not in _packages(env))
