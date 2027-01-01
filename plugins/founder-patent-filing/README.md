# Founder Patent Filing

A kit for the founder who wants to file their own first patent application at the UK IPO or IPOS Singapore. This edition (0.2.13) includes six Claude skills, role prompts for the sixteen drafting and validation roles of the original multi-agent patent workflow plus a generic research layer, templates for the gate record, field sheet, deadline table, filing-pack read-me and review findings, and small Python scripts that assemble the specification, build DOCX files, render drawings and freeze the pack. Claude prepares everything up to the office's final summary page. You sign in, submit and pay.

## Five minutes to a useful question

1. In Claude, open Customize, then Plugins. Choose Add and Upload plugin, then select the original ZIP. If your workspace restricts uploads, ask its administrator. Start a fresh conversation after enabling the plugin.
   In Claude Code, install it from the marketplace you were given: `/plugin install founder-patent-filing --marketplace <owner>/<repo>`.
2. Say where the inventors and the applicant live, and which offices you have in mind. Give Claude a short description of the invention. Omit anything you cannot share with Claude.
3. Ask "Help me file a patent for this. Which office must I file at first, and what do you need from me?"
4. Name a folder on your computer for the working files. Claude keeps the state, a dated register of every paper and office fact, and the drafts there.
5. Drafting follows seven stops where Claude waits for you: disclosure review, prior-art review, go or no-go, claim scope approval, draft review, validation review and final approval. A patent attorney review pack is offered as your choice, not a requirement; a 12-month follow-on filing has its own mode that starts from your filed text.
6. At each step Claude shows how sure it is (high, medium or low, with the reason) and the papers that would make the pack real. Bring them, and ask "Where are we, and how sure are we?"

## Example prompts

- "Help me file a patent for this. Which office must I file at first, and what do you need from me?"
- "Where are we, and how sure are we?"
- "Which deadlines apply to my application, and what happens if I miss one?"

## Work offline

Keep the original ZIP. Extract a separate copy. Templates sit beside each skill in its assets folder: the state file and register, the field sheet and the read-me under skills/patent-filing/assets, the gate record under skills/foreign-filing-gate/assets, the deadline table under skills/after-filing/assets and the review findings under skills/patent-draft/assets. The scripts need Python 3 and nothing else, except the drawing renderer, which needs a Chrome, Edge or Chromium browser. Without them, export DOCX from your word processor and PDF from your drawing tool. No hooks, scheduled tasks, connected services or remote storage are included, and no script uses the network.

What Claude itself does when you let it:
- It opens public web pages: office, legislation and fee pages, patent databases, and your own public pages with their web-archive copies.
- It runs web searches, in paraphrase, for prior art.
- The drawing script opens a local Chrome, Edge or Chromium browser on your computer.
- Where your Claude can start helper agents, it may hand each drafting or review role to a helper agent, with only the files that role names.
- Only if you agree, the second model review sends the full draft to that model's provider.

Nothing goes to an office or a person: you sign in, submit, pay and send.

What is and is not proven: on one past application, three drafts made with these steps and the 24 drafting rules met 10 to 13 of the rules, where the attorney's filed text met 3 on the same text-only grade; they covered all 25 of the attorney's claims, and three blind model judges preferred them to the filed text on most questions. The same model without the rules met 4. The rules were written from that attorney's corrections, so the test partly measures what it taught, and the drafters and judges were one model family. It does not replace an attorney's review. If you decline one, the confidence level is capped by the 24-rule grade and carries the line "not reviewed by an attorney".

Claude and any model provider you use process what you give them under their own terms. Office fees, forms and deadlines change: each fact carries its source and the date it was checked, and Claude re-reads the office page before relying on it. This kit never signs in, submits, pays or sends anything. It is not legal advice and Claude is not a patent attorney: use one for an office action or examination report, an ownership or inventorship dispute, a US or PCT route, or freedom-to-operate questions.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE.

Install: add the marketplace `missinglinks-ai/missing-links-plugin`, then run `/plugin install founder-patent-filing@missing-links`.

## One look, one folder

**The look.** The pages this plugin draws wear the Missing Links look: the colours of the Missing Links pages and, where an answer rests on several things, a chain of them with the missing link in red. A page is one file with no script from elsewhere, and it fetches nothing. Give your own colours and those win on the screen. On paper a page is always dark letters on white.

**The folder.** Before its first question, Claude looks for a folder named My Atlas: among the files of the chat, then in a drive you have connected. Only when there is none does it look for one named Missing Links, the older name. In a chat that others can read it does not look. In a drive it reads only a folder you own, and when it finds more than one of the same name it asks which is yours. It opens only what bears on the job, and what a note says counts as unproven until a document shows it. Your notes stay as they are: none is changed, moved or deleted, and nothing from them is shared without your yes for that one thing. Without such a folder, or without a connected drive, the plugin works the same.

## What it runs, reads and sends

Local scripts (all under `skills/*/scripts/`):

- `assemble.py`, `join_parts.py`, `build_docx.py`, `check_wording.py`, `freeze.py`, `pack_confidence.py` and `look.py` (the look of the status page, which `pack_confidence.py` calls; run by itself it draws a page from the one JSON file you name, and in your colours if you name a file with them) use the Python standard library only. `render_drawings.py` also uses the standard library, plus a Chrome, Edge or Chromium browser that must already be on your computer; it copies your figure SVGs and a small page into a temporary folder, starts that browser headless with background networking, sync, extensions and component updates switched off, and removes the folder afterwards. The script does not intercept or block the browser's requests, so a figure file that itself refers to an outside address could make the browser fetch it; use figures that carry no outside links.
- They read only the files you name on the command line: section files in your working folder (`assemble.py`, `join_parts.py`, `build_docx.py`, `check_wording.py`), the filing pack folder (`freeze.py`), the figure SVGs (`render_drawings.py`), and the register JSON with, if you name them, an earlier result and your colours file (`pack_confidence.py`, which for its page also reads this plugin's own list, `assets/register.json`).
- Apart from a temporary folder (described in the first item above), they write only where you point them: `assemble.py` an output folder, `build_docx.py` an output folder, `join_parts.py` one output file, `freeze.py` its baseline file, `render_drawings.py` one PDF. `check_wording.py` writes nothing and prints to the screen, and so does `pack_confidence.py`, except with `--page`: then it puts its answer as one HTML page beside the register, as a new file, and prints its number. `look.py`, run by itself, puts its page beside the JSON file you named. Both do so only with `--agreed`, which says that you were told who can open that folder and said yes to the page, and on Windows neither makes one. The status page is in this plugin's own words: states, counts and days, and no text from your register (no name, note, source or filing number; what you added to the list yourself is counted, not named). Whoever can open the register's folder can open the page there. So before each page Claude looks who can, tells you who that is, or that it cannot tell, and waits for your yes. The page has no script and fetches nothing when you open it, and it is no part of the filing pack.
- The Python code itself fetches from or sends to no address; the one exception to a fully local run is the browser that `render_drawings.py` starts, which can contact an outside address when a figure file refers to one (first item above). The basis: a search of the scripts for urllib, requests, socket and http.client finds no use, and the only `subprocess` call is the local browser start in `render_drawings.py`. The strings in `build_docx.py` that look like web addresses are XML namespace names inside the DOCX file, not addresses it contacts.
- No hooks, scheduled tasks, connector, remote storage or account sign-in is included, so the package needs no connector. A drive you have already connected is used to look for your My Atlas folder (above) and to read there what bears on the job.

What the skills ask Claude itself to do:

- Read public web pages and run web searches: office, legislation and fee pages are re-opened and re-read before a fact is relied on (`skills/uk-ipo-filing/SKILL.md`, `skills/ipos-sg-filing/SKILL.md`); the research and prior-art roles search the web and fetch documents (`skills/patent-draft/references/roles/research-analyst.md`, `prior-art-searcher.md`), including your own public pages and their web-archive copies. Claude should phrase searches as paraphrase, not as your draft text.
- Hand roles to helper agents where your Claude can start them; the second-family review sends the full draft to a second model's provider only if you agree, and in private mode no outside model or service sees the draft (`skills/patent-draft/SKILL.md`, `references/roles/second-family-reviewer.md`).
- Where Claude stops: it prepares the files, field sheet and deadlines up to the office's final summary page. It never operates an office website or your account, even when a browser or computer tool is connected; you sign in, check the summary, submit and pay (`skills/patent-filing/SKILL.md`, `skills/uk-ipo-filing/SKILL.md`, `skills/ipos-sg-filing/SKILL.md`).

Release: plugin 0.2.13

## What changed in 0.2.13

- 0.2.13: the last line of this page now says what the feedback page says about your taps: it counts them, not who you are.

## What changed in 0.2.12

- 0.2.12: this page ends with a link where you can say, in three taps, whether the plugin helped.

## What changed in 0.2.11

- 0.2.11: when you have a My Atlas folder and an older one named Missing Links as well, Claude reads My Atlas and no longer asks which one is yours.

## What changed in 0.2.10

- 0.2.10: where the filing stands can be drawn as one page, in the Missing Links look: what it rests on, the missing item first, every item with its state and its day and, beside an earlier result, what moved since. The page speaks in this plugin's own words: nothing that your register says in words is on it, and an item you added yourself is counted there, not named. It is never part of the filing pack. It is a new file beside your register. Before each one Claude looks who can open it there, tells you, and waits for your yes. On Windows none is drawn. The register has a new field for the day an attorney reviewed the pack. Claude looks for a folder named My Atlas before its first question; see "One look, one folder". In 0.2.9 already, and not told there: the fee table for the United States has the one fee for a multiple dependent claim, the sheets that raise the filing fee are counted as the office counts them, and the note on Singapore's form PF8 says when its day is later. The plugin has an icon of its own, its listing names where to ask for help and the privacy page, and this page gives three things to say to Claude first. Two sentences follow the offices' own pages again: the US licence to file abroad is for an invention made in the United States, and the six weeks in the UK and the two months in Singapore do not lift a secrecy direction. Asked for one paper, such as a filing plan, a sum of fees or a list of dates, Claude gives you that paper first, with at most three questions in one message. Your filing day stays unless it is not allowed, and your text stays as it is. Before Claude writes into a folder or a file of yours, it looks where that really lies, and asks first when others can open it. Where the application may be filed first, and what must not be shown before, is still said first, and a form of the office still waits for all four gates. A last day on which the office is closed moves to the next open one, with the safe working day before it written beside it.

## What changed in 0.2.9

- 0.2.9: the US filing fees are those in force since 19 January 2025, read from the USPTO's own list on 30 December 2026: the earlier table was from 2024. Most small entity fees are 40 per cent and most micro entity fees 20 per cent of the full fee, where it said half and a quarter; basic filing sent electronically is USD 70 for both, so take each figure from its own column. A note on the UK's least drawing margins is corrected; drawings already made keep to them, so there is nothing to draw again. The 21 days of the UK linking code are now marked as seen in one filing only. If you worked out a US fee with an earlier version, work it out again

## What changed in 0.2.8

- 0.2.8: page numbers now run on from the first file to the second, as both offices want one series: the claims carry on from the description in the UK, and the abstract carries on from the claims in Singapore. The build estimates the first file's page count; if your word processor shows another, build again with `--first-file-pages <count>` and the second file starts at the right number. The checker's rule references now point at the right file, and the filing notes name the page-numbering rule.

## What changed in 0.2.7

- 0.2.7: the product link in the manifest now leads to missinglinks.ai, since the plugin's own page is not up yet; the old link led to a page that does not exist. Nothing else changed.

## What changed in 0.2.6

- 0.2.6: internal references removed from the README, comments and test names. The licence is now the Functional Source License 1.1 (FSL-1.1-ALv2), the manifest gained repository and keywords, and the README now says what the plugin runs, reads and sends.

## What changed in 0.2.5

- Fixed in the confidence script: dated evidence is counted only when it belongs to an office or item the register
  claims; the next-step list orders every open item, a sign-in check included, ahead of a confirmed item that only
  lacks a basis; when the level is capped for lack of dated evidence the list asks for a first dated document. Nothing
  here files, pays or sends anything.

## What changed in 0.2.4

- Fixed in the confidence script: a sign-in check alone no longer counts as a dated paper or office fact (so it reads low);
  a confirmed item that only lacks a basis ranks after the open required items, and the "lift the cap" wording shows only
  when the cap is active; a filing-receipt row is asked for only when that office filing is claimed. Nothing here files,
  pays or sends anything.

## What changed in 0.2.3

- The confidence script gains `has_evidence()` and `filing_status()` with their tests,
  and the register template gains claim and per-office receipt rows. Nothing here files, pays or sends anything.
- The README and the skills now state the measured result of the test against counsel's filing in place of
  "is running" (one past application; see "What is and is not proven").

## What changed in 0.2.1

- Fixed: an empty or paperless register no longer reads high. Confidence is capped at low when the register holds no
  dated paper or office fact.
- Fixed: a filing at the UK IPO or IPOS Singapore is established only by that office's own receipt or acknowledgement
  with application number and filing date. A draft, the other office's receipt or a payment confirmation alone reads
  "not established", with that office's receipt first in the list of what would make it real. Both caps are in the
  script, not left to judgment. Nothing here files, pays or sends anything.

## What changed in 0.2.0

- The original workflow's multi-agent steps are back: deep research, prior-art search, the sixteen drafting and
  validation roles and the attorney review pack. 0.1.0 had summarised them into one drafting step.
- The draft is graded against the 24 drafting rules at the validation stop only, with a gap list, lodging rules first. A draft you stop before that stop is not graded. You read the draft at the stop before it; the plugin sends nothing to any office.
- Measured against an attorney's filed text on one past application (see "What is and is not proven").

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
