---
name: tax-season-organizer
description: >
  Prepares tax-season materials for the owner's accountant, not tax advice.
  US federal tax; a non-US business gets its closed-books packet instead. Two
  modes: (1) quarterly estimated tax from YTD net income in the ledger (MYOB,
  NetSuite, QuickBooks, Xero, or Zoho Books); (2) year-end 1099 prep, scanning
  the ledger for contractors paid over USD 600 into a
  1099-NEC list with missing W-9 flags.

  Any tax request routes first to /tax-prep, which confirms the books are
  closed and reconciled before running this skill. Use this skill directly
  only when the owner says the period's books are already closed: "books are
  closed, now do the 1099s," "run the quarterly estimate off the closed
  numbers," or "just the contractor W-9 list."
---
<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are edited to read without them (lines 8, 37, 124, 126, 157-158, 202), and lines on Forms 1099-NEC and 1099-MISC are edited to the IRS rules of December 2026 (lines 38, 40, 50, 115, 124, 126, 130, 134, 136, 138-140, 142, 146-148, 156-159, 180), and a name alone no longer makes two entries one payee (lines 134), and lines on the tax years, their figures and how far back MYOB reports are edited (upstream lines 34, 68, 77, 93, 167-169, 182, 200); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->

# Tax Season Organizer

> **Framing:** This skill produces prep material for a CPA, not tax advice. Say so early
> and state every assumption explicitly so the accountant can adjust.

## Quick start

Determine which mode the user needs, pull the relevant data, calculate or compile,
and deliver a structured document the accountant can work from directly.

```
User: "what do I owe for estimated taxes this quarter?"
→ Pull YTD P&L from QuickBooks
→ Calculate estimated federal income tax + SE tax
→ Subtract payments already made this year
→ Show Q-specific amount due with due date and assumptions stated
→ Output: "Estimated Q2 payment due June 15: USD X — see full breakdown below"

User: "I need to send out 1099s"
→ Pull all contractor/vendor payments from QuickBooks
→ Identify payees at the limit for the payment year or more (USD 600 through 2025, USD 2,000 for 2026, USD 2,100 for 2027), and any you took backup withholding from
→ Flag records missing W-9 / EIN
→ Output: 1099-NEC and 1099-MISC candidate lists + missing W-9 action list
```

## Step 0 — Check the country first

Both paths below are **US federal tax**: self-employment tax, the federal bracket table, 1099-NEC and W-9. Before choosing a mode, read `Country` from the `## Business context` block (rule: `../../shared/currency-and-locale.md`). If it is absent, ask.

- **US** → continue to Determine mode.
- **Anything else** → say so in one line and stop the US math: *"The quarterly-estimate and 1099 paths here are built for US federal tax. Your books are in the UK, so I'll get your closed-books packet ready for your accountant instead of a US estimate."* Then offer `/close-month` for the periods in scope. Do not run a US calculation on a non-US business, and do not relabel one as a generic estimate.

Both paths work in US dollars, and every amount carries its currency code; the 1099 limit is US law, in US dollars, and is named as such with the payment year. For books in another currency, ask the owner for the figures in US dollars and convert none by yourself: a payment that nobody knows in US dollars is told to the owner in its own currency (step 5 of Path 2). The 1099 instructions name no exchange rate; the IRS's general rule is the rate on the day paid, using any posted rate consistently. Ask the accountant to confirm it.

## Determine mode

Read the user's message and context to decide which path applies:

- **Quarterly estimate** — keywords: estimated payment, quarterly taxes, how much to set aside, safe harbor, Q1/Q2/Q3/Q4
- **Year-end 1099 prep** — keywords: 1099, 1099-NEC, year-end, contractors, W-9, send 1099s, file 1099s
- **Combined** — some users will ask "year-end summary" and need both. Run quarterly last; run 1099 prep first since it drives the most action items.

If the intent is ambiguous, ask: "Are you looking at your estimated tax payment for this quarter, or are you preparing 1099s for your contractors — or both?"

---

## Path 1: Quarterly estimated tax

### 1. Pull YTD financials

Use the connected ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books — peers, per `../../shared/connector-neutrality.md`) to pull a Profit & Loss report for the tax year of the installment asked about, from January 1 of that year through the last day of the most recently completed quarter in it. With no installment named, take the next one whose due date has not passed (the dates in [reference/calculation-assumptions.md](reference/calculation-assumptions.md), which move past weekends and holidays): the one due in January belongs to the year before, so pull that whole year, or, asked before that year has ended, through its last full month. Where no quarter of the year has ended yet, pull through its last full month, or ask for the figures where there is none, and say which period they cover. Capture:
- **Gross revenue** (total income)
- **Total expenses** (operating expenses, COGS, etc.)
- **Net ordinary income** = revenue − expenses

If no ledger is connected, ask the user to upload a P&L as CSV or paste the key numbers. For field names and query approach per ledger, see [reference/connector-queries.md](reference/connector-queries.md).

### 2. Ask about prior estimated payments

Before calculating, ask: "How much have you already paid in estimated taxes for that tax year?" and "Is federal income tax withheld from your pay, or from a spouse's on a joint return?" If the user doesn't know, note that you'll calculate total liability — they can subtract payments themselves or check with their accountant.

### 3. Calculate estimated liability

See [reference/calculation-assumptions.md](reference/calculation-assumptions.md) for the full math and the assumptions table you must include in output.

**First, annualize.** The math runs on projected full-year net profit, not YTD:
`annualized net = YTD net ÷ months elapsed × 12`. Show both, labeled. Seasonal
business: ask rather than straight-lining.

Short version, all six steps running on **annualized** net profit:
1. **SE tax** = annualized net profit × 0.9235 × 0.153 (then halve it — the deductible half offsets income)
2. **Adjusted net** = annualized net profit − (SE tax / 2)
3. **Federal income tax** = apply the bracket rate appropriate to the user's business type and estimated annual income (default to 22% unless the user tells you their bracket; note this assumption explicitly)
4. **Total annual liability** = federal income tax + SE tax
5. **Quarterly payment** = (total annual liability − payments made − any catch-up shown on its own line) ÷ installments of that tax year still to come, one due today included (after the September due date until the January one, that is one)
6. **Safe harbor check** — note whether the user should verify against prior-year tax (100% of prior year, or 110% if prior-year AGI > USD 150k, USD 75k if married filing separately), judged installment by installment, a quarter by each due date, with tax withheld from pay counted in (the safe harbor rule in [reference/calculation-assumptions.md](reference/calculation-assumptions.md))

**If a due date has already passed unpaid**, name it and show the catch-up on its own
line, separate from the next payment. Penalty and interest go to the accountant — flag
that they apply, never estimate them. With no quarters left, it is due with the return.

### 4. State assumptions and deliver output

The full section-by-section document structure is in
[reference/output-formats.md](reference/output-formats.md).

Two things that are not negotiable: the **tax year appears in the header**, and the
**Assumptions section lists every assumption** — bracket rate, business structure, state
taxes excluded, deductible SE half, and the deductions not applied. The accountant adjusts
from those levers, so leaving one out costs them a rebuild.

---

## Path 2: Year-end 1099 prep

### 1. Pull contractor payments from all sources

Query each connected source for **all payments made to individuals or businesses** in the tax year, whatever each was for: the list needs those for services, rent, royalties, prizes or awards, and to attorneys, and the owner hears of the others that can need a form (step 5). Do not include an employee's wages, prizes, awards and repaid expenses (but for those of step 2, paid after the employee's death), payments for goods alone (but for the fish of step 2, and the parts and materials of step 3), telephone, freight, storage and the like, refunds, internal transfers, or anything private: none of these needs one of the two forms, whether it was paid in money or in work or goods. A payment from which tax was withheld under the backup withholding rules stays, whatever it was for. Count payments, not bills: a list that has both has one payment in it twice. A search or a report by vendor can leave out a payment that names no payee: look for those too, and ask the owner who got them (step 2).

**The ledger — try the live connector first, fall back to a CSV export.** QuickBooks
may return only category-level totals with no payee breakdown, in which case you need the
user to export a Transaction List by Vendor. Xero supplies bills and payments by contact,
and a 1099 report summary for US organisations. The detection logic, the exact wording to
ask with, and the column mapping per ledger are in
[reference/connector-queries.md](reference/connector-queries.md).

**Payment platforms:** Pull all "Goods & Services" payments sent, and ask the owner which personal transfers paid for the business. What a card processor or a third-party payment network settled is for them to report, on Form 1099-K (step 3).

**Payouts through a payment processor:** Pull all transfers/payouts made to external parties. Same 1099-K caveat as for payment platforms applies to what was settled by card or by a payment network. An ordinary bank transfer that the processor only carried out is a direct payment.

**Square:** holds no payments to external parties through the connector (payouts go to the owner's own bank; contractor pay is in Square Payroll, which it does not reach). Name it as a source with nothing to contribute rather than dropping it silently; the 1099-K note applies to the business's own receipts. Detail in [reference/connector-queries.md](reference/connector-queries.md).

**Desktop/CSV:** If the user uploads a CSV directly (without going through QuickBooks export), map columns: payee name, amount and currency, date, what it was for, payment method, EIN/SSN status.

### 2. Aggregate by payee

Ask the owner, once for the whole list, for what no source shows: who got a payment, what it was for (and how much for each thing, where there are several), how it was paid or settled, in which year, and how much it was in US dollars.

**This list leaves out four kinds of payment.** The packet names all four in the same words every time, with no payee and no amount, for the accountant to ask the owner:

- payments to a payee who is not a US person for tax. An address abroad does not say so: a US citizen who lives abroad gives a W-9 like anybody else. While nobody knows, the payee stays on the list, and the request for a W-9 settles it: a foreign person answers with another form, such as a Form W-8
- license fees that are no royalties, medical care, settlements and damages (but for the money that goes to an attorney), what an employee who died was still owed (wages, vacation pay and the like), fish bought for cash to sell on, a prize whose winner paid for the chance of it, as with a raffle ticket (Form W-2G is for those), and any other income of the payee that is not for services, rent, royalties, a prize or an award. Some of these need a form below the year's limit too
- work or goods given in place of money, which count at their value
- a payment of which the owner can't name the payee, the purpose, the year or the amount in US dollars

Combine across sources and sum payments by individual or business entity, each kind that has a limit of its own apart (step 3): services; rent, prizes and awards; royalties; and gross proceeds paid to an attorney. A prize or an award for work done is for services: it counts there, and not among the prizes and awards. One payment can be for several things, such as a machine with its operator (rent and services), or goods (but for the parts and materials of step 3) and the work of putting them in: each part counts where it belongs, by what the contract, the invoice or the owner says. A payment that two sources show counts once: where you can't tell, ask the owner. While nobody can say how much each part is, or whether two entries are one payment, every total that the amount may belong in is a range, from without it to with all of it, such as USD 2,500 to 3,500. A total in which it counts however it is divided holds it whole: for a payment for rent and a prize, that is rent, prizes and awards together. Step 3 goes by the upper end of a range, and where only that end reaches the limit the form is a candidate. Two vendor records, or entries of two sources, are one payee for sure only where the tax number is the same: compare the two and write neither down. The same or a similar name ("John Smith" vs "John A. Smith") or e-mail address makes them likely duplicates: flag these for human review rather than auto-merging, and ask the owner. Where a source tells its payees apart by name only, as an export can, one name can stand for two payees: ask about that too. Where nobody can say, a form that is due only because payments under that name were added up is a candidate (step 3).

### 3. Apply the limit for the year the payment was made
**Choose the limit by the year of payment:** USD 600 for payments made in 2025 and earlier; USD 2,000 for payments made in 2026; USD 2,100 for payments made in 2027; later years are adjusted for inflation, so read that year's figure. Sources, read 30 Dec 2026: IRS Instructions for Forms 1099-MISC and 1099-NEC (revision 12/2026), https://www.irs.gov/instructions/i1099mec, and for 2027 Rev. Proc. 2026-35, https://www.irs.gov/pub/irs-drop/rp-26-35.pdf. A state may have its own limit: say so and have the accountant check it.
- **First leave out card and business app payments:** payments by credit or payment card, and payments for goods or services through a payment app or other third-party network, are reported on Form 1099-K by the processor, not on your 1099-NEC or 1099-MISC, even below the processor's own threshold. Take them out of each payee's total and list them apart. A personal (friends-and-family) transfer stays in, and so do an ordinary bank transfer that an app or a processor only carried out and a payment of which nobody knows how it was made.
- **Flag for 1099-NEC:** any payee paid the year's limit or more for services (contractors, freelancers, consultants, attorneys' fees, prizes and awards for services; not employees), with the parts and materials used for a service where supplying them was incidental to it
- **Flag for 1099-MISC:** any payee paid the year's limit or more for rent, prizes and awards together (no prize or award for services, and none won with a paid ticket, step 2). Other limits, for 2026 as for the years before: gross proceeds paid to an attorney, as in a settlement, USD 600 (box 10), royalties USD 10 (box 2; surface royalties are rent)
- **Backup withholding (both forms):** any payee you took backup withholding from (not wage withholding) is flagged for 1099-NEC or 1099-MISC, whatever the amount and whoever the payee. The payments say which form it is, and the packet how much was withheld (box 4)
- **Near-threshold alert:** flag payees USD 200 or less under the limit for that kind of payment (for 2026: from USD 1,800 where it is USD 2,000, from USD 400 for attorney gross proceeds; for 2027 from USD 1,900 where it is USD 2,100; not for royalties) — accountant may want to verify

One payee can have both forms. A form counts as required only where nothing is left to confirm on whether it is due, else as a candidate: so it is where a payee reaches the limit only with payments of which nobody knows how they were made, only with a part of a payment that may not count or may belong on the other form (step 2 and below), or only together with a likely duplicate.

Corporations (Inc., Corp., LLC taxed as C or S corp), tax-exempt organizations and governments generally do not need a 1099-NEC, or a 1099-MISC for rent, royalties, prizes and awards, and a real estate agent or property manager none for the rent they pass on. Some awards need none either: the IRS instructions name them, under box 3 and "Exceptions", such as a scholarship, or an award for past achievements, as in a civic or a scientific field, that the winner did not apply for, owes no work for and had the payer give to a charity. And two parts of a payment do not count: sales tax, where the law puts it on the business as the buyer and the payee only collects it, and a contractor's travel expenses that were paid back and that the contractor accounted for. Note each of these, but flag it for accountant confirmation. Legal services are different: attorneys' fees (1099-NEC) and gross proceeds (1099-MISC box 10) are reported even to an incorporated law firm.

### 4. Check W-9 status

For each flagged payee, note whether the ledger holds a tax number. It does not say that the W-9 itself came in, so the packet asks for that. Mark as:
- ✅ Tax number on file (EIN/SSN recorded in the ledger's vendor or contact record)
- ⚠️ No tax number on file — ask for a W-9 before filing. A form that is due is filed on time also without it, with the box for the number left blank where the payee gave none. What is paid to a payee who has given none is subject to backup withholding (box 4), so far as it has to be reported, and from the year's first payment where a form was due for the year before: say so, for the accountant to settle
- ❓ Unknown — cannot determine from available data

### 5. Deliver the 1099 prep package

The full section-by-section structure is in
[reference/output-formats.md](reference/output-formats.md).

The parts that carry the most weight: the **missing-W-9 action list**, because the payees
have to answer it and the 1099-NEC is due January 31 (February 1, 2027 for 2026 payments, as January 31 is a Sunday: the next business day), and the **card and app payments** that were left out, for the accountant to confirm.

**As you hand the packet over, tell the owner** of each payment of the four kinds that the list leaves out (step 2), and of each one of which nobody knows how it was made: the payee, the amount and what to find out. Where the payee or the amount is unknown, say so ("payee unknown"), and say which payment it is by what the source shows of it, such as its date, its reference or its sum in its own currency.

---

## Guardrails

- **Name the tax year in every output.** The brackets, wage base, and due dates in
  [reference/calculation-assumptions.md](reference/calculation-assumptions.md) are
  **2026 and 2027 figures**. From January to April 2027, 2026 is the year just ended, and
  the installment due January 15, 2027 belongs to it; 2027 figures apply from the April 15, 2027 installment on. Say which year each figure belongs to. Preparing any
  other year: say so loudly before showing any number, then cite current figures from
  IRS.gov or ask the owner. **Never invent a bracket, a wage base, or a due date.**
- **Not tax advice.** Open every deliverable with this: "Prepared for review by your accountant — not tax advice." Include it in the document header, not just in chat.
- **State every assumption.** If you assumed a 22% bracket, say so. If you excluded state taxes, say so. The accountant will adjust; give them the levers.
- **Don't merge payees automatically.** Flag likely duplicates for human review.
- **Don't file anything.** The output is prep material. Filing is out of scope.
- **Corporation exemption is a judgment call.** Note it; don't auto-exclude.
- **Never reproduce a contractor's SSN or a full bank or card number** in the packet, the chat, or a rendered page. A business EIN on a 1099 is the one designed exception (`../../shared/personal-data.md`).

## More sources

- **Gusto** — payroll actually run: wages, withholdings, and contractor payments. This deepens both modes — quarterly estimates stop guessing at payroll figures, and 1099 prep can reconcile contractor payments against what Gusto already filed. When Gusto shows a 1099 was already issued for a payee, flag it rather than double-preparing.
- **Xero** — P&L for the quarterly path; bills and payments by contact for the payee list; and, for a US organisation, a 1099 report summary that starts the Path 2 list. Queries in `reference/connector-queries.md`.
- **Ramp, Expensify** — card spend and expense detail for the deduction side of the quarterly estimate, and vendor payment detail that helps confirm the 1099 list is complete. Expensify's receipt filter finds the expenses that will not survive substantiation, which is the flag an accountant most wants before filing.
- **MYOB** — P&L only, for MYOB shops. Read-only, about three financial years of history, **and no contractor or vendor payee detail** — so it feeds the quarterly estimate and plays no part in 1099 prep.

Same tax math, same accountant packet. More sources, fewer assumptions to state.

## Output

**Deliver the estimate or 1099 package per the owner's stored output preference — never default to a markdown file.** Check the `## Business context` block's `Output preference` (shared style guide rule, `../../shared/artifact-style.md`):

- **Visual artifact (the default):** render the summary as an HTML page in the house style — the estimate or 1099 count as the lead stat tile, the assumptions table, missing W-9s as rows with a pill each, and the deadline up top. Open with the not-tax-advice line. The accountant documents themselves keep the structure in `reference/output-formats.md`.
- **docx / md / notion / canva preference:** deliver the same content in that form — a DOCX or markdown file, a Notion page created via the connector (named destination, never overwriting), or a Canva Doc created via the Canva connector (a new design each run, named with the date; tables become lists); fall back to the visual artifact if Notion or Canva is not connected — and say that is why.
- **Best for skill:** use the visual artifact — this output is a status page over accountant-bound documents.

## After the packet

The estimate or the 1099 package is in the accountant's hands, assumptions stated. The natural next step is "close the month" — `/close-month` keeps the next estimate running on reconciled numbers instead of the raw register. Also nearby: "cash forecast" (`cash-flow-snapshot`) to confirm the payment clears on its due date, and "who owes me money" (`invoice-chase`) if collections need to cover it. Offer at most three, and skip any offer the owner already declined this session.

## Reference files

- [reference/calculation-assumptions.md](reference/calculation-assumptions.md) — full tax math, 2026 and 2027 brackets and due dates, SE tax walkthrough, YTD-vs-annualized, missed quarters
- [reference/output-formats.md](reference/output-formats.md) — document structure for both the quarterly summary and the 1099 package
- [reference/connector-queries.md](reference/connector-queries.md) — how to pull data from each ledger (MYOB, NetSuite, QuickBooks, Xero, Zoho Books), Square, including the vendor-level fallback
- [reference/gotchas.md](reference/gotchas.md) — Good / Bad patterns for common failure modes
- [reference/examples/quarterly-estimate.md](reference/examples/quarterly-estimate.md) — worked quarterly estimate example
- [reference/examples/year-end-1099.md](reference/examples/year-end-1099.md) — worked year-end 1099 prep example

## Using a tool that isn't listed

The connectors named in this skill are the tested paths, not a wall. If the owner wants this flow to use a tool that isn't connected or listed, offer `build-connector` — it checks the connector directory first and connects through Zapier otherwise, never hand-building against a raw API. Once the connection exists, the tool joins this skill like any other optional connector, under the same approval gates.
