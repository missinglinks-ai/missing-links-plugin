<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are edited to read without them (lines 20, 28, 34, 36-43, 69, 75, 78-79, 84, 86, 88-89, 92, 99), and the title line is edited to label the example fictional (lines 1), and lines on Forms 1099-NEC and 1099-MISC are edited to the IRS rules of December 2026 (lines 10, 16, 20, 34, 36-43, 47, 49-53, 65-67, 69, 73-79, 82, 84, 86, 88-92, 99), and a line on a payee who needs no form is removed (upstream lines 95), and a line that has the W-9s confirmed is added below the one that has a W-9 collected; see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Worked Example: Year-End 1099 Prep (fictional example)

**Scenario:** Marcus owns a digital marketing agency. He asks: "I need to send out
my 1099s — can you pull together a list of who needs one?"

---

## Step 1: Pull contractor payments from all sources

**QuickBooks** (Jan 1 – Dec 31, 2024; checks and bank transfers):

| Vendor | Total paid | 1099 eligible? | EIN/SSN on file? |
|--------|-----------|----------------|-----------------|
| Jenna Torres (copywriter) | USD 8,400 | Yes | Yes |
| Apex Web Solutions | USD 15,200 | Yes | Yes |
| Bob Nguyen | USD 950 | No | No |
| FedEx | USD 320 | No | No |
| Spark Digital Inc. | USD 6,000 | Yes | Yes |

**Payment platform** (goods & services payments sent, 2024, which it settled as a third-party payment network):

| Recipient | Total sent | Notes |
|-----------|-----------|-------|
| jenna.torres@email.com | USD 1,200 | Likely same as QuickBooks vendor |
| designbymike@gmail.com | USD 2,100 | Not in QuickBooks |
| Bob Nguyen | USD 480 | |

**Payouts through a payment processor** (not connected — skipped)

---

## Step 2: Aggregate and deduplicate

Cross-referencing QuickBooks and the payment platform:

| Payee | Paid directly | Through the platform | Notes |
|-------|-----------|--------|-------|
| Jenna Torres | **USD 8,400** | USD 1,200 | Likely the same person — email match; asked, Marcus confirms it. No form hangs on it: only what was paid directly counts |
| Apex Web Solutions | **USD 15,200** | — | |
| Spark Digital Inc. | **USD 6,000** | — | |
| Northwind Design (owner unknown) | — | USD 2,100 | Not in QuickBooks; payee name unknown |
| Bob Nguyen | **USD 950** | USD 480 | Likely the same person — same name; asked, Marcus confirms it. No form hangs on it: only what was paid directly counts |
| FedEx | USD 320 | — | Freight — not counted |

---

## Step 3: Apply the USD 600 threshold (the limit for payments made in 2024) and W-9 check

- Jenna Torres: USD 8,400 ✅ → **1099-NEC required** · tax number on file (EIN recorded in QB)
- Apex Web Solutions: USD 15,200 ✅ → **1099-NEC candidate** · tax number on file · Note: may be a corp (confirm)
- Spark Digital Inc.: USD 6,000 ✅ → **1099-NEC candidate** · tax number on file · "Inc." — likely corp exempt (confirm)
- Northwind Design: nothing paid directly → no 1099-NEC, so no W-9 needed
- Bob Nguyen: USD 950 ✅ → **1099-NEC required** · no tax number on file — ask for a W-9
- FedEx: USD 320 → below threshold; goods/shipping — not required

---

## Step 4: Output delivered to Marcus

```
## 1099 prep list — 2024
Prepared January 10, 2025 · For review by your accountant · Not tax advice

### Summary
- Contractors paid: 5
- Require 1099-NEC (≥USD 600 for services, the limit for 2024 payments): 2 (Jenna Torres, Bob Nguyen); 2 more (Apex, Spark) only if the corporation check says so
- Near the limit: 0
- No tax number on file: 1 — action required before January 31
- Corporation exemption review needed: 2 (Apex, Spark)

### 1099-NEC candidates

| Payee | Due? | Total to report | Kind | Source(s) | W-9 status | Notes |
|-------|------|-----------|------|-----------|------------|-------|
| Jenna Torres | Required | USD 8,400 | Services | QuickBooks | ✅ EIN on file | — |
| Apex Web Solutions | Candidate | USD 15,200 | Services | QuickBooks | ✅ EIN on file | "Solutions" — may be corp; confirm exemption with accountant |
| Spark Digital Inc. | Candidate | USD 6,000 | Services | QuickBooks | ✅ EIN on file | "Inc." — likely corp-exempt; confirm with accountant |
| Bob Nguyen | Required | USD 950 | Services | QuickBooks | ⚠️ No tax number on file | — |

### Missing W-9 action list
Ask these payees for a W-9 before you file. A form that is due is filed on time also without it, with the box for the number left blank where the payee gave none. What is paid to a payee who has given none is subject to backup withholding (box 4), so far as it has to be reported, and from the year's first payment where a form was due for the year before: settle with your accountant what to hold back.

1. **Bob Nguyen** — paid USD 950. No tax number on file.
   IRS W-9 form: https://www.irs.gov/pub/irs-pdf/fw9.pdf

### Card and app payments
These went through the payment platform as goods & services payments. They are for it to report on
Form 1099-K, even where a small payee gets none, so they are in no total above:
Jenna Torres USD 1,200 · Northwind Design (owner unknown) USD 2,100 · Bob Nguyen USD 480.
Please confirm that each was settled that way. A payment of which nobody knows how it was made is in the totals.

### Next steps for your accountant
- [ ] Collect W-9 from Bob Nguyen
- [ ] Confirm that a W-9 came in from Jenna Torres, Apex Web Solutions and Spark Digital Inc.
- [ ] Confirm corporation exemption for Apex Web Solutions
- [ ] Confirm corporation exemption for Spark Digital Inc.
- [ ] Confirm the card and app payments left out
- [ ] Ask Marcus about the four kinds of payment that this list leaves out: payments to a payee who is not a US person for tax;
      license fees that are no royalties, medical care, settlements and damages (but for the money that goes to an attorney), what an employee who died was still owed (wages, vacation pay and the like), fish bought for cash to sell on, a prize whose winner paid for the chance of it, as with a raffle ticket (Form W-2G is for those), and any other income of the payee that is not for services, rent, royalties, a prize or an award. Some of these need a form below the year's limit too;
      work or goods given in place of money, which count at their value; and a payment of which the owner can't name the payee, the purpose, the year or the amount in US dollars
- [ ] File 1099-NECs by January 31, 2025
- [ ] File 1096 transmittal with IRS by January 31, 2025
```
