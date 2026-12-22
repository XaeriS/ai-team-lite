"""2.0 iteration 8: a preview's installer stays away from 1.x and from other folders; the carried-over parts."""
import re
from pathlib import Path

import pytest

from app import identity, paths, reset, secrets_store, settings, updates, voice

NSI = (Path(__file__).resolve().parent.parent / "installer" / "ai-team.nsi").read_text(encoding="utf-8")


@pytest.fixture
def preview(monkeypatch):
    """This copy as a preview beside 1.x."""
    monkeypatch.setattr(identity, "PREVIEW", True)
    monkeypatch.setattr(identity, "APP_NAME", "AI Team Lite 2 Preview")
    monkeypatch.setattr(paths, "APP_NAME", "AI Team Lite 2 Preview")
    monkeypatch.setattr(reset, "NAME", "AI Team Lite 2 Preview")


def test_installer_refuses_a_folder_with_something_else_in_it():
    check = NSI[NSI.index("Function CheckFolder"):NSI.index("Function FolderLeave")]
    for folder in ("app", "python", "git"):   # the folders an installation replaces
        assert f'FileExists}} "$INSTDIR\\{folder}\\*.*"' in check
    assert "MUI_PAGE_CUSTOMFUNCTION_LEAVE FolderLeave" in NSI
    section = NSI[NSI.index('Section "Install"'):]
    assert section.index("Call CheckFolder") < section.index("Abort") < section.index("RemovePrevious"), "a silent install too"


def test_installer_never_reports_success_when_files_are_missing():
    """Found live: in a folder that needs administrator rights it wrote nothing, said "done" and left dead shortcuts."""
    section = NSI[NSI.index('Section "Install"'):]
    assert section.index("SetErrorLevel 4") < section.index("File /r") < section.index("SetErrorLevel 5") \
        < section.index("CreateShortCut") and "write-test.tmp" in NSI
    check = NSI[NSI.index("Function CheckFolder"):NSI.index("Function FolderLeave")]
    assert check.index('StrCpy $1 "existed"') < check.index('${If} $1 == "new"') < check.index('RMDir "$INSTDIR"'), \
        "a folder an administrator prepared for this user stays"


def test_installer_names_the_app_it_is_about():
    """With two versions installed, "AI Team Lite was removed" must say which one."""
    for line in NSI.splitlines():
        if "AI Team Lite" in line and not line.lstrip().startswith(";"):
            assert re.search(r"!define APPNAME|Publisher|WELCOMEPAGE_TEXT", line), line


def test_a_silent_installation_downloads_no_ollama():
    assert 'StrCpy $WantOllama "0"' in NSI and "${NSD_Check} $BoxOllama" not in NSI


def test_preview_never_publishes_itself(preview, isolated, monkeypatch):
    called = []
    monkeypatch.setattr(updates.github, "create_repo", lambda *a, **k: called.append(1))
    monkeypatch.setattr(updates.github, "repo_info", lambda *a, **k: called.append(1))
    monkeypatch.setattr(updates.github, "publish", lambda *a, **k: called.append(1))
    for go in (lambda: updates.set_up_sharing("x"), lambda: updates.link_existing("XaeriS/x"), updates.push_version):
        with pytest.raises(RuntimeError, match="preview does not publish"):
            go()
    settings.save({"is_owner": True, "app_repo_clone": "https://github.com/x/y.git"})
    secrets_store.set_secret("app_repo_token", "t")
    assert updates.auto_push_if_owner_updated() is False and not called


def test_reset_of_the_preview_leaves_1x_alone(preview, monkeypatch, tmp_path):
    monkeypatch.delenv("AITEAM_HOME", raising=False)
    monkeypatch.setattr(paths, "IS_WINDOWS", True)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setattr(secrets_store, "has", lambda name: False)
    one, shared, two = tmp_path / identity.PRODUCT, tmp_path / "home" / ".ai-team-lite", tmp_path / identity.APP_NAME
    for d in (one, shared, two):
        d.mkdir(parents=True)
        (d / "settings.json").write_text("{}")
    reset.reset()
    assert not two.exists() and (one / "settings.json").exists() and (shared / "settings.json").exists()


def test_speech_model_is_taken_from_1x(preview, monkeypatch, tmp_path):
    monkeypatch.delenv("AITEAM_HOME", raising=False)
    monkeypatch.setattr(paths, "IS_WINDOWS", True)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    src = tmp_path / identity.PRODUCT / "voice-models" / "base"
    src.mkdir(parents=True)
    (src / "model.bin").write_bytes(b"model")
    (src / "config.json").write_text("{}")
    assert not voice.model_ready("base")
    out = voice.download_model("base")   # no internet needed
    assert (out / "model.bin").read_bytes() == b"model" and voice.model_ready("base") and (src / "model.bin").exists()
    monkeypatch.setattr(identity, "PREVIEW", False)
    assert not voice._copy_from_1x("base")
