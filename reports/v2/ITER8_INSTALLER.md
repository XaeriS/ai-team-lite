# Iteration 8: carried-over parts and the 2.0 installer

## The installer
- `AI-Team-Lite-2-Preview-Setup-2.0.0.exe`, 200 MB, installs in about 30 s. Not signed: Windows may ask "run anyway".
- It has its own name, shortcuts, uninstaller, settings and keys. 1.x stays as it is.
- **New:** it refuses a folder that holds another program or project (installing replaces the folders `app`, `python` and `git`).
- **New:** it checks that it can write in the folder, and that the files really arrived, before it makes shortcuts.
- Ollama is no longer downloaded by default. The speech model is copied from 1.x when it is there.
- The preview cannot publish itself to GitHub: friends' copies would have updated to it.
- `installer/build_local.py` builds it on this PC (about 7 minutes) from the installed 1.6.7's Python, packages and Git, after checking
  the packages' versions and files. Releases are still built on GitHub with `installer/build.sh`, which was not run for 2.0 yet.

## Proof (`spikes/iter8_installed.py`, with the installed copy's own Python)
| Check | Result |
|---|---|
| Folder that needs an administrator | Refused, nothing left behind |
| Folder with another project in it | Refused, its file is still there |
| Install, update over it, uninstall | All work; settings kept; 1.x's files and registry entries identical |
| Voice | A spoken sentence became "Please add a dark mode to the invoice tracker"; the end word "copy" stopped it |
| Spelling, English and French | Marked "recieve" and "teh", not "facture" |
| Usage | Window opens; shows Fred, Developer and Council |
| Memory | Measured for the app and per project |
| The app itself | Opens its window in about 6 s and ends when it is closed |

Checked first in a temporary folder (with the uninstall), then again in the copy that stays installed next to 1.x. Tests: `tests/test_v2_installer.py`. Full suite: 866 passed, 8 skipped, 0 failed.
Pictures in `screens/`: `v2-installed-spelling.png`, `v2-installed-usage.png` (made-up figures).

## Found by the live runs, and fixed
1. In a folder that needs administrator rights the installer wrote nothing, reported success and left dead shortcuts.
2. The first fix removed an empty folder that an administrator had prepared. It stays now.
3. "Reset" of the preview could have removed files of 1.x in one rare case.
4. The README still promised the sandbox that 2.0 no longer has.

## Limits
- The speech came from a Windows voice in a file, not from a person at the microphone. Windows does offer a microphone.
- Voice, spelling, usage and memory were checked; no team work was done with the installed copy (that is iteration 9).
- The installer's windows were not clicked through; it was run silently.
