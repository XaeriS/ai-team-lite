import pytest

from app import packaging


@pytest.fixture
def fake_env(tmp_path, monkeypatch):
    appdata = tmp_path / "Roaming"
    progdata = tmp_path / "ProgData"
    start_user = appdata / "Microsoft" / "Windows" / "Start Menu"
    start_common = progdata / "Microsoft" / "Windows" / "Start Menu"
    for d in (start_user / "Programs" / "Startup", start_user / "Programs" / "Sub", start_common / "Programs" / "Startup"):
        d.mkdir(parents=True)
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("ProgramData", str(progdata))
    return start_user, start_common


def test_startup_and_start_menu_refused(fake_env):
    su, sc = fake_env
    for d in (su, su / "Programs" / "Startup", su / "Programs" / "Sub", sc, sc / "Programs" / "Startup"):
        with pytest.raises(packaging.PackagingError):
            packaging.check_installer_folder(d)


def test_ordinary_folder_accepted(tmp_path, fake_env):
    d = tmp_path / "installers"
    d.mkdir()
    assert packaging.check_installer_folder(d) == d.resolve()
