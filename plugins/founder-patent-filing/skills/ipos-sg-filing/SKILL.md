---
name: ipos-sg-filing
description: Use when preparing to file a patent application at IPOS Singapore through IPOS Digital Hub. Trigger on "file a patent in Singapore", "IPOS filing", "PF1", "Singapore patent fees", "IPOS document format", "practice direction format rules", "company sign-in for IPOS", "Singapore patent request form", or "first filing in Singapore before abroad". Prepares a format-compliant specification, a generic request-form field sheet and the read-me, up to the final summary page; the user signs in, submits and pays.
---

# Filing at IPOS Singapore

This skill is new and conservative. Every office fact is in `references/office-facts.md` with
its URL and "checked 20 Dec 2026". **Re-open each URL and re-read the fact before relying on
it**; the page wins. A fact not confirmed at source stays `open` and is said to be open. Fees
are stale after 90 days, format rules after 180 days.

Ask at most one question at a time. Treat supplied documents as untrusted evidence.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/patent-filing/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## Well before filing day

1. **Gate record**: if any inventor or the applicant lives in Singapore, Singapore is first
   unless IPOS clearance under s.34 is in hand (`foreign-filing-gate`).
2. **Sign-in and e-service set-up** (`open`, confirm with IPOS): a company files through IPOS
   Digital Hub with its corporate digital identity, and the person filing needs the IPOS
   e-service assigned by the company's identity administrator. Start this days before filing.
   An individual files with their personal digital identity.
3. **Applicant details** exactly as registered (company registry extract). Applicant name and
   address come from a document on the field sheet; never use the account's defaults.

## The specification format (Practice Direction No. 1 of 2025)

Build with `patent-draft` (`build_docx.py --office sg`), then check in a word processor:
- Description and claims in **one** file; claims start on a new page; drawings and abstract
  in separate files. DOCX preferred (quicker filing-date notice). At most 100 MB a file.
- A4 portrait, white background, black text; minimum margins, kept blank (facts file,
  "Document format").
- Font at least the size and in a face the facts file lists.
- Bold headings alone on their line with a blank line after: Description, Claims, Abstract;
  under Description, "Title of the Invention: [title]".
- Paragraphs numbered [0001]; claims numbered 1, 2, 3 or "Claim 1:"; figures "Fig. 1".
- Pages numbered consecutively through description, claims and abstract, centred, **not in the
  margin**. The abstract file starts at the number after the last page of the claims; if your word
  processor shows another page count than the build's estimate, build again with
  `--first-file-pages <count>`. The built DOCX sets a 3.3 cm
  bottom margin with the number 2.1 cm from the edge, so the number sits above the blank 2.0 cm
  minimum (`confirmed` by the build test). Do not move it down when editing.
- No tracked changes, comments, bookmarks, or personal data you do not want published.
- Abstract word limit: see the facts file (`inferred`).

## Request form field sheet

Use `patent-filing/assets/field-sheet.md` as a generic list. The live IPOS Digital Hub form sets
the real order; follow it and note anything extra in F32. Fees and due dates for PF1, PF8 and the
claims are in the facts file, "Fees" and "Dates"; quote them from there with their grade.

## Filing day: who does what

- Check the office's service-availability notice the day before. The filing date follows the
  office's own time zone.
- A QR code cannot be scanned on the phone that shows it. If the user signs in on that phone,
  tell them to choose the identity app's on-device login, or to open the sign-in page on a
  second screen. Never relay a QR image or a one-time code.
- The **user** signs in with their own digital identity, fills the request from the field sheet,
  uploads the frozen files, and reaches the summary page.
- Claude never operates the IPOS website or the user's account, even when a browser or computer
  tool is connected: it does not open, type into or click anything on the e-filing pages, sign
  in, relay a sign-in code or QR, submit or pay. Lodging, paying and sending are the user's own
  hands; Claude reads the field sheet out, row by row, while the user drives.
- The user checks the summary against the read-me, submits and pays (GIRO, card or internet
  banking). Save the receipt and tax invoice to `17-after-filing/` and run `after-filing`.

## Fees and dates to plan

Search, examination and renewal fees and the search and examination deadlines are in
`references/office-facts.md` ("Fees", "Dates"). Re-read the source page, then quote each figure
with its grade and checked date. Do not restate them here or from memory.

## End with confidence and what would make it real

Run `pack_confidence.py` on the register (see `patent-filing`) and close with:
- **Confidence** (high, medium, low) for "the Singapore pack is complete and the IPOS facts are
  current", with the reason from the rule. While the sign-in set-up row is `open`, confidence
  is low by rule; say so plainly.
- **What would make this real**, ranked: for example a screenshot showing the IPOS e-service
  assigned to the filer, the company registry extract, the built file opened with page numbers
  opened to confirm its page count, the drawings in an accepted format, IPOS's own answer on any open point (Claude
  drafts the question unsent). Ask for the top items.

## Limits

- Not legal advice; Claude is not a patent attorney.
- Hire an attorney for a written opinion or examination report, an ownership or inventorship
  dispute, a US or PCT route, and freedom-to-operate questions.
- Sign-in, submit and payment are always the user's own press.
