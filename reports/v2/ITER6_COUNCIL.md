# Iteration 6: the council (2026-12-19)

## What changed (V2-7)
- **Members.** Claude Opus (the architect), Sonnet (the builder) and Haiku (the user's voice) through the team's own sign-in. With
  a Gemini key, Gemini Pro (the sceptic) and Gemini Flash (the pragmatist). Ollama stays possible. It works with Claude alone.
- **A decision.** Each answers alone, then ranks the others' answers without names. Fred, or Mat for the architecture, decides.
- **A real result.** Members see the pictures and the question, not what the team says about them, and vote "good enough" or not. If
  they disagree, each looks again after reading the others' nameless verdicts. A "no" means not proven until the chairman
  gives a reason to overrule it.
- **By itself:** before the architecture is shown for approval, at the hard-part result, at proofs with pictures, and when a
  proof failed 2 times or the full tests 3 times in a row. In that last case new building waits until the council was asked.
- **Cost.** The card shows the estimate first and the real figure after. Above the limit (Settings > Council, $1.00 per question)
  the most expensive members stay out. Everything is in the Usage window under "Council" and in `reports/COUNCIL.md`.
- **Privacy.** Pictures and files go to Google only if that setting is on; it is off. Pictures are made smaller and lose hidden data
  such as the place they were taken.

Code: `app/council.py`, `app/tools_council.py`, `app/brains.py`; gates in `tools_planning.py`, `tools_proof.py`, `session.py`.

## Proof with real models (`spikes/iter6_council.py`)
| Check | Result |
|---|---|
| One decision (one recipe file or many) | 4 of 5 members answered in 78 s; estimated $0.11, real $0.10 |
| One picture: asked for "a calm landscape", given an abstract Windows wallpaper | 4 of 4 say not good enough: "not a landscape". About $0.03, 7 s in the first run and 103 s in the second |
| Mat designs a small app; the test message does not mention the council | He asked it by himself, then changed the design: whole-word ingredient search, clean-up after a failed save, a safer data folder |
| Cards and settings in a real browser (`tests/ui_v2_council.py`) | All checks pass |

Only that question and that Windows picture were sent to Google, in two runs. Pictures in `screens/`:
`v2-council-decision.png`, `v2-council-picture.png`, `v2-council-settings.png` (made-up answers, real window).

## Found by the live runs, and fixed
1. Google was overloaded and Gemini Flash dropped out. The app now tries again for up to 2 minutes in total.
2. Errors from Google were shown as raw code. They are plain sentences now.
3. Mat's decision was cut off at 600 characters. The limit is 2000.
4. Found by the test suite: after Stop, a stopped worker's time kept counting in the Usage window. Fixed.

## Limits
- **Gemini Pro has not answered yet:** the key used is on Google's free tier, which refused the Pro model. It says so on the
  card and the council goes on without it.
- The price for the Gemini names is a guess from a web search on 2026-12-19, because "latest" moves to newer models.
- One picture is not a measure of how well the council judges. The acceptance tests (iterations 9 and 10) will show that.
- The automatic moments at a proof and after repeated failures are covered by tests with made-up answers, not by a live run.
