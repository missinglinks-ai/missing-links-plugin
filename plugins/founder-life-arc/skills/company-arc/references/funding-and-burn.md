# Funding by source, burn and revenue

## Funding by source (a management view)

Every amount of money that came into the company sits in exactly one of four sources:

- `grant`: public or foundation money that is not repaid.
- `outside`: investors, convertible notes, loans from anyone other than the founder.
- `founder`: the founder's own capital or loans to the company.
- `revenue`: money customers paid.

For each year, the sum of the funding rows must equal the money received in that year (`cash_in` row, from the bank). If it does not, the build refuses and names the year; find the missing or doubled item. The books are never changed to make this view work; it is laid beside them.

- Classify money by where it came from, not by the account it passed through. A grant paid to the founder personally and then lent on to the company is `grant`, not `founder`; the same holds for outside money routed through the founder.
- A grant received in kind (tokens, shares, goods) is valued at the cash it actually raised when sold, with the sale dates and prices as the source. Its value on the day it was granted is shown apart, never as money in.
- Work out the founder's own money as what is left: money received (from the company's books) minus grants, outside money and revenue. When the founder's own estimate differs, show both and the gap; never present the higher figure as fact. When grant and personal money were mixed, give the founder's own money as a range: lowest if every grant amount went into the company, highest if only the grant amounts traced to it did. Name the record (a loan schedule line by line) that narrows it.
- When two documents give different figures for the same thing (a share percentage, a pool size, an amount), show both with the document each came from and put the difference on the gaps list; do not pick one silently.
- Beside the books, mark each such funding row `via_founder: true` (only `grant` or `outside` rows may carry it). The series then shows `founder_money_view`: the founder's own money, the amount that passed through and the amount traced into the loans. A row may carry `traced_into_founder_loans` (not negative, not above its own amount; all traces together not above the founder loans in the books); the grant or outside row and the loan row are one receipt, so funding totals reconcile to the bank once (`funding_distinct_receipts`), counted in the grant row's year (it comes off the founder loans in the same year or a later one). Each year's bank total is checked against what that year can show: the traced money may sit in any eligible loan year, and the untraced part may also sit inside the loans. `funding_distinct_receipts_low` and `funding_distinct_receipts` are the lowest and highest totals for all years together, not bounds for any one year. A trace that no loan booked in the grant row's year or later can hold is refused, and one allocation has to explain every checked year's bank total at once (one amount cannot sit in two years' loans). The books themselves are never changed.
- Example (fictional): books show loans 300 and a grant 200 passed through: own money is between 100 and 300 until each payment is traced.
- Order of the story: follow the dated records. Say which money came first (grants, outside money or the founder's own) and the date each began; never assume grants came first.

## Burn

- Monthly burn = money out of the company's accounts in the month, excluding moves between the company's own accounts and excluding one-off asset purchases (equipment, a deposit), which are shown apart.
- The three-month average smooths a lumpy month; quote both.
- Forward burn: a contract or hire that is signed or being negotiated is drawn as a separate dashed line from its start month, graded `inferred` until signed. It is never folded into measured burn.
- Months of cash left = current cash reading / three-month average burn. Only quote it when the cash reading is current (within its staleness limit); otherwise say it is stale and ask for the balance screen.

## Revenue

Revenue per month from the bank or the ledger, as received. Say which.

## Benchmarks

Only when the founder asks for a comparison (see the comparison section after Phases), compare the company's funding and age with a stated peer stage (for example "seed to Series A") only as a labelled benchmark with its source: it grounds the picture, it is not a forecast and not the company's own record.

## Phases

A pivot (a change in what is sold or to whom) starts a new phase. Label phases briefly (P0, P1, P2 and a few words). Date each pivot from a dated outside marker (a launch, an event, a filing, a contract). Where the company already tells its own story (an investor letter, a deck), line the phases up with it and say where they differ.
For each phase give its dates (from the record, not memory), what triggered the pivot, and the money in during it by source. A pivot often follows the end of a funding source (for example the grants ending frees the company to choose a target): say so when the record shows it.

## Comparison with other companies

When the founder asks for one, ground it in a named stage benchmark: a source the founder names or supplies, or a published one you name with its date. Show funding by stage (pre-seed, seed, Series A) beside the company's own. Do not add a comparison nobody asked for. Label it a comparison, not a valuation.

The eras of the story (setting out, the low point, the rebuild, the return) are described in the life-arc skill's `references/life-phases.md`.
