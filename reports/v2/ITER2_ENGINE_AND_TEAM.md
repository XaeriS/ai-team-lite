# Iteration 2: new engine and team (2026-12-18)

## What changed
- `app/rules.py`: allow / ask / deny rules for both shells, and a guard hook on file paths, the plan and the test tool.
  Auto mode judges the rest. Strict mode and the setup chat ask for every change.
- Opus for the lead, the builder, the reviewer and the challenger; no turn limit for them or the tester.
- The lead cannot change project code (hook); it checks each report before it accepts it (prompt).
- The sandbox, `shellcheck.py` and `command_explain.py` are removed.
- Approval cards survive an app restart.
- Usage is shared among the roles that did the work.

## Proof: a real project, built end to end (`spikes/iter2_e2e.py`)
A word counter with two requirements, real Claude, 6.3 minutes, about $1.44 at API prices.

| Check | Result |
|---|---|
| Built and committed | Yes: tests first, 13 tests pass, and the script gives the right counts on a real file |
| Who wrote the code | Developer and Tester; the lead wrote only STATUS.md |
| Approval cards | 1: `setx` (a Windows setting). Declined, and nothing was set |
| Worker models | Developer and Reviewer on Opus, Tester on Sonnet |
| Lead's share of output | 32 % (target: under 30 %), from the engine's transcripts |

## Proof: a card survives a restart (`spikes/iter2_restart.py`)
Real Claude asked to `git push` to a local test repository; the app was shut down with the card open and started again.
The card was still pending, nothing had been pushed, the yes was accepted, the push ran, and no second card appeared.

## Found on the way
- The app booked every token of a turn to the lead. The same fault is in 1.6.x, so the evaluation's "the lead does the
  coding" was wrong (V2_PLAN.md, section 1). The split now estimates each role's output from what it wrote; on the
  run above that was within 3 points of the real figures. Older records stay as they were.

## Not done here
- The note when the lead's share passes 30 % for an iteration (V2-2): with the window, iteration 4.
- Only approval cards survive a restart. Questions and plan cards do not; Fred asks them again when work resumes.
- Auto mode judges commands, so a pip started by its full path (`.venv\Scripts\pip install`) may run without a card.
