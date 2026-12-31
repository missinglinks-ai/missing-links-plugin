<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are edited to read without them (lines 53, 62), and lines on Forms 1099-NEC and 1099-MISC are edited to the IRS rules of December 2026 (lines 48-49, 52-54, 56-57, 59, 62-64, 67-68), and lines on the estimate safe harbor and its assumptions are edited (upstream lines 28-29, 32-33, 36-37); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Output Formats

The document structure for each of the two paths. Both open with the not-tax-advice line
in the header itself, not just in chat.

---

## Path 1 — Quarterly estimated tax summary

Sections in this order:

1. **Header** — H2 reading "Estimated tax summary", the quarter, and the **tax year**.
   Subline: prepared date, the year the rate tables came from, and "For review by your
   accountant."

2. **YTD snapshot** — Bold lines showing YTD net profit with its date range, estimated
   annual net profit annualized from YTD, and the assumed business type (sole proprietor,
   S-corp, and so on). Flag the business type as assumed, not confirmed.

3. **Self-employment tax** — The SE tax calculation on **annualized** net profit: times
   92.35%, times 15.3%, and the deductible SE half.

4. **Federal income tax estimate** — Adjusted net income, the assumed bracket (default 22%,
   with a note to confirm with the accountant), and the federal estimate.

5. **Total estimated annual liability** — SE tax plus federal income tax.

6. **Quarterly payment** — Total liability minus payments already made and any catch-up, divided by the
   installments of that tax year still to come, one due today included, with the dollar amount (before any tax withheld from pay) and the due date. Any missed quarter
   gets its own catch-up line, separate from the next payment.

7. **Safe harbor note** — Remind the owner that each installment is judged on its own date: by then, estimated
   payments and tax withheld from pay should together reach, for most people, a quarter for each due date so far of
   100% of prior-year tax (110% if prior-year AGI exceeded USD 150k, USD 75k if married filing separately) or of 90%
   of this year's.

8. **Assumptions** — Bullet every assumption: bracket rate, business structure, state
   taxes excluded, deductible SE half included, tax withheld from pay not taken off, and
   deductions not applied (home office, QBI, depreciation).

---

## Path 2 — 1099 prep package

Sections in this order:

1. **Header** — H2 reading "1099 prep list" and the tax year. Subline: prepared date,
   "For review by your accountant," and "Not tax advice."

2. **Summary** — Bullet counts: total payees paid, number needing a 1099-NEC and a 1099-MISC (at or
   above the limit for that kind and year, such as USD 2,000 for 2026 services (USD 2,100 for 2027), or any backup withholding), number still to be confirmed, such as a corporation (counted apart), number without a tax number on file with the filing deadline
   noted, and number near-threshold flagged for review.

3. **1099-NEC and 1099-MISC candidates tables** — One per form. Columns: payee name, required or a candidate still to be confirmed (step 3 of `SKILL.md`), total to report (a range while an amount is in doubt, step 2), kind of payment, with an amount for each kind that has a box of its own on the form (rent, royalties, prizes and awards, an attorney's gross proceeds) and for backup withholding, data sources, W-9
   status (tax number on file, no tax number on file, unknown), notes: an exemption to verify, sales tax or repaid travel expenses in the total, a payment for several things that nobody could divide yet, a likely duplicate (of a payee or of a payment), or "ask the owner" where a candidate waits for anything else. No note speaks of the kinds of payment that step 2 leaves out.

4. **Missing W-9 action list** — Numbered list of the flagged payees with no tax number on file (step 4 of `SKILL.md`), landlords and others as well as contractors, to ask for a W-9
   before filing, with amounts paid and a reminder to request the form. Say that a form that is due is filed on time also without it, with the box for the number left blank where the payee gave none. Say too that what is paid to a payee who has given none is subject to backup withholding (box 4), so far as it has to be reported, and from the year's first payment where a form was due for the year before, for the accountant to settle.

5. **Near-threshold table** — Payees near the limit for their kind of payment (step 3 of `SKILL.md`; none for royalties), flagged for accountant review,
   with a note to verify no additional payments were missed.

6. **Card and app payments** — Amounts left out because they are for the processor to report on
   Form 1099-K, even where a small payee gets none, by payee, so the accountant can check them and confirm that each was settled that way. Say, too, that a payment of which nobody knows how it was made is in the totals.

7. **Next steps checklist** — Action items for the accountant: collect missing W-9s,
   confirm that a W-9 came in for each tax number on file, confirm unknowns, review near-threshold payees, verify the exemptions and any sales tax or repaid travel expenses in the totals, confirm
   card and app payments left out, ask the owner about the four kinds of payment that step 2 of `SKILL.md` leaves out and, from the forms for 2026 on, about tips, with the occupation they came from, and overtime, which have boxes of their own, and file on time. For 2026 payments: 1099-NEC to payees and the IRS by February 1, 2027; 1099-MISC to payees by February 1, 2027 (February 16 if it reports box 8 or 10), to the IRS by March 1, 2027 on paper or March 31, 2027 if e-filed. For another year these are January 31, February 15, February 28 and March 31, or the next business day where one falls on a weekend or a legal holiday.
