"""CR-9 (memory per project): app/procmem.py.
Interface the tests expect:
  procmem.group(table, registry, folders, app_pid) -> {total_mb, app_mb, unreadable,
      projects: [{slug, total_mb, engine_mb, tests_mb, other_mb}]}
     table: list of {pid, parent, name, mb (None = unreadable), cmdline}
     registry: {slug: {"engine": set of pids, "tests": set of pids}}
     folders: {slug: folder path}. Every project in `folders` appears in projects.
  procmem.register(slug, pid, kind)  kind "engine" or "tests" (anything else raises ValueError)
  procmem.forget(pid)
  procmem.registry() -> the live registry in the shape above (what register/forget change)
  procmem.snapshot() -> the same shape as group(), read from the real processes under this app
     (project folders from projects.list_projects, app pid = os.getpid()).
"""
import subprocess
import sys
import time

import pytest

from app import procmem

APP = 100
FOLDERS = {"proj": r"C:\ws\proj", "proj-2": r"C:\ws\proj-2"}


def P(pid, parent, mb, cmdline="", name="x.exe"):
    return {"pid": pid, "parent": parent, "name": name, "mb": mb, "cmdline": cmdline}


def run(table, engine=None, tests=None):
    registry = {}
    for slug, pid in (engine or []):
        registry.setdefault(slug, {"engine": set(), "tests": set()})["engine"].add(pid)
    for slug, pid in (tests or []):
        registry.setdefault(slug, {"engine": set(), "tests": set()})["tests"].add(pid)
    return procmem.group(table, registry, FOLDERS, APP)


def proj(res, slug):
    return next(p for p in res["projects"] if p["slug"] == slug)


def test_cr9_unlinked_process_goes_to_app_itself():
    res = run([P(APP, 1, 200), P(101, APP, 180, "webview")])
    assert res["app_mb"] == 380
    assert proj(res, "proj")["total_mb"] == 0 and res["total_mb"] == 380


def test_cr9_engine_and_its_descendants_count_as_engine():
    t = [P(APP, 1, 200), P(10, APP, 150), P(11, 10, 40), P(12, 11, 10)]
    res = run(t, engine=[("proj", 10)])
    p = proj(res, "proj")
    assert p["engine_mb"] == 200 and p["tests_mb"] == 0 and p["total_mb"] == 200
    assert res["app_mb"] == 200


def test_cr9_test_run_and_descendants_count_as_tests():
    t = [P(APP, 1, 200), P(20, APP, 100), P(21, 20, 300), P(22, 21, 500)]
    res = run(t, tests=[("proj", 20)])
    p = proj(res, "proj")
    assert p["tests_mb"] == 900 and p["engine_mb"] == 0 and p["total_mb"] == 900


def test_cr9_folder_in_command_line_is_other_case_insensitive():
    t = [P(APP, 1, 200), P(30, APP, 70, r'python.exe "c:\WS\PROJ\main.py"')]
    res = run(t)
    p = proj(res, "proj")
    assert p["other_mb"] == 70 and p["total_mb"] == 70 and res["app_mb"] == 200


def test_cr9_proj_does_not_match_proj_2():
    t = [P(APP, 1, 200), P(30, APP, 70, r"python C:\ws\proj-2\main.py")]
    res = run(t)
    assert proj(res, "proj")["total_mb"] == 0
    assert proj(res, "proj-2")["other_mb"] == 70


def test_cr9_engine_rule_wins_over_folder_in_command_line():
    t = [P(APP, 1, 200), P(10, APP, 100), P(11, 10, 50, r"python C:\ws\proj-2\x.py")]
    res = run(t, engine=[("proj", 10)])
    assert proj(res, "proj")["engine_mb"] == 150 and proj(res, "proj-2")["total_mb"] == 0


def test_cr9_engine_rule_wins_over_tests_rule():
    t = [P(APP, 1, 10), P(10, APP, 100), P(11, 10, 50)]
    res = run(t, engine=[("proj", 10)], tests=[("proj-2", 11)])
    assert proj(res, "proj")["engine_mb"] == 150 and proj(res, "proj-2")["tests_mb"] == 0


def test_cr9_sum_of_groups_equals_total():
    t = [P(APP, 1, 200), P(10, APP, 150), P(20, APP, 300), P(30, APP, 70, r"C:\ws\proj-2\a"), P(40, APP, 33)]
    res = run(t, engine=[("proj", 10)], tests=[("proj", 20)])
    assert res["total_mb"] == res["app_mb"] + sum(p["total_mb"] for p in res["projects"]) == 753
    for p in res["projects"]:
        assert p["total_mb"] == p["engine_mb"] + p["tests_mb"] + p["other_mb"]


def test_cr9_unreadable_process_is_counted_but_not_summed():
    t = [P(APP, 1, 200), P(10, APP, None), P(11, APP, None, r"C:\ws\proj\x"), P(12, APP, 5)]
    res = run(t)
    assert res["unreadable"] == 2 and res["total_mb"] == 205 and res["app_mb"] == 205


def test_cr9_register_then_forget_changes_the_registry():
    try:
        procmem.register("cr9-proj", 4242, "engine")
        procmem.register("cr9-proj", 4243, "tests")
        r = procmem.registry()["cr9-proj"]
        assert 4242 in r["engine"] and 4243 in r["tests"]
        procmem.forget(4242)
        r = procmem.registry()["cr9-proj"]
        assert 4242 not in r["engine"] and 4243 in r["tests"]
    finally:
        procmem.forget(4242)
        procmem.forget(4243)


def test_cr9_register_rejects_unknown_kind():
    with pytest.raises(ValueError):
        procmem.register("proj", 10, "banana")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_cr9_real_snapshot_finds_child_python_under_its_project(isolated):
    from app import projects
    slug = projects.create("Memory Probe")["slug"]
    folder = projects.project_dir(slug)
    script = folder / "hog.py"
    script.write_text("import time\nb = bytearray(300 * 1024 * 1024)\n"
                      "for i in range(0, len(b), 4096):\n    b[i] = 1\n"
                      "print('ready', flush=True)\ntime.sleep(60)\n")
    child = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        assert child.stdout.readline().strip() == "ready"
        time.sleep(0.5)
        res = procmem.snapshot()
        row = next(p for p in res["projects"] if p["slug"] == slug)
        assert row["total_mb"] >= 250, res
        assert row["other_mb"] >= 250
        assert res["total_mb"] >= row["total_mb"]
    finally:
        child.kill()
        child.wait()
