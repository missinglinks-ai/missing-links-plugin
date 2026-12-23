# Domain rules: what goes wrong when a person's net worth is rebuilt from records

These come from rebuilding a founder's net worth over twenty-five years from statements, tax returns, mail and memory, where every figure below was first drawn wrongly and then corrected. All examples are made up (fictional person "Ana", fictional company "Example Co") and exist only to show the rule.

## 1. Say how each holding was valued

A property or a private company is drawn at one of: `market` (a traded price), `appraisal` (a dated valuation), `offer` (a written offer or an asking price), `book` (the company's books), `cost` (what was paid), `statement` (a bank or broker figure). Put it on the reading as `|val=KIND`. `book`, `cost` and `offer` are not market values: the series output lists them under `valuation_notes`, and the answer says so in one line.

- Show book and appraisal side by side when both exist. Example (fictional): a flat carried at 300 in the books and 410 on a dated appraisal is two readings, and the appraisal is not the book.
- Until an appraisal is on file, say "at cost" for what was paid and do not call it worth that.
- An asking price is `offer` and the lowest-trust of the three; it is a ceiling for a seller, not what a buyer pays.

## 2. Pay is not a balance

A tax return or payslip proves what was earned, not what was kept. Measured pay for twenty years does not confirm any balance in those years: each balance can be drawn as `inferred` only where an estimate is worked out from other evidence and says how; where pay is the only evidence, the balance is `open` (section 11). A statement or a live read of that balance confirms it.

- Keep pay as a separate, graded list (gross, net, year). Do not add it to the curve.
- Work out after-tax pay and a saving range only as a cross-check on the remembered balances, and label it `estimate`.
- A figure the person remembers about a low or a peak ("I was about 50 under water") is `user-stated`: draw it as inferred, in their words, never as measured.

## 3. Equity in something you own through a company

Your personal claim on a company you own = what you have lent it, at its full value, + your ownership share of the company's net assets, where net assets are already after that loan (the loan is a liability of the company). Apply the percentage to net assets only, never to net assets plus the loan. Example (fictional): Example Co has net assets of 100 after a founder loan of 40, and Ana owns 50 percent: her claim is 40 + 50 = 90, not 50 percent of 140 = 70. Then:

- Count the person's loans to the company once, at full value, as the person's asset; the share applies to net assets after the loan, so the loan is not counted twice.
- Count the share you own. Receiving all the proceeds of one sale does not show you own the whole company. Your ownership share is UNKNOWN unless a title or ownership paper (share register, deed, partnership agreement) states it; list that paper under "documents that would sharpen this" and carry the stated share only once it is read.
- Companies close their books in different months. Read each at its own year-end, place it at the nearest 31 December, carry the previous mark where no new one exists, and name the year-end used.
- A company's ledger shows the cost removed when something is sold, not the price. Do not infer a sale price from the books; the price is its own reading (a contract, the proceeds that arrived).

## 4. Count a thing once when holdings sit inside other holdings

If a fund, trust or holding company's net assets already include an account or property you also list, drop one. A jump in the line the year a holding moves inside a structure is a transfer, not a gain; mark it as an event.

- Money moving between your own pots is not a gain on either side. Count it where it lands.
- A dividend declared inside a group but never paid in cash is a balance owed between the companies, not cash received. Keep one balance per relationship and keep real money only in the loan accounts. Example (fictional): Example Co Overseas declares 20, no cash moves, and the paper entry cancels a loan: the owed amount and the loan both change, so ask the founder to find out from their own accountant how it was booked (this sitting contacts no one), and until they do, list the balance on the gaps and count neither.
- Tax on moving money across a border (withholding) comes off what you can keep. It is a question for the person to put to their own accountant: list it on the gaps, and do not apply a rate here.

## 5. Where did the windfall go? (the reconciliation test)

When a large one-off arrived (a sale, a vesting, a payout), end the history with a table: what came in, each place it went (an asset, a debt repaid, living costs), and what was left. The leftover, plus the cash and investments held before the windfall arrived, must roughly equal the cash and investments the arc shows at the end of that window. Subtract the opening balance before comparing; where the opening balance is unknown, the comparison is only an upper bound and says so.

- If it does not (with the opening balance known), the gap is not proof of an error: income or investment gains during the window can explain it. Show the gap as unexplained, mark the affected years on the chart, ask the founder for the income and gains records (statements, tax returns, platform exports) and keep drawing. Also look for a holding counted twice or a missing leg; once the records explain the gap, remove the mark.
- Name the sale proceeds at the date and amount they arrived, net of fees and exchange rate, and the price at the sale as a separate reading.

## 6. Tokens or shares received as pay

- Record what they were worth when they vested or were received (as an income-like reading) separately from what they later sold for. The gap is the market moving, not pay.
- A holding vested but not yet delivered is its own line, graded with the vesting schedule as source.
- Realised proceeds come from the exchange or platform record: total sold and the average price. A remembered average price is checked against it; a remembered price within the record's range is `confirmed` only by the record.
- Dust left in a wallet is shown, not rounded to zero.

## 7. Selling or holding: compare like with like

"What would the cash have to earn to beat this property?" is a fair question and has a worked answer:

1. What the asset earns after interest and this year's tax but before principal repayment (principal is not a cost), divided by the equity you would have after the sale (not the sale price).
2. Do not add principal back on top of step 1: it was never taken off. Only when you start from the cash left after the full loan payment, add the principal back once as equity built.
3. Subtract tax that is only postponed (what depreciation saved now comes back when you sell) and any tax on moving the money home.
4. State the range, with each deduction visible. Leverage multiplies a price change: with 70 percent debt, a 1 percent price move changes the equity return by about 3 points.

Example (fictional): a building bought for 100 with debt of 70, earning 6 after interest and tax, equity 30. Return on equity is 20 percent before postponed tax. The comparison cash earns 4 percent. Say which and why.

Also: a rate of return on investments is measured on realised profit after deposits and withdrawals, from two records that agree, not on the account balance; and say when the result came from leverage that also had a large drawdown.

## 8. Household spending: what is not spending

Before showing a run-rate, remove (and list what was removed):

- Money in. A transfer that arrives in the household account is not an outflow; counting it as one was the largest single error in the first build.
- Moves between the person's own accounts, and payments made for a company.
- Refundable deposits (`refundable: true`, kept apart as `refundable_total`) and one-off asset purchases (`one_off`), found by matching receipts to payments by date and exact amount across every card and account.
- Taxes of the person's own companies, which are not living costs.
- A business trip booked on a family card.

Rent is not removed: it is a living cost and stays in. Where a lease sets the amount, take rent from the lease, not the bank flow (a lease beats a payment history).

Sum every payment rail (cards, bank transfers, wallets) before saying how a supplier is paid. Counting only cards once made contractors look as if they were paid personally.

Where a statement carries no notes column and a line has no named recipient, name the amount as "recipient not shown", keep it in the run-rate with a wider band, and ask for the app's notes export once.

Use the last twelve months, then say which pieces were measured and which assumed, as a range.

## 9. Liquidity is more than liquid and not

Order holdings by how fast they turn into cash: cash; listed funds; a brokerage account you could borrow against (borrowing is not selling); a private bank balance you must keep to hold the account (restricted, so not spare cash); income-bearing property; private funds; your own company. The `liquid` flag is the first cut. Also name any balance that must stay where it is.

Quarterly-valued funds: between statements, mark them with a named public proxy and grade the result `inferred` with basis `estimate` and a wide band until the next statement.

## 10. When a document will not open

An encrypted or password-protected statement is a gap with a hand-over, not a skip. Mark that account `open` (unknown), say "the statement for X, year Y is locked", and put the statement on the list of documents that would sharpen the answer. Do not ask for the password, an unlocked export or a pasted balance. A statement that is only a link is a gap that names the link's owner.

## 11. Keep five words apart when you talk

Only `confirmed`, `inferred` and `open` are grades in the register. In the answer, keep these words apart too:

- the person's own words (a goal, a remembered peak): draw as inferred, quoted;
- read from a record or a live account: `confirmed`;
- worked out: `inferred`, and say how;
- not known: `open`;
- a number from a headline or a summary someone else wrote: unread until its source is read, so inferred.
