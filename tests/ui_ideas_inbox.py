"""Browser test of the Ideas inbox (CR-14, REQ-31). Standalone script like ui_v10.py (not collected by pytest).
Written before the UI exists. Expected element ids (developer: use these):
  #ideasBtn (sidebar button), #ideasPage (heading "Ideas"), #ideaTarget (the "For:" picker), #ideaTitle, #ideaBody,
  #ideaAdd, .idea (one row per idea, shows its target name), #fltTarget, #fltStatus, #fltSource (Mine / Feedback),
  button text "Drop" on a row -> confirmation dialog #dropDlg with #dropReason and #dropOk.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "ui-shots")
OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp())
(tmp / "d").mkdir()
(tmp / "d" / "settings.json").write_text(json.dumps({"setup_complete": True, "auth_mode": "subscription",
                                                     "subscription_signed_in": True, "user_name": "Fred", "advanced_mode": True,
                                                     "workspace_dir": str(tmp / "ws")}))
env = {**os.environ, "AITEAM_HOME": str(tmp / "d"), "AITEAM_SECRETS_FILE": str(tmp / "s.json")}
proc = subprocess.Popen([sys.executable, str(HERE / "demo_server.py")], env=env, stdout=subprocess.PIPE, text=True)
url = proc.stdout.readline().strip()
fails, errs = [], []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 920})
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)

        # a project to target
        page.evaluate("""async () => { const t = window.TOKEN || ''; }""")
        page.click("#ideasBtn", timeout=5000)
        expect(page.locator("#ideasPage")).to_contain_text("Ideas", timeout=5000)
        check("heading says Ideas", page.locator("#ideasPage h1, #ideasPage h2").first.inner_text().strip() == "Ideas")

        opts = page.locator("#ideaTarget option").all_inner_texts()
        check("picker lists AI Team Lite", any("AI Team Lite" in o for o in opts), str(opts))
        check("picker lists New project", any("New project" in o for o in opts), str(opts))
        check("For: label present", "For:" in page.locator("#ideasPage").inner_text())

        # add an idea for AI Team Lite and one for a new project
        page.select_option("#ideaTarget", label=next(o for o in opts if "AI Team Lite" in o))
        page.fill("#ideaTitle", "Add a dark mode")
        page.click("#ideaAdd")
        expect(page.locator(".idea", has_text="Add a dark mode")).to_be_visible(timeout=5000)
        check("idea shows its target", "AI Team Lite" in page.locator(".idea", has_text="Add a dark mode").inner_text())

        page.select_option("#ideaTarget", label=next(o for o in opts if "New project" in o))
        page.fill("#ideaTitle", "A recipe app")
        page.click("#ideaAdd")
        expect(page.locator(".idea", has_text="A recipe app")).to_be_visible(timeout=5000)
        check("two ideas listed", page.locator(".idea").count() == 2)

        # duplicate refused with a visible message
        page.select_option("#ideaTarget", label=next(o for o in opts if "AI Team Lite" in o))
        page.fill("#ideaTitle", "add a DARK mode")
        page.click("#ideaAdd")
        page.wait_for_timeout(800)
        check("duplicate not added", page.locator(".idea").count() == 2)
        check("duplicate message shown", "already" in page.locator("#ideasPage").inner_text().lower() or
              "already" in page.locator("body").inner_text().lower())
        page.screenshot(path=OUT / "ideas-inbox.png")

        # filters
        page.select_option("#fltTarget", label=next(o for o in page.locator("#fltTarget option").all_inner_texts() if "New project" in o))
        check("target filter narrows", page.locator(".idea").count() == 1 and "recipe" in page.locator(".idea").first.inner_text())
        page.select_option("#fltTarget", index=0)
        check("target filter reset shows all", page.locator(".idea").count() == 2)
        page.select_option("#fltStatus", label=next(o for o in page.locator("#fltStatus option").all_inner_texts() if "Dropped" in o))
        check("status filter narrows (none dropped)", page.locator(".idea").count() == 0)
        page.select_option("#fltStatus", index=0)
        page.select_option("#fltSource", label=next(o for o in page.locator("#fltSource option").all_inner_texts() if "Feedback" in o))
        check("source filter Feedback hides mine", page.locator(".idea").count() == 0)
        page.select_option("#fltSource", label=next(o for o in page.locator("#fltSource option").all_inner_texts() if "Mine" in o))
        check("source filter Mine shows mine", page.locator(".idea").count() == 2)
        page.select_option("#fltSource", index=0)

        # drop asks for confirmation and a reason
        row = page.locator(".idea", has_text="A recipe app")
        row.locator("button", has_text="Drop").click()
        expect(page.locator("#dropDlg")).to_be_visible()
        page.click("#dropOk")
        page.wait_for_timeout(600)
        check("drop without reason keeps the idea", page.locator(".idea", has_text="A recipe app").count() == 1)
        page.fill("#dropReason", "not for now")
        page.click("#dropOk")
        page.select_option("#fltStatus", label=next(o for o in page.locator("#fltStatus option").all_inner_texts() if "Dropped" in o))
        expect(page.locator(".idea", has_text="A recipe app")).to_be_visible(timeout=5000)
        check("dropped idea shows its reason", "not for now" in page.locator(".idea").first.inner_text())

        # Enter in the reason box drops the idea (it must not act like "Keep it")
        page.select_option("#fltStatus", index=0)
        page.locator(".idea", has_text="Add a dark mode").locator("button", has_text="Drop").click()
        expect(page.locator("#dropDlg")).to_be_visible()
        page.fill("#dropReason", "too late")
        page.press("#dropReason", "Enter")
        expect(page.locator("#dropDlg")).to_be_hidden(timeout=5000)
        dark = page.locator(".idea", has_text="Add a dark mode")
        expect(dark).to_contain_text("Dropped", timeout=5000)
        check("Enter in the reason drops the idea", "too late" in dark.inner_text())

        # a dropped idea offers Restore instead of Not now (CR-14 update); the reason shows only while it is dropped
        check("dropped idea has Restore, not Not now", dark.locator("button", has_text="Not now").count() == 0)
        dark.locator("button", has_text="Restore").click()
        expect(page.locator(".idea", has_text="Add a dark mode").locator("button", has_text="Restore")).to_have_count(0, timeout=5000)
        check("restored idea is back in the inbox", "New" in page.locator(".idea", has_text="Add a dark mode").inner_text())
        check("no reason shown once not dropped",
              "Reason:" not in page.locator(".idea", has_text="Add a dark mode").inner_text())
        b.close()
finally:
    proc.kill()
check("no JavaScript errors", not errs, str(errs))
print("FAILED: " + ", ".join(fails) if fails else "ALL PASSED")
sys.exit(1 if fails else 0)
