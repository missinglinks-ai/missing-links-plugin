---
name: cash-forecast
description: "Required before you answer when the money runs out, how long it lasts, or what a change does to it - and before you change a forecast already on the table. Load it for: how much runway, when do we hit zero, can we last until the payout, what if a client pays late or the grant is refused, give me plan A, B and C, what do we cut first, sell something or cut my pay, and corrections to a forecast under way: a contract is capped, a grant is not signed yet, take something out of the base case, redo it. Gives an even-odds run-out date and an act-by date per pot, the next 13 weeks line by line, Plans A, B and C with triggers and levers ranked by time bought; only signed money counts. Money only. Not for today's balance (cash-position), spending against a frozen plan (burn-vs-plan), or budgets that are not money (usage limits, tokens, time)."
---

# Cash forecast, runway and scenarios

The question: "What is the forecast, the runway, and the scenarios we talked about?" The
point of the forecast is to cut obligations in time, so the answer ends in dated actions,
not just dates.

Every figure in the answer comes from the engine run in this sitting and cites its
`run_id`. Never do runway arithmetic in the chat and never write a new one-off script for
it: hand models drift, disagree with each other and cannot be checked.

Ask at most one question at a time. The first reply fits a phone screen; detail on request.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## 1. Check the plan

The plan lives in the user's private working folder (ask once where). If there is none,
use the cash-plan-setup skill. If the user has fresher exports than the plan, update the
balances and their `as_of` dates first: one consistent set (date of read, cash, books,
burn), never fresh flows on top of an old balance or a flat monthly division on top of
dated flows.

```
python "${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py" check --plan <folder>/plan.json
```

Exit 3 lists refusals. Fix each with the user before forecasting, because a forecast on a
broken plan is confidently wrong:

- UNMAPPED_LINE: a line has no known class. Give it one.
- PAST_DUE_DATED: a dated bill before today is not marked paid. Was it paid (mark it) or is
  it overdue (move it to the real date)?
- UNKNOWN_BALANCE: an account has no balance. Get one; every account must be visible.
- INTERNAL_AS_INFLOW: money from your own company or account counted as income. It is a
  move, not income.

## 2. Run the engine

```
python "${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py" simulate --plan <folder>/plan.json --table --out <folder>/runs/simulate-<date>.json
python "${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py" project  --plan <folder>/plan.json --weeks 13 --table
python "${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py" wealth   --plan <folder>/plan.json
```


- `simulate` runs every scenario (2,000 runs, fixed seed, printed). Each run draws whether
  and when each expected inflow arrives and how far each line with a spread moves. Per
  scenario and pot it gives the chance of going short within 6, 12, 24 and 36 months with a
  95% interval, the first-short month at the 10th, 50th and 90th percentile, cash left at
  each year end, and the levers ranked.
- `project` gives the next 13 weeks as a dated ledger of real obligations, line by line,
  and monthly totals. Never a monthly average: the user needs to see the week the payroll
  and the tax land.
- `wealth` says whether it is CASH or WEALTH that runs out, per pot.

The engine reads the plan; it writes only an `--out` file, and `record` also writes the updated plan and appends the register. Read `references/method.md`
when the user asks how a number was made.

## 3. The answer

If the run carries SHORT_SOON, lead with that pot's first bill it cannot pay (date, amount,
currency) and the gap, from the `project` ledger, before anything else. Otherwise lead with two
sentences: for each pot that runs short, the **even-odds date** (plan on it) and the **early
date** (act by it), and whether cash or wealth runs out. Name the currency on every figure. When
an expected inflow carries the plan, the lead gives two cases side by side: the inflow lands, and it
does not. For the first, say whether a pot runs dry before the money lands and the bridge it needs; an
inflow dated after a pot runs out does not save that pot. An inflow counts only from a signed, binding
document (an unsigned one carries weight 0 and is shown as `upside_if_signed`), with a date range and the days from the account that receives it to the account that pays
the bills. If the user has stated a runway target, give the gap to it in months and money. Then, on
request or below a break:

1. **Runs-out table**: scenario by pot, even-odds month, early month, chance of going short
   within 12 months with its interval.
2. **Next 13 weeks**: the dated lines that matter, especially the lowest point.
3. **Plans A, B and C**. A is the plan as it stands. B and C are what the user does if a
   trigger is hit. Each has a trigger (a number or an event the user can see), a date
   (no later than the early date) and an owner (the person who acts). Build them from the
   ranked levers. A slow lever (a sale, a cash-out against an asset, a notice period) carries
   its decision date: its `act_by` date, or its `decide_by` date when that is earlier (Lead time,
   below). An `act_by` date is not in time when the cut takes effect (`effective_from`) after the first
   short day. Rank levers inside the
   user's own financing limits (for example, no interest-bearing debt), and size the buffer to
   outlast the slowest lever that may be needed.
4. **Levers ranked** by days of runway bought, with any other pot they cost (cutting owner
   pay helps the company and costs the household). A cut shows its `act_by` date (its notice
   before it bites); a sale shows the income lines it ends (`income_lost_lines`). A cut to the
   work that produces an expected inflow names the inflow it puts at risk.
5. **Caveats**: stale rows, open rows and low-likelihood inflows the answer leans on.

Four things decide whether a date can be trusted (rules 36, 38, 43 and 66 in `references/rules.md`):

- **Signed or hoped-for.** An inflow counts only from a signed, binding document
  (`signed`). The engine gives an unsigned inflow weight 0 in the base forecast and lists it,
  with the likelihood the user gave, under `upside_if_signed`: show that line as the upside
  if it is signed. A run made with that money counted feeds only what is shown as an upside: that
  line, and the days an unsigned lever would buy (below). Every other date in the answer, the bad
  run after a cut included, is read from a run without it.
  A sale or payout that is not signed is plan A, never the base. Only the
  JSON boolean `true` counts. A lever that brings money in follows the same rule: unsigned, it buys
  0 days and its effect if signed is shown apart (`days_bought_if_signed`).
- **Lead time.** Give each slow lever a `lead_days`. Quote its `decide_by` date, the last day
  to start it, and say plainly when `too_late` is true: the decision date does not wait for
  news on the inflow. Bills go first on a day, so money has to be in the day before the first
  short day: for a sale or other money coming in, `decide_by` is that day less the lead, less
  one more day. A cut covers the bills of the day it takes effect, so for a cut it is the
  first short day less the lead, or less the notice when that is longer. When
  `plan_date_too_late` is set, there is still time but the plan's own date is too late: give
  `decide_by` together with both days in that field, the first short day and the day the plan
  has the money or the saving.
- **Odds are scenario dates until scored.** Every `simulate` run carries
  `calibration: NOT_BACKTESTED`. Say the dates follow from the ranges in the plan, and do not
  call them measured probabilities.
- **Where the user's own sum disagrees**, print the dated ledger by line name (`project --table`
  prints 13 weeks by default; pass `--weeks` so it covers the month in question), take that
  month's lines, tie their sum to the engine's `monthly_totals` (grouped by class, not by name),
  and name the lines that differ: a stale row, a double count, a bill past its date.

When money is short, rank cuts by what they cost the earning side (nothing-lost first; the
people building the earning business are not a cut), size household, school and family
support by need rather than a flat percentage, and keep a person's own account out of the
dates unless they said yes (show the dates with it left alone). A credit is not cash unless
the same thing is paid by card today. Buying an asset from a pot shortens that pot, even
though total wealth is unchanged.

Grade every figure: engine outputs are `inferred` (computed from the plan), balances keep
their own grade. Never score an unknown as zero.

When the user answers with their own rough sum ("it should be about 60 a month") and it
differs from the engine's month by more than about a tenth, show that month's lines from
`project` beside their figure and name the lines that make the difference. Then fix whichever
is wrong: a line counted twice, a one-off in a recurring base, or the user's memory.

End the figures with: `Figures from engine run <run_id> (seed <seed>, <runs> runs), plan read <date>.`
Then the confidence line and the list (below).

Example opening for the made-up bakery in the plugin's assets (engine run on 4 Jan 2027):

> The bakery runs short around February 2028 on even odds; act by July 2027, the early
> date. Cash runs out, not wealth: the bakery holds none to sell. If sales fall 15%, the
> even-odds date moves to May 2027. Halving owner pay from March carries the bakery past
> the three-year horizon on the plan case, at a cost to the household.

## The page

The forecast can also be one page to look at and to keep. Offer it when there is more than one pot or scenario to compare.

**Draw it only when the person wants it there.** It is a new file beside the plan each time (`plan-1.html`, `plan-2.html`), and
whoever can open the plan's folder can open it. So before each page look who can, also through a synced or a shared folder. Tell
the person who that is, or that you cannot tell, and that the page shows their balances and the names in the plan. Then wait for
their yes to this page. A yes to an earlier one does not count: others may have been let in since.

```
python "${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py" page --plan "<folder>/plan.json" --agreed
```

`--agreed` says that they were told and said yes, and without it nothing is drawn. The engine prints only the page's number. On
Windows no page is drawn, because a new file there is open to everybody the folder lets in: give the forecast in words.

One file, no script in it, nothing fetched: the answer in one sentence, a chain of what it rests on, how long each pot lasts in
every scenario, what buys time, the next 13 weeks, what else the check noticed, how sure it is and what would make it real. The
missing link in the chain is what is short soon (a bill that cannot be paid, a bill that takes a pot below what it always
keeps, or that kept sum itself), or else the one input that would settle most. With the same plan,
seed and runs its dates are those of `simulate`; quote the run id in the page's small print. Add `--tokens <their.css>` to draw it
in the person's own colours; never write colours or styles by hand. Look at the page before you hand it over.

The page shows their balances, and the names the plan gives its pots, accounts, income, bills, moves and cases (a line without a
name goes by its id). Nothing else of the plan's words is on it: not its title, no note, no source, nothing the person said.
Before it goes to somebody else, or into a folder that somebody else can open, go through its names and sums with the person: they
decide. While an account in the plan waits for its owner's yes, no page is drawn: say how many wait, and answer in words. A plan
that `check` refuses gives no page either, and the one sentence that says so names no line.

## When asked to act ("cut my burn", "cancel X", "move money to Y")

The plugin prices a move; the user makes it. Run the engine before answering, even when the
request sounds like an instruction:

1. `check`, then `simulate --table`. If the move is not yet a lever in the plan, add it as a
   scenario change (remove or scale the line from a date) and rerun.
2. Quote, for each candidate move: the **days of runway bought** (`days_bought`), how much of
   the gap it covers and until which date, which pot it helps and which it costs
   (`other_pots_moved`; the day for another pot it makes short sooner, even within the same month, `other_pots_sooner`,
   and for its own pot `first_short_sooner_on`, when `days_bought` is below zero: say that it runs short sooner, never a
   number of days below zero; for a move not yet signed also the month it would then run short,
   `first_short_if_signed`, the pots it would cost once signed, `other_pots_moved_if_signed`, the day for a pot it would
   make short sooner, even within the same month, `other_pots_sooner_if_signed`, the income it would then end,
   `income_lost_lines_if_signed`, and, when the money comes in on or after the day its own pot first runs short, both days,
   `lands_after_short_if_signed`), the run_id, the confidence and the top rows of the sharpen list.
   Money from the user into their company is a loan or capital: name both and let the user
   choose. Paying a bill late is not offered unless the user has said it is acceptable.
3. Hand the action back in plain words: what the user would do, by which date (no later than
   the early date), and what to send you afterwards so the plan reflects it.

Never offer to make the move, cancel a subscription or send mail on the user's behalf, even
when a banking, payment or mail tool is connected. A short note the user can send themselves
may be written in the chat, unsent.

## 4. Rules that keep the forecast honest

Read `references/rules.md` once per sitting; the short form:

- Real obligations line by line, never averages.
- A balance carries its own as-of date; stale rows are named in the answer.
- One consistent set: date of read, cash, books, burn.
- Do not average a base month over one-off items.
- Count the return on idle cash; it is in the plan as `yield_annual`.
- A move between your own accounts or companies is not income.
- Say whether cash or wealth runs out.
- The point is to cut obligations in time: every plan has a date no later than the early date.

## 5. Offer a schedule, once

Where the surface can run scheduled tasks, offer once: "Shall I rerun the check and the
forecast every week and only tell you when a date moves?" If yes, the scheduled prompt
runs `check`, then `simulate --previous <last simulate output> --out <new output>`, and
speaks only when `moved_since_previous` is not empty or a new refusal or stale row appears.
Nothing is scheduled without a yes, and nothing is shipped as a job.

## Sources, in order of trust

Record which source every balance came from (`basis` in the plan) and say it in the answer:

1. `live`: the account's own reading through a connected bank, broker or registry source.
2. `statement`: a dated statement, export or screenshot of that account. Graded `confirmed`.
3. `ledger`: the accounting system's balance, dated at its last reconciliation
   (`reconciled_on`), never today. A ledger is the truth for what an entity has booked, not
   for what a bank holds, and it holds only the entities that keep books in it.
4. `user-stated`: a figure the user gives from memory. Graded `inferred`, with the user's
   own words kept in `words` ("about 60k"). It beats a guess; only a document confirms it.
5. `estimate`: a figure worked out here. Graded `inferred`, and the answer says how.

Before asking the user for a statement, search a connected mail or file source for it
(subject lines with "statement" or "eStatement", the bank's sender, the month). Ask only for
what that search cannot find. A lower source never silently replaces a confirmed reading:
`record` keeps both, shows the gap and exits 3 unless the user says the newer figure is
right (`--replace`).

## Confidence and what would make this real

End every answer with two things, in this order (method: `${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/references/confidence.md`):

1. **Confidence**: high, medium or low, with its one-line reason, read from the engine's
   `confidence` block (rule: low if any account is open or under 60% of the money rests on
   fresh confirmed balances; high at 90% or more; else medium).
2. **What would make this real**: the top rows of the engine's `sharpen` list, largest
   effect first. Each names what is uncertain, the exact document that settles it, how to
   hand it over (upload, paste or connect a source) and how far it moves the runs-out date.

Use connected sources and files already in the working folder first; list only what they
cannot reach. Then ask for the top item in plain words. When a document arrives, record the
reading with `cashplan.py record` (it keeps the dated register in the working folder), rerun,
and show before and after with the new confidence. Never ask for what is already in hand,
and never invent a figure to avoid asking.

Run every engine command as one plain `python ...` line with full paths: no shell
variables, no `&&` or `;` chains, because some surfaces allow only a plain python call.

## Limits

- Not financial, investment or tax advice. A forecast is a model of the user's own records,
  not a promise; tax and legal deadlines need the user's adviser.
- Prices a move; the user makes it. It moves no money, cancels nothing, signs in nowhere
  and sends nothing, and never offers to, even when a banking, payment or mail tool is
  connected: those tools are read only for this job.
- Figures are only as good as the dated records behind them; the answer names stale rows.
- The plan, the runs and every balance stay in the user's private working folder.
