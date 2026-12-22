# Iteration 9: a first real job (Emberpane's "Expand photo"), and the switch from 1.x

The installed 2.0 preview worked on Emberpane on its own branch, with three photos. Every decision was the owner's.

## Result
- The hard part came first: three rounds on the three photos in three shapes (9 pictures). The owner accepted round 3.
- Counted by hand on round 3: 5 good, 1 fair, 3 weak (the beach widened, the beach as a square, the boardwalk widened).
  Original pixels changed: 0 in all 9. Time per picture: 2.5 to 9 minutes.
- 2.0 then planned and built the method into the app. The owner paused it near the end of that step; the last checks were
  made without the AI team (see Emberpane's STATUS.md).
- After two Claude usage limits the work went on by itself. 9 cards were asked in total.
- Real usage up to the start of the building step: about $45 at API prices. 2.0 itself showed far more: see 1 below.

## Found, and fixed in 2.0
1. Usage was counted again after each restart of the engine.
2. The owner's notes on cards were cut at 500 characters. Now 4,000, and a longer text is refused, not cut.
3. The council saw 4 of the 9 pictures, without names, and voted "not good enough". Now up to 14, named, with the measurements,
   and it is told what it did not see.
4. A third round started without showing the second. Now, after two hours on the hard part, more building waits for the owner.
5. Finished work was planned a second time.
6. Programs the team had started (a 2 GB test run) went on after the app was closed. They now end with the engine, also when
   the app crashes.

## Still open
- Cost: long picture runs were followed in many small steps, all on the most expensive model. Waiting in one step and cheaper
  models for simple steps would save most of it. The two-hour stop does not show what the work cost so far.
- The council's two "not good enough" votes were partly caused by the missing pictures, so they say little about its quality.

## The switch from 1.x (V2-13)
2.0 now has 1.x's name, settings folder, sign-in and saved keys, so it is installed over 1.x in the same folder. No import is needed.
At its first start it copies the 1.x settings to `1.x-backup` in the settings folder (never the sign-in or keys).

| Check | Result |
|---|---|
| Installed over a stand-in for a 1.x folder (test name) | Program parts replaced, old Node.js and Archify gone, settings and other files kept |
| Uninstall of that copy | Its shortcut and registry entries gone, the owner's own file kept |
| The packaged 2.0 with a copy of the owner's 1.x settings | Reads all 14 projects and the settings; opens its window; the backup copy is made |
| Full suite | 881 passed, 8 skipped, 0 failed |

The owner installed it over the real 1.x on 2026-12-20. That showed four more faults, all fixed:
1. Projects with a long history stopped with "The Claude engine is missing": the instructions were longer than a Windows
   command line allows. They now go through a file (`tests/test_v2_long_instructions.py`, with the real engine).
2. The backup failed when an earlier step held a file over 100 MB. Today's state is now saved without the earlier steps.
3. The backup window said "Nothing is published" for a public repository. It now says that everyone can read it.
4. The installer could not close 64-bit programs running from its folder.

Not done: these four fixes were not tried in the owner's installed copy yet.
