# Iteration 4: one status everywhere, diagrams with Mermaid, Fred's share (2026-12-19)

## What changed (V2-11)
- **One status.** The server works the status out once; the sidebar, the header and the Team tab all show that one.
- **Long steps** show who is doing what and for how long.
- **Pipeline** shows how many requirements are "proven for real" per iteration, and Fred's share when it is above 30 %.
- **Mermaid 13.0.0** is included in the app and draws diagrams offline. Archify and its Node download are gone. A diagram is
  checked once before it is saved, and an older version is kept to show what changed.

Code: `app/diagrams.py`, `app/ui/vendor/`, `app/ui/js/side.js`, `app/session.py`, `app/iterations.py`.

## Proof (`tests/ui_v2_window.py`, in a real browser, part of the test suite)
| Check | Result |
|---|---|
| Sidebar, header and Team tab say the same in 4 situations | Yes |
| Full (1920 x 1040), half (960 x 1040), quarter (960 x 520): nothing sticks out, status in view | Yes |
| Diagram drawn; it cannot reach the app or the internet | Yes |
| Pipeline: "1 of 2 proven for real", "Fred wrote 42% (target: under 30%)" | Yes |

Pictures in `screens/`: `v2-window-full.png`, `v2-window-half.png`, `v2-window-quarter.png`, `v2-diagrams-tab.png`, `v2-pipeline.png`.
They show a made-up project.

## Limits
- Fred's share is an estimate from the length of what each role wrote; the app reports it and does not block on it.
- Diagrams made with Archify in 1.x projects are not converted. The team draws them again.
