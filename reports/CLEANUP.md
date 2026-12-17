# Clean-up (no behaviour change)

Scope: files changed in iterations 44-47, then a light pass over app/ (pyflakes on all of app/: no unused imports, variables or names).

## Changed
- `app/ui/js/core.js`: stale comment "about 5 minutes" now says the step runs up to the time limit from Settings; the long `renderLongStep` line split in two (176 -> 177 lines).
- `app/engine_watchdog.py`: `long_step(slug)` was called twice in a row; now read once (no line change net: +1).
- `app/tools_building.py`: misaligned continuation lines of the `_marked(...)` calls fixed (0 net lines).

## Looked at, deliberately left
- `project_state` and `project_detail_state` (engine_pipeline.py): they answer two different questions (who owns the slot vs. what kind of work), and tests pin both; merging would change the API fields.
- `liveState` in core.js is the single place that merges them for the window; no duplicate found.
- The two label helpers in tools_building.py (`_limit_text` and the labels in `_marked`/commit) are one helper plus two call-site strings; nothing to merge.
- JSON-compare redraw: core.js (`lastListKey`) and side.js (`lastTeamJson`) compare different data; a shared helper would be longer than the two one-liners.
- `getattr(eng, "mark_tests_running", None)` in `_marked`: kept, test fakes may lack it.

Net: about +2 lines, 0 files removed, tests untouched.
