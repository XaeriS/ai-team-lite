"""L52b: turn a finished project into a real Windows installer, like the ones people are used to.

Owner's choice (2026-11-20): "a real installer preferably, with an icon that we can see on the desktop (or decide not
to add it there, like a usual installer)". So: PyInstaller bundles the app with its own Python (one folder, starts
fast, flagged less often than one big file), and Inno Setup wraps it in a standard setup program: installs for the
current user (no administrator rights), a Start-menu entry with the app's icon, a "Create a desktop shortcut" box,
"Start the app" at the end, and an uninstaller in Windows' list of apps.
Both tools run on the user's PC; installing them asks the user first (L65: new software and new packages ask).

Stand-alone rule (owner, 2026-12-17): an installed app needs nothing but Windows. PyInstaller looks for the DLLs of
Python's modules on PATH, so a Git Bash (MinGW folders first) once made it bundle Git's older OpenSSL and the app
failed at start ("DLL load failed while importing _ssl"). So the build runs with Python's own DLLs folder first and
without Git/MSYS/MinGW folders, every bundled DLL that Python ships must be Python's own copy, and the trial start
runs with a PATH that holds only Windows' own folders.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

from . import github, iterations, paths, projects, settings, testrun

Runner = Callable[[list[str], Path, int], tuple[int, str]]
DATA_DIRS = ("templates", "static", "assets", "data", "ui", "web", "config", "locales", "images", "icons")
ENTRY_NAMES = ("main.py", "app.py", "run.py", "start.py", "gui.py", "main.pyw", "app.pyw")
ISCC_PLACES = [r"{pf86}\Inno Setup 6\ISCC.exe", r"{pf}\Inno Setup 6\ISCC.exe", r"{local}\Programs\Inno Setup 6\ISCC.exe"]
INNO_MISSING = "Inno Setup is missing. Install it from jrsoftware.org/isdl.php, then click the button again."
_LOCK = threading.Lock()
_installing: set[str] = set()   # projects whose installer is being made by the button right now
_build_locks: dict[str, threading.Lock] = {}   # one per project: the button and package_app never build together
_state_cache: dict[str, tuple[float, list[str]]] = {}   # slug -> (time, git problems)
STATE_TTL = 5


class PackagingError(RuntimeError):
    pass


def _run(cmd: list[str], cwd: Path, timeout: int, env: dict[str, str] | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, encoding="utf-8",
                           errors="replace", creationflags=testrun.NO_WINDOW, env=env)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, f"Stopped after {timeout} s."
    except OSError as e:
        return -2, str(e)


def claim_installer(slug: str) -> bool:
    """Atomic check-and-add: True for exactly one caller until release_installer."""
    with _LOCK:
        if slug in _installing:
            return False
        _installing.add(slug)
        return True


def release_installer(slug: str) -> None:
    with _LOCK:
        _installing.discard(slug)


def is_installing(slug: str) -> bool:
    with _LOCK:
        return slug in _installing


def build_lock(slug: str) -> threading.Lock:
    with _LOCK:
        return _build_locks.setdefault(slug, threading.Lock())


def clear_state_cache(slug: str | None = None) -> None:
    with _LOCK:
        if slug:
            _state_cache.pop(slug, None)
        else:
            _state_cache.clear()


def clean_env() -> dict[str, str]:
    """The environment for running the project's own code: no secrets (API keys, tokens...)."""
    bad = ("TOKEN", "KEY", "SECRET", "PASSWORD")
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("ANTHROPIC_", "GITHUB")) and not any(w in k.upper() for w in bad)}


_FOREIGN_DLL_DIR = re.compile(r"(?i)[\\/](mingw(32|64)|usr|clang(32|64)|ucrt64)[\\/]bin[\\/]?$")


def python_dlls(folder: Path) -> Path | None:
    """The DLLs folder of the Python the project's .venv was made from (pyvenv.cfg 'home'), when it exists."""
    cfg = folder / ".venv" / "pyvenv.cfg"
    try:
        for line in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
            key, _, value = line.partition("=")
            if key.strip().lower() == "home" and value.strip():
                dlls = Path(value.strip()) / "DLLs"
                return dlls if dlls.is_dir() else None
    except OSError:
        pass
    return None


def _is_foreign_dll_dir(entry: str) -> bool:
    """A PATH folder full of another toolchain's DLLs (Git Bash / MSYS2 / MinGW, e.g. ...\\mingw64\\bin)."""
    if _FOREIGN_DLL_DIR.search(entry.rstrip("\\/") + "\\"):
        return True
    try:
        return (Path(entry) / "msys-2.0.dll").is_file()
    except OSError:
        return False


def build_env(dlls: Path | None) -> dict[str, str]:
    """clean_env() for PyInstaller: Python's own DLLs folder first on PATH, no MinGW/MSYS folders."""
    env = clean_env()
    keep = [p for p in env.get("PATH", "").split(os.pathsep) if p and not _is_foreign_dll_dir(p)]
    env["PATH"] = os.pathsep.join(([str(dlls)] if dlls else []) + keep)
    return env


def standalone_env() -> dict[str, str]:
    """clean_env() as on a PC with nothing but Windows: PATH holds only Windows' own folders, no Python settings."""
    env = {k: v for k, v in clean_env().items() if k.upper() not in ("PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP")}
    root = env.get("SystemRoot") or os.environ.get("SystemRoot") or r"C:\Windows"
    env["PATH"] = os.pathsep.join([rf"{root}\System32", root, rf"{root}\System32\Wbem",
                                   rf"{root}\System32\WindowsPowerShell\v1.0"])
    return env


def borrowed_dlls(dist: Path, dlls: Path | None) -> list[str]:
    """Bundled DLLs/.pyd that Python also ships but that are NOT Python's own copy (taken from another program)."""
    if not dlls:
        return []
    out = []
    for f in sorted(dist.rglob("*")):
        if f.suffix.lower() not in (".dll", ".pyd") or not f.is_file():
            continue
        own = dlls / f.name
        if own.is_file() and (own.stat().st_size != f.stat().st_size or own.read_bytes() != f.read_bytes()):
            out.append(f.name)
    return out


def find_iscc() -> str | None:
    env = {"pf86": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
           "pf": os.environ.get("ProgramFiles", r"C:\Program Files"), "local": os.environ.get("LOCALAPPDATA", "")}
    for place in ISCC_PLACES:
        p = Path(place.format(**env))
        if env["local"] or "{local}" not in place:
            if p.is_file():
                return str(p)
    return shutil.which("ISCC") or shutil.which("iscc")


def venv_python(folder: Path) -> Path:
    return folder / ".venv" / ("Scripts/python.exe" if paths.IS_WINDOWS else "bin/python")


def safe_name(name: str) -> str:
    """A file and folder name Windows accepts: letters, digits, spaces and dashes."""
    s = re.sub(r"[^A-Za-z0-9 \-]+", "", name).strip()
    return re.sub(r"\s+", " ", s)[:60] or "App"


def version_of(slug: str, given: str = "") -> str:
    if given and re.fullmatch(r"\d+(\.\d+){0,3}", given.strip()):
        return given.strip()
    done = sum(1 for it in iterations.load(slug) if it.get("status") == "done")
    return f"1.{done}"


def entry_point(folder: Path, given: str = "") -> Path:
    if given:
        p = (folder / given).resolve()
        if folder.resolve() not in p.parents or not p.is_file():
            raise PackagingError(f"The start file {given} was not found in the project.")
        return p
    for n in ENTRY_NAMES:
        if (folder / n).is_file():
            return folder / n
    pyw = sorted(folder.glob("*.pyw"))
    if pyw:
        return pyw[0]
    raise PackagingError("No start file found (main.py, app.py...): pass entry, e.g. entry='src/main.py'.")


def make_icon(folder: Path, name: str) -> Path:
    """The app's own icon: an .ico the project already has, else a simple one made from its first letter."""
    for c in ("icon.ico", "app.ico", "favicon.ico", "assets/icon.ico", "static/favicon.ico", "assets/app.ico"):
        if (folder / c).is_file():
            return folder / c
    found = sorted(p for p in folder.glob("*/*.ico") if ".venv" not in p.parts)
    if found:
        return found[0]
    out = folder / "packaging" / "icon.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw, ImageFont
    hue = int(uuid.uuid5(uuid.NAMESPACE_URL, name).hex[:2], 16)
    palette = [(37, 99, 235), (5, 150, 105), (217, 119, 6), (124, 58, 237), (219, 39, 119), (8, 145, 178)]
    color = palette[hue % len(palette)]
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 248, 248), radius=56, fill=color)
    letter = (re.sub(r"[^A-Za-z0-9]", "", name)[:1] or "A").upper()
    try:
        font = ImageFont.load_default(size=150)
    except TypeError:   # older Pillow
        font = ImageFont.load_default()
    box = d.textbbox((0, 0), letter, font=font)
    d.text(((256 - (box[2] - box[0])) / 2 - box[0], (256 - (box[3] - box[1])) / 2 - box[1]), letter, fill="white", font=font)
    img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return out


def pyinstaller_command(python: Path, folder: Path, entry: Path, name: str, icon: Path, windowed: bool) -> list[str]:
    sep = ";" if paths.IS_WINDOWS else ":"
    work = folder / "build" / "package"
    cmd = [str(python), "-I", "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
           "--windowed" if windowed else "--console", "--name", name, "--icon", str(icon),
           "--distpath", str(work / "dist"), "--workpath", str(work / "work"), "--specpath", str(work)]
    for d in DATA_DIRS:   # folders the app reads at run time (pages, pictures, settings)
        src = entry.parent / d
        if src.is_dir():
            cmd += ["--add-data", f"{src}{sep}{d}"]
    return cmd + [str(entry)]


def iss_script(*, name: str, version: str, publisher: str, app_id: str, dist: Path, icon: Path, out_dir: Path,
               out_name: str) -> str:
    q = lambda s: str(s).replace('"', "")
    return f"""; Made by AI Team Lite (L52b). Builds a standard Windows setup program with Inno Setup.
#define AppName "{q(name)}"
#define AppVersion "{q(version)}"
#define AppExe "{q(name)}.exe"

[Setup]
AppId={{{{{app_id}}}
AppName={{#AppName}}
AppVersion={{#AppVersion}}
AppPublisher={q(publisher)}
DefaultDirName={{localappdata}}\\Programs\\{{#AppName}}
DefaultGroupName={{#AppName}}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={q(out_dir)}
OutputBaseFilename={q(out_name)}
SetupIconFile={q(icon)}
UninstallDisplayIcon={{app}}\\{{#AppExe}}
UninstallDisplayName={{#AppName}}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{q(dist)}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{group}}\\{{#AppName}}"; Filename: "{{app}}\\{{#AppExe}}"
Name: "{{group}}\\Uninstall {{#AppName}}"; Filename: "{{uninstallexe}}"
Name: "{{userdesktop}}\\{{#AppName}}"; Filename: "{{app}}\\{{#AppExe}}"; Tasks: desktopicon

[Run]
Filename: "{{app}}\\{{#AppExe}}"; Description: "Start {{#AppName}} now"; Flags: nowait postinstall skipifsilent
"""


def _ignore(folder: Path, line: str) -> None:
    gi = folder / ".gitignore"
    text = gi.read_text(encoding="utf-8") if gi.exists() else ""
    if line not in text.splitlines():
        gi.write_text(text.rstrip("\n") + ("\n" if text else "") + line + "\n", encoding="utf-8")


def _package_log(folder: Path) -> Path:
    """reports/package.log in the project folder (its folder is made when missing)."""
    log = folder / "reports" / "package.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    return log


def needs(slug: str) -> list[str]:
    """What is missing on this PC before packaging can run (each one asks the user when Fred installs it)."""
    folder = projects.project_dir(slug)
    out = []
    py = venv_python(folder)
    if not py.exists():
        out.append("the project's .venv (created with the bundled Python)")
    if not py.exists() or _run([str(py), "-I", "-c", "import PyInstaller"], folder, 60)[0] != 0:
        out.append("PyInstaller in the project's .venv (it bundles the app with its own Python)")
    if not find_iscc():
        out.append(INNO_MISSING)
    return out


def install_tools(slug: str, missing: list[str], run: Runner | None = None) -> None:
    """After the user's yes: make the project's .venv if missing, pip install PyInstaller into it, log to reports/."""
    run = run or _run
    folder = projects.project_dir(slug)
    log = _package_log(folder)
    py = venv_python(folder)

    def step(cmd: list[str], what: str, timeout: int) -> None:
        code, out = run(cmd, folder, timeout)
        with log.open("a", encoding="utf-8") as h:
            h.write(f"\n$ {what} ({time.strftime('%Y-%m-%d %H:%M')})\n{out}\n")
        if code != 0:
            raise PackagingError(f"Could not install {what} (full log: reports/package.log):\n{out[-800:]}")
    if not py.exists():
        step([str(paths.bundled_python()), "-I", "-m", "venv", str(folder / ".venv")], "the project's .venv", 300)
        req = folder / "requirements.txt"
        if req.is_file():
            step([str(py), "-I", "-m", "pip", "install", "-r", str(req)], "the packages in requirements.txt", 1800)
    if any(m.startswith("PyInstaller") for m in missing):
        step([str(py), "-I", "-m", "pip", "install", "pyinstaller"], "PyInstaller", 900)


def build(slug: str, **kw) -> dict:
    """Package the project (see _build). One build per project folder at a time, whoever asks."""
    lock = build_lock(slug)
    if not lock.acquire(blocking=False):
        raise PackagingError("The installer is already being made for this project. Wait for it to finish.")
    try:
        return _build(slug, **kw)
    finally:
        lock.release()
        clear_state_cache(slug)


def _build(slug: str, *, entry: str = "", windowed: bool | None = None, version: str = "", runner: Runner | None = None,
           smoke: Callable[[Path], tuple[bool, str]] | None = None) -> dict:
    """Returns {"installer": relative path, "version", "name", "bytes"}."""
    p = projects.load(slug)
    if not p:
        raise KeyError(slug)
    run = runner or _run
    folder = projects.project_dir(slug)
    missing = needs(slug) if runner is None else []
    if missing:
        raise PackagingError("Before packaging, install: " + "; ".join(missing) + ".")
    name = safe_name(p.get("name") or slug)
    ver = version_of(slug, version)
    start = entry_point(folder, entry)
    if windowed is None:
        windowed = start.suffix == ".pyw" or bool(re.search(r"(?m)^\s*(import|from)\s+(tkinter|PySide6|PyQt[56]|wx|webview)\b",
                                                            start.read_text(encoding="utf-8", errors="ignore")))
    icon = make_icon(folder, name)
    log = _package_log(folder)
    dlls = python_dlls(folder)
    cmd = pyinstaller_command(venv_python(folder), folder, start, name, icon, windowed)
    code, out = (runner(cmd, folder, 1800) if runner else _run(cmd, folder, 1800, env=build_env(dlls)))
    log.write_text(f"$ PyInstaller ({time.strftime('%Y-%m-%d %H:%M')})\n{out}", encoding="utf-8")
    dist = folder / "build" / "package" / "dist" / name
    if code != 0 or not (dist / f"{name}.exe").exists():
        raise PackagingError("PyInstaller could not bundle the app (full log: reports/package.log):\n" + out[-1500:])
    borrowed = borrowed_dlls(dist, dlls)
    if borrowed:   # stand-alone rule: such an app breaks at start ("DLL load failed ... procedure could not be found")
        raise PackagingError("The packaged app is not stand-alone: it took " + ", ".join(borrowed) + " from another "
                             f"program on this PC instead of its own Python ({dlls}). Check which folder on PATH holds "
                             "them (often Git's mingw64\\bin), then package again.")
    ok, why = (smoke or _smoke)(dist / f"{name}.exe")
    if not ok:
        raise PackagingError(f"The packaged app did not start: {why[-800:]}")
    delivery = folder / "delivery"
    delivery.mkdir(exist_ok=True)
    out_name = f"{name.replace(' ', '-')}-Setup-{ver}"
    iss = folder / "packaging" / "setup.iss"
    iss.parent.mkdir(parents=True, exist_ok=True)
    iss.write_text(iss_script(name=name, version=ver, publisher=settings.load().get("user_name") or "AI Team Lite user",
                              app_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"aiteamlite:{slug}")).upper(), dist=dist,
                              icon=icon, out_dir=delivery, out_name=out_name), encoding="utf-8")
    code, out2 = run([find_iscc() or "ISCC", str(iss)], folder, 1800)
    with log.open("a", encoding="utf-8") as h:
        h.write(f"\n\n$ Inno Setup\n{out2}")
    setup = delivery / f"{out_name}.exe"
    if code != 0 or not setup.exists():
        raise PackagingError("Inno Setup could not make the setup program:\n" + out2[-1500:])
    for line in ("build/", "delivery/"):
        _ignore(folder, line)   # big files: never saved to Git (they go to a GitHub release instead)
    info = {"installer": setup.relative_to(folder).as_posix(), "version": ver, "name": name, "bytes": setup.stat().st_size,
            "time": time.time()}
    projects.update(slug, package=info)
    return info


def _smoke(exe: Path) -> tuple[bool, str]:
    """Start the packaged app out of sight for a few seconds, as on a PC with nothing but Windows (stand-alone rule):
    still running (or a clean exit) means it starts."""
    from . import winhelpers
    res = winhelpers.run_on_hidden_desktop(f'"{exe}"', exe.parent, standalone_env(), 8)
    if res is None:
        return True, "not checked"
    code, out = res
    return (code in (-1, 0)), out


# ---------------------------------------------------------------- CR-6: the "Generate the installer" button
def installer_state(slug: str) -> dict:
    """Is the button clickable? {"enabled": bool, "missing": [plain sentences]}. Local Git only: no network."""
    missing: list[str] = []
    its = iterations.load(slug)
    if not its:
        missing.append("The plan has no iterations yet")
    for it in its:
        if it.get("status") != "done":
            missing.append(f"Iteration {it.get('n')} is not finished")
    missing += _git_problems(slug)
    return {"enabled": not missing, "missing": missing}


def _short_reason(e: Exception) -> str:
    text = " ".join(str(e).split())
    return (text[:200] or type(e).__name__)


def _git_problems(slug: str) -> list[str]:
    """The Git checks, kept STATE_TTL seconds per project (the page asks often; each check starts git processes)."""
    with _LOCK:
        hit = _state_cache.get(slug)
    if hit and time.monotonic() - hit[0] < STATE_TTL:
        return list(hit[1])
    folder = projects.project_dir(slug)
    out: list[str] = []
    g = lambda *a: github._git(list(a), folder, timeout=15)
    try:
        g("rev-parse", "--verify", "-q", "HEAD")
    except github.GitHubError as e:
        if str(e):      # git printed a reason: a real error
            return [f"Git could not check this project: {_short_reason(e)}"]
        out.append("Not pushed to GitHub yet")      # quiet failure of "verify -q": no saved version at all yet
        with _LOCK:
            _state_cache[slug] = (time.monotonic(), out)
        return list(out)
    except (OSError, subprocess.SubprocessError) as e:
        return [f"Git could not check this project: {_short_reason(e)}"]
    try:
        # Content only: CRLF vs LF is not a change. --numstat compares the real content; --name-only would also list files
        # whose saved timestamps differ (e.g. inside the file-protection box) although their content is identical.
        changed = g("diff", "--ignore-cr-at-eol", "--numstat", "HEAD")
    except (github.GitHubError, OSError, subprocess.SubprocessError) as e:
        out.append("Git could not check this project: " + _short_reason(e))   # a Git ERROR is not "uncommitted changes"
    else:
        if changed:
            out.append("Some saved files have changes that are not committed yet")
        try:
            branch = g("rev-parse", "--abbrev-ref", "HEAD")
            g("rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}")
            g("merge-base", "--is-ancestor", "HEAD", f"refs/remotes/origin/{branch}")
        except (github.GitHubError, OSError, subprocess.SubprocessError):
            out.append("Not pushed to GitHub yet")
    with _LOCK:
        _state_cache[slug] = (time.monotonic(), out)
    return list(out)


def _is_link(p: Path) -> bool:
    return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())


def _system_folders() -> list[Path]:
    keys = ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData")
    out = [Path(v).resolve() for k in keys if (v := os.environ.get(k))]
    for k in ("APPDATA", "ProgramData"):   # Startup and Start Menu (user and common): programs there run at every sign-in
        if v := os.environ.get(k):
            out.append((Path(v) / "Microsoft" / "Windows" / "Start Menu").resolve())
    return out


def check_installer_folder(folder: str | Path) -> Path:
    """The folder for installers, resolved; PackagingError (plain words) when nothing may be copied there."""
    if str(folder).startswith(("\\\\", "//")):
        raise PackagingError("The folder for installers cannot be on the network (\\\\server\\share). Choose a folder on this PC in Settings.")
    raw = Path(folder).expanduser()
    if not raw.exists():
        raise PackagingError(f"The folder for installers does not exist: {raw}. Choose another one in Settings.")
    if not raw.is_dir():
        raise PackagingError(f"The folder for installers is not a folder: {raw}. Choose another one in Settings.")
    if any(_is_link(p) for p in (raw, *raw.parents)):
        raise PackagingError(f"The folder for installers is a link to somewhere else: {raw}. Choose the real folder in Settings.")
    real = raw.resolve()
    if str(real).startswith("\\\\") and not str(real).startswith("\\\\?\\"):   # a mapped drive that points to the network
        raise PackagingError(f"The folder for installers is on the network ({real}). Choose a folder on this PC in Settings.")
    if real.parent == real:
        raise PackagingError("The folder for installers cannot be a whole drive. Choose a normal folder in Settings.")
    for sysdir in _system_folders():
        if real == sysdir or sysdir in real.parents:
            raise PackagingError(f"The folder for installers cannot be a Windows system folder ({real}). Choose another one in Settings.")
    probe = real / f".write-test-{uuid.uuid4().hex[:8]}"
    try:
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        raise PackagingError(f"The folder for installers cannot be written to: {real}. Choose another one in Settings.") from None
    return real


def copy_installer(src: str | Path, folder: str | Path) -> Path:
    """Copy the finished setup .exe (and nothing else) into the folder; an existing file is never overwritten."""
    src = Path(src)
    if src.suffix.lower() != ".exe" or not src.is_file():
        raise PackagingError("Only the finished setup program (.exe) can be copied.")
    dest_dir = check_installer_folder(folder)
    n = 1
    with src.open("rb") as r:
        while True:
            dest = dest_dir / (src.name if n == 1 else f"{src.stem} ({n}){src.suffix}")
            try:
                w = dest.open("xb")   # exclusive: an existing file is never touched
            except FileExistsError:
                n += 1
                continue
            except OSError as e:
                raise PackagingError(f"The setup file could not be copied to {dest_dir}: {e}") from None
            try:
                with w:
                    shutil.copyfileobj(r, w)
                return dest
            except OSError as e:
                dest.unlink(missing_ok=True)   # created by this call: no half-copied file is left behind
                raise PackagingError(f"The setup file could not be copied to {dest_dir}: {e}") from None


def generate_installer(slug: str, ask: Callable[[list[str]], bool], build_fn: Callable[[str], dict] | None = None) -> dict:
    """Build the installer here, then copy only the .exe into the folder chosen in Settings.
    ask(missing_tools) is called once, before anything is built, when build tools are missing."""
    try:
        folder = check_installer_folder(settings.load().get("installer_dir") or Path.home() / "Downloads")
        missing = needs(slug)
        if INNO_MISSING in missing:   # never installed automatically: nothing to ask, nothing to build
            return {"ok": False, "message": INNO_MISSING}
        if missing:
            if not ask(missing):
                return {"ok": False, "message": "Nothing was built: the build tools were not installed."}
            install_tools(slug, missing)
        info = (build_fn or build)(slug)
        setup = projects.project_dir(slug) / info["installer"]
        dest = copy_installer(setup, folder)
    except PackagingError as e:
        return {"ok": False, "message": str(e)}
    except Exception as e:  # noqa: BLE001  (a build can fail in many ways: say it in plain words)
        return {"ok": False, "message": f"The installer could not be made: {e}"}
    return {"ok": True, "message": f"Your installer is ready: {dest}", "path": str(dest)}
