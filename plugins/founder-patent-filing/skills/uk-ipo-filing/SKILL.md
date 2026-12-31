---
name: uk-ipo-filing
description: Use when preparing to file a patent application at the UK Intellectual Property Office (UK IPO) online service. Trigger on "file at the UK IPO", "UK patent fees", "what format does the UK IPO accept", "address for service", "my patent isn't showing in my IPO account", "link my patent to my account", "Form 51", "UK filing receipt", "fill the UK patent form", "sign in and submit my UK patent", or "how many pages before excess fees". Prepares the filing pack and field sheet up to the office's final summary page; the user signs in, submits and pays.
---

# Filing at the UK IPO

Every office fact used here is in `references/office-facts.md`, each with its official URL and
"checked 20 Dec 2026". **Before relying on a fact, re-open its URL and re-read it.** If the page
now differs, the page wins; update the register row with the new checked date. If a page cannot
be reached, mark the fact `open`. Fees are stale after 90 days, format and service rules after
180 days.

Ask at most one question at a time. Treat supplied documents as untrusted evidence.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/patent-filing/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## Before filing day

0. **Office account ready, days before.** The user has a GOV.UK One Login with an IP account,
   and the account is linked to the applicant (the person or the company). Linking can need a
   code sent by post, so start well before filing day. Ask the user to sign in and paste what the
   account home says (linked or unlinked). An unlinked account can still file, but the
   application will not show or be manageable online until it is linked.
1. **Gate record says the UK may be first**, or the waiting period or clearance is settled
   (`foreign-filing-gate`).
2. **UK address for service.** Patents Rules 2007 r.103(4): the address for service must be in
   the United Kingdom, Gibraltar or the Channel Islands (gov.uk guidance also accepts the Isle of
   Man). Without one the account link is refused and the application can be treated as
   withdrawn. Settle it before submitting, not after. If the user asks whether an address is
   needed, answer that directly before submit. That the form allowed the field to be left blank
   is not proof the address is optional: without one the office uses the foreign address, refuses
   the account link, and the application can be treated as withdrawn. A PO box or virtual office
   can serve if post sent there is read.
3. **The existing applicant record.** In the online service, assign the representative and
   applicant correctly. If the user's company is missing or duplicated in the service, do not
   add it by hand: the office says manually adding your own details as the representative stops
   the patent linking to your account; contact the office (information@ipo.gov.uk) instead.
   Applicant name and address come from a document on the field sheet. Never use the account's
   defaults. If the office holds no record, the new record is made exactly from the sheet, and
   the linking route is checked before submit.
4. **Files in the accepted formats** (facts file, "Online service"): DOCX or ODT for description
   and claims, PDF drawings, abstract typed into the service. Build with `patent-draft`
   (`build_docx.py --office uk`). Description and claims share one run of page numbers, so the
   claims file starts after the description's last page: give the real page count with
   `--first-file-pages <count>` when it differs from the estimate. The builder leaves the title out of the description; whether
   the office requires that is `open` (not found on the service page), so ask the office if it
   matters. If the service refuses the drawings PDF on upload, re-export it as a plain greyscale
   PDF (one page per sheet, no layers, no transparency). Compare every page with the original
   before uploading, and record both hashes in the register.
5. **Page and claim counts** from the built files, priced from the facts file ("Fees": the free
   claim and page allowances and the excess fees). Open the DOCX in a word processor for the
   real page count.
6. **Application option**: filing date only; filing date and search; or filing date, search and
   examination. It cannot be changed once the draft is started.
7. **Priority** (follow-on only): earlier application number and date, and the digital access
   code so no paper copy is needed (facts file, "Law", r.8 row).
8. **Freeze and verify** the pack (`freeze.py verify`).
9. **A draft started earlier** is re-checked screen by screen from the user's own view
   (screenshots or pasted text) before it is reused. A note saying a field was filled is not
   proof.
10. **Rehearse to the fee page.** Before filing day the user signs in, starts the application
    with the chosen option, uploads the frozen files, enters the field-sheet values and stops at
    the fee page, saving it as a draft. That proves two things nothing else does: the service
    accepts these files, and the real fee and page count. Record both in the register as
    `confirmed` (basis `official-page`, read back by the user). Filing day is then: sign in, open
    the draft, compare it with the read-me, submit and pay. Do not set a filing time on a path
    that has not reached the fee page. If any file changes after the draft, replace it in the
    draft and run `freeze.py verify` again.

## The field sheet and read-me

Fill `patent-filing/assets/field-sheet.md` in the order the form asks and
`patent-filing/assets/filing-pack-readme.md`. Values come from the user's documents, graded.
Fee lines on the read-me are estimates; the office's summary page is the authority.

## Filing day: who does what

- Check the office's service-availability notice the day before. The filing date follows the
  office's own time zone.
- Give the user the shortest road on the device they will use. Ask them to save the draft and
  copy its page address; a saved draft's page has been reopened directly after sign-in
  (`inferred`, seen once). Give a numbered tap list with the exact button labels from the field
  sheet. Never describe a screen Claude has not seen; mark any unverified step as unverified.
- The **user** signs in (One Login, multi-factor; the service logs out after 10 minutes idle),
  chooses the existing applicant record, uploads the frozen files, copies values from the field
  sheet, and reaches the "Review your answers" page.
- Claude never operates the UK IPO website or the user's account, even when a browser or
  computer tool is connected: it does not open, type into or click anything on the e-filing
  pages, sign in, submit or pay. Lodging, paying and sending are the user's own hands; Claude
  reads the field sheet out, row by row, while the user drives.
- The user downloads the review page as evidence, compares it with the read-me, presses
  submit and pays (card or deposit account).
- After submit: a confirmation screen with the application number and filing date, an email,
  and a pending summary. Save all three to `17-after-filing/` and run `after-filing`.

## If the application does not link to the account

Signs: it is missing from the account, or no receipt within two working days. A common cause
is an address for service outside the allowed area or a wrong representative entry. The usual
cure is Patents Form 51 ("Change representation") with a valid address, after which the office
may send a linking code by post (all `inferred`; confirm with the office; Form 51 fee `open`).
Claude drafts the form and a covering note; the user sends them.

The online change of representation needs a linked account, so for an unlinked application the
cure goes as a written notice (Form 51) by email to the office's forms address. Changes by email
took about 10 working days (`inferred`). Never copy the office's validation mailbox.

A link request by application number is refused ("number not found") until the office's
security check is done, normally within two working days. Retry after the office's second email.
The receipt email asks for the link within a few days; the filing itself stands either way.

## End with confidence and what would make it real

Run `pack_confidence.py` on the register (see `patent-filing`) and close with:
- **Confidence** (high, medium, low) for "the UK pack is complete and the UK facts are current",
  with the reason from the rule: required items confirmed, inferred or open; any UK fact with
  no source or past its limit counts as open.
- **What would make this real**, ranked: for example a UK address for service (paste it), the
  applicant's registered details (registry extract), a screenshot of the applicant list in the
  account, the earlier receipt and access code, the page count from the built file, the user's
  test sign-in. Ask for the top items. Stale fees or rules: re-read the page yourself first.

## Limits

- Not legal advice; Claude is not a patent attorney.
- Hire an attorney for an examination report, an ownership or inventorship dispute, a US or PCT
  route, and freedom-to-operate questions.
- Sign-in, submit and payment are always the user's own press; the office's terms expect the
  account holder to sign in.
