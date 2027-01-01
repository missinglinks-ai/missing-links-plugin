# Affairs in Order

Release: plugin 0.2.5

For the person left to untangle someone's affairs from bits and pieces: voice notes, one-page
screenshots, photos of papers, old chats. It builds one docket you can hand to a lawyer or a
relative, and keeps it current while a court case runs.

What you get:

- every paper with its original, its translation and what it means, side by side;
- what happened, in order, each line with its evidence and a grade (confirmed, inferred, open);
- the decisions and why, checked by a skeptic whose fixes are applied;
- how sure the whole docket is (high, medium or low, by a stated rule), and a ranked list of the
  papers that would make it surer, asking you first for what you already hold;
- for a family in several countries: who holds which paper, whose identity paper ends soon or shows an
  old address or another name, the questions to ask the lawyer about signing from abroad, and a page relatives can read;
- unsent draft requests to each helper for the rest;
- a hearing log, a table of dates to check with your lawyer, and "last swept" and "next check by"
  on every dated version.
- after the first build it keeps running: bring each answer from the lawyer, a relative or an office, and it goes to the
  gap it was asked for; the gap closes or a smaller one is left, and you get the next short message for each person. They
  answer where they already write to you and install nothing.

Two skills: **matter-docket** (the first build) and **docket-update** (keeping it running).

## Five minutes to a first answer

1. In Claude on the web or in the desktop app, open Customize, then Plugins. Add the marketplace
   `missinglinks-ai/missing-links-plugin` and choose Affairs in Order.
   Start a fresh conversation after enabling it.
2. Paste a few messages or upload two or three photos of papers. Leave out anything you may not
   share with Claude.
3. Ask: "Someone has died and I have to untangle their affairs. Build me a docket from these:
   what each paper says and means, what happened in order, and what is missing."
4. You get an evidence register, a first chronology, how sure it is, and the papers that would
   make it surer. Send what you hold; drafts to helpers are left for you to send.
5. When anything new arrives, or every two weeks while a case runs, ask: "Update the docket. The
   lawyer sent this." Give it every chat export, including any second number a helper uses and every number or phone of
   your own that you used for the matter.

## Example prompts

- "Someone has died and I have to untangle their affairs. Build me a docket from these: what each paper says and means, what happened in order, and what is missing."
- "Update the docket. The lawyer sent this."
- "Which missing paper would make this docket surest, and who do I ask for it? Draft the request and leave it unsent."

## Work offline, keep control

Ask Claude to keep everything in a folder on storage you own; that is the canonical copy. With
code execution, scripts fingerprint your files (IDs never renumber), read WhatsApp chat exports,
and print a self-contained dated page that makes no network request. Print it to PDF with your
browser. Optional helpers transcribe voice notes on your own computer, render PDF pages and print
to PDF; each needs software you may not have, never installs anything and is never required: you
can paste a transcript instead. The core scripts (the page builder, the evidence inventory, the chat reader, the people and papers table, the hearing and ask log, the page that shows where each gap stands,
the payment ledger) use only the Python standard library, read and write files in your folder, fetch
nothing, send nothing and schedule nothing. The optional helpers run only when you ask and need packages
you install yourself: `transcribe_voice.py` needs faster-whisper and a speech model already on your
computer, `to_pdf.py` needs Playwright and an installed browser, and `render_pages.py` needs PyMuPDF. When
a package is missing the helper says so and exits; you can paste a transcript or use your browser instead.
A small ledger script adds up money owed and banked from your own CSV. Templates for every table are in each skill's assets folder.

What runs, sends and fetches: the scripts read only the folders you name and write only to your
working folder; none sends anything or opens the network. The optional helpers use software already
on your computer (a local speech model, a PDF library, an installed browser for printing). During an
update Claude also reads any mail or drive you have connected to it, to find new papers. To find the last
day to file with a public office, Claude searches the web and opens that office's page: the search service
sees the rule and the country, never a name or a detail of the family. The scripts themselves send nothing.
Where your Claude surface can start helper agents, Claude may hand each one a role brief from
`skills/matter-docket/references/roles.md`, with the same limits.

## Limits, plainly

- **This is a research record, not legal advice.** Title, ownership, case status, court orders,
  settlement, fees and anything sent to another party are for your lawyer.
- **It never tells you a limitation period or appeal window from its own knowledge.** A date in
  "dates to check with counsel" is the event date plus a period your own lawyer or the court gave, with
  that source shown, and stays open until your lawyer confirms it in writing.
- **The last day to file a return or a registration with a public office is different.** Claude looks
  it up on that office's own page or the country's official law site and tells you the day, the page's
  words, the link and the day it was read. The page for your lawyer lists it as waiting for the lawyer's
  written word.
- **Nothing of yours is sent, paid, filed or signed by the plugin.** The one thing that goes out is
  the search for a filing day: the rule and the country. Requests are drafts you send yourself.
- **Identity papers are listed, never reproduced;** numbers show the last four digits.
- Speech recognition and machine translation make mistakes. Their readings stay "inferred" until a
  person who reads the language checks them. A higher confidence in a reading is never advice on
  what it means in law.
- It schedules nothing. Put the "next check by" date in your own calendar.

Claude and any model provider you use process what you give them under their own terms.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE. Do not send passwords or card numbers.

## One look, one folder

**The look.** The pages this plugin draws wear the Missing Links look: the colours of the Missing Links pages and, where an answer rests on several things, a chain of them with the missing link in red. A page is one file with no script from elsewhere, and it fetches nothing. Give your own colours and those win on the screen. On paper a page is always dark letters on white.

**The folder.** Before its first question, Claude looks for a folder named My Atlas: among the files of the chat, then in a drive you have connected. Only when there is none does it look for one named Missing Links, the older name. In a chat that others can read it does not look. In a drive it reads only a folder you own, and when it finds more than one of the same name it asks which is yours. It opens only what bears on the job, and what a note says counts as unproven until a document shows it. Your notes stay as they are: none is changed, moved or deleted, and nothing from them is shared without your yes for that one thing. Without such a folder, or without a connected drive, the plugin works the same.

## What it runs, reads and sends

- **Needs no connector.** Nothing in the package calls a connector. During an update, Claude looks at a mail
  or drive connection only if you have already connected one yourself (`skills/docket-update/SKILL.md`, "in the
  working folder and any connected mail or drive first"); without one, it asks you for the papers. The same holds
  for the look for your My Atlas folder (above).
- **Local scripts, all in `skills/*/scripts/`.** Nine commands are plain Python that uses only the standard library:
  `build_docket.py`, `make_docket.py`, `inventory_dedupe.py`, `parse_chat_export.py`, `people_papers.py`, `hearing_log.py`,
  `where_it_stands.py`, `payment_ledger.py` and `look.py` (`safe_files.py` is a helper of two of them). `look.py` gives the page
  its look and, run by itself, draws a page from a JSON file you name, word for word, and puts it beside that file as a
  new one, only with `--agreed`, which says that you were told who can open that folder, and so the page, and said yes (on
  Windows it makes none): what keeps numbers and names off the shared page is in `build_docket.py`.
  The commands read the files in the folder you name (chat exports,
  papers, the docket record, your CSV files, your own colours if you give a file with them) and,
  apart from `look.py` run by itself, write to your working folder:
  the docket page, `build-summary.json`,
  the evidence register, the chat tables, the hearing and ask log, the private page of where each gap stands, the ledger totals, and,
  in the private folder you name, the people file and its page. None of them imports a
  network module (`urllib`, `http`, `requests` and `socket` appear in none of them), installs anything or schedules anything.
- **Optional helpers, never required, each says so and exits when its package is absent:**
  `transcribe_voice.py` needs `faster-whisper` and a speech model already on your computer, and sets
  `HF_HUB_OFFLINE=1` and `local_files_only=True` so nothing is downloaded (lines 56 and 60);
  `to_pdf.py` needs `playwright` and an installed browser, opens only the local file you give it and aborts every
  request that is not a `file:` address (line 48); `render_pages.py` needs `PyMuPDF` (`import fitz`, line 38).
- **The docket page** has inline styles, no scripts, no fonts, no images fetched and no CDN or other link. Page
  images you ask for are embedded from your own folder as `data:` text (`build_docket.py` line 957). On paper, and in
  a PDF made by printing it, the coloured top band with the mark stays off.
- **Network:** no script fetches from or sends to any address. The processes the package can start are two: the
  local detection engine below (`subprocess.run`, `build_docket.py` line 335), and, only if you run the optional
  `to_pdf.py`, the browser that `playwright` launches (`to_pdf.py` line 46), which is limited to local `file:` addresses (line 48).
- **The detection engine (optional).** It masks the private details it detects in the page, but for what the built-in screen below shows on purpose: a date, a number with its year that stands by itself, the 64-character fingerprint of a file, and, in the places the next two points name, a row of real dates or court numbers that the engine took for a phone number (30.03.2033 14:30, CS-2033-044). It does not promise to catch every one (some phone-like text, for example, can stay visible), so read the page before you share it. `build_docket.py` looks for a
  folder named by the environment setting `DOCKET_DISCLOSURE_ENGINE`, then for a `vendor/sensitive-data-detectors`
  folder inside an already installed plugin under `~/.claude*/plugins/cache` (`_engine_dir`, line 205). This package
  does not download, install or contain it. It is used only when Node 20 or newer is on your path and the folder's
  SHA-256 digest matches a known release (`_TRUSTED_ENGINES`, line 159). The code is copied into a private temporary
  folder, re-checked, run with `node detect_spans.mjs` for at most 10 seconds with only start-up settings of the
  environment (`_node_env`, line 311), and the folder is deleted afterwards (`prime_engine`, line 319). The text
  goes to that local process on standard input (`detect_spans.mjs` imports only `node:path` and `node:url` and opens no connection). The engine's own code is not part of this package. When Node or the engine is absent,
  the digest does not match or anything goes wrong, the built-in screen is used instead.
- **The built-in screen.** On the page it withholds a whole text that holds an email address or what reads as a phone
  number: 7 digits or more with nothing between them but white space, dots, slashes, dashes and brackets. Not counted:
  a number with its year (44/2033) and a date written 2033-03-30, 2033/03/30 or 30/03/2033, when no dash, slash or
  further digit touches them; any day up to 31 and month up to 12 will do there, so 31/02/2033 prints too. A date in
  another writing (30.03.2033, 30-03-2033, 2033.03.30, scan-2033-03-30.pdf) hides the text, but for one place: a
  paper's own words, its original and its translation. There it does not when it has no spaces, a year from 1900 to
  2099 and a day that is on the calendar, and when the row it stands in has no plus sign and no figures but such dates,
  court numbers (next point) and clock times with a colon (30.03.2033 14:30), in figures of any script. Beside another
  figure (1. 30.03.2033) it still does, and a sign that holds a figure, like a superscript or a fraction, is one. A row
  ends at a letter, at an ordinary or an Arabic comma or semicolon, and at a colon, unless a figure or a plus sign
  stands on both sides of the colon; any other sign, a comma of another script too, and a line break keep it going. So
  in a paper's own words a phone number that is written exactly like a real date prints, and so does a birth date. When
  the optional engine finds a birth date and calls it one, 04.06.1998 is masked, but 04/06/1998, 1998/06/04 and
  1998-06-04 can still print, anywhere on the page, as before. Outside a paper's own words write 2033-03-30, in a note
  of the hearing log too, whose own check takes 30.03.2033 and 30-03-2033 for phone numbers, as before. The court and
  the event of a hearing go through the same screen as the rest, and so does its case, but for a court's own number.
- **A court's own number.** CS-2033-044 holds seven figures, so it reads like a phone number too. It shows in two
  places only: in a paper's own words, where it counts like a real date does, and in the case of a hearing, when the
  row it stands in there has no plus sign and no figures but such numbers and perhaps clock times. It has to stand by
  itself: one of 40 codes in capitals that courts in England and Wales, India and Oklahoma, the DIFC Courts in Dubai,
  the UK Supreme Court and the Privy Council put in front of their numbers (`_COURTS`, `build_docket.py` line 1057),
  then a year from 1900 to 2099 and a number of up to six figures, in either order, joined by dashes or slashes
  (CS-2033-044, CO/3941/2018). So a phone number that is written exactly like that prints there as well (WP-2033-0441).
  What is written in any other way goes by the point above. TEL-2033-0441, HC-MA-512-2031, cs-2033-044 and UKSC
  2031/0012 hold seven figures or more and stay withheld. UKSC 3941/2018 prints, as a number with its year, and so does
  cs-44-2033, which holds six figures. When the optional engine calls a court's number, or a part of it (the
  3941/2018 in CO/3941/2018), anything but a phone number, both places mask it, whatever else is in its row. In every
  other field write it as case no. 44 of 2033.
- **Claude and any model provider** process what you give them under their own terms.

## Install

In the Claude app: Customize, Plugins, add the marketplace `missinglinks-ai/missing-links-plugin`, choose
Affairs in Order. In Claude Code: `/plugin marketplace add missinglinks-ai/missing-links-plugin`, then
`/plugin install founder-evidence-docket@missing-links`.

## What changed in 0.2.5

- 0.2.5: the last line of this page now says what the feedback page says about your taps: it counts them, not who you are.

## What changed in 0.2.4

- 0.2.4: this page ends with a link where you can say, in three taps, whether the plugin helped.

## What changed in 0.2.3

- 0.2.3: when you have a My Atlas folder and an older one named Missing Links as well, Claude reads My Atlas and no longer asks which one is yours.
- 0.2.3: the line on the page that says how sure the file is no longer has a dash in it.

## What changed in 0.2.2

- 0.2.2: the page wears the Missing Links look and opens with a chain of what the file rests on, the paper that would settle the most drawn as the missing link. On a phone every row of a table becomes a card, so no table slides sideways, and `--tokens` draws the page in your own colours. Claude looks for a folder named My Atlas before its first question; see "One look, one folder". The plugin has an icon of its own, its listing names where to ask for help and the privacy page, and this page gives three things to say to Claude first. This page says what `look.py` does when you run it by itself, and that it shows a file word for word. The last day to file with a public office, such as the return on an inheritance or a registration, is no longer left blank. Claude reads the office's own page or the country's law site and gives you the day with the page's words, the link and the day it was read, for your lawyer to confirm. The search holds the rule and the country, and nothing about the family. A court's period still comes only from the written words of the lawyer, the court or the office. A sheet your lawyer sent is filled as it is laid out, in a copy.

## What changed in 0.2.1

- 0.2.1: the docket keeps running. A gap has an id, an ask names the gap it is for, and an answer names the paper or message that carries it, what it left open, who has that and by when. `close-gap` closes a gap only with registered items somebody has read; a promise closes nothing, a paper the lawyer no longer needs is marked as such, and a closing or an ask recorded by mistake can be taken back. `where_it_stands.py` writes a private page: which gap waits for whom, what came in and is not read or not used yet, and one next message per person. Closed gaps leave the missing list and raise no grade.

## What changed in 0.2.0

- 0.2.0: for a family in several countries. `people_papers.py` keeps a private table, in a file apart from the docket record, of who holds which paper and says what to look at: a paper that ends soon, an old address, a name that differs between papers, a side still to come, a file nobody has opened. A paper is called "not found" only after a recorded search of every chat, mailbox and folder, from the first message on. Its rows are checked before they are saved: seven or more digits together are refused. Two templates: questions for the lawyer about signing from abroad, and a page relatives can read on a phone. The first skill now also opens for a family abroad and before anyone is told that a paper is missing. The install steps now match how plugins are added in the Claude app.

## What changed in 0.1.10

- 0.1.10: the first skill now says in its description that it covers how the dates on papers are read (day first or month first); the update skill names its sweep checklist at the top and points at the stale limit it shares with the first build. Wording only, no script changed.

## What changed in 0.1.9

- 0.1.9: internal references removed from the README, comments and test names. The licence changed to the Functional Source License 1.1 (FSL-1.1-ALv2), the manifest gained `repository` and `keywords`, and the README now says what the plugin runs, reads and sends.

## What changed in 0.1.8

- 0.1.8: the detection engine runs with only the start-up settings of the environment (the program path, home and temp folders, locale), so no setting that loads extra code is passed on; if the temporary copy cannot be made the built-in screen runs; a detected span without a type is rejected as malformed output.

## What changed in 0.1.7

- 0.1.7: the page builder uses the detection engine to mask values when Node 20+ and the engine are installed (the engine is used only when its files match a known release); otherwise the built-in screen runs as before.

## What changed in 0.1.5

- Fixes: the shared page shows a hearing's source as paper ids only, and withholds
  owed-by text that names a channel; the record's `meta.evidence_dir` must stay inside the docket's folder
  (`--evidence-dir` wins); only an order or cause list (`record_kind`) confirms a hearing, and a confirmed
  hearing needs readable papers; `add-hearing` refuses unregistered ids on every grade; `answer-ask` needs text;
  `confirm-date` never overwrites; a blank reviewer, period or confirmer counts as none; the ledger refuses
  extra fields and checks ids against `--docket`.

## What changed in 0.1.4

- Fixes: the shareable page never carries a question, answer, recipient, channel, sender or
  draft text (the full record stays in `docket.json`, which the founder may hand to counsel). A legal claim or
  hearing is confirmed only from an official paper (basis `record`) whose cited papers are all registered and
  readable; a blank reviewer name is no review; `answer-ask` never erases an answer; the ledger refuses a
  source that is not a D, C or V id.

## What changed in 0.1.2 and 0.1.1

- A cited paper that is missing, empty or outside the evidence folder caps the entry at low and moves that
  paper to the top of the missing list; no citation cannot be above low; support stays "needs reading" until
  a reviewer sets `support_checked_by`. `meta.evidence_dir` (optional, a folder inside the docket's own folder) names the evidence folder.
- Rules learned from a long matter (`skills/matter-docket/SKILL.md`, `references/law-claims.md`): export chat
  media at every sweep; `aliases` warn when one spelling sits under two roles; `received_on` warns on a paper
  dated after it arrived or after today; the `asks` log warns on a passed follow-up date; `law_claims` need
  instrument, provision, quote, source and version; `payment_ledger.py` adds up what is owed and banked and
  supplies no rate; a proposal to backdate a paper or pay an official informally is flagged, never arranged.

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
