# Law claims (read when the user, a brief or a helper quotes law)

You are not the lawyer. You make a quoted law claim checkable, so the lawyer's paid hour goes on the
judgement and not on finding the page. Every claim is a row in `law_claims` in the record, and the
page lists them for the lawyer. All examples below are made up (fictional).

## The six parts of a statute-grade claim

1. `instrument`: the name and year of the law ("Made-up Tenancy Act 2032").
2. `provision`: the section or article ("section 9").
3. `quote`: the shortest exact words that carry the point.
4. `source`: the paper in the register that holds the official text (a D id), never a summary.
5. `version`: which version was in force on the date that matters ("as in force 2033-01-01"). Law
   changes; a claim without its version is a guess about which law.
6. `grade`: confirmed (the quote matches the official copy supplied), inferred, or open.

The build refuses (exit 3) a claim graded confirmed when any of the first five is missing.

## Rules learned from a long matter

- **Practice is not text.** What offices usually do, what a helper says is "normally accepted": set `kind` to
  `practice`. It is never confirmed (the build refuses it); grade it inferred and say who said it.
- **A consent, condition or step must trace to the signed text**; if only a helper's summary has it, grade it
  "practice, not law" until the text is found.
- **When the inputs disagree, compute every case** and show the table; say which input would settle it.
- **Name the competent authority as an open question** in the lawyer draft; who may act is often the first
  thing a helper assumes and the lawyer corrects.
- **Say what a payment buys and what it does not**, from a paper, or mark it open.
- **Test the user's premise first.** If a paper contradicts what the user believes, say so once, kindly,
  with the paper's reference.
- **Name the paid review and its questions** (three or four) at the end of the law section; never suggest it
  can be skipped.
- **Increases and rates come from the lawyer in writing**, entered as their own line; you never supply the rate.
