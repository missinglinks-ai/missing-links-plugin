---
name: cash-flow-snapshot
description: >
  Reads AR/AP, historical cash timing, and known fixed costs from the ledger
  (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) or from Square — or
  a CSV upload — and produces a 30/60/90-day cash flow forecast with
  percentage-variance confidence bands and named risk flags. Delivers a chat
  summary and a downloadable XLSX. Use when the user asks "forecast my cash
  flow," "will I make payroll," mentions "runway," or says "cash crunch."
  Falls back to CSV upload when no connector is live.
compatibility: "Requires one or more of: a ledger MCP (MYOB, NetSuite, QuickBooks, Xero, Zoho Books), Shopify MCP, Square MCP or another payment processor's MCP, file upload (CSV fallback). Output uses xlsx skill."
---
<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 40) or edited to read without them (lines 5, 11, 38, 69), and the two list items after the removed one are renumbered, the one on Shopify also edited to count what is paid of its orders and to read the unpaid ones too (lines 41-42), and lines that named skills this plugin leaves out, or that counted or numbered them, are removed (upstream lines 197), and the paragraph on the starting balance is edited to say what is in that balance already, what has moved since and what has yet to move, to ask for the bills and the fixed costs that no source holds and for the sales still to come, and to keep its heading off an output without a net (lines 51-52), and the lines on a processor's records and on the expected inflows and outflows are edited to say which receipts are the inflow and when, that what a processor still holds is one of them and not in the opening balance, an open invoice by its expected day and not by its due date, and by the payout where a processor collects it, and that what is refunded beyond them is an outflow, a bill overdue already one of the first window, a fixed cost with a bill of its own counted once, and what a file dates in a window counted there, as is what is dated earlier and moves only then (lines 72, 99-100), and the line on the aging report is edited to pull the paid invoices as well, which the lag is counted from, the cash sales and what has moved since an older balance (lines 59), and the line on the mean payment lag is edited to count an invoice's from its due date and to say what stands where no invoice was paid yet and what happens where the expected day is past (lines 82), and the two lines for Low and High are edited to take the band off and onto the expected inflows, as the table above them says, and not the net (lines 107-108), and the line under the formula of the band is edited to say what stands where that lag is about nothing (lines 111), and a paragraph above the chat summary is added on what the outputs show when there is no net, and the line on the totals of the Detail sheet is edited to leave the net out where there is none (lines 162), and the line that saves the workbook is edited to write over no file of that name and to add a check of its stored results (lines 168); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->

# Cash Flow Snapshot

Produces a 30/60/90-day cash flow forecast with percentage-variance confidence
bands and named risk flags. Delivers a two-part output: a concise chat summary
and a downloadable XLSX workbook.

**Quick start**

> "Will I make payroll next month?"

Claude pulls the current bank balance, AR/AP, and fixed costs from connected
sources, calculates expected inflows and outflows across 30, 60, and 90-day
windows, applies confidence bands from each customer's payment variance, and
flags specific risks by name.

---

## Workflow

### Step 1 — Identify available data sources

Check which connectors are live. Pull from every one that is, in one batch:

1. The ledger — MYOB, NetSuite, QuickBooks, Xero, or Zoho Books, whichever is connected — for AR aging, AP, fixed costs, and the cash balance. Ledgers are peers (`../../shared/connector-neutrality.md`); if two are connected, ask which is the source of record and take totals from that one only
2. Each connected payment processor but Square — charges, payouts and settlement timing
3. Square — sales and payout history
4. Shopify — orders (`list-orders`) as the inflow, as far as they are paid, plus payout timing. Read the unpaid ones too: Step 2 asks when their money comes in. Shopify on its own is enough to run: for a commerce business it is often the largest inflow. The payout read may fail because the connector's scopes exclude Shopify Payments — then ask the owner for their payout schedule and model from that; never infer a lag (`reference/v2_sources.md`)
5. CSV upload — when no connector is connected

If no connector is live and no file is attached, ask the user to either connect
a source or upload a CSV (income/expense tabular data, any reasonable format).
Note which sources were used in the output — this affects confidence band width.

**Always establish the starting cash balance** — "will I make payroll" is a
question about the balance, not the net. Pull it in Step 2, or ask: "What's in
the business account right now, and as of what date?" **Never assume one.** If
nobody knows, head the output "no opening balance — net change only", but not where there is no net (Step 6), and drop
cash-on-hand from the risk flags. **The forecast starts today, so bring an older balance up to today first:** add all that has come into the account since its day and take off all that has gone out, from the ledger, a bank export or the owner, but not what the balance has already, and show the older one and its day beside it. An invoice or a bill paid since then is open no longer, also where the ledger still lists it, and is among these once its money has reached the account or left it. An open one is in no balance, whatever its date. Of all else, such as a receipt or an expense in a file, a cash sale, a payout or the payroll, what is dated before today is in the balance of today already, and what is dated after today is not. But money can move later than its date, such as a payroll booked yesterday that is paid out tomorrow, a check that nobody has cashed, or a customer's check that has not cleared, and what falls on the very day of a balance can be in it or not. What customers have paid and a processor still holds comes with its payout (Step 2), and what the owner paid by credit card goes out with that card's own bill, which is one of the bills due. Ask the owner once about the rest: what is dated up to the day of the balance but went through the account only after it was taken, and what is dated up to today but has yet to go through. Count each on the day it moves. A ledger's own balance has all that is booked on the bank account up to and on its day, moved or not, so undo there first what it has of these. Where neither the owner nor the bank's own list can say, what a ledger's own balance has stays in it. All else counts as moved on its date, unless that is one of the ten days up to today or up to the day of the balance, or it is a check of the last six months: such money out goes out today, and such money in is not counted. Say so, with the sum of each, and of such money in that a ledger's own balance has. **Establish what goes out too.** A payment processor or a shop shows sales, not bills, rent, payroll or subscriptions. Where no connected source or file holds the bills due, or none holds the fixed costs, ask the owner for what is missing, with amounts and dates for the next 90 days, and name the owner as its source. **And what comes in later.** Processors, shops, files of past receipts and a ledger's cash sales (sales receipts) show the sales already made and none still to come. Unless an uploaded file gives those: where they hold sales without an invoice in the last 56 full days up to yesterday, or in fewer where a source covers fewer (a Shopify connection may give no order older than 60 days), show the owner the average week of these, each sale once, as far as it has been paid, and by the day it was made, without test orders and less all that comes off a charge in Step 2, ask whether to count on it, and name it as the owner's assumption; where they hold none and no invoice is open, ask what will come in, with amounts and dates. If the owner can't answer one of these questions, a net would be wrong by what is missing: Step 6 says what the forecast shows then.

### Step 2 — Pull the data

**From the ledger:**
- Balance sheet: bank and cash balances with the as-of date — the opening balance
  (MYOB holds none; see `reference/v2_sources.md`)
- AR aging report: customer name, invoice amount, invoice date, due date, days outstanding. It holds only what is still open, so for Step 3 pull each customer's last 12 paid invoices as well, with the due date and the day of the payment, and for Step 1 the cash sales of the last 56 full days and, where the balance is older than today, all that has come in and gone out since its day
- AP: vendor name, amount due, due date
- Recurring fixed costs: rent, payroll, subscriptions (look for recurring transactions)

**From Gusto, when connected:**
- The next payroll run's date and expected amount, and the regular pay-schedule
  cadence — the real numbers for the biggest fixed cost, instead of inferring
  payroll from recurring transactions. When Gusto and the ledger disagree on
  payroll, trust Gusto for timing and amount and say so in the output

**From Square and every other payment processor:**
- Settlement history: transaction date, amount, settlement date
- Use settlement lag (transaction date → payout date) to compute each source's
  average and variance payment delay. What customers have paid and the processor has not paid out yet is an expected inflow: what will reach the bank of each charge, after fees, refunds, chargebacks and amounts held back, on its expected payout date, and only once when the ledger or a shop's orders show it too. It is counted here and never in the opening balance, also where the ledger keeps what the processor holds in an account of its own, such as a clearing account. An amount held back comes in on the day of its release. Where the processor gives none, it is in no total, and every output names it with its amount. What a customer still owes on a shop order is no such inflow: it counts as an open invoice where there is one (Step 4). Else ask the owner, once for all such orders, on which days that money comes in. Without a day it is in no total either, and is named in the same way. An old order that was copied into the shop counts by the day it was placed, not by that of the copy

**From CSV upload:**
- Parse as income/expense tabular data
- Required columns (flexible naming): date, amount, type (income or expense), description
- If columns are ambiguous, show the header row and ask the user to confirm mapping

### Step 3 — Compute historical payment timing

For each AR customer (or income source from CSV), calculate:
- **Mean payment lag** — average days to receipt: for an invoice from its due date, which Step 4 adds the lag to, until the day the customer paid, and else from the transaction date. A customer without a paid invoice, beside others who have some, gets the mean of them all and the ±30% below. Where no source shows a paid invoice of anyone, take the due dates of the open ones as they are, and the ±30% for them alone: other receipts, such as those in a CSV, keep the band of their own payments. An open invoice whose expected day (Step 4) is past already, with a lag or without one, would fall in no window: ask the owner on which day that money will be in the bank, and take that day. Where the owner can't say, it is in no total, and every output names it with its amount
- **Payment variance** — standard deviation of payment lag across last 6–12 payments
- Use variance to set confidence band width (see Step 4)

If fewer than 3 payments exist for a customer, use the population mean as the
point estimate and apply a ±30% variance band as the default. When running on
CSV data with sufficient history (≥3 payments per source), compute the band
from the actual payment variance — do not assume ±30%.

### Step 4 — Build the 30/60/90-day forecast

Produce three time windows: 0–30 days, 31–60 days, 61–90 days.

For each window, compute:

| Line | Method |
|---|---|
| Expected inflows | Every open invoice whose expected day falls in the window. That is the day on which its money reaches the bank: its due date plus the customer's mean payment lag (Step 3), and plus the settlement lag of the processor that collects it, where one does, by card for example. What that processor keeps comes off (Step 2). One that was due last week, from a customer who pays 18 days late on average, is in the first. Plus the payouts that arrive in the window: of what customers have paid already (Step 2), and of the weekly sales the owner counts on. A sale of day 30 that is paid out on day 35 is in the second window, and one that no processor or shop pays out, such as a cash sale, counts on its own day. Plus what the owner says will come in, on the day given and with the ±30% of Step 3. Plus each receipt that an uploaded file dates in the window, on that day and with no lag added, less what an invoice, a payout, the owner's answer or the opening balance (Step 1) counts of it already. Plus all else that has yet to come in (Step 1), on the day it does. Where more comes off than comes in, the inflows are 0 and the difference is an outflow |
| Expected outflows | AP due in window, each credit card's own bill with it (a bill already overdue counts in the first) + each payment of a fixed cost that falls in the window + each expense that an uploaded file dates in the window + all else that has yet to go out (Step 1), on the day it does + that difference, where there is one. What stands in two of these counts once, what the opening balance has taken off already (Step 1) not at all, and nothing more is left out: a bill in AP for one instalment of a fixed cost takes the place of that instalment alone |
| Net cash position | Inflows − Outflows |
| Confidence band | ± weighted average payment variance as a % of expected inflows |

Confidence band formula:
```
band_pct = weighted_avg_stddev_days / avg_payment_lag_days
low  = net_cash − band_pct × expected_inflows
high = net_cash + band_pct × expected_inflows
```

An inflow that Step 3 gives ±30% keeps it: leave its customer out of `band_pct`, take `band_pct` of the other inflows only, and add 30% of that one to the result. Where the average lag is 1 day or less, as with customers who pay on or before the due date, do not divide by it: take ±5% if the average standard deviation is 1 day or less too, else ±30% (`reference/gotchas.md`, 5). Round band_pct to one decimal place. Cap at ±50% — higher variance means the
data is too thin to model; flag it instead (see Step 5).

### Step 5 — Flag named risks

Scan for conditions that push the low-band estimate negative or create a
liquidity crunch. For each risk found, produce a one-line flag:

- **Late-payer risk:** "Customer X historically pays 18 days late; that shifts
  their USD 8,400 invoice out of the 30-day window into day 48."
- **Payroll crunch:** "Payroll (USD 22,000) hits April 15. Opening balance USD 31,000
  on April 1, plus inflows, minus outflows, puts low-band cash on hand April 14
  at USD 19,200. Shortfall risk: USD 2,800." Needs a sourced balance.
- **Thin data warning:** "Only 2 payments on record for Customer Y — confidence
  band set to default ±30%."
- **No-connector warning:** "Running on CSV data only — no real-time AP or
  recurring cost data. Confidence bands are wider than normal."

Limit to the top 5 risks by severity (largest dollar impact first).

### Step 6 — Deliver outputs

**Where Step 1 gives no net**, the chat table, the workbook and the page show, for each window, the expected inflows with their Low and High (the band of Step 4 taken off them and added to them), and the outflows you know, each with its own total, and say what is missing. None of them holds a net, a running net or a net tile. A shortfall is flagged only where everything missing is money that goes out, such as the bills due or the fixed costs, and what you know falls short already on the Low inflows: name it first, as in Step 5, as a risk "on the low inflows" and with "at least" before the sum, for what is missing can only make it larger. The other risks of Step 5 are named. Each is headed "not everything is known — no net", with or without an opening balance, and "net change only" stands nowhere. In the chat's shape below, each net row becomes two, the window's inflows and its known outflows, and a balance nobody knows reads "none on file".

**Chat summary** (always). Use a markdown table for the forecast, not a fenced
code block — the chat surface renders markdown tables; a fenced block shows up
as raw monospace text. Shape:

- Title line: Cash Flow Snapshot — <date range>
- Source(s): <connectors used>
- Opening balance: AUD X,XXX as of <date> (or: none on file — net change only)

Then the forecast as a markdown table, amounts carrying the business's currency
code (`../../shared/currency-and-locale.md`), never a bare symbol:

| Window | Expected | Low | High |
|---|---|---|---|
| 30-day net | AUD X,XXX | AUD X,XXX | AUD X,XXX |
| 60-day net | AUD X,XXX | AUD X,XXX | AUD X,XXX |
| 90-day net | AUD X,XXX | AUD X,XXX | AUD X,XXX |

Then risks as a short bulleted list under "⚠ Risks flagged: <count>".

**XLSX workbook** (always): read `xlsx/SKILL.md` first, then produce three sheets:

1. **Summary** — the 30/60/90 forecast table with confidence bands. Beneath
   each window row, expand inline sub-rows showing the individual transactions
   that make up its inflows (green) and outflows (red). This makes the estimates
   auditable without leaving the Summary sheet.

2. **Detail** — all transactions grouped by window, sorted by date within each
   group. Include a running net column (cumulative inflows minus outflows within
   the window) and a subtotal row at the bottom of each window showing total
   inflows, total outflows, and net (neither that column nor the net where Step 1 gives no net). Grey out past transactions in a separate
   section at the bottom for reference. Ensure all three windows have rows even
   if one is empty — show a "No transactions in this window" placeholder row.

3. **Risks** — the flagged risks with dollar impact and affected window.

Save as `cash-flow-snapshot-[YYYY-MM-DD].xlsx`. Where a file of that name is there already, leave it as it is, for the owner may have worked in it, and add the next free number to the new one's name, as in `cash-flow-snapshot-[YYYY-MM-DD]-2.xlsx`. A workbook written by code can hold formulas with no results and open blank in a phone preview: open and save it once in a spreadsheet program (LibreOffice can, without a screen), then check that every formula cell holds its result.

**The forecast page** (always, alongside the chat summary — never instead of
it), delivered per the owner's stored output preference — never default to a
markdown file. Check the `## Business context` block's `Output preference`
(shared style guide rule, `../../shared/artifact-style.md`):

- **Visual artifact (the default):** render the full forecast as an HTML page
  in the house style. The 30/60/90-day nets are stat tiles with the confidence
  range as each tile's context line; the transaction detail is a table with
  right-aligned tabular-nums amounts; each risk flag carries a status pill —
  critical for a projected shortfall, warn for late-payer and thin-data flags;
  sources and opening balance sit in a small header panel.
- **docx / md / notion / canva preference:** deliver the same content in that
  form — a DOCX or markdown file, a Notion page created via the connector
  (named destination, never overwriting), or a Canva Doc created via the Canva
  connector (a new design each run, named with the date; tables become
  lists); fall back to the visual artifact if Notion or Canva is not
  connected — and say that is why. The XLSX still ships alongside.
- **Best for skill:** use the visual artifact — a forecast is read at a glance
  and re-run often.

---

## After the run

One line on what just happened: the forecast is built and the risks are named.
Then offer the single most relevant next step, plus at most two others nearby:

- "Who owes me money?" runs `invoice-chase` to pull collections forward.
- "Close the month" runs `/close-month` so next forecast runs on clean books.

Max three offers, and never repeat an offer the owner declined this session.

## Approval gates

This skill is read-only — no approval gate before generating the forecast.

Remind the user after delivery:
> "This forecast is based on [sources listed]. It is not a substitute for
> accounting advice — verify with your bookkeeper before making financing decisions."

---

## More sources, and a schedule

Read `reference/v2_sources.md` for the full mapping:

- **Shopify** — payments inflow timing, which is often the largest single inflow for a commerce business and settles on a delay worth modeling
- **NetSuite** — a ledger of record, common at the larger end of the segment: AR, AP, fixed costs, and the cash balance via reports and SuiteQL
- **Xero** — a ledger of record: aged receivables, bills, bank balances, and the organisation's currency and financial year
- **Ramp** — card spend that hasn't hit the books yet, which is the most common reason a forecast is quietly optimistic
- **Ramp balances** — real business and treasury account balances with history. When the owner banks with Ramp this is a sourced opening balance rather than a number they had to remember
- **MYOB** — AR and AP legs for MYOB shops. Read-only, and it holds **no bank or cash balances at all** — never source an opening balance from it

Nothing about the forecast logic changes. These are additional legs into the same model.

### Running on a schedule

This skill is schedulable. The monthly preset is a cash heads-up before the month turns.

Offer it once, after a forecast the owner found useful:

```
Want this monthly, a few days before month end? That's when it's most useful,
and it's the same forecast you just got.
```

Scheduling is a property of this skill. There is no separate command for it.

**QuickBooks summary fields lie.** Read `../../shared/quickbooks-report-traps.md` before quoting any total from a QuickBooks summary object: the AP aging summary nets vendor credits into its buckets and can show a negative overdue figure, and the P&L summary can report expenses as zero against real rows. Total the rows, or use the detail call.

## Reference files

| File | Load when |
|---|---|
| `reference/gotchas.md` | When a connector returns unexpected data or variance is extreme |
| `reference/examples/worked-example.md` | When modeling the output format for a new data shape |

## Using a tool that isn't listed

The connectors named in this skill are the tested paths, not a wall. If the owner wants this flow to use a tool that isn't connected or listed, offer `build-connector` — it checks the connector directory first and connects through Zapier otherwise, never hand-building against a raw API. Once the connection exists, the tool joins this skill like any other optional connector, under the same approval gates.
