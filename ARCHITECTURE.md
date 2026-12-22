(Only this section is new. The rest of ARCHITECTURE.md is unchanged.)

## New work: Ideas inbox (CR-14, REQ-31)
The existing "Requested features" list becomes the ideas inbox. There is no second list (council d41c4e4c).
- **Store.** Same file, `feature-requests.json` in the data folder (outside every project, never published), same module `app/features.py`, plus `schema_version`. Each item gains `target` (`"ai-team-lite"`, a stable project id, or `"new"`), `challenge` ({recommendation: do it / simpler alternative / drop, text}) and `outcome_ref` (the project or CR created from it; a dead link is shown as "no longer exists"). Projects get a stable id kept in their `.aiteam/` folder (created on first use), so renaming a project is harmless.
- **One writer.** Only the server writes the file: one lock around load-change-save, then an atomic save (a temp file, then replace). Fred's `record_idea_review` tool goes through the same functions.
- **Statuses.** `inbox`, `reviewed`, `acted`, `not-now`, `dropped` (with a reason; Drop asks for confirmation). Old values are mapped once after a backup copy of the file is saved: new -> inbox, approved/planned/built -> acted, rejected -> dropped.
- **Adding.** The add box gets a "For:" picker: AI Team Lite, each existing project, or New project. Empty titles are refused. Duplicates are refused when the trimmed, lowercased title matches an existing item for the same target, including dropped ones. Feedback and GitHub imports keep working, with source feedback/imported and target AI Team Lite. A "Mine / Feedback" filter keeps them apart, and feedback is only reviewed once the owner chooses to. Dropping an idea does not close its GitHub issue.
- **Review.** A Review button opens a separate "Ideas" chat (not the setup chat, not a project) with Fred, one idea at a time. Fred runs the challenge checklist and saves the result on the item with `record_idea_review(id, recommendation, text)`, which rejects unknown ids and values. No plan usage is spent until Review is pressed.
- **Act on it.** New project: the normal new-project step, with the Problem card pre-filled from the idea and the challenge; the owner still confirms it. Existing project or AI Team Lite: a change request card opens in that project. A target whose project was deleted shows "project not found" with a re-link picker, and never falls back to AI Team Lite on its own.
- **REQ-30 link.** Before Fred proposes ideas after an iteration, he skips any that match a dropped inbox item for that project.
- **Window.** The page is renamed "Ideas". Each row shows the target, the source, the status and Fred's recommendation, with filters by target, status and Mine / Feedback.
- **Not in this change:** Telegram capture (the owner will design it later), the per-project parked list, and syncing statuses back to GitHub issues.

## Decisions
| Topic | Decision | Why |
|---|---|---|
| Storage | Extend the existing feature-requests.json in the data folder (target, challenge, outcome_ref, schema_version) | One list of things to build, no second copy (council: Opus, Sonnet, Haiku). |
| Safe saving | Only the server writes the file, behind one lock, with atomic saves | The window and Fred's tool must not overwrite each other. |
| Project link | A stable project id, not the folder name | Renaming a project does not break its ideas. A deleted project asks you to re-link. |
| Statuses | inbox / reviewed / acted / not-now / dropped; old values mapped once after a backup | 'approved' would otherwise mean two things. |
| Review | A separate 'Ideas' chat, one idea at a time, with the result saved on the idea | Keeps setup talk clean, and spends plan usage only when you press Review. |
| Telegram | Out of this change | You will design phone capture later. |
