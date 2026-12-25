# Filing pack: read me first

Office: UK IPO / IPOS Singapore      Pack frozen (ISO date):      Baseline file: baseline.sha256

This folder holds everything needed to fill the office's online form. Claude prepared it. You
sign in, check the office's summary page, press submit and pay. Nothing here has been sent.

## What you are applying for

One paragraph: the title, the applicant and inventors, first filing or follow-on, and the option
chosen (date only, with search, or with examination). Then say how this application relates to
each earlier one in the family: the same invention claiming its date, a different invention, or
to be combined later. List every file to be filed with its path in the working folder, so you can
open exactly what goes in.

## Before you open the office site

1. Run the freeze check: `python3 <plugin>/skills/patent-draft/scripts/freeze.py verify <this folder> <baseline file>`.
   It must say `"match": true`. If not, stop: a file changed after review.
2. Read `00-gate-record.md`. The office in the first line must be the office you are filing at.
3. UK only: you have a UK, Gibraltar or Channel Islands address for service (field F16).
4. You have your office account sign-in and second factor ready.

## Files to upload

| File | Goes in which form field | Check |
|------|--------------------------|-------|
| description(.docx) or description-and-claims.docx | Description | Opens in a word processor; page count noted below |
| claims.docx (UK only) | Claims | |
| abstract.txt / abstract.docx | Abstract | Under the word limit |
| drawings.pdf | Drawings | Every page looked at; one figure per page |
| field-sheet.md | Copy values in order | Every value graded |

## Numbers to check on the office summary page

| Item | Our count | Grade | Office shows |
|------|-----------|-------|--------------|
| Claims | | confirmed | |
| Description pages (laid out) | | inferred until checked in a word processor | |
| Drawing sheets | | confirmed | |
| Fees | read from the office page, not computed here | open | |

Excess-page and excess-claim charges: see the fees section of the office skill. Fees are set by
the office and change; the summary page is the authority.

## Things to watch

- Page numbers: the DOCX sets a 3.3 cm bottom margin and puts the centred number 2.1 cm from
  the page edge, outside the 2.0 cm blank margin both offices require. Status: confirmed by the
  build test; look at one page in your word processor before freezing.
- Page numbers run on from the first file to the second: check that the second file starts at the
  number after the first file's last page. If it does not, build again with the real page count.
- UK: the description file should not carry the title; the title goes in the form. Status: open
  (seen only in a search summary; the office facts file says so).
- Choose the existing applicant record. Do not create a new one.

## After you submit

Save the confirmation screen, the summary download and the receipt email into
`17-after-filing/`, then ask Claude to run the after-filing step.

Not legal advice. For an office action, an ownership or inventorship dispute, a US or PCT route,
or freedom-to-operate questions, use a patent attorney.
