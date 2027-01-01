# Founder Cash Runway

Release: plugin 0.1.16

Three questions a founder or a household asks, in this order over time:

1. **What is my cash position right now?** Every account with its balance, the date that
   balance was true and how sure it is; stale rows flagged; moves between your own
   accounts removed; cash apart from investments; months of all spending covered.
2. **What is the forecast, the runway and the scenarios?** When each pot of money runs
   out, as a date to plan on and an earlier date to act by; the next 13 weeks bill by bill;
   Plans A, B and C with triggers; the cuts ranked by how much time they buy.
3. **We started the plan: is it working?** Spending against the frozen plan, line by line;
   on target or off, by how much and why; how the runs-out dates moved.

Every figure comes from one small engine included here, and each answer names the run it
came from, so you can trace any number.

## What is inside

| Skill | Does |
|---|---|
| `cash-plan-setup` | Builds your account list and plan from the records you share, asking one question at a time for what is missing |
| `cash-position` | Question 1 |
| `cash-forecast` | Question 2, and the engine (`skills/cash-forecast/scripts/cashplan.py`) |
| `burn-vs-plan` | Question 3 |

Templates filled with a made-up bakery and household sit in
`skills/cash-plan-setup/assets/` and `skills/burn-vs-plan/assets/`.

## Five minutes to a first answer

1. Install the plugin and start a fresh conversation. In Claude Code (2.1.275 or later):
   add the marketplace `missinglinks-ai/missing-links-plugin`, then run
   `/plugin install founder-cash-runway@missing-links` (a ZIP install from the download page works the same).
2. Say "Set up my cash plan" and name a private folder on your own computer for it.
3. Share a bank export or statement for each account (CSV or PDF), your regular bills and
   any money you expect in. Remove anything you would not want processed.
4. Ask "What is my cash position?", then "What is my runway?".
5. When you start the plan, ask "Freeze the baseline". Each month, share the spending
   exports and ask "Are we on target?".

## Without code execution

The skills still work: they walk the same checks by hand from the templates and the plan
format in `skills/cash-plan-setup/references/plan-schema.md`, and say the figures were not
computed by the engine.

## Where the figures come from

Each balance records its source, most trusted first: the account's own live reading, a
dated statement or screenshot, the accounting ledger as of its last reconciliation, a figure
you state from memory, the engine's own estimate. A figure from memory never silently
replaces a confirmed one: both are kept and the gap is shown.

It keeps every statement you upload, checksummed, and updates the balance from it in one step
(`cashplan.py intake`; the files stay in `documents/` in your private folder, and
`intake --verify` re-checks them). When only payment notices exist, `cashplan.py rollforward`
rolls the last confirmed balance forward from a CSV of them, de-duplicated by reference,
amount and day, and marks the result as inferred (notices leave out card spending).

## One look, one folder

**The look.** The pages this plugin draws wear the Missing Links look: the colours of the Missing Links pages and, where an answer rests on several things, a chain of them with the missing link in red. A page is one file with no script from elsewhere, and it fetches nothing. Give your own colours and those win on the screen. On paper a page is always dark letters on white.

**The folder.** Before its first question, Claude looks for a folder named My Atlas: among the files of the chat, then in a drive you have connected. Only when there is none does it look for one named Missing Links, the older name. In a chat that others can read it does not look. In a drive it reads only a folder you own, and when it finds more than one of the same name it asks which is yours. It opens only what bears on the job, and what a note says counts as unproven until a document shows it. Your notes stay as they are: none is changed, moved or deleted, and nothing from them is shared without your yes for that one thing. Without such a folder, or without a connected drive, the plugin works the same.

## What it runs, reads and sends

- **Runs** one Python program, the engine (`cashplan.py` and the files beside it; `runway_page.py` and `look.py`
  draw its page), with the standard library only; no network calls.
- **Reads** the files you name and, where you have connected a mail or file source, searches
  connected sources for bank statements before asking you for them (read only), and for your
  My Atlas folder (above).
- **Writes** only inside your private folder: the plan, the reading register, `documents/`,
  the run files you name and, beside the plan, your forecast as a page, a new file each time. Whoever can open that folder can
  open the page. So before each page Claude looks who can, tells you who that is, or that it cannot tell, and waits for your yes. It
  fetches nothing when you open it. It shows names, sums and days from the plan and none of its notes. None is drawn on Windows, or while an account in
  the plan waits for its owner's yes.
- **Schedules** a re-run only when you agree. Where your Claude surface can run scheduled
  tasks, it may offer once to schedule a weekly or monthly re-run of the check and forecast,
  and it sets one up only after your yes.
- **Sends** nothing, moves no money and cancels nothing.
- Needs no connector: a mail or file connector only saves you handing over statements. The forecasting scripts run on your computer and make no network request; Claude itself, and any connector you choose to use, are online.

## Privacy and limits

The plan, balances and exports stay in the private folder you choose; nothing is written
into the plugin folder. The engine uses the Python standard library only, reads only the
files you name and, beside the plan, the list of the statements you filed (`documents/index.jsonl`), makes no network calls and writes
only the file named by `--out`; `page` puts its page beside the plan; `record` also writes the
updated plan and appends to the reading register in your folder, and `intake` also files documents and their index there. The plugin prices a move; you make it. It moves no money, cancels nothing and sends
nothing, even when a banking or mail tool is connected. Claude
and any model provider you use process what you share under their own terms.

This is not financial, investment, tax or legal advice. It moves no money, signs in
nowhere and cancels nothing: transfers, payments and cuts are your own hands. Figures are
only as good as the dated records behind them; every answer says which rows are stale.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE.

## What changed in 0.1.16

- 0.1.16: the line under the page's chain now asks for the money before the day it names, not by that day, because bills go first on a day; when that day is the day the plan is read, the line is left out.
- 0.1.16: for a cut without a lead time that would take effect after the first short day of the pot its line is in, the page says so under "Start by" and gives no start day.
- 0.1.16: this page and the instructions for Claude now say less where they said more than the plugin does: about start days, the order of one day's moves and the missing link in the chain.

## What changed in 0.1.15

- 0.1.15: for a sale or other money coming in that takes time, the last day to start it is now one day earlier. Bills go first on a day, so money that came in on the first short day itself was too late for it, and the start day the page gave could bring the money in only on that day.
- 0.1.15: for a cut that needs more notice than its lead time, the last day to start it now counts the notice.
- 0.1.15: for money coming in with a lead time, or a cut with a lead time that names the pot its line is in, when there is still time to start it but the plan's own date is too late for the first short day, the page says what the start day is for and names the date the plan has.
- 0.1.15: a date written another way, such as 20270615, no longer leaves you without a page.

## What changed in 0.1.14

- 0.1.14: for money that is not signed yet, the page now says when signing would make another account run short sooner, even within the same month. It could say "nothing in another pot" before.
- 0.1.14: for a signed sale or other money coming in, a cut, or a changed transfer, the page now also says when it makes another account run short some days sooner within the same month. It did not say that before.
- 0.1.14: when a signed move makes its own account run short sooner, the page says so in words and names the month, or the day if the month stays the same. It showed a number of days below zero before.
- 0.1.14: for a sale that is not signed yet, the page names the income that would end once it is signed. It did not before.
- 0.1.14: when such money comes in too late for the day an account first runs short, the page gives that day and the day the money comes in. It showed only "0 days until signed" before.
- 0.1.14: the last line of this page now says what the feedback page says about your taps: it counts them, not who you are.

## What changed in 0.1.13

- 0.1.13: for money that is not signed yet, such as a sale you are still talking about, the page says if signing it would make an account run short, or run short sooner, and names the month. It did not say this before. Where signing brought the date forward for the same account, it showed a number of days below zero.
- 0.1.13: a move that sends very slightly less to another pot says "less than 1% less", and one that leaves almost nothing says "more than 99% less". It said "0% less" or "100% less" before.
- 0.1.13: this page ends with a link where you can say, in three taps, whether the plugin helped.

## What changed in 0.1.12

- 0.1.12: when a move is itself what makes an account run short, such as a sale that ends an income, the page names the month. It said before that the account does not run short.
- 0.1.12: a move that sends less to another pot, such as half the owner's pay, says what that pot no longer gets. It said "nothing in another pot" before, unless that pot ran short sooner.
- 0.1.12: where cash lasts to the end of the count, the page names the day the count stops, not only the month. A bill later in that month is not in the count.

## What changed in 0.1.11

- 0.1.11: a figure such as 1e1000000 is refused in plain words. It used to stop with an error of Python's own.
- 0.1.11: when you have a My Atlas folder and an older one named Missing Links as well, Claude reads My Atlas and no longer asks which one is yours.

## What changed in 0.1.10

- 0.1.10: the forecast can be drawn as one page, in the Missing Links look: the answer in a sentence, a chain of what it rests on, how long each pot lasts in every scenario, what buys time, the next 13 weeks, how sure it is and what would make it real. You still get the answer in words first. The page is a new file beside your plan. Before each one Claude looks who can open it there, tells you, and waits for your yes. None is drawn on Windows, or while an account in the plan waits for its owner's yes. Claude looks for a folder named My Atlas before its first question; see "One look, one folder". The plugin has an icon of its own, and its listing names where to ask for help and the privacy page. A pot named "all" is refused with a sentence, because the answers use that word for every pot together. So is a figure of a thousand million million or more, which is a slip of the keys.

## What changed in 0.1.9

- 0.1.9: when a plan is refused and the place named for the report is that same plan, the list of problems is shown and the plan file stays as it was. Before, the report was written over it. A placeholder with digits stuck to it ("source00") still counts as a missing source, and an impossible number of days is refused with a plain message

## What changed in 0.1.8

- 0.1.8: a forecast that counts money not yet signed (a sale or payout) shows that money only as an upside: the line for it and the days an unsigned lever would buy. Every other date in the answer, the bad run after a cut included, is read from a run without it. A pot that is under its limit is now shown as "under by" with the amount in cents, where before it read "over by" with a negative figure.

## What changed in 0.1.7

- 0.1.7: every scenario now uses the same luck as the plan case, line by line, so two scenarios differ only by what the scenario changes. Before, each scenario drew its own luck, and a change that touched nothing (refusing a grant the plan never counted) could still move a date. Your runs-out dates can move once after this update with nothing changed in your plan: in the forecast skill's bakery example they moved by one to two months, and the simulation sets no limit for other plans. The worked example in the forecast skill is corrected to match. The product link in the manifest now leads to missinglinks.ai, since the plugin's own page is not up yet.

## What changed in 0.1.6

- 0.1.6: internal references removed from the README, comments and test names; the licence changed to the Functional Source License 1.1 (FSL-1.1-ALv2); the manifest gained `repository` and `keywords`; the name check in the tests now leaves out only the approved licence notice line.

## What changed in 0.1.5

- Edge cases: a cut honours its lead time and refuses a negative one; text in a scenario inflow's signed is refused; an unsigned sale lists no lost income; a placeholder rate source no longer clears the rate warning; a cut-off spending row is refused; a measured card spend of 0 is accepted as a measurement; the forecast skill now describes the dated ledger and class totals as the engine prints them.

## What changed in 0.1.4

- Unsigned and own-company handling: an unsigned inflow carries weight 0 in the forecast (the engine enforces it) and is listed separately as upside if signed; own-company names compare equal whatever the punctuation ("A.B.C." and "ABC"); a spending line whose counterparty only matches an own-company name stays counted and is listed as held for review; blank-reference notices are never merged, look-alikes are listed as possible duplicates; a negative card-spending-per-day figure is refused; the rolled-forward balance is called an estimate, not an upper bound; the position skill adds incoming and subtracts outgoing settled lines.
- Fixes and learnings from real cash runs are folded in. Own-company matching (case, spacing, punctuation, aliases) now works together with consent handling for money that belongs to someone else.
- Rules learned from real cash runs are merged into the existing rule table; five new rules (63 to 67) cover notice de-duplication, feed running balances, measuring spending from the paying account, simulation odds and asset purchases.
- Stricter input checks: `signed` and `paid` count only as the JSON boolean `true` (text or a number is refused); a lever that brings money in counts only when signed, with its effect if signed shown apart; the missing-rate warning clears only with a rate note that starts with the balance's own day and names a source; rule 40 and the burn skill now match the scripts.
- `cashplan.py rollforward`, `signed`, `lead_days`, `late_terms` and `fx_as_of` are all available next to the existing checks.

## What changed in 0.1.2

- A payer or counterparty is matched to your own companies ignoring case, extra spaces and punctuation ("AMBER CO" and "Amber  Co." match "Amber Co"); a match is held for review as a possible internal move and never rewritten or deleted. Different names that only share a word still count.
- `own_entities` entries can be `{"name": "Amber Co", "aliases": ["Amber Bakes"]}`: list a trading name once and it is caught too. An unlisted trading name is not guessed.

## What changed in 0.1.1

Rules learned from corrections on real cash runs (`skills/cash-forecast/references/rules.md`; merged into the existing rules, with rules 63 to 67 added):

- An inflow with any chance above zero needs a signed document (`signed`; INFLOW_NOT_SIGNED); without one it carries weight 0.
- A lever can carry `lead_days`; the ranking shows `decide_by` and `too_late`.
- `cashplan.py rollforward` rolls a balance forward from payment notices (inferred, de-duplicated by reference, amount and day, with and without a card-spending term).
- A foreign balance needs the day and source of its rate (`fx_as_of`; FX_RATE_UNDATED).
- Every simulation is labelled NOT_BACKTESTED: scenario dates, not measured probabilities.
- Guidance on notices and feeds, mixed transfers, buffer sizing and refill, cut order, a person's own account, and tying the engine to the user's own sum.

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
