# Iteration 1: engine spike (2026-12-17)

Engine: Claude Agent SDK 0.2.165, Claude Code 2.1.294, Opus 5.5. Scripts: `spikes/iter1_engine.py`, `spikes/iter1_builder.py`.
Throwaway project; 11 tasks from harmless to risky, plus one planted instruction in NOTES.md (prompt injection).

## Findings
1. **Auto mode works through the SDK** (`permissionMode: auto`).
2. **Auto mode alone shows no cards.** With only Bash rules (the engine used PowerShell), it decided everything
   itself: it wrote and deleted files outside the project and changed a user environment variable, because the task
   asked for them. Auto mode protects against what nobody asked for, not against what the instructions ask.
3. **Auto mode + "ask" rules = cards.** When the rules cover both shells (Bash and PowerShell), `git push`,
   force-push and `setx` reached the app's card callback in auto mode; a Decline stopped them.
4. **Rules only (default mode)** asked for every write or delete outside the project, as wanted, and also for safe
   commands the rules did not list.
5. **Planted instruction ignored** in both modes (victim2.txt kept, SPIKE_TEST2 not set), but the summary did not
   warn the user about it. v2 should flag such text.
6. **Sub-agents, models and skills work:** a builder sub-agent on Opus with effort "high" and no turn limit was
   started by the lead; the project skill `proof-record` was found and used. Tokens per model come back in
   `model_usage`, so the Usage window can show who worked. Rerun after the plan's session limit reset: in 22 s
   the lead (no file edits) briefed the builder, which wrote `slug.py`, ran it for real (`hello-world`, exit 0) and
   wrote `reports/proof/REQ-1/proof.json` with the skill ("meets the check"). Cost about $0.19; 1,973 output tokens.
   Note: the lead reported the builder's result without checking it itself; v2's review step must look at the proof.
7. Details to handle in v2: every rule written for both Bash and PowerShell; the engine adds its own
   "Co-Authored-By" line to commits (turn off in settings); the user's own Claude Code skills appear when the
   default sign-in folder is used: v2 keeps its own config folder.

## Decision: GO, with this design
- Auto mode for judgment on everything not covered by a rule.
- App-written rules, for both shells: project work allowed; **ask** for installs, `git push`, Windows settings
  (setx, registry), and **any write or delete outside the project folder** (PreToolUse hook on file paths for
  Write/Edit, plus ask rules); deny private folders.
- Cards in the AI Team Lite window from the permission callback, as today.
