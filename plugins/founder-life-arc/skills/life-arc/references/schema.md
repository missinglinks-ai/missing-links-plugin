# Files in the working folder

All data is JSON. Nothing is computed by editing code.

## rows.jsonl: the readings register

One JSON object per line, appended, never edited. Types:

| type | fields |
|---|---|
| balance | year, line, low, mid, high, grade, basis, source, currency (optional), as_of (YYYY-MM-DD, needed for current-year readings), document (optional: {name, sha256} of the file the figure was read from; the file itself is never copied) |
| void | row, reason: the numbered row no longer counts (the way to correct an append-only register) |
| net | year, amount, grade, basis, source: a stated total (for example a balance sheet prepared for a loan); the lines must add up to it |
| memo | year, amount, grade, basis, source: drawn as a dashed line above the curve (for example money put into the business, at cost) |
| spend | month, amount, category, account, grade, basis, source, one_off (optional), own_transfer (optional), to_account (optional), company_payment (optional), refundable (optional: a deposit that comes back; kept out of the run-rate). A negative amount is money received and is refused (`MONEY_IN_AS_SPENDING`); a refund from a merchant is entered as a smaller positive amount for that month or a separate note, never a negative row. |
| funding, cash_in, month | company rows: see the company-arc skill |

- `grade`: `confirmed`, `inferred` or `open`.
- `basis`, in trust order: `live` (a balance read by Claude itself, now, through a connected account; a figure the person reads out from an app is `user-stated`), `record` (a statement or certificate), `ledger` (the books), `user-stated` (the person's own words; `memory` is accepted as the same thing), `estimate`, `interpolated`. Only `live`, `record` and `ledger` may be `confirmed`; anything else with `confirmed` is refused (exit 2).
- Choosing among readings for one year and line: confirmed beats inferred; then the later `as_of` wins; then the more trusted basis. A later reading from a weaker source or grade never replaces a confirmed one: it is kept and listed in `conflicts` with the difference. Every row stays in the file.
- Dates: a year before 1900 or after the meta `as_of`, an impossible date, a reading dated after today or before its own year, and a month after `as_of` are refused by `register.py` and skipped by `series_build.py` (listed in `skipped_rows`).
- Amounts are whole units of the row's currency; the meta's `scale` sets the display unit (1,000,000 gives millions).

## meta.json

`kind` (person or company), `title`, `subtitle`, `as_of` (YYYY-MM), `birth` {year, month}, `currency`, `scale`, `unit`, `tolerance`, `lines` [{key, label, liquid (true when it could be sold within about a month; guessed from the label when missing, and the guess is named), opened (optional year), closed (optional year), document (optional), stale_days (optional), company (optional; true for the person's stake in their own company: each year and `today_mix` then carry `net_ex_company`, the figure without it, defined even when only the company line is open)}], `stale_days` (default 45), `handover` (optional wording), `own_accounts` [names], `phases`, `events`, `eras`, `lanes`, `dots`, `next_ten`, `sources`, `gaps` (optional extra questions).

## fx.json

`{"base": "USD", "rates": {"EUR": {"2012": 1.30}}}`: units of the base currency per one unit of the other currency at that year-end.

## series.json (built, do not edit)

The year-by-year series with grades and confidence per year, the `confidence` block, the ranked `gaps` list, checks, and the stamp (`run_id`, `inputs_sha256`, `generated_at`). A year with an open line has `net`, `low` and `high` null and a `partial` block (the known sum and the lines without a figure); it is never counted as zero. Each year also carries `liquid` and `illiquid` sums. Other blocks: `today_mix` (liquid, illiquid, which lines, which were guessed, and whether today's total mixes them), `conflicts`, `superseded`, `skipped_rows`, `voided_rows`, and for a company `burn_summary`.
