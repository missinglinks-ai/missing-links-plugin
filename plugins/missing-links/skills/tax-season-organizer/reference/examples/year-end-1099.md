<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 20, 28, 34, 36-43, 69, 75, 78-79, 84, 86, 88-89, 92, 99), and the title line is edited to label the example fictional (lines 1); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Worked Example: Year-End 1099 Prep (fictional example)

**Scenario:** Marcus owns a digital marketing agency. He asks: "I need to send out
my 1099s — can you pull together a list of who needs one?"

---

## Step 1: Pull contractor payments from all sources

**QuickBooks** (Jan 1 – Dec 31, 2024):

| Vendor | Total paid | 1099 eligible? | EIN/SSN on file? |
|--------|-----------|----------------|-----------------|
| Jenna Torres (copywriter) | USD 8,400 | Yes | Yes |
| Apex Web Solutions | USD 15,200 | Yes | Yes |
| Bob Nguyen | USD 550 | No | No |
| FedEx | USD 320 | No | No |
| Spark Digital Inc. | USD 6,000 | Yes | Yes |


| Recipient | Total sent | Notes |
|-----------|-----------|-------|
| jenna.torres@email.com | USD 1,200 | Likely same as QuickBooks vendor |
| designbymike@gmail.com | USD 2,100 | Not in QuickBooks |
| Bob Nguyen | USD 480 | |


---

## Step 2: Aggregate and deduplicate



---

## Step 3: Apply USD 600 threshold and W-9 check

- Jenna Torres: USD 9,600 ✅ → **1099-NEC required** · W-9 on file (EIN recorded in QB)
- Apex Web Solutions: USD 15,200 ✅ → **1099-NEC candidate** · W-9 on file · Note: may be a corp (confirm)
- Spark Digital Inc.: USD 6,000 ✅ → **1099-NEC candidate** · W-9 on file · "Inc." — likely corp exempt (confirm)
- Northwind Design: USD 2,100 ✅ → **1099-NEC required** · W-9 not on file — must collect
- Bob Nguyen: USD 1,030 ✅ → **1099-NEC required** · W-9 not on file — must collect
- FedEx: USD 320 → below threshold; goods/shipping — not required

---

## Step 4: Output delivered to Marcus

```
## 1099 prep list — 2024
Prepared January 10, 2025 · For review by your accountant · Not tax advice

### Summary
- Contractors paying: 5 candidates identified
- Require 1099-NEC (≥USD 600 for services): 5
- Missing W-9: 2 — action required before January 31
- Corporation exemption review needed: 2 (Apex, Spark)

### 1099-NEC candidates

| Payee | Total paid | Source(s) | W-9 status | Notes |
|-------|-----------|-----------|------------|-------|
| Apex Web Solutions | USD 15,200 | QuickBooks | ✅ EIN on file | "Solutions" — may be corp; confirm exemption with accountant |
| Spark Digital Inc. | USD 6,000 | QuickBooks | ✅ EIN on file | "Inc." — likely corp-exempt; confirm with accountant |

### Missing W-9 action list
These contractors must provide a W-9 before you can file:

   IRS W-9 form: https://www.irs.gov/pub/irs-pdf/fw9.pdf

1099-K to contractors receiving ≥USD 600 in goods & services payments. Your accountant
should confirm whether you still need to issue a 1099-NEC for these two, or whether

### Next steps for your accountant
- [ ] Collect W-9 from Northwind Design (full legal name needed first)
- [ ] Collect W-9 from Bob Nguyen
- [ ] Confirm corporation exemption for Apex Web Solutions
- [ ] Confirm corporation exemption for Spark Digital Inc.
- [ ] File 1099-NECs by January 31, 2025
- [ ] File 1096 transmittal with IRS by January 31, 2025
```
