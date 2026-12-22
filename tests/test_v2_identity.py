"""V2-12 and V2-13: as a preview, 2.0 stays apart from 1.x; the finished 2.0 has 1.x's identity and takes over in place."""
import re
import runpy
from pathlib import Path

from app import auth, identity, main, paths, secrets_store, statusicon, winhelpers

ROOT = Path(__file__).resolve().parent.parent
V1 = {"name": "AI Team Lite", "reg": "AITeamLite", "port": 47824, "desktop": "AITeamLiteTests"}


def test_2_0_takes_over_the_identity_of_1x_everywhere(monkeypatch, tmp_path):
    assert not identity.PREVIEW
    monkeypatch.delenv("AITEAM_HOME", raising=False)
    monkeypatch.setattr(paths, "IS_WINDOWS", True)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert identity.APP_NAME == V1["name"]
    assert paths.data_dir() == tmp_path / identity.APP_NAME                 # own settings, logs, projects list
    assert auth.claude_config_dir().parent == tmp_path / identity.APP_NAME  # own Claude sign-in
    assert secrets_store.SERVICE == identity.APP_NAME                       # own Credential Manager entries
    assert main.INSTANCE_PORT == identity.INSTANCE_PORT == V1["port"]   # the two never run at once
    assert winhelpers.TEST_DESKTOP == identity.TEST_DESKTOP == V1["desktop"]
    assert identity.REG_KEY == V1["reg"]
    assert paths.default_workspace().name == f"{identity.APP_NAME} Projects"
    assert statusicon.tooltip_for([]).startswith(identity.APP_NAME)


def test_a_preview_would_still_stay_apart():
    src = (ROOT / "app" / "identity.py").read_text(encoding="utf-8").replace("PREVIEW = False", "PREVIEW = True")
    p = {}
    exec(src, p)
    assert p["APP_NAME"] != V1["name"] and p["REG_KEY"] != V1["reg"]
    assert p["INSTANCE_PORT"] not in (V1["port"], 47823) and p["TEST_DESKTOP"] != V1["desktop"]


def test_the_settings_of_1x_are_kept_aside_once(monkeypatch, tmp_path):
    from app import takeover
    monkeypatch.setenv("AITEAM_HOME", str(tmp_path))
    (tmp_path / "settings.json").write_text('{"user_name": "Ann"}', encoding="utf-8")
    (tmp_path / "project-state").mkdir()
    (tmp_path / "project-state" / "a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "claude").mkdir()
    (tmp_path / "claude" / "sign-in").write_text("private", encoding="utf-8")
    assert takeover.keep_1x_settings()
    kept = tmp_path / takeover.BACKUP
    assert "Ann" in (kept / "settings.json").read_text(encoding="utf-8") and (kept / "project-state" / "a.json").exists()
    assert not (kept / "claude").exists()                      # the sign-in is never copied
    (tmp_path / "settings.json").write_text("{}", encoding="utf-8")
    assert not takeover.keep_1x_settings() and "Ann" in (kept / "settings.json").read_text(encoding="utf-8")


def test_a_new_pc_has_nothing_to_keep(monkeypatch, tmp_path):
    from app import takeover
    monkeypatch.setenv("AITEAM_HOME", str(tmp_path))
    assert not takeover.keep_1x_settings() and not (tmp_path / takeover.BACKUP).exists()


def test_installer_defaults_match_identity():
    nsi = (ROOT / "installer" / "ai-team.nsi").read_text(encoding="utf-8")
    assert f'!define APPNAME "{identity.APP_NAME}"' in nsi
    assert f'!define REGKEY "{identity.REG_KEY}"' in nsi
    assert "!ifndef APPNAME" in nsi and "!ifndef REGKEY" in nsi
    # the installer closes only its own launcher, by the name it is built with
    assert 'taskkill /F /T /IM "${APPNAME}.exe"' in nsi
    assert '"AI Team Lite.exe"' not in nsi


def test_build_script_takes_the_identity_from_the_app():
    sh = (ROOT / "installer" / "build.sh").read_text(encoding="utf-8")
    assert "app/identity.py" in sh
    assert 'cp "$STAGE/python/pythonw.exe" "$STAGE/python/$APPNAME.exe"' in sh
    assert '-DAPPNAME="$APPNAME"' in sh and '-DREGKEY="$REGKEY"' in sh
    i = runpy.run_path(str(ROOT / "app" / "identity.py"))                  # build.sh reads it without the app
    assert (i["APP_NAME"], i["REG_KEY"]) == (identity.APP_NAME, identity.REG_KEY)


def test_version_is_2_0_in_every_place():
    from app import __version__
    assert __version__ == "2.0.0"
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "2.0.0"
    assert re.search(r"^## 2\.0\.0", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
