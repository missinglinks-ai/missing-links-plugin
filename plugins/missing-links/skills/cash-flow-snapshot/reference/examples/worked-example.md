<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are edited to read without them (lines 3, 18, 73, 87), and the title line is edited to label the example fictional (lines 1), and the lines on the band are edited to give the average lag that the table above them gives and to take the band off and onto the expected inflows (lines 45, 47-48, 50, 85), and the lines on the costs, the three windows, the risks and the summary are edited to put every date in its own window, to count the monthly costs in every month and to begin with a balance (lines 4, 27-29, 52-54, 60-62, 64-65, 72, 75-78, 80-83, 92), and the summary is given as the Markdown table that the skill asks for (lines 71, 75-78, 80-83), and the end of the code fence around it is removed (upstream lines 90); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Worked example — cash-flow-snapshot (fictional example)

**Scenario:** Small services business. QuickBooks connected. Three
active customers, monthly payroll, office rent. The forecast is made on April 22, 2026.

---

## Input data (pulled from connectors)

**AR aging (QuickBooks):**

| Customer       | Invoice | Amount   | Due Date   | Days Outstanding |
|----------------|---------|----------|------------|------------------|
| Acme Corp      | INV-112 | USD 8,400   | Apr 10     | 12               |
| BlueSky LLC    | INV-108 | USD 14,200  | Apr 22     | 0                |
| Crestwood Inc  | INV-115 | USD 6,000   | May 5      | —                |

**Historical payment lag (from the invoices paid in QuickBooks, due date to payment):**

| Customer       | Mean Lag | Std Dev | Payments on Record |
|----------------|----------|---------|--------------------|
| Acme Corp      | 18 days  | 4 days  | 11                 |
| BlueSky LLC    | 7 days   | 2 days  | 8                  |
| Crestwood Inc  | 12 days  | 5 days  | 6                  |

**Fixed costs (QuickBooks recurring AP):**
- Payroll: USD 22,000 — hits the 15th of each month, next May 15
- Rent: USD 3,200 — hits the 1st of each month, next May 1
- Software subscriptions: USD 480 — hits the 1st of each month, next May 1

**Opening balance (QuickBooks):** USD 3,300 as of Apr 22

---

## Step 3 output — adjusted inflow dates

| Customer       | Invoice Amount | Adj. Receipt Date | Notes                             |
|----------------|---------------|-------------------|-----------------------------------|
| Acme Corp      | USD 8,400        | Apr 28            | Due Apr 10 + 18-day mean lag      |
| BlueSky LLC    | USD 14,200       | Apr 29            | Due Apr 22 + 7-day mean lag       |
| Crestwood Inc  | USD 6,000        | May 17            | Due May 5 + 12-day mean lag       |

---

## Step 4 output — 30/60/90 forecast

Confidence band calculation, weighted by the payments on record:
- Weighted avg stddev: 3.6 days
- Weighted avg mean lag: 13.04 days
- band_pct = 3.6 / 13.04 = **27.6%** of the expected inflows

| Window             | Expected Inflows | Expected Outflows | Net         | Low         | High        |
|---------|-----------------|-------------------|----------|------------|-------------|
| 0–30d, to May 22   | USD 28,600       | USD 25,680        | +USD 2,920  | −USD 4,974  | +USD 10,814 |
| 31–60d, to Jun 21  | USD 0            | USD 25,680        | −USD 25,680 | −USD 25,680 | −USD 25,680 |
| 61–90d, to Jul 21  | USD 0            | USD 25,680        | −USD 25,680 | −USD 25,680 | −USD 25,680 |

All three receipts fall in the first window. Each window has one payroll and one month of rent and software.

---

## Step 5 output — risks flagged

1. **No income after May 17:** QuickBooks has no other invoice, and USD 25,680 goes out each month.
   The expected balance is USD 6,220 on May 22 and −USD 19,460 after the payroll of June 15.
   *Recommend: ask the owner which work will be invoiced and paid by then.*

2. **Payroll crunch:** Payroll (USD 22,000) hits May 15. The opening balance of USD 3,300, plus
   low-band inflows of USD 16,362 on April 28–29, minus USD 3,680 for rent and software on May 1,
   leaves USD 15,982 on May 14. Shortfall risk: USD 6,018.
   *Recommend: confirm receivables timing with Acme and BlueSky before May 14.*

3. **Late-payer risk:** Crestwood Inc historically pays 12 days late. Their USD 6,000
   invoice (due May 5) shifts to May 17 — after payroll.

---

## Step 6 output — chat summary

**Cash Flow Snapshot — Apr 22 → Jul 21, 2026**
- Sources: QuickBooks
- Opening balance: USD 3,300 as of Apr 22, 2026

| Window | Expected | Low | High |
|---|---|---|---|
| 30-day net | +USD 2,920 | −USD 4,974 | +USD 10,814 |
| 60-day net | −USD 25,680 | −USD 25,680 | −USD 25,680 |
| 90-day net | −USD 25,680 | −USD 25,680 | −USD 25,680 |

⚠ Risks flagged: 3
- No income after May 17: QuickBooks has no other invoice, and USD 25,680 goes
  out each month. Expected balance after the payroll of Jun 15: −USD 19,460.
- Payroll crunch: USD 22K payroll hits May 15. Low-band cash on hand on May 14:
  USD 15,982. Shortfall risk: USD 6,018.
- Late-payer: Crestwood Inc (mean 12-day lag) shifts USD 6,000 past payroll date.

Confidence band: ±27.6% of expected inflows (based on historical payment variance across 3 customers).

This forecast is based on QuickBooks AR/AP and payment history.
It is not a substitute for accounting advice — verify with your bookkeeper
before making financing decisions.

**XLSX:** `cash-flow-snapshot-2026-04-22.xlsx` — Summary / Detail / Risks sheets.
