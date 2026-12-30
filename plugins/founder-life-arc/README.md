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

## What changed in 0.1.9

Release: plugin 0.1.9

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

## What it runs, reads and sends

Checked against the code in `skills/life-arc/scripts/` and the SKILL.md files of this release.

- Runs: four local Python scripts, `register.py`, `series_build.py`, `arc_forward.py` and `arc_render.py`. They import only each other and the Python standard library (argparse, bisect, calendar, contextlib, hashlib, html, importlib, json, math, re, sys, unicodedata, datetime, decimal, fractions, pathlib) and need Python 3.10 or later. They start no other program and use no network library.
- Reads: the files in the working folder you name (`meta.json`, `rows.jsonl`, `fx.json`, and the series, forward-plan and tokens files you pass on the command line), the plugin's own `assets/` files, and, only when you pass `--document`, the bytes of that one file to compute its SHA-256 (its name and hash are stored; the file is not copied).
- Writes: only into the working folder or to the output path you give: the three register files, the series JSON, and one HTML page. `register.py` creates the working folder if it does not exist. Nothing else is written.
- Network: none. No script imports urllib, http, socket, requests or subprocess, and none fetches anything. The generated page carries its CSS and JavaScript inline, loads no web font, image, script or stylesheet from elsewhere, and the render step refuses a tokens file containing `@import`, `url(`, `http:` or `https:`. The page makes no network request when opened.
- Connectors: none needed. The scripts work offline. The skills may use an account, mailbox or drive you have already connected to Claude yourself, only for the figures the picture needs.
- Your text and figures are processed by Claude and your model provider under their own terms, as the section above says.

## Files and access

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE. You may share the pages you make. For assistance use the support page at https://missinglinks.ai. Do not send passwords or card numbers.
