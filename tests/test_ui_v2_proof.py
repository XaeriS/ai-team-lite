"""Runs the browser check of the proof cards (tests/ui_v2_proof.py, V2-3 and V2-4) under pytest."""
import subprocess
import sys

from test_ui_usage_io import ROOT, _require_playwright


def test_hard_part_card_and_proofs_in_the_window(tmp_path):
    _require_playwright()
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "ui_v2_proof.py"), str(tmp_path)], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=600, encoding="utf-8", errors="replace")
    tail = "\n".join((r.stdout + r.stderr).splitlines()[-30:])
    assert r.returncode == 0, f"ui_v2_proof.py exited {r.returncode}; last 30 lines:\n{tail}"
