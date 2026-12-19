"""REQ-19 (Delivery): installer script (Start menu, icon, optional desktop shortcut, uninstaller, no admin), GitHub
tests file, release only with approval, and the clean-up that must come before the push. Offline: nothing is built."""
import asyncio
from pathlib import Path

from app import engine as engine_mod, iterations, packaging, projects, settings, shipping, tools
from app.events import EventHub
from fakeclaude import FakeClient


def test_req19_installer_script_has_start_menu_icon_optional_shortcut_uninstaller_no_admin():
    iss = packaging.iss_script(name="Demo", version="1.2", publisher="Me", app_id="abc", dist=Path("C:/d"),
                               icon=Path("C:/i.ico"), out_dir=Path("C:/o"), out_name="Demo-Setup")
    assert "PrivilegesRequired=lowest" in iss                      # no admin rights
    assert 'Name: "{group}\\{#AppName}"' in iss                    # Start menu
    assert "SetupIconFile=C:" in iss and "i.ico" in iss            # icon
    assert 'Tasks: desktopicon' in iss and '[Tasks]' in iss        # optional desktop shortcut
    assert "{uninstallexe}" in iss                                 # uninstaller


def test_req19_add_ci_writes_the_github_tests_file(isolated):
    slug = projects.create("Req19ci")["slug"]
    out = shipping.write_ci(slug)
    assert out.is_file() and out.as_posix().endswith(".github/workflows/tests.yml")
    assert "pytest" in out.read_text(encoding="utf-8")


def test_req19_every_github_step_asks_the_user():
    from app import rules   # V2-6: an ask rule for each, in every mode
    for strict in (False, True):
        ask = rules.permission_settings(strict)["permissions"]["ask"]
        assert {"mcp__aiteam__github_create_repo", "mcp__aiteam__github_push", "mcp__aiteam__github_release"} <= set(ask)


def test_req19_release_is_held_until_the_final_cleanup_after_the_last_code_change(isolated, monkeypatch):
    slug = projects.create("Req19rel")["slug"]
    settings.save({"version_cleanup": True})   # the test fixture switches it off by default
    monkeypatch.setattr(iterations, "load", lambda s: [{"n": 3, "kind": "cleanup", "name": "Clean-up", "status": "planned"}])
    assert "not done yet" in iterations.cleanup_before_push(slug)


def test_req19_release_tool_needs_a_repository_and_an_installer(isolated):
    p = projects.create("Req19tool")
    slug = p["slug"]
    hub = EventHub(projects.history_file)
    eng = engine_mod.Engine(hub, client_factory=lambda o: FakeClient(o, None))
    _, chosen = tools.build_server(eng.session(slug))
    handler = {t.name: t.handler for t in chosen}["github_release"]
    run = lambda a: asyncio.run_coroutine_threadsafe(handler(a), eng.loop).result(5)
    assert "no GitHub repository" in run({})["content"][0]["text"]
    projects.update(slug, github_repo="me/x")
    assert "no installer yet" in run({})["content"][0]["text"]
    eng.shutdown()
