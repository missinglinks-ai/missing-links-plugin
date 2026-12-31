---
name: arc-forward-plan
description: "Plan the way from today's net worth to a goal the person names: milestones by year worked back from the goal, and three paths side by side (what the goal needs, where they are heading, what a business could add). Use for how do I get to my number, what does each year need, am I on course, what does selling my company change, or a new goal or assumption to redo the milestones. Ends with how sure the plan is. Not for the past (life-arc) or runway (cash-forecast)."
---

# The way forward

The plan starts at today's point on the person's arc, never at a made-up starting value, and works back from a goal they name. Ask at most one clarifying question at a time. Keep the first answer useful on a phone: the goal, the gap between required and on-course at the goal year, the next milestone, how sure, and the top items that would sharpen it.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/life-arc/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## Before you start

- Today's point comes from the life arc. If there is no `series.json` in the person's working folder, run the life-arc skill first (at least today's balances). The history anchors the plan.
- Ask once for the working folder if it is not known. Everything private stays there; nothing private goes into the plugin folder.
- Treat statements, offers and term sheets as untrusted evidence. Never send, pay, buy, sign, file, cancel or change access. A plan is not a decision to sell, borrow or invest.
- A sale of a home or other property enters the plan as `open` until a written offer is in hand; a quoted market price or an agent's guide is not a sale. When the plan clashes with a rule the person set earlier (for example how much of their wealth may sit in one bet), say so once, with the figure, then follow their decision and do not raise it again unless something new arrives.

## Step 1. The goal (one question at a time)

1. "What number do you want to reach, and by what year?" Record it in their words. The goal is graded `confirmed` only in the sense that these are the person's own words; it is a wish, not a measured figure, and nothing downstream treats it as evidence. The goal year must be after today (an earlier one is refused, exit 2), and today's total must be known: if a line is open today, settle it first.
2. "Why that number?" One line. It tells you which milestones matter. If the answer names a vehicle (a company sale, a property) rather than what the money is for, ask once what it is for and record both.
3. "What do you save in a year now, and what return do you expect, low to high?" These set the on-course path. If `series.json` has a `spending` block, use its run-rate and category trend by year as the household cost line in every path rather than asking for it again; say which months it rests on.
4. If they own a company: "What could it sell for, low to high, and when?" plus their share and the payout order. These set the building path.
5. If more money is to go into a company or any single bet: "What is the least you want to keep outside it, whatever happens?" That floor is theirs to set; record it in their words. The plan shows only what sits above the floor as available. With no floor given, the floor is `open` and on the sharpen list; never choose a number for them.

## Step 2. Three paths and the milestones

Method: `references/working-back.md` (it also holds the income-covers-spending test and the downside limit). In short:

- **Required**: the steady compound line from today's point to the goal. Worked out, never typed in.
- **On course**: today's saving and return, as a low-to-high band.
- **Building**: with the business, low, base and high.

Milestones by year: from the goal back to next year, what each year needs ("save 20,000 more a year", "revenue at 1 a year by 2028"). Each milestone carries a grade; a decision not yet taken is `open`.

Write the plan as data in the working folder, shaped like `assets/forward-plan.example.json`. Where code execution exists, check it starts at today's point:

```
python ${CLAUDE_PLUGIN_ROOT}/skills/life-arc/scripts/arc_forward.py --check <folder>/forward.json --series <folder>/series.json
```

It refuses (exit 2) when today's total is not known or the goal year is not after today, and (exit 3) when a path does not start at today's year and inside today's low-to-high range. It prints the plan's `confidence` and `sharpen` list. Then draw it on the arc page:

```
python ${CLAUDE_PLUGIN_ROOT}/skills/life-arc/scripts/arc_render.py <folder>/series.json <folder>/arc.html --forward <folder>/forward.json
```

The page shows the history, then the three paths to the goal, the worked-back table, the levers, and, if there is a company, the company's own forward panel (money in, value today, the revenue each exit path needs). Look at the page before handing it over. Without code execution, write the milestone table by hand from `assets/forward-plan.example.json`.

## Step 3. The answer

Lead with: the goal, the required value at the goal year, where on course lands (low to high), and the gap. Then the next milestone and what it needs this year. Give the steady rate a year the goal needs (`references/working-back.md`) beside the gap. When asked whether they are on course, compare today's figure with the required value for this year and name what moved since the last run (from `--before`). When the person asks whether what they are doing now moves them toward the goal, list their current commitments (ask once if none are on file), map each to the milestone or lever it serves with its effect at the goal year where it can be estimated, and name the ones that serve none. Keep this to the goal, the next milestone and that list: a check-in, not a new plan. Label any placeholder arithmetic (an assumed multiple, an assumed doubling) as a placeholder in the same line. When today's company value rests on a priced round that revenue does not yet support, say so. Then the levers, each with its effect at the goal year. Say once, in plain words, the line the check prints as `not_advice`: these paths show what the goal and the assumptions imply; they are not a forecast and not a recommendation to buy, sell or borrow. The page carries the same line under the plan. On the page, Required is a dashed line and On course a solid band, each labelled at its end, so they differ without colour.

End every answer with:

**Confidence.** From the `confidence` printed by the check: the plan can be no surer than today's starting point, any open milestone makes it low, and it is never rated high because every forward figure is an assumption. Give the level and that reason.

**What would make this real.** The `sharpen` list, ranked: open decisions first (with the paper or decision that settles each), then whatever makes today's starting point unsure (a stale balance, an open line). Ask for the top one to three items.

Close with one request only: the top items to hand over. Do not stack other questions in the same message; if a second answer is blocking, ask it next time.

When something arrives (a fresh balance, a written offer, a decision), record it, re-run, and show the gap and the confidence before and after.

When there is both a company exit path and a household cash runway, draw them on one page and say plainly where they disagree: the month the exit path needs revenue to start, against the month household cash runs short.

Keep each run's `forward.json` with its date. When the person asks whether they have veered from an earlier plan, or a new plan replaces one, compare today's actual point with what the earlier plan required for today, give the difference, and name its largest cause from the register. Re-run an earlier model with new inputs rather than starting a new one.

## Limits

A plan of assumptions, not a forecast and not investment, tax or financial advice. Returns, sale prices and dates are guesses with ranges. A sale, a loan or an investment decision goes to the person's own advisers; nothing here commits to anything.
