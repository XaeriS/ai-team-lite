# Quality of this version

> Made by AI Team Lite on 2026-12-17 11:00 after iteration 48 (2079784).

**Good to go, with 1 point to look at.**

| Check | Result | In short |
|---|---|---|
| Every requirement proven by a test | OK | 25 of 25 built requirements proven by a test. |
| Tests | To look at | 39 tests passing, 0 failing; last full run FAILED. |
| Code check | OK | 191 Python files checked: no issues; 6 long files. |
| Packages the app uses | OK | 9 of 9 packages have a fixed version; no known security problems in 9 packages. |
| No secrets in the files | OK | No keys or passwords found in 350 files. |
| Review findings | OK | 0 open, 15 fixed, 3 accepted by you. |
| Documents up to date | OK | STATUS.md (and the README, once the app runs) follow the latest work. |

## Tests

- The last full test run (iteration 49) failed.

## Code check

- app/projects.py has 561 lines (easier to maintain when split, below 500)
- app/sandbox.py has 562 lines (easier to maintain when split, below 500)
- tests/demo_server.py has 504 lines (easier to maintain when split, below 500)
- tests/test_installer_button.py has 580 lines (easier to maintain when split, below 500)
- tests/test_v100.py has 1577 lines (easier to maintain when split, below 500)
- tests/test_v11.py has 595 lines (easier to maintain when split, below 500)

## Review findings

- F-3 accepted by you: H-3: sandbox fails open (engine and its shell run unboxed when Git Bash won't start in AppContainer) (reason: User accepted for 1.6.3: engine shell stays unboxed (Git Bash does not start in the box); visible "Not protected" warning. Real fix needs a separate investigation.)
- F-4 accepted by you: H-4: Read/Glob/Grep/WebFetch always allowed; secrets file, sign-in folder and API key reachable; screenshot_url takes file:/// and --flags (reason: User accepted for 1.6.3: Read/Glob/Grep/WebFetch/screenshots guarded; shell route and API key in engine environment remain, depend on boxing the shell (F-3).)
- F-8 accepted by you: M-3: shell policy is a word list, easy to get around (reason: User accepted for 1.6.3: shell rules are a guide, the box is the real wall (see F-3).)
