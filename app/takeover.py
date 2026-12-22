"""V2-13: 2.0 takes over from 1.x in place: same folder, settings, Claude sign-in, saved keys and projects list, because it has
the same identity (app/identity.py). Before 2.0 writes anything there for the first time, the small settings files of 1.x are
copied to "1.x-backup", so 1.x can be put back. Sign-in and keys are not copied: they stay where they are."""
from __future__ import annotations

import logging
import shutil

from . import paths

log = logging.getLogger(__name__)
BACKUP = "1.x-backup"
FILES = ("settings.json", "external-projects.json", "known-projects.json", "lessons.json", "run-journal.json", "interrupted.json",
         "usage.json", "usage-log.jsonl", "time-log.jsonl")


def keep_1x_settings() -> bool:
    """Once, at the first start of 2.0 over a 1.x data folder. True when a copy was made."""
    data = paths.data_dir()
    mark, dest = data / "started-with-2.0", data / BACKUP
    if mark.exists():
        return False
    made = False
    if (data / "settings.json").exists():
        dest.mkdir(exist_ok=True)
        for name in FILES:
            if (data / name).is_file():
                shutil.copy2(data / name, dest / name)
        if (data / "project-state").is_dir():
            shutil.copytree(data / "project-state", dest / "project-state", dirs_exist_ok=True)
        made = True
        log.info("1.x settings copied to %s", dest)
    mark.write_text("AI Team Lite 2.0 has used this folder.\n", encoding="utf-8")
    return made
