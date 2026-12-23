# Review findings

> Kept by AI Team Lite: every finding of a review stays here until it is fixed, or accepted with a reason.

| # | Finding | Severity | Where | Status |
|---|---------|----------|-------|--------|
| F-1 | H-1: take_screenshot kind=window runs any command with shell=True, unboxed, no approval | high | policy.py:39, tools_building.py:151, winhelpers.py:317 | fixed (No shell; only a plain app start is auto-allowed; tests in test_sec_screenshot.py (commit 60f6e33)) |
| F-2 | H-2: run_tests/commit_iteration accept any command passing a short word list, allowed before plan approval | high | policy.py:34, tools_building.py:89, iterations.py:285 | fixed (Test-command allowlist, refused before plan approval, sandbox refusal; tests in test_sec_tests_cmd.py (60f6e33)) |
| F-3 | H-3: sandbox fails open (engine and its shell run unboxed when Git Bash won't start in AppContainer) | high | sandbox.py:396-449, sandbox_launch.py:33 | accepted (User accepted for 1.6.3: engine shell stays unboxed (Git Bash does not start in the box); visible "Not protected" warning. Real fix needs a separate investigation.) |
| F-4 | H-4: Read/Glob/Grep/WebFetch always allowed; secrets file, sign-in folder and API key reachable; screenshot_url takes file:/// and --flags | high | policy.py:21-22, auth.py:43 | accepted (User accepted for 1.6.3: Read/Glob/Grep/WebFetch/screenshots guarded; shell route and API key in engine environment remain, depend on boxing the shell (F-3).) |
| F-5 | H-5: /diagram HTML served on app origin in unsandboxed iframe; script can read token and approve cards | high | server.py:248, side.js:109, index.html:112 | fixed (Diagram frame sandboxed with CSP, one-time ticket bound to the diagram; tests in test_sec_diagram.py (60f6e33)) |
| F-6 | M-1: plan_approved and Launch command stored in writable .aiteam/project.json | medium | .aiteam/project.json handling | fixed (State moved to app data folder; tests in test_sec_state.py (fec8292)) |
| F-7 | M-2: git runs unboxed in project folders; planted .git/config or changed origin gets GitHub token; push card hides destination | medium | github.py:97-150 | fixed (Origin and push-URL checks, hardened git, destination on card; test_sec_git.py (fec8292)) |
| F-8 | M-3: shell policy is a word list, easy to get around | medium | policy.py | accepted (User accepted for 1.6.3: shell rules are a guide, the box is the real wall (see F-3).) |
| F-9 | M-4: engine and test/Launch containers share one writable temp folder (sitecustomize.py planting) | medium | sandbox.py | fixed (Phone card shows masked command; test_sec_phone_temp.py (fec8292)) |
| F-10 | M-5: phone approval cards show no command or file | medium | Telegram bridge approval cards | fixed (Separate engine temp folder, py-site read-only; checked by tests only, not in a real container (fec8292)) |
| F-11 | N-1: "show window" port has no read timeout; an idle connection blocks tray Open | low | app/main.py:327-337 (instance_listener) | fixed (2-second timeout per connection; test_sec_instance_port.py) |
| F-12 | N-2: installer folder can be set to the Startup or Start Menu folder | low | app/packaging.py:405-430 (check_installer_folder) | fixed (Start Menu and Startup folders refused; test_sec_installer_folder.py) |
| F-13 | Filter/reader command rated by first word only; nested command (Start-Process, Invoke-WebRequest) shown as low risk | medium | app/command_explain.py:178-183 | fixed (Nested commands in filters are rated; tests in test_sec_cr13_explain.py) |
| F-14 | git -c key=value or $env:GIT_*/PATH before git rated low (git -c core.fsmonitor runs a program) | medium | app/command_explain.py:114-119,163-166 | fixed (git -c and GIT_/PATH env are medium; tests in test_sec_cr13_explain.py) |
| F-15 | Heredoc body hidden from the shell check for zsh, dash, ksh, source /dev/stdin, eval | medium | app/shellcheck.py:20-22,75-79 | fixed (Heredoc bodies to zsh/dash/ksh/eval/source are checked; tests in test_sec_cr13_explain.py) |
| F-16 | Encoded-command check misses short PowerShell options -ec, -en | low | app/command_explain.py:16 | fixed (-e/-ec/-en/-enc are high risk; tests in test_sec_cr13_explain.py) |
| F-17 | Phone card cuts the command at 200 characters, hiding the end of a long command | low | app/telegram.py:73-76,94-102 | fixed (Phone card shows start and last 200 characters and says so; tests in test_sec_cr13_explain.py) |
| F-18 | Start-Process / Remove-Item -Recurse patterns may be very slow on long repeated input (to verify) | low | app/policy.py:55,61 | fixed (Was a real slowdown (cubic); regexes rewritten, timing test in test_sec_cr13_explain.py) |
| F-19 | Act on it counts as done when the message is only queued; Stop or closing the app loses it while the idea says "Sent" and cannot be acted on again | medium | app/routes_projects.py:612, app/engine.py:138 and :242 | open |
| F-20 | Act on it: a failed send says "The ideas list could not be saved"; other send errors give a plain 500 | low | app/routes_projects.py:623-625 | open |
| F-21 | Act roll-back: a save error during roll-back hides the original error and leaves the idea "acted" | low | app/features.py:288-290 | open |
| F-22 | New project from an idea: the idea title becomes the project name unfenced in the system prompt | low | app/routes_projects.py:602, app/projects.py:639 | open |
| F-23 | Act roll-back restores an "outcome" key as null that was absent before | low | app/features.py:282 and :288 | open |
| F-24 | Flaky test: test_cr9_snapshot_older_than_10_seconds_is_retaken saw 3 snapshot calls instead of 2 in a full run, passes alone | low | tests/test_procmem_route.py:81 | open |
