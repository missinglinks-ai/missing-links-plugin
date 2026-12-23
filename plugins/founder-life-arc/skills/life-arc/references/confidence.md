# How sure: the confidence rule

The rule is fixed and stated, never a feeling.

For a set of figures (one year, the history, or today):

1. Add up the absolute mid values of every line. That is the total.
2. Share resting on **confirmed, fresh** readings: lines graded `confirmed` whose reading is within its staleness limit (or a past year-end, which does not go stale).
3. A `confirmed` current-year reading past its limit, or with no date, counts as **inferred**.
4. Any `open` line makes the level **low**, whatever the shares.
5. Otherwise: confirmed-fresh share of at least 80 percent is **high**, at least 50 percent is **medium**, below 50 percent is **low**.

Which reading counts for a year and line is settled first, by the sources rule: confirmed beats inferred, then the later reading, then the stronger source (live, record, ledger, user-stated, estimate, interpolated). A weaker, later reading never replaces a confirmed one; both are shown as a disagreement and the confirmed one is used. Only live, record and ledger can be confirmed.

If every value is zero, the shares are counted by number of lines instead.

Known answer (from the test suite): lines 60 confirmed, 30 inferred, 10 confirmed but stale. Confirmed-fresh share = 60 / 100 = 60 percent: **medium**.

Today's level also names the line that moves today's figure most: the stale or inferred line with the widest band.

## The ranked list (what would make this real)

Order:

1. **Not known**: every `open` line, first, because nothing is known about it.
2. **Today**: every stale current-year reading, widest band first.
3. **History**: for each line, the inferred year whose record would remove the most band width from the whole curve (a record pins that year, and the interpolated years beside it narrow too). Largest first; ties in name order.

A paper already in hand (a row that names its `document`) is never asked for again: the row says it is in hand and asks for the figure to be read from it.

Each row names: what is missing, the document that settles it, how to hand it over (upload, paste, connect), and what it changes. The effect labels: "Largest" for the top history row, "Medium" for one at least a third of the top, "Small" below that.
