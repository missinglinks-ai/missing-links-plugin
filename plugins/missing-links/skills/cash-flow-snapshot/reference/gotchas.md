<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are edited to read without them (lines 13, 18, 20, 25), and the rule for an invoice without a balance due is edited to take off every payment and credit note once (lines 13), and the rule for a mean lag of about nothing is edited to look at how much the lags differ (lines 61-62); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Gotchas — cash-flow-snapshot

Known edge cases and connector failure modes.

---

## 1. QuickBooks AR aging includes invoices already collected

**Bad:** Including fully-paid invoices from the AR aging report inflates inflow
projections. QuickBooks sometimes shows USD 0-balance invoices in aging exports.

**Good:** Filter AR rows to `balance_due > 0` before computing inflows. If the
connector doesn't expose balance_due, work out what is still open. A customer can pay through a
processor, by bank transfer, by check or in cash, and one payment can stand in the ledger, in
the bank's entries and at the processor: count it once, before the processor's fee and less what
was refunded. A processor's payout to the bank is not a payment by the customer. Ask the owner
about payments that no connected source shows, and about every refund that has no credit note
beside it. Where the customer no longer owes that money, as for goods that came back, the
refund counts as a credit note. Then subtract the credit notes and every payment on that invoice
from the invoice total before including it.

---

## 2. Processor settlement lag varies by transaction type

**Bad:** Assuming all processor receipts settle in 1–2 business days. A processor holds
funds differently for disputes, new sellers, and high-value transactions — using
a flat settlement assumption produces overconfident inflow timing.

**Good:** Compute settlement lag from actual `transaction_date` → `completed_date`
pairs in the processor's transaction history. Use the computed mean and stddev per
customer or transaction type.

---

## 3. CSV column names are inconsistent across accounting exports

**Bad:** Requiring exact column names like "Date", "Amount", "Type". QuickBooks
CSV exports use "Transaction Date", "Amount", "Transaction Type". Wave uses
"Date", "Amount", "Account Type". Rigid parsing fails silently.

**Good:** Fuzzy-match column headers (date → transaction date → txn date;
amount → debit/credit; type → category → account type). Show the header row
to the user and confirm mapping before computing — one question beats a silent
wrong forecast.

---

## 4. Fixed costs hidden in one-off AP entries

**Bad:** Only pulling recurring line items labeled as "recurring" in QuickBooks.
Many SMBs don't tag fixed costs consistently — rent may appear as a one-off
vendor bill each month.

**Good:** Look for AP entries that appear in 3+ consecutive months with the same
vendor and similar amount (±10%). Treat these as recurring fixed costs in the
forecast. Surface the list to the user: "I'm treating these as fixed monthly
costs — does that look right?"

---

## 5. Confidence band formula breaks when mean payment lag is zero

**Bad:** Dividing stddev by a mean lag of 0 (e.g. immediate payment customers
like Square POS) produces a divide-by-zero error or an infinite band.

**Good:** If mean lag ≤ 1 day, don't attempt the division. Set band_pct to 5% where the standard deviation is ≤ 1 day too
(low variance, near-immediate settlement), else to 30%: half ten days early and half ten days late is a mean of 0 as well.
