# Drafting and lodging rules

Checks that an experienced patent practitioner applied to a founder's draft, written as tests
you can run yourself before a filing date is taken. They come from a side-by-side comparison of
a founder's draft with the version a patent attorney filed, and from what the filed text showed
was still missing. Each rule says what to do, why, how to test it, and when it must pass.

Grades on each rule:
- **Practitioner stated**: the attorney gave the reason in writing.
- **Practitioner did**: the attorney made the change; the reason is inferred.
- **Gap seen**: the attorney did not do it; the filed text shows why it is needed.

Timing:
- **LODGE**: must pass before a filing date is taken; it cannot be repaired afterwards.
- **LATER**: can be repaired by amendment or at the 12-month follow-on filing.
- **MECHANICAL**: a search or count runs the test; a person reads the hits.
  `scripts/check_wording.py` runs the mechanical wording counts.

None of these rules shows what an examiner will accept. They are what an experienced
practitioner did, not what an examination rewarded. Fee figures quoted by a practitioner change:
read the office's current fee page.

## The lodging gate
Before lodging: the claim-ceiling map (formalities-checker Part A) plus every rule marked LODGE
below (SU1 to SU6, LA1, LA2, LA4, FI1). Run it once, by a session that did not draft the text. Grade each of the 24 rules PASS, PART or MISS with one line of evidence (`assets/rule-grade.md`); every LODGE rule must be PASS and no rule may be MISS. A rule not tested is MISS.

## Claim shape (CL)

**CL1. The main claim carries only what makes it new.** Practitioner did. LATER, but see SU1.
For each word group in an independent claim: if a competitor left it out, would the claim still
be new over the known art? If yes, it is a side condition; move it to its own dependent claim.
Usual side conditions: timing words, numbers or degrees, how a step is started, lists of kinds,
what a component provides, result language. Test: a two-column table per independent claim,
"needed for newness (cite the art)" and "side condition"; a side condition still in the
independent claim fails.

**CL2. One side condition, one dependent claim.** Practitioner did.
Test: list each limitation a dependent claim adds, one per row. Two or more rows pass only with a
written reason they cannot work apart. MECHANICAL help: search for a second "wherein", "and
wherein", "and/or".

**CL3. No product, standard, statute or measured quantity in a claim.** Practitioner did.
The named thing goes in the description as one example among alternatives. Test: MECHANICAL
search of the claims for capitalised names, standards, statutes, regions and numbers with units;
zero hits or each justified.

**CL4. Size the claim set to the free allowance of the first office, and fill it.** Practitioner
stated. Read the office's current fee page for the allowance. Test: MECHANICAL count; equals the
allowance or the filing record says why not.

**CL5. Every described part gets at least one claim, so every part is searched.** Practitioner
stated. The search report is the cheapest evidence you will get; an unclaimed part is not searched.
Test: parts against claim numbers; an empty cell fails unless recorded as deliberate.

**CL6. Where the office allows it, dependents refer to all earlier claims of their chain.**
Practitioner stated. Test: MECHANICAL; "any preceding claim" or a stated subset with a reason. A
later US filing must undo this form.

**CL7. Independent claims of deliberate width, and one per actor who could infringe alone.**
Gap seen. Record which independent is wide and which is safe. For each step, who performs it; a
claim needing two parties gets a single-party sibling in the claims or the description.

## Support in the description (SU)

**SU1. The core of each independent claim is written without its side conditions.** Practitioner
did. LODGE. After filing, a limitation can be dropped only if the filed text shows the combination
without it. Test: for each side condition, cite the paragraph stating the claim without it.

**SU2. Every claim, and every claim wanted but not filed, is restated in the description.**
Practitioner stated. LODGE. As numbered examples or as "aspects" and "embodiments" in claim
language. Test: MECHANICAL phrase-support check for each claim and each unfiled claim.

**SU3. Each part that can stand alone is an aspect of its own, in each claim category.**
Practitioner did. LODGE. Device, method, program, and each single actor. An empty cell is a
finding to accept in writing.

**SU4. Two wordings for each term a claim turns on.** Practitioner did. LODGE. A definition and a
plainer "stated another way".

**SU5. The product actually built is one of the described embodiments.** Practitioner stated.
LODGE. Compare the description with the current build and next year's build, part by part; every
form, and the simpler forms a competitor would ship, is described at least as an alternative.

**SU6. Where two features seem to contradict, the text says how they live together.**
Practitioner did. LODGE. List pairs an examiner could set against each other; each has a
reconciling sentence.

## Wording (LA)

**LA1. Nothing says what "the invention" is, and nothing is "preferred".** Practitioner did.
LODGE. MECHANICAL: zero "the invention", "the present invention", "preferred" outside the abstract.

**LA2. No absolute or emphatic word about a feature unless it is truly required.** Practitioner
did. LODGE. Words: always, never, only, must, critical, essential, key, necessarily, capitals for
emphasis. Where the point is a real absolute, keep it and add a sentence that it is a property of
that embodiment. MECHANICAL count; each survivor listed with a reason.

**LA3. Open lists and plain words.** Practitioner did. LATER. "includes", "for example", "one or
more"; no code identifiers, underscores or backticks; no "consists of"; no parentheses that hide
a limitation.

**LA4. No drafting notes in anything that is filed.** Gap seen. LODGE. MECHANICAL search for
generator stamps, TODO, bracketed placeholders, risk tables; one version of each section only.

## Figures and formalities (FI)

**FI1. Every part and step named in a claim has a numeral and appears in a figure.** Practitioner
did. LODGE, because drawings cannot be added later. Map: part or step, numeral, figure. MECHANICAL:
every numeral in the text is in a figure and the reverse. Filing without drawings is allowed only
as a recorded choice.

**FI2. Captions name the figure and nothing else.** Practitioner did. One line each.

**FI3. Read the claims as sentences last, after every structural edit.** Gap seen. Each claim
read once by someone who did not write it; each clause parses with its parent; list items are the
same kind of thing; actors named the same way through a claim family.

**FI4. Same applicant, spelled the same, on every application of a family; inventorship and the
search request settled on filing day or dated in the record.** Practitioner did. MECHANICAL
compare with the office's party record.

## Route (RO)

**RO1. First filing at an office that searches quickly and cheaply; the international or foreign
filing inside the year, decided by the search.** Practitioner stated. Write three branches into
the filing record on the day (search good and scope right; search good but claims too narrow;
search bad), each with what is filed and the last safe day (a working day before the anniversary).
The foreign-filing gate can override which office is first.

**RO2. Do not wait on the search to decide.** Gap seen. A promised search report can be months
late. Set the decision day from the calendar (for example, month 8 of the priority year) with an
owner.

**RO3. A family is filed as a family.** Gap seen. When a second application follows a first within
its priority year, record: what it repeats, which date each claim gets, whether the first will be
cited against the second once published, and whether one later filing will claim both.
