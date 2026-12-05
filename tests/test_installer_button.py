"""CR-6 (change of REQ-19): the "Generate the installer" button, data side.

Interface the tests expect (names chosen by the Tester, the Developer builds them):
  packaging.installer_state(slug) -> {"enabled": bool, "missing": [plain strings]}
      missing mentions 'Iteration N is not finished' / 'Not pushed to GitHub yet' / uncommitted changes.
      Local Git only (no network): tracked files unchanged and HEAD contained in origin/<branch> (last push).
  GET  /api/projects/{slug}/installer-state -> that dict (token needed)
  POST /api/projects/{slug}/installer -> 400 {"error": "<plain reason>"} when not enabled
  settings 'installer_dir' (default: the user's Downloads folder)
  packaging.copy_installer(src, folder) -> Path of the copy; raises packaging.PackagingError (plain message,
      nothing copied) for a folder that is missing, not writable, a drive root, a Windows system folder or a link.
      Only the .exe src is copied. Name stays src.name (<App>-Setup-<version>.exe); if taken: ' (2)', ' (3)'.
  packaging.generate_installer(slug, ask, build_fn=None) -> {"ok": bool, "message": str, "path": str (when ok)}
      ask(missing_tools: list[str]) -> bool is called once, before anything is built, when packaging.needs(slug)
      is not empty; False means nothing is built (build_fn not called). build_fn(slug) -> packaging.build's info dict.
"""
import http.client
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app import engine as engine_mod
from app import packaging, projects, settings
from app.events import EventHub
from app.server import App, serve
from fakeclaude import FakeClient, say

GIT = ["git", "-c", "user.name=T", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]


def git(folder, *args):
    r = subprocess.run([*GIT, *args], cwd=str(folder), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def set_iterations(slug, statuses):
    projects.update(slug, plan_approved=True, iterations=[
        {"n": i, "name": f"Feature {i}", "goal": "", "requirements": [], "kind": "feature", "status": s}
        for i, s in enumerate(statuses, 1)])


@pytest.fixture(autouse=True)
def no_state_cache(monkeypatch):
    """The 5 s cache of the Git checks would hide the changes these tests make one after the other."""
    monkeypatch.setattr(packaging, "STATE_TTL", 0)
    packaging.clear_state_cache()


@pytest.fixture()
def pushed(isolated):
    """A project with a finished plan, everything committed and pushed to a local bare 'GitHub'."""
    slug = projects.create("Shop")["slug"]
    folder = projects.project_dir(slug)
    bare = isolated / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    (folder / "main.py").write_text("print('hi')\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "first")
    git(folder, "remote", "add", "origin", str(bare))
    git(folder, "push", "-u", "origin", "main")
    set_iterations(slug, ["done", "done"])
    return slug, folder


# ---------------------------------------------------------------- the state rules
def test_enabled_when_all_done_and_pushed(pushed):
    st = packaging.installer_state(pushed[0])
    assert st["enabled"] is True and st["missing"] == []


def test_not_enabled_when_an_iteration_is_open(pushed):
    slug, _ = pushed
    set_iterations(slug, ["done", "done", "planned"])
    st = packaging.installer_state(slug)
    assert st["enabled"] is False
    assert any("Iteration 3 is not finished" in m for m in st["missing"]), st["missing"]
    set_iterations(slug, ["done", "building"])
    assert any("Iteration 2 is not finished" in m for m in packaging.installer_state(slug)["missing"])


def test_not_enabled_when_a_tracked_file_has_uncommitted_changes(pushed):
    slug, folder = pushed
    (folder / "main.py").write_text("print('changed')\n")
    st = packaging.installer_state(slug)
    assert st["enabled"] is False and st["missing"], st
    assert any("commit" in m.lower() or "change" in m.lower() for m in st["missing"]), st["missing"]


def test_a_git_error_is_not_reported_as_uncommitted_changes(pushed, monkeypatch):
    from app import github
    slug, _ = pushed

    def broken(args, cwd, extra_config=None, timeout=180):
        raise github.GitHubError("fatal: detected dubious ownership in repository")
    monkeypatch.setattr(github, "_git", broken)
    st = packaging.installer_state(slug)
    assert st["enabled"] is False
    assert any(m.startswith("Git could not check this project:") and "dubious ownership" in m for m in st["missing"]), st
    assert not any("not committed" in m for m in st["missing"]), st


def test_same_content_with_other_timestamps_is_not_a_change(pushed):
    slug, folder = pushed
    f = folder / "main.py"
    f.write_bytes(f.read_bytes())            # same content, new timestamp
    os.utime(f, (1_000_000_000, 1_000_000_000))
    assert packaging.installer_state(slug)["enabled"] is True


def test_new_untracked_file_does_not_block(pushed):
    slug, folder = pushed
    (folder / "notes.tmp").write_text("x")
    assert packaging.installer_state(slug)["enabled"] is True


def test_not_enabled_when_last_commit_is_not_pushed(pushed):
    slug, folder = pushed
    (folder / "main.py").write_text("print('v2')\n")
    git(folder, "commit", "-am", "second")          # committed, but not pushed
    st = packaging.installer_state(slug)
    assert st["enabled"] is False
    assert any("Not pushed to GitHub yet" in m for m in st["missing"]), st["missing"]
    git(folder, "push", "origin", "main")
    assert packaging.installer_state(slug)["enabled"] is True


def test_not_enabled_when_never_pushed(isolated):
    slug = projects.create("Local only")["slug"]
    folder = projects.project_dir(slug)
    (folder / "main.py").write_text("x = 1\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "first")
    set_iterations(slug, ["done"])
    st = packaging.installer_state(slug)
    assert st["enabled"] is False and any("Not pushed to GitHub yet" in m for m in st["missing"])


def test_every_missing_thing_is_listed(pushed):
    slug, folder = pushed
    set_iterations(slug, ["done", "planned"])
    (folder / "main.py").write_text("print('v2')\n")
    git(folder, "commit", "-am", "second")
    missing = packaging.installer_state(slug)["missing"]
    assert any("Iteration 2 is not finished" in m for m in missing)
    assert any("Not pushed to GitHub yet" in m for m in missing)


# ---------------------------------------------------------------- the routes
@pytest.fixture()
def srv():
    async def hello(i, prompt, c):
        yield say("hi")
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, hello))
    app = App(engine=eng, hub=hub)
    httpd, url = serve(app)
    port = httpd.server_address[1]

    def call(method, path, body=None, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        headers = {"Host": "127.0.0.1", "Content-Type": "application/json"}
        if token:
            headers["X-Token"] = app.token
        conn.request(method, path, body=json.dumps(body or {}) if method == "POST" else None, headers=headers)
        r = conn.getresponse()
        data = r.read()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data
    yield type("S", (), {"call": call})
    eng.shutdown()
    httpd.shutdown()


def test_state_route_returns_the_state(srv, pushed):
    slug, _ = pushed
    status, data = srv.call("GET", f"/api/projects/{slug}/installer-state")
    assert status == 200 and data == {"enabled": True, "missing": [], "installing": False}
    set_iterations(slug, ["done", "planned"])
    status, data = srv.call("GET", f"/api/projects/{slug}/installer-state")
    assert status == 200 and data["enabled"] is False and "Iteration 2 is not finished" in " ".join(data["missing"])


def test_routes_need_the_token(srv, pushed):
    status, _ = srv.call("GET", f"/api/projects/{pushed[0]}/installer-state", token=False)
    assert status == 403
    status, _ = srv.call("POST", f"/api/projects/{pushed[0]}/installer", token=False)
    assert status == 403


def test_click_is_refused_with_the_plain_reason(srv, pushed, monkeypatch):
    slug, _ = pushed
    set_iterations(slug, ["done", "planned"])
    built = []
    monkeypatch.setattr(packaging, "build", lambda *a, **k: built.append(1))
    status, data = srv.call("POST", f"/api/projects/{slug}/installer")
    assert status == 400 and "Iteration 2 is not finished" in data["error"]
    assert built == []


def test_state_route_for_unknown_project_is_404(srv):
    assert srv.call("GET", "/api/projects/nope/installer-state")[0] == 404


# ---------------------------------------------------------------- the setting
def test_installer_dir_default_is_downloads():
    assert "installer_dir" in settings.DEFAULTS
    d = settings.load()["installer_dir"]
    assert d == "" or Path(d).name.lower() == "downloads"


def test_installer_dir_is_saved_and_loaded(isolated):
    target = str(isolated / "installers")
    settings.save({"installer_dir": target})
    assert settings.load()["installer_dir"] == target


# ---------------------------------------------------------------- copying the file
def make_exe(folder, name="Shop-Setup-1.2.exe", data=b"MZ-new"):
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / name
    f.write_bytes(data)
    return f


def test_only_the_exe_is_copied(isolated):
    delivery = isolated / "delivery"
    exe = make_exe(delivery)
    (delivery / "setup.iss").write_text("script")
    (delivery / "notes.txt").write_text("notes")
    dest = isolated / "out"
    dest.mkdir()
    res = Path(packaging.copy_installer(exe, dest))
    assert res.name == "Shop-Setup-1.2.exe" and res.read_bytes() == b"MZ-new"
    assert [p.name for p in dest.iterdir()] == ["Shop-Setup-1.2.exe"]


def test_a_non_exe_is_refused(isolated):
    f = isolated / "secret.txt"
    f.write_text("x")
    dest = isolated / "out"
    dest.mkdir()
    with pytest.raises(packaging.PackagingError):
        packaging.copy_installer(f, dest)
    assert list(dest.iterdir()) == []


def test_existing_file_is_never_overwritten(isolated):
    exe = make_exe(isolated / "delivery", data=b"NEW")
    dest = isolated / "out"
    dest.mkdir()
    old = dest / "Shop-Setup-1.2.exe"
    old.write_bytes(b"OLD")
    r2 = Path(packaging.copy_installer(exe, dest))
    assert r2.name == "Shop-Setup-1.2 (2).exe" and r2.read_bytes() == b"NEW"
    r3 = Path(packaging.copy_installer(exe, dest))
    assert r3.name == "Shop-Setup-1.2 (3).exe"
    assert old.read_bytes() == b"OLD"
    assert len(list(dest.iterdir())) == 3


def test_missing_folder_gives_plain_error_and_copies_nothing(isolated):
    exe = make_exe(isolated / "delivery")
    dest = isolated / "does-not-exist"
    with pytest.raises(packaging.PackagingError) as e:
        packaging.copy_installer(exe, dest)
    assert "exist" in str(e.value).lower()
    assert not dest.exists()


def test_a_file_instead_of_a_folder_is_refused(isolated):
    exe = make_exe(isolated / "delivery")
    f = isolated / "afile"
    f.write_text("x")
    with pytest.raises(packaging.PackagingError):
        packaging.copy_installer(exe, f)


@pytest.mark.skipif(sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="needs POSIX permissions and a non-root user")
def test_folder_not_writable_is_refused(isolated):
    exe = make_exe(isolated / "delivery")
    dest = isolated / "ro"
    dest.mkdir()
    dest.chmod(0o500)
    try:
        with pytest.raises(packaging.PackagingError) as e:
            packaging.copy_installer(exe, dest)
        assert "writ" in str(e.value).lower()
    finally:
        dest.chmod(0o700)


def test_drive_root_is_refused(isolated):
    exe = make_exe(isolated / "delivery")
    root = Path(isolated.anchor)
    with pytest.raises(packaging.PackagingError):
        packaging.copy_installer(exe, root)
    assert not (root / exe.name).exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows system folders")
def test_windows_system_folder_is_refused(isolated):
    exe = make_exe(isolated / "delivery")
    win = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    for d in (win, win / "System32", Path(os.environ.get("ProgramFiles", r"C:\Program Files"))):
        with pytest.raises(packaging.PackagingError):
            packaging.copy_installer(exe, d)
        assert not (d / exe.name).exists()


def test_a_link_to_another_folder_is_refused(isolated):
    exe = make_exe(isolated / "delivery")
    real = isolated / "real"
    real.mkdir()
    link = isolated / "link"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create symbolic links here")
    with pytest.raises(packaging.PackagingError):
        packaging.copy_installer(exe, link)
    assert list(real.iterdir()) == []


# ---------------------------------------------------------------- the click
def fake_build(calls):
    def build_fn(slug):
        calls.append(slug)
        exe = make_exe(projects.project_dir(slug) / "delivery", "Shop-Setup-1.2.exe")
        return {"installer": "delivery/" + exe.name, "version": "1.2", "name": "Shop", "bytes": exe.stat().st_size}
    return build_fn


def test_missing_build_tools_ask_first_and_no_means_nothing_built(pushed, isolated, monkeypatch):
    slug, _ = pushed
    dest = isolated / "out"
    dest.mkdir()
    settings.save({"installer_dir": str(dest)})
    monkeypatch.setattr(packaging, "needs", lambda s: ["PyInstaller in the project's .venv"])
    asked, built = [], []
    res = packaging.generate_installer(slug, ask=lambda missing: asked.append(missing) or False, build_fn=fake_build(built))
    assert len(asked) == 1 and "PyInstaller" in " ".join(asked[0])
    assert built == [] and res["ok"] is False and res["message"]
    assert list(dest.iterdir()) == []


def test_missing_build_tools_yes_builds_and_copies(pushed, isolated, monkeypatch):
    slug, _ = pushed
    dest = isolated / "out"
    dest.mkdir()
    settings.save({"installer_dir": str(dest)})
    monkeypatch.setattr(packaging, "needs", lambda s: ["PyInstaller in the project's .venv"])
    monkeypatch.setattr(packaging, "install_tools", lambda slug, missing: None)
    built = []
    res = packaging.generate_installer(slug, ask=lambda missing: True, build_fn=fake_build(built))
    assert built == [slug] and res["ok"] is True
    assert Path(res["path"]).parent.resolve() == dest.resolve() and Path(res["path"]).exists()
    assert str(dest) in res["message"] or Path(res["path"]).name in res["message"]


def test_no_question_when_tools_are_there(pushed, isolated, monkeypatch):
    slug, _ = pushed
    dest = isolated / "out"
    dest.mkdir()
    settings.save({"installer_dir": str(dest)})
    monkeypatch.setattr(packaging, "needs", lambda s: [])
    asked = []
    res = packaging.generate_installer(slug, ask=lambda m: asked.append(m) or False, build_fn=fake_build([]))
    assert asked == [] and res["ok"] is True


def test_bad_folder_builds_nothing(pushed, isolated, monkeypatch):
    slug, _ = pushed
    settings.save({"installer_dir": str(isolated / "gone")})
    monkeypatch.setattr(packaging, "needs", lambda s: [])
    built = []
    res = packaging.generate_installer(slug, ask=lambda m: True, build_fn=fake_build(built))
    assert res["ok"] is False and "exist" in res["message"].lower()
    assert built == []


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only: copies a fake build into a temp installers folder")
def test_windows_fake_build_lands_in_the_installers_folder(pushed, isolated, monkeypatch):
    slug, _ = pushed
    dest = isolated / "installers"
    dest.mkdir()
    settings.save({"installer_dir": str(dest)})
    monkeypatch.setattr(packaging, "needs", lambda s: [])
    res = packaging.generate_installer(slug, ask=lambda m: True, build_fn=fake_build([]))
    assert res["ok"] and (dest / "Shop-Setup-1.2.exe").read_bytes() == b"MZ-new"


# ---------------------------------------------------------------- review round: yes really leads to a build
INNO_MSG = "Inno Setup is missing. Install it from jrsoftware.org/isdl.php, then click the button again."


def test_inno_missing_says_so_plainly_and_builds_nothing(pushed, isolated, monkeypatch):
    slug, _ = pushed
    settings.save({"installer_dir": str(isolated)})
    monkeypatch.setattr(packaging, "needs", lambda s: [packaging.INNO_MISSING])
    asked, built = [], []
    res = packaging.generate_installer(slug, ask=lambda m: asked.append(m) or True, build_fn=fake_build(built))
    assert res == {"ok": False, "message": INNO_MSG} and built == []


def test_yes_installs_the_tools_before_the_build(pushed, isolated, monkeypatch):
    slug, _ = pushed
    settings.save({"installer_dir": str(isolated)})
    monkeypatch.setattr(packaging, "needs", lambda s: ["PyInstaller in the project's .venv"])
    order = []
    monkeypatch.setattr(packaging, "install_tools", lambda s, missing: order.append("install"))
    packaging.generate_installer(slug, ask=lambda m: True,
                                 build_fn=lambda s: order.append("build") or fake_build([])(s))
    assert order == ["install", "build"]


def test_install_tools_makes_venv_then_pip_installs_pyinstaller(pushed):
    slug, folder = pushed
    calls = []

    def run(cmd, cwd, timeout):
        calls.append((cmd, timeout))
        if "venv" in cmd:
            py = packaging.venv_python(folder)
            py.parent.mkdir(parents=True, exist_ok=True)
            py.write_bytes(b"")
        return 0, "ok"
    packaging.install_tools(slug, ["the project's .venv (create it)", "PyInstaller in the project's .venv"], run=run)
    assert "venv" in calls[0][0] and "-I" in calls[0][0]
    assert any("pyinstaller" in c for c, _ in calls) and all(t > 0 for _, t in calls)
    assert "ok" in (folder / "reports" / "package.log").read_text(encoding="utf-8")


def test_install_tools_failure_is_plain_and_logged(pushed):
    slug, folder = pushed
    packaging.venv_python(folder).parent.mkdir(parents=True)
    packaging.venv_python(folder).write_bytes(b"")
    with pytest.raises(packaging.PackagingError) as e:
        packaging.install_tools(slug, ["PyInstaller in the project's .venv"], run=lambda c, w, t: (1, "boom no network"))
    assert "PyInstaller" in str(e.value) and "boom" in (folder / "reports" / "package.log").read_text(encoding="utf-8")


def test_needs_and_build_use_isolated_python(pushed, monkeypatch):
    slug, folder = pushed
    py = packaging.venv_python(folder)
    py.parent.mkdir(parents=True)
    py.write_bytes(b"")
    seen = []
    monkeypatch.setattr(packaging, "_run", lambda cmd, cwd, t: seen.append(cmd) or (0, ""))
    packaging.needs(slug)
    assert seen and all("-I" in c for c in seen)
    cmd = packaging.pyinstaller_command(py, folder, folder / "main.py", "Shop", folder / "i.ico", False)
    assert cmd[1] == "-I"


def test_smoke_environment_has_no_secrets(monkeypatch):
    for k, v in {"ANTHROPIC_API_KEY": "x", "GITHUB_TOKEN": "x", "GH_TOKEN": "x", "MY_SECRET": "x", "SOME_KEY": "x",
                 "PATH": "keep", "SystemRoot": "keep"}.items():
        monkeypatch.setenv(k, v)
    env = packaging.clean_env()
    assert not [k for k in env if k.upper().startswith(("ANTHROPIC_", "GITHUB")) or
                any(w in k.upper() for w in ("TOKEN", "KEY", "SECRET"))]
    assert env.get("PATH") == "keep"


def test_unc_folder_is_refused():
    with pytest.raises(packaging.PackagingError) as e:
        packaging.check_installer_folder(r"\\server\share\installers")
    assert "network" in str(e.value).lower()


def test_bad_installer_dir_is_refused_when_saving_settings(srv, isolated):
    before = settings.load()["installer_dir"]
    status, data = srv.call("POST", "/api/settings", {"installer_dir": str(isolated / "gone")})
    assert status == 400 and "exist" in data["error"].lower()
    assert settings.load()["installer_dir"] == before
    good = isolated / "good"
    good.mkdir()
    assert srv.call("POST", "/api/settings", {"installer_dir": str(good)})[0] == 200
    assert settings.load()["installer_dir"] == str(good)


# ---------------------------------------------------------------- guards, timeout, state
def test_claim_is_atomic_and_released():
    import threading
    wins = []
    gate = threading.Barrier(8)

    def go():
        gate.wait()
        wins.append(packaging.claim_installer("race"))
    ts = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert wins.count(True) == 1 and packaging.is_installing("race")
    packaging.release_installer("race")
    assert not packaging.is_installing("race") and packaging.claim_installer("race")
    packaging.release_installer("race")


def test_state_route_reports_installing(srv, pushed):
    slug, _ = pushed
    assert packaging.claim_installer(slug)
    try:
        assert srv.call("GET", f"/api/projects/{slug}/installer-state")[1]["installing"] is True
    finally:
        packaging.release_installer(slug)
    assert srv.call("GET", f"/api/projects/{slug}/installer-state")[1]["installing"] is False


def test_build_refuses_when_another_build_runs_in_the_same_folder(pushed):
    slug, _ = pushed
    lock = packaging.build_lock(slug)
    assert lock.acquire(blocking=False)
    try:
        with pytest.raises(packaging.PackagingError) as e:
            packaging.build(slug, runner=lambda c, w, t: (1, ""))
        assert "already" in str(e.value).lower()
    finally:
        lock.release()


def make_app():
    hub = EventHub(projects.history_file)
    return App(engine=engine_mod.Engine(hub, client_factory=lambda o: None), hub=hub)


def test_approval_card_text_and_timeout_counts_as_no(pushed, monkeypatch):
    from app import routes_work
    slug, _ = pushed
    app = make_app()
    events = []
    monkeypatch.setattr(app.hub, "publish", lambda s, ev: events.append(ev))
    monkeypatch.setattr(routes_work, "APPROVAL_TIMEOUT", 0.3)
    try:
        assert routes_work._ask_build_tools(app, slug, ["PyInstaller in the project's .venv"]) is False
        assert app.engine.pending == {}
    finally:
        app.engine.shutdown()
    card = next(e for e in events if e.get("type") == "approval")
    text = " ".join(str(v) for v in card.values())
    assert "PyInstaller" in text and ".venv" in text and "started once" in text


def test_installing_flag_is_always_cleared(pushed, monkeypatch):
    from app import routes_work
    slug, _ = pushed
    app = make_app()
    monkeypatch.setattr(packaging, "generate_installer", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert packaging.claim_installer(slug)
    try:
        routes_work._build_installer(app, slug)
    finally:
        app.engine.shutdown()
    assert not packaging.is_installing(slug)


def test_installer_state_git_is_cached_and_has_a_timeout(pushed, monkeypatch):
    from app import github
    slug, _ = pushed
    monkeypatch.setattr(packaging, "STATE_TTL", 5)
    packaging.clear_state_cache()
    calls = []
    real = github._git
    monkeypatch.setattr(github, "_git", lambda *a, **k: calls.append(k) or real(*a, **k))
    packaging.installer_state(slug)
    n = len(calls)
    assert n and all(k.get("timeout") == 15 for k in calls)
    packaging.installer_state(slug)
    assert len(calls) == n
    packaging.clear_state_cache(slug)
    packaging.installer_state(slug)
    assert len(calls) == 2 * n
