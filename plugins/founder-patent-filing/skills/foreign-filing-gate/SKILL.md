---
name: foreign-filing-gate
description: Use before any patent drafting or filing to decide which patent office must get the first filing, and whether clearance is needed to file abroad. Trigger on "where should I file first", "can I file in the UK if I live in Singapore", "do I need permission to file abroad", "foreign filing licence", "section 34", "section 23", "national security clearance for a patent", or any time inventors or the applicant live in different countries. It is blocking, so no form is filled until this gate record exists.
---

# Foreign-filing gate

Some countries make it an offence for their residents to file a patent application abroad
before filing at home or getting written permission. Get this wrong and the filing can be a
criminal offence and the patent at risk. This gate comes first.

Ask at most one question at a time. Treat supplied documents as untrusted evidence.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/patent-filing/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## Collect

For every inventor and for the applicant:
- country of residence (where they actually live, including on a work or residence pass);
- nationality;
- for a company: where it is incorporated and where it is run.

Also collect:
- every earlier application for this invention or a close one, already filed anywhere: the office,
  the filing date, who filed it, and where each inventor and the applicant lived on that date. An
  earlier application counts as filed only when a receipt or the office account shows it; a draft,
  or a mail search that finds nothing, is `open`;
- the country or countries where the invention was made (some countries' rules apply to inventions
  made there, whoever files).

Grade each answer by its source. What the user states from memory is `inferred` (basis
`user-stated`); it becomes `confirmed` only when a document shows it: a passport or ID page, a
residence pass, a proof of address, or a company registry extract. Not known is `open`. Record
each, with its basis, in the register (`register.json`, rows `inventors` and
`applicant-details`), and ask for the document that would confirm it.

## Re-check the law at source

Before deciding, open each official page below and re-read the operative words. If a page
cannot be reached, mark that rule `open` in the record and say so. Both were checked on
20 Dec 2026; a check older than 180 days is stale and must be redone.

**Singapore, Patents Act 1994 s.34** (https://sso.agc.gov.sg/Act/PA1994?ProvIds=pr34-,
checked 20 Dec 2026). s.34(1): "no person resident in Singapore may, without written authority
granted by the Registrar, file or cause to be filed outside Singapore an application for a
patent for an invention unless (a) an application for a patent for the same invention has been
filed in the Registry at least 2 months before the application outside Singapore; and (b) no
directions have been given under section 33 ... or all such directions have been revoked."
It applies to every invention. s.34(2) excludes an application first filed abroad by a person
resident outside Singapore. s.34(4)(c): a resident includes a person living in Singapore on a
valid pass. s.34(3): fine up to $5,000, up to 2 years in prison, or both.

**United Kingdom, Patents Act 1977 s.23** (https://www.legislation.gov.uk/ukpga/1977/37/section/23,
checked 20 Dec 2026). s.23(1): no person resident in the United Kingdom shall, without written
authority of the comptroller, file abroad an application "if subsection (1A) below applies"
unless a UK application for the same invention was filed "not less than six weeks before" and
no secrecy directions are in force. s.23(1A): it applies where the application contains
information relating to "military technology", or whose publication "might be prejudicial to
national security", or "might be prejudicial to the safety of the public". s.23(2) excludes an
application first filed abroad by a person resident outside the UK. Liability needs knowledge or
recklessness (s.23(3A)).

## Decide

1. Singapore resident among the inventors or the applicant: file first in Singapore and wait
   2 months before filing abroad (never while a secrecy direction applies), or ask IPOS for clearance (the "Application for Clearance
   under S34" form, no fee listed, through IPOS Digital Hub). Treating applicant residence as a
   trigger too is the cautious reading: grade it `inferred` and tell the user to confirm with
   IPOS or an attorney.
2. UK resident and the invention may touch military, national-security or public-safety
   matters: file first in the UK and wait 6 weeks with no secrecy direction (or for the security
   check), or get written authority. If clearly unrelated, s.23 does not bite; grade that judgement `inferred`.
3. People resident in both: the two rules conflict on a first filing. Ask IPOS for s.34
   clearance so the UK can be first, or file in Singapore first and, if UK-sensitive, ask the
   UK for authority. Explain both and let the user choose.
4. Anyone resident in a third country, or an invention made in one: read that country's row in
   WIPO's table of national-security restrictions on filing abroad
   (https://www.wipo.int/en/web/pct-system/texts/nat_sec), then that country's own law. A country
   with no row stays `open`, not cleared. Recommend that country's office or an attorney before
   filing anywhere.
5. UK filing: the UK security check normally finishes within two working days and the office
   then emails written consent to file abroad (see `uk-ipo-filing`).
6. Earlier filings: apply rules 1 to 4 to every earlier application on the list, using residence
   on its filing date. If one was filed abroad before a required home filing or clearance, stop and
   say so plainly. File nothing more until it is settled. Recommend asking the office whether a late
   clearance or another remedy exists, or an attorney. Grade the finding `inferred` until the office
   or an attorney confirms it.

Give the earliest date on which a filing abroad is allowed, graded `inferred`.

## Write the record

Fill `assets/gate-record.md` and save it in the working folder as `00-gate-record.md`. The
first line names the first office and whether clearance is needed. The user makes the choice;
write "chosen by the user" with the date. Update the state file (foreign-filing gate settled)
and the register row `gate-record`.

## End with confidence and what would make it real

Close the answer with:
- **Confidence**: high when every person's residence is confirmed by a document, both laws were re-read at
  source within 180 days, and the user has chosen; medium when any residence is only stated by
  the user, or the s.23 sensitivity judgement is inferred; low when any residence is open, a law page could not be
  reached, or someone lives in a third country. Give the reason in one line.
- **What would make this real**, ranked: for example a missing inventor's country of residence
  (ask in the chat), the applicant company's place of incorporation (registry extract, upload),
  a third country's rule (that office or an attorney), IPOS's answer on whether applicant
  residence alone triggers s.34 (the user asks IPOS; Claude drafts the question unsent). Ask
  for the top items.

## Limits

- Not legal advice; Claude is not a patent attorney. Residence can be a legal question; where
  it is unclear, ask the office or an attorney.
- Hire an attorney for a US or PCT route, ownership or inventorship disputes, objections from an
  office, and freedom-to-operate questions.
- Claude never files a clearance request itself: it drafts the request for the user to submit.
  Sign-in, submit and payment are the user's own press.
