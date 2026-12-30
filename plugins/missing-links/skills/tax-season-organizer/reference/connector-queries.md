<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 259-260, 264-265) or edited to read without them (lines 122, 135, 137, 141, 151, 153, 160, 173, 218), and lines on Forms 1099-NEC and 1099-MISC are edited to the IRS rules of December 2026 (lines 5, 30-35, 37-40, 43, 78, 80, 86, 88, 91-93, 112-113, 133, 135-137, 149, 153-154, 174, 205, 244-245, 250, 258), and the quarterly sum from Zoho Books to one currency (lines 234-236), and lines on the tax years, their figures and how far back MYOB reports are edited (upstream lines 220); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Connector Query Guide

How to pull the right data from each connector for each mode. Ledgers are peers
(`../../../shared/connector-neutrality.md`): use whichever is connected. Both modes are
US federal tax; the country check in the skill's Step 0 runs before any of this. Read every list to its last page before you add it up.
In year-end mode, steps 2 and 3 of `SKILL.md` say what counts, and go before every line here.

---

## Xero — Quarterly mode (P&L)

`get_profit_and_loss` for January 1 through the last day of the most recently completed
quarter. Capture the same three figures as the QuickBooks path: total income, total
expenses, net profit.

Read `get_organisation_info` first if the business context has no Country or Currency:
it returns both, plus the base currency the P&L is in. `get_organisation_financial_year`
returns the year end; a US organisation on a calendar year is the case this path was
built for, and a non-calendar year end changes which months "YTD" covers — resolve the
dates once and say which basis the estimate is on.

**Confirm each tool name in this section before the first live run.**

---

## Xero — Year-end mode (contractor payments)

Two reads, in this order:

1. **`get_1099_report_summary`** — for a US organisation, Xero already computes the
   1099 view: payees, totals for the year, and the contact's tax-ID status. It holds only
   the contacts set up for 1099 reporting, so it is the start of the candidate list and
   not the whole of it.
2. **`get_bills`** with `include_line_items=true`, once with status `PAID` and once with `AUTHORISED` (still open, and can have been paid in part), grouped by
   the contact's ID — each time, and for every payee: the summary does not hold all of them, nor how each payment was made. Where the bills give no ID, group by `contact.name` and ask the owner whether any of these names stands for two contacts: Xero keeps no two active contacts of one name, but an archived one can share it. Where nobody can say, a form that is due only because bills of one name were added up is a candidate. Two contacts of one name are a question to the owner, as step 2 of `SKILL.md` has it. **Attribute
   each payment to the year it was made, not the year its bill was dated:** 1099 totals are by
   payment date, so a bill dated in December and paid in January belongs to the later
   year, and one paid half in each to both. Read the dates and amounts from the bill's payments. `fully_paid_on_date` is
   the day of the last one: where the connector gives no other, ask the owner for the payments on a bill that is dated in an earlier year than that, or is not paid in full (step 2 of `SKILL.md`). Pull bills from both calendar years around the boundary,
   and sum per contact by payment year. Leave out what step 1 of `SKILL.md`
   leaves out. These reads leave out money sent without a
   bill, and a bill older than the call reaches: ask the owner for Xero's Cash payments by vendor report (last section), which has both. Where it does not come, say so in the packet, for the accountant to
   check in Xero.

For each contact, capture: name, tax ID present or not (the W-9 signal), total paid,
payment dates. Xero's contact record holds a tax number field; empty means no tax number on
file.

Worked example, shape only:

```
Xero 1099 summary, tax year 2025:
  Rivera Design Co        USD 14,200   tax ID on file
  M. Okafor               USD  2,850   no tax ID — collect W-9
  Northgate Electrical    USD    580   under threshold — near-threshold list
```

Same aggregation, threshold, and W-9 logic as every other source from here.

---

## QuickBooks — Quarterly mode (P&L)

Pull a **Profit & Loss** report for the period January 1 through the last day of the most recently completed quarter.

Key fields to capture:
- `Total Income` (gross revenue)
- `Total Expenses` (all operating expenses)
- `Net Ordinary Income` (= income − expenses; this is the basis for tax calculation)

If QuickBooks returns multiple income/expense categories, sum them. You want the single
bottom-line net profit figure.

**If the user's QuickBooks is on cash basis**, use that. If accrual, note it in output —
the accountant should confirm which basis to use for estimated taxes.

---

## QuickBooks — Year-end mode (contractor payments)

Pull all **bill payments, checks and expenses** for the full tax year (Jan 1 – Dec 31), to every vendor and also where none is named.
An entry of another type, such as a journal entry for a bank transfer, can be a payment too: ask the owner.

Then mark the likely ones:
- Vendor type = "1099 eligible" (if the user has tagged vendors in QuickBooks)
- OR any vendor whose category is: consulting, contract labor, subcontractor, freelance, design, legal, accounting, marketing, staffing

For each vendor record, capture:
- Vendor name (legal name if available)
- Whether an EIN or SSN is on file (from vendor profile — the W-9 signal). Not the number itself: where two records look like one payee, note only whether theirs are the same
- Total payments for the year
- Payment dates and amounts, how each was paid, and what it was for
- Vendor type / 1099 eligibility flag

**Common issue:** Many QuickBooks users do not tag vendors as 1099-eligible, or tag
only some of them. A missing mark settles nothing: take these vendors through steps 2 and 3 of
`SKILL.md` like the rest, which say who stands in the packet. Note in output that marks are missing.

### When the connector returns totals with no payee breakdown

Try the live connector first, then fall back. Three steps:

1. **Try the live connector.** Attempt to pull vendor-level payment records via the
   QuickBooks MCP. If it returns individual payee records with name, amount, and account
   category, use them directly and skip the rest of this section.

2. **Detect an aggregate-only response.** If the response carries only category-level
   totals — "Contract labor: USD 7,500" with no payee breakdown — the connector does not
   support vendor-level queries on this account. Ask for an export:

   > "QuickBooks returned summary data only — I need payee-level detail to build your 1099
   > list. Please export a **Transaction List by Vendor** report (QuickBooks → Reports →
   > Expenses → Transaction List by Vendor, filtered to this tax year) and upload the CSV
   > here. I'll process it automatically."

3. **Process the CSV.** Map columns: payee name, transaction type, amount, date, what it was for, payment method, and
   EIN/SSN status. The report lists the bills beside the payments on them: count the payments. From there the aggregation and threshold logic is identical regardless
   of which source the data came from.

If the QuickBooks MCP later exposes vendor payment records directly, step 1 simply
succeeds and the fallback is skipped. No skill change is needed — the try-first order
handles it.

---

## Payment platforms — Year-end mode

Pull all **"Goods & Services" payments sent** (not received) for the tax year.

Key fields:
- Recipient name / email
- Total amount per recipient (aggregate for the year)
- Transaction type = "Payment" or "Business Payment"
- Date

**Exclude:** personal payments ("Friends & Family"), refunds, disputes, transfers
to own accounts. Ask the owner which personal payments were for the business: those count (step 3 of `SKILL.md`).

**1099-K note:** A third-party payment network reports on its own 1099-K what it settled
in goods & services payments, and that goes on neither of the owner's forms. Flag this in output — the accountant
confirms that it was settled that way.

---

## Payouts through a payment processor — Year-end mode

Pull all **transfers to external accounts** (payouts to contractors, not payouts to the
business owner's own bank).

Key fields:
- Recipient name / ID
- Total transferred per recipient for the year
- Payment description / metadata (what each was for)

**Exclude:** payouts to the business's own bank account.

**1099-K note:** Same as for payment platforms, for what was settled by card or by a payment network. An ordinary bank transfer that the processor only carried out is a direct payment. Flag and defer to accountant.

---

## Square — both modes

Square is a peer of the other processors in the payments category, and it holds less of what
this skill needs. Say what it cannot do, in one line, and move on.

**Quarterly mode:** the P&L comes from the ledger, not from Square. Square's payments
list (all locations — `ListPayments` without `location_id` returns only the main one)
gives gross card receipts for the period, useful only as a cross-check that the ledger's
income line is not missing a location. Never substitute it for the P&L.

**Year-end mode:** Square exposes no payments *to* external parties through the
connector — its payouts go to the business's own bank, and contractor pay lives in Square
Payroll, which the connector does not reach. Square contributes nothing to the 1099-NEC
list. Say so by name in the Sources section rather than leaving it out silently.

**1099-K note:** a 1099-K from Square goes to the *business*, for its own
card receipts. That is the business's own income reporting, not a
contractor's; note it for the accountant so gross receipts on the return reconcile to the
processors.

---

## Ramp — both modes

Card transactions with GL and category coding, vendor bills with their approval history,
vendor records, and reimbursements.

- **Quarterly mode:** card spend by category, for the expense side of the estimate. Anything not yet synced to the ledger is spend the P&L does not know about — name it as an adjustment rather than folding it in silently.
- **Year-end mode:** vendor and bill records help confirm a payee list built from the ledger. Ramp is a cross-check, not the source of truth.

Ramp can approve bills and mark them ready to sync. **Nothing in this skill writes.** Read only.

---

## Expensify — both modes

**Read-only search.** Expense reports, individual expenses, receipts, invoices, trips,
category-grouped totals, and approval-state statuses.

- **Quarterly mode:** category-grouped expense totals, for the deduction side.
- **Receipt substantiation is a first-class filter.** Search for expenses with no receipt attached and report the total and the count. That is the line the accountant acts on: an expense without a receipt is a deduction that may not hold.
- Expensify does not carry contractor payee detail suitable for a 1099 list. Do not build one from it.

---

## NetSuite — both modes

P&L via `ns_runReport` for the quarterly path; vendor payments of every type (bill payments, prepayments, checks, card charges), by payee and also where none is named, via
`ns_runCustomSuiteQL` for the year-end path. Same fields as the QuickBooks path. NetSuite
vendor records carry the tax-ID field that stands in for the W-9 signal.

---

## MYOB — quarterly mode only

**Read-only, and P&L-side only.** MYOB gives net profit with monthly or quarterly breakdown
and a prior-year comparison — which is exactly the input the quarterly estimate needs.

What it cannot do:

- **No contractor or payee detail.** MYOB has no role in 1099 prep. Say so and fall back to another connected source, or a CSV for the payee list.
- **No bank balances.**
- **About three financial years** — the current and prior two, as far as we know; check the first date returned.

Resolve the business financial-year dates once before pulling the P&L and reuse them. Any
"last quarter" or "FYTD" reference means the financial year, not the calendar year, unless
the owner says otherwise — and if the financial year is not the calendar year, say which
basis the estimate is on, because the accountant needs that stated.

---

## Zoho Books — both modes

No report endpoints, so both modes are assembled from document lists and labelled
as such.

**Quarterly mode.** `list_invoices` (without drafts and voided ones) and `list_expenses` for January 1 through the quarter end,
summed in the organization's own currency: an invoice on `total` times the `exchange_rate` it carries, an expense on `bcy_total`.
The sum that `response_option=3` gives names no currency. Income minus expenses is the net figure for the estimate —
**an invoiced-and-recorded estimate, not a P&L.** Say that in the output; the
accountant confirms basis. `get_organization` supplies `country_code`,
`currency_code`, and `fiscal_year_start_month` for the Step 0 country check
and the YTD dates.

**Year-end mode.** `list_contacts` with `contact_type=vendor`, reading
`track_1099` (Zoho's own 1099-eligible flag) and `tax_id_type` / tax ID
presence as the W-9 signal. Then `list_expenses` for the whole tax
year, for an expense can name no vendor, and a search by `vendor_id` leaves it out. Sum them by vendor and payment year in US dollars: on `bcy_total`, the amount in the organization's own currency, where that
is the US dollar, else on the `total` of an expense in US dollars. Any other amount is not known in US dollars (step 2 of `SKILL.md`).

**What it cannot do:** there is no bill object and no vendor-payment list, so
only expenses count toward each payee's total. A vendor paid through bills in
Zoho Books is invisible here — say so, and ask for the **Payments Made** or
a like export from Reports that lists each payment by vendor (**Vendor Balances** lists what is still owed, so a vendor paid in full can be missing) for the payee list when the business
uses bills.

---

## Desktop / CSV fallback

If any connector is unavailable, ask the user to:
1. Export a P&L from their ledger as CSV (QuickBooks: Reports → Profit & Loss → Export; Xero: Reports → Profit and Loss → Export; Zoho Books: Reports → Profit and Loss → Export). For the year-end path ask for the year's payments by payee instead, for a P&L can leave out who was paid and on which day: QuickBooks' Transaction List by Vendor (where it stands and how to read it: steps 2 and 3 of "When the connector returns totals with no payee breakdown"), Xero's Cash payments by vendor report, with every account they pay from, Zoho Books' Payments Made report by vendor and its list of expenses, for what was paid without a bill, or the like from another ledger, and the payments that name no payee where that leaves them out. Xero's 1099 report or its Payable Invoice Summary does not take the place of that one: the first leaves out every contact not set up for it, the second the day of each payment and what was paid without a bill

When reading uploaded CSVs, look for these columns (names vary by export):
- P&L: `Description`, `Amount`, `Type` (Income / Expense)

If columns don't match, ask the user to identify the payee name and amount columns.
