"""Who this copy of AI Team Lite is (V2-12).

2.0 has taken over from 1.x (V2-13): same name, folder, settings and sign-in, so it installs over 1.x in place.
With PREVIEW = True it installs and runs beside it instead: its own name, data folder, Claude sign-in, Credential Manager
entries, registry keys, Start menu entry, instance port and hidden test desktop, so the two never touch each other.
installer/build.sh reads these values, and a test checks that installer/ai-team.nsi uses the same defaults.
"""
from __future__ import annotations

PREVIEW = False
PRODUCT = "AI Team Lite"

APP_NAME = "AI Team Lite 2 Preview" if PREVIEW else PRODUCT     # window title, data folder, launcher, Start menu
REG_KEY = "AITeamLite2Preview" if PREVIEW else "AITeamLite"     # HKCU\Software\<key> and the uninstall entry
INSTANCE_PORT = 47825 if PREVIEW else 47824                     # 1.x uses 47824, AI Team (expert) 47823
TEST_DESKTOP = REG_KEY + "Tests"                                 # hidden Windows desktop for test runs
