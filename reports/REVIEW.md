Verdict: changes needed

Scope: uncommitted CR-11 changes (git diff of app/engine.py, app/engine_pipeline.py, app/server.py, app/tools_building.py, app/ui/js/chat.js, app/ui/js/core.js, app/ui/js/side.js, PLAN.md) and the three new tests/*_cr11.py files.

Tests: run_tests, full suite, `python -m pytest tests -q`: 839 passed, 12 skipped, 274.7 s. Log: reports/test-logs/20261216-225642-all.log. The `-n 4` form fails here because pytest-xdist is not in the .venv.
Note: reports/TEST_REPORT.md does not exist, so there is no team test report to compare against.

## Must fix

1. **Regression of L60 "New version check"** - app/ui/js/core.js:108 and :147. `phaseLabel('review', st)` shows "New version check" only when st is `working` or `limit`. `liveState()` now returns `testing`, `developing`, `reviewing` or `planning` during a review-phase check, so the label falls back to "Ready for your review" while the team is still working. Fix: in phaseLabel, treat any working kind (planning, developing, testing, reviewing) as "New version check", or pass the raw `state` to phaseLabel. Add a test for phaseLabel('review', 'testing').

2. **Sidebar, Overview and Work window do not use the shared state (CR-11 "one source")** - app/ui/js/core.js:83 uses `p.state` for the sidebar sub-line, so the sub-line can say "Ready for your review" while the badge says "Testing". app/ui/js/screens.js:12-13 and :36 use `r.state` / `p.state`, so the project overview and Work window never show the detail state. Fix: route all three through liveState() (and stateHtml), and pass `detail` to the Work and overview rows.

3. **Requirement wording not met** - REQUIREMENTS.md CR-11 says the status reads "Working (planning/developing/testing/reviewing)" and "Idle (waiting for your input)". The code shows "Planning", "Developing", "Testing", "Reviewing" (app/ui/js/core.js:115) and keeps "Needs you" for a waiting team. Either change the labels to match the text, or change the requirement text. This needs Fred's decision, see the question below.

## Should fix

4. **Testing looks like idle** - app/ui/app.css:198-202 has colour rules only for working, needs, paused, limit, waiting, release. The new states (planning, developing, testing, reviewing, completed) fall back to the grey idle colour, and the Team panel legend (app/ui/js/side.js:99) lists only idle, working, question. Fix: map the four working kinds to `.state.working` colours (or add rules), and add the new words to the legend.

5. **Tests do not prove the behaviour** - tests/test_status_poll_cr11.py and tests/test_status_single_source_cr11.py only search the JS source text with regular expressions. They would pass with the label bug in finding 1 and the gaps in finding 2. Fix: add a browser check (tests/ui_*.py) that reads the sidebar, header and Team panel after a mocked "testing" state, and a unit test for phaseLabel. Also no test covers `_marked` in app/tools_building.py:32-45 when the test run raises: add one that checks the counter goes back to zero.

## Low / notes

6. **Counter could stay up if a test thread never returns** - app/tools_building.py:32-45. The unmark is in `finally`, so it runs on normal end, timeout and cancel. If the worker thread never returns, the project shows "Testing" until restart. Fix: rely on the CR-10 time limit (already in place) and say so in a comment; no code change needed now.

7. **Lock on the event loop** - app/engine_pipeline.py:239-247. mark/unmark take `_send_lock` on the async thread. If another thread holds it for long (app/engine.py:150, :205, :235 and app/engine_watchdog.py:170 are the callers to check), the window stalls. Reads at engine_pipeline.py:229 and :256 do not take the lock; that is fine for a dict get under the GIL. Fix: check the hold times; otherwise leave as is.

8. **Polling cost** - app/ui/js/side.js:106 runs loadState() and pollTeam() every 12 s. loadState rebuilds the whole sidebar list each time (core.js:74), which can drop hover and focus. The team request is a second request each time. Fix: skip a tick while the last request is still open, and skip the sidebar rebuild when nothing changed.

9. **Credential Manager read on every state poll** - app/server.py:93 and app/auth.py:101 call secrets_store.has() (app/secrets_store.py:86), which reads Windows Credential Manager. At 12 s this is a steady read. Fix: cache the has-key answer for a few seconds or refresh it only after a save.

10. **Stalled member still counts as developing** - app/session.py:94-96 marks a stalled team member but leaves status `working`, so project_detail_state (engine_pipeline.py:250-266) still says "Developing". Fix: treat `stalled` as not working in the detail rule, or add a "stalled" word.

11. **Reconnect runs the load twice on first connect** - app/ui/js/chat.js:550. `onopen` also fires on the first connect, when startup already loaded state. Harmless; fix: skip the first call.

12. **Planning label for chat-only turns** - engine_pipeline.py:262-264 returns `planning` for any busy turn with no worker running, including requirements and architecture talks. This is correct for the spec, but the sidebar sub-line says "Requirements" at the same time. Confirm this is the wording Fred wants.

## Checked, no issue found

- XSS: every new value goes through `esc()` (core.js:17), labels come from the fixed STATE_LABEL map, and the new `detail` field is a server enum. The insertAdjacentHTML change at core.js:77 uses a constant string.
- Counter leak on exception: `_marked` decrements in `finally` (tools_building.py:32-45); the count is a dict with pop at zero (engine_pipeline.py:244-247).
- Intervals: the new 12 s timer at side.js:106 is a single module-level setInterval; it does not stack. The old 5-minute timer is gone.
- Old states: paused and limit keep their precedence (engine_pipeline.py:223-226 and detail rule 253-256); needs-you and waiting are unchanged.
- Security (guidance mode, changed files only): no new endpoint, no new secret, no new file path; the new field is a fixed enum. No high or critical finding.

## Question for Fred

1. For the status words, which do you want: the wording in CR-11 ("Working (testing)", "Idle (waiting for your input)"), or the shorter words in the app now ("Testing", "Needs you")? I suggest the shorter words, and changing the requirement text to match.
2. For the 12-second refresh, is it fine to rebuild the sidebar every time, or should it only update when something changed? I suggest only when something changed, because it is smoother and costs less.
