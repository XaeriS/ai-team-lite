"""CR-4 (1.6.4): the engine is boxed only when the shell it REALLY uses starts inside the engine's own box.

Interface under test:
  sandbox.engine_shell_candidates() -> list[Path]   the Git Bash paths the engine could use, in order
  sandbox.start_process(..., engine=True)           starts a program in the ENGINE container, TEMP = engine temp folder
  sandbox.shell_problem(project) calls sandbox.start_process(cmd, cwd, project, engine=True, ...) once per candidate
All tests use a temp folder tree (no C:\\ literals) so they run on Linux CI too.
"""
import os
import stat
import sys
from pathlib import Path

import pytest

from app import paths, sandbox, settings

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="AppContainer exists only on Windows")


class FakeProc:
    def __init__(self, code):
        self.returncode = code

    def communicate(self, timeout=None):
        return "", ""

    def kill(self):
        pass


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _git_install(root: Path) -> Path:
    """root\\cmd\\git.exe and root\\bin\\bash.exe; returns bash."""
    _exe(root / "cmd" / "git.exe")
    _exe(root / "cmd" / "git")
    return _exe(root / "bin" / "bash.exe")


def _same(a, b) -> bool:
    return Path(a).resolve() == Path(b).resolve()


@pytest.fixture
def world(isolated, monkeypatch):
    """A fake PC: bundled Git without bash.exe, no env hints, nothing on PATH. Tests add what they need."""
    tmp = isolated
    bundled = tmp / "app" / "git"
    _exe(bundled / "cmd" / "git.exe")
    _exe(bundled / "cmd" / "git")
    monkeypatch.setattr(paths, "install_dir", lambda: tmp / "app")
    for var in ("CLAUDE_CODE_GIT_BASH_PATH", "ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PATH", str(tmp / "empty"))
    (tmp / "empty").mkdir()
    proj = tmp / "work" / "proj"
    proj.mkdir(parents=True)
    monkeypatch.setattr(sandbox, "_engine", {})
    monkeypatch.setattr(sandbox, "_shell_checked", {})
    settings.save({"sandbox_enabled": True})
    return tmp, proj


def _system_bash(tmp, monkeypatch) -> Path:
    """A system Git Bash in 'Program Files' and git on PATH next to it (as on the owner's PC)."""
    pf = tmp / "Program Files"
    bash = _git_install(pf / "Git")
    monkeypatch.setenv("ProgramFiles", str(pf))
    monkeypatch.setenv("PATH", str(pf / "Git" / "cmd"))
    return bash


def _box_stubs(monkeypatch, calls=None, prepared=None):
    def prepare(p, engine=False, config=True):
        if prepared is not None:
            prepared.append((engine, config))
        return "S-1-15-2-1-2-3"
    monkeypatch.setattr(sandbox, "prepare", prepare)
    monkeypatch.setattr(sandbox, "_allow_engine_folder", lambda *a: None)
    monkeypatch.setattr(sandbox, "available", lambda: True)


def _fake_start(monkeypatch, fails, calls):
    """fails(cmd0) -> True when that shell 'cannot start in the box'."""
    def start(cmd, cwd, project_dir, **kw):
        calls.append((list(cmd), kw))
        return FakeProc(1 if fails(str(cmd[0])) else 0)
    monkeypatch.setattr(sandbox, "start_process", start)


# ------------------------------------------------------------------ 1. which Git Bash the engine could use
def test_candidates_are_empty_when_no_git_bash_exists(world):
    assert sandbox.engine_shell_candidates() == []


def test_candidates_in_the_engines_order_without_duplicates(world, monkeypatch):
    tmp, _ = world
    named = _exe(tmp / "named" / "mybash.exe")
    on_path = _git_install(tmp / "pathgit")
    pf = tmp / "PF"
    pf_bash = _git_install(pf / "Git")
    pf86 = tmp / "PF86"
    pf86_bash = _git_install(pf86 / "Git")
    local = tmp / "Local"
    local_bash = _exe(local / "Programs" / "Git" / "bin" / "bash.exe")
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(named))
    monkeypatch.setenv("PATH", str(tmp / "pathgit" / "cmd"))
    monkeypatch.setenv("ProgramFiles", str(pf))
    monkeypatch.setenv("ProgramFiles(x86)", str(pf86))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    got = sandbox.engine_shell_candidates()
    assert len(got) == 5 and all(isinstance(p, Path) for p in got)
    for g, want in zip(got, [named, on_path, pf_bash, pf86_bash, local_bash]):
        assert _same(g, want), (got, want)


def test_candidates_skip_missing_files_and_do_not_repeat(world, monkeypatch):
    tmp, _ = world
    pf = tmp / "PF"
    bash = _git_install(pf / "Git")
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(tmp / "does" / "not" / "exist.exe"))
    monkeypatch.setenv("PATH", str(pf / "Git" / "cmd"))       # next to git on PATH ...
    monkeypatch.setenv("ProgramFiles", str(pf))               # ... and also the Program Files one: same file
    monkeypatch.setenv("LOCALAPPDATA", str(tmp / "nothing"))
    got = sandbox.engine_shell_candidates()
    assert len(got) == 1 and _same(got[0], bash)


def test_bundled_git_without_bash_gives_no_candidate_by_itself(world, monkeypatch):
    # the app's own Git (no bash.exe) is first on the engine's PATH but is not a Git Bash
    tmp, _ = world
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp / "app" / "git" / "cmd"), os.environ["PATH"]]))
    assert sandbox.engine_shell_candidates() == []


# ------------------------------------------------------------------ 2. system bash fails in the box: not boxed
def test_system_git_bash_that_fails_in_the_box_leaves_the_engine_unboxed(world, monkeypatch):
    tmp, proj = world
    bash = _system_bash(tmp, monkeypatch)
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: _same(c, bash), calls)   # bash fails; anything else (PowerShell) would pass
    why = sandbox.shell_problem(proj)
    assert why, "the system Git Bash fails in the box, so there must be a reason"
    assert any(_same(c[0][0], bash) for c in calls), "the check must test the system Git Bash"
    assert not any("powershell" in c[0][0].lower() for c in calls), "PowerShell must not be what is tested"
    cmd = [str(tmp / "x" / "claude.exe"), "--print"]
    assert sandbox.engine_command(cmd, proj) == cmd
    assert sandbox._engine[sandbox._key(proj)], "engine must be marked 'not boxed' with a reason"
    note = sandbox.card_note("Bash", proj)
    assert "outside the protection" in note and "Git" not in note and "\n" not in note


# ------------------------------------------------------------------ 3. named bash works in the box: boxed
def test_system_git_bash_that_starts_in_the_box_leaves_the_engine_boxed(world, monkeypatch):
    tmp, proj = world
    bash = _system_bash(tmp, monkeypatch)
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, calls)
    assert sandbox.shell_problem(proj) == ""
    assert any(_same(c[0][0], bash) for c in calls)
    out = sandbox.engine_command([str(tmp / "x" / "claude.exe"), "--print"], proj)
    assert out[1] == str(sandbox.LAUNCHER) and out[2] == "S-1-15-2-1-2-3"
    assert sandbox._engine[sandbox._key(proj)] == ""


def test_the_named_shell_variable_is_the_one_tested(world, monkeypatch):
    tmp, proj = world
    named = _exe(tmp / "named" / "bash.exe")
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(named))
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: _same(c, named), calls)
    assert sandbox.shell_problem(proj)
    assert _same(calls[0][0][0], named)


# ------------------------------------------------------------------ 4. no Git Bash anywhere: PowerShell as before
def test_without_any_git_bash_powershell_is_tested(world, monkeypatch):
    _, proj = world
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, calls)
    assert sandbox.shell_problem(proj) == ""
    assert len(calls) == 1 and "powershell" in calls[0][0][0].lower()


def test_without_any_git_bash_a_failing_powershell_is_reported(world, monkeypatch):
    _, proj = world
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: "powershell" in c.lower(), calls)
    assert sandbox.shell_problem(proj)


# ------------------------------------------------------------------ 5. any failing candidate unboxes the engine
def test_one_failing_candidate_among_working_ones_leaves_the_engine_unboxed(world, monkeypatch):
    tmp, proj = world
    first = _exe(tmp / "named" / "bash.exe")
    second = _system_bash(tmp, monkeypatch)       # second candidate fails, the first works
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(first))
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: _same(c, second), calls)
    assert sandbox.shell_problem(proj), "a later candidate failed, so the engine must not be boxed"
    cmd = [str(tmp / "x" / "claude.exe")]
    assert sandbox.engine_command(cmd, proj) == cmd


def test_all_candidates_working_means_boxed(world, monkeypatch):
    tmp, proj = world
    first = _exe(tmp / "named" / "bash.exe")
    _system_bash(tmp, monkeypatch)
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(first))
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, calls)
    assert sandbox.shell_problem(proj) == ""
    assert len(calls) == 2


# ------------------------------------------------------------------ 6. the check runs in the engine's box
def test_the_check_is_started_with_the_engine_flag(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, calls)
    sandbox.shell_problem(proj)
    assert calls and all(kw.get("engine") is True for _, kw in calls), calls


@windows_only
def test_the_check_uses_the_engine_container_and_engine_temp_folder(world, monkeypatch):
    """The real start_process: prepare(project, engine=True) and TEMP = the engine temp folder, not the test box."""
    from app import sandbox_win
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    prepared, seen = [], {}
    _box_stubs(monkeypatch, prepared=prepared)

    class P(FakeProc):
        def __init__(self, args, line, cwd, env, sid, **kw):
            super().__init__(0)
            seen.update(env=env, sid=sid)
    monkeypatch.setattr(sandbox_win, "Process", P)
    assert sandbox.shell_problem(proj) == ""
    assert prepared and all(engine for engine, _ in prepared), prepared
    assert seen["env"]["TEMP"] == str(sandbox.engine_temp_dir(proj))
    assert seen["env"]["TEMP"] != str(sandbox.temp_dir(proj))


# ------------------------------------------------------------------ 7. the check cannot run
def test_when_the_check_itself_cannot_run_the_engine_starts_outside_with_the_warning(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    _box_stubs(monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("cannot even start the check")
    monkeypatch.setattr(sandbox, "start_process", boom)
    cmd = [str(tmp / "x" / "claude.exe")]
    assert sandbox.engine_command(cmd, proj) == cmd
    assert sandbox._engine[sandbox._key(proj)]
    assert "outside the protection" in sandbox.card_note("Bash", proj)


def test_a_check_that_cannot_run_is_reported_as_a_problem_not_as_ok(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    _box_stubs(monkeypatch)

    def boom(*a, **k):
        raise OSError("no container")
    monkeypatch.setattr(sandbox, "start_process", boom)
    assert sandbox.shell_problem(proj)


# ------------------------------------------------------------------ 8. the real check on this PC
@windows_only
def test_the_real_check_on_this_pc_returns_a_string(isolated, monkeypatch):
    proj = isolated / "work" / "proj"
    proj.mkdir(parents=True)
    monkeypatch.setattr(sandbox, "_shell_checked", {})
    settings.save({"sandbox_enabled": True})
    try:
        out = sandbox.shell_problem(proj)
        assert isinstance(out, str)
        assert all(isinstance(p, Path) and p.is_file() for p in sandbox.engine_shell_candidates())
    finally:
        sandbox.cleanup(proj)


# ------------------------------------------------------------------ 9. review round (CR-4 follow-up)
def _path_bash(folder: Path) -> Path:
    """A bash found by shutil.which('bash') (bash.exe on Windows, bash elsewhere)."""
    return _exe(folder / ("bash.exe" if sys.platform == "win32" else "bash"))


def test_a_named_shell_that_is_missing_is_a_failure_not_skipped(world, monkeypatch):
    # item 1: CLAUDE_CODE_GIT_BASH_PATH points at nothing -> the engine would fail at its first command
    tmp, proj = world
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(tmp / "gone" / "bash.exe"))
    _system_bash(tmp, monkeypatch)
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, calls)
    why = sandbox.shell_problem(proj)
    assert why and "\n" not in why
    cmd = [str(tmp / "x" / "claude.exe")]
    assert sandbox.engine_command(cmd, proj) == cmd
    assert sandbox._engine[sandbox._key(proj)]


def test_any_bash_on_path_is_a_candidate_after_the_git_ones_without_duplicates(world, monkeypatch):
    # item 2: e.g. the WSL launcher C:\Windows\System32\bash.exe
    tmp, _ = world
    git_bash = _system_bash(tmp, monkeypatch)
    other = _path_bash(tmp / "wsl")
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp / "Program Files" / "Git" / "cmd"), str(tmp / "wsl")]))
    got = sandbox.engine_shell_candidates()
    assert len(got) == 2 and _same(got[0], git_bash) and _same(got[1], other), got
    # the same bash.exe found twice (Git's own bin folder on PATH) is listed once
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp / "Program Files" / "Git" / "bin"), str(tmp / "wsl")]))
    got = sandbox.engine_shell_candidates()
    assert len(got) == 2 and _same(got[0], git_bash) and _same(got[1], other), got


@windows_only
def test_the_windows_wsl_launcher_is_never_a_candidate(world, monkeypatch):
    # Windows' own bash.exe only starts WSL; testing it in the box pops a wsl.exe 0xC0000142 error dialog
    tmp, _ = world
    git_bash = _system_bash(tmp, monkeypatch)
    win = tmp / "Windows"
    local = tmp / "Local"
    monkeypatch.setenv("SystemRoot", str(win))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    sys32 = _path_bash(win / "System32")
    alias = _path_bash(local / "Microsoft" / "WindowsApps")
    other = _path_bash(tmp / "wsl")
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp / "Program Files" / "Git" / "cmd"), str(sys32.parent),
                                                str(alias.parent), str(tmp / "wsl")]))
    got = sandbox.engine_shell_candidates()
    assert len(got) == 2 and _same(got[0], git_bash) and _same(got[1], other), got


def test_the_bash_on_path_is_really_tested(world, monkeypatch):
    tmp, proj = world
    other = _path_bash(tmp / "wsl")
    monkeypatch.setenv("PATH", str(tmp / "wsl"))
    calls = []
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: _same(c, other), calls)
    assert sandbox.shell_problem(proj)
    assert _same(calls[0][0][0], other)


class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _timed_start(monkeypatch, clock, step, seen, hang=False):
    class P(FakeProc):
        def __init__(self):
            super().__init__(0)
            self.killed = False

        def communicate(self, timeout=None):
            seen.append(timeout)
            clock.now += step
            if hang:
                raise sandbox.subprocess.TimeoutExpired("x", timeout)
            return "", ""

        def kill(self):
            self.killed = True
    procs = []

    def start(cmd, cwd, project_dir, **kw):
        procs.append(P())
        return procs[-1]
    monkeypatch.setattr(sandbox, "start_process", start)
    monkeypatch.setattr(sandbox.time, "monotonic", clock)
    return procs


def test_one_overall_budget_of_about_30_seconds_shared_by_the_candidates(world, monkeypatch):
    tmp, proj = world
    first = _exe(tmp / "named" / "bash.exe")
    _system_bash(tmp, monkeypatch)
    _path_bash(tmp / "wsl")
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(first))
    monkeypatch.setenv("PATH", os.pathsep.join([os.environ["PATH"], str(tmp / "wsl")]))
    _box_stubs(monkeypatch)
    seen = []
    _timed_start(monkeypatch, _Clock(), 20, seen)
    why = sandbox.shell_problem(proj)
    assert len(seen) == 2, "the third candidate gets no time left, so it is not even started"
    assert 25 <= seen[0] <= 30 and 5 <= seen[1] <= 10, seen
    assert why, "running out of the overall time counts as a failure"


def test_the_one_time_box_set_up_does_not_use_up_the_shell_budget(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    _box_stubs(monkeypatch)
    seen = []
    clock = _Clock()
    _timed_start(monkeypatch, clock, 5, seen)
    args = []

    def slow_prepare(p, engine=False, config=True):
        args.append((engine, config))
        clock.now += 100                      # the first-time grants take "long"
        return "S-1-15-2-1-2-3"
    monkeypatch.setattr(sandbox, "prepare", slow_prepare)
    assert sandbox.shell_problem(proj) == ""
    assert args and args[0] == (True, False)
    assert seen and seen[0] >= 25, seen


def test_a_failing_box_set_up_gives_a_reason(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    _box_stubs(monkeypatch)
    _fake_start(monkeypatch, lambda c: False, [])

    def boom(p, engine=False, config=True):
        raise OSError("grant failed")
    monkeypatch.setattr(sandbox, "prepare", boom)
    assert sandbox.shell_problem(proj)


def test_a_candidate_that_hangs_is_killed_and_stops_the_check(world, monkeypatch):
    tmp, proj = world
    first = _exe(tmp / "named" / "bash.exe")
    _system_bash(tmp, monkeypatch)
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(first))
    _box_stubs(monkeypatch)
    seen = []
    procs = _timed_start(monkeypatch, _Clock(), 30, seen, hang=True)
    assert sandbox.shell_problem(proj)
    assert len(procs) == 1 and procs[0].killed, "stop at the first failing candidate and kill it"


def test_the_check_creates_the_engine_temp_folder_first(world, monkeypatch):
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    _box_stubs(monkeypatch)
    seen = []

    def start(cmd, cwd, project_dir, **kw):
        seen.append(sandbox.engine_temp_dir(proj).is_dir())
        return FakeProc(0)
    monkeypatch.setattr(sandbox, "start_process", start)
    assert sandbox.shell_problem(proj) == ""
    assert seen == [True]


@windows_only
def test_the_check_container_gets_no_claude_sign_in_folder(world, monkeypatch):
    # item 4: start_process(engine=True) must prepare the engine container with config=False
    from app import sandbox_win
    tmp, proj = world
    _system_bash(tmp, monkeypatch)
    prepared = []
    _box_stubs(monkeypatch, prepared=prepared)
    monkeypatch.setattr(sandbox_win, "Process", lambda *a, **k: FakeProc(0))
    assert sandbox.shell_problem(proj) == ""
    assert prepared and all(e is True and c is False for e, c in prepared), prepared
