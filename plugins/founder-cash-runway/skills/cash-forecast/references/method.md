# How the engine computes each number

`cashplan.py` is the entry point; `burn.py` (baseline, actuals, variance), `confidence.py`
(confidence, sharpen, record, status) and `runway_page.py` (page) sit beside it. Standard library only. Money is exact decimal arithmetic. Every
JSON output carries `run_id`, `inputs_sha256` (a hash of the files read) and `generated_at`; the page prints
the run id, the seed, the number of runs and the day the plan was read.
Exit codes: 0 ok, 2 the input cannot be read, 3 a check refused the input (`page` ends with 2 for both).

## Subcommands

| Command | Reads | Gives |
|---|---|---|
| `check` | plan | Refusals and warnings |
| `position` | plan | Account table, cash by pot, wealth apart, buffer tiers |
| `project` | plan | 13-week dated ledger, monthly totals, month-end cash, plan-case first-short month |
| `simulate` | plan, optional previous run | Per scenario and pot: odds of going short, first-short percentiles, year-end cash, levers ranked, dates moved since the previous run |
| `page` | plan, `--agreed`, optional file with the person's colours | The forecast as one HTML page beside the plan, a new file each time (`plan-1.html`); in place of the JSON its number is printed. `--agreed` says that the person was told who can open that folder, or that it cannot be told, and said yes to this page; without it none is drawn, and on Windows none either. On it: the dates `simulate` gives for the same seed and runs, the next 13 weeks, and the run id in its small print. No page while an account has `consent: "pending"`, or for a plan that `check` refuses: one sentence on stderr says so and names no line (exit code 2) |
| `wealth` | plan | Wealth accounts net of sale costs; whether cash or wealth runs out |
| `sharpen` | plan | Confidence, and every inferred, open or stale input ranked by how far it moves a runs-out date |
| `status` | plan, optional register | The mirror: each reading's age against its limit, confidence, top of the sharpen list |
| `record` | plan, register | Record one account reading; writes the updated plan (`--out`), appends the register, shows before and after |
| `rollforward` | notices CSV, last confirmed balance | A balance rolled forward from payment notices, de-duplicated by reference, amount and day, with and without a measured card-spending term; always `inferred` (no plan needed) |
| `baseline` | plan | The frozen plan case on the day a plan starts (writes `--out`) |
| `actuals` | plan, spending CSV | Actual spending by month, pot and class; own moves excluded |
| `variance` | plan, baseline, spending CSV | Planned against actual per line and class; on or off target; re-forecast and how the dates moved |

Add `--table` (not with `page`) for a readable table on stderr; `--today` sets the date of read (default today).

## The walk

1. **Opening cash** per pot: the sum of cash accounts at their own `as_of`, converted at
   `fx_to_plan`, corrected for moves between your own accounts read on different sides of
   the move (DOUBLE_COUNT, IN_TRANSIT). Wealth accounts are kept apart, net of `haircut`.
2. **Events**: every occurrence of every recurring line and every dated obligation from the
   date of read to the horizon end, plus inflows. A move to another of your pots is one
   event: one pot falls, the other rises, the total is unchanged.
3. **Order**: by date; on the same day, bills and moves between your own pots before other money in (the cautious order). A move
   and a bill of one day go in the order of their ids, so a move can be in before a bill of that day.
4. **Short**: the first date a pot's cash falls below its `floor`. "Wealth runs out" is the
   first date cash plus wealth falls below it.
5. **Month end**: positive cash earns its pot's weighted `yield_annual / 12`; wealth grows by
   `return_annual / 12`.

The plan case (`project`, `baseline`, lever ranking) has no randomness: each signed inflow counts
as amount times likelihood in the middle of its window; an unsigned inflow has weight 0 and is listed as `upside_if_signed`.

## The simulation

For each scenario, 2,000 runs by default, from a fixed seed (printed; the same seed and plan
always give the same answer). Each line has its own stream of draws, the same in every scenario,
so two scenarios differ only by what the scenario changes. In each run:

- each signed inflow arrives or not with its `likelihood`, on a uniformly drawn day of its window (an unsigned one never arrives here);
- each line with a `spread` is scaled by one factor drawn uniformly from 1-spread to 1+spread
  for the whole run (a cost that runs high tends to stay high).

From the runs: the chance of going short within 6, 12, 24 and 36 months, each with a 95%
Wilson score interval; the first-short month at the 10th percentile (the **early date**:
one run in ten is short by then) and the 50th (the **even-odds date**); and cash left at
each December and at the horizon end at the 10th, 50th and 90th percentile. "never" means
not short within the horizon.

## Levers

Each lever is applied to the base plan case on its own. "Days bought" is the change in the
pot's first-short date; a lever that carries the pot past the horizon is marked so. Other
pots whose date moves are listed, because a cut in one pot can be a cost in another.
A pot that a move makes short sooner is listed with that day, also within the same month (`other_pots_sooner`). A move can
also make its own pot short sooner, such as a signed sale that ends an income: `first_short_sooner_on` gives that day, and it
is said in words, never as a number of days below zero.
A lever that brings money in (an `inflow` or a `sell`) follows the same signed-only rule as an inflow:
only `signed: true` (the JSON boolean, backed by a signed document) counts, so an unsigned one buys 0 days
and its effect if signed is shown apart as `days_bought_if_signed`, with the month its own pot would then run short
(`first_short_if_signed`) and the other pots whose date would move (`other_pots_moved_if_signed`): say both, because signing
can be what makes a pot run short. A pot that signing would make short sooner is listed with that day, also within the
same month (`other_pots_sooner_if_signed`). Money that comes in on or after the day its own pot first runs short does not
move that day, though it may cover later ones: `lands_after_short_if_signed` gives that day and the day the money comes in. An unsigned sale ends no income;
the lines it would end once signed are `income_lost_lines_if_signed`.

## Burn against plan

`baseline` freezes, on the day the plan starts: month-end cash per pot, planned spending
per month, pot and class, every planned spending line with its date, and the even-odds and
early dates. `variance` compares the planned lines dated from the baseline start to the
date of read with actual spending in the same window, per month, pot and class. On target
means total actual spending within the tolerance (5% by default) of planned. The three
largest differences are named as drivers. Then it reruns the simulation on the current plan
with the baseline's seed and runs and reports how the early and even-odds dates moved. If
the current plan is refused by the check (for example a bill now past due), the comparison
still runs and the re-forecast is withheld with the reason.

## Confidence and sharpening

See `confidence.md`. `position`, `project`, `simulate`, `variance` (when the re-forecast
runs), `sharpen` and `status` carry a `confidence` block and the `sharpen` list. The list
moves each uncertain input to its low and its high value, one at a time, on the base plan
case, and records the runs-out month of the input's pot at each.

## Yearly levy working

A yearly levy or giving duty the user keeps (rule 37) is worked by hand from the engine's
figures; the engine does not compute it. Before working it, look for the user's own earlier
records and rulings on it. The working is a method sheet listing the choices for the
user's adviser:

- the levy date
- the threshold standard (by gold or by silver)
- shares and funds
- company holdings
- money owed to the user
- whether debts are deducted
- property value versus rent kept as cash

Then show a ladder of cumulative figures from narrowest to widest. Sale proceeds count only
if still held on the levy date, and a company's full net assets are an upper bound only.
The threshold line names its standard and the price source and date; no price is shown as
live unless it was fetched with a date. The working is labelled an estimate, not a ruling;
demonstrations use made-up figures. If the user's sense of their liquid wealth differs from
the books, say so plainly, once.

## What it does not do

It does not fetch anything, read accounts directly, convert currencies by itself, value
investments, compute tax, or advise. It models the plan the user gave it.
