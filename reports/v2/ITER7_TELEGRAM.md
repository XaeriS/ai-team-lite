# Iteration 7: Telegram that works (V2-8)

## What was wrong
- A message that failed to send was dropped, without a second try.
- Closing the app told the phone "Answered at the PC" for every open card.
- After a restart the app had forgotten its cards: their buttons did nothing.
- After a long outage it could take two minutes before the app listened to the phone again.
- A cut connection at the wrong moment could stop the listening until the next start.
- Disconnecting the phone and linking it again at once left the app deaf.

## What it does now
- What the phone should show is saved in the project (`.aiteam/phone.json`) and sent until it gets through. Waits are 2, 4, 8, 16
  and then 30 seconds, never longer.
- After a restart, an approval that can still be answered is sent again with a new link. The old message says it moved, and its
  button does too. The same happens when a step is restarted and asks again.
- A card answered at the PC before it was sent is not sent any more.
- Only what needs the owner rings the phone: cards, stuck, limit or sign-in, and finished (when the next step is the owner's).
  "Work continues" changes the earlier message.
- High-risk actions stay at the PC by default, also for a button sent before that setting was switched off.
- Settings > Setup & connections says what is waiting and why (`screens/v2-phone-waiting.png`).

Code: `app/telegram.py`, `app/phone_outbox.py`; events from `session_approvals.py`, `engine*.py`, `tools_building.py`, `routes_work.py`.

## Proof (`spikes/iter7_phone.py`)
The real app in its own process, with a stand-in for Telegram on the same PC and real network calls.

| Check | Result |
|---|---|
| App closed normally, then killed, with a card open | The card came again about 1 s after each start; the old message and the old button said it moved |
| Old buttons | Approved nothing; the new button approved exactly that action |
| Telegram unreachable for 60 s | Everything waiting arrived 10 s after it came back, nothing twice; a card answered meanwhile was not sent |

Tests: `tests/test_v2_phone.py`. Full suite: 859 passed, 8 skipped, 0 failed. The phone-card test that failed since iteration 2
expected long commands to be cut; since finding F-17 they are shown whole up to 1500 characters, so the test was corrected.

## Limits
- **Not tried with the real Telegram and a real phone yet.**
- Only approvals can be answered after a restart (V2-6), for a day. A question, plan or architecture card is closed on the phone
  with a plain line, and Fred has to ask again.
- If the connection breaks just after Telegram took a message, it can arrive twice. Either button works, once.
- 1.x and 2.0 need their own bot: Telegram lets only one program listen to a bot. The app says so if they share one.
