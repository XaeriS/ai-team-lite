# Quality of this version

> Made by AI Team Lite on 2026-12-23 18:36 after iteration 51 (901fdf9).

**1 problem to fix before this version is saved.**

| Check | Result | In short |
|---|---|---|
| Every requirement proven for real | To look at | 2 of 26 built requirements proven for real; tested only: REQ-1, REQ-2, REQ-3, REQ-4, REQ-5, REQ-6, REQ-7, REQ-8. |
| Tests | OK | 48 tests passing, 0 failing; last full run passed. |
| Code check | OK | 227 Python files checked: no issues; 10 long files. |
| Packages the app uses | To fix | 1 package with known security problems; 9 of 9 packages have a fixed version. |
| No secrets in the files | OK | No keys or passwords found in 529 files. |
| Review findings | OK | 0 open, 28 fixed, 3 accepted by you. |
| Documents up to date | OK | STATUS.md (and the README, once the app runs) follow the latest work. |

## Every requirement proven for real

- REQ-1 is only tested, not proven for real (no real run was recorded): (existing) Setup. When the user starts the app the first time, then Fred asks them to connect to Claude (subscription sign-in or API key) and walks through name, projects folder, GitHub and approvals. When no key or sign-in is present, then no project can be created. The API key is stored in Windows Credential Manager, never in a file and never shown to the AI.
- REQ-2 is only tested, not proven for real (no real run was recorded): (existing) Problem first. When a new project starts, then Fred fills a Problem card (who, how often, cost today, how it is done now, success) and runs the challenge checklist before any requirement, with a "Why I ask" line per question, and saves reports/QUESTIONS.md.
- REQ-3 is only tested, not proven for real (no real run was recorded): (existing) Requirements and devil's advocate. When requirements are written, then REQUIREMENTS.md holds "When ..., then ..." checks, and an independent challenger raises objections shown as cards (Keep current behaviour / Accept Fred's recommendation / Do something else); the user's reason is kept.
- REQ-4 is only tested, not proven for real (no real run was recorded): (existing) Prior-art check. When the option is on, then the Scout searches the web and a card lists existing tools with links (reports/PRIORART.md).
- REQ-5 is only tested, not proven for real (no real run was recorded): (existing) Architecture with Mat. When requirements are agreed, then Mat asks about data, storage, security and hosting, and writes ARCHITECTURE.md; no plan is proposed before the user approves it.
- REQ-6 is only tested, not proven for real (no real run was recorded): (existing) Plan by iterations. When the architecture is approved, then Fred proposes iterations with objections and answers; nothing is built until the user presses the approval button. Changes after approval go through a change-request card.
- REQ-7 is only tested, not proven for real (no real run was recorded): (existing) Build loop. When an iteration runs, then tests are written first and must fail, the Developer builds one task at a time, the Tester records every test, the Reviewer checks, and the iteration is saved to Git only when the whole test suite passes.
- REQ-8 is only tested, not proven for real (no real run was recorded): (existing) Traceability and quality scorecard. When a version is prepared, then each requirement is shown as proven or not proven by a test, and a plain-words scorecard (tests, code check, packages with osv.dev, leftover secrets, open findings, documents) is shown and saved as reports/QUALITY.md. Fixed versions of packages and security findings are tracked until fixed or accepted with a reason.
- REQ-9 is only tested, not proven for real (no real run was recorded): (existing) Approvals only for what is risky. When a plan is approved (default mode), then the team works without asking inside the project folder, Windows temp and the app's folder; installing software, Windows changes, files elsewhere, programs from elsewhere, private files and GitHub still ask. Mode "Always" asks for everything. Text inside a file never triggers a false alarm.
- REQ-10 is only tested, not proven for real (no real run was recorded): (existing) Approve from the phone. When Telegram is connected, then approval cards arrive with Approve/Decline buttons and stuck/limit alerts; only the owner's chat is accepted and high-risk actions stay at the PC unless allowed.
- REQ-11 is only tested, not proven for real (no real run was recorded): (existing) Work keeps moving. When nothing moves for 3 minutes Fred says what runs; after 5 minutes the app wakes Fred, then restarts the step, then asks the user; never while a question waits. When the plan limit is reached, work resumes after reset. An expired sign-in shows one card with "Sign in again".
- REQ-12 is only tested, not proven for real (no real run was recorded): (existing) Pipeline and Team panel. When several projects exist, then the Pipeline shows progress and projects can run in turn; the Team panel shows who works, waits or is idle.
- REQ-13 is only tested, not proven for real (no real run was recorded): (existing) Talking and typing. When the user clicks the microphone, then speech becomes text on the PC; if it cannot hear, it says why and offers "Test microphone". Screenshots and files can be pasted or dropped; misspelt words get a red wavy line with corrections on right-click; chat text can be copied.
- REQ-14 is only tested, not proven for real (no real run was recorded): (existing) Usage and cost. When the user clicks the usage meter, then they see cost per iteration, day, week, month, agent and phase, time per phase, and remaining Claude plan.
- REQ-15 is only tested, not proven for real (no real run was recorded): (existing) Checkpoints. When an iteration is finished, then "What changed" shows requirement and files in plain words and "Go back to this point" restores it with an undo; nothing is deleted.
- REQ-16 is only tested, not proven for real (no real run was recorded): (existing) Existing folder. When the user picks "Continue an existing folder", then Fred reads it read-only, rebuilds the missing documents and asks to confirm them. An oddly named folder never empties the project list.
- REQ-17 is only tested, not proven for real (no real run was recorded): (existing) Diagrams. When the plan is approved, then a card asks whether to draw the overview diagram (Archify), shown in a Diagrams tab.
- REQ-18 is only tested, not proven for real (no real run was recorded): (existing) Council. When a big decision comes up and brains (Gemini free tier, Ollama) are added, then the brains answer, review each other anonymously and Fred decides.
- REQ-19 is only tested, not proven for real (no real run was recorded): (existing) Delivery. When a project is finished, then Fred can package a Windows installer (Start menu, icon, optional desktop shortcut, uninstaller, no admin rights), add GitHub tests and publish a release, each GitHub step with the user's approval. A whole-project clean-up runs after every code change, just before the push.
- REQ-20 is only tested, not proven for real (no real run was recorded): (existing) Layout and speed. When the window is half or a quarter of the screen (down to 480 x 400), then everything stays usable; a long chat opens on its latest messages with "Show earlier messages".
- REQ-21 is only tested, not proven for real (no real run was recorded): (existing) Share and update. The owner can publish AI Team Lite's source to a GitHub repo and the app checks for a newer version; the installer is built by GitHub's Release workflow on each push to main.
- REQ-22 is only tested, not proven for real (no real run was recorded): Sandbox for the team's commands (L47, planned 1.6.3, investigate first). When the team runs a command, then a bad package or a tricked agent cannot reach the rest of the PC, with no setup effort for the user beyond a one-time permission. Step 1: a written comparison (restricted token + job object, AppContainer, Windows Sandbox, WSL, separate Windows user) with what each protects and which Windows editions it works on, and a recommendation. Step 2, only after the owner says "go": build it behind a setting and show a clear line on the approval card when a command runs outside the protection. When the Windows edition is Home, then Windows Sandbox is not offered.
- REQ-28 is only tested, not proven for real (no real run was recorded): Taskbar icon colour (CR-1, change request). When any project waits for me (a question or an approval card), then the AI Team Lite icon on the taskbar (and next to the clock when the tray is on) is orange. When no project waits and at least one is working, then it is green. When nothing waits and nothing works, then it is grey. When both apply, orange wins. When I answer the last waiting card, then the icon leaves orange within a few seconds. When the window is hidden or minimised, then the colour still updates. When the colour cannot be shown, then the normal icon stays and nothing else breaks. The tooltip also says in words what the colour means.
- REQ-29 is only tested, not proven for real (no real run was recorded): One message draft per project (CR-2, change request). When I type in the message box and click another project in the list, then the box shows that project's own unsent text (empty if none) and my text stays with the first project. When I return, then my text and the files and screenshots I attached are there again. When I send, then only that project's draft is cleared. Open question: should drafts survive closing the app?

## Code check

- app/packaging.py has 554 lines (easier to maintain when split, below 500)
- app/projects.py has 661 lines (easier to maintain when split, below 500)
- app/prompts.py has 508 lines (easier to maintain when split, below 500)
- app/server.py has 503 lines (easier to maintain when split, below 500)
- app/telegram.py has 508 lines (easier to maintain when split, below 500)
- app/winhelpers.py has 519 lines (easier to maintain when split, below 500)
- tests/demo_server.py has 505 lines (easier to maintain when split, below 500)
- tests/test_ideas_review.py has 915 lines (easier to maintain when split, below 500)
- tests/test_installer_button.py has 580 lines (easier to maintain when split, below 500)
- tests/test_v100.py has 1579 lines (easier to maintain when split, below 500)

## Packages the app uses

- pillow 13.0.0: 1 known security problem (GHSA-rr9w-vmjp-9cg9): update to a fixed version

## Review findings

- F-3 accepted by you: H-3: sandbox fails open (engine and its shell run unboxed when Git Bash won't start in AppContainer) (reason: User accepted for 1.6.3: engine shell stays unboxed (Git Bash does not start in the box); visible "Not protected" warning. Real fix needs a separate investigation.)
- F-4 accepted by you: H-4: Read/Glob/Grep/WebFetch always allowed; secrets file, sign-in folder and API key reachable; screenshot_url takes file:/// and --flags (reason: User accepted for 1.6.3: Read/Glob/Grep/WebFetch/screenshots guarded; shell route and API key in engine environment remain, depend on boxing the shell (F-3).)
- F-8 accepted by you: M-3: shell policy is a word list, easy to get around (reason: User accepted for 1.6.3: shell rules are a guide, the box is the real wall (see F-3).)
