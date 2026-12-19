"""Build the installer on this Windows PC from an installed AI Team Lite, without downloading anything (releases are still
built by installer/build.sh on GitHub). Python, its packages and Git come from that installed copy, after checking that the
packages are the versions in requirements.txt and that no packaged file was changed; the app comes from this folder.

  python installer/build_local.py "<installed AI Team Lite>" "<makensis.exe>" "<empty output folder>"
"""
import base64
import csv
import hashlib
import runpy
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check_packages(site: Path) -> list[str]:
    """What differs from requirements.txt or from what each package says it installed."""
    wrong, versions = [], {}
    for info in site.glob("*.dist-info"):
        name, _, version = info.name.removesuffix(".dist-info").rpartition("-")
        versions[name.lower().replace("_", "-")] = version
        if name == "pip":   # comes with Python itself, whose builders change its small launchers (stripped)
            continue
        for row in csv.reader((info / "RECORD").read_text(encoding="utf-8").splitlines()):
            if len(row) < 2 or not row[1].startswith("sha256="):
                continue
            f = site / row[0]
            if row[0].startswith("..") or row[0].startswith("bin/") or row[0].endswith((".pyc", "INSTALLER", "RECORD", "REQUESTED")):
                continue
            want = row[1][7:]
            if not f.exists() or base64.urlsafe_b64encode(hashlib.sha256(f.read_bytes()).digest()).decode().rstrip("=") != want:
                wrong.append(f"{info.name}: {row[0]}")
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if "==" in line:
            name, version = line.split("#")[0].strip().split("==")
            if versions.get(name.lower().replace("_", "-")) != version:
                wrong.append(f"{name}: needs {version}, found {versions.get(name.lower().replace('_', '-'))}")
    return wrong


def main(source: str, makensis: str, out: str) -> int:
    src, build = Path(source), Path(out).resolve()
    ident = runpy.run_path(str(ROOT / "app" / "identity.py"))
    name, version = ident["APP_NAME"], (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if build.exists() and any(build.iterdir()):
        raise SystemExit("The output folder must be empty.")
    wrong = check_packages(src / "python" / "Lib" / "site-packages")
    if wrong:
        raise SystemExit("These packages are not as they should be:\n  " + "\n  ".join(wrong[:20]))
    t, stage = time.time(), build / "stage"
    launchers = ["AI Team Lite.exe", name + ".exe"]
    shutil.copytree(src / "python", stage / "python", ignore=shutil.ignore_patterns("__pycache__", *launchers))
    shutil.copytree(src / "git", stage / "git")
    shutil.copytree(ROOT / "app", stage / "app", ignore=shutil.ignore_patterns("__pycache__", "share.json"))
    shutil.copy2(stage / "python" / "pythonw.exe", stage / "python" / f"{name}.exe")
    shutil.copy2(ROOT / "README.md", stage / "README.txt")
    print(f"files ready after {time.time() - t:.0f} s, packing (a few minutes)", flush=True)
    setup = build / f"{name.replace(' ', '-')}-Setup-{version}.exe"
    subprocess.run([makensis, "-V2", "-INPUTCHARSET", "UTF8", f"-DVERSION={version}", f"-DSTAGE={stage}", f"-DOUTFILE={setup}", f"-DAPPNAME={name}",
                    f"-DREGKEY={ident['REG_KEY']}", str(ROOT / "installer" / "ai-team.nsi")], check=True)
    print(f"{setup}\n{setup.stat().st_size / 1e6:.0f} MB, sha256 {hashlib.sha256(setup.read_bytes()).hexdigest()}, {time.time() - t:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
