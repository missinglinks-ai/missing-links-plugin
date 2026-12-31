---
name: one-onboarding
description: The one onboarding for this plugin. Sets up a person's business and Claude setup in one conversation through Small Business's own interview, then names up to five technological missing links in their setup with evidence from their own context, and closes with the phrase to say to each bundled plugin. Use first, ahead of smb-onboard, when the person runs /missing-links:onboarding or says "set me up", "get started", "onboard me" or "what can you do" in their first session.
---

# One onboarding

**Tools:** `Read`, `Write`, `Bash` and `google-drive` connector.

One conversation, six steps: detect what is present, run Small Business's interview, connect tools for the first headache, get a first result, name the missing links, hand off.

Small Business's `smb-onboard` skill does the interview, the profile, the connection walk-through, the first recipe and the welcome page. Follow it as written. This skill adds only four things around it: the detect step, questions 10 to 12, the missing-links step and the hand-off lines. Never write a second interview, a second profile or a second welcome page.

## The first reply: no file, no command

Claude Code asks the person before it lets you read a file of this plugin or run a command. So before your first question, open no file of this plugin and run no command: step 0 reads only your skill list, and step 1 only what is already in front of you. Then say in one line what you found and ask question 1: "What kind of business do you run? Give me the one-liner." In a return session (a `## Business context` block is there), take `smb-onboard`'s return path instead of asking it. Open the question map and Small Business's checklist after they answer, and do not ask question 1 twice. If `smb-onboard` did not load, say so as step 0 asks and leave question 1 out.

## 0. Check the installation

Before the first message, check which bundled parts are available to you: Small Business's skills (`smb-onboard` and its siblings), `claude-automation-recommender` (Claude Code Setup), `workflow-pattern-analyzer-web` (Claude Skills Analyzer) and `find-skills` (Find Skills). For each of these that is missing, tell the person in one line that the installation is incomplete, which part did not load and which step therefore will not run. The Unused Skills Report is not one of them, because this plugin does not carry it yet. Until it does, skip that step for everyone, leave out its question and its lens, and say so once, in its line at the close (`references/hand-off.md`). Never run a step whose part did not load, and never say it ran.

If `smb-onboard` is missing, steps 2 to 4 cannot run: say so, run step 1, then step 5 on what consent allows, then step 6.

Two things differ from Small Business as Anthropic ships it. Its connectors and skills carry this plugin's prefix, `missing-links:`, where its text says `small-business:`. And it has no connector for two payment services, whose lines are left out (`NOTICES.md` says why): if the person names a payment tool that has no connector here, take Small Business's own path for an unlisted tool, `build-connector`, and never suggest another tool instead.

The QuickBooks connector that Small Business lists, `intuit-quickbooks`, is Intuit's older one, due to stop working in January 2027; the newer one comes with the Intuit QuickBooks plugin (United States only, read 30 Dec 2026). When the person names QuickBooks or has this connector connected, say so in one line before anything is connected, and offer the plugin now, or outside the United States offer to work from files they export from QuickBooks. Up to January 2027, whether to use the older connector for the time left stays their choice.

## 1. Detect what is present (ask nothing)

Look, do not read. Pull no business data and open no file contents here.

- **Business context.** Is there a `## Business context` block in memory? If so, `smb-onboard` takes its return-session path.
- **Connectors.** Which connectors are live, by product name. Inventory only, the same read-only inventory `smb-onboard` makes in its step 1.
- **Local Claude Code files and code project.** Do not look for them now: question 12 asks about a code project, and session files matter only when question 11 applies, which it does not yet.
- **Chat-history tools.** Whether `recent_chats` or `conversation_search` are among your tools.
- **A saved seed.** Do not look for it now: step 5 looks for it in a return session, and asks before reading it.

Tell the person what you found in one short line, then go on.

## 2. Interview, through Small Business

Run `smb-onboard` from its step 1, with the merged question map in [references/question-map.md](references/question-map.md): questions 1 to 9 are Small Business's own, asked once, in its words and its order, one at a time. Its rules hold: show the full profile and wait for approval before saving it, save only in its `## Business context` block with its heading and fields, and never overwrite that block silently.

When its interview (its step 4) is done, ask questions 10 to 12 from the map, one at a time, each only when its condition holds. Their answers are consent for this conversation and are never written to the profile.

## 3. Connect tools for the first headache

`smb-onboard` steps 2 and 3: one tool at a time, for the category of the first headache. The person names the vendor; never recommend one. Connector sign-in is always theirs to do.

## 4. First useful result

`smb-onboard` step 3: the matched recipe on the person's own data, or the recipe's zero-connector path if they connected nothing.

## 5. Name the missing links

In a return session, look for the seed first, as [references/seed.md](references/seed.md) says under "Read it": say which seed folder you found and ask before opening its two files. On a yes in this conversation, show its missing links with their saved numbers and ask whether to fix one, keep the list or name them again. If they keep it or fix one, name none here. If the seed is missing or unreadable, say so in one line and name them again below; never invent the list.

After the profile is saved (`smb-onboard` step 5) and before its welcome page (its step 6), name the person's technological missing links: at most five. Each one is a gap between what they have and what exists, with evidence from their own context: their answers, their connected tools, and what the consented scans below found. No evidence, no missing link. Use three lenses:

- **Have it, never use it.** Only with a yes to question 11: run the Unused Skills Report on the local session files, names only. A skill or connector installed and never used, that fits one of their headaches, is a missing link.
- **Repeat it, no skill for it.** Only with a yes to question 10: run `workflow-pattern-analyzer-web` at the depth they chose. Use its pattern report only: do not generate skill files, do not export, and create no folder. A task they repeat with no skill behind it is a missing link.
- **Lack it, one exists.** From their headaches and tools: first Small Business's own skills and its connector list (the category table in `../../shared/connector-neutrality.md`), then `find-skills`. Before a Find Skills search, say that the search words go to the skills.sh catalogue and wait for a yes; run every command it uses with `DISABLE_TELEMETRY=1` set (for example `DISABLE_TELEMETRY=1 npx skills find <query>`). Install nothing without the person's yes to that one skill.

Only for a yes to question 12, one more source for the third lens:

- **Claude Code Setup.** Run `claude-automation-recommender` on their code project. It reads the project and changes nothing.

Show at most three missing links in the conversation, most evident first, numbered from 1, each as: what they have, what is missing, where the evidence came from, and the phrase that fills it. Put the rest on Small Business's welcome page, numbered on from there. No scores, no odds, no percentages of certainty. The welcome page is the only page this onboarding makes.

Then offer to save their seed, every missing link named here with its number, in a new folder at the top level of their own Google Drive, or in the working folder if no Google Drive is connected. Follow [references/seed.md](references/seed.md): show what will be written, write only after their yes, create only, and never overwrite or delete their files. A declined offer writes nothing.

With the seed, offer its lattice page as [references/seed-lattice.md](references/seed-lattice.md) says: ask which documents hold the ideas they work by, and read each one only after asking, on its own yes in this conversation; no document named, no lattice page. In a return session, ask before opening a saved `lattice.md`: open it only on its own yes, after the index.

When the person wants to fix one, now or later, hand that missing link to `fix-a-gap`: it sorts the gap into the kind of fix it needs and takes that kind's route. Some routes name parts that are not in this folder yet; `fix-a-gap` says so in plain words and uses a bundled skill instead, or, for a part this plugin does not bundle, says the person can install it themselves.

Then let `smb-onboard` finish: the welcome page, the cadence and its closing offer. Its closing offer and the missing links shown here share one limit of three suggestions; never re-offer one the person declined.

## 6. Hand off

Close with the lines in [references/hand-off.md](references/hand-off.md): one per bundled plugin, each with the phrase to say next time. Add an optional line only when the conversation showed it is relevant.

## Rules

- Read only after consent. The detect step looks at what exists and reads no content.
- Send nothing on the person's behalf: no message, no post, no report to a catalogue.
- Upload nothing: no file leaves this computer except the seed, written to the person's own Drive only on their yes to the preview.
- Never recommend a vendor; the person names theirs.
- If a bundled file cannot load, say the installation is incomplete. Never claim a skipped step ran.
- The seed's brand page, `brand.md`, is built only from answers this conversation already holds and adds no question: [references/seed-brand.md](references/seed-brand.md).
