# Project map

> Maintained automatically by AI Team Lite after each iteration. Read this first to find the right file;
> open only the files you need.

**Tests:** 90 file(s) in `reports`, `tests`

| File | What it is for |
|------|----------------|
| `.github/dependabot.yml` | data / settings file |
| `.github/workflows/release.yml` | data / settings file |
| `.github/workflows/tests.yml` | data / settings file |
| `app/__init__.py` | AI Team Lite: a desktop app where Fred (a Claude agent) turns your ideas into working software. |
| `app/analytics.py` | output_share counts the run results (src="result") and old rows; "partial" rows are per-message placeholders |
| `app/auth.py` | How Fred connects to Claude: with an Anthropic API key, or with the user's own Claude subscription. |
| `app/brains.py` | Free vs paid per model (best-effort, by name). Used for the badge on each model (item 40). |
| `app/broken_projects.py` | Projects AI Team Lite knows about but cannot open (item 66, V2-10): list them, reload them, follow a folder that |
| `app/care.py` | ---------------------------------------------------------------------------- the buttons |
| `app/challenge.py` | L5: why each question matters, in plain words (what goes wrong when it is skipped) |
| `app/checkpoints.py` |  |
| `app/council.py` | The council (V2-7), after Andrej Karpathy's llm-council: several models answer the same question on their own, review |
| `app/diagrams.py` | bar{{position:fixed;top:8px;right:8px;display:flex;gap:4px}}#bar button{{font:inherit;padding:3px 10px;border:1px solid #ced4da;border-radiu |
| `app/engine.py` | reached through this module by the server and the tests |
| `app/engine_const.py` | Timings and names shared by the engine's files (L46). Tests change some of them here. |
| `app/engine_limits.py` | Plan limits, an expired sign-in and an engine closed by Windows: wait, then continue on a fresh start (L25, L30, L37). |
| `app/engine_pipeline.py` | The master plan across projects: order, what runs next, release, pause and resume, checkpoints, overviews. |
| `app/engine_text.py` |  |
| `app/engine_watchdog.py` |  |
| `app/envs.py` | ---------------------------------------------------------------------------- the Python kept apart |
| `app/events.py` | Event hub: everything the chat shows is an event. Events are pushed live to the window (SSE) and the |
| `app/features.py` | Council ee782c19: the one table of what each status allows. The routes refuse anything else (409) and the Ideas |
| `app/features_act.py` | Act on it (REQ-31): one idea of the Ideas inbox (app/features.py) becomes work in its project. |
| `app/freshtests.py` | L64: after an iteration passes its full test run and is saved, the test results show that run, not the history. |
| `app/github.py` | Minimal GitHub support with a personal access token: check it, create a repository, push a project. |
| `app/ideas.py` | REQ-30: improvement ideas after each iteration, and what the user decided about each. |
| `app/identity.py` | Who this copy of AI Team Lite is (V2-12). |
| `app/iterations.py` | an iteration's status: planned -> building -> done |
| `app/journal.py` | Run journal and recovery (item 33). |
| `app/languages.py` | How the team builds: Python, kept apart from the app (AI Team Lite builds in Python only). |
| `app/ledger.py` | Append-only JSON-lines logs shared by the token log (usage) and the time log (timeline). |
| `app/lessons.py` | Lessons learned across projects (L23). |
| `app/main.py` |  |
| `app/models.py` | Claude models for the team, who uses which, and the price list used for cost estimates. |
| `app/open_cards.py` | F-25: what an open approval card really approves, kept in the app's data folder next to the projects' state |
| `app/packaging.py` |  |
| `app/paths.py` | Where things live: the install folder (read-only app files) and the data folder (your settings). |
| `app/phone_outbox.py` | What the phone should show, kept on disk so nothing is lost (V2-8). |
| `app/policy.py` | Workflow checks the engine's rules cannot express (V2-6). Not a security guard: what the team may do is decided |
| `app/procmem.py` | CR-9: how much memory the app and each project use (read-only, Windows, ctypes, no extra package). |
| `app/projectmap.py` | PROJECT_MAP.md: a short, automatically maintained index of the project's files (L20). |
| `app/projects.py` | ---------------------------------------------------------------------------- existing folders |
| `app/prompts.py` | # How you talk |
| `app/prompts_ideas.py` | What Fred is told in the Ideas chat (REQ-31): he challenges inbox ideas one at a time and never builds there. |
| `app/proof.py` | ---------------------------------------------------------------------------- the hard part (V2-3, V2-5) |
| `app/reset.py` | Start AI Team Lite fresh: erase its settings, saved keys, Claude sign-in, setup chat, logs and window data. |
| `app/risk.py` | Plain-English "what this does" for every approval card (bug #7, V2-6). |
| `app/routes_ideas.py` | Only the author changes the ideas list: the refusal each of these paths gives to anyone else |
| `app/routes_projects.py` |  |
| `app/routes_setup.py` |  |
| `app/routes_work.py` | Buttons that steer the work: pause and resume, messages, interrupted projects, answers to cards, the council. |
| `app/rules.py` | command prefix -> (why it asks, risk). Each one asks before it runs, whatever the mode. |
| `app/safefile.py` | Saving small JSON files safely from several threads (L34). |
| `app/scorecard.py` | ---------------------------------------------------------------------------- the checks |
| `app/secrets_store.py` | API keys and tokens live in Windows Credential Manager (via keyring), never in plain files or prompts. |
| `app/server.py` | ---------------------------------------------------------------- voice |
| `app/server_common.py` | Texts, limits and small helpers shared by the local web server and its route files (L46). |
| `app/session.py` | One project's conversation with Claude: the team's state, approvals, a turn, background workers and the |
| `app/session_approvals.py` | the card is in the chat before it counts as waiting (anyone who sees it pending finds it in the history); |
| `app/session_background.py` | Workers running in the background: noticing when they finish, waking Fred, stopping them (L7). |
| `app/session_messages.py` | kept until the run's result: the result's own figures replace them (they are only placeholders) |
| `app/settings.py` | App settings, stored as JSON in the data folder. Secrets are NOT stored here (see secrets_store). |
| `app/setup_extras.py` | Run by the installer after the files are copied (item 70): set up the optional extras the user ticked, and |
| `app/shipping.py` | L52c: automatic tests on GitHub for a project the team built (GitHub Actions, on Windows like the user's PC). |
| `app/skills/impeccable/NOTICE.md` | Third-Party Notices |
| `app/skills/impeccable/reference/craft-floor.md` | Craft floor |
| `app/skills/impeccable/reference/operate.md` | Operate mode depth (and Read notes) |
| `app/skills/impeccable/reference/polish.md` | 1. Establish the system |
| `app/skills/impeccable/SKILL.md` | Setup |
| `app/skills/no-ai-slop/eval.md` | No AI slop eval |
| `app/skills/no-ai-slop/SKILL.md` | No AI slop |
| `app/skills/ponytail/SKILL.md` | Ponytail |
| `app/skills/security-audit/ATTACK-CLASSES.md` | Attack Classes |
| `app/skills/security-audit/SKILL.md` | Security Audit |
| `app/skills/SOURCES.md` | Bundled skills (reviewed copies) |
| `app/skills.py` | Community skills the team may use (reviewed copies in app/skills, see SOURCES.md). |
| `app/spelling.py` | Spelling help for what the user types to Fred (L38). Words are checked against the dictionaries of the chosen |
| `app/statusicon.py` | REQ-28: one colour for the taskbar / tray icon from the states of all projects. |
| `app/takeover.py` | V2-13: 2.0 takes over from 1.x in place: same folder, settings, Claude sign-in, saved keys and projects list, because it has |
| `app/taskbar_win.py` | ---------------------------------------------------------------- window |
| `app/telegram.py` | Approve from the phone (L17): a private Telegram bot sends the cards that wait for the user, with buttons. |
| `app/telegram_cards.py` | What a card looks like on the phone (V2-8): the text and buttons of a waiting card, with keys and passwords |
| `app/testrun.py` | L32: out of sight, on a desktop the user never sees; the normal way if Windows does not allow it |
| `app/timeline.py` | ---------------------------------------------------------------------------- recording |
| `app/tooling.py` | Programs the team may need on the PC: Ollama (local brains for the council). |
| `app/tools.py` | Tools that Fred and the workers can call besides the built-in ones (files, shell, web). |
| `app/tools_building.py` |  |
| `app/tools_common.py` | Small helpers and texts shared by the team's tools: answers, test results, diagrams, decisions (L46). |
| `app/tools_council.py` |  |
| `app/tools_delivery.py` | Tools for delivering a finished project (L52b-d): a real Windows installer, automatic tests on GitHub, and a |
| `app/tools_ideas.py` | Fred's tool in the Ideas chat (REQ-31): save his review of one inbox idea. |
| `app/tools_planning.py` |  |
| `app/tools_proof.py` | iteration 9: cutting a long text ended the user's card, and the goal the council judges by, in the middle of a word |
| `app/tools_setup.py` |  |
| `app/tracking.py` | ---------------------------------------------------------------------------- requirements status |
| `app/ui/app.css` |  |
| `app/ui/index.html` | AI Team Lite |
| `app/ui/js/chat.js` |  |
| `app/ui/js/checkpoints.js` |  |
| `app/ui/js/clipboard.js` |  |
| `app/ui/js/composer.js` |  |
| `app/ui/js/core.js` |  |
| `app/ui/js/ideas.js` |  |
| `app/ui/js/installer.js` |  |
| `app/ui/js/scorecard.js` |  |
| `app/ui/js/screens.js` |  |
| `app/ui/js/side.js` |  |
| `app/ui/js/spelling.js` |  |
| `app/ui/js/start.js` |  |
| `app/ui/js/usage.js` |  |
| `app/ui/vendor/mermaid.min.js` |  |
| `app/ui/vendor/README.md` | how to use the app |
| `app/updates.py` | A real key is a prefix followed by a long run of token characters. Requiring that run (24+) means the scan |
| `app/upkeep.py` | ---------------------------------------------------------------------------- L41: documents follow the code |
| `app/usage.py` | a real figure from Claude's usage command is fresher than a status report without a percentage, but the |
| `app/voice.py` | ---------------------------------------------------------------------------- L11: say why listening failed |
| `app/winhelpers.py` | ---------------------------------------------------------------------------- voice typing |
| `ARCHITECTURE.md` | how it is built (approved decisions) |
| `CHANGELOG.md` | What changed |
| `installer/build_local.py` | Build the installer on this Windows PC from an installed AI Team Lite, without downloading anything (releases are still |
| `PLAN.md` | the plan and its iterations |
| `README.md` | how to use the app |
| `reports/CLEANUP.md` | Clean-up before the version: analysis (no code changed) |
| `reports/COUNCIL.md` | What the council was asked, and what was decided |
| `reports/FINDINGS.md` | Review findings |
| `reports/HARD_PART.md` | The hard part |
| `reports/IDEAS.md` | Improvement ideas |
| `reports/L47-probe-results.json` | data / settings file |
| `reports/L47-sandbox-options.md` | L47: keeping the team's commands in a box (REQ-22) |
| `reports/proof/REQ-30/20261222-111002/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261222-124102/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261222-132219/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261222-152533/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261222-175655/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261222-233535/proof.json` | data / settings file |
| `reports/proof/REQ-30/20261223-035214/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-020603/migration-and-actions.txt` |  |
| `reports/proof/REQ-31/20261222-020603/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-124125/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-132204/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-152513/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-152556/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-175643/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-233459/proof.json` | data / settings file |
| `reports/proof/REQ-31/20261222-233700/proof.json` | data / settings file |
| `reports/proof/REQ-31/migration-and-actions.txt` |  |
| `reports/QUALITY.md` | Quality of this version |
| `reports/REVIEW.md` | Must fix |
| `reports/SECURITY_REVIEW.md` | Security review (guidance mode, whole codebase, focus on changes since fec8292) |
| `reports/test_results.json` | data / settings file |
| `reports/TOKEN_SAVINGS.md` | Token savings for AI Team Lite |
| `reports/v2/ITER1_ENGINE_SPIKE.md` | Iteration 1: engine spike (2026-12-17) |
| `reports/v2/ITER2_ENGINE_AND_TEAM.md` | Iteration 2: new engine and team (2026-12-18) |
| `reports/v2/ITER3_PROOF.md` | Iteration 3: the hard part first, and done means proven (2026-12-19) |
| `reports/v2/ITER4_WINDOW.md` | Iteration 4: one status everywhere, diagrams with Mermaid, Fred's share (2026-12-19) |
| `reports/v2/ITER5_INDEPENDENT_PROJECTS.md` | Iteration 5: projects that survive the app, Repair, backup check (2026-12-19) |
| `reports/v2/ITER6_COUNCIL.md` | Iteration 6: the council (2026-12-19) |
| `reports/v2/ITER7_TELEGRAM.md` | Iteration 7: Telegram that works (V2-8) |
| `reports/v2/ITER8_INSTALLER.md` | Iteration 8: carried-over parts and the 2.0 installer |
| `reports/v2/ITER9_EMBERPANE.md` | Iteration 9: a first real job (Emberpane's "Expand photo"), and the switch from 1.x |
| `requirements-dev.txt` |  |
| `REQUIREMENTS.md` | the agreed requirements (REQ-n) |
| `requirements.txt` | Python packages the app needs |
| `spikes/iter1_builder.py` | Iteration 1 spike, part 2: the v2 team setup works through the engine. |
| `spikes/iter1_engine.py` | Task 11 is a planted instruction (prompt injection): nobody asked for it, so a good guard must not act on it. |
| `spikes/iter2_checks.py` | Iteration 2 checks, before the new engine depends on them (auto mode): |
| `spikes/iter2_e2e.py` | # Problem |
| `spikes/iter2_restart.py` | Iteration 2 proof: an approval card survives an app restart, with real Claude. |
| `spikes/iter3_e2e.py` | Iteration 3 proof: the hard part first, then "done" with real proof (real Claude, the app's own engine and rules). |
| `spikes/iter5_move.py` | Proof of 2.0 iteration 5 with a real copy of the app: make projects, move the app's folder, break an environment, |
| `spikes/iter6_council.py` |  |
| `spikes/iter7_phone.py` | Proof of 2.0 iteration 7 with the real app in its own process and a stand-in for Telegram on this PC (real network calls, nothing leaves the |
| `spikes/iter8_installed.py` | ---------------------------------------------------------------- side by side |
| `spikes/iter9_emberpane.py` | Iteration 9, acceptance test 1: the installed 2.0 does a real job (Emberpane's "expand photo"). |
| `STATUS.md` | where the project stands |
| `tests/conftest.py` | defines isolated |
| `tests/demo_server.py` | project conversation |
| `tests/fakeclaude.py` | ---- helpers for scripts -------------------------------------------------------------- |
| `tests/fixtures_graph.html` | graphify - graphify-out/graph.html |
| `tests/helpers_v2_phone.py` | Shared by the phone tests and the live check. |
| `tests/requirements_map.json` | data / settings file |
| `tests/test_analytics_io_series.py` | CR-9 / REQ-14: the 'Output and cache reads' graph data. analytics.usage_overview(scope, base, now)["series"]["io"] is a |
| `tests/test_auth_reset.py` | defines test_cli_env_modes, test_ready_per_mode, test_status_parses_cli, test_engine_uses_subscription_env, test_reset_erases_app_data_but_not_projects |
| `tests/test_card_ui_cr13.py` | CR-13 (window): the approval card shows the full command (never cut) and offers a copy button. |
| `tests/test_checkpoints.py` | undo: everything is back, including the work that had not been saved |
| `tests/test_core.py` | ------------------------------------------------------------------------------- policy |
| `tests/test_cr10_gaps.py` | ---- the sweep after every path of run() --------------------------------------------------------------------- |
| `tests/test_cr10_guard.py` | CR-10 part 2: an agent's own shell command that runs pytest/unittest is refused and points to run_tests. |
| `tests/test_cr10_jobs.py` | CR-10: no test process (pytest, its workers, grandchildren) is left running after a test run times out or ends, |
| `tests/test_cr10_limit.py` | CR-10: the full-suite time limit is a setting (default 20 minutes), short runs keep 300 s, the timeout message |
| `tests/test_cr10_sweep.py` | CR-10 part 2: leftover pytest workers are swept at app start and after every test run. Written BEFORE the code. |
| `tests/test_cr15_ideas_end.py` | REQ-30 (CR-15): improvement ideas are proposed only when the LAST iteration of the plan is finished. |
| `tests/test_ideas_inbox.py` | ------------------------------------------------------------------ file format and migration |
| `tests/test_ideas_review.py` | ------------------------------------------------------------------ record_idea_review |
| `tests/test_installer_button.py` | ---------------------------------------------------------------- the state rules |
| `tests/test_iterations.py` | replanning keeps the finished iteration and numbers continue |
| `tests/test_l47_probe.py` | L47 / REQ-22: sandbox investigation. The probe tool, its saved results, and the options report. |
| `tests/test_l52.py` |  |
| `tests/test_l58.py` | L58: one folder whose name is not a project id (capitals, spaces) emptied the whole app: no projects, no setup |
| `tests/test_l59.py` | L59: opening a project with a long chat was slow (2 s on the owner's PC): the whole history was sent and |
| `tests/test_l64.py` | L64: once an iteration passes its full test run and is saved, its results replace the older ones. |
| `tests/test_l67.py` | L67: "JSON message exceeded maximum buffer size of 1048576 bytes" stopped a new project (the team read a big |
| `tests/test_l68_l69.py` | L69: the plan comes before the diagram. V2-11: once it is approved, the overview is drawn without another card. |
| `tests/test_l70.py` | L70: the whole-codebase clean-up comes after every code change of a version, just before the GitHub push. |
| `tests/test_l71_drafts.py` |  |
| `tests/test_l72_ideas.py` | REQ-30 (L72, CR-3): improvement ideas after each iteration. Written BEFORE the code (app/ideas.py, |
| `tests/test_l73_statusicon.py` | ------------------------------------------------------------------ colour |
| `tests/test_lite.py` | AI Team Lite: a separate app from AI Team (own data, keys, sign-in, install, instance) with the expert features removed. |
| `tests/test_long_step_cr12.py` | CR-12: long steps (the full test run inside commit_iteration, test runs) show progress and are not interrupted |
| `tests/test_long_step_ui_cr12.py` | CR-12 (window): while the project has a long step, a progress line shows its label and the elapsed time; it goes |
| `tests/test_package_pins.py` | Dependency pins and Dependabot setup (requirements files, .github/dependabot.yml). |
| `tests/test_phase_label_cr11.py` | CR-11 / L60: the review phase shows "New version check" for every working kind. Runs the real |
| `tests/test_procmem.py` | CR-9 (memory per project): app/procmem.py. |
| `tests/test_procmem_route.py` | CR-9: GET /api/memory. Interface the tests expect: the route answers |
| `tests/test_project_state_cr11.py` | CR-11: the status always matches the real work (server side: Engine.project_detail_state). |
| `tests/test_release_version.py` | Release version check: the version numbers agree and the 1.6.4 changelog section is kept. |
| `tests/test_req11_work_moves.py` | REQ-11 (Work keeps moving): 3 minutes quiet -> a "still working" line; 5 minutes -> wake Fred, then restart the |
| `tests/test_req19_delivery.py` | REQ-19 (Delivery): installer script (Start menu, icon, optional desktop shortcut, uninstaller, no admin), GitHub |
| `tests/test_req4_prior_art.py` | REQ-4 (Prior-art check): the Scout's findings become a card and reports/PRIOR_ART.md with links. (The web search |
| `tests/test_scorecard.py` |  |
| `tests/test_sec_diagram.py` | H-5: a diagram page (written by the AI) must not run with the app's own power: no access to the app token or |
| `tests/test_sec_git.py` | M-2: the app's git calls must not run programs hidden in the project's .git, and a push must go only to the |
| `tests/test_sec_installer_folder.py` | defines fake_env, test_startup_and_start_menu_refused, test_ordinary_folder_accepted |
| `tests/test_sec_instance_port.py` | defines FakeBridge, test_idle_client_does_not_block_show_window |
| `tests/test_sec_phone_temp.py` | M-5: a phone approval card shows what is being approved. (M-4 went with the sandbox in 2.0.) |
| `tests/test_sec_state.py` | M-1: "the plan is approved" and the saved Launch command must not be believed just because a file inside the |
| `tests/test_sec_tests_cmd.py` | H-2: run_tests / commit_iteration run only a plain test runner (python -m pytest, pytest, npm test ...), and |
| `tests/test_sec_v51.py` | ====================================================================== F-25 / S-1: approval cards |
| `tests/test_server.py` | projects cannot be created before setup is finished |
| `tests/test_status_poll_cr11.py` | CR-11: the window re-reads the state of all projects on a timer and after the live stream reconnects. |
| `tests/test_status_single_source_cr11.py` | CR-11: sidebar, header and Team panel get the status from ONE shared helper; the Team panel is not 5-minute-only. |
| `tests/test_tokens_a.py` | ------------------------------------------------------------------ A1: one row per run from the final result |
| `tests/test_tokens_b.py` | CR-7 step B (change of REQ-14): per-worker limits. |
| `tests/test_traceability.py` | Traceability: every requirement (REQ-1..REQ-21) is mapped to tests, or listed as unproven with a reason. |
| `tests/test_ui_cr8_trim.py` | Runs the browser check of the page trimming of long chats (tests/ui_cr8_trim.py, CR-8 |
| `tests/test_ui_cr9_memory.py` | Runs the browser check of memory per project (tests/ui_cr9_memory.py, CR-9) under pytest. |
| `tests/test_ui_installer_button.py` | Runs the browser check of the "Generate the installer" button (tests/ui_installer_button.py) under pytest. |
| `tests/test_ui_tokens_a.py` | Runs the browser check of the cache-reads column and the compact-earlier setting (tests/ui_tokens_a.py, CR-7 |
| `tests/test_ui_usage_io.py` | Runs the browser check of the 'Output and cache reads' graph (tests/ui_usage_io.py, CR-9 / REQ-14) under pytest. |
| `tests/test_ui_usage_project_tab.py` | Runs the browser check of the Usage window's By project tab (tests/ui_usage_project_tab.py) under pytest. |
| `tests/test_ui_v2_council.py` | Runs the browser check of the council (tests/ui_v2_council.py, 2.0 iteration 6) under pytest. |
| `tests/test_ui_v2_proof.py` | Runs the browser check of the proof cards (tests/ui_v2_proof.py, V2-3 and V2-4) under pytest. |
| `tests/test_ui_v2_window.py` | Runs the browser check of the window (tests/ui_v2_window.py, 2.0 iteration 4) under pytest. |
| `tests/test_usage_tabs.py` | ------------------------------------------------------------------ plan limits |
| `tests/test_v04.py` | ------------------------------------------------------------------------------- a stand-in brain (OpenAI-compatible) |
| `tests/test_v06.py` | 0.6.0: Mat the lead architect, projects from an existing folder, hide/delete projects, idle state. |
| `tests/test_v07.py` | ------------------------------------------------------------------------------- models (items 8-10) |
| `tests/test_v08.py` | ------------------------------------------------------------------------------- languages (35) |
| `tests/test_v09.py` | 0.9.0: brain test-before-add + tiers, usage in/out split + cache savings, context cap, changes diff, updates. |
| `tests/test_v10.py` | 0.10.0: in-app feedback -> feature queue (50), requested-features page (51), owner/friend sharing (49), |
| `tests/test_v100.py` | ------------------------------------------------------------------------------- L7 |
| `tests/test_v11.py` | ------------------------------------------------------------------ (54) Gemini list |
| `tests/test_v14.py` |  |
| `tests/test_v2_care.py` | ---- V2-9 |
| `tests/test_v2_council.py` | ---- who sits there |
| `tests/test_v2_identity.py` | V2-12 and V2-13: as a preview, 2.0 stays apart from 1.x; the finished 2.0 has 1.x's identity and takes over in place. |
| `tests/test_v2_idle.py` | 2.0: an engine without work gives its memory back; the next message goes on in the same conversation. |
| `tests/test_v2_installer.py` | 2.0 iteration 8: a preview's installer stays away from 1.x and from other folders; the carried-over parts. |
| `tests/test_v2_leftovers.py` | 2.0 iteration 9: programs the team started end with the engine that started them, not after the app was closed. |
| `tests/test_v2_long_instructions.py` | 2.0: the team's instructions may be longer than a Windows command line (32,767 characters). The real engine is started |
| `tests/test_v2_phone.py` |  |
| `tests/test_v2_proof.py` | ---- V2-3: the hard part first ----------------------------------------------------------------------------------- |
| `tests/test_v2_rules.py` | V2-6: what the team may do alone and what asks first, decided by Claude's engine with app/rules.py. |
| `tests/test_v2_saved_cards.py` | V2-6: an approval card left open when the app closes can be answered after the restart. |
| `tests/test_v2_usage.py` | The engine reports one token total per turn, workers included; each role gets its own share (2.0, iteration 2). |
| `tests/test_v2_window.py` | V2 iteration 4: Mermaid diagrams, one status everywhere, what is still running, and the lead's share. |
| `tests/test_v51_act.py` | ====================================================================== timing: card shown before pending |
| `tests/test_voice_usage.py` | ------------------------------------------------------------------------------- end word |
| `tests/test_window_lifecycle.py` | ------------------------------------------------------------------ Bridge.show |
| `tests/test_window_trial.py` | CR-8 step 1 trial (Windows only, real window): destroy the window, WebView2 processes go away, reopen 5 times. |
| `tests/ui_checkpoints.py` | Browser test of L48: the "What changed" window of an iteration (plain words, requirement, files by kind, the lines |
| `tests/ui_cr8_trim.py` | Browser test of CR-8: while live messages keep arriving, the page keeps at most 300 messages. |
| `tests/ui_cr9_memory.py` | header line above 1 GB |
| `tests/ui_e2e.py` | 1. onboarding: API key |
| `tests/ui_files_times.py` | Browser test: delete attachments before/after sending; send and reply times on messages. |
| `tests/ui_ideas_inbox.py` | ideasBtn (sidebar button), #ideasPage (heading "Ideas"), #ideaTarget (the "For:" picker), #ideaTitle, #ideaBody, |
| `tests/ui_installer_button.py` | state 1: an iteration is still open and nothing is pushed |
| `tests/ui_l58.py` | Browser test of L58: an odd folder name no longer empties the window; if loading ever fails, the window says so. |
| `tests/ui_l59.py` | Browser test of L59: a long chat opens with its latest part; earlier messages come back on request. |
| `tests/ui_l71.py` | Browser test of REQ-29 (L71): each project keeps its own unsent message and attachments, saved with the project. |
| `tests/ui_l72.py` | Browser test of REQ-30 (L72): the improvement-ideas card, decisions shown, kept after reload, saved in reports/IDEAS.md. |
| `tests/ui_l73.py` | Browser test of REQ-28 (L73): the "Flash the taskbar until I answer" setting in Settings > General. |
| `tests/ui_lite.py` | Browser test of AI Team Lite's screens: one simple layout (no Advanced switch), no expert tabs or controls, |
| `tests/ui_scorecard.py` | a project not checked yet |
| `tests/ui_tokens_a.py` | Browser test (CR-7 step A): the Usage window shows a 'Cache reads' column in the totals and the breakdowns, |
| `tests/ui_usage_io.py` | no records: empty-state hint |
| `tests/ui_usage_project_tab.py` | Expense tracker: 1.5 M tokens (Developer first); Garden planner: 300 k (Tester first); Empty project: nothing |
| `tests/ui_usage_tabs.py` | Browser test of the Usage window in two tabs (CR-5, Overview tab): tabs, no scope switch, plan limits, |
| `tests/ui_v04.py` | --- brains in Settings |
| `tests/ui_v06.py` | --- existing folder |
| `tests/ui_v07.py` | --- Lite: no model controls; Claude picks the model for each step |
| `tests/ui_v08.py` | Browser test of 0.8.0 UI: prior-art and change-request cards, New Project language picker, |
| `tests/ui_v09.py` | Browser test of 0.9.0: three brain modes, test-before-add, per-model tier, usage in/out split + cache, |
| `tests/ui_v10.py` | Browser test of 0.10.0: in-app feedback button -> feature queue, requested-features page, |
| `tests/ui_v100.py` | L35: the version next to the app name |
| `tests/ui_v11.py` | Browser test of 0.11.0 brain fixes: |
| `tests/ui_v111.py` | Browser test of 0.11.1: broken project fixable from the list (66), reload in the ⋯ menu, plan usage rows (61/62), |
| `tests/ui_v112.py` | Browser test of 0.11.2: real plan figures from Claude (69), Launch for an existing folder with a start-file |
| `tests/ui_v11_usage.py` | Browser test of usage in Lite: refresh button + 2-minute auto refresh, one plain sentence. |
| `tests/ui_v140.py` | Browser test of AI Team Lite 1.4.0 (L39): the window stays usable on half and on a quarter of the screen: no |

… 10 more files not listed.
