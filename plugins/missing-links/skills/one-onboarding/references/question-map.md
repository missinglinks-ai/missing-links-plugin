# Question map

One merged list, asked once, one question at a time. Usually 7 to 9 are asked: 8 and 9 drop out when a connector supplies them, and 10 to 12 only appear when their condition holds.

Questions 1 to 9 belong to Small Business. Its `smb-onboard` skill asks them, in its own order and with its own wording (its `reference/onboard-checklist.md`), and stores the answers in its `## Business context` block. The wording below is quoted from that checklist so this map can be checked against it; if the two ever differ, Small Business's wording wins.

| # | Topic | Wording | Asked when | Stored in |
|---|---|---|---|---|
| 1 | Business one-liner | "What kind of business do you run? Give me the one-liner." | always | Business |
| 2 | Team size | "How many people work with you, including yourself?" | always | Size |
| 3 | Three biggest headaches | "What are your three biggest headaches right now — the things that eat your time or keep you up at night?" | always; replaces Small Business's separate "biggest day-to-day headaches" question, whose answer picks the two tool categories | Top headaches |
| 4 | Tools used day to day | "Which tools do you already use day-to-day? Your bookkeeping software, email, online store or point of sale, a CRM, team chat…" | always; replaces the per-category "what do you use for bookkeeping?" prompts, which are asked only for a category the answer left empty | Connected tools, once connected |
| 5 | Website or brand look | Small Business's `brand-style` capture flow (a website link, or a plain-words description) | always | Website, Brand colors, Logo |
| 6 | Output format | `brand-style` Step 4, the six-way choice: visual artifacts / Word docs / markdown / Notion pages / Canva Docs / best for the skill | always | Output preference |
| 7 | Check-in cadence | "How would you like me to check in — daily, weekly, or only when you ask?" | always | Weekly cadence |
| 8 | Country and currency | "Which country is the business in, and what currency do you invoice in?" | only if no ledger or storefront connector supplied them | Country, Currency |
| 9 | Financial year end | "When does your financial year end?" | only if the ledger did not supply it | Financial year end |
| 10 | Recent-chats scan | "May I look through your recent chats for tasks you repeat? Quick (20 to 30 chats), standard (50 to 75) or deep (100 or more), or skip it." | only if chat-history tools are present | not stored |
| 11 | Unused skills and connectors | "May I count which installed skills and connectors you have never used, from the session files Claude Code keeps on this computer? I read names only, never what you wrote." | not until this plugin carries the Unused Skills Report; then only if it loaded and local Claude Code session files are present | not stored |
| 12 | Building software | "Do you build software or keep a code project Claude works in?" | always | not stored |

The depths in question 10 are the Skills Analyzer's own scan sizes (its Phase 1).

Answers to 10 to 12 are consent for this conversation only. They never go into the `## Business context` block and there is no second profile; ask them again next time.

## Short of time

Keep Small Business's own compression: questions 1, 3 and 4, never fewer. Skipped questions keep Small Business's defaults. Ask 10 to 12 only if the person wants to go on after that; otherwise skip step 5 of the onboarding and say so.
