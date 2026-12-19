# AI Team Lite 2: requirements and plan

Status: **draft for the owner's approval** (2026-12-17). Nothing is built until the owner approves this plan.

## 1. Why a version 2

Measured on the owner's PC from 14 Oct to 17 Dec 2026 (AI Team Lite 1.6.x):

- Apps pass thousands of tests but often do not do the real job. Emberpane: 1,715 passing tests while its status
  said "the real model has not been run yet"; Auto 3D Printer: about 22 "tested with a fake / not run for real"
  notes; photo-to-3D still does not give usable prints. The same image task was done directly in Claude Code.
- The team works with less than Claude Code itself: Sonnet for the lead and the Developer, a 60-turn limit for the
  Developer, Haiku and effort "low" for reviews, Claude Code's own skills and settings switched off.
- Output was 0.38 % of 2,035 M tokens. *Corrected 2026-12-18:* this line first said the lead wrote 90 % of all output
  and the Developer 2 %. That was wrong: 1.6.x booked a whole turn, workers included, to the lead. The engine's own
  transcripts show the lead wrote 17 % of the output and made 1 % of the code edits, the Developer 41 % and 88 %.
- 846 approval cards, 324 step restarts, 55 "stuck" events, 51 engine crashes.
- The hard part comes last: Emberpane reached "expand photo" only around iteration 75, after many features around it.
- The home-made guard (text patterns) has open medium findings (F-14, F-16, F-17); the home-made sandbox does not
  work and is switched off.
- Projects used the app's own Python: moving the app broke 8 project environments.

**What works and stays:** the method (problem first, devil's advocate, requirements as "When ..., then ...",
architecture, plan, tests, build, review), traceability and the scorecard, the installer, and the window for people
who are not developers.

## 2. Goals and success measures

Goal: the same guided window and method, with an engine that works as well as Claude Code and a process that proves
the real result.

Success, measured against the 1.6.x figures above:

| Measure | Target |
|---|---|
| Acceptance test 1 (Emberpane "expand photo", section 7) | Passes: the owner accepts real results on 3 real photos |
| Acceptance test 2 (Auto 3D Printer, section 7) | A clear, evidenced answer on feasibility; if feasible, one real model sliced by the app |
| Requirements proven by a real run | 100 % of finished requirements |
| Approval cards per iteration | At least 70 % fewer than 1.6.x |
| Lead's share of output tokens | Under 30 % (the builder does the building) |
| Step restarts by the watchdog | Rare; each one explained in the log |
| Project environments broken by moving or updating the app | None |

## 3. What stays, changes and leaves

| Part | v1 files | v2 |
|---|---|---|
| Window: chat, Team tab with icons, status, requirements list, pipeline, settings | `ui/*`, `server*.py`, `routes_*.py` | **Kept**, extended (proof status, council card, one status source) |
| Usage, cost, memory per project | `usage.py`, `ledger.py`, `timeline.py`, `analytics.py`, `procmem.py`, `ui/usage.js` | **Kept** |
| Voice, spelling | `voice.py`, `spelling.py`, `ui/spelling.js` | **Kept** as they are |
| Method and documents | `prompts.py`, `challenge.py`, `ideas.py`, `projectmap.py`, `lessons.py` | **Rewritten prompts**, same method plus three new rules (section 4) |
| Iterations, checkpoints, tests on a hidden desktop | `iterations.py`, `checkpoints.py`, `testrun.py`, `freshtests.py` | **Kept**; "done" now needs real proof |
| Scorecard, tracking, installer, GitHub, releases | `scorecard.py`, `tracking.py`, `packaging.py`, `github.py`, `shipping.py` | **Kept**; the scorecard counts only real proof |
| Engine and sessions | `engine*.py`, `session*.py`, `models.py` | **Rebuilt**: Claude Code configuration (section 5) |
| Guard: text patterns | `policy.py`, `shellcheck.py`, `risk.py`, `command_explain.py` | **Removed**: Claude Code's permission rules and auto mode |
| Sandbox | `sandbox.py`, `sandbox_win.py`, `sandbox_launch.py` | **Removed** (does not work; Claude Code's sandbox is macOS/Linux only) |
| Council | `council.py`, `brains.py` | **Rebuilt**: Claude and Gemini models, automatic moments, judges real results |
| Telegram | `telegram.py` | **Kept and fixed** (section 5.6) |
| Diagrams | `diagrams.py`, Archify, bundled Node | **Replaced** by Mermaid diagrams drawn in the window (no Node, no Archify) |
| Watchdog | `engine_watchdog.py` | **Simplified**: stuck detection and plain messages, fewer automatic restarts |

About 1,800 lines of guard and sandbox code, the Ollama catalogue and the Archify/Node bundle go away.

## 4. Requirements

Carried over unchanged from 1.6.x: setup (REQ-1), problem first (REQ-2), requirements and devil's advocate (REQ-3),
prior-art check (REQ-4), architecture with Mat (REQ-5), plan by iterations (REQ-6), Team panel and pipeline (REQ-12),
talking and typing with voice and spelling (REQ-13), usage and cost (REQ-14, CR-5, CR-7), checkpoints (REQ-15),
continue an existing folder (REQ-16), delivery and installer (REQ-19, CR-6), layout (REQ-20), share and update
(REQ-21), taskbar colour (REQ-28), drafts per project (REQ-29), improvement ideas (REQ-30), lighter memory and memory
per project (CR-8, CR-9), no orphaned test workers (CR-10), one status source (CR-11), progress on long steps (CR-12).

New or changed:

- **V2-1 Engine like Claude Code.** When the team works, then it runs on Claude's engine configured as Claude Code
  is: the most capable model for the lead, the builder and the challenger; no turn limit for building; normal or high
  effort for reviews; Claude Code's skills switched on; models and effort are settings with these defaults.
- **V2-2 Fred manages, the builder builds.** When work is planned, then Fred writes a short brief (goal, the
  requirements it serves, files, how it will be proven) and hands it to the builder; Fred does not edit code. The
  Usage window shows the lead's share of output; above 30 % for an iteration, the owner sees a note.
- **V2-3 Prove the hard part first.** When the problem and requirements are agreed, then Fred and Mat name the
  riskiest capability (for example "turn one photo into a printable mesh on a 6 GB graphics card") and the team
  proves it on this PC with real data before any screen is built. The owner sees the real output (pictures, files,
  measures) on a Proof card and decides: go, change the goal, or stop. When it cannot be done, then the card says
  so with evidence and alternatives (other models, an online service with its cost and privacy).
- **V2-4 Done means real proof.** When a requirement is marked done, then a real run with real inputs is recorded in
  reports/proof/ (screenshots, output files, measures, logs), the AI has looked at it (it can read pictures and
  renders) and says in plain words whether it meets the "When ..., then ..." check, and the owner can open it.
  Tests with fakes stay as extra protection but never prove a requirement on their own. The scorecard shows "proven
  for real", "tested with fakes only" and "not proven".
- **V2-5 Scope guard.** When the core goal (V2-3) is not proven, then no new feature is planned; ideas go to the
  parked list. When an iteration adds screens around an unproven core, then the Challenger objects.
- **V2-6 Approvals by Claude Code's rules, cards in the window.** When the team wants to act, then Claude Code's
  permission rules and auto mode decide: allowed actions run without a card, forbidden ones are refused, and the
  rest show a card in the AI Team Lite window (and on the phone when away). The card says in one plain sentence what
  this action does, shows the full command, and gives one risk level with its reason. Defaults: work inside the
  project folder runs alone; installing software, files outside the project, Windows settings and GitHub ask. A
  pending card survives an app restart.
- **V2-7 Council.** When a big decision comes (architecture choice, the hard-part check of V2-3, the same problem
  failed 2 to 3 times) or a real result must be judged (V2-4), then the council answers: Claude models in
  different roles (Opus, Sonnet, Haiku) and Gemini models (a Pro and a Flash model); Ollama optional. Members answer
  on their own, review each other anonymously, and the chairman (Fred, or Mat for architecture) decides. For a
  result, members see the real output (pictures) and vote "good enough" or not, with reasons. A council card shows
  each position, where they disagree and the decision; it is saved in the project's decisions. The estimated cost is
  shown before it runs and a cap is a setting. It works with Claude alone when no Gemini key is set. A free-tier
  Gemini key shows a privacy warning.
- **V2-8 Telegram that works.** When a card is sent to the phone, then it is kept on disk with its link to the
  request; after an app or step restart it is sent again with the new link, and an old button says the request
  moved. A failed send is retried until it gets through or the card is answered on the PC. The wait between
  retries never exceeds 30 seconds. Only what needs the owner is sent (cards, stuck, limit, finished). High-risk
  actions stay at the PC by default.
- **V2-9 Projects do not depend on the app.** When a project's Python environment is created, then it uses a Python
  kept apart from the app's install folder, so moving, updating or uninstalling AI Team Lite never breaks it. When
  the app starts, then it checks every project's environment and offers "Repair" for a broken one.
- **V2-10 Backups.** When a project has no GitHub copy, or unsaved work older than a day, or its folder disappears,
  then the project list says so with one click to fix (push, or point to the new folder).
- **V2-11 Diagrams in the window.** When the plan is approved, then the overview diagram is drawn as Mermaid in the
  Diagrams tab, with no extra program to install.
- **V2-12 Side by side during the build.** While v2 is built, then it installs and runs beside v1 with its own name
  ("AI Team Lite 2 (preview)"), app data folder, port, Credential Manager entries and Start menu entry; v1 keeps
  working unchanged.
- **V2-13 Move from v1.** When v2 is accepted, then a one-time import brings v1's projects list, settings, lessons,
  usage history and keys (owner confirms), and v1 can be uninstalled keeping the projects.

Out of scope: the home-made sandbox; text-pattern guards; Archify and the bundled Node; languages other than Python
for the apps the team builds (unchanged).

## 5. Architecture

### 5.1 Overview
Same shape as v1: a local Python server serves the window (pywebview, Edge WebView2); live updates by server-sent
events; the team runs through the Claude Agent SDK, which starts Claude Code's engine (claude.exe). Checked on
2026-12-17 in the bundled SDK (0.2.165, engine 2.1.294): permission mode "auto" is offered; options exist for
effort, thinking, skills, plugins, setting sources, hooks and file checkpointing; the SDK's sandbox is macOS/Linux
only.

### 5.2 Engine configuration (per project)
- Lead (Fred): Opus. Builder: Opus, high effort, no turn limit. Tester: Sonnet. Reviewer: Opus, normal effort.
  Challenger: Opus. Scout: Sonnet. All are settings.
- `setting_sources=["project"]` and AI Team Lite's own skills shipped as a plugin (method, proof, packaging), so the
  team gets Claude Code's skills plus ours, and never the owner's personal Claude Code settings.
- `permission_mode="auto"` with allow and deny rules written by the app (project folder allowed; outside folders,
  installs, Windows settings and `git push` ask; private folders denied). The app's permission callback turns every
  "ask" into a card. Iteration 1 checks exactly how auto mode and the callback work together; if auto mode cannot
  be used through the SDK, the fallback is the rules plus cards.
- Card wording comes from the tool call itself (the command and its stated purpose) plus one short Haiku
  explanation when the purpose is missing; risk level from the rule that asked.
- The engine's PATH puts Python's own folders first and never MinGW folders before them (lesson from the
  Auto 3D Printer OpenSSL crash).

### 5.3 Process
Problem, then Challenger, then requirements, then **hard-part proof** (V2-3), then architecture, then plan, then
iterations. Each iteration: brief, tests first, build, real proof run, review, save when the tests pass and the proof
is recorded. Fred stays out of the code.

### 5.4 Proof records
`reports/proof/<requirement>/<date>/`: inputs, outputs, screenshots or renders, a `proof.json` (requirement, what
was run, result, the AI's verdict, the owner's verdict). The scorecard and the requirements list read from there.

### 5.5 Council
`council.py` rebuilt around providers: Claude (through the same sign-in, no extra key) and Gemini (key in Credential
Manager); Ollama optional. Questions and pictures are sent to each member, then anonymous review, then the chairman.
Every call is recorded in the usage log under "Council".

### 5.6 Telegram
Pending phone cards in the project's `.aiteam` folder; re-sent after restarts; send queue with retries; long-poll
reconnects at most 30 seconds apart; plain notice when a button is out of date.

### 5.7 Data
Unchanged layout: `%APPDATA%\AI Team Lite 2` during the preview, project folders with `.aiteam`. Project Python
environments use a Python kept in the app data folder (not the install folder), or uv-managed Pythons.

## 6. Plan

Built by Claude Code directly (not by v1), on a branch `v2`, one iteration at a time, each shown to the owner before
the next starts. v1 receives only urgent fixes in the meantime. No public release until section 7 passes.

| # | Iteration | Proof that it is done |
|---|---|---|
| 0 | Side-by-side identity (V2-12): name, data folder, port, keys, Start menu | v1 and v2 open at the same time, each with its own projects |
| 1 | Engine spike: auto mode and permission callback through the SDK, Opus builder, skills on | A scripted session on a throwaway project: which actions ran, which asked, which were refused; written up with a go/no-go |
| 2 | New engine and team (V2-1, V2-2, V2-6); guard and sandbox code removed; cards survive restarts | A small real project built end to end; card count and lead share recorded |
| 3 | Process: hard-part proof, proof records, scope guard (V2-3, V2-4, V2-5); scorecard update | The small project's requirements show "proven for real" with records the owner can open |
| 4 | Window: Team tab, one status source, requirements with proof status, pipeline, long-step progress, Mermaid diagrams (V2-11) | Screenshots at full, half and quarter screen; status matches in sidebar, header and Team tab |
| 5 | Projects independent of the app, start-up health check and Repair, backup check (V2-9, V2-10) | Move the app folder: every project still runs; break one environment: Repair fixes it |
| 6 | Council with Claude and Gemini, automatic moments, judging real pictures (V2-7) | One real decision and one real picture judged, with the card and the cost shown |
| 7 | Telegram fixes (V2-8) | Restart the app with a card pending: the phone gets the new card and the old button says it moved; pull the network for a minute: nothing is lost |
| 8 | Usage, memory, voice, spelling carried over; v2 installer | Installer built and installed beside v1; voice and spelling work in the installed copy |
| 9 | Acceptance test 1 (section 7) | Owner's verdict |
| 10 | Acceptance test 2 (section 7) | Owner's verdict |
| 11 | Import from v1 and switch (V2-13) | v2 installed in the owner's chosen folder with all projects; v1 uninstalled keeping projects |

## 7. Acceptance tests

1. **Emberpane, "expand photo"** (known to be possible: the owner's photos were extended directly in Claude Code).
   On a branch of Emberpane, v2 makes expand photo give results the owner accepts on 3 of his own photos. Recorded:
   tokens, time, approval cards, lead share. If v2 fails here, the fault is v2.
2. **Auto 3D Printer, photo to printable model** (not known to be possible on a 6 GB card). v2 runs the hard-part
   proof first and answers with evidence. If feasible: one real photo becomes a model the app slices with Bambu
   Studio; the owner decides whether to print it. If not: a costed alternative.

## 8. Risks

- **Cost and plan limits.** Opus for more roles costs more per token; fewer wasted turns should offset it. Measured
  in iterations 2 and 9; defaults adjusted if needed.
- **No sandbox on Windows.** Protection is Claude Code's rules and auto mode, not isolation. The README keeps the
  "use a test machine, keep real data away" warning.
- **Auto mode through the SDK** may behave differently from the desktop app; iteration 1 decides before anything
  depends on it.
- **The SDK moves fast.** Pin versions, keep a short real-engine smoke test before each release.
- **Two apps for a while.** Separate names, folders and keys avoid clashes; v1 is frozen except urgent fixes.

## 9. Open questions for the owner

1. ~~Name~~: decided, "AI Team Lite" version 2.0 (the side-by-side preview shows "AI Team Lite 2.0 (preview)").
2. ~~Diagrams~~: decided, Mermaid in the window; Archify and the bundled Node are dropped. A polished one-off
   diagram can still be drawn on request for a presentation.
3. ~~Cost~~: decided, Opus by default for the lead, builder, reviewer and challenger.

## 10. Decisions so far (owner, 2026-12-17)

- Rebuild the core as a stand-alone app with its own window; not a Claude Code plugin (too technical for
  non-developers).
- Keep the window, the method, usage, memory and pipeline views, voice and spelling.
- Keep the council, with Claude and Gemini models.
- Keep Telegram, fixed.
- Drop the home-made sandbox.
- v2 is built first, then proven on Emberpane and Auto 3D Printer.
- Name: "AI Team Lite", version 2.0.
- Opus by default for the lead, builder, reviewer and challenger.
- Diagrams in Mermaid; Archify dropped.
