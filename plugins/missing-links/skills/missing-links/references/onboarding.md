# Onboarding, spelled out: the start-here journey, run inside the chat

This file is the start-here page (release r5) written as steps your Claude runs in chat. Nobody is sent a page and nobody pastes anything: "set up Missing Links", or `/missing-links:setup` in Claude Code, runs `setup.md`, and its step 1 runs the four tap rounds below. Every tap is a choice card (or a numbered list where cards can't show). Every round has **Skip** and an **In your own words** box, so nobody is boxed in by taps. A skipped round is asked later by your Claude, only when it is needed.

Each line says where it stands: **decided** (the author has said so), **proposed** (built, not yet signed off), or **open** (not decided; the default here is the safe one and is named).

## Round 1 · What makes you you (ten taps) · decided

One question per card, two answers, and a tap moves on. "First thought is fine. No wrong answers." Each answer writes one line into the brand intelligence seed (below), grouped by the part of Missing Links it sets.

| # | Sets | Question | A | B |
|---|---|---|---|---|
| 1 | cards | A card opens with… | The picture | The words |
| 2 | cards | A card starts from… | The big picture | The details |
| 3 | cards | A reply from your Claude is… | One line | The full story |
| 4 | decisions | A decision card shows you… | One pick, and I'll say if not | A few to compare |
| 5 | decisions | On a close decision, what leads? | Logic and numbers | How it feels, the people |
| 6 | decisions | Before a decision, your Claude should… | Talk it out with me first | Let me think alone, then bring a draft |
| 7 | decisions | A decision went wrong. Tell me… | Straight | Gently, good first |
| 8 | follow-up | A step is done when it is… | Good enough, shipped | Polished |
| 9 | follow-up | An open step left hanging… | Does not bother me (remind me on its date) | Really gets to me (name open steps at the start of each chat) |
| 10 | radar | Your radar should bring… | New things first | Tried and true first |

Then show the ten lines back on one card; a tap on a line flips it. Add the box "Anything the taps miss (optional): working preferences, in your own words. Not a test, and you get no type." Say: "Good enough. Using it each day does the rest."

Why one tap asks picture or words: it only sets how a card opens. Matching a "learning style" has almost no evidence behind it (Pashler and others, 2008), so nothing else hangs on it.

## The brand intelligence seed · decided (10 Dec 2026)

The ten lines and the person's own words are the seed. They tune the design system's first layer, "how you like to see things", and every card is checked against them.

- Write the seed to `brand-intelligence/` in the person's Missing Links folder: `seed.md` (the ten lines, grouped by part, plus their own words) and `taps.json` (each question's key and answer). Ingestion reads this folder first (Atlas wave 2, `atlas-setup.md`).
- `me.md` keeps one line pointing to it, never a copy.
- Each time they retune a tap, update the folder; the rubric that checks cards changes with it.

## Round 2 · What you already have (one tap) · decided

"You may already have what you need." One tap: where most of your notes live.

- This Claude (my chats and projects) · OneDrive · Google Drive · Email · Somewhere else · Nothing written down yet
- Or name the place (optional).

The answer is the connector to recommend in `setup.md` step 2: OneDrive means Microsoft 365, Google Drive means Google Drive, email means that mail connector. "This page connects nothing. Your Claude asks before each connection, and reads only what you point to."

## Round 3 · What you want (two to four taps) · decided

1. **One thing on your mind right now:** A choice I am stuck on · A hard talk coming up · Too much on my plate · What to do next.
2. **Have you been here before?** First time · Been here before.
3. If **first time**: "Do you know how to handle it?" I'd be guessing · I know how. If **I know how**: "Then what is missing?" My pieces are scattered · A tool or a skill.
4. If **been here before**: "What happened last time?" It never got done · It got done. If **it got done**: "Looking back on it…" I never checked if it worked · I knew better, and missed it.

The taps give a first guess at the kind of missing link. Say it as a guess, never as a finding:

| Taps | Kind | Said as |
|---|---|---|
| first time, I'd be guessing | knowledge | You don't know how. |
| first time, I know how, scattered | connection | The pieces aren't joined. |
| first time, I know how, a tool | capability | No tool for it. |
| been here, never got done | execution | It never got done. |
| been here, got done, never checked | feedback | Nobody checked the result. |
| been here, got done, knew better | awareness | You knew, but missed it. |

Add "What you want, in your own words (optional)". Ask what number would show they got it; that becomes the first goal in `me.md`.

**No goal after the rounds** (skipped, declined, or "just get it done"): ask one question, "What is the one thing you want to get done?", and name the first link toward the answer. If they skip that too, take the goal from what they have already said, call it a guess, and still give one first link and one useful answer to what they asked. Setup never ends on a blank card.

## Round 4 · Your radar (tap topics) · decided

"Your radar looks for the link that is missing. Each morning, at most three finds. It runs only after your yes."

- **Look for** (one kind of find for each kind of missing link; the first guess is on unless tapped off): how it is done · what joins my pieces · my own rules, when they apply · tools for it · ways to get it done · numbers to check it against.
- **On these topics** (tap any): customers · sales · pricing · marketing · product · fundraising · hiring and team · operations · finance · legal · AI tools · my industry · competitors · people I learn from.
- **Names to watch** (optional, own words).
- Rule shown under it: "A find must bear on something you want, come from a source that opens, and say what it might change."

Write the answers to `watch.md`. The radar schedule reads it.

## Round 5 · Say it back (one tap)

Replace the old "copy, paste" step: show one card with the ten lines, where the notes live, the one thing and its first guess, and the radar. **Right** or **fix**. This card is `setup.md` step 1.

## After the taps · decided unless marked

1. **The plan card**. Offer optional storage, selected reads, boards and schedules one by one. Before they choose storage, name each destination as in "What stays yours" below. Start in chat if declined.
2. **Schedules**, from `missing-links-reconcile/references/declared.json`, each offered word for word for the person to press Schedule:
   - Morning check, daily: says in chat what is due and where the setup differs from this plugin's declared state (new versions arrive through the plugin's own update sync). It changes nothing. The author calls this one the most important.
   - Radar, daily: prepares an `atlas-radar` preview from `watch.md` and the open links; each search runs only after the person approves it. Needs Exa Decisions for scores.
   - Look-back, weekly: what was decided, what got done, what is next.
3. **First link.** Find one missing link from what they shared. Offer radar only on request when supported, with each search separately approved. Otherwise continue in text.
4. **Reports**: when something breaks, offer a draft in chat; its delivery follows `report.md`.
5. **What it costs**, said once, at the moment it matters, never as a sales line. Nothing today. Nothing of yours is ever locked. While the page is open: new releases and kept in step (each fix on their yes). If it cannot be opened: nothing is deleted or locked; updates stop and the setup drifts.
6. **Coming soon, said once when they meet the gap it fills:** Atlas inside Claude (Lens, Money, Health). "Not ready yet. No date and no price." Ask what they would need from it. The Atlas app for the computer exists today, a separate product with a price of its own (missinglinks.ai/atlas): speak of it when they ask about Atlas, and never as something they need. "Don't mention it" stops both.

## What stays yours (say this before round 1; in setup, after its Start step)

- You can stay in chat and save nothing. To keep a record, you choose where: your own storage, such as Google Drive or OneDrive, or your private space on the Missing Links service, which Missing Links hosts on Microsoft Azure in Singapore.
- When Claude calls the Missing Links service, the service receives the information in that request. It stores the items you choose to save. Details and deletion: https://missinglinks.ai/privacy.
- Your notes are read where they are, never edited, never moved.
- Nothing is sent, shared, bought or connected without your yes.
- Feedback is optional: the chat drafts a report and shows it, and nothing goes to Missing Links support without your yes to its exact words, its route and, for email, its subject (`report.md`).
- Stop any time: disconnect the service or uninstall the plugin. Your saved work stays until you choose to delete it: your hosted space with `space_delete` (or ask Missing Links support), and the "Missing Links" folder in your own storage if you made one (nothing else). To delete your reports, ask Missing Links support (missinglinks.ai/support) to delete the reports it received, and delete from your own mail any report you sent from it and any report draft still waiting there; delete the files in a "Missing Links · reports" folder made by an earlier version too, since anyone it, a lane in it or a single file in it was shared with can still open what is there until each of those shares is stopped or the files are deleted.

## Sources

Start-here r5 (9 Dec 2026, register release r5); setup-flow storyboard r2 (10 Dec 2026): "Stays: the taps, radar, schedules, reports, offer. Goes: the paste, the page check, invite-on-pay." Hindsight: Fischhoff 1975. Plans with when and where: Gollwitzer and Sheeran 2006. The six kinds, the taps and the radar are the author's own and untested.
