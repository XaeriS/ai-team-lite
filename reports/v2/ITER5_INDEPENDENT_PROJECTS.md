# Iteration 5: projects that survive the app, Repair, backup check (2026-12-19)

## What changed
- **Own Python (V2-9).** Projects use a Python kept apart from the app (`%LOCALAPPDATA%\AI Team Lite Projects Python`, about
  55 MB, shared by all projects). Moving, updating or removing the app does not touch it.
- **Health check and Repair.** At start-up and every 30 minutes the app looks at every project. A broken or moved one gets a line
  under its name and a Repair button. Repair keeps the installed packages when it can, and otherwise makes the environment again.
- **Backup check (V2-10).** The app says when work is not on GitHub. "Back up now" saves it to a branch `ai-team-backup`. It
  never touches the project's own branches and leaves out files that look like keys, and files over 95 MB.

Code: `app/envs.py`, `app/care.py`, `app/github.py`.

## Proof (`spikes/iter5_move.py`, with a real copy of the app)
| Check | Result |
|---|---|
| App folder moved: both 2.0 projects still start | Yes |
| A project made the 1.x way stops, and the app finds it by itself | Yes |
| Repair on that project | Works again in 3 s, packages kept |
| Repair on a damaged environment | Works again in 8 s, rebuilt |

`tests/test_v2_care.py` covers the details, including backups to a local stand-in for GitHub.

## Limits
- Projects from 1.x still depend on the 1.x app until Repair is used once in 2.0 (or until the import in iteration 11).
- The backup was tested with a local repository, not with a real GitHub account.
- The kept Python stays when the app is uninstalled, because the projects need it; the uninstaller says so.
