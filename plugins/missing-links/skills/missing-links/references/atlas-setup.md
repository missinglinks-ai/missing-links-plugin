# Set up Atlas on the person's own computer

**Optional.** Missing Links works without Atlas. Atlas is a separate, paid product: the desktop app and its licence come from https://missinglinks.ai/atlas, which says what it costs and which computers it runs on. Never offer it as something Missing Links needs. When someone asks for it, say that in your first answer and ask whether they already have both. If not, give them that page and carry on without Atlas until they do, with their record where they chose it or in the chat. Whether to buy it is theirs alone.

This is the same setup the author has on his own computer: the Atlas desktop app holds the Library, its own connector gives Claude the Library, and the Library is filled in waves. Run it as step 2b of `setup.md`, after storage and before the plan card.

The plugin cannot carry the Atlas connector itself. The connector is a program on that one computer with a sign-in made for it, and the Atlas app writes it when the person presses **Connect**. So this file holds the steps, and `missing-links-reconcile` holds the test: for a person who set Atlas up, if it is missing, the reconcile says so and stops the jobs that read their Atlas Library.

Where this works: the Claude desktop app (Connect writes its settings), Claude Code and Cowork on the same computer. Claude on the web and on phones cannot reach a program on the computer. There, use the Missing Links connector, and say once that the full setup needs the desktop app.

## The steps

| Step | Who | What | Test |
|---|---|---|---|
| A1 Look | Claude | Is an `atlas` connector in this chat's tools (`atlas_index`, `atlas_search`)? If yes, skip to A5. | tool list |
| A2 Install | the person | Install the Atlas desktop app on their computer from https://missinglinks.ai/atlas. Claude gives the steps; it cannot install anything. | the app opens |
| A3 Licence | the person | Enter the licence in the app (its key comes with the purchase on that page). Make a new, empty Library. Name its folder exactly as the app shows it (one earlier setup was blocked by a lower-case folder name). | the app shows the Library as ready |
| A4 Connect | the person | In the Atlas app, press **Connect** for Claude. The app adds its own `atlas` connector to Claude's settings (and, for Claude Code, a marked "look in Atlas first" block in its own rules file; it never opens their CLAUDE.md). Restart Claude. | `atlas_index` answers in a new chat |
| A5 Read first | Claude | Call `atlas_index` once. From now on search Atlas with `atlas_search` before asking the person anything about themselves. | the index lists rules and skills |
| A6 Skills | Claude, on the plan card's yes | Place this plugin's method skills into the Library's own skills folder (`.agents/skills/<name>/`) with `atlas_write_instructions`, word for word, and write `order.txt`. Skills are never ingested as sources; Atlas refuses a skills folder under sources, and refuses scripts, so a skill whose code matters carries it inside SKILL.md. | `atlas_index` lists them in order |
| A7 Waves | Claude, on the plan card's yes | The plan card carries the one-line promise from `atlas-library.md` (no extra tap). Fill the Library in waves, in this order, each checked before the next: (1) the seed: Atlas's own manual; (2) the person's brand intelligence folder (`brand-intelligence/`, from `onboarding.md`), read first so it shapes everything after; (3) their declared setup (`manifest.json`, `sources.md`); (4) about two weeks of recent records from the folders they named; (5) their principles, then the rest of the pile. Never one pile of thousands of files. Split any file over 48 KB before it goes in (a bigger file stalled saves once). | each wave's count matches what was read; spot-search three items |
| A8 Record | Claude | Write the Atlas state into `manifest.json` (`atlas: { connected, library_ready, skills_placed, waves_done }`) and the tap count into the log. | the reconcile reads it |

## Rules

- Read only what the person pointed to. Nothing is sent, shared or bought without their yes.
- The Library and its licence are the person's own. Never sign it in to someone else's account.
- If a wave fails, stop that wave, name what was not done, and file an incident report if reports are on (`report.md`).

## Not decided yet (say so, never guess)

- Whether the Missing Links connector will read the person's own Atlas (pairing over a relay is asked of the Atlas team). Until it does, the local `atlas` connector is the way Claude reads the Library.
- Earlier (9 Dec) Atlas was to be shown as "coming soon" to founders; this file follows the later direction that setup installs it.
