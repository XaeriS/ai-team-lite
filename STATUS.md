> Rebuilt by Fred from the existing files - please check.

# Status: AI Team Lite

## What it is
A Windows desktop app where Fred, an AI team lead, helps non-developers turn a business need into a tested
prototype: problem first, requirements, architecture, plan, iterations built test-first, a real installer at the end.
Public repo: github.com/XaeriS/ai-team-lite (MIT). Version 1.6.7 (file protection added: test runs and "Launch the project" run in a Windows AppContainer; the engine's own shell commands still run outside it, and the approval card says so).

Iteration 41 (CR-9, not yet released): memory per project. app/procmem.py links each process AI Team Lite started (engine, test and launch runs) to a project; Usage > Overview and By project show "Memory now", and the project header warns above 1 GB. Iteration 42 (not yet released): Usage has a new graph "Output and cache reads" (two lines plus the output share, follows the Today / 7 days / 30 days / 1 year / All time buttons; rows from before 1.6.6 are gaps, not zeros), and the plan limit bars are gone from By project (they stay in Overview and the header meter). Iteration 43 (not yet released): both requirement files have exact versions, and .github/dependabot.yml proposes weekly updates (pip and GitHub Actions, at most 5 open each); you approve every merge. Iteration 43 is committed; the full suite had flaky browser tests under load that pass when re-run alone. Next, CR-10 (iterations 44 and 45): every test run in a job object so no pytest worker is left behind, a 20-minute limit for full runs, a leftover sweep, and no test runs from agents' shells; not built yet. Iteration 44 (CR-10, not yet released): every test run (sandbox and plain path) is held in a Windows job object, so no test process is left behind when the run ends or times out; new setting "Time limit for a full test run" (default 20 minutes, 5 to 240; short runs keep 300 s); the timeout message tells agents to use run_tests, not a shell. Closed: the full suite (766 passed) runs in about 5 minutes; the one failure was a date-dependent browser test, now fixed. The app must be restarted before the new 20-minute limit applies to its own runs. Iteration 45 (CR-10, not yet released): the leftover sweep (stops stray pytest workers at app start and after every test run, and logs what it stopped) and the shell guard (a pytest or unittest command typed in an agent's shell is refused and points to run_tests) were built together with iteration 44 and are now covered by their own tests. The app must be restarted for them to apply.

Iteration 46 (CR-11, not yet released): the status of a project now matches the real work. The server gives a detailed state (Planning, Developing, Testing, Reviewing, Idle, Paused, Usage limit, Completed) and counts test runs started by tools as Testing, even between turns. The window re-reads all projects every 12 s and at once when the connection comes back, and the sidebar, header, Work window and Team panel read the same value. Short labels ("Testing", "Needs you") are kept instead of the longer wording in CR-11. No screenshots yet: the tests check the code, not the rendered page.

Iteration 47 (CR-12, not yet released): while a commit or test run is in progress, the header shows "Running the tests, up to N minutes" with the elapsed time. Wake Fred up and the 5-minute nudge no longer interrupt it: the chat says it is still running. A step that outlives the test limit by more than a minute stops counting as running, so a real hang is still caught. Not done: the step can clear early if the user presses Stop while the tests still run, and the server field has only a source-text test. You must restart the app for this to work.

Iteration 48 (CR-13, not yet released): approval cards say in one plain sentence what this exact command or file change does (app/command_explain.py), with one risk level whose reason matches it. Dangerous whole-command patterns (delete on home or root, pipe to a shell, git push or remote changes, network shares, home or environment paths) are high; commands the app cannot understand (encoded, over 500 characters) are high; other unknown programs are medium. The full command is shown with a Copy button. The phone card hides secrets in the sentence too. Limits: the explanation is a best guess from patterns, not a full shell parser, and the engine's own shell still runs outside the file protection. The first review found wrong "low" ratings; they were fixed and tested (tests/test_card_text_cr13_review.py). Iteration 49 (security review of the version): six more findings (F-13 to F-18: nested commands in filters, git -c, short encoded PowerShell options, heredocs fed to other shells, the end of long commands on the phone card, one slow pattern) were fixed and tested (tests/test_sec_cr13_explain.py); the phone card now shows the start and the last 200 characters of a long command. Nothing is open.

Iteration 49 (CR-14, REQ-31, not yet released): the "Requested features" page is now "Ideas". Each idea is for AI Team Lite, one of your projects (linked by a stable project id the app keeps in its own data folder, so renaming is harmless) or a new project. Statuses: new (inbox), reviewed, acted, not now, dropped (a reason is required). The old list is converted once, after a byte-exact backup (feature-requests.backup-*.json in the data folder); a copy of the real list converted correctly (6 items: 4 acted, 2 new). Empty and duplicate ideas are refused; only the app writes the file, behind a lock. Not done yet (iteration 50): Review with Fred, "Act on it", changing an idea's target (two old new-app ideas are tagged AI Team Lite), dates on each idea, re-link for a deleted project.

Iteration 50 (CR-14, REQ-31/REQ-30, not yet released): Review sends one inbox idea to Fred in a separate Ideas chat (not a project: no team, plan or tests); he runs the challenge checklist and saves do it / a simpler way / drop with his reasons on the idea (record_idea_review). That chat has no built-in tools at all (no files, shell or web), only its two app tools, and the idea's words reach Fred fenced as data, never as instructions. Act on it starts a new project with the Problem card pre-filled, or opens a change request on the idea's project (or AI Team Lite's own project); ideas from feedback or GitHub need a review first. The idea is saved as acted before the message is sent and put back if sending fails, and no empty project is left. A deleted project's idea is re-linked by you (another project or a new app), never moved on its own. Fred's ideas after an iteration and parked ideas have "Send to Ideas", and ideas you dropped there are not proposed again for that project. A real project that used the id "ideas" moves to "ideas-2" with its files and approvals. Each idea row shows its saved date, and an idea already acted on only shows its outcome (one table of allowed actions per status drives the buttons and the routes). On Fred's after-iteration card, rows already answered show only their answer, and words no longer break mid-word. Proven by tests (tests/test_ideas_review.py) and in real runs with real Fred on 2026-12-22/23 (reports/proof-ideas, reports/proof-ideas-r30). The review findings F-19 to F-23 were fixed in iteration 51.

Iteration 51 (clean-up before the version, not yet released): security fixes from the review. Open approval cards, the GitHub address used by Backup and Publish, and the project ids and AI Team Lite mark now live in the app data folder, not in files a project can edit (F-25 to F-27). Backup and Publish only send the GitHub token to github.com. Act on it only counts as done once Fred really starts the message; until then the idea shows a waiting note and can be sent again (F-19). Error messages and roll-back fixed (F-20 to F-23). Review waits while a question is open in the Ideas chat (F-28). The phone link code must be the whole message, and linking stops after 5 wrong codes (F-29). Test file names with shell signs are quoted (F-30). Three tests that sometimes failed under load now always pass (F-24, F-31, card timing). Whole-codebase clean-up from reports/CLEANUP.md, no behaviour change: new modules features_act, routes_ideas, broken_projects and telegram_cards; dead code and duplication removed.

Released as 2.0.1 on 2026-12-24 (GitHub release v2.0.1 with AI-Team-Lite-Setup-2.0.1.exe). Pillow security update (GHSA-rr9w-vmjp-9cg9): no fixed Pillow release exists yet (13.0.0 is the newest); update when 13.0.1 or later is out. Iterations 52-53 released as 2.0.2 on 2026-12-27.

Iteration 52 (CR-15, REQ-30, not yet released): Fred proposes improvement ideas only after the last iteration of the plan (normally Clean-up; the last planned one when Clean-up is off; the new last one when the plan is extended), no longer after every iteration. Tests: tests/test_cr15_ideas_end.py. Iteration 53 (clean-up of those files) done: one long instruction line rewrapped, nothing else needed.

## Technologies
Python (about 12,000 lines in app/), Claude Agent SDK 0.2.165, pywebview (Edge WebView2) window, local Python
server with a token and server-sent events, plain HTML/CSS/JS screens, keyring, faster-whisper (voice),
pyspellchecker, pyflakes, NSIS installer, GitHub Actions (tests, release).

## How to run
- Users: install from the GitHub Releases page (unsigned, Windows warns once).
- Developer: `pip install -r requirements-dev.txt pyflakes playwright`, then `python -m pytest -q`, each
  `python tests/ui_*.py <screenshot folder>`, and `python -m pyflakes app tests`. Start with `python -m app.main`
  (taken from app/main.py; not run by me).

## What works (per README, CHANGELOG and tests; not re-run by me)
Setup, problem card and challenge, devil's advocate, prior art, Mat's architecture step, iteration plan and
approval, test-first build loop, scorecard, risk-based approvals, phone approvals, watchdog and plan-limit
restart, pipeline, voice, spelling, usage view, checkpoints, existing-folder import, diagrams, council,
installer packaging and GitHub release.

## Unfinished or broken
- L47 sandbox: investigation done (iteration 11, 2026-11-21): reports/L47-sandbox-options.md and tools/sandbox_probe.py. AppContainer passed Python, Git, pip and claude.exe and refused writing outside and reading a canary file; pytest needs read-attributes on the parent folder. Not built yet: waits for the owner's decision. Still unproven: Claude's sign-in, git push, pip install online, apps with a window.
- REQ-28 taskbar colours: built (app/statusicon.py rules, app/taskbar_win.py overlay dot and flashing, tray dot, setting "Flash the taskbar until I answer"); proven by tests/test_l73_statusicon.py and tests/ui_l73.py; the look on the real taskbar still needs the owner's eye.
- REQ-30 improvement ideas after each iteration: built (app/ideas.py, propose_ideas, ideas card in chat.js, reports/IDEAS.md); proven by tests/ui_l72.py; listed under Unreleased in CHANGELOG.md.
- REQ-29 one message draft per project: built (GET/PUT /api/projects/{slug}/draft, .aiteam/draft.json, composer.js); listed under Unreleased in CHANGELOG.md.
- Today the only guard against a harmful command is text patterns (policy.py, risk.py).
- The installer is unsigned.
- Set aside: parallel build, IT handover pack, signing, portfolio view, templates, second reviewer.

## Recent history
1.6.2 (fewer approvals, fast long chats, Word-style spelling, real installers) is the last commit.
Before it: 1.6.1 (odd folder names), 1.6.0 (quality scorecard), 1.5.x (checkpoints, code split), 1.4.0 (small
windows, spelling), 1.3.x (watchdog and restarts), 1.0.0 to 1.1.0 (first Lite release, phone approvals).
Uncommitted: .gitignore adds `.aiteam/`; PROJECT_MAP.md is new.

## Risks
- Agents run commands with the user's rights; only text patterns guard them (README says "Prototype").
- Every push to main publishes a public version.
- Features were not re-run in this scan.

## Candidate next steps
1. L47 investigation report (1.6.3), then the owner's decision.
2. Commit the .gitignore change and PROJECT_MAP.md.
3. Pick from the set-aside items only if the owner's need changes.

## Requirements not proven by a test

- REQ-4: No test checks the Scout's web search, the prior-art card or reports/PRIOR_ART.md.

- Nothing is parked. REQ-23 to REQ-27 (parallel build, IT handover pack and installer signing, portfolio view, reusable templates, second reviewer or approver) were removed on 2026-12-04 at the owner's request.

- Security fixes, high (iteration 25): F-1 window screenshots, F-2 test commands, F-5 diagram frame fixed; F-4 (private files, web addresses) fixed for Read/Glob/Grep/WebFetch/screenshots but the shell route and the API key in the engine environment remain open; F-3 shows a "Not protected" warning but the engine still starts unboxed when the box cannot start. F-6 to F-10 (medium) still to do. See reports/SECURITY_REVIEW.md.

- Security fixes, medium (iteration 26): F-6 approval state kept outside the project folder (old projects keep plan/architecture approval once; Launch command must be saved again), F-7 origin and push-URL checks plus hardened git, F-9 phone cards show a masked command, F-10 separate temp folders for the engine and the test/Launch boxes. The new box layout is checked by tests only, not yet in a real Windows container: try "Launch the project" and a test run once. F-8 (word-list shell policy) and F-3/F-4 remainders stay open.

- Clean-up (iteration 27): removed unused is_readonly in policy.py; no behaviour change; 548 tests pass.

- 1.6.4 fix (iteration 28, CR-4): the engine is boxed only when every shell it could use (CLAUDE_CODE_GIT_BASH_PATH, Git Bash next to git, Program Files, bash on PATH) starts in the engine own box; otherwise it runs outside the box with the "Not protected" note. On this PC Git Bash does not start in the box (0xC0000142), so the engine runs outside it. Test runs and Launch stay protected. Version 1.6.4.
- Clean-up (iteration 30): shared PATH helper in sandbox.py, one unused test helper removed; no behaviour change.
- Usage window (CR-5, iteration 31): two tabs. Overview works (plan limits, three graphs, totals with Today / 7 days / 30 days / 1 year / All time, collapsed breakdowns by agent, project, phase, sorted by tokens; no "blocked by limit"). The "By project" tab is a placeholder until iteration 32. Time running no longer double counts workers inside a lead turn. Four older browser checks (ui_v112, ui_voice_usage, ui_v07 "iteration 2 started", ui_v100 plan figure) already failed before this change and were not touched.
- Usage window (CR-5, iteration 32): the "By project" tab works: a project dropdown (default the open project) and the same layout for that project (plan limits, three graphs, totals with Today / 7 days / 30 days / 1 year / All time, collapsed breakdowns by agent and phase, no by-project breakdown, "No records yet" for an empty project). CR-5 is done.
- Installer button (CR-6, iteration 33): "Generate the installer" sits next to Pause. Clickable only when every iteration is done and the project is pushed (local Git check, cached 5 s); otherwise greyed out with the reasons in its tooltip. A click builds on this PC with the packager (asks once; installs PyInstaller into the project .venv; Inno Setup must be installed by the owner) and copies the setup file to Settings > General > Folder for installers (default Downloads), never overwriting (" (2)"). Not tried with a real build yet: only a fake build is tested. Right after a push the button can show "Not pushed" for up to 5 seconds.
- Clean-up (iteration 34): duplicated helpers and dead CSS removed in the usage and installer code; no behaviour change. analytics.report() and /api/analytics are no longer used by the screens (candidate for removal later).
- Lower token use, step A (CR-7, iteration 35): each run now records its real figures from Claude's final result, one row per model, only the increase since the last run (the figures are cumulative for the engine process; not yet confirmed with a live two-turn run), with cache reads; the Usage window shows a Cache reads column and Output share (older rows show "-"). New setting "Compact the conversation earlier" (on by default, 200,000 tokens, applies when a project's team next starts). Developer and Tester prompts no longer say to read the whole documents first; Fred quotes what applies in each brief. Step B (worker limits) is iteration 36.
- Lower token use, step B (CR-7, iteration 36): Reviewer, Challenger, Scout and Diagrammer run at low thinking effort; every worker has a turn limit (60 for Developer and Tester, 30 for the others); Developer and Tester have explicit tool lists (no Agent/Task); the engine gets CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1 and CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS=1 (not yet proven that the installed engine honours them); a worker that hits its turn limit shows a plain message. Not yet tried in a real run: the first real iteration after installing must be watched (a worker missing a tool would show as a failed step). Saving not yet measured.
- Clean-up (iteration 37): unreachable branch removed in usage.py, cost computed once in session_messages.py, one helper renamed; no behaviour change. Two tests are flaky and were seen failing once each: test_stop_cancels_pending_approval and test_real_plan_figures_from_claude (both passed on rerun).

- Window in the tray (CR-8, iteration 38): the trial on this PC passed (5 destroy/rebuild cycles with tools/window_trial.py, no window process left, live updates after each reopen, about 458 MB open to 144 MB after). With "keep running in the tray" on, closing the window now destroys it; "Open" in the tray or starting the app again rebuilds it; the tray dot stays, the taskbar badge and flashing are skipped while no window exists and return on reopen. With the setting off, closing quits as before. Not yet checked by eye: reopening restores the open project, chat and unsent draft through the page's normal reload; confirm once in the real app. Iteration 39 (long chats stay light) is next.

- Long chats stay light (CR-8, iteration 39): while you work, the page keeps at most 300 messages (app/ui/js/chat.js trimChat). Older ones leave the page only, never the saved chat, and come back with "Show earlier messages". Waiting cards are never removed, and nothing is removed while you are scrolled up. Proven by tests/ui_cr8_trim.py (15 checks). The older check in tests/ui_l59.py "the latest message is in view" fails with and without this change (not fixed here). The before/after memory figure for a very long chat was not measured.

- Clean-up before the version (iteration 40): the security review found no high or medium problems and two low ones, both fixed with tests: the "show window" port now drops a silent connection after 2 seconds (F-11, tests/test_sec_instance_port.py), and the installer folder cannot be the Start Menu or Startup folder (F-12, tests/test_sec_installer_folder.py). The three package points of the quality check (unpinned versions) and the four requirements without a test (REQ-4, 11, 14, 19) are known and unchanged.
