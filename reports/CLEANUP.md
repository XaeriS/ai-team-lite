# Clean-up before the version: analysis (no code changed)

Scope: what changed in `app/` and `tests/` since the last clean-up (commit dd72034, iteration 40), plus the
uncommitted work (F-19 to F-30: open cards, guarded project state, Act on it, phone linking, test file quoting).
Earlier clean-ups covered the rest.

How it was checked:
- pyflakes on `app/` and `tests/`: clean (no unused imports, variables or names).
- A scratch scan for names defined in `app/` and never used by other app code, the JS or `index.html`; every hit
  was then checked by hand with Grep (Python, JS, HTML and tests).
- A scan for repeated long lines across `app/*.py` and `app/ui/js/*.js`, and for functions of 60+ lines.
- Baseline: the full test suite passes (1030 passed, 8 skipped; reports/test-logs/20261223-162151-all.log).

Every item below keeps behaviour the same. "medium" risk = moves code between modules, so callers, tests and
monkeypatches must follow (named in the row).

| # | What | Where | Proposed change | Risk |
|---|------|-------|-----------------|------|
| 1 | features.py is 517 lines; Act on it is its own concern | app/features.py:38-57 (NOT_STARTED, SaveFailed, SendFailed), 304-383 (act, _project_exists, mark_started) | Move them to a new `app/features_act.py` (about 100 lines); features.py drops to about 420. The new module must call `features.load`, `features._save`, `features._check`, `features._put_back` and `features._LOCK` through the module (tests patch `features._save`: tests/test_ideas_review.py:436, tests/test_v51_act.py:252). Update routes_projects.py:141-166 and the 15+ test calls of `features.act` / `mark_started` / `SaveFailed` / `SendFailed`, or re-export them from features at the end of the file. | medium |
| 2 | `post_app` is 116 lines, mostly the Ideas routes; the owner-only check is copied 6 times | app/routes_projects.py:108-171 (ACT_*, _act_prepare, _act, _act_error), 198-283 (/api/features/*, /api/ideas/to-inbox); owner checks at 212, 221, 232, 246, 250, 260 | Move the Ideas routes and the Act on it helpers to `app/routes_ideas.py` (`post_ideas`, added to the group list at server.py:463). Replace the 6 checks with one table `{path: refusal text}` read once at the top. post_app keeps sharing and pipeline order (about 30 lines). tests/test_v51_act.py:236 patches `routes_projects._act_prepare`: point it at the new module. | medium |
| 3 | Same "find the idea by id" loop 6 times | app/features.py:264-265, 287-288, 317, 376, 394, 493-494 | One `_find(items, item_id)` returning the item or None; each caller keeps its own answer (ValueError, LookupError, or silent return in mark_started). | low |
| 4 | Read-and-decode of the ideas file written twice | app/features.py:105-112 (load) and 140-149 (_peek) | One `_decode(raw)` (BOM-safe JSON, None on damage) used by both; the different OSError handling stays in each caller. | low |
| 5 | The test-command guard is repeated 3 times and calls a private function of policy | app/iterations.py:134-135, app/iterations.py:288-289, app/tools_building.py:117-118 | Add `policy.test_command_ok(cmd, folder)` (is_test_command and no path outside the folder or the Python homes) and call it in the 3 places. One place to get this guard right. | low |
| 6 | Same 6-step prologue in the three GitHub senders | app/github.py:161-170 (push), 223-231 (back_up), 283-292 (publish) | `_prepare(folder, clone_url) -> (info, ident, auth)`: address(), check(), the noreply identity, `_auth`, `git init` when missing, `_check_origin`. Keep the address() check inside `_check_origin` as the last guard. | low |
| 7 | The open-card record is read 2-3 times for one card | app/engine.py:233-243 (answerable, as_saved), 250-253 (_respond_saved); app/session_approvals.py:127; app/server.py:162-165; app/telegram.py:374 | Let `answerable(ev, slug)` return the open_cards record (or None) instead of a bool, and let `as_saved` take that record. Callers stop calling `open_cards.get` again. Tests only check truthiness (tests/test_sec_v51.py:101,116; tests/test_v2_saved_cards.py:90). | low |
| 8 | projects.py is 745 lines | app/projects.py:315-366 (migrate_state, migrate_guarded), 462-622 (repair, broken, forget_broken, moved_to, reload_broken) | Move the one-time fixes and broken-project handling to `app/project_fixes.py` (about 215 lines); projects.py drops to about 530. Keep `_load_quietly` and `_move_off_special` in projects.py (list_projects uses them). Callers: main.py:277-281, routes_work.py, care.py; tests use projects.repair (7), broken (5), migrate_state (5), migrate_guarded (3), reload_broken (2), forget_broken (2), moved_to (1). | medium |
| 9 | The project-state folder is built 4 ways | app/projects.py:319 and 342 (`_state_file("x").parent`), 394 (same, on every save), app/open_cards.py:13-15 (`paths.data_dir() / "project-state"` + mkdir again) | One `paths.state_dir()` (made once) used by projects and open_cards, and a `_V51_MARKER` path for the ".migrated-v51" file used at 342 and 394. | low |
| 10 | Shell tool names written in 6 places; one copy is only read by a test | app/policy.py:16 (SHELL_TOOLS, only tests/test_cr10_gaps.py:197), app/rules.py:18 (SHELLS), app/engine_text.py:53 and 88, app/risk.py:48, app/telegram.py:117 | Keep one constant (`engine_const.SHELLS`, which engine_text and telegram already import) and use it everywhere; remove policy.SHELL_TOOLS and point the test at the new constant (same check: the guard covers Bash and PowerShell). | low |
| 11 | Dead: `CHAINING` regex, never used | app/policy.py:45-46 | Delete (TEST_META at policy.py:54 is the one in use). | low |
| 12 | Dead: `models.ROLES`, a copy of engine_const.ROLES | app/models.py:20 | Delete; only `const.ROLES` is read (session.py:102). | low |
| 13 | Dead: `WinTaskbar._need_hwnd`, no caller | app/taskbar_win.py:72-76 | Delete (set_overlay and flash check `hwnd()` themselves since CR-8). | low |
| 14 | Dead: two `STATUSES` tuples never read | app/iterations.py:13, app/upkeep.py:31 | Delete, or turn each into a one-line comment if it is kept as documentation. | low |
| 15 | telegram.py is 608 lines | app/telegram.py:75-182 (_short, _masked, _command_text, _what_is_done, card_message, answer_payload) | Move the "what a card looks like on the phone" part to `app/telegram_cards.py` (about 110 lines); telegram.py keeps the Bridge (about 500). Tests use telegram.card_message (6), answer_payload (5), _masked (1): re-export or update. | medium |
| 16 | Phone linking step is tangled after F-29 | app/telegram.py:528-557 (_message) | Extract the part under the lock into `_try_code(chat, said) -> (linked, tries_left)`; _message then only replies. Also drop the stray parentheses at 529. | low |
| 17 | The target of an idea is worked out twice in a row | app/features.py:415-424 (resolved) | One if/elif that sets `p`, `name` and `missing` together instead of the chained one-liner at 416 plus the if-chain at 417-424. | low |
| 18 | ideas.js: option list built twice; "reload ideas and state" repeated 5 times | app/ui/js/ideas.js:10-11 and 16-17; 93, 97, 109, 121, 131 | `targetOptions(withApp)` for both pickers; `refreshIdeas()` = `await renderIdeas(); loadState();`. | low |
| 19 | Kickoff for an added folder built in two routes; a private helper shared across modules | app/routes_projects.py:24-27, app/routes_work.py:137-139; `_scan_text` imported by both (routes_projects.py:13) | `server_common.folder_kickoff(p, diagram: bool)` (folder = `p.get("source") or project_dir`), and rename `_scan_text` to `scan_text`. | low |
| 20 | "Iteration n" lookup copied 8 times | app/iterations.py:110, 129, 144, 178, 237, 281; app/checkpoints.py:37; app/proof.py:345 | `iterations.find(its, n)` returning the iteration or None. | low |
| 21 | Proof record lookup and write repeated; council_overruled reads the records twice | app/proof.py:362-365, 371-375, 385-389 | `_record(slug, key, rec_id)` and `_write(slug, rec)`; council_overruled updates the record it already found instead of calling amend. | low |
| 22 | send_message repeats the "queued" chat line 3 times; the parallel limit is read in two files | app/engine.py:144, 154, 159; app/engine.py:156 and app/engine_pipeline.py:22 | `_show_queued(slug, text, hidden)` and `_max_parallel()` in the engine. | low |
| 23 | Two identical special-chat branches in load | app/projects.py:369-375 | One `_SPECIAL_DEFAULTS = {SETUP_SLUG: {...}, IDEAS_SLUG: {...}}` lookup. | low |
| 24 | Comments and layout that no longer match | app/routes_projects.py:175 docstring says "requested features" (now the Ideas inbox); routes_projects.py:10-12 import list breaks after `prompts_ideas,` alone on a line | Update the docstring to "ideas"; reflow the import. | low |

## Looked at, deliberately left
- `features.py` (the Ideas inbox) and `ideas.py` (Fred's ideas cards after an iteration) have confusing names, and so
  do the `/api/features/*` routes. Renaming touches the data file name, the API used by the window and many tests:
  not worth it before a version. The module docstrings already say which is which.
- `features.set_status(..., checked=False)` is only used by tests (21 calls) to set a status directly; the app
  always passes `checked=True` (routes_projects.py:224-225). Removing the flag would change the tests, not the app.
- `engine.answerable` checks the card's age from the chat line and `open_cards._fresh` checks it again from the
  record: two checks on two different sources (F-25). Merging them would change which edited cards expire.
- The challenge checklist is written in both app/prompts.py:94-100 and app/prompts_ideas.py:20-29, but the two
  texts differ on purpose (the Ideas one has no Problem card and words point 4 as "Upkeep"). Merging changes prompts.
- `ideaAdvice` in ideas.js:7-8 still reads `verdict` / `summary`: old ideas files may hold them, so it stays.
- Unused HTML ids `optSub`, `optKey`, `brainAdd` (index.html:16, 23, 229) are harmless hooks; `lessonsBox` is used
  by tests/ui_v100.py:185.
- The `make(...)` tool factories (tools_building.py, tools_planning.py, tools_proof.py, tools_setup.py) and
  `make_handler` / `do_GET` in server.py are long by design (one closure per tool / route); earlier clean-ups kept
  them.
- packaging.py (554), winhelpers.py (519) and prompts.py (508) are over 500 lines but changed little in this round;
  prompts.py is mostly prompt text. Left for a later clean-up.
- `print` calls in main.py, reset.py and setup_extras.py are the command-line output, not debug leftovers. No
  `console.log`, `debugger`, TODO or FIXME left in app/ or the JS.
