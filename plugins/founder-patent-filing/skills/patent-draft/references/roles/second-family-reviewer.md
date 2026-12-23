# Role: second-family reviewer (optional)

An adversarial read of the whole draft by a model from a different family than the one that
drafted it, or failing that by a fresh session that has read none of the earlier reviews. In the
source runs this read found blocking defects the drafting model's own rounds had missed.

Only if the user has access to a second model and agrees to share the draft with it. Draft
text given to any outside service is processed under that service's terms; the user decides.

## Hand the reviewer this brief, the files, and nothing else

You are an adversarial patent reviewer. Your job is to find what the drafters missed; they want
real defects, not reassurance. Read the files; change nothing.

The application as drafted: background, summary, brief description of drawings, detailed
description (numbered paragraphs), claims, abstract, drawing specification and numeral list.
Working records you may read: the disclosure, the prior-art record, the patentability note, the
claim strategy (including claims wanted and not filed, and the route).

If the inventor supplied the implementation the draft describes as built (source code, test
records, operating logs), hand it over too and ask the reviewer to check each claimed mechanism
against it. A claim saying the built system does something it cannot do as written is BLOCKING.

Report:
- Line 1: `VERDICT: PASS` or `VERDICT: FIX (b blocking, m major, n minor)`.
- Findings, most serious first, each with an id, a severity (BLOCKING: would lose a claim, the
  value of the filing date, or validity; MAJOR: a weakness an examiner or opponent would use;
  MINOR), the exact place (claim number, paragraph, file), what is wrong in two to four
  sentences, and the smallest fix.
- Remember that in the UK, Europe and Singapore nothing can be added after filing: a missing
  sentence in the description is more serious than a badly shaped claim.
- Do not rewrite the specification. Do not pad. Up to 40 findings.
- ODDS: a judgement range for grant of useful scope for each independent-claim family, and
  whether it is better or worse than at checkpoint 3.
- Last section: "What I could not check", one line each.

## After the review
Each finding is a claim to verify against the files, not an order. Where the text and the
working build disagree, the build is right. Findings enter the claim-round findings table and
count toward the three-round cap.
