# Iteration 3: the hard part first, and done means proven (2026-12-19)

## What changed
- **Hard part first (V2-3).** Before the architecture and the plan, Fred names the riskiest capability on a card. The team
  builds a small experiment in `experiments/`, runs it on real data, and shows the result: go, change the goal, or stop.
  If it does not fully work, the card must list other ways with their cost and privacy. The app refuses a plan until then.
- **Real proof (V2-4).** A requirement is "proven for real" only with a record in `reports/proof/`: what was run, the files
  that came out, the log, the verdict. The app checks that the files exist, are newer than the program's last change and
  were opened by an agent. Tests alone show "tested only". `commit_iteration` refuses unproven requirements unless the
  owner agrees on a card. In the Requirements tab the owner opens the files and answers Good enough / Not good enough.
- **Scope guard (V2-5).** While the hard part is open, new ideas and change requests are parked, not planned.
- **Scorecard** counts only real proof.

Code: `app/proof.py`, `app/tools_proof.py`; gates in `tools_planning.py` and `tools_building.py`. Settings `hard_part_first`
and `real_proof` are on and are not shown in the Settings window.

## Proof: a real project, built end to end (`spikes/iter3_e2e.py`)
"Photo palette": save a photo with its 5 main colours, named, below it. Real Claude, two pictures that come with Windows.
Fred was not told about the hard part or the proofs. The script answered every card with yes or go, so refusals and "change
the goal" are covered by tests only.

| Check | Run 3 (final rules) |
|---|---|
| Order | Hard part named, tried, shown; then plan, tests, build, review, real proof, commit |
| Requirements | 2 of 2 "proven for real", with records and pictures |
| Proof newer than the code | Yes: code 01:05:07, proofs 01:05:38 and 01:05:40 |
| App's own test run | 28 passed |
| Cards | 0 approvals; 3 decisions (hard part, its result, the plan) |
| Time and cost | 15.8 minutes, about $3.37 at API prices |
| Lead's share of output | 26 % (estimate; target under 30 %) |

## Found by the live runs, and fixed
1. Run 1 stalled after 4.4 minutes. Fred continued a finished worker with `SendMessage`; it ran in the background, where the
   app could not follow it. The tool is now off: a new worker gets the earlier report.
2. A worker's card showed the engine's receipt instead of its report. It shows the report now.
3. Run 2 finished, but its proof was older than the last code change. The real proof now comes last, and the app refuses a
   proof that is older than the program, or old results recorded again.
4. Only the first line of a requirement was read, so a change further down kept an old proof valid.

## Limits
- Whether a result is good is judged by the AI, then by the owner. The app checks the record, not the quality.
- A later iteration can change code that an earlier requirement uses. That proof stays valid; only the tests guard it.
- Proof files stay on this PC (they can hold the owner's own photos), so they are not in a GitHub backup.
- The hard-part card cannot be answered from the phone and does not survive a restart; Fred asks again.
- Projects from 1.6.x show "tested only" until they are proven.
- Fred names the hard part alone; Mat can hand it back when he reads `reports/HARD_PART.md`. The council (V2-7) comes in
  iteration 6.
