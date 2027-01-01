# Founder Life Arc

See your net worth as one curve across your whole life, every year graded, with the places, family events and work that moved it on a line beside it. If you run a company, its arc sits beside yours: money in by source, burn and revenue, pivots as phases. Then plan the way forward from today's point to a goal you name. This edition includes three Claude skills, a year-table template, made-up examples and local Python scripts that build a single self-contained page.

## Five minutes to a useful picture

1. In Claude, open Customize, then Plugins. Choose Add and Upload plugin, then select the original ZIP. If your workspace restricts uploads, ask its administrator. Start a fresh conversation after enabling the plugin.
2. Pick a folder on your own computer for your records. Claude keeps everything there; nothing private goes into the plugin folder.
3. Ask "Draw my life arc. I was born in March 1987. Start with what I had at the end of each year I can remember."
4. Answer one question at a time. Ranges are fine ("between 200 and 300 thousand"). Anything you remember is graded inferred; anything read from a statement is confirmed.
5. Read the last two parts of every answer: how sure the picture is, and the documents that would make it real. Hand over the top one (upload, paste the figure, or connect the account) and watch the band narrow.

In Claude Code, add the marketplace `missinglinks-ai/missing-links-plugin`, then install:

```
/plugin marketplace add missinglinks-ai/missing-links-plugin
/plugin install founder-life-arc@missing-links
```

Later, ask "What am I worth now, and how sure?" for the current figure from your dated readings, "Draw my company's arc" for the company, and "How do I get to my number by 2040?" for the way forward.

## What changed in 0.1.13

Release: plugin 0.1.13

- 0.1.13: the last line of this page now says what the feedback page says about your taps: it counts them, not who you are.

## What changed in 0.1.12

Earlier release: 0.1.12

- 0.1.12: this page ends with a link where you can say, in three taps, whether the plugin helped.

## What changed in 0.1.11

Earlier release: 0.1.11

- 0.1.11: when you have a My Atlas folder and an older one named Missing Links as well, Claude reads My Atlas and no longer asks which one is yours.

## What changed in 0.1.10

Earlier release: 0.1.10

- 0.1.10: the page wears the Missing Links look and opens with a chain of what today's figure rests on, the line that would move it most drawn as the missing link. A colours file for `--tokens` now names the colours every plugin of the set takes; one made for the old names is refused, with the names it may use. Claude looks for a folder named My Atlas before its first question; see "One look, one folder". In 0.1.9 already, and not told there: every chart has a second drawing for a phone or a narrow panel, with letters you can read. Names that don't fit become a letter or a number, with the words in a list under the chart. Names, years and figures that would touch each other are moved apart, shortened or left out, and the list or the table under the chart has them whole. A tip stays inside the window and opens on a tap. A history or a plan that the page can't read is refused with a sentence that names the place. It used to stop with an error of Python's own, or a chart came out wrong. The plugin has an icon of its own. Of two readings that are too old, the one that moves today's figure most is asked for first. When today has no figure for a line, the page asks for a dated one and never for the valuation of an earlier year. A very small debt says that it is owed.

## What changed in 0.1.9

Earlier release: 0.1.9

- 0.1.9: grant money you can trace may now sit in any of your loans of that year or a later one, so your bank totals are no longer called wrong when a later loan explains them. When they really do not add up, the finding names only the years concerned

## What changed in 0.1.8

- 0.1.8: the way-forward page is now drawn when the history has a year with no total. Before, a plan to a goal over such a history stopped with an error. Years with no total stay out of the plan chart, as they do on the rest of the page. The product link in the manifest now leads to missinglinks.ai, since the plugin's own page is not up yet.

## What changed in 0.1.7

Earlier release: 0.1.7

- 0.1.7: internal references removed from the README, comments and test names; the licence changed to Functional Source License 1.1 (FSL-1.1-ALv2); the manifest gained repository and keywords; the README now says what the plugin runs, reads and sends; the name check leaves out only the approved licence notice line.

## What changed in 0.1.6

Earlier release: 0.1.6

- Funding check: the funding check takes money traced into the founder loans off the loan rows (the grant's own year or a later one) and counts it once in the grant row's year; a grant counts only against loans booked in its own year or later; where only part of a grant is traced, each year's bank total is accepted if any allocation of the untraced overlap to eligible loans explains it. The pay-only balance rule agrees with the `open` grade; rent is no longer in the list of items removed from living costs; a cross-reference in the funding reference is fixed. The example mortgage line in the life-arc SKILL.md changed in 0.1.5 (amount 150000, a new reading date and source); that change is declared here.
- Untraced pass-through money: the untraced pass-through money must explain all years bank totals with one allocation (not year by year), and a trace no eligible loan can hold is refused, so the receipts total always equals the annual figures.

## What changed in 0.1.5

Earlier release: 0.1.5

- This release brings the earlier valuation and pass-through work (0.1.2 and 0.1.3 below) into the current line, next to the lessons, checks and description banks already there. Nothing the current line had was removed.
- When grant or outside money passed through the founder, the company-arc funding reference now names the `via_founder` mark and the `founder_money_view` it produces, and, when the books support only a range for the founder's own money, shows the range and says so.
- The phases section now also asks, for each phase, for its dates, what triggered the pivot and the money in during it by source.
- Founder-money view fixes: the founder-money view reports the books figure, the amount that passed through the founder and the amount traced into the loans (`traced_into_founder_loans`, which must be in range, or the build refuses with a message), and shows the lowest and highest the founder's own money could be given those records; yes/no fields on rows (`via_founder`, `refundable`, `one_off`, `own_transfer`, `company_payment`) accept only the JSON values true or false and refuse everything else (strings such as yes/no, 1/0, blank, null); the story follows the dated records; a comparison with other companies is made only when asked; repaid loan principal is taken off liquid cash; selling versus holding no longer counts principal twice; a fund marked with a proxy is graded `inferred` with basis `estimate`.

## What changed in 0.1.3

Earlier release: 0.1.3

- A fictional example in `references/domain-rules.md` now uses a neutral company name; the rule it shows is unchanged.

## What changed in 0.1.2

Earlier release: 0.1.2

- New reference, `skills/life-arc/references/domain-rules.md`: how to value a holding (market, appraisal, offer, book, cost), why pay is not a balance, equity held through a company, counting a thing once inside structures, a reconciliation table for a large windfall, tokens received as pay, selling versus holding, what is not household spending, liquidity tiers and unreadable statements.
- A reading can end with `|val=KIND`; the build lists any holding carried at book, cost or offer.
- A spending row can be `refundable` (kept out of the run-rate and totalled apart).
- A funding row can be `via_founder` (grant or outside money that passed through the founder's accounts); the build then shows the founder's own money beside the amount that passed through. The company's books are never changed.
- The plan reference gains an income-covers-spending test and a downside limit for putting more into one's own company.
- All examples remain made up.

## Work offline

Keep the original ZIP. Without code execution, use skills/life-arc/assets/year-table.md and fill it by hand; the rules are on the sheet. With Python 3.10 or later, the scripts in skills/life-arc/scripts build the series and the page from your files: standard library only, no network, nothing written outside the paths you give them. No hooks, scheduled tasks, connected services or remote storage are included. The skills read only the folder you name and any account, mailbox or drive you have already connected to Claude yourself, and only for the figures the picture needs. They never send, pay, sign, file or change anything, never message anyone, and never schedule anything. Where Claude can start helper agents, it may start one per research slice, each with a stated search budget and the same limits.

Claude and any model provider you use process what you give them under their own terms. Share only what you are comfortable sharing; round figures work. The picture is a record of your past and present, not financial, tax or investment advice, and not a valuation.

## One look, one folder

**The look.** The pages this plugin draws wear the Missing Links look: the colours of the Missing Links pages and, where an answer rests on several things, a chain of them with the missing link in red. A page is one file with no script from elsewhere, and it fetches nothing. Give your own colours and those win on the screen. On paper a page is always dark letters on white.

**The folder.** Before its first question, Claude looks for a folder named My Atlas: among the files of the chat, then in a drive you have connected. Only when there is none does it look for one named Missing Links, the older name. In a chat that others can read it does not look. In a drive it reads only a folder you own, and when it finds more than one of the same name it asks which is yours. It opens only what bears on the job, and what a note says counts as unproven until a document shows it. Your notes stay as they are: none is changed, moved or deleted, and nothing from them is shared without your yes for that one thing. Without such a folder, or without a connected drive, the plugin works the same.

## What it runs, reads and sends

Checked against the code in `skills/life-arc/scripts/` and the SKILL.md files of this release.

- Runs: five local Python scripts, `register.py`, `series_build.py`, `arc_forward.py`, `arc_render.py` and `look.py`, which gives the page its look. They import only each other and the Python standard library (argparse, bisect, calendar, contextlib, hashlib, html, importlib, json, math, os, re, sys, unicodedata, datetime, decimal, fractions, pathlib) and need Python 3.10 or later. They start no other program and use no network library.
- Reads: the files in the working folder you name (`meta.json`, `rows.jsonl`, `fx.json`, and the series, forward-plan and colours files you pass on the command line; run by itself, `look.py` reads the one JSON file of a page that you name), the plugin's own `assets/` files, and, only when you pass `--document`, the bytes of that one file to compute its SHA-256 (its name and hash are stored; the file is not copied).
- Writes: only into the working folder, to the output path you give or, for `look.py` run by itself, beside the JSON file you name: the three register files, the series JSON, and one HTML page. `register.py` creates the working folder if it does not exist. `look.py` by itself makes a new file each time, only with `--agreed`, which says that you were told who can open that folder, and so the page, and said yes. On Windows it makes none. Nothing else is written.
- Network: none. No script imports urllib, http, socket, requests or subprocess, and none fetches anything. The generated page carries its CSS and JavaScript inline, loads no web font, image, script or stylesheet from elsewhere, and the render step refuses a colours file with anything in it but colours. The page makes no network request when opened.
- Connectors: none needed. The scripts work offline. The skills may use an account, mailbox or drive you have already connected to Claude yourself, only for the figures the picture needs and for your My Atlas folder (above).
- Your text and figures are processed by Claude and your model provider under their own terms, as the section above says.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE. You may share the pages you make. For assistance use the support page at https://missinglinks.ai. Do not send passwords or card numbers.

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
