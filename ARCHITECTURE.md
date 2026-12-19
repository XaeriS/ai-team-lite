> Written by Mat from the code. Sections "Overview" to "Hosting, build and release" describe version 1.6.2, which

> **2.0 (in progress):** the guard and sandbox described below are gone. app/rules.py writes the rules for Claude's
> engine and holds the guard hook; policy.py keeps only the workflow checks. See V2_PLAN.md and
> reports/v2/ITER2_ENGINE_AND_TEAM.md. app/proof.py holds the hard part and the real proofs: reports/v2/ITER3_PROOF.md. This file is rewritten when 2.0 is complete.
> already exists and is released: nothing in them is to be built. The sections marked "New work" are new:
> REQ-22 (sandbox), REQ-28 (taskbar colours, CR-1), REQ-29 (drafts per project, CR-2), REQ-30 (improvement ideas, CR-3),
> the 1.6.4 fix for the sandbox (CR-4), the Usage window in tabs (CR-5), the installer button (CR-6),
> lower token use (CR-7), lighter memory (CR-8), memory per project with the Usage and package changes (CR-9),
> and no orphaned test workers (CR-10).

# Architecture: AI Team Lite

## Overview (existing, 1.6.2)
A Windows desktop app. A local Python server (port 47824, token-protected) serves plain HTML/CSS/JavaScript screens
to a pywebview window (Edge WebView2). Live updates come from the server to the window as server-sent events. Fred,
Mat and the workers run through the Claude Agent SDK, which starts Claude's engine (claude.exe) as a child process.
The engine runs the team's file and shell commands itself. The app decides which of them need the user's approval.

## Parts (existing, 1.6.2)
| Part | Files | Job |
|---|---|---|
| Start | app/main.py, paths.py | Logging, hidden console, one instance per PC, opens the window (or browser with --browser); tray icon (class Tray, pystray: Open / Quit) when "keep running in the tray" is on. |
| Server | server.py, routes_setup.py, routes_projects.py, routes_work.py, server_common.py | HTTP routes for the buttons, SSE stream, voice endpoint. |
| Screens | app/ui/index.html, app.css, js/*.js | Chat, side panel (Team, Plan, Tests, Diagrams), settings, usage, checkpoints, scorecard. One shared message box (composer.js). Load order: core, chat, side, composer, clipboard, spelling, checkpoints, scorecard, usage, screens, start. |
| Engine | engine.py + engine_watchdog, engine_limits, engine_pipeline, engine_text, engine_const | Owns all projects' sessions: watchdog, plan limits and sign-in expiry, master plan across projects. engine_pipeline.project_state gives each project's state: needs you, working, limit, waiting (for a slot), release, paused, idle. |
| Session | session.py + session_approvals, session_background, session_messages | One project's conversation with Claude: turns, approval cards, background workers, messages to events. |
| Team tools | tools.py + tools_setup, tools_planning, tools_building, tools_delivery, tools_common | The mcp__aiteam__* tools (plan approval, iterations, tests, findings, installer, GitHub...). |
| Guard | policy.py, shellcheck.py, risk.py | Decides what runs alone and what asks (L65); risk text on the cards. |
| Prompts | prompts.py, languages.py, skills.py, app/skills/* | Fred's, Mat's and the workers' instructions; bundled reviewed skills (do not edit). |
| Delivery | iterations.py, checkpoints.py, testrun.py, scorecard.py, tracking.py, freshtests.py, packaging.py, shipping.py, github.py | Iterations and Git commits, test runs on a hidden desktop, scorecard, installer, CI, releases. |
| Helpers | events.py, journal.py, ledger.py, usage.py, timeline.py, analytics.py, safefile.py, projectmap.py, upkeep.py, lessons.py | Event hub, recovery journal, token and time logs, safe JSON saves, project map, documents check, lessons. |
| Extras | voice.py, spelling.py, telegram.py, phone_outbox.py, council.py, tools_council.py, brains.py, envs.py, care.py, diagrams.py, tooling.py, updates.py, features.py | Speech to text on the PC, spelling, phone approvals, council (Claude, Gemini, Ollama; votes on real results), projects' own Python, health check, repair and backup, Mermaid diagrams, Ollama install, updates, feedback. |
| Secrets & settings | secrets_store.py, settings.py, auth.py, reset.py | Keys in Windows Credential Manager (service "AI Team Lite"); settings JSON; Claude sign-in or API key; reset. |
| Windows helpers | winhelpers.py | Voice typing, screenshots, launching programs, hidden engine console, hidden test desktop. |

## Data and storage (existing, 1.6.2)
- App data: %APPDATA%\AI Team Lite (settings.json, logs, usage and time logs, lessons). No database: JSON and JSON-lines files.
- Per project: its own folder with the documents, code, tests, reports/ and a hidden .aiteam folder (project.json, events.jsonl = chat history, run journal). Shared JSON files are saved only through safefile.py (lock per file, retry on Windows' access denied).
- Secrets: Credential Manager only; never in files, prompts or chat.
- Backups: each project is a Git repository; checkpoints use Git (go back and undo). Optional push to GitHub with approval.

## Security (existing, 1.6.2)
- Approvals (policy.decide then shellcheck.judge): reading never asks; before plan approval every change asks; after it, work inside the project, Windows temp and the app's folder runs alone; installs, Windows changes, files elsewhere, programs from elsewhere, private files and GitHub ask. Every team tool must be in a policy list (a test checks it).
- The weak point: commands run with the user's full rights. Text patterns are the only guard, and a tricked agent or a bad package can get round a pattern.
- Network: osv.dev (package names and versions only), Anthropic, GitHub, optionally Gemini and Telegram.

## Hosting, build and release (existing, 1.6.2)
- Runs only on the user's PC. Bundled Python; NSIS installer (installer/ai-team.nsi, build.sh), unsigned. Releases are built on GitHub (Linux runner); installer/build_local.py builds a test copy on this PC from an installed version, without downloads.
- GitHub Actions: tests.yml on every push; release.yml runs the tests, builds and publishes a version when VERSION or release.yml changes on main (or on demand), and does nothing if that version is already released. So: never push without the owner's approval; bump app/__init__.py, VERSION and CHANGELOG.md together.

## New work: sandbox for the team's commands (REQ-22)
Owner's PC: Windows 11 Home, so Windows Sandbox is ruled out; WSL is ruled out because projects are Windows apps.
Investigation done (iteration 11, reports/L47-sandbox-options.md, tools/sandbox_probe.py): AppContainer ran Python, Git, pip and claude.exe and refused writing outside and reading a canary file; pytest needs "read attributes" on the parent folder of the project; a restricted token refused neither.

Chosen direction: **B. AppContainer** (built only after the owner's yes).
- Where it fits: the engine is started in one place, winhelpers.hide_engine_console (it wraps anyio.open_process). The sandbox would start claude.exe inside an AppContainer from there, so every command the engine runs inherits it. testrun.run (tests on the hidden desktop) and "Launch the project" are started by the app and get the same container.
- Access granted: the project folder (read and write), read attributes on its parent folder, the bundled Python and Git (read and run), Windows temp for the project, the app's data folder only where the engine needs it. Everything else in the user profile is denied.
- Protects first: 1. writing outside the project; 2. reading private files (keys, browser data, documents). Network stays open (pip, GitHub, Anthropic need it); installs and pushes keep asking on the cards.
- Behind a setting, on by default once proven; when a command runs outside the protection, the approval card says so in one clear line. policy.py and shellcheck.py stay as the second guard.
- Still to prove on the real PC before switching it on by default: claude.exe sign-in and its own config folder, Git credentials for pushes, pip install online, apps with a window launched by tests.

## New work: 1.6.4 fix, the engine's real shell decides (CR-4)
- **What went wrong in 1.6.3**: sandbox.shell_problem looked for Git Bash only in the Git that comes with the app. That Git (MinGit) has no bash.exe, so the check tested PowerShell, which works in the box, and the engine was boxed. The engine then used the system Git Bash (C:\Program Files\Git\bin\bash.exe), which cannot start in an AppContainer on the owner's PC (0xC0000142, reproduced on 2026-12-01). Every team shell command failed (exit 66).
- **Rule**: the engine is put in the box only when the shell it will really use is proven to start in the box. The check tests that shell, found the way the engine finds it: CLAUDE_CODE_GIT_BASH_PATH, then the Git Bash next to the git.exe on PATH, then the usual install folders (Program Files\Git, the user's Programs\Git), then any bash.exe on PATH. PowerShell is tested only when no Git Bash exists anywhere.
- **The test runs in the engine's own box** (same container and temp folder as the engine, without the sign-in folder until it passes), not in the test-run box, within one 30-second budget that starts after the box is set up.
- **When the check fails, or cannot run**: the engine starts outside the box, the "Not protected" note shows on the approval cards and the Team tab, and the reason goes to the log. Test runs and "Launch the project" stay in their box. (Owner's choice: keep working with a warning, rather than asking each time or refusing.)
- **Release**: version 1.6.4, built and published by release.yml (done 2026-12-02).

## New work: taskbar colours across all projects (REQ-28, CR-1)
- **One combined state**, computed from engine.project_state for every project (no new bookkeeping):
  - orange "Waiting for you": any project in "needs you" (question, approval card, sign-in card, ideas card) or "release" (ready for your review);
  - green "Working": none orange, and at least one project "working", "waiting" (queued for a slot) or "limit" (will resume by itself);
  - grey "Nothing running": everything else (paused, idle, no projects).
  Orange wins over green. Tooltip in words, e.g. "AI Team Lite: 1 project waiting for you".
- **Where it is computed**: a small new module app/statusicon.py (pure function: list of project states -> colour and tooltip text). A light loop in main.py checks it every 2 seconds and acts only when the result changes.
- **Taskbar**: a coloured dot as a Windows overlay badge on the window's taskbar button (ITaskbarList3.SetOverlayIcon via ctypes on the pywebview window handle). Dot images drawn once with Pillow.
- **Flashing**: when the state turns orange, the taskbar button flashes (FlashWindowEx) until the card is answered; it pauses while the AI Team Lite window is in front and starts again if the window goes to the back while something still waits; it stops when the state leaves orange. Setting "Flash the taskbar until I answer" (settings.py, on by default; Settings > General). The orange dot stays either way.
- **Tray**: when "keep running in the tray" is on, the tray icon shows the same dot and tooltip.
- **Fallback**: if the badge, flashing or tray cannot be set, it is logged once and the normal icon stays.
- **Tests**: unit tests for the colour rules and flashing decisions; a Windows screen check of the taskbar button.

## New work: one message draft per project (REQ-29, CR-2)
- **In the window**: composer.js keeps a draft per project (text plus the list of attachments) in memory. On switching projects, the current box is saved to the old project's draft and the new project's draft is put in the box (empty if none). Sending clears only that project's draft. Spelling marks are redrawn for the restored text.
- **Saved with the project**: the draft is also saved to the server about 1.5 seconds after typing stops, and when switching projects or closing the window, through a new route (routes_work.py: GET/PUT /api/projects/{slug}/draft). The server stores it in the project's .aiteam/draft.json through safefile.py. Attachments are saved as references to the files already uploaded for that project (no second copy); an attachment whose file is gone is dropped with a short note under the box.
- **Opening a project** loads its draft from the server. A draft is never sent to Claude until the user presses Send.
- **Privacy**: the draft stays in the project folder on this PC (like the chat history, events.jsonl). .aiteam/ is already kept out of Git.
- **Tests**: unit test of the route and the file (save, load, clear on send, missing attachment); a browser test (type in project A, switch to B: box empty; back to A: text and attachments back; restart the server: still there).

## New work: improvement ideas after each iteration (REQ-30, CR-3)
- **Trigger**: when commit_iteration succeeds (not for already-done or parked iterations), its result tells Fred to prepare ideas, so Fred does it as his next step, before moving on. It runs after every iteration, including the clean-up.
- **Where ideas come from**: the Scout (a read-only, web-searching worker, already allowed before and after the plan) searches briefly for what similar tools offer, with a cap of a few searches; Fred adds what the project's documents and code suggest. Fred filters out anything already in REQUIREMENTS.md, the plan, the parked list, or the decision log, keeps at most 3, and sends nothing if none is worth it.
- **New team tool** propose_ideas(ideas=[{title, why, effort, source_link?}]) in tools_planning.py (policy list ALWAYS_ALLOW, like record_challenge_review). It refuses an idea whose title matches a decided one (simple text comparison of normalised titles), so an idea is never shown twice even if Fred forgets.
- **Card**: a new "ideas" card in the chat (session_approvals, like the devil's advocate cards): a table with idea, why it helps, effort and a link when it came from the web, and Yes / No buttons per row, plus an optional reason box. The project's state is "needs you" while the card is open, so the taskbar turns orange and the phone gets it if Telegram is on.
- **Answers**: Yes -> Fred records a change request for it (the normal CR card with impact, then the plan). No -> never proposed again. The work continues with the next iteration once every row is answered.
- **Decision log**: .aiteam/ideas.jsonl (one line per decision: id, title, why, effort, source, decision yes/no, date, reason) through ledger.py, plus reports/IDEAS.md rebuilt from it after each decision (a readable table, kept in Git like the other reports).
- **Cost**: one short Scout run and one short Fred step per iteration; skipped when the plan limit is near (Fred says so in one line and proposes at the next iteration).
- **Tests**: unit tests of the tool (cap of 3, no repeat of decided ideas, log and IDEAS.md written), a fake-Claude flow test (iteration committed -> ideas card -> Yes creates a CR, No is logged), a browser test of the card.

## New work: Usage window in two tabs (CR-5, change of REQ-14)
- **Data: nothing new is recorded.** Everything comes from the logs the app already keeps:
  - tokens and model per project, agent, phase and iteration: usage-log.jsonl (usage.record_tokens; estimated cost from usage.est_cost and the model prices);
  - time running and time waiting on you: time-log.jsonl (timeline.record: "lead", "worker" and "wait" spans with project, who and phase). Time waiting on you is counted for the agent who asked (Fred or Mat);
  - plan limits: usage.plan() (today's plan, 5-hour and weekly limits), as now.
  - Time blocked by a limit is not recorded and is left out (owner's choice).
- **Server**: one route (routes_work.py) GET /api/usage?scope=all|<slug>&base=day|week|month|year|all. analytics.py builds the answer: plan limits; three series (last 60 minutes per minute, last 24 hours per hour, all records per week, in time order); the totals table for the chosen time base; breakdowns by agent, by project (only for scope=all) and by phase, each row with tokens, estimated cost, time running and time waiting on you, sorted by tokens, highest first.
- **Window** (usage.js, usage part of index.html, app.css): two tabs, "Overview" and "By project". The "This project / All projects" switch is removed. By project has a dropdown of all known projects, defaulting to the open one. The time base starts on "all time". The three breakdowns are collapsible sections, closed by default. Graphs are drawn as plain SVG bars like today's (no new library). A project with no records shows "No records yet" instead of empty graphs.
- **Tests**: unit tests of analytics (sorting, time bases, scope, empty project, waiting time per agent); a browser test of both tabs (switch removed, breakdowns collapsed, time base change, dropdown) with screenshots.

## New work: "Generate the installer" button (CR-6, change of REQ-19)
- **Where**: a button in the project header, next to Pause (index.html, side or header script, app.css). It calls a new route POST /api/projects/{slug}/installer (routes_work.py).
- **When it is clickable** (GET /api/projects/{slug}/installer-state, refreshed with the project state):
  - all current iterations of the plan are done (read from the project's plan in the app, iterations.py);
  - the project is pushed: one local Git call per check (github._git with the hardened options), no network: no uncommitted changes in tracked files, and the last commit is contained in the remote branch the app last pushed (origin/<branch> as fetched by the last push);
  - otherwise the button is greyed out and its tooltip says what is missing, e.g. "Not pushed to GitHub yet" or "Iteration 3 is not finished".
- **What a click does**: runs the existing packager (packaging.py, the same code as the package_app tool: PyInstaller + Inno Setup). If a build tool is missing, a normal approval card asks first ("What this does / Risk"); no means nothing is built. Progress and the result appear in the project's chat as plain lines; the session is not woken (no Claude usage).
- **Where the file goes**: new setting "Folder for installers" (settings.py, Settings > General, a folder picker), default the user's Downloads folder. Safety rules:
  - only the finished setup .exe is copied there, nothing else; the build itself happens in the project's own delivery/ folder;
  - the folder must exist and be writable; otherwise nothing is copied and the message says why;
  - the name is <App>-Setup-<version>.exe; if a file with that name exists, the new one gets " (2)", " (3)"... before ".exe": nothing is ever overwritten;
  - the path is resolved first (no links leading elsewhere) and must be a normal folder, not a drive root, a Windows system folder, or the Start Menu or Startup folder (F-12).
- **Not for AI Team Lite's own release**: its official installer stays the GitHub-built one (release.yml); the button is for the projects built with the app.
- **Tests**: unit tests of the state rules (not pushed, uncommitted change, iteration open, all good), of the file naming (no overwrite), and of the folder checks; a browser test of the greyed button with its tooltip; one Windows-only test that a fake build is copied to a temp "installers" folder.

## New work: lower token use, more output (CR-7, change of REQ-14)
Source: reports/TOKEN_SAVINGS.md (the Scout's research, with links). Checked in the installed Claude Agent SDK 0.2.165: AgentDefinition has tools, maxTurns, effort, model; ClaudeAgentOptions has effort, max_turns and env; ResultMessage has model_usage (per model: input, output, cache read, cache creation).
- **Step A1, measure properly** (do this first, so the savings can be proven):
  - session_messages.py: at the end of every run (ResultMessage), record usage rows from model_usage (one per model; helpers and thinking included) instead of adding up the per-message output figures, which the docs say are placeholders. The figures are cumulative for the engine process, so only the increase since the last result is recorded (reset when the client is recreated).
  - usage-log.jsonl rows get new optional fields cache_read and cache_write and a field src="result". Old rows keep working: usage.tokens(), est_cost() and analytics.usage_overview treat a missing field as "not recorded" (shown as "–"), never as 0, and old and new rows are never added twice for the same run.
  - Usage window: a "Cache reads" column in the totals and the breakdowns, plus "Output share" (output tokens / all tokens) in the totals, so the before/after effect is visible.
- **Step A2, compact earlier**: new setting "Compact the conversation earlier (uses fewer tokens)" in Settings > General, on by default. When on, auth.cli_env adds CLAUDE_CODE_AUTO_COMPACT_WINDOW=200000 to the engine's environment; when off, nothing is added. Takes effect at the next start of a project's engine.
- **Step A3, slim worker briefs**: prompts.py: the Developer and Tester instructions no longer say "read the full REQUIREMENTS, ARCHITECTURE and PLAN first"; they say "the brief quotes what applies; open a named section of a document only when the brief points to it". Fred's instructions say to quote the requirement text, decisions and file list that apply in every worker brief.
- **Step B, per-worker limits** (second iteration): the worker definitions (AgentDefinition, where the app builds the agents) get:
  - effort "low" for Reviewer, Challenger, Scout and Diagrammer (owner's choice, Reviewer included; tests still run either way);
  - an explicit tools list per worker (read-only ones keep only reading tools; Developer and Tester keep what they use today, listed explicitly);
  - maxTurns per worker (Developer and Tester 60, others 30), so a looping worker stops with a clear message instead of using the plan;
  - nested helpers limited to one level and the SDK's built-in general helper switched off (CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1, CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS=1 in the engine environment), if the installed engine honours them; if a test shows it does not, that part is dropped and noted.
- **Proof**: the Usage window "By phase" breakdown and the totals (output share, cache reads) for the first iterations after the change, compared with the iterations before (old rows show "–" for the new fields). Fred reports the figures after the next real iteration.
- **Tests**: unit tests: a fake ResultMessage with model_usage gives rows with the right fields; old rows still load and show "–"; the setting on and off changes the engine environment; prompts no longer contain the "read the full" sentence; worker definitions carry effort, tools and maxTurns as listed.

## New work: lighter memory (CR-8)
Measured on 2026-12-06 (23:37): the app's process 268 MB; each project's Claude engine about 200 MB; the window (Edge WebView2) about 700 MB over 25 processes, not all of them ours; test runs about 600 MB each while they run.
- **Step 1, trial first (window in the tray)**: today, closing the window with "keep running in the tray" on only hides it (main.py on_closing -> window.hide()), so the WebView2 processes keep their memory. In pywebview, closing the last window ends webview.start (the GUI loop), so freeing the window means restarting that loop. Before building, a short trial on this PC proves the mechanism: in main.py, when the window is closed to the tray, destroy it and let webview.start return; the main thread then waits (server, engines and tray keep running in their threads) until the tray "Open" or a second start of the app asks for the window, then calls webview.create_window and webview.start again. The trial passes when the window opens, closes and reopens at least 5 times with the WebView2 processes gone in between, no crash, and the chat and SSE stream working after each reopen.
- **If the trial fails** (owner's choice): today's hiding stays, nothing else in this part is built, and Fred reports what blocked it.
- **If it passes**:
  - Bridge.show(): when no window exists, it signals the main thread to rebuild it; Bridge.quit() works with or without a window.
  - Taskbar badge and flashing (statusicon, taskbar_win) need the window handle: while the window is gone they are skipped, and the tray icon keeps its coloured dot and tooltip (the tray exists whenever this mode is on). When the window is rebuilt, the badge is set again from the current state.
  - On reopen the page loads as at start: it reconnects the live stream with the last seen number, opens the last open project (already remembered) and its saved draft (saved on the server since REQ-29), so nothing typed is lost.
  - When "keep running in the tray" is off, closing the window quits the app as today.
- **Step 2, long chats stay light while working** (chat.js): opening a long chat already shows only its latest part with "Show earlier messages" (L59). New: while a project is open and messages keep arriving, when the page holds more than 300 messages the oldest are removed from the page (never from events.jsonl) and history_from is moved back, so "Show earlier messages" loads them again. Nothing is removed while the user is scrolled up reading older messages; grouping of worker activity and the reply to approval cards keep working (cards still waiting are never removed).
- **Measuring**: a small helper script in tests (Windows-only) sums the working set of the app's process and all its child processes (msedgewebview2 included) for the same project: window open, then window in the tray after 30 seconds, then reopened; and the page's message count and the window's memory for a project with a very long chat before and after trimming. Fred reports the figures.
- **Tests**: unit and browser tests: trimming keeps the latest 300, keeps waiting cards, keeps scroll position when reading older messages, "Show earlier messages" brings trimmed ones back; for the window: Bridge.show without a window asks for a rebuild, the badge is skipped without a window, settings off still quits; the trial itself is a Windows-only test run on this PC.

## New work: memory per project, Usage changes and package updates (CR-9)
Why: on 2026-12-14 four test workers of the image-dimensionning project held about 6.4 GB; Task Manager showed them all under "AI Team Lite" (it groups every child process under the app), and nothing in the app said which project it was. Measured the same day: the app's process about 200 MB, each Claude engine 140-220 MB, the window about 180 MB.

### 1. Memory per project
- **Reading the processes** (new module app/procmem.py, Windows only, ctypes, no new package):
  - one snapshot of all processes with CreateToolhelp32Snapshot (process id, parent id, exe name), the same Windows call family already used by winhelpers._descendants;
  - for each process under the app's own process tree: its memory as Task Manager shows it by default (private working set, read with QueryWorkingSetEx-free figures from GetProcessMemoryInfo PrivateUsage / PROCESS_MEMORY_COUNTERS_EX2 when available, else WorkingSetSize), and its command line (read through NtQueryInformationProcess ProcessCommandLineInformation) only when needed for linking;
  - processes that cannot be opened (access denied, already gone) are skipped quietly and counted as "not readable".
- **Linking a process to a project** (first rule that matches wins):
  1. it is, or descends from, the Claude engine of a project's session (the engine's process id is known to the session when it starts it: hide_engine_console already sees it);
  2. it is, or descends from, a test run or "Launch the project" started by the app for a project (testrun.py and winhelpers.launch record the pid with the project slug);
  3. its command line contains the project's folder path (case-insensitive, full folder path, so "proj" never matches "proj-2");
  4. anything else under the app's tree counts as "AI Team Lite itself" (the app, the window and its WebView2 processes, voice, the tray).
  Nothing is hidden: the sum of all groups equals the app's tree total.
- **Groups per project**: "Claude engine" (claude.exe and its own children such as the shell), "Tests and launch" (rule 2 and test runners found by rule 3), "Other" (the rest linked to that project).
- **Refresh**: a background thread in the server takes one snapshot every 60 seconds (light: one pass, well under a second) and keeps the last result in memory; while the Usage window is open, the page asks every 15 seconds and a fresh snapshot is taken if the last one is older than 10 seconds. Nothing is written to disk; no history of memory is kept.
- **Read-only**: the module never stops, suspends or changes a process.
- **Server**: GET /api/memory (routes_work.py, token-protected like the other routes) returns {at, total_mb, app_mb, unreadable, projects: [{slug, name, total_mb, engine_mb, tests_mb, other_mb}]}. The project list in the state (S) gets a memory_mb figure per project from the last snapshot.
- **Window**:
  - Usage > By project: a "Memory now" section at the top for the chosen project: total, then the three groups; and in Usage > Overview a small table "Memory now by project" (project, total, engine, tests and launch, other, plus a line "AI Team Lite itself").
  - Project header: when that project's processes pass 1 GB, a short line next to the cost, e.g. "Memory 6.4 GB (tests 6.0 GB)", in the warning colour; it disappears under 1 GB. Threshold fixed at 1 GB (not a setting).
- **Tests**: unit tests of the linking rules with a fake process table (engine child, test-run child, folder in the command line, "proj" vs "proj-2", unlinked goes to the app, sum equals total, unreadable process); a Windows-only test that starts a child Python using about 300 MB from a temp project folder and finds it under that project; a browser test of the Overview table, the By project section and the header line above and below 1 GB, with screenshots.

### 2. Usage window: graph of output vs cache reads, and no plan limits in By project
- **Graph**: analytics.py adds out (output tokens) and cache_read to every point of the existing series (only rows recorded from run results since 1.6.6; older points have no value and are left empty, not 0). usage.js draws one more SVG graph, "Output and cache reads", following the "Summary by" buttons, with two lines on a logarithmic-free double scale: cache reads on the left scale, output on the right scale, and the output share (%) as a thin third line with its own small scale label. No new chart library.
- **By project tab**: planHtml (the 5-hour and weekly plan limits) is no longer shown there; it stays in the Overview tab and in the header meter. The route keeps sending plan for the Overview only (scope=all).
- **Tests**: unit test that the series carries out and cache_read and leaves old points empty; browser test that By project has no "Plan limits" section and Overview still has it, and that the new graph shows with records and shows "No records yet" without.

### 3. Package updates
- **Exact versions**: requirements.txt and requirements-dev.txt list every package with == (the versions installed and tested today, read from the .venv). The quality check's "fixed version" point is then met.
- **Dependabot**: a new file .github/dependabot.yml: ecosystem pip (requirements.txt and requirements-dev.txt) and github-actions, weekly, at most 5 open proposals, security updates as they come. Each proposal runs tests.yml on GitHub automatically. Fred proposes accepting the ones whose tests pass, one at a time, as part of the next iteration; the owner approves the merge (it is a GitHub change).
- **Kept**: the osv.dev check of the quality scorecard before each version stays as the safety net.
- **Note**: release.yml builds the installer with uv from requirements.txt, so exact versions also make each installer reproducible. pywebview, faster-whisper, sounddevice and pystray are not in the .venv used for tests; their exact versions are read from the bundled Python of the installed app.
- **Tests**: a unit test that every line of both requirement files has an exact version; a test that dependabot.yml parses and lists both ecosystems.

## New work: no orphaned test workers (CR-10)
Why: on 2026-12-14 four orphaned pytest-xdist workers of the image-dimensionning project held about 30 GB (PC at 93-99% memory). Full-suite runs had timed out at 300 s; an agent then started the suite from its own shell, outside the test tool, and nothing stopped the workers afterwards.

Checked in the code: testrun.run has three paths.
- Hidden desktop (winhelpers.run_on_hidden_desktop): already in a job object with KILL_ON_JOB_CLOSE, so every process it started dies when the run ends. Kept.
- Sandbox (_run_boxed, sandbox.start_process): no job object; on a timeout proc.kill() stops only the first process. **Gap.**
- Fallback (subprocess.Popen with shell=True): on a timeout p.kill() stops only cmd.exe. **Gap.**

### 1. Every test run in a job object
- A small helper in winhelpers.py, `job_for(proc)`, takes the existing job-object code out of run_on_hidden_desktop (CreateJobObject, KILL_ON_JOB_CLOSE, AssignProcessToJobObject) so all three paths use it.
- Sandbox and fallback paths: the process starts suspended (CREATE_SUSPENDED), is put in the job, then resumed, so no child can start before the job holds it. Where suspending is not possible (the sandbox's own start call), the process goes into the job right after it starts. It has no time to start pytest workers before then.
- Every path ends the same way, whether the run passed, failed, timed out or raised an error: the job handle is closed in a `finally`, and Windows stops every process left in the job. On a timeout the job is also stopped first (TerminateJobObject), so the output read can finish.
- If a job cannot be created (very rare), the run falls back to `taskkill /T /F /PID <pid>` on timeout and in `finally`, and this is logged.

### 2. Time limit
- New setting "Time limit for a full test run" (settings.py, Settings > General, in minutes), default **20 minutes** (1200 s). Used by commit_iteration and run_tests with scope="all". Short runs while building (scope="affected") keep 300 s. One setting only (owner's choice).
- When a run hits the limit, the result says so in plain words and tells the agent: "Do not run the tests from a shell. Split the suite with run_tests on fewer files, or ask Fred."

### 3. Clean-up sweep for leftover workers
- New function procmem.sweep_orphans() (procmem.py already reads processes, their parent and their command line with ctypes). A python.exe is stopped only when **all three** match (owner's choice A):
  1. its command line contains the xdist/execnet worker signature `import sys;exec(eval(sys.stdin.readline()))`;
  2. its program is AI Team Lite's bundled Python or a Python inside a project folder's .venv (projects known to the app);
  3. its parent process is gone (or its parent is itself a leftover from rule 1-2, so the whole stray chain goes together).
  A worker whose run is still going (parent alive) is never touched, whoever started it.
- When: once at app start (in the background, after the server is up) and after every test run.
- Logged: each stop goes to the app log (pid, program, memory, project). Usage > Overview shows a short line under "Memory now by project" after a sweep that stopped something, e.g. "Stopped 4 leftover test workers (30 GB) at 22:10".
- Stopping uses TerminateProcess on that process only. Windows' "access denied" is skipped and logged, never retried in a loop.

### 4. Tests run only through the test tool
- Prompts (prompts.py): Fred's, the Developer's and the Tester's instructions say tests run only with run_tests / commit_iteration, never from a shell or in the background, even after a timeout.
- Guard (shellcheck.py): a shell command from an agent that starts pytest or `python -m pytest`/`unittest` (any Python, with or without -n) is refused with a message pointing to run_tests. Exception: pip, venv set-up and other commands that only mention pytest as a package name. A test checks both.
- The earlier team lesson "run the full suite in the background from Bash" is withdrawn and replaced by this rule.

### 5. Not in AI Team Lite
- Why one image-dimensionning worker grows to several GB (PIL images, matplotlib figures, windows not closed) is work in that project, with its own brief. Not built here.

### Tests
- Unit: the setting (default 1200 s, used for scope "all" and commit, 300 s for "affected"); the sweep rules with a fake process table (signature + known Python + parent gone = stopped; parent alive = kept; unknown Python = kept; access denied = logged, not retried); shellcheck refuses `pytest`, `python -m pytest -n 4`, `.venv\Scripts\python -m pytest` and allows `pip install pytest`; prompts contain the rule.
- Windows-only: a fake test command starts a child that starts a grandchild Python with the worker signature and sleeps; with a 5 s limit, after the run returns no process from it is left, on the fallback path and on the sandbox path (when available). Same check for a normal finish.

## After approval
Work order: traceability of existing tests (recording the proof for REQ-1 to REQ-22), then the sandbox build if the owner says yes, then the taskbar colours, the drafts and the ideas, each its own iteration. Then CR-4 as one iteration and the 1.6.4 release. Then CR-5 (Overview tab, then By project tab) and CR-6 (installer button), released as 1.6.5. Then CR-7: iteration A (measure, compact earlier, slim briefs), then iteration B (per-worker limits), released as 1.6.6. Then CR-8: iteration 1 the window trial and, if it passes, the window in the tray; iteration 2 the long-chat trimming (released as 1.6.7). Then CR-9: iteration 1 memory per project (procmem, route, Overview table, By project section, header line); iteration 2 the Usage changes (graph, plan limits out of By project) and the package updates (exact versions, Dependabot); then CR-10 as one iteration (job object on every test path, time limit setting, sweep, shell guard and prompts); then the clean-up, released as 1.6.8.

## Decisions
| Topic | Decision | Why |
|---|---|---|
| Stopping test processes | Every test run path (hidden desktop, sandbox, fallback) runs in a Windows job object that is killed when the run ends; taskkill /T as last resort | A timeout or crash can never leave pytest workers behind; the sandbox and fallback paths had this gap |
| Full-suite time limit | One setting, default 20 minutes; short runs while building keep 300 s | Owner's choice; removes the reason to work around the test tool |
| Leftover sweep | At app start and after each test run; stops only processes with the worker signature, a known project or bundled Python, and a dead parent; logged and shown in Usage | Frees stray memory without touching a run that is still going (owner's choice A) |
| Tests from a shell | Refused by the shell guard (pytest / python -m pytest) and forbidden in the prompts; pip install pytest still allowed | The 2026-12-14 leak came from a test run started outside the tool |
