# What changed

Each version is on the [Releases page](https://github.com/XaeriS/ai-team-lite/releases) with its installer.

## 2.0.2 (2026-12-27)
- **Improvement ideas once, at the end.** Fred proposes his improvement ideas only after the last iteration of the plan
  (normally the clean-up), not after every iteration. The build is no longer interrupted, and no plan usage goes to
  ideas in the middle of the plan.

## 2.0.1 (2026-12-23)
- **Safer approvals and Backup.** Open approval cards, the GitHub address used by Backup and Publish, and each project's
  id are kept in the app's own data folder, so a project cannot change them. Backup and Publish only send your GitHub
  key to github.com.
- **Phone linking.** The link code must be the whole message, and linking stops after 5 wrong codes.
- **Act on it waits for Fred.** An idea counts as acted only once Fred really starts on it; until then it shows a
  waiting note and you can send it again. Review waits while Fred has a question open in the Ideas chat.
- **Ideas review and Act on it.** The "Requested features" page is now "Ideas": each idea is for AI Team Lite, one of
  your projects or a new app. **Review** sends one idea to Fred in his own Ideas chat: he checks it (does something you
  have already do it? who maintains it? is there a simpler way?) and recommends do it, a simpler way or drop it. He
  cannot build, read files or use the web there. **Act on it** starts a new project with the Problem card filled in, or
  opens a change request on the idea's project that you approve on the usual card. Ideas from feedback or GitHub are
  reviewed first. If an idea's project was deleted, you link it to another project or make it a new app.
- **Send to Ideas.** Fred's ideas after an iteration, and ideas parked until the hardest part is proven, can be kept on
  the Ideas page. An idea you dropped there is not proposed again for that project.

## 2.0.0 (2026-12-20)
- **Takes over from 1.x.** Install it in the same folder: your projects, settings, sign-in and saved keys stay. At its first
  start 2.0 puts a copy of the 1.x settings in "1.x-backup" in its settings folder.
- **Better after a first real job.** Your notes on cards reach the team whole (up to 4,000 characters). The council sees all
  results, by name and with what was measured. Another long round on the hardest part waits until you have seen the last one.
  Usage is no longer counted again after a restart. Finished work is not planned twice. Programs the team started end when
  you close the app.
- **Backup also works when an old step holds a file too big for GitHub.** Today's state is saved, and the app says that the
  earlier steps are not. For a public repository the button says that everyone can read it.
- **Projects with a long history start again.** They stopped with "The Claude engine is missing", because the team's
  instructions had become longer than Windows accepts on a command line. They now go through a file.
- **Less memory when nothing runs.** The Claude engine of a project (about 470 MB) is closed after 10 minutes without work,
  unless something it started still runs. Your next message continues the same conversation.
- **The installer closes what still runs from its folder.** It could not see those programs before.
- **New engine and team.** Claude's own auto mode and the app's rules decide what runs alone. Installs, Windows
  settings, GitHub and files outside the project ask on a card. Opus is the default for Fred, Mat, the Developer, the
  Reviewer and the challenger. Fred manages and checks; he cannot change the project's code.
- **Approval cards survive a restart.** A card open when the app closes can be answered for a day; a yes runs exactly
  that action, once.
- **Usage shows who really used the tokens.** A turn's tokens were all counted as Fred's; each role now gets its share.
- **The hardest part comes first.** Before any plan, the team tries the riskiest part on real data and shows you the
  result. You decide: go, change the goal, or stop. New ideas are parked until then.
- **Done means proven for real.** Each requirement needs a real run you can open, made on the finished code. Passing tests
  alone show as "tested only". You can answer "not good enough", and the team hears it.
- **One status everywhere.** The sidebar, the header and the Team tab always say the same thing, long steps show what runs
  and for how long, and the window works at half and quarter screen. The pipeline shows how many requirements are proven.
- **Fred delegates.** The app tells you, and Fred, when Fred wrote more than 30% of an iteration himself.
- **Diagrams with Mermaid.** They are drawn inside the app, offline; nothing extra to install. Archify is gone.
- **Your projects no longer depend on the app's folder.** They use their own Python, so moving or reinstalling the app
  does not break them. The app checks every project when it starts and every 30 minutes; a Repair button fixes a broken one.
- **Backup check.** The app says when work is not on GitHub yet and can save it to a separate branch, leaving out keys.
- **A real council.** Claude models in three roles, and Gemini if you have a key, answer on their own and review each
  other without names. Fred or Mat decides, and it is saved with the project. It is asked by itself for the architecture, the
  hardest part, results with pictures (it votes "good enough" or not) and a problem that keeps failing. The card shows the cost
  before and after; you set the limit. Gemini sees your pictures only if you allow it.
- **Telegram loses nothing.** Messages for your phone are kept on disk and sent until they get through, with at most 30 seconds
  between tries. After a restart an open approval is sent again, and the old message says it moved. Closing the app no longer
  shows "Answered at the PC". You are told when work is finished and waits for you; good news changes the old message instead
  of ringing. Settings shows what is waiting and why.
- **A safer installer.** It refuses a folder that already holds another program or project, says so when Windows does not let
  you write in a folder, and never reports success when files are missing. Its messages name the version they are about.
  Ollama is no longer ticked by default. The preview takes the speech model from 1.x instead of downloading it again.
- **The preview never publishes itself** to GitHub, so nobody updates to an unfinished version.
- **Removed:** the home-made sandbox and its setting, and the text-pattern command checks.

## 1.6.7 (2026-12-07)
- **Less memory in the tray.** With "keep running in the tray" on, closing the window now frees it; "Open" in the tray
  (or starting the app again) rebuilds it with your project, chat and draft. On the test PC about 458 MB open came
  down to 144 MB.
- **Long chats stay light.** While you work, the page keeps at most 300 messages. Older ones come back with "Show
  earlier messages"; the saved chat is never cut. Cards waiting for you stay, and nothing is removed while you scroll up.
- **Two small security fixes.** A silent connection to the "show window" port is dropped after 2 seconds, and the
  installer folder can no longer be the Start Menu or Startup folder.

## 1.6.6 (2026-12-06)
- **Lower token use, so more of your plan goes to output.** Each run now records its real figures from Claude's
  final result (output, cache reads, helpers and thinking, only the increase since the last run). The Usage window
  shows a Cache reads column and the Output share; older records show '-'. New setting Settings > General 'Compact
  the conversation earlier' (on by default, after 200,000 tokens; takes effect the next time a project's team
  starts). The Developer and Tester no longer re-read the whole requirements, architecture and plan files first:
  Fred quotes what applies in each brief.
- **Limits per worker.** The Reviewer, Challenger, Scout and Diagrammer think less (low effort). Every worker has a
  turn limit (60 for the Developer and Tester, 30 for the others) and shows a plain message when it hits it. The
  Developer and Tester have explicit tool lists and start no helpers of their own. If a worker cannot do something
  it used to do, tell us.

## 1.6.5 (2026-12-05)
- **Usage window in two tabs.** The Overview tab shows your plan limits, three graphs (last 60 minutes, last 24
  hours, all records by week), and totals with Today / 7 days / 30 days / 1 year / All time, starting on All time.
  Breakdowns by agent, project and phase stay closed until you open them, with the biggest token users first:
  tokens, estimated cost, time running and time waiting on you. The By project tab lets you pick a project from a
  list and shows the same layout for that project. The This project / All projects switch is gone. Time running
  no longer counts a helper's time twice.
- **Generate the installer button** next to Pause. It works only when every iteration is done and the project is
  pushed to Git; otherwise it is greyed out and the tooltip says what is missing. It builds the installer on this
  PC and puts the setup file in the folder chosen in Settings > General > Folder for installers (default:
  Downloads). It never overwrites a file: a second one gets ' (2)'. It installs PyInstaller into the project's own
  .venv after you say yes. Inno Setup must already be installed.

## 1.6.4 (2026-12-01)
- **Fixed: every shell command of the team failed when file protection was on.** The check looked for Git Bash
  only in the Git that comes with the app, which has none, so it tested PowerShell and put Claude's engine in the
  protected box; the engine then used the Git Bash installed on the PC, which cannot start in the box, and no
  command (not even creating a .venv) worked. Now the check tests every shell the engine could use, inside the
  engine's own box. If one of them fails, or none can be checked, the engine starts outside the box and the
  approval cards and the Team tab say so. Test runs and "Launch the project" stay protected. If you unticked
  "Protect my files" in Settings as a workaround, you can tick it again.

## 1.6.3 (2026-11-22)
- **File protection for the team's work.** The project's tests and "Launch the project" now run in a protected
  Windows box: they can change files only in the project folder and cannot read your other files (keys,
  documents); the internet stays open. It is on by default and can be switched off in Settings > General. If the
  box cannot be used, the work still goes on, and the approval card says in one line that it runs outside the
  protection. Claude's engine is started in the box too when the shell it uses works there; on PCs with Git Bash
  it does not yet, so the team's own commands still run outside the box and their cards say so. The engine has a
  box of its own: only it may use the Claude sign-in folder, test runs and the launched app never can. The rights
  given to a project folder are taken back from every file in it when the app closes, when the project is deleted,
  and at the next start after a crash. Note: the bundled Python and Git folders (and the Python in use) keep a
  permanent read-and-run right for all Windows app containers ("ALL APPLICATION PACKAGES"); the uninstaller
  deletes those bundled folders and the right with them.
- **Taskbar colours across all projects.** A dot on the AI Team Lite taskbar icon (and tray icon) shows orange when a
  project waits for you, green while the team works, grey when nothing runs; the tooltip says it in words. The
  button flashes while something waits and you are elsewhere (Settings > General, "Flash the taskbar until I answer").
- **Improvement ideas after each iteration.** After an iteration is saved, Fred shows up to 3 ideas in a table
  (the idea, why it helps, effort). You answer Yes or No on each row, with an optional reason. Answers are kept
  after a restart and listed in reports/IDEAS.md; ideas you already decided are not suggested again.
- **One unsent message per project.** What you type in the message box (and the files or screenshots you attach)
  stays with its project: switch to another project and its own box appears; come back and your text is there
  again, even after closing the app. Sending clears only that project's box.

## 1.6.2 (2026-11-21)
- **Far fewer approval requests.** The team now works on your project without asking: anything inside the
  project folder, your Windows temp folder and AI Team Lite's own folder, and reading files. It still asks before
  anything risky for your PC: installing software or a new package, changing Windows settings, changing files
  elsewhere, running a program from elsewhere, reading private files (keys, passwords) and publishing to GitHub.
  No more false alarms from text inside a file (such as a test mentioning C:\Windows), recording a review
  finding never asks, and deleting inside the project is no longer shown as high risk.
- **Opening a project is fast again**, even with a very long chat: the latest messages show at once and
  "Show earlier messages" brings back the rest.
- **The right status after the last iteration:** "New version check" while the team is still checking the version,
  "Ready for your review" once it waits for you.
- **Fresh test results:** when an iteration passes and is saved, its results replace the older ones (one line per
  test); older logs and screenshots are removed (they stay in the project's saved checkpoints).
- **Spelling like Word:** a red wavy line under misspelt words; right-click one for corrections. The list under the
  message box is gone.
- **Big files no longer stop the work:** a very large message from Claude (a saved web page read in one go) used to
  end with an error; the limit is much higher and the work restarts by itself if it is reached.
- **Devil's advocate cards are clearer:** each point shows the current behaviour, the objection and Fred's
  recommendation, with three buttons: Keep current behaviour, Accept Fred's recommendation, Do something else.
- **Plan first, then the diagram:** after the architecture, Fred goes straight to the plan; once it is approved a
  card asks whether to draw the overview diagram now.
- **Clean-up last:** the whole-project clean-up now comes after every code change of a version (security fixes
  included), just before the push to GitHub; Fred no longer pushes halfway.
- **A real installer for the apps you build:** Fred can package a finished project as a Windows setup program
  (Start-menu entry, the app's icon, a "Create a desktop shortcut" box, an uninstaller, no administrator rights),
  add automatic tests on GitHub, and publish the installer as a GitHub release.

## 1.6.1 (2026-11-16)
- **Fixed: all projects disappeared** (with the setup guide, the Browse button and the token counts) after a folder
  whose name has capital letters or spaces (for example "VLC-Multiplayer") was added from inside the projects
  folder. That one folder stopped the whole list from loading. Such folders now work like any other project, and
  the app repairs the record by itself when it starts. Your files were never touched.
- One odd folder or damaged record can no longer empty the list: it is skipped and noted in the log.
- If the projects ever cannot be loaded, the window now says so and tries again, instead of staying empty.

## 1.6.0 (2026-11-16)
- **A quality check before each version, in plain words.** Before a new version is saved, Fred shows a short
  scorecard: is every requirement proven by a test, do the tests pass, does the code check find mistakes, do the
  packages the app uses have a fixed version and any known security problem, is a key or password written in the
  files, which review findings are still open (and which ones you accepted, with your reason), and are the
  documents up to date. Each line says OK, To look at or To fix; Fred fixes what must be fixed and checks again.
  The scorecard is in the chat, at the top of the Tests tab, and saved in the project as reports/QUALITY.md (handy
  for IT). When Fred asks to save the project to GitHub while points are still to fix, the approval card (and
  the phone message) says which ones; you still decide.
- The check for known security problems asks osv.dev (Google's free list) about the package names and versions
  only; switch it off in Settings > General if you prefer.

## 1.5.1 (2026-11-15)
- Housekeeping from the independent review: AI Team Lite's three biggest code files were split into smaller ones, each
  with one job. Nothing changes in how the app looks or behaves; it makes future fixes safer and faster.

## 1.5.0 (2026-11-14)
- **See what each iteration changed, in plain words.** Every finished iteration has a "What changed" button (in the
  Plan tab and on its card in the chat): the requirements it serves, then the files grouped as the app itself, tests,
  documents and settings, each marked new, changed or removed, with the changed lines on request.
- **Go back to an earlier iteration in one click.** "Go back to this point" puts the project's files back exactly as
  they were at the end of that iteration; the later iterations become "planned" again and Fred waits for you to say
  what to change. Nothing is deleted: work in progress is kept in a safety copy, everything stays in the project
  history, and "Undo" brings it all back.

## 1.4.0 (2026-11-13)
- **Works on half or a quarter of your screen.** The window can now be made much smaller (down to 480 x 400). In a
  narrow window the project list and menu slide in from the ☰ button, the side panel (Team, Plan, Tests...) slides in
  from its arrow, and the message box always stays in view. This also fixes the half-screen layout, where the side
  panel dropped under the project list.
- **Spelling help in the message box.** Possible typos are listed under what you type; click one (or right-click the
  word) to pick a correction or add the word to your dictionary. Choose the languages in Settings > General (English,
  French, Portuguese, Spanish, German, Italian, Dutch). Names, file names, links and code are left alone, and
  nothing leaves your PC.

## 1.3.7 (2026-11-12)
Improvements from an independent review of the app:
- **The project map lists your project, not library files.** Old Python environments under any name are skipped, so
  the team finds the right file faster and uses fewer tokens.
- **Documents follow the code.** An iteration is only saved once STATUS.md was updated (and a README exists as soon
  as the app can be started).
- **Review findings are tracked until closed.** Each finding stays in reports/FINDINGS.md until it is fixed, or you
  accept it with a reason; an accepted finding is not reported again.
- **Tidy-up before a version.** Fred lists leftovers (old Python environments, caches, backup copies) with their size
  and removes them only if you agree.
- Tests are named after the feature they prove, source files are kept small, and the usage window says when the
  model prices were last checked (with a warning when that is long ago).

## 1.3.6 (2026-11-11)
- **An expired Claude sign-in is explained, not repeated as red errors.** One card says "Your Claude sign-in has
  expired" with a **Sign in again** button; the team stops trying meanwhile, messages you send are kept for Fred, and
  the work continues by itself once you are signed in. A phone alert is sent if you use phone approvals.
- **When Windows closes Claude's engine** (a restart or an update), a plain note says so and the work continues on
  a fresh connection, instead of an error with a long number.

## 1.3.5 (2026-11-10)
- **Projects started in AI Team (or moved to another folder) work again.** Fred could answer every message with
  "No conversation found with session ID ...". He now notices that his earlier chat is not available, catches up
  from the project documents and carries on.

## 1.3.4 (2026-11-10)
- **The version is shown next to the app name** (top left), and in the window title, so you can see which version
  you have at a glance, also in the taskbar.

## 1.3.3 (2026-11-06)
- **No more "Access is denied" on project.json stopping the work.** Parts of the app that save a project's status at
  the same moment now take turns, a brief refusal by Windows (or an antivirus glancing at the file) is retried, and
  if a save still fails the team carries on instead of stopping. No change to a project is lost when two saves cross.

## 1.3.2 (2026-10-28)
- **No more windows flashing on your screen while the team works.** Claude's engine now runs with a hidden console,
  so the commands it runs (tests, Git, installs) no longer pop up black boxes, and test runs happen on a separate,
  invisible Windows desktop, so the prototype's own windows opened by tests stay out of your way. "Launch the
  project" and the screenshots Fred shows you still appear on your screen as before.
- No more red engine code (such as "[ede_diagnostic] ...") after you pause, stop or restart a project.

## 1.3.1 (2026-10-25)
- **Work restarts by itself after the plan limit, for real.** After a long wait, the work could stay stuck behind a
  step that never got going, and waking Fred up did not help. Continuing after the limit, "Restart this step" and
  waking Fred up now start cleanly on a fresh connection, in the same conversation. The limit is also registered at
  once, so no second "limit reached" card appears.

## 1.3.0 (2026-10-25)
- **Work keeps moving by itself.** After 5 minutes without any activity, AI Team Lite wakes Fred up and tells him
  which worker stopped; 5 minutes later it restarts the step. If that does not help, you choose. It never does this
  while someone waits for your answer.
- **A team graph you can trust.** Every worker (Diagrammer, Scout, Challenger) sits with the workers and has its own
  line to Fred; no more "no activity" on Fred while his worker is busy or waits for you.
- **Copy and paste in the chat.** Select any text, use the Copy button under a message, or right-click (Copy, and
  Paste in the message box).
- Code review and clean-up, with every test run again.

## 1.2.2 (2026-10-19)
- **No more hidden cards after a restart.** In long projects, an approval or question could fail to appear in the
  chat after the app had been restarted, so the work waited without you knowing. Every card now shows.

## 1.2.1 (2026-10-18)
- **Automatic restart after a plan limit works again.** When your Claude plan's 5-hour or weekly limit is reached,
  the work continues by itself once the limit resets. If the reset time isn't known, the app checks your plan every
  15 minutes and carries on as soon as there is room. The weekly limit is named correctly.

## 1.2.0 (2026-10-18)
- **Private screenshots:** a screenshot of a desktop app now shows only that app's window, never your other screens.
- **Faster and cheaper projects:** a project map so the team finds the right file first, short test results for
  the AI, only the related tests while building (the full suite still runs before saving), lessons learned carried
  across projects, and instructions arranged so Claude can reuse them.

## 1.1.1 (2026-10-17)
- Removed the orange "no tokens used for N minutes" warning, which fired during long but normal work such as test
  runs. The watchdog from 1.0.0 still tells you when something is really stuck.

## 1.1.0 (2026-10-15)
- **Approve from your phone:** with Telegram, approval cards reach your phone and you can answer them there, plus
  alerts when work is stuck or hits your plan's limit. Setup asks before installing anything.

## 1.0.1 (2026-10-14)
- Clean-up: unused code and repetition removed. No change in what the app does.

## 1.0.0 (2026-10-14)
- Never stuck silently: a watchdog checks quiet work and tells you what is happening, with a button to wake the team.
- Usage in plain words: cost per project and per finished iteration, by agent and by phase, time spent per phase,
  and how much of your Claude plan is left.
- "Why Fred asked this" under each challenge question, and a summary of the questions that changed your project.
- Paste or drop screenshots into the message box; a microphone test in Settings.

## 0.9.0 (2026-10-14)
- First version: the simple version of AI Team for people who don't write code.
