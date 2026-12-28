---
name: fix-a-gap
description: Takes one technological missing link the onboarding named and sorts it into the kind of fix it needs (a tool they never use, one that exists elsewhere, a missing connector, a task they repeat, a Claude Code rule, a document, a field of work, a code change or a chart), then takes that kind's route with the parts in this plugin. Use when the person says "fix that missing link", "fix missing link 2", "fill that gap" or "how do I close this gap" after one-onboarding named their missing links.
---

# Fix a gap

**Tools:** `Read`, `Bash` and `google-drive` connector.

One missing link at a time: sort it into one kind, say which and why, take that kind's route, then say what changed and what is still open.

A missing link comes from `one-onboarding` step 5 as four things: what the person has, what is missing, where the evidence came from, and the phrase that fills it. If none was named in this conversation, look for the person's seed first, as `../one-onboarding/references/seed.md` says under "Read it": say which seed folder you found and ask before opening its two files. With a yes in this conversation, "fix missing link 2" takes number 2 from it, with its evidence, its source and its gap type. On a no, read nothing and ask which gap they mean and what shows it. If the seed is missing or unreadable, or holds no link with that number, say so in one line and re-identify: ask in one question which gap they mean and what shows it. No evidence, no fix: never invent a gap to fill, and never invent the list.

Some routes below hold only after a yes to question 12 ("Do you build software or keep a code project Claude works in?", in `../one-onboarding/references/question-map.md`). That answer holds for one conversation only: if it was not given in this one and the gap may need such a route, ask it first, in those words.

## 1. Sort it

Read the kinds below and take the one the evidence fits. A link from the seed brings its gap type: take the kind its letter names in the seed's table, and where the letter names two, the one its evidence fits. If the letter is not one of A to G, or the kind it names does not fit the saved evidence, say so in one line and re-identify that gap as for a missing seed: ask which gap they mean and what shows it, then sort it from that. Never route on that letter. Tell the person the kind in one line, with the evidence that put it there. If two or more kinds fit equally, take one action only: ask the person to choose between those routes, naming each. Fix one gap per turn.

## 2. Check the route

Some routes name parts that are not in this folder yet. Each such route has one line that starts with "Pending:". That line is a note to you: tell the person in one plain sentence that the usual tool for this is not in the plugin yet and what you will use instead, with no file name or step number, then take the fallback it names. If they ask for one of those parts by name, say plainly that this plugin does not carry it yet. Never say a pending part is installed, never run it, and never install it or a copy of it from elsewhere in its place. If a bundled skill a route names did not load, say the installation is incomplete and which skill is missing, and stop that route.

Some parts are not bundled at all: this plugin bundles only parts under Apache-2.0 or MIT, as read at the pinned commit, and their licence was not read in this repository. A route that names one has a line that starts with "Hand-off:", also a note to you: when the route says to, tell the person in one plain sentence what this plugin does not do and who does. The person installs such a part themselves if they want it; never install it for them, and never say this plugin carries it.

Search disclosure: before every `find-skills` search, say that the search words go to the skills.sh catalogue and that the search runs with its telemetry setting, `DISABLE_TELEMETRY=1`; wait for a yes, then run every command it uses with `DISABLE_TELEMETRY=1` set. Install nothing without their yes to that one skill.

## 3. Take the route

### Have it, never use it

An installed skill or connector they never used fits one of their headaches. Show them the phrase that starts it and offer to run it now on their own data. Nothing to install.

### Lack it, one exists

A skill or tool already does what they lack. Give the search disclosure in step 2, then run `find-skills` the way `one-onboarding` step 5 does.

### No connector for a tool they use

Their data lives in a tool Claude cannot reach.

Pending: MCP Server Dev and mcp-builder are not in this folder yet (see NOTICES.md); until they are, use `build-connector`.

`build-connector` checks the connector directory first and connects the tool its own way. The person names the tool and does the sign-in; never suggest another vendor.

### A task they repeat, no skill for it

The chat patterns or their answers show a task done by hand again and again.

Pending: Skill Creator is not in this folder yet (see NOTICES.md); until it is, give the search disclosure in step 2 and, after their yes, search first with `find-skills`; use `build-agent` only if the search finds nothing they want and they then say they want one built.

Never promise to build before the search has run and they have said yes to building. `build-agent` writes the skill with its own approval checkpoints.

### A rule Claude Code should follow every time

Only in a code project, after a yes to question 12: something they keep telling Claude in every session, or a check they want run on every edit.

Pending: Hookify is not in this folder yet (see NOTICES.md); until it is, use `claude-automation-recommender`.

It reads the project and recommends hooks and other automations; it changes nothing. Show its recommendation for this gap and leave the writing of the hook to them.

### A document they make by hand

A spreadsheet, a Word document or a PDF they build by hand, again and again, from data Claude can reach.

Use `report-builder` for a recurring spreadsheet report and `proposal-builder` for the proposals or estimates they write for each new job. Both follow the person's output preference from their business profile.

A one-off document, a single proposal or estimate included, has no route in this plugin, and neither has a recurring Word document or PDF that is not a proposal or estimate: leave the gap open, say why in one line, and add what the Hand-off line below says, in plain words.

Hand-off: xlsx, docx and pdf, Anthropic's document skills, are not part of this plugin, and their licence was not read in this repository (see NOTICES.md); the person can install them themselves from Anthropic.

### A field of work Small Business does not cover

The gap is legal, finance, operations or productivity work beyond what Small Business's skills do.

Pending: legal/, finance/, operations/ and productivity/ are not in this folder yet (see NOTICES.md); until they are, use `contract-review` for legal work, `month-end-prep` for finance work and `smb-router` for operations and productivity work.

If the nearest skill does not cover the gap, say so plainly and leave the gap open.

### A code change

Only in a code project, after a yes to question 12: the gap is closed by changing their code.

Pending: test-driven-development and verification-before-completion are not in this folder yet (see NOTICES.md); until they are, make the change with the steps below, and use `claude-automation-recommender` to see where a check could run on every edit.

Show the change you propose and change nothing in their code without their yes to it. Write a check that fails before the change, make the change, run the check and show its output; the gap is closed only when that output shows it passing.

### A chart they publish

A chart they publish that nobody checks before it goes out.

Pending: Chart Contract's licence file is not in this folder yet, so none of Chart Contract is (see NOTICES.md); until it is, use `report-builder`.

`report-builder` recomputes the chart's numbers from their source; compare those with the chart by hand and show each difference. If the source data behind the chart is not available, say so in one line, do not recompute or guess its numbers, and leave the gap open with that reason.

## 4. Close

Say what changed, in one or two lines: what they have now, what is still missing, and the phrase that runs it next time. A route that only recommended or searched did not close the gap: say it is still open and what the next step is. Never say a gap is closed when a step was skipped.

## Rules

- Read only after consent. Ask before every scan or search that leaves this computer.
- Send nothing on the person's behalf, and install nothing without their yes to that one thing.
- Never recommend a vendor; the person names theirs.
- A pending part is never installed, never run and never stood in for by a copy from elsewhere.
- A part that is not bundled is the person's own to install; this plugin never carries it.
