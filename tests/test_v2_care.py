"""V2 iteration 5: projects independent of the app (V2-9), backups and folders that disappear (V2-10)."""
import os
import shutil
import subprocess
import time
import zipfile

import pytest

from app import care, envs, github, paths, projects, secrets_store, settings
import test_server

srv = test_server.srv
OLD = time.time() - 3 * care.DAY


def wheel(folder, name="minigreet", version="1.0"):
    """A tiny package, so nothing is downloaded."""
    folder.mkdir(parents=True, exist_ok=True)
    info = f"{name}-{version}.dist-info"
    with zipfile.ZipFile(folder / f"{name}-{version}-py3-none-any.whl", "w") as z:
        z.writestr(f"{name}.py", f"VERSION = '{version}'\n")
        z.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
        z.writestr(f"{info}/WHEEL", "Wheel-Version: 1.0\nGenerator: t\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr(f"{info}/RECORD", "")


@pytest.fixture(scope="module")
def ready_env(tmp_path_factory):
    """One environment made for real; each test gets a copy (making one takes seconds)."""
    folder = tmp_path_factory.mktemp("env")
    wheel(folder / "wheels")
    envs.make(folder)
    code, out = envs._run([envs.exe_of(folder / ".venv"), "-m", "pip", "install", "--no-index", "--find-links", "wheels", "minigreet"], folder, 120)
    assert code == 0, out
    return folder


@pytest.fixture
def project(isolated, ready_env, monkeypatch):
    monkeypatch.setattr(envs, "_in_an_app_folder", lambda home: False)   # the Python of these tests may be an app's own
    p = projects.create("Shop")
    folder = projects.project_dir(p["slug"])
    shutil.copytree(ready_env, folder, dirs_exist_ok=True)
    (folder / "requirements.txt").write_text("--no-index\n--find-links wheels\nminigreet==1.0\n")
    (folder / "main.py").write_text("import minigreet; print('hello', minigreet.VERSION)")
    return folder


def starts(folder):
    r = subprocess.run([str(envs.exe_of(folder / ".venv")), "main.py"], cwd=folder, capture_output=True, text=True, timeout=60)
    return r.stdout.strip() == "hello 1.0"


# ---- V2-9
def test_a_lost_python_is_found_and_repaired_without_installing_again(project, monkeypatch):
    assert envs.check(project) is None and starts(project)
    cfg = project / ".venv" / "pyvenv.cfg"
    cfg.write_text(cfg.read_text().replace(envs._config(project / ".venv")["home"], str(project / "gone")))
    assert envs.check(project)["kind"] == "broken"
    if paths.IS_WINDOWS:   # a Windows venv python.exe reads "home" from pyvenv.cfg; on Linux bin/python is a symlink to the real Python
        assert not starts(project)
    monkeypatch.setattr(envs, "_install", lambda *a: pytest.fail("nothing to install"))
    assert "packages were kept" in envs.repair(project)
    assert envs.check(project) is None and starts(project)


def test_an_environment_that_cannot_be_fixed_is_made_again(project):
    (project / ".venv" / "pyvenv.cfg").write_text("home = C:/nowhere\nversion = 3.1.0\n")
    said = envs.repair(project)
    assert "new Python environment" in said and starts(project)
    assert not list(project.glob("*before-repair*"))


def test_a_repair_that_fails_leaves_the_old_environment(project):
    (project / ".venv" / "pyvenv.cfg").write_text("home = C:/nowhere\nversion = 3.1.0\n")
    (project / "requirements.txt").write_text("--no-index\nnot-there==9\n")
    with pytest.raises(envs.EnvError, match="requirements.txt could not be installed"):
        envs.repair(project)
    assert "3.1.0" in (project / ".venv" / "pyvenv.cfg").read_text() and not list(project.glob("*before-repair*"))


def test_missing_environment_only_counts_when_the_project_needs_it(isolated):
    f = projects.project_dir(projects.create("Web page")["slug"])
    assert envs.check(f) is None
    (f / "run.bat").write_text("start index.html")
    assert envs.check(f) is None
    (f / "run.bat").write_text(".venv\\Scripts\\python main.py")
    assert envs.check(f)["kind"] == "missing"


def test_the_projects_python_is_a_clean_copy_outside_the_app(isolated, tmp_path, monkeypatch):
    app = tmp_path / "The App"
    for f in ("python/python.exe", "python/The App.exe", "python/Scripts/x.exe", "python/Lib/os.py", "python/Lib/site-packages/pip/a.py",
              "python/Lib/site-packages/pip-25.2.dist-info/METADATA", "python/Lib/site-packages/mcp/a.py", "app/main.py", "app/engine.py"):
        (app / f).parent.mkdir(parents=True, exist_ok=True)
        (app / f).write_text("x")
    (app / "python/include").mkdir()
    (app / "python/include/patchlevel.h").write_text('#define PY_VERSION  "3.12.99"')
    monkeypatch.setattr(paths, "install_dir", lambda: app)
    exe = envs.python()
    home = exe.parent
    assert home == paths.projects_python_dir() / "3.12.99" and not home.is_relative_to(app)
    have = {p.relative_to(home).as_posix() for p in home.rglob("*") if p.is_file()}
    assert have == {".complete", "python.exe", "Lib/os.py", "Lib/site-packages/pip/a.py", "Lib/site-packages/pip-25.2.dist-info/METADATA",
                    "include/patchlevel.h"}
    (home / "python.exe").unlink()
    assert envs.python().exists()                                  # damaged: put back in the same place
    assert envs._in_an_app_folder(app / "python") and not envs._in_an_app_folder(home)
    assert str(home) in paths.tool_path() and str(app / "python") not in paths.tool_path()


def test_repair_button(srv, isolated, project):
    (project / ".venv" / "pyvenv.cfg").write_text("home = C:/nowhere\nversion = 3.1.0\n")
    care.look_at_all(srv.app)
    row = next(p for p in srv.app.state()["projects"] if p["slug"] == "shop")
    assert row["care"][0]["kind"] == "env" and "cannot start" in row["care"][0]["text"]
    projects.update("shop", phase="review", launch={"command": ".venv\\Scripts\\python main.py", "url": ""})
    assert srv.call("POST", "/api/projects/shop/launch", {})[0] == 409
    assert srv.call("POST", "/api/projects/shop/repair", {})[0] == 200
    end = time.time() + 90
    while ("shop" in care._working or care.items("shop")) and time.time() < end:
        time.sleep(0.1)
    assert care.items("shop") == [] and starts(project)
    assert any("Repaired" in str(e.get("text")) for e in srv.app.hub.history("shop"))
    assert srv.call("POST", "/api/projects/nope/repair", {})[0] == 404


# ---- V2-10
def git(folder, *args):
    r = subprocess.run([paths.git_exe(), "-c", "user.name=T", "-c", "user.email=t@t", *args], cwd=folder, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.fixture
def hub(isolated, monkeypatch):
    """GitHub replaced by a folder on this PC."""
    bare = isolated / "server.git"
    bare.mkdir()
    git(bare, "init", "--bare", "-b", "main")
    monkeypatch.setattr(github, "check", lambda: {"login": "sam", "id": 1, "name": "Sam"})
    monkeypatch.setattr(github, "token", lambda: "t")
    monkeypatch.setattr(github, "repo_full_name", lambda u: "sam/shop" if u else "")
    monkeypatch.setattr(github, "address", lambda u: str(bare))   # F-26: the address is built for github.com
    monkeypatch.setattr(github, "create_repo", lambda name, private, d: {"full_name": "sam/" + name, "url": "https://x", "clone_url": str(bare),
                                                                         "private": private})
    monkeypatch.setattr(github, "repo_info", lambda n: {"private": True, "can_push": True})
    secrets_store.set_secret("github_token", "t")
    return bare


@pytest.fixture
def work(isolated):
    projects.create("Shop")
    f = projects.project_dir("shop")
    projects.update("shop", created=OLD)
    (f / "main.py").write_text("print(1)")
    git(f, "add", "-A")
    git(f, "commit", "-m", "one")
    return f


def age(path, t=OLD):
    os.utime(path, (t, t))


def test_says_when_there_is_no_copy_or_old_work(work, hub):
    assert "No copy on GitHub" in care.look("shop")[0]["text"]
    care.mute("shop", True)
    assert care.look("shop") == []
    care.mute("shop", False)
    projects.update("shop", created=time.time())                      # a project of today is left in peace
    assert care.look("shop") == []
    projects.update("shop", created=OLD, github_clone=str(hub))
    git(work, "remote", "add", "origin", str(hub))
    git(work, "push", "-u", "origin", "main")
    assert care.look("shop") == []
    (work / "new.py").write_text("x")
    assert care.look("shop") == []                                    # younger than a day
    age(work / "new.py")
    assert "3 days" in care.look("shop")[0]["text"]
    github.back_up(work, str(hub))
    projects.update("shop", backup={"at": time.time()})
    assert care.look("shop") == []


def test_backup_takes_everything_and_touches_nothing(work, hub):
    git(work, "remote", "add", "origin", str(hub))
    git(work, "push", "-u", "origin", "main")
    (work / "main.py").write_text("print(2)")
    (work / "idée neuve.py").write_text("half done")
    (work / ".env.local").write_text("KEY=1")
    (work / "o365_token.txt").write_text("secret")
    (work / "staged.py").write_text("s")
    git(work, "add", "staged.py")
    before = git(work, "status", "--porcelain"), git(work, "rev-parse", "HEAD"), git(hub, "rev-parse", "main")
    got = github.back_up(work, str(hub))
    assert (git(work, "status", "--porcelain"), git(work, "rev-parse", "HEAD"), git(hub, "rev-parse", "main")) == before
    files = git(hub, "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "ai-team-backup").splitlines()
    assert {"main.py", "staged.py"} < set(files) and any("neuve" in f for f in files)
    assert sorted(got["left_out"]) == [".env.local", "o365_token.txt"] and not {".env.local", "o365_token.txt"} & set(files)
    assert git(hub, "show", "ai-team-backup:main.py") == "print(2)"
    (work / "main.py").write_text("print(3)")
    github.back_up(work, str(hub))                                    # again: builds on the last one, nothing forced
    assert git(hub, "show", "ai-team-backup:main.py") == "print(3)" and git(hub, "show", "ai-team-backup~1:main.py")


@pytest.mark.parametrize("still_there", [False, True])
def test_a_file_too_big_in_an_earlier_step_does_not_stop_the_backup(work, hub, monkeypatch, still_there):
    monkeypatch.setattr(github, "TOO_BIG", 1000)
    (work / "old.dll").write_bytes(b"x" * 5000)
    git(work, "add", "-A")
    git(work, "commit", "-m", "with the big file")
    if not still_there:
        git(work, "rm", "old.dll")
        git(work, "commit", "-m", "without it")
    head = git(work, "rev-parse", "HEAD")
    for fresh in (True, False):                                       # a new repository, then again later
        (work / "main.py").write_text(f"print({fresh})")
        got = github.back_up(work, str(hub), fresh)
        assert got["history_too_big"] == ["old.dll"] and got["left_out"] == (["old.dll"] if still_there else [])
        assert git(hub, "show", "ai-team-backup:main.py") == f"print({fresh})"
    sent = git(hub, "rev-list", "--objects", "--all")
    assert "old.dll" not in sent and "main.py" in sent
    assert git(work, "rev-parse", "HEAD") == head and (work / "old.dll").exists() == still_there


def test_backup_button_makes_a_private_repository(srv, work, hub):
    d = srv.call("GET", "/api/projects/shop/care")[1]
    assert d["backup"]["copy"] is False and d["backup"]["github"] is True
    assert srv.call("POST", "/api/projects/shop/backup", {"name": "shop copy"})[0] == 200
    end = time.time() + 60
    while ("shop" in care._working or care.items("shop")) and time.time() < end:
        time.sleep(0.05)
    assert care.items("shop") == [] and projects.load("shop")["github_clone"] == str(hub)
    assert git(hub, "rev-parse", "main") == git(work, "rev-parse", "HEAD")
    assert srv.call("GET", "/api/projects/shop/care")[1]["backup"]["files"] == 0


def test_not_while_the_team_works(srv, work, hub, monkeypatch):
    monkeypatch.setattr(srv.app.engine, "is_busy", lambda slug: True)
    for action in ("backup", "repair"):
        status, body = srv.call("POST", f"/api/projects/shop/{action}", {})
        assert status == 409 and "team is working" in body["error"]


def test_a_project_whose_folder_moved_continues_there(srv, work, tmp_path):
    projects.update("shop", plan_approved=True)
    srv.app.state()
    new = tmp_path / "elsewhere" / "My shop"
    new.parent.mkdir()
    work.rename(new)
    b = srv.app.state()["broken"]
    assert [(x["slug"], x["name"], x["folder_exists"]) for x in b] == [("shop", "Shop", False)]
    status, p = srv.call("POST", "/api/broken/shop/reload", {"folder": str(new)})
    assert status == 200 and p["moved"] and p["plan_approved"]         # the same project: its approval stays
    assert projects.project_dir("shop") == new.resolve() and srv.app.state()["broken"] == []


def test_another_folder_does_not_inherit_the_approvals(srv, work, tmp_path):
    projects.update("shop", plan_approved=True)
    srv.app.state()
    work.rename(tmp_path / "away")
    other = tmp_path / "other"
    (other / ".aiteam").mkdir(parents=True)
    (other / ".aiteam" / "project.json").write_text('{"slug": "shop", "name": "Shop", "created": 5}')
    status, p = srv.call("POST", "/api/broken/shop/reload", {"folder": str(other)})
    assert status == 200 and not p.get("moved") and not projects.load(p["slug"])["plan_approved"]


def test_deleted_or_removed_projects_are_not_reported(srv, work, tmp_path):
    srv.app.state()
    projects.delete("shop", "all")
    assert srv.app.state()["broken"] == [] and "shop" not in projects.known()
    settings.save({"workspace_dir": str(tmp_path / "other ws")})
    assert srv.app.state()["broken"] == []
