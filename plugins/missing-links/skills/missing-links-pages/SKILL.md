---
name: missing-links-pages
description: Use when a Missing Links page or card needs to be shown to the person (their board "Your missing links, in one place", a decide card, a storyboard, a review), or when they ask how their pages should look. Builds the page in their own Claude from the kit and the Missing Links design system carried here.
---

# Missing Links pages

**Tools:** `Write`, `Bash` and `storage` connector.

A published page belongs to the account that published it, so pages never travel. What travels is how to make them: this skill carries the page kit and the design system, and the page is built fresh in the person's own Claude.

## What is here

- `assets/kit/`: the page kit. `storyboard/build.js` builds a page from one content file and runs every check (`kit/house-kit/check.js`, `atlas-fit/fit-check.js`); `storyboard/compose.js` builds one from a list of cards; `storyboard/starter-content.js` is the blank to fill. `kit/house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet. `storyboard/pages.json` starts empty: it fills with this person's own pages.
- `assets/kit-tools/`: two helpers the kit's notes name.
- `assets/design-system/`: the Missing Links design system (tokens, components, the card kinds and the guides: cards, the person, the Lattice, the buttons, start here).

## How to build a page

1. Read the person's record first (`look.md` sets how they like things shown; the design system's guide "The person" says how to read it).
2. Write the content file from `starter-content.js`, with the person's own words and the cards from the method (missing-links skill, pack section 11).
3. Run `node ${CLAUDE_SKILL_DIR}/assets/kit/storyboard/build.js build <content.js> <out.html>`. A failed check is a stop: fix the card and build again. The decide-card checks refuse a card without the method (rubric, sealed guess, missing link with a done-when). The look checks open the page in a browser through the `playwright` library, which many computers do not have. `BUILD NOT CHECKED` means that no browser opened for a look check, and it names which: the checks of the content passed, but the look of the page is not checked in full, so do not show it yet. Build again where there is a browser. Where there is none, stop here: tell the person that the page is written and that its look could not be checked, and install nothing without their yes.
4. Show the page that passed as an artifact in their account, and write its link into `manifest.json` (`board`) in their record.

Where code cannot run, build the page by hand from the design system's components and say that the checks did not run.

**Which tool does what:** `Write` for the content file, `Bash` to run the build with `node`, and an artifact to show the page. The link goes into `manifest.json` through the person's storage connector.

## Where the kit still speaks of its author

The kit was made for its author's own project. Some check messages say "his" and name a Drive folder for the sealed guess; for this person, read those as their own record (`calls/` in the Missing Links folder). Some notes quote the author on why a rule exists. The sample content is fictional. Share a built page only when the person asks, after they confirm who gets it and what it shows.
