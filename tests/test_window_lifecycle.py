"""CR-8 step 1: the window can be destroyed while the app stays in the tray, and rebuilt on demand.
Written BEFORE the code. No real GUI: fake window objects. Runs on Linux CI too.

Assumed interface (app/main.py unless noted):
  Bridge.rebuild_requested  threading.Event: set by Bridge.show() when there is no window; the main loop waits on it.
  Bridge.quit_requested     threading.Event: set by Bridge.quit() so the main loop (waiting without a window) ends.
  Bridge.free_window        bool, default True: with close_to_tray on, closing destroys the window instead of hiding it.
  handle_closing(bridge, app) -> bool   the old on_closing closure moved to module level. False cancels the close.
  statusicon.StatusIcon.update(): when platform.hwnd() is falsy, overlay and flash calls are skipped, tray is still set;
                                  when the handle comes back, the overlay is set again from the current state.
  taskbar_win.WinTaskbar: set_overlay / flash do nothing (no exception) while find_hwnd() returns 0.
"""
import sys
import threading
from types import SimpleNamespace

from app import settings


class FakeWindow:
    def __init__(self):
        self.calls = []

    def show(self):
        self.calls.append("show")

    def restore(self):
        self.calls.append("restore")

    def hide(self):
        self.calls.append("hide")

    def destroy(self):
        self.calls.append("destroy")


class FakeTray:
    def __init__(self, ok=True):
        self.ok, self.told, self.statuses = ok, 0, []

    def ensure(self):
        return self.ok

    def notify_once(self):
        self.told += 1

    def set_status(self, colour, tooltip):
        self.statuses.append((colour, tooltip))

    def stop(self):
        pass


def _bridge(window=True):
    from app import main
    b = main.Bridge()
    b.tray = FakeTray()
    b.window = FakeWindow() if window else None
    return b


def _app():
    return SimpleNamespace(engine=SimpleNamespace(project_state=lambda slug, p: "idle"))


# ------------------------------------------------------------------ Bridge.show
def test_cr8_show_without_window_requests_rebuild():
    b = _bridge(window=False)
    assert not b.rebuild_requested.is_set()
    b.show()
    assert b.rebuild_requested.is_set()


def test_cr8_show_wakes_a_waiting_main_loop():
    b = _bridge(window=False)
    woke = []
    t = threading.Thread(target=lambda: woke.append(b.rebuild_requested.wait(5)))
    t.start()
    b.show()
    t.join(6)
    assert woke == [True]


def test_cr8_show_with_window_shows_and_restores_without_rebuild():
    b = _bridge()
    b.show()
    assert b.window.calls == ["show", "restore"]
    assert not b.rebuild_requested.is_set()


# ------------------------------------------------------------------ closing
def test_cr8_close_to_tray_destroys_window_instead_of_hiding():
    from app import main
    settings.save({"close_to_tray": True})
    b = _bridge()
    b.free_window = True
    # Real GUI proof (2026-12-07): calling window.destroy() inside the closing event crashes pywebview with a .NET
    # "Unhandled Exception". Returning True lets the close go through, which destroys the window (WebView2 freed).
    assert main.handle_closing(b, _app()) is True
    assert b.destroying is True and "hide" not in b.window.calls
    assert b.quitting is False         # the app keeps running
    assert not b.quit_requested.is_set()


def test_cr8_close_to_tray_tells_the_user_once():
    from app import main
    settings.save({"close_to_tray": True})
    b = _bridge()
    main.handle_closing(b, _app())
    assert b.tray.told == 1


def test_cr8_close_to_tray_without_a_working_tray_closes_normally():
    from app import main
    settings.save({"close_to_tray": True})
    b = _bridge()
    b.tray = FakeTray(ok=False)
    assert main.handle_closing(b, _app()) is True
    assert "destroy" not in b.window.calls and "hide" not in b.window.calls


def test_cr8_close_with_tray_setting_off_quits_as_today():
    from app import main
    settings.save({"close_to_tray": False})
    b = _bridge()
    assert main.handle_closing(b, _app()) is True     # allowed to close: the app ends
    assert "destroy" not in b.window.calls and "hide" not in b.window.calls


def test_cr8_close_with_tray_setting_off_still_checks_busy_projects(monkeypatch):
    """The warning rule is unchanged: the busy check still runs (we only prove it is consulted)."""
    from app import main, projects
    settings.save({"close_to_tray": False})
    asked = []
    monkeypatch.setattr(projects, "list_projects", lambda *a, **k: asked.append(1) or [])
    main.handle_closing(_bridge(), _app())
    assert asked


# ------------------------------------------------------------------ quit
def test_cr8_quit_with_window_destroys_it():
    b = _bridge()
    b.quit()
    assert b.quitting is True
    assert "destroy" in b.window.calls


def test_cr8_quit_without_window_does_not_fail_and_ends_the_wait():
    b = _bridge(window=False)
    b.quit()
    assert b.quitting is True
    assert b.quit_requested.is_set()


# ------------------------------------------------------------------ taskbar without a window
def test_cr8_winTaskbar_skips_overlay_and_flash_without_window_handle():
    from app import taskbar_win
    tb = taskbar_win.WinTaskbar(lambda: 0)
    tb.set_overlay("green", "AI Team Lite: 1 project working")    # must not raise
    tb.flash(True)
    tb.flash(False)


class Plat:
    def __init__(self):
        self.hwnd_value = None
        self.calls = []

    def hwnd(self):
        return self.hwnd_value

    def set_overlay(self, c, t):
        self.calls.append(("overlay", c))

    def set_tray(self, c, t):
        self.calls.append(("tray", c))

    def flash(self, on):
        self.calls.append(("flash", on))


def _status(plat, states):
    from app import statusicon
    return statusicon.StatusIcon(plat, lambda: list(states), window_in_front=lambda: False, flash_enabled=lambda: True)


def test_cr8_status_skips_overlay_and_flash_while_window_gone_but_tray_keeps_dot(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    p = Plat()
    ic = _status(p, ["needs you"])
    ic.update()
    kinds = [k for k, _ in p.calls]
    assert ("tray", "orange") in p.calls          # coloured dot stays in the tray
    assert "overlay" not in kinds and "flash" not in kinds


def test_cr8_status_sets_overlay_again_when_window_is_rebuilt(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    p = Plat()
    ic = _status(p, ["working"])
    ic.update()
    assert ("overlay", "green") not in p.calls
    p.hwnd_value = 4242                           # window rebuilt
    ic.update()
    assert ("overlay", "green") in p.calls        # from the current state, without an explicit reset


def test_cr8_status_colour_changes_while_window_gone_reach_the_tray(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    p = Plat()
    states = ["working"]
    ic = _status(p, states)
    ic.update()
    states[:] = ["needs you"]
    ic.update()
    assert [c for k, c in p.calls if k == "tray"] == ["green", "orange"]
