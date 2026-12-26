> Rebuilt by Fred from the existing files - please check.

# Requirements: AI Team Lite

## Problem
People who are not developers have business needs that a small tool could solve. They cannot write code, and
asking an AI chat for code gives them something they cannot check, run or hand to IT. AI Team Lite is a Windows
desktop app where Fred (an AI team lead) first checks the need is worth solving, then his AI team plans, builds,
tests and starts the tool in small steps. The owner (XaeriS) builds and uses it.

## Summary
AI Team Lite 1.6.2 is a Windows desktop app (Python server + pywebview window, plain HTML/JS screens). It drives
Claude through the Claude Agent SDK. It is the simple version of "AI Team", with its own settings, keys, sign-in and
projects.

## Users
- Non-technical people turning a business need into a prototype.
- The owner, who also works on AI Team Lite itself from inside AI Team Lite.

## Goals
- A prototype that is worth building, tested, and understandable by IT who take it over.
- Little risk to the user's PC, little usage of the Claude plan.

## Requirements

Existing (already built and released, verified only against the README, CHANGELOG, tests and code layout):

- **REQ-1 (existing) Setup.** When the user starts the app the first time, then Fred asks them to connect to Claude (subscription sign-in or API key) and walks through name, projects folder, GitHub and approvals. When no key or sign-in is present, then no project can be created. The API key is stored in Windows Credential Manager, never in a file and never shown to the AI.
- **REQ-2 (existing) Problem first.** When a new project starts, then Fred fills a Problem card (who, how often, cost today, how it is done now, success) and runs the challenge checklist before any requirement, with a "Why I ask" line per question, and saves reports/QUESTIONS.md.
- **REQ-3 (existing) Requirements and devil's advocate.** When requirements are written, then REQUIREMENTS.md holds "When ..., then ..." checks, and an independent challenger raises objections shown as cards (Keep current behaviour / Accept Fred's recommendation / Do something else); the user's reason is kept.
- **REQ-4 (existing) Prior-art check.** When the option is on, then the Scout searches the web and a card lists existing tools with links (reports/PRIOR_ART.md).
- **REQ-5 (existing) Architecture with Mat.** When requirements are agreed, then Mat asks about data, storage, security and hosting, and writes ARCHITECTURE.md; no plan is proposed before the user approves it.
- **REQ-6 (existing) Plan by iterations.** When the architecture is approved, then Fred proposes iterations with objections and answers; nothing is built until the user presses the approval button. Changes after approval go through a change-request card.
- **REQ-7 (existing) Build loop.** When an iteration runs, then tests are written first and must fail, the Developer builds one task at a time, the Tester records every test, the Reviewer checks, and the iteration is saved to Git only when the whole test suite passes.
- **REQ-8 (existing) Traceability and quality scorecard.** When a version is prepared, then each requirement is shown as proven or not proven by a test, and a plain-words scorecard (tests, code check, packages with osv.dev, leftover secrets, open findings, documents) is shown and saved as reports/QUALITY.md. Fixed versions of packages and security findings are tracked until fixed or accepted with a reason.
- **REQ-9 (existing) Approvals only for what is risky.** When a plan is approved (default mode), then the team works without asking inside the project folder, Windows temp and the app's folder; installing software, Windows changes, files elsewhere, programs from elsewhere, private files and GitHub still ask. Mode "Always" asks for everything. Text inside a file never triggers a false alarm.
- **REQ-10 (existing) Approve from the phone.** When Telegram is connected, then approval cards arrive with Approve/Decline buttons and stuck/limit alerts; only the owner's chat is accepted and high-risk actions stay at the PC unless allowed.
- **REQ-11 (existing) Work keeps moving.** When nothing moves for 3 minutes Fred says what runs; after 5 minutes the app wakes Fred, then restarts the step, then asks the user; never while a question waits. When the plan limit is reached, work resumes after reset. An expired sign-in shows one card with "Sign in again".
- **REQ-12 (existing) Pipeline and Team panel.** When several projects exist, then the Pipeline shows progress and projects can run in turn; the Team panel shows who works, waits or is idle.
- **REQ-13 (existing) Talking and typing.** When the user clicks the microphone, then speech becomes text on the PC; if it cannot hear, it says why and offers "Test microphone". Screenshots and files can be pasted or dropped; misspelt words get a red wavy line with corrections on right-click; chat text can be copied.
- **REQ-14 (existing) Usage and cost.** When the user clicks the usage meter, then they see cost per iteration, day, week, month, agent and phase, time per phase, and remaining Claude plan.
- **REQ-15 (existing) Checkpoints.** When an iteration is finished, then "What changed" shows requirement and files in plain words and "Go back to this point" restores it with an undo; nothing is deleted.
- **REQ-16 (existing) Existing folder.** When the user picks "Continue an existing folder", then Fred reads it read-only, rebuilds the missing documents and asks to confirm them. An oddly named folder never empties the project list.
- **REQ-17 (existing) Diagrams.** When the plan is approved, then a card asks whether to draw the overview diagram (Archify), shown in a Diagrams tab.
- **REQ-18 (existing) Council.** When a big decision comes up and brains (Gemini free tier, Ollama) are added, then the brains answer, review each other anonymously and Fred decides.
- **REQ-19 (existing) Delivery.** When a project is finished, then Fred can package a Windows installer (Start menu, icon, optional desktop shortcut, uninstaller, no admin rights), add GitHub tests and publish a release, each GitHub step with the user's approval. A whole-project clean-up runs after every code change, just before the push.
- **REQ-20 (existing) Layout and speed.** When the window is half or a quarter of the screen (down to 480 x 400), then everything stays usable; a long chat opens on its latest messages with "Show earlier messages".
- **REQ-21 (existing) Share and update.** The owner can publish AI Team Lite's source to a GitHub repo and the app checks for a newer version; the installer is built by GitHub's Release workflow on each push to main.

Still to do (from WORKLIST-PRIVATE.md), in the owner's order:

- **REQ-22 Sandbox for the team's commands (L47, planned 1.6.3, investigate first).** When the team runs a command, then a bad package or a tricked agent cannot reach the rest of the PC, with no setup effort for the user beyond a one-time permission. Step 1: a written comparison (restricted token + job object, AppContainer, Windows Sandbox, WSL, separate Windows user) with what each protects and which Windows editions it works on, and a recommendation. Step 2, only after the owner says "go": build it behind a setting and show a clear line on the approval card when a command runs outside the protection. When the Windows edition is Home, then Windows Sandbox is not offered.

- **REQ-28 Taskbar icon colour (CR-1, change request).** When any project waits for me (a question or an approval card), then the AI Team Lite icon on the taskbar (and next to the clock when the tray is on) is orange. When no project waits and at least one is working, then it is green. When nothing waits and nothing works, then it is grey. When both apply, orange wins. When I answer the last waiting card, then the icon leaves orange within a few seconds. When the window is hidden or minimised, then the colour still updates. When the colour cannot be shown, then the normal icon stays and nothing else breaks. The tooltip also says in words what the colour means.

- **REQ-29 One message draft per project (CR-2, change request).** When I type in the message box and click another project in the list, then the box shows that project's own unsent text (empty if none) and my text stays with the first project. When I return, then my text and the files and screenshots I attached are there again. When I send, then only that project's draft is cleared. Open question: should drafts survive closing the app?
- **REQ-30 Improvement ideas after each iteration (CR-3, change request).** When an iteration is finished and other iterations of the plan are still to build, then no ideas are proposed (CR-15). When the last iteration of the plan is finished (normally Clean-up; the last planned iteration when Clean-up is turned off; again after the new last iteration when the plan is extended), then Fred shows a table of up to 3 interesting features or improvements that are not already in the requirements, the plan or the parked list: idea, why it helps, effort, with a Yes and a No button per row. When I click Yes, then it becomes a new requirement through a change request. When I click No, then it is not proposed again. When I decide, then the decision (idea, Yes or No, date, optional reason) is saved in the project (reports/IDEAS.md and a log). When there is no new idea worth proposing, then nothing is shown. An idea already decided is never shown twice.
- **REQ-31 Ideas inbox (CR-14, change request).** The "Requested features" list becomes one inbox of my own ideas, for AI Team Lite, any existing project or a new project.
  - When I add an idea in the window, then I choose what it is for (AI Team Lite, one of my projects, or a new project) and it is saved at once with its date, with no analysis and no plan usage.
  - When I open an idea to review it, then Fred challenges it with the usual checklist (does something already do it, who uses the result, second copy of the truth, upkeep, sensitive data, smallest version) and recommends do it, a simpler alternative or drop it, with his reasons.
  - When I choose "Act on it" on a new-app idea, then a new project starts with its Problem card filled from the idea and the challenge. When I choose it on a change idea, then a change request is opened on the linked project once its plan is approved, and approved on the usual card. Before that, Fred adds the idea to the requirements talk (or parks it while the hard part is unproven), and the Ideas page says so. A dropped idea can be restored to the inbox with "Restore". An idea dropped, sent or acted on in Ideas shows as "Handled in Ideas" on Fred's after-iteration ideas card and no longer waits for Yes/No.
  - When I choose "Not now", then the idea stays in the inbox. When I choose "Drop", then it is archived with my reason and never proposed again.
  - When the idea is empty or a duplicate, then it is refused with the reason. When its linked project was deleted, then I am asked to re-link it or make it a new app.
  - REQ-30 (Fred's ideas after each iteration) and the parked list per project stay as they are, and an idea from them can be sent to this inbox. Telegram capture is out of scope for now (the owner will design it later).

## Out of scope
- Languages other than Python for the apps the team builds.
- Removed on purpose, do not bring back: Strix, Rust, Changes tab, Graphify, clean-up button, OmniRoute, ask_brain/delegate_code routing, model choice per role, Advanced mode.
- Changing the installed copy of AI Team Lite while it runs.

## Inputs and outputs
- In: the user's chat (typed or spoken), attached files and screenshots, existing project folders.
- Out: project documents (REQUIREMENTS, ARCHITECTURE, PLAN, STATUS), code, tests, reports/ (screenshots, test logs, QUALITY.md, QUESTIONS.md), Git commits, a Windows installer.

## Constraints
- Windows PC; bundled Python; app data in %APPDATA%\AI Team Lite; instance port 47824.
- Secrets only in Credential Manager. Nothing personal in public code.
- Every push to main publishes a public version: never push without the owner's approval; bump app/__init__.py, VERSION and CHANGELOG.md together.
- Commits use XaeriS <XaeriS@users.noreply.github.com>.
- Source files stay under about 500 lines. app/skills/* are other people's reviewed copies: do not edit.
- Tests: `python -m pytest -q` and every `tests/ui_*.py`; `python -m pyflakes app tests` prints nothing.

## Assumptions (to confirm)
- The existing features REQ-1 to REQ-21 work as the README and CHANGELOG say; I did not run them.
- The next version is 1.6.3 and starts with the L47 investigation.
- The owner's Windows edition is unknown (Home or Pro).

## Decisions
- 2026-11-17: L50, L55, L56, L57, L52a and L52e set aside by the owner.
- L47 is investigated first and built only after the owner's "go".
- 2026-12-22: REQ-31 "Act on it" on a change idea opens a change request only once the project's plan is approved; before that Fred adds it to the requirements talk or parks it (owner, council 05a67342). The Ideas inbox owns an idea's status; Fred's after-iteration card reads it.

## Open questions
- Needs clarification: what Windows edition does the owner's PC run?

## Checked against the code
- Version in VERSION is 1.6.2 and matches the latest CHANGELOG entry.
- The CHANGELOG dates 1.6.2 as 2026-11-21, while WORKLIST-PRIVATE.md is dated 2026-11-20 and the last commit is 1.6.2: the date in the CHANGELOG looks one day ahead.
- .gitignore has an uncommitted change adding `.aiteam/`; PROJECT_MAP.md is untracked.

## Change requests
- **CR-4 (bug, REQ-22, 2026-12-01):** In 1.6.3 every shell command of the team fails (exit 66) when file protection is on, so no .venv can be created. When the engine's shell (the Git Bash it really uses: CLAUDE_CODE_GIT_BASH_PATH, Git on PATH, usual Program Files locations) cannot be proven to work inside the box, then the engine starts unboxed with the "Not protected" warning. Workaround until fixed: untick "Protect my files" in Settings. Fix ships as 1.6.4.
- **CR-5 (change of REQ-14, 2026-12-04): Usage window in two tabs.** The "This project / All projects" switch is removed.
  - When I open Usage, then I see two tabs: "Overview" (all projects) and "By project".
  - Overview, in this order: (1) plan limits: my Claude plan, the 5-hour limit, the weekly limit; (2) three graphs: last 60 minutes, last 24 hours per hour, all records by week; (3) a table of tokens used, time running and estimated cost, with a time base selector (day, week, month, year, all time), starting on all time; (4) breakdown by agent; (5) by project; (6) by phase. Parts 4 to 6 show tokens used, estimated cost, time running, time waiting on human, time blocked by limit, and are collapsed until I open them.
  - When a graph or table is shown, then it is sorted by tokens, top consumer first.
  - By project: a dropdown with all projects; the same layout for the chosen project, without the by-project breakdown; the plan limits are the same as in the Overview.
  - When a project has no records yet, then its tabs show empty tables with a plain "no records yet" line, not an error.
- **CR-6 (change of REQ-19, 2026-12-04): "Generate the installer" button.** A button at the top of the project window, next to Pause.
  - When the project is pushed to Git and all its current iterations are finished, then the button is clickable; otherwise it is greyed out and its tooltip says what is missing ("not pushed to Git yet", "iteration N not finished").
  - When I click it, then the installer is built on this PC with the app's packager and the setup file is put in the folder chosen in Settings ("Folder for installers", default: Downloads); the chat says where the file is.
  - When the build tools are missing, then I am asked once before anything is installed; when I say no, nothing is built.
  - When the chosen folder does not exist or cannot be written, then nothing is built and the message says why.
  - It does not replace the official installer of AI Team Lite itself, which GitHub builds.
- **CR-7 (change of REQ-14, 2026-12-06): Reduce token use, more output.** Source: reports/TOKEN_SAVINGS.md.
  - When a Claude run ends, then the app records its output tokens, cache-read tokens and the tokens of helpers and thinking (from the run's final result) per project, agent and phase, and the Usage window shows cache reads as an extra column; where a figure is not available it says "not recorded", never a wrong 0.
  - When the setting "Compact the conversation earlier" is on (default), then Claude's engine starts with a 200,000-token compaction window; when it is off, nothing is passed.
  - When Fred briefs a worker, then the brief quotes the requirements, decisions and files that apply to the task; the Developer and Tester prompts no longer tell workers to read the whole REQUIREMENTS, ARCHITECTURE and PLAN files first (they open a named section only when the brief points to it).
  - Second step, after checking that the installed SDK supports it: effort "low" for Reviewer, Challenger, Scout and Diagrammer; an explicit tool list and a maximum number of turns per worker; nested helpers limited to one level.
  - Success: for the same kind of work, the Usage window shows fewer total tokens per iteration and a larger share of output tokens than before.
- **CR-8 (2026-12-06): Lighter memory.** Measured: app 268 MB, each Claude engine about 200 MB, the window (Edge WebView2) about 700 MB.
  - When "keep running in the tray" is on and I close the window to the tray, then the window is destroyed to free its memory while the app, the team and the taskbar/tray colour keep running; when I reopen it from the tray or the taskbar, then the window is rebuilt within a few seconds and shows my open project, chat and unsent draft as before.
  - When a chat is long, then the page holds only the latest messages (about 300) with a "Show earlier messages" button that loads older ones; nothing is deleted from the saved chat, and new messages and the live stream keep arriving as before.
  - When "keep running in the tray" is off, then closing the window quits the app as today.
  - Success: with the window in the tray the app's total memory (its process plus its window processes) drops by several hundred MB, and a project with a very long chat uses visibly less memory; measured before and after.
  - Not included (owner said no): a queue for test runs across projects, stopping idle engines.
- **CR-9 (2026-12-14): Memory per project.** Task Manager lumps every process AI Team Lite starts under one name. On 2026-12-14 four test workers of the image-dimensionning project held about 6.4 GB and nothing in the app showed which project it was.
  - When I open Usage > By project, then each project has a Memory column: its total now, split into its Claude engine, its test and launch processes, and other processes it started.
  - When a project's processes use more than 1 GB, then its header shows a short line ("image-dimensionning: 6.4 GB, tests 6.0 GB") so I see which project causes it.
  - When two projects work in parallel, then each shows its own memory and the total matches the app's total in Task Manager within a small margin.
  - When a process cannot be linked to a project, then it is counted under "AI Team Lite itself" and nothing is hidden.
  - Read-only: nothing is stopped. Optional later step, not included now: a button to stop a project's heavy processes with an approval card.
- **CR-10 (2026-12-14): No orphaned test workers.** On 2026-12-14 four orphaned pytest-xdist workers (about 30 GB) from full-suite runs filled the PC's memory (93-99%, Chrome could not open tabs). Cause: full-suite runs timed out at 300 s, then an agent started the tests from its own shell, outside the test tool's process box; the fallback path in app/testrun.py also kills only cmd.exe on a timeout.
  - When the team runs tests, then it does so only through the test tool; briefs to workers say so, and a timeout is never worked around with a background run from a shell.
  - When the full suite is run, then the default time limit is 900 s and the limit is a setting.
  - When a test run times out, ends or is abandoned, then no process it started (pytest and its workers) is left running, on every path of the test tool.
  - When AI Team Lite starts and after every test run, then it looks for leftover pytest workers (command line contains the xdist bootstrap, program is a project .venv Python or the bundled Python), stops them and writes what it stopped to the log.
  - Success: after a full run, passed, failed or timed out, no worker is left.
  - Separate, not part of AI Team Lite: finding why one worker of image-dimensionning grows to several GB (own brief in that project).
- **CR-11 (2026-12-16, approved): Status always matches the real work.** Bug seen on Emberpane: the header says "Idle" while the Team panel shows Fred "working". Causes found: the status is recomputed only when an event reaches the window (no regular refresh); the Team panel refreshes on its own every 5 minutes; the server reports "working" only while a turn or background worker runs, so gaps between turns and tool-started test runs show "Idle"; nothing re-reads the state after the stream reconnects.
- **CR-12 (2026-12-16, approved): Long steps show progress and are not interrupted.** Seen on iteration 46: commit_iteration runs the full tests for about 5 minutes with nothing on screen; the user pressed Wake Fred up, which interrupted it and reported it as "rejected" although the commit had been made. When commit_iteration or a test run takes longer than a few seconds, then the window shows a line such as "Running the tests, about 5 minutes" with the elapsed time. When the user presses Wake Fred up or the 5-minute nudge fires while a commit or test run is in progress, then the app says it is still running and does not interrupt it. When a step was interrupted anyway, then Fred checks the real result (git log, test log) and reports it, never "rejected" without looking.
- **CR-13 (2026-12-17, approved): Approval cards describe the exact change in plain words.** Seen on a "Run a command" card: a generic category list, a risk line that contradicts itself ("changes files outside the project; read-only or easily undone") and the command cut off after one line. When a card asks to run a command, then it says in one plain sentence what this specific command does (which folder and files, what it reads, changes or sends where), shows the full command without cutting it (copyable), and gives one consistent risk level with its one reason. When the card is for a file change, then it names the file and what is added or removed. When the command cannot be explained (obfuscated, too long to read), then the card says so and rates it high risk. Applies to the PC card, the project card and the phone card.
  - When a project plans, builds, tests or reviews, then its status says so: Working (planning), Working (developing), Working (testing), Working (reviewing).
  - When the team waits for my answer or approval, then the status is "Idle (waiting for your input)"; when all work of a version is done, "Completed"; Paused and Usage limit stay.
  - When the window is open, then the status of every project is re-read every 10-15 seconds, and at once after the connection to the app was lost and came back.
  - When I look at the sidebar, the header and the Team panel, then they show the same state (one source), never "Idle" next to a working role.
- **CR-14 (2026-12-22, approved): Ideas inbox.** Capture my ideas now in the window, review them later with Fred's challenge, then act (new project or change request), keep for later or drop. See REQ-31. Touches architecture (a store shared by all projects, a Telegram command, starting a project from an idea): goes to Mat first. The clean-up of iteration 49 is paused and redone after it.
- **CR-15 (2026-12-26, approved): Ideas only once the whole plan is finished.** Fred proposes improvement ideas only after the last iteration of the plan (normally Clean-up), not after every iteration. See REQ-30. Does not touch the architecture.
