## Goal
Turn the "Requested features" page into an **Ideas** inbox. Each idea is for AI Team Lite, one of your projects, or a new project. You add ideas at once with no plan usage. Later you review each one with Fred, then act on it, keep it for later, or drop it (REQ-31, CR-14, architecture section "Ideas inbox").

## What will be built
- **Iteration 50: the Ideas list.** Your existing list gets a backup copy, then its old statuses are converted (new -> inbox, approved/planned/built -> acted, rejected -> dropped). The add box gets a "For:" picker. Empty and duplicate ideas are refused. Each project gets a fixed ID, so renaming a project doesn't break its ideas. Only the app writes the file, so two saves can't overwrite each other. The page is renamed "Ideas", with filters by target, status and Mine / Feedback. Not now, and Drop with a confirmation and your reason.
- **Iteration 51: review and act.** A Review button opens a separate "Ideas" chat where Fred challenges one idea and saves his recommendation on it. "Act on it" either starts a new project with its Problem card pre-filled, or opens a change request card in the chosen project. A deleted project asks you to re-link. Ideas you dropped are never proposed again after an iteration (REQ-30).
- **Then: Clean-up before the version.** This replaces the paused iteration 49: one clean-up over everything, including iteration 48, followed by the leftover sweep and the quality check.

## How it is tested
Tests are written first from the REQ-31 checks. Then real runs:
- Your real feature-requests.json is converted on a copy, and I show you the before and after.
- An idea is added for each kind of target, and a duplicate and an empty idea are refused.
- The window and Fred's tool save at the same moment, and nothing is lost.
- A project is renamed and then deleted, to check the link.
- A real review of one idea, with a screenshot of the Ideas page and its recommendation.
- "Act on it" creates a real project whose Problem card is filled in.

## What you will try at the end
Add three ideas (one for AI Team Lite, one for a project, one new app), review one with Fred, act on it, drop another.

## Risks
Converting the existing statuses could mislabel old requests: a backup is saved first, and the conversion is checked on a copy. Plan usage is high (87% of the week): each iteration is about one developer and one tester pass. I'll ask before each large step whether to go now or wait for the reset.

## Iterations
| # | Iteration | Requirements | Status |
|---|---|---|---|
| 1 | **Before AI Team Lite: Start, projects and setup** - Setup, existing-folder import, layout, speed, spelling, voice (released up to 1.6.2) | REQ-1, REQ-13, REQ-16, REQ-20 | done |
| 2 | **Before AI Team Lite: Problem, requirements and architecture steps** - Problem card, devil's advocate, prior art, Mat, plan approval, council (released up to 1.6.2) | REQ-2, REQ-3, REQ-4, REQ-5, REQ-6, REQ-18 | done |
| 3 | **Before AI Team Lite: Build loop and quality** - Test-first iterations, scorecard, checkpoints, diagrams (released up to 1.6.2) | REQ-7, REQ-8, REQ-15, REQ-17 | done |
| 4 | **Before AI Team Lite: Approvals, phone and keeping work moving** - Risk-based approvals, Telegram approvals, watchdog, pipeline, usage view (released up to 1.6.2) | REQ-9, REQ-10, REQ-11, REQ-12, REQ-14 | done |
| 5 | **Before AI Team Lite: Delivery and updates** - Windows installer, GitHub tests and releases, sharing and update check (released up to 1.6.2) | REQ-19, REQ-21 | done |
| 6 | **Before AI Team Lite: Start, projects and setup** - Setup, existing-folder import, layout, speed, spelling, voice (released up to 1.6.2) | REQ-1, REQ-13, REQ-16, REQ-20 | done |
| 7 | **Before AI Team Lite: Problem, requirements and architecture steps** - Problem card, devil's advocate, prior art, Mat, plan approval, council (released up to 1.6.2) | REQ-2, REQ-3, REQ-4, REQ-5, REQ-6, REQ-18 | done |
| 8 | **Before AI Team Lite: Build loop and quality** - Test-first iterations, scorecard, checkpoints, diagrams (released up to 1.6.2) | REQ-7, REQ-8, REQ-15, REQ-17 | done |
| 9 | **Before AI Team Lite: Approvals, phone and keeping work moving** - Risk-based approvals, Telegram approvals, watchdog, pipeline, usage view (released up to 1.6.2) | REQ-9, REQ-10, REQ-11, REQ-12, REQ-14 | done |
| 10 | **Before AI Team Lite: Delivery and updates** - Windows installer, GitHub tests and releases, sharing and update check (released up to 1.6.2) | REQ-19, REQ-21 | done |
| 11 | **Sandbox investigation (L47, step 1)** - Report plus a prototype on this PC showing whether AppContainer works for Python, Git, pip, tests and claude.exe; a recommendation for you to decide | REQ-22 | done (621aa62) |
|  | [x] Probe script: start programs inside an AppContainer and record pass/fail | tools/sandbox_probe.py | |
|  | [x] Run the probe on this PC for AppContainer (B) and, if needed, restricted token (A) | reports/L47-probe-results.json | |
|  | [x] Write the report with one recommendation and the question for the owner | reports/L47-sandbox-options.md | |
| 12 | **Before AI Team Lite: Start, projects and setup** - Setup, existing-folder import, layout, speed, spelling, voice (released up to 1.6.2) | REQ-1, REQ-13, REQ-16, REQ-20 | done |
| 13 | **Before AI Team Lite: Problem, requirements and architecture steps** - Problem card, devil's advocate, prior art, Mat, plan approval, council (released up to 1.6.2) | REQ-2, REQ-3, REQ-4, REQ-5, REQ-6, REQ-18 | done |
| 14 | **Before AI Team Lite: Build loop and quality** - Test-first iterations, scorecard, checkpoints, diagrams (released up to 1.6.2) | REQ-7, REQ-8, REQ-15, REQ-17 | done |
| 15 | **Before AI Team Lite: Approvals, phone and keeping work moving** - Risk-based approvals, Telegram approvals, watchdog, pipeline, usage view (released up to 1.6.2) | REQ-9, REQ-10, REQ-11, REQ-12, REQ-14 | done |
| 16 | **Before AI Team Lite: Delivery and updates** - Windows installer, GitHub tests and releases, sharing and update check (released up to 1.6.2) | REQ-19, REQ-21 | done |
| 17 | **Sandbox investigation (L47, step 1)** - Report plus a prototype on this PC; finished and committed (621aa62) | REQ-22 | done |
| 18 | **Proof for the requirements** - Existing tests are mapped to REQ-1 to REQ-22 and recorded, so the Requirements tab shows what is proven and what is not | REQ-1, REQ-2, REQ-3, REQ-4, REQ-5, REQ-6, REQ-7, REQ-8, REQ-9, REQ-10, REQ-11, REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-17, REQ-18, REQ-19, REQ-20 | done (a680e49) |
|  | [x] Read the existing tests and map each to the requirement it really proves | tests/requirements_map.json | |
|  | [x] Run the mapped existing tests and record each result against its requirement | reports/test-logs | |
|  | [x] List the unproven requirements in STATUS.md | STATUS.md | |
| 19 | **One message draft per project** - Each project keeps its own unsent text and attachments, saved with the project | REQ-29 | done (c18b964) |
|  | [x] Server: save and load one draft per project (.aiteam/draft.json via safefile) | app/routes_work.py, app/server.py, app/projects.py | |
|  | [x] Screen: the message box keeps its own draft per project and restores it on switching | app/ui/js/composer.js, app/ui/js/start.js, app/ui/js/core.js | |
|  | [x] Document it | CHANGELOG.md, STATUS.md, README.md | |
| 20 | **Improvement ideas after each iteration** - A Yes/No table of up to 3 ideas after every iteration, with every decision saved and no idea shown twice | REQ-30 | done (97d5284) |
|  | [x] Decision log and report: .aiteam/ideas.jsonl, reports/IDEAS.md, no repeat of decided ideas | app/ideas.py, app/ledger.py | |
|  | [x] Team tool propose_ideas and the policy entry | app/tools_planning.py, app/policy.py, app/tools.py | |
|  | [x] Ideas card in the chat with Yes/No per row and an optional reason; Yes creates a change request, No is logged | app/session_approvals.py, app/routes_work.py, app/ui/js/chat.js, app/ui/app.css | |
|  | [x] Trigger after commit_iteration and Fred's instructions (Scout search, skip near the plan limit) | app/iterations.py, app/prompts.py, app/tools_building.py | |
|  | [x] Document it | CHANGELOG.md, STATUS.md, README.md | |
| 21 | **Taskbar colours** - The taskbar icon shows an orange, green or grey dot for all projects, flashes until you answer, and the tray icon follows | REQ-28 | done (28b35f3) |
|  | [x] Colour rules: all projects' states to orange, green or grey plus a tooltip (app/statusicon.py) | app/statusicon.py | |
|  | [x] Windows part: dot on the taskbar button, flashing until answered, tray follows, fallback to the normal icon | app/winhelpers.py, app/main.py, app/settings.py | |
|  | [x] Setting 'Flash the taskbar until I answer' in Settings > General | app/settings.py, app/routes_setup.py, app/server.py, app/ui/index.html, app/ui/js/screens.js | |
|  | [x] Document it | CHANGELOG.md, STATUS.md, README.md | |
| 22 | **Build the sandbox (1.6.3, only after your yes)** - Engine and test runs start inside the AppContainer behind a setting, approval cards say when a command runs outside it | REQ-22 | done (d24c101) |
|  | [x] AppContainer helper: create profile, grant/revoke folder access, start a process inside it (ctypes) | app/sandbox.py | |
|  | [x] Start the engine (claude.exe) inside the container from hide_engine_console, with the access list from ARCHITECTURE.md | app/winhelpers.py, app/paths.py | |
|  | [x] Same container for testrun.run and Launch the project | app/testrun.py, app/winhelpers.py | |
|  | [x] Setting to turn the sandbox on or off and one clear line on the approval card when a command runs outside it | app/routes_setup.py, app/session_approvals.py, app/ui/js/screens.js | |
|  | [x] Version 1.6.3: VERSION, CHANGELOG, README note | VERSION, CHANGELOG.md, README.md | |
| 23 | **Before AI Team Lite (iterations 1-22)** - Everything built up to the sandbox, committed | REQ-1, REQ-22 | done |
| 24 | **Parked ideas (kept parked)** - REQ-23 to REQ-27 stay on the list; nothing built, by your decision | REQ-23, REQ-24, REQ-25, REQ-26, REQ-27 | done |
| 25 | **Security fixes, high (F-1 to F-5)** - Close the five high findings with a failing-first test each | REQ-1, REQ-22 | done (60f6e33) |
|  | [x] F-5: sandbox the diagram frame, no token access | app/server.py, app/ui/js/side.js, app/ui/index.html | |
|  | [x] F-1: screenshot window command checked/approved, no shell=True | app/policy.py, app/tools_building.py, app/winhelpers.py | |
|  | [x] F-2: run_tests/commit_iteration command allowlist, refused before plan approval | app/policy.py, app/tools_building.py, app/iterations.py | |
|  | [x] F-4: Read/Grep/WebFetch refuse secrets, sign-in folder, file:/// and --flags | app/policy.py, app/auth.py, app/tools_building.py | |
|  | [x] F-3: show clearly when the sandbox is not protecting the engine | app/sandbox.py, app/sandbox_launch.py | |
| 26 | **Security fixes, medium (F-6 to F-10)** - Close the five medium findings with tests | REQ-1, REQ-22 | done (fec8292) |
|  | [x] F-6: keep plan_approved and Launch command out of the project-writable file | app/projects.py, app/policy.py | |
|  | [x] F-7: git push card shows destination; refuse unexpected origin / planted git config | app/github.py | |
|  | [x] F-9/F-10: phone approval cards show the command or file; separate temp folders for engine and test containers | app/telegram.py, app/sandbox.py | |
| 27 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (f25127a) |
|  | [x] Whole-codebase clean-up, no behaviour change | app/ | |
| 28 | **Engine shell check (CR-4)** - The engine is boxed only when its real shell is proven to start in its own box; otherwise outside with the warning | REQ-22 | done (59ed879) |
|  | [x] Find the engine's real shell and test it in the engine's own box | app/sandbox.py | |
|  | [x] When the check fails or cannot run, engine starts outside the box with the warning | app/sandbox.py | |
| 29 | **Release 1.6.4** - Bump version and changelog; after your yes, push so GitHub builds the installer | REQ-22 | done (39d210a) |
|  | [x] Bump version to 1.6.4 and write the changelog | app/__init__.py, VERSION, CHANGELOG.md, STATUS.md | |
| 30 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (8737cd1) |
|  | [x] Clean-up of the files changed for 1.6.4 (no behaviour change) | app/sandbox.py, tests/test_sandbox_shell_cr4.py | |
| 31 | **Usage: data route and Overview tab** - Plan limits, three graphs, time-base table and collapsed breakdowns; the switch removed | REQ-14 | done (1e69285) |
|  | [x] Usage data: GET /api/usage?scope&base (limits, 3 series, totals, breakdowns, sorted by tokens) | app/analytics.py, app/routes_work.py, app/timeline.py | |
|  | [x] Overview tab window: plan limits, graphs, time-base table, collapsed breakdowns, switch removed | app/ui/index.html, app/ui/js/usage.js, app/ui/app.css | |
| 32 | **Usage: By project tab** - Project dropdown and the same layout for the chosen project | REQ-14 | done (d98dff0) |
|  | [x] By project tab: project dropdown and the same layout for the chosen project (no by-project breakdown) | app/ui/js/usage.js, app/ui/index.html, app/ui/app.css | |
| 33 | **Installer button and installer folder setting** - Button next to Pause with its rules, the setting, safe copy without overwriting | REQ-19 | done (c3e6838) |
|  | [x] Installer state rules: iterations finished and project pushed (local Git only), with the tooltip text | app/packaging.py, app/github.py, app/routes_work.py | |
|  | [x] Setting 'Folder for installers' with safe copy (checks, no overwrite, ' (2)') | app/settings.py, app/packaging.py | |
|  | [x] Button next to Pause and its click (approval for build tools, chat lines) | app/ui/index.html, app/ui/js/side.js, app/ui/app.css, app/routes_work.py | |
| 34 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (e386007) |
|  | [x] Clean-up of the files changed for the Usage tabs and the installer button (no behaviour change) | app/analytics.py, app/packaging.py, app/routes_work.py, app/ui/js/usage.js, app/ui/js/installer.js | |
| 35 | **Tokens A: measure, compact earlier, slim briefs** - Real per-run figures with cache reads and output share, the compaction setting, shorter worker briefs | REQ-14 | done (b77ec98) |
|  | [x] Record one usage row per run from the final result (output, cache read/write, helpers, thinking); old rows show '-' | app/session_messages.py, app/usage.py, app/analytics.py | |
|  | [x] Usage window: Cache reads column and Output share | app/analytics.py, app/ui/js/usage.js | |
|  | [x] Setting 'Compact the conversation earlier' adds CLAUDE_CODE_AUTO_COMPACT_WINDOW=200000 | app/settings.py, app/auth.py, app/ui/index.html, app/ui/js/screens.js | |
|  | [x] Slim worker briefs: prompts stop saying 'read the full documents first'; Fred quotes what applies | app/prompts.py | |
| 36 | **Tokens B: limits per worker** - Low effort for four helpers, explicit tools, turn limits, helpers one level deep | REQ-14 | done (1b2dcfe) |
|  | [x] Worker definitions: effort low for Reviewer, Challenger, Scout, Diagrammer; explicit tools lists; maxTurns 60 (Developer, Tester) / 30 (others) | app/session.py, app/prompts.py, app/engine_const.py | |
|  | [x] Helpers one level deep and built-in general helper off (engine environment), if the installed engine honours them | app/auth.py | |
| 37 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (cada2ec) |
|  | [x] Clean-up of the files changed for CR-7 (no behaviour change) | app/session.py, app/session_messages.py, app/usage.py, app/analytics.py, app/auth.py | |
| 38 | **Window in the tray: trial, then free the window** - Prove destroy/rebuild of the window on this PC; if it works, free the window in the tray and rebuild it on reopen; otherwise keep hiding and report | REQ-1 | done (0e88a50) |
|  | [x] Trial on this PC: destroy and recreate the window 5 times, check the window processes disappear and the page works after each reopen | tools/window_trial.py, tests/test_window_trial.py | |
|  | [x] If the trial passes: free the window when closed to the tray and rebuild it on reopen (Bridge.show, main loop, taskbar badge skipped while gone) | app/main.py, app/statusicon.py, app/taskbar_win.py | |
| 39 | **Long chats stay light** - At most 300 messages in the page while working, older ones on request, waiting cards and reading position safe | REQ-1 | done (4cade7b) |
|  | [x] Tests for CR-8 trimming (browser test, tests first) | tests/ui_cr8_trim.py | |
|  | [x] Trim the page to the latest 300 messages with Show earlier messages | app/ui/js/chat.js | |
| 40 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (dd72034) |
|  | [x] F-11: 2-second timeout on each 'show window' connection | app/main.py, tests/test_sec_instance_port.py | |
|  | [x] F-12: refuse Startup and Start Menu folders as installer folder | app/packaging.py, tests/test_sec_installer_folder.py | |
|  | [x] Whole-codebase clean-up, no behaviour change | app/ | |
| 41 | **Memory per project (CR-9)** - Usage Overview table, By project section and header warning show which project uses memory, read-only from the Windows process tree | CR-9, REQ-14 | done (5d2dea9) |
|  | [x] Process reader and linking rules (app/procmem.py) | app/procmem.py, tests/test_procmem.py | |
|  | [x] Record engine and test-run process ids per project | app/winhelpers.py, app/testrun.py, app/session.py | |
|  | [x] Background snapshot and GET /api/memory, memory_mb in project state | app/server.py, app/routes_work.py, app/procmem.py | |
|  | [x] Window: Overview table, By project section, header line above 1 GB | app/ui/js/usage.js, app/ui/js/chat.js, app/ui/index.html, app/ui/app.css, tests/ui_cr9_memory.py | |
| 42 | **Usage: output vs cache graph, no plan limits in By project** - New Output and cache reads graph; plan limits removed from the By project tab | CR-9, REQ-14 | done (416cffa) |
|  | [x] Backend: series 'io' (output and cache reads per bucket) in usage_overview | app/analytics.py | |
|  | [x] Usage window: Output and cache reads graph, plan limits removed from By project | app/ui/js/usage.js, app/ui/app.css | |
| 43 | **43. Package updates: exact versions and Dependabot (commit pending)** - Exact versions in both requirement files and Dependabot weekly; commit the finished work. | CR-9 | done (b7f4511) |
|  | [x] Exact versions in both requirement files | requirements.txt, requirements-dev.txt | |
|  | [x] Dependabot weekly for pip and GitHub Actions | .github/dependabot.yml | |
| 44 | **44. Test runs in a job object, 20-minute limit (CR-10)** - Close it: full suite green, then commit | CR-10 | done (080ee72) |
|  | [x] Run full suite outside the app limit, find the failing test | tests/ | |
|  | [x] Fix the failing test or code if real; commit | app/ | |
| 45 | **45. Leftover sweep and test-tool-only rule (CR-10)** - Sweep leftover pytest workers, refuse tests from shells | CR-10 | done (ab70372) |
|  | [x] Leftover-worker sweep at app start and after each test run | app/testrun.py, app/main.py | |
|  | [x] Shell guard refuses pytest/unittest commands and points to run_tests | app/engine_pipeline.py, app/testrun.py | |
| 46 | **46. Status matches the real work (CR-11)** - Detailed states, regular refresh of all projects, one source for header, sidebar and Team panel | CR-11 | done (9685f23) |
|  | [x] Server: detailed project state from what really runs (planning/developing/testing/reviewing, idle, paused, limit, completed; tool-started test runs count as tes | app/engine_pipeline.py, app/tools_building.py, app/iterations.py, app/session.py | |
|  | [x] Window: poll all projects every 10-15 s, re-read at once on reconnect | app/ui/js/core.js, app/ui/js/start.js | |
|  | [x] Sidebar, header and Team panel read the same state value | app/ui/js/core.js, app/ui/js/side.js, app/ui/js/screens.js | |
| 47 | **Long steps show progress and are not interrupted (CR-12)** - Progress line during commit/test runs; wake-up and nudge do not interrupt them | CR-12 | done (f478343) |
|  | [x] Server: track the long step in progress (commit/test run) with its start time and expose it | app/engine_pipeline.py, app/tools_building.py, app/server.py | |
|  | [x] Wake-up and 5-minute nudge do not interrupt a running commit/test run | app/engine_watchdog.py, app/engine.py | |
|  | [x] Window: progress line with elapsed time | app/ui/js/side.js, app/ui/js/chat.js | |
| 48 | **Approval cards describe the exact change in plain words (CR-13)** - Plain sentence, full command and consistent risk on every approval card | CR-13 | done (2079784) |
|  | [x] Plain one-sentence explanation of the real command or file change, built from what the policy recognizes; unrecognized or obfuscated means 'not understood' and  | app/policy.py, app/session_approvals.py | |
|  | [x] One consistent risk level with its one reason (no contradictions) | app/policy.py | |
|  | [x] Cards (PC, project, phone) show the full command, copyable, and the new text | app/ui/js/core.js, app/ui/js/chat.js, app/ui/app.css, app/phone.py | |
| 49 | **Ideas list: targets, statuses and safe saving (CR-14)** - The Requested features page becomes Ideas: For picker (AI Team Lite / project / new), converted statuses after a backup, duplicate and empty refused, stable project ids, one writer with a lock, filters, Not now and Drop. | REQ-31 | done (876bfab) |
|  | [x] Store: target/challenge/outcome_ref fields, new statuses, one-time conversion after a backup, lock + atomic save, empty/duplicate refused | app/features.py | |
|  | [x] Stable project id kept in .aiteam/, resolved to the project name for display | app/projects.py, app/features.py | |
|  | [x] Routes: add with target, set status (Not now / Drop with reason), list with resolved target names | app/routes_projects.py | |
|  | [x] Page renamed Ideas: For picker, filters (target, status, Mine/Feedback), Not now, Drop with confirmation | app/ui/index.html, app/ui/js/screens.js, app/ui/js/core.js | |
| 50 | **Ideas review and Act on it (CR-14)** - Review in a separate Ideas chat with record_idea_review; Act on it creates a project with a pre-filled Problem card or a change request card; re-link for deleted projects; REQ-30 skips dropped ideas. | REQ-31, REQ-30 | done (4e92e23) |
|  | [x] record_idea_review: Fred saves his challenge on an idea (rejects unknown ids and values), through the one-writer functions | app/features.py, app/tools_planning.py, app/tools.py | |
|  | [x] Separate 'Ideas' chat: the Review button opens it with Fred on one idea; no plan usage before Review | app/projects.py, app/routes_projects.py, app/prompts.py, app/ui/js/ideas.js, app/ui/index.html | |
|  | [x] Act on it: new project with the Problem card pre-filled, or a change request card in the linked project (AI Team Lite included); outcome_ref saved | app/features.py, app/routes_projects.py, app/ui/js/ideas.js | |
|  | [x] Deleted project: 'project not found' with a re-link picker or make it a new app, never a silent fallback | app/features.py, app/routes_projects.py, app/ui/js/ideas.js | |
|  | [x] REQ-30 link: dropped inbox ideas are never proposed again; a REQ-30 idea can be sent to the inbox | app/ideas.py, app/tools_planning.py, app/ui/js/ideas.js | |
|  | [x] Docs: STATUS, CHANGELOG, README | STATUS.md, CHANGELOG.md, README.md | |
| 51 | **Clean-up before the version** - remove dead code and duplication, refactor where needed, re-run every test | - | done (901fdf9) |
|  | [x] F-25/F-26/F-27 (S-1..S-3): approval keys, github_clone/github_repo, stable_id and the AI Team Lite mark kept in the protected app-data state, never read from th | app/engine.py, app/session_approvals.py, app/care.py, app/github.py, app/projects.py, app/features.py, app/state.py | |
|  | [x] F-19..F-23: Act on it only counts as done once the message really started (else a visible 'waiting' note and retry), correct send error text, roll-back keeps th | app/routes_projects.py, app/features.py, app/projects.py, app/engine.py | |
|  | [x] F-28..F-30 and F-24: Review sent as a hidden message (or refused while a question is open), Telegram code must be the whole message with a limit on wrong tries, | app/routes_projects.py, app/telegram.py, app/testrun.py, tests/test_procmem_route.py | |
|  | [x] Whole-codebase clean-up: dead code, duplication, unclear names, long functions (iterations 48-50 included), no behaviour change | app/, tests/ | |
