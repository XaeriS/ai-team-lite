"""Who this copy of AI Team Lite is (V2-12).

While 2.0 is a preview it installs and runs beside 1.x: its own name, data folder, Claude sign-in, Credential Manager
entries, registry keys, Start menu entry, instance port and hidden test desktop, so the two never touch each other.
At the switch from 1.x (V2-13) PREVIEW becomes False and 2.0 takes over 1.x's identity.
installer/build.sh reads these values, and a test checks that installer/ai-team.nsi uses the same defaults.
"""
from __future__ import annotations

PREVIEW = True
PRODUCT = "AI Team Lite"

APP_NAME = "AI Team Lite 2 Preview" if PREVIEW else PRODUCT     # window title, data folder, launcher, Start menu
REG_KEY = "AITeamLite2Preview" if PREVIEW else "AITeamLite"     # HKCU\Software\<key> and the uninstall entry
INSTANCE_PORT = 47825 if PREVIEW else 47824                     # 1.x uses 47824, AI Team (expert) 47823
TEST_DESKTOP = REG_KEY + "Tests"                                 # hidden Windows desktop for test runs
