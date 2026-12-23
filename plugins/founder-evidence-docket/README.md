# Affairs in Order

Release: plugin 0.1.9

For the person left to untangle someone's affairs from bits and pieces: voice notes, one-page
screenshots, photos of papers, old chats. It builds one docket you can hand to a lawyer or a
relative, and keeps it current while a court case runs.

What you get:

- every paper with its original, its translation and what it means, side by side;
- what happened, in order, each line with its evidence and a grade (confirmed, inferred, open);
- the decisions and why, checked by a skeptic whose fixes are applied;
- how sure the whole docket is (high, medium or low, by a stated rule), and a ranked list of the
  papers that would make it surer, asking you first for what you already hold;
- unsent draft requests to each helper for the rest;
- a hearing log, a table of dates to check with your lawyer, and "last swept" and "next check by"
  on every dated version.

Two skills: **matter-docket** (the first build) and **docket-update** (keeping it current).

## Five minutes to a first answer

1. In Claude, open Customize, then Plugins. Choose Add and Upload plugin, then select the ZIP.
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

## Work offline, keep control

Ask Claude to keep everything in a folder on storage you own; that is the canonical copy. With
code execution, scripts fingerprint your files (IDs never renumber), read WhatsApp chat exports,
and print a self-contained dated page that makes no network request. Print it to PDF with your
browser. Optional helpers transcribe voice notes on your own computer, render PDF pages and print
to PDF; each needs software you may not have, never installs anything and is never required: you
can paste a transcript instead. The core scripts (the page builder, the evidence inventory, the chat reader, the hearing and ask log,
the payment ledger) use only the Python standard library, read and write files in your folder, fetch
nothing, send nothing and schedule nothing. The optional helpers run only when you ask and need packages
you install yourself: `transcribe_voice.py` needs faster-whisper and a speech model already on your
computer, `to_pdf.py` needs Playwright and an installed browser, and `render_pages.py` needs PyMuPDF. When
a package is missing the helper says so and exits; you can paste a transcript or use your browser instead.
A small ledger script adds up money owed and banked from your own CSV. Templates for every table are in each skill's assets folder.

What runs, sends and fetches: the scripts read only the folders you name and write only to your
working folder; none sends anything or opens the network. The optional helpers use software already
on your computer (a local speech model, a PDF library, an installed browser for printing). During an
update Claude also reads any mail or drive you have connected to it, to find new papers. Nothing is
sent anywhere by the plugin.
Where your Claude surface can start helper agents, Claude may hand each one a role brief from
`skills/matter-docket/references/roles.md`, with the same limits.

## Limits, plainly

- **This is a research record, not legal advice.** Title, ownership, case status, court orders,
  settlement, fees and anything sent to another party are for your lawyer.
- **It never tells you a limitation period, appeal window or filing deadline from its own
  knowledge.** A date in "dates to check with counsel" is the event date plus a period your own
  lawyer gave, with that source shown, and stays open until your lawyer confirms it in writing.
- **Nothing is sent, paid, filed or signed by the plugin.** Requests are drafts you send yourself.
- **Identity papers are listed, never reproduced;** numbers show the last four digits.
- Speech recognition and machine translation make mistakes. Their readings stay "inferred" until a
  person who reads the language checks them. A higher confidence in a reading is never advice on
  what it means in law.
- It schedules nothing. Put the "next check by" date in your own calendar.

Claude and any model provider you use process what you give them under their own terms.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE. Do not send passwords or card numbers.

## What it runs, reads and sends

- **Needs no connector.** Nothing in the package calls a connector. During an update, Claude looks at a mail
  or drive connection only if you have already connected one yourself (`skills/docket-update/SKILL.md`, "in the
  working folder and any connected mail or drive first"); without one, it asks you for the papers.
- **Local scripts, all in `skills/*/scripts/`.** Six are plain Python that uses only the standard library:
  `build_docket.py`, `make_docket.py`, `inventory_dedupe.py`, `parse_chat_export.py`, `hearing_log.py` and
  `payment_ledger.py`. They read the files in the folder you name (chat exports,
  papers, the docket record, your CSV files) and write to your working folder: the docket page, `build-summary.json`,
  the evidence register, the chat tables, the hearing and ask log, the ledger totals. None of them imports a
  network module (`urllib`, `http`, `requests` and `socket` appear in none of them), installs anything or schedules anything.
- **Optional helpers, never required, each says so and exits when its package is absent:**
  `transcribe_voice.py` needs `faster-whisper` and a speech model already on your computer, and sets
  `HF_HUB_OFFLINE=1` and `local_files_only=True` so nothing is downloaded (lines 56 and 60);
  `to_pdf.py` needs `playwright` and an installed browser, opens only the local file you give it and aborts every
  request that is not a `file:` address (line 48); `render_pages.py` needs `PyMuPDF` (`import fitz`, line 38).
- **The docket page** has inline styles, no scripts, no fonts, no images fetched and no CDN or other link. Page
  images you ask for are embedded from your own folder as `data:` text (`build_docket.py` line 869).
- **Network:** no script fetches from or sends to any address. The processes the package can start are two: the
  local detection engine below (`subprocess.run`, `build_docket.py` line 329), and, only if you run the optional
  `to_pdf.py`, the browser that `playwright` launches (`to_pdf.py` line 46), which is limited to local `file:` addresses (line 48).
- **The detection engine (optional).** It masks the private details it detects in the page; it does not promise to catch every one (some phone-like text, for example, can stay visible), so read the page before you share it. `build_docket.py` looks for a
  folder named by the environment setting `DOCKET_DISCLOSURE_ENGINE`, then for a `vendor/sensitive-data-detectors`
  folder inside an already installed plugin under `~/.claude*/plugins/cache` (`_engine_dir`, line 199). This package
  does not download, install or contain it. It is used only when Node 20 or newer is on your path and the folder's
  SHA-256 digest matches a known release (`_TRUSTED_ENGINES`, line 153). The code is copied into a private temporary
  folder, re-checked, run with `node detect_spans.mjs` for at most 10 seconds with only start-up settings of the
  environment (`_node_env`, line 305), and the folder is deleted afterwards (`prime_engine`, line 313). The text
  goes to that local process on standard input (`detect_spans.mjs` imports only `node:path` and `node:url` and opens no connection). The engine's own code is not part of this package. When Node or the engine is absent,
  the digest does not match or anything goes wrong, the built-in screen is used instead.
- **Claude and any model provider** process what you give them under their own terms.

## Install

Add the marketplace `missinglinks-ai/missing-links-plugin`, then run
`/plugin install founder-evidence-docket@missing-links`.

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
