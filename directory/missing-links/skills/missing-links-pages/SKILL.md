---
name: missing-links-pages
description: "Use when a Missing Links page or card needs to be shown to the person (their board \"Your missing links, in one place\", a decide card, a storyboard, a review), or when they ask how their pages should look. Builds the page in their own Claude from the kit and the Missing Links design system carried here."
---

# Missing Links pages

**Tools:** `Write` and `storage` connector.

A published page belongs to the account that published it, so pages never travel. What travels is how to make them: this skill carries the page kit and the design system, and the page is built fresh in the person's own Claude.

## What is here

- `assets/kit/`: the page kit's rules. `kit/house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet; `storyboard/pages.json` starts empty and fills with this person's own pages. The kit's build code is in the marketplace edition only (see the README).
- `assets/design-system/`: the Missing Links design system (tokens, components, the card kinds and the guides: cards, the person, the Lattice, the buttons, start here).

## How to build a page

1. Read the person's record first (`look.md` sets how they like things shown; the design system's guide "The person" says how to read it).
2. Write the page's content with the person's own words and the cards from the method (missing-links skill, pack section 11).
3. Build the page from the design system's components (`components/bundle-css.md` holds the stylesheet) and check every card against `DECISION-CARD.md` and `START-PACK.md` yourself. A decide card without the method (rubric, sealed guess, missing link with a done-when) is not shown.
4. Show the built page as an artifact in their account, and write its link into `manifest.json` (`board`) in their record.

Say on the page that the kit's automatic checks did not run; they run in the marketplace edition.

**Which tool does what:** `Write` for the page, and an artifact to show it. The link goes into `manifest.json` through the person's storage connector.

## Where the kit still speaks of its author

The kit was made for its author's own project. Some check messages say "his" and name a Drive folder for the sealed guess; for this person, read those as their own record (`calls/` in the Missing Links folder). Some notes quote the author on why a rule exists. The sample content is fictional. Share a built page only when the person asks, after they confirm who gets it and what it shows.
