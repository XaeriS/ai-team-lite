"""CR-9: how much memory the app and each project use (read-only, Windows, ctypes, no extra package).

A snapshot lists the app's own process tree (never other programs), reads each process's private memory and groups it:
a project's engine (and what it started), a project's test runs / launched app (and what they started), anything else
whose command line names the project folder, and the rest goes to "AI Team Lite itself". Nothing is written to disk
and no process is ever touched."""
from __future__ import annotations

import ctypes
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Callable

KINDS = ("engine", "tests")
_lock = threading.Lock()
_registry: dict[str, dict[str, set[int]]] = {}


def _now() -> float:
    return time.time()


# ---------------------------------------------------------------------------- who started what
def register(slug: str, pid: int, kind: str) -> None:
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    with _lock:
        _registry.setdefault(slug, {"engine": set(), "tests": set()})[kind].add(int(pid))


def forget(pid: int) -> None:
    with _lock:
        for r in _registry.values():
            for s in r.values():
                s.discard(int(pid))


def registry() -> dict[str, dict[str, set[int]]]:
    return _registry


def slug_of(folder) -> str | None:
    """The project id of a project folder (None when it is not a known project)."""
    from . import projects
    try:
        folder = Path(folder)
        for slug, path in projects.external().items():
            if projects._same_folder(Path(path), folder):
                return slug
        if projects.valid_slug(folder.name) and projects._same_folder(projects.project_dir(folder.name), folder):
            return folder.name
    except (OSError, ValueError):
        pass
    return None


def register_folder(folder, pid: int, kind: str) -> None:
    """register() for code that knows the project folder, not its id. Never raises."""
    try:
        slug = slug_of(folder)
        if slug and pid:
            register(slug, pid, kind)
    except Exception:  # noqa: BLE001  (memory figures must never break a run)
        pass


# ---------------------------------------------------------------------------- grouping (pure)
def _tree(table_children: dict, roots) -> set[int]:
    seen, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo.extend(table_children.get(p, ()))
    return seen


def _norm(s: str) -> str:
    return (s or "").lower().replace("/", "\\")


def group(table: list[dict], registry: dict, folders: dict, app_pid: int) -> dict:
    children: dict[int, list[int]] = {}
    for r in table:
        children.setdefault(r["parent"], []).append(r["pid"])
    owner: dict[int, tuple[str, str]] = {}   # pid -> (slug, group); engine is decided before tests
    for kind, key in (("engine", "engine_mb"), ("tests", "tests_mb")):
        for slug, reg in registry.items():
            if slug not in folders:
                continue
            for pid in _tree(children, reg.get(kind) or ()):
                owner.setdefault(pid, (slug, key))
    patterns = sorted(((slug, re.compile(re.escape(_norm(str(f)).rstrip("\\")) + r"""(?=$|[\\"'\s])"""))
                       for slug, f in folders.items()), key=lambda sp: -len(sp[1].pattern))
    rows = {slug: {"slug": slug, "total_mb": 0, "engine_mb": 0, "tests_mb": 0, "other_mb": 0} for slug in folders}
    app_mb, unreadable = 0, 0
    for r in table:
        pid, mb = r["pid"], r["mb"]
        if mb is None:
            unreadable += 1
            continue
        slug_key = owner.get(pid)
        if slug_key is None and pid != app_pid:
            cmd = _norm(r.get("cmdline"))
            for slug, pat in patterns:
                if pat.search(cmd):
                    slug_key = (slug, "other_mb")
                    break
        if slug_key is None:
            app_mb += mb
        else:
            rows[slug_key[0]][slug_key[1]] += mb
            rows[slug_key[0]]["total_mb"] += mb
    projects_ = list(rows.values())
    return {"total_mb": app_mb + sum(p["total_mb"] for p in projects_), "app_mb": app_mb, "unreadable": unreadable,
            "projects": projects_}


# ---------------------------------------------------------------------------- reading the real processes (Windows)
def _read_table(app_pid: int, linked: set[int]) -> list[dict]:
    """Every process under app_pid: pid, parent, name, private MB (None if unreadable) and, for processes whose pid is
    not in `linked`, the command line."""
    from ctypes import wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")

    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                    ("szExeFile", wt.WCHAR * 260)]

    class COUNTERS(ctypes.Structure):   # PROCESS_MEMORY_COUNTERS_EX
        _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t), ("PrivateUsage", ctypes.c_size_t)]

    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k32.OpenProcess.restype = wt.HANDLE
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(ENTRY)]
    psapi.GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(COUNTERS), wt.DWORD]
    ntdll.NtQueryInformationProcess.argtypes = [wt.HANDLE, wt.ULONG, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]

    snap = k32.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
    if not snap or snap == wt.HANDLE(-1).value:
        return []
    procs: dict[int, tuple[int, str]] = {}
    try:
        e = ENTRY()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            procs[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    kids: dict[int, list[int]] = {}
    for pid, (parent, _n) in procs.items():
        kids.setdefault(parent, []).append(pid)
    mine = _tree(kids, [app_pid]) & set(procs)

    def cmdline(h) -> str:
        buf = ctypes.create_string_buffer(32768)
        n = wt.ULONG()
        if ntdll.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(n)) != 0:
            return ""
        length, ptr = ctypes.c_ushort.from_buffer(buf).value, ctypes.c_void_p.from_buffer(buf, 8).value
        return ctypes.wstring_at(ptr, length // 2) if ptr and length else ""

    table = []
    for pid in sorted(mine):
        parent, name = procs[pid]
        mb, cmd = None, ""
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            try:
                c = COUNTERS()
                c.cb = ctypes.sizeof(c)
                if psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                    mb = round((c.PrivateUsage or c.WorkingSetSize) / 1048576)
                if pid not in linked and pid != app_pid:
                    cmd = cmdline(h)
            finally:
                k32.CloseHandle(h)
        table.append({"pid": pid, "parent": parent, "name": name, "mb": mb, "cmdline": cmd})
    return table


def snapshot() -> dict:
    """The same shape as group(), read from the real processes under this app (empty figures off Windows)."""
    from . import projects
    folders = {}
    for p in projects.list_projects():
        try:
            folders[p["slug"]] = str(projects.project_dir(p["slug"]))
        except ValueError:
            pass
    app_pid = os.getpid()
    if sys.platform != "win32":
        return group([], {}, folders, app_pid)
    with _lock:
        reg = {s: {k: set(v) for k, v in r.items()} for s, r in _registry.items()}
    # command lines are only read for processes that are not a registered pid itself
    table = _read_table(app_pid, set().union(*[r["engine"] | r["tests"] for r in reg.values()]) if reg else set())
    alive = {r["pid"] for r in table}
    for s in reg.values():
        for pid in (s["engine"] | s["tests"]) - alive:
            forget(pid)   # ended without telling us
    return group(table, reg, folders, app_pid)


class Cache:
    """The last snapshot, in memory only: reused while younger than max_age seconds."""

    def __init__(self):
        self._lock = threading.Lock()
        self.result: dict | None = None
        self.at = 0.0

    def get(self, max_age: float = 10.0) -> dict:
        with self._lock:
            now = _now()
            if self.result is None or now - self.at >= max_age:
                self.result, self.at = snapshot(), now
            return {"at": self.at, **self.result}

    def last(self) -> dict | None:
        return self.result

    def loop(self, every: float = 60.0, done: Callable[[], bool] = lambda: False) -> None:
        """Background: a fresh snapshot every `every` seconds (the first one after the first wait), until done()."""
        while True:
            time.sleep(every)
            if done():
                return   # F-24: a closed app's loop must not keep reading (nor call a test's fake snapshot)
            try:
                self.get(0)
            except Exception:  # noqa: BLE001  (a failed reading must not stop the next one)
                pass
