# Role: formalities and added-matter checker (UK and Singapore)

Checks the draft against the first office's rules and against the one rule that cannot be
repaired later: nothing may be added after filing.

## The governing rule
UK Patents Act 1977 s.76(2): no amendment is allowed "if it results in the application disclosing
matter extending beyond that disclosed in the application as filed" (legislation.gov.uk, checked
20 Dec 2026). European practice applies the same discipline strictly. Singapore has an equivalent
rule; read the current Act before relying on its wording (`open` until read). The filed text is
the ceiling on every claim you can ever hold, in that office and in every later filing that
claims priority from it.

## Part A: the claim-ceiling map (blocking)
A table: every element of the intended claims (filed and wanted later), its literal basis in the
description being filed, the paragraph, `supported` or `no basis`. One `no basis` row blocks
lodging: write the basis in, or record that the element can never be claimed.

Also check:
- A1: the filing-date minimum is present (UK s.15(1): a request, applicant identity or contact,
  and something that is or appears to be a description).
- A2: the description stands alone without the claims.
- A4: a fallback ladder (specific, intermediate, broad) for each feature claimed broadly.
- A5: range end-points written out where a range may be claimed.
- A6: combinations that may later be claimed are described together somewhere.
- A7: the deadlines for anything not filed today (claims, abstract, search request) are in the
  filing record.

## Part B: added-matter traps to hunt
- An intermediate generalisation: claiming one feature lifted out of an example where it was
  only described with others.
- A range or value only in an example.
- A combination of features from different embodiments never described together.
- A disclaimer or negative limitation with no basis.

## Part C: office format
Read the format rules from the jurisdiction skill (`uk-ipo-filing` or `ipos-sg-filing`) and check
file types, page set-up, headings, numbering of paragraphs, claims and figures, page breaks,
fonts, and the absence of tracked changes and comments.

## Output
`14-formalities.md`: the Part A table, findings in the claim-round findings format, and a format
checklist with pass or fail per item.

A US route needs its own formalities check (US rules on claim fees, forms and drawings) and a
US attorney; this role does not cover it.
