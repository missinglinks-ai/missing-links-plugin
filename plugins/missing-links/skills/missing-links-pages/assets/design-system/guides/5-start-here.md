# Start Here

The one page a founder opens. It walks them through five short steps and ends with one Copy button that carries their setup and the whole text of Missing Links to their own Claude. Projected from the start page's release r5 by `project_start.py`; the exact words and data are in `assets/StartHere/`. Never edit this file: change the release and project again.

## What it must be

- One self-contained HTML file in this system's look (tokens, TopBand, Card, Button, Chip, Field), one screen at a time, swiped or moved with Back and Next; screens without a button of their own still need a visible Next.
- Fonts: this system ships no font files and a shared page loads nothing from outside, so use the font stacks in tokens.json, which end in system fonts.
- It works for anyone it is shared with: no call to Claude, no saved data (no localStorage, no database), no connector, no fetch, no outside font or script. Its only outside act is the clipboard, with a select-and-copy fallback.
- Every tap moves on. Every step can be skipped. Every step has a box for the person's own words.
- No type, no score, no trait about the person. The first guess at their missing link is marked as a guess.

## The screens, in order

1. **What Missing Links is** (`first`, band `k-ml`). Buttons: "Day 1", "Day 3", "Day 7", "Start: five short steps".
2. **The five steps** (`steps`, band `k-setup`). Buttons: "1 · What makes you you Ten taps. They set your cards, your decisions and your follow-up. Done", "2 · What you already have One tap Done", "3 · What you want A few taps, and a first guess at your missing link Done", "4 · Your radar Tap topics. It starts from your first guess. Done", "5 · Your message for Claude One copy, one paste".
3. **Step 1: what makes you you** (`you`, band `k-you`). Buttons: "‹ Back", "Skip ›", "Next: what you have". Own-words box: "In your own words".
4. **Step 2: what you already have** (`have`, band `k-setup`). Buttons: "Skip ›". Own-words box: "In your own words".
5. **Step 3: what you want** (`want`, band `k-ml`). Buttons: "‹ Back", "Skip ›", "Next: your radar", "‹ Do these taps again". Own-words box: "One line is enough".
6. **Step 4: your radar** (`radar`, band `k-opp`). Buttons: "Next: your message". Own-words box: "Rivals, people, tools".
7. **Step 5: your message for Claude** (`message`, band `k-action`). Buttons: "Copy for my Claude".
8. **What happens next** (`next`, band `k-learn`). Buttons: none.
9. **What stays yours** (`yours`, band `k-fyi`). Buttons: none.
10. **What it costs, and what is coming** (`offer`, band `k-opp`). Buttons: none.
11. **What backs it** (`backs`, band `k-learn`). Buttons: none.
12. **Nothing is hidden** (`open`, band `k-done`). Buttons: "Open the whole text".

Use each screen's words from `start-here.json` (`screens[].text`) as written. Each screen's band is the first line of its text, coloured by its `band_class` (rule in `bands.css`). How the message is put together, what Copy does, what Skip does and how the Day story plays are in `rules_from_the_release`, verbatim from the release.

## Step 1, the ten taps

Each is an either-or with two picture tiles. A tap records one line of the setup, in the group its `part` names.

- A card opens with… The picture / The words (sets cards: it sets how every card and reply opens.)
- A card starts from… The big picture / The details (sets cards: it sets what comes first on a card.)
- A reply from your Claude is… One line / The full story (sets cards: it sets how long replies are. Cards stay short.)
- A decision card shows you… One pick / A few to compare (sets decisions: it sets how many options a decision card shows.)
- On a close decision, what leads? Logic and numbers / How it feels, the people (sets decisions: it sets what a decision card leads with: the facts, or the voices.)
- Before a decision, your Claude should… Talk it out with me / Let me think alone first (sets decisions: it sets whether your Claude asks you first, or drafts first.)
- A decision went wrong. Tell me… Straight / Gently, good first (sets decisions: it sets how a miss is told on its check date. Nothing true is left out.)
- A step is done when it is… Good enough, shipped / Polished (sets follow: it sets how many rounds a decision gets before it is called ready.)
- An open step left hanging… Does not bother me / Really gets to me (sets follow: it sets how often open steps come back to you.)
- Your radar should bring… New things / Tried and true (sets radar: it sets what your radar brings first.)

## Steps 2 to 4

- Step 2, one tap: `HAVE` (where most of it lives: In this Claude, OneDrive, Google Drive, Email, Somewhere else, Nothing yet). It sets where their Claude looks first.
- Step 3: `ABOUT` (one thing on their mind), then two or three either-or taps (`TRIED`, then `KNOW` and `MISS`, or `LAST` and `LOOKB`) that sort a first guess into one of six kinds (`KIND`). Show the guess with what their Claude checks first, marked as a guess. Never ask what is in the way before the goal.
- Step 4, the radar: it starts from the first guess and step 3 (`RK`, the six kinds of find), then topics to tap (`TOPICS`, 14 of them), and a box for names to watch.

## Step 5, the one Copy

One button, "Copy for my Claude". It copies the message: the head line, then "My setup" with one line per group (For my cards, For my decisions, For my follow-up, For my radar, For my first missing link, then their own words), then the line on how to begin, then the divider and the whole boot pack word for word. Never a second paste, and never a link that carries only part. Show the message before copying, and "Open the whole text" on the last screen.

## After the steps

The first screen tells the idea as a three-day picture story (Day 1, Day 3, Day 7: `CAPS`). After the steps: what happens next (their Claude says the setup back, then asks before each step; four things are set up, then three checks only on their yes: a daily morning check, a daily radar, a weekly look-back), what stays theirs, what it costs and what is coming (nothing today, and nothing of yours is ever locked; Atlas inside Claude as coming soon), what backs it, and the whole text. Take the words from `start-here.json`; the offer's words must match boot pack section 14.
