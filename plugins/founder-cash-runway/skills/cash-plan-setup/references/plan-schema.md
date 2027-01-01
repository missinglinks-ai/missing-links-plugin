# The plan file: `cash-plan/1`

One JSON file in the user's private working folder. The engine
(`${CLAUDE_PLUGIN_ROOT}/skills/cash-forecast/scripts/cashplan.py`) reads it; nothing else is
needed. A filled example: `assets/plan.example.json` (a made-up bakery and household).

Money is written as a string of digits (`"12000"`), always positive; the section says the
direction. Dates are ISO (`2027-01-31`). Every row that carries a figure also carries
`grade` (`confirmed` read from a record, `inferred` derived, `open` not known) and `source`
(the record it was read from). The check refuses a figure without them, because an answer
must be able to say where each number came from.

## Top level

| Key | Required | Meaning |
|---|---|---|
| `schema` | yes | Always `"cash-plan/1"` |
| `name` | no | A label for the plan |
| `currency` | yes | The plan currency; every account is converted into it |
| `horizon_months` | no (36) | How far forward to run |
| `buffer_months` | no (6) | The buffer target, in months of all spending |
| `stale_days` | no (7) | A balance older than this is flagged stale |
| `stale_days_by_kind` | no | Staleness limit per kind of reading, e.g. `{"cash": 7, "wealth": 31}`; past it a reading lowers confidence |
| `default_spread` | no ("0") | Default spend spread for lines without their own |
| `pots` | yes | Separate pools of money, each with its own runs-out date |
| `own_entities` | no | Names of your own companies and people; money from them is never income. Matching ignores case, spacing and punctuation. An entry may also be `{"name": "Amber Co", "aliases": ["Amber Bakes"]}` (fictional) to list trading names; an unlisted trading name is not caught |
| `classes` | yes | The spending classes; every line must use one (else UNMAPPED_LINE) |
| `accounts` | yes | One row per account |
| `recent_transfers` | no | Moves between your own accounts near the read dates |
| `recurring` | no | Lines that repeat |
| `obligations` | no | Dated one-off bills |
| `inflows` | no | Expected money in, each with a window and a likelihood |
| `scenarios` | no | The named scenario set (a `base` is assumed if empty) |
| `levers` | no | Actions you could take, ranked by what they buy |

## `pots[]`

`id`, `name`, `floor` (the cash level counted as short; default 0). A business and a
household are two pots: the business can run out while the household does not. The engine
also reports `all`, the pots together.

## `accounts[]`

| Key | Meaning |
|---|---|
| `id`, `name`, `pot` | Identity and the pot it belongs to |
| `kind` | `cash` (spendable) or `wealth` (must be sold first: shares, funds, property) |
| `tier` | Cash only: `day` (payable within a day), `week` (within a week), `longer` (notice or term) |
| `balance` | The balance on `as_of`. `null` when unknown: forecasts refuse until it is read |
| `as_of` | The date that balance was true. Never another day's date |
| `stale_days` | Override of the plan's limit for this account (a term deposit can be read monthly) |
| `currency`, `fx_to_plan`, `fx_as_of` | When not the plan currency: the rate into the plan currency, and the day and source of that rate as one text that starts with the balance's own `as_of` day, e.g. `2027-01-15 (name of the rate table)` (FX_RATE_UNDATED when missing, unreadable or from another day) |
| `yield_annual` | Cash: the yearly return it earns (0.03 = 3%). Idle cash is counted, not ignored |
| `haircut` | Wealth: the share lost if sold now (costs, tax, discount) |
| `return_annual` | Wealth: the yearly growth assumed |
| `days_to_cash` | Wealth: how long a sale takes to settle |
| `range` | Optional `[low, high]` for an inferred balance; else the sharpen list uses plus or minus 10% (5% when only stale) |
| `settled_by` | Optional: the exact document that would confirm this row (any row may carry it) |
| `basis` | Where the balance came from, most trusted first: `live`, `statement`, `ledger`, `user-stated`, `estimate`. `user-stated` and `estimate` cannot be `confirmed` |
| `reconciled_on` | For `basis: ledger`: the ledger's last-reconciled date, which is also `as_of` |
| `words` | For a stated figure: the user's own words ("about 60k") |
| `consent` | `pending` for money that belongs to another person: left out of every total until it is `given` (NEEDS_CONSENT) |
| `stops_on` | Optional: the date a card or account stops working (frozen, expiring, replaced). Every recurring line it pays that bills after this date is flagged CARD_STOPS_BEFORE_CHARGE |
| `grade`, `source` | Required |

## `recent_transfers[]`

`id`, `date`, `from`, `to` (account ids), `amount`. A move between your own accounts adds no
money. When the sender was read before the move and the receiver after it, the money sits in
both rows: the engine removes it once (DOUBLE_COUNT). The opposite case is money in transit
(IN_TRANSIT), added back. Both are reported so you can refresh the stale row.

## `recurring[]`

| Key | Meaning |
|---|---|
| `id`, `name`, `pot`, `class` | `class` from `classes` |
| `amount` | Per occurrence |
| `every` | `week`, `month`, `quarter` or `year` |
| `day` | Day of the month (month, quarter, year) |
| `start`, `end` | Optional first and last dates. A cancelled plan keeps its line with `end` set to its last paid day; never delete the line |
| `paid_through` | Occurrences on or before this date are already paid |
| `direction` | `out` (default) or `in` (regular income such as weekly sales) |
| `to_pot` | Set for a move to another of your own pots (owner pay, a loan to the household). No class needed; it is never spending |
| `spread` | Uncertainty: each run scales the line by a factor between 1-spread and 1+spread |
| `cap`, `spent_to_date` | A capped cost: the running total of payments stops at `cap` (less what is already spent), the last payment is cut to fit, and the line is zero after |
| `basis_months` | How many months of records the amount came from; under 3 is flagged THIN_BASIS, because one month can hide one-off items |
| `notice_days` | Days of notice needed to stop or cut the line; a `cut` lever takes effect no earlier, and reports its `act_by` date |
| `paid_from` | Optional: the id of the account or card that pays the line. With that account's `stops_on`, a charge due after it is flagged CARD_STOPS_BEFORE_CHARGE, with the first date it would fail |
| `grade`, `source` | Required |

## `obligations[]`

`id`, `name`, `pot`, `class`, `amount`, `date`, optional `paid: true` (a JSON boolean), `spread`, `late_terms`
(what happens if it is paid late: a fee, a penalty, a service stopped; free text, kept with
the line so the bill that can wait is known), `grade`, `source`. A dated bill before the date of read that is not marked paid is refused
(PAST_DUE_DATED): either it was paid (mark it) or it is overdue (move it to the real date).

## `inflows[]`

`id`, `name`, `pot`, `amount`, `window` (`[first, last]` date), `likelihood` (0 to 1),
optional `counterparty`, `signed` (true only when a signed, binding document backs it; a
an inflow without it carries weight 0 in every forecast and is listed with its `likelihood` under
`upside_if_signed`, flagged INFLOW_NOT_SIGNED), `grade`, `source`. For a signed inflow, in a simulation each run draws
whether it arrives (by `likelihood`) and when (any day in the window). In the plan case (`project`,
`baseline`) it counts as amount times likelihood in the middle of the window. A window
already passed is refused (PAST_DUE_INFLOW). A counterparty in `own_entities`, a pot id or an
account id is refused (INTERNAL_AS_INFLOW): use `to_pot` on a recurring line or an
obligation instead.

## `scenarios[]`

`id`, `name`, `changes[]`. The first scenario is the base. Each change names a `target`
line id and one or more of:

- `scale` (with optional `from` date): multiply the amount from that date
- `likelihood`: replace an inflow's likelihood
- `shift_days`: move a date, a start or a window later, or earlier with a negative number
- `remove: true`
- or `add: {"section": "recurring" | "obligations" | "inflows", ...a full line}`

## `levers[]`

`id`, `name`, `pot`, `type`:

- `cut`: `target` line, `scale` (0 removes it), `from` date
- `inflow` or `sell`: `amount` (net of costs) arriving on `date`, with optional `likelihood`;
  a `sell` lists in `stops` the income lines the asset pays, which end on that date
- a `cut` may carry its own `notice_days` (else the line's); `notice_days` and `lead_days` are whole days from 0 to 3650 (ten years), `shift_days` from -3650 to 3650
- an `inflow` or `sell` counts only with `signed: true` (the JSON boolean, a signed document behind it);
  without it the ranking shows 0 days bought and the effect if signed as `days_bought_if_signed`
- a `sell` or `inflow` may carry `lead_days`, the days from deciding to the money landing (a sale, a
  cash-out against an asset); the money then lands no earlier than today plus `lead_days`, and the
  lever reports `act_by`, the day to start for it to land when it does (its lead time counted back); when
  `decide_by` (below) is earlier, quote that one

Any lever may carry `lead_days` (a whole number from 0 to 3650), how long it takes from decision to money or saving (a sale to
settle, a renegotiation to agree). The ranking then shows `decide_by`, the last day to start, and
`too_late` when that day has already passed. Bills go first on a day, so for an `inflow` or `sell` it
is the base-case first short day less the lead, less one more day; a `cut` covers the bills of the day
it takes effect, so for a cut it is the first short day less the lead, or less the notice when that is longer.
`plan_date_too_late` is set when there is still time but the plan's own date is too late: the first short day
and the day the plan has the money or the saving.

The engine ranks levers by days of runway bought for their pot on the base plan case, and
says which other pots move (halving owner pay helps the company and costs the household).

## Actual spending (for burn against plan)

A CSV export with a header row and at least `date, amount, account, class`; optional
`counterparty, description`. `amount` is signed: negative is money out. `account` is an
account id from the plan. Rows with class `transfer`, or whose counterparty is one of your
own entities or accounts, are moves and are excluded from spending.

## Refusal and warning codes

Refusals (exit 3; fix the plan first): DUPLICATE_ID, UNKNOWN_POT, RESERVED_POT (no pot may have the id `all`), UNMAPPED_LINE,
MISSING_SOURCE, BAD_GRADE, BAD_KIND, BAD_TIER, BAD_EVERY, BAD_DIRECTION, BAD_WINDOW,
BAD_LIKELIHOOD, SIGN_CONVENTION, FX_RATE_MISSING, FUTURE_AS_OF, UNKNOWN_BALANCE,
PAST_DUE_DATED, PAST_DUE_INFLOW, INTERNAL_AS_INFLOW, UNKNOWN_TARGET, BAD_BASIS, BAD_CONSENT, BAD_SIGNED and BAD_PAID (`signed` and `paid` must be the JSON
booleans true or false, never text or a number).

Warnings (carried into the answer): STALE_BALANCE, THIN_BASIS, DOUBLE_COUNT, IN_TRANSIT,
BUFFER_BELOW_TARGET, IDLE_CASH, HIGH_SHORT_RISK, UNKNOWN_ACCOUNT, NEEDS_CONSENT, CARD_STOPS_BEFORE_CHARGE, SHORT_SOON
(a pot cannot pay a bill within 45 days on the plan case).

In `variance`, the re-forecast is withheld (STALE_FOR_REFORECAST) while a cash balance is dated
before the window or older than its limit; the comparison itself still runs.

`position` and `actuals` refuse only on account-level problems, so the cash position can be
read while the rest of the plan is still being built.

In a spending export, a class that is not in `classes` is a warning, not a refusal: the row
is counted under `unmapped` and named, so the comparison still runs.

## The register (`register.jsonl`)

Written by `cashplan.py record`, one JSON line per reading: `recorded_on`, `kind`, `id`,
`value`, `as_of`, `grade`, `basis`, `words`, `source`, `limit_days`, `previous` (the values it
replaced), `gap_to_previous` and `status`. A reading from a lower source or a weaker grade than a
confirmed one is `held`: written to the register beside it, not into the plan, and `record`
exits 3 with both and the gap until the user confirms the newer figure (`--replace`).
It lives beside the plan in the private working folder and is never edited by hand: a
correction is a new reading. `cashplan.py status` reads it with the plan.

## The document store (`documents/` beside the plan)

`cashplan.py intake` keeps each upload as `documents/<bank-slug>/<date received>/<original name>`,
byte for byte, with an optional `<name>.txt` text copy, `PROVENANCE.txt` (one `source:` line
per document: who gave it and how, date received, file name, period; one `reading:` line per
balance recorded from it, with the run id) and `SHA256SUMS` (`sha256sum -c` format, one line
for each document and text copy intake wrote; `PROVENANCE.txt` grows with each reading, so it
is not listed). A folder the user kept before intake is read as it is (its `SHA256SUMS`, or
older per-file `<name>.sha256` files) and its list is never rewritten. `documents/index.jsonl` is derived from the folders and rebuilt on every
change. The same bytes are never filed twice; a different file with the same name gets a
`-2` suffix. A reading taken from a document carries `source: <store path> (sha256 <12 hex>)`.
If the reading is refused, nothing is kept. `intake --verify --store <folder>/documents`
reports each folder OK or PROBLEM (changed, missing, unlisted) and exits 3 on any problem.
With a period, `intake` and `sharpen` report months in the last year that no statement for
the account covers, as document asks after stale or unconfirmed balances.
