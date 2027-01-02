# Missing Links

Missing Links finds the missing links in your goals and fills them. It searches what you share, in chat or in the notes you choose, for what is blocking each goal, names the one bottleneck (the missing link), and shows the fix as a decision card with real options and the odds in plain words. You tap to choose, and it checks later whether your call held.

It also carries a one-conversation onboarding for your business: it learns your business through the interview of Anthropic's Small Business plugin, bundled here with its skills, connects the tools you name one at a time, gets a first result on your own data and names up to five technological missing links in your setup, each with evidence from your own context. See "The onboarding" below.

You can use Missing Links in Claude without connecting our service. To keep a record, you can choose your own storage, such as Google Drive or OneDrive, or use the optional Missing Links service hosted on Microsoft Azure in Singapore. When Claude calls our service, we receive the information included in that request. We store the items you choose to save, such as notes, decisions and card responses. Disconnecting the service leaves saved items in place. See our [privacy policy](https://missinglinks.ai/privacy) for details and deletion options.

## How to use it

Install it one of two ways. Both give you the released plugin: a new version reaches you only after it has passed a test run as a new founder.

- **Claude app (claude.ai, desktop, Cowork):** Customize > Plugins > Add > Add marketplace, enter `missinglinks-ai/missing-links-plugin`, connect GitHub if it asks, then add **Missing Links**. Or, if you were sent a zip: Customize > Plugins > Add > Upload plugin, and choose the zip.
- **Claude Code:** `/plugin marketplace add missinglinks-ai/missing-links-plugin`, then `/plugin install missing-links@missing-links`. Without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` first.

If Claude says a connector gave no tools, add it by hand on claude.ai in a browser or on a computer, not in the phone app: Customize > Connectors > Add custom connector, then start a new chat, on your phone too if you like. The addresses:

- Missing Links: `https://mcp.missinglinks.ai/mcp`
- Exa Decisions (optional): `https://mcp.exa.ai/mcp?tools=web_search_exa,web_fetch_exa,web_search_advanced_exa&login`

Claude Code may ask whether Claude may read a file of this plugin. Allow it: the plugin's steps are in those files. To be asked less often, add `Read(~/.claude/plugins/**)` under `/permissions`, which lets Claude read the files of your installed plugins.

Then:

1. Tell Claude what you want, what you tried and where progress stopped. You can start in chat without connecting anything.
2. For a saved record, ask to set up Missing Links. Choose your sources and approve each change. Microsoft 365 is optional for OneDrive users.
3. To set up your business and your tools in one conversation, say "set me up", or in Claude Code run `/missing-links:onboarding` (see "The onboarding").

The words you can use with it are in `skills/missing-links/references/words.md`, for example "find the missing links", "show me the decision card" and "run radar".

After that, just bring any decision, choice or stuck goal to Claude. The method is always on hand, because this plugin carries it.

## Example prompts

- "Set up Missing Links. My notes are in OneDrive."
- "Find the missing links in my plan to hire a first salesperson."
- "Show me the decision card for choosing between the two suppliers, with the odds in plain words."
- "Run radar." (A scored search needs the optional Exa Decisions sign-in. Without it, Claude checks what you paste, unscored.)
- "Is my Missing Links up to date?"
- "Set me up." (the onboarding for your business)
- "Fix missing link 1." (after the onboarding named your missing links)

## What it costs

Nothing today. Nothing of yours is ever locked. The Atlas desktop app described further down is a separate product with its own licence.

## What's included: connectors, skills, commands, hooks

- **Connectors** (on this plugin's Connectors tab; each person signs in with their own account):
  - **Missing Links** (`https://mcp.missinglinks.ai/mcp`): your own Library. Claude searches it before asking you about yourself. Each person signs in to their own space.
  - **Exa Decisions** (optional): typed probabilities from web evidence, used as one source among others. It needs an Exa sign-in.
  - **Helpers** (optional, each with its own sign-in): **Notion** for notes and plans, **Asana** to turn a decided call into a dated task, **HubSpot** for the people and deals behind a decision. Claude's own Microsoft 365 connector helps too; it is in Claude's settings, not in this plugin. Gmail, Google Calendar and Google Drive are carried for the onboarding (below), and Claude's settings have them too. Claude offers a helper only when an open missing link needs it, and connects nothing without your yes.
  - **Business tools, for the onboarding** (optional, each with its own sign-in, connected one at a time only when you name that tool): the set Anthropic's Small Business plugin carries, without its two payment services: Airwallex, Apollo.io, Atlassian, Canva, Clay, DocuSign, Emergent, Expensify, Gmail, Google Calendar, Google Drive, Gusto, HubSpot, Intuit Mailchimp, Intuit QuickBooks, monday.com, MYOB, Notion, Ramp, RingCentral team chat, Shopify, Slack, Square, TikTok, Trello, Wix, Xero, Zapier, Zoho Books, Zoho CRM, Zoho Desk, Zoho Projects and Zoom. None is needed: the onboarding works with whatever you connect, or nothing. The QuickBooks connector in this list is Intuit's older one, due to stop working in January 2027.
- **Skills**:
  - **missing-links**: the method, the record format and the cards (boot pack r5), the setup in as few taps as possible, reports drafted in chat and delivered by the rule in `report.md`, and plain-word odds.
  - **kdd-bisociation**: finds links between two areas nobody has connected, and tests each one.
  - **atlas-gap-discovery**: when the gap is a capability, looks for an existing template before anything is built.
  - **atlas-decision-storybook**: walks a big choice through, then carries out and keeps what you approved.
  - **atlas-context-discovery**: when one fact is missing, finds it just in time, with your consent.
  - **atlas-radar**: the radar. It looks for what would close each open missing link, checks approved searches with Exa when supported, and shows at most three a day.
  - **missing-links-pages**: builds your pages (the board, decision cards) in your own Claude, from the page kit and the Missing Links design system carried here.
  - **missing-links-reconcile**: keeps your setup in step with this plugin. It compares what this version declares with your setup, shows each difference, and fixes it on your yes.
  - **one-onboarding** and **fix-a-gap**: the onboarding for your business and the fix for each missing link it names (see "The onboarding").
  - **Bundled skills, for the onboarding**: Small Business's own skills (Anthropic) that serve a founder or a family office: ap-processor, brand-style, build-agent, build-connector, business-pulse, canva-creator, cash-flow-snapshot, close-month, content-strategy, contract-review, grant-rfp-writer, inbox-manager, invoice-chase, monday-brief, month-end-prep, pay-the-bills, proposal-builder, report-builder, report-pack, smb-onboard, smb-router, social-content-engine, tax-prep and tax-season-organizer; claude-automation-recommender (Claude Code Setup, Anthropic); workflow-pattern-analyzer-web (Claude Skills Analyzer); and find-skills (Find Skills).
- **Onboarding**: the start-here journey, spelled out as tap cards in chat (`skills/missing-links/references/onboarding.md`): ten taps about how you like things, where your notes live, what you want, and your radar topics. Skip any round.
- **Schedules, declared**: a morning check (daily, including whether your setup has drifted from this version; new versions arrive through the plugin's own update sync), the radar (daily) and a look-back (weekly). A plugin can't create scheduled tasks itself, so your Claude offers each one word for word and you press Schedule.
- **Commands**: in Claude Code, `/missing-links:setup` runs the setup and `/missing-links:onboarding` runs the onboarding for your business. In the Claude app, say "Set up Missing Links" or "Set me up".
- **Hooks**: one, at the start of a session in Cowork and Claude Code. It prints a single line saying the plugin is installed. It gives Claude no instruction and calls nothing. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.
- **Checks**: `skills/missing-links-reconcile/references/declared.json` is this version's declared state: each ability with its test, the connectors, skills, schedules, pages, and the fingerprint of every file. `tests/regression.py` runs the 39 acceptance tests on the probability code, and `tests/test_listing.py` runs the listing tests.

**Atlas on your computer.** Missing Links works without it. Atlas is a separate, paid product with its own licence; what it costs and which computers it runs on is on https://missinglinks.ai/atlas. If you ask for it, setup walks you through it (`skills/missing-links/references/atlas-setup.md`): install the Atlas desktop app, enter its licence, press Connect so Atlas adds its own connector to Claude, then Claude places the method's skills and fills your Library in waves, after your yes. This needs the Claude desktop app, Claude Code or Cowork on that computer. The connector entry itself isn't in this plugin, because Atlas writes it for your computer when you press Connect; for a person who set it up, the plugin checks that it is there and stops the jobs that read that Library if it isn't.

**Your Library is yours.** Atlas is designed to turn your documents into a linked, sourced wiki in a folder you own: your material, linked Markdown pages, evidence records for the statements on those pages, your AI instructions and a history of the changes Atlas made. The aim is that you can take it to any AI tool that can read the files in a folder. That has not been tested end to end yet (`skills/missing-links/references/atlas-library.md`).

Not inside:
- Published pages. A page lives in the account that made it, so your Claude builds yours from the kit.
- Anything of the author's own: his record, notes, decisions, principles library, pages and example cards.

## The onboarding

One onboarding for your business and the plugins bundled here, which work well together. Say "set me up" (in Claude Code you can also run `/missing-links:onboarding`), and in one conversation it:

1. looks at what is already there (a saved business profile, connected tools, chat-history tools) without asking, opening a file or running a command, and asks its first question;
2. runs Small Business's own interview, one question at a time, and saves your answers in Small Business's own business profile after you approve them;
3. connects the tools you name, one at a time, for your first headache;
4. gets a first useful result on your own data;
5. names up to five technological missing links in your setup, each with evidence from your own context, after you agree to each scan;
6. offers to save them, numbered, as your Atlas seed: your missing links, with the optional pages below. They go as a note into My Atlas, your one folder that other apps use too (`sources/missing-links`). It is in your own Google Drive, or in the working folder on this computer if no Google Drive is connected. The note is written only after you see them, where they go and who can see them, and say yes;
7. tells you what to say next time to each plugin inside.

You can ask to fix a gap the onboarding listed, say "fix missing link 1": the `fix-a-gap` skill sorts that gap into the kind of fix it needs and takes its route. In a new conversation it looks for your saved seed first, says which list it found and asks you before opening it; if there is none, it cannot be read or you say no, it asks you to name the gap and its evidence again. Google Drive is the path the seed is built for; on 31 December 2026 a made-up list saved there in one conversation was found again in the next, and OneDrive is not supported yet. The seed never overwrites or deletes a file of yours. It is a Markdown file of your missing links, and can have the optional pages below; your business profile stays in Small Business's own memory block.

It reads only after you agree, sends nothing on your behalf and installs nothing without your yes. Outside this conversation and Small Business's own profile, the one thing it writes is your seed, to your own Google Drive (or the working folder), and only on your yes.

With the seed it can save an optional page, `<date>-brand.md`: how you like things to look and sound, taken only from answers you already gave (your website or brand look, your output format, and your voice profile if one was built), each line naming where it came from and "not captured yet" where you gave none. It adds no question to the interview. In a new conversation `brand-style` and the skills that write for you find your brand page in the seed and ask you before opening it.

If you name documents that hold the ideas you work by, the seed can also hold a lattice page, `<date>-lattice.md`: those ideas, one landmark per document, each with where in the document it came from. Each document is read only after asking you, on its own yes; name none and there is no lattice page. In a new conversation it asks you before opening the lattice page, then shows each idea with its source.

### What is inside

| Part | What it does here |
|---|---|
| Small Business (Anthropic) | the interview, your business profile, connecting tools, the first result, the welcome page |
| Claude Code Setup (Anthropic) | for people who build software: what to automate in a code project |
| Claude Skills Analyzer | finds tasks you repeat in recent chats |
| Find Skills | finds an existing skill for something you lack |
| Unused Skills Report | counts skills and connectors you installed and never used |

Small Business here has no connector for two payment services; if you use one, the onboarding connects it the way Small Business connects any tool it does not list. The Unused Skills Report is not in this folder yet; until it is, the onboarding tells you so and skips that step. Some of the routes `fix-a-gap` names are not in this folder yet either; for each one it tells you so and uses a skill that is here instead. For a document you make by hand, `fix-a-gap` has a route only when you make it again and again: a recurring spreadsheet report, or the proposals and estimates you write for each new job. A one-off document, a single proposal or estimate included, has no route here and the gap stays open. Anthropic's document skills for spreadsheets, Word documents and PDFs are not part of this plugin; when a gap needs one, `fix-a-gap` says so and that you can install them yourself from Anthropic. `NOTICES.md` lists every source, commit and licence, and what was changed.

Our own files are under `LICENSE` (FSL-1.1-ALv2). Bundled files keep their own licences; see `NOTICES.md`.

## Privacy and your data

- Your record lives where you choose: in your private space on the Missing Links connector, or, if you want, in a folder named "Missing Links" in your own storage (for example OneDrive). Your Claude writes it after your yes. That record does not go into My Atlas, which holds your list of missing links and its optional pages, so with a record in your own storage you can end up with both folders. If you have only the older folder "Missing Links", the list and its pages go there.
- Reports and requests are drafted in chat, and nothing goes anywhere until you say yes to that one report's exact words, the route it will take and, for email, its subject; the routes, the checks and what happens when a route fails are in `report.md`, in the plugin's `skills/missing-links/references/`.
- The hosted connector uses WorkOS sign-in and stores pages, boards, decisions, outcomes, taps and words you choose to save on Microsoft Azure in Singapore. It reads and searches your private space. This is separate from your local Atlas Library and optional record folder.
- Exa receives only searches you review and approve individually, including any options and questions. Without the required tools you can work from evidence you supply.
- With your approval Claude can run the bundled Python probability calculation offline in an isolated code tool. Without it you get a text comparison. The directory edition includes the Python source in Markdown.
- If you connect a helper (Notion, Asana, HubSpot), Claude reads or writes there only for the step you said yes to, under that service's own terms.
- Nothing is sent, shared, bought or connected without your yes for that one thing.
- The method's skills do not read Claude's memory or your other chats. They work from what you say in the chat you are in and from the files you point them to. The onboarding saves Small Business's business profile in Claude's memory after you approve it, and looks through your recent chats, or the names in the session files Claude Code keeps on this computer, only after your yes to that question.
- The plugin's own files carry no tracking code. Setup counts your taps only to tell you the number.
- Hosts the method reaches, and nothing else: `mcp.missinglinks.ai` (the Missing Links connector, after you sign in), `mcp.exa.ai` (Exa Decisions, only if you connect it; Exa is a connector listed in Claude's own directory), `mcp.notion.com`, `mcp.asana.com` and `mcp.hubspot.com` (the helpers, each only if you connect it), and `fonts.googleapis.com` with `fonts.gstatic.com` (pages built from the kit ask Google Fonts for two typefaces when they open in a browser: the first host sends the list, the second the font files; without them the page uses your device's own), and, only for a report you said yes to, your own mail connector or mail app (the rule is in `report.md`). `github.com` is also named here: the plugin's manifest links its source repository there, and the marketplace you add to install it is hosted there, so Claude fetches the plugin from it when you install or update; the plugin's own files make no request to it. `missinglinks.ai` is named for the same reason: the manifest gives it as the product's website, and the plugin's own files make no request to it. `start.missinglinks.ai` is named because the last line of this page links to it: it is reached only when you open that link, and the plugin's own files make no request to it. Four things are not on that list, and why: your own Atlas connector is local, written on your computer by the Atlas app when you press Connect, and is not carried in this plugin; your storage (OneDrive or Google Drive) is reached through Claude's own connector that you connect, and the plugin carries no storage address; the template catalogue that the gap-discovery skill names (`artifacts.market`) has no approved release, so the plugin does not reach it and the skill reads only a catalogue snapshot you supply; and your own mail connector or mail app, used only for a report you said yes to, because it is yours and not a host the plugin chooses (the rule is in `report.md`).
- Hosts the onboarding and its bundled skills reach, each only when you connect that tool or say yes to that step: the business tools' connectors, `mcp.airwallex.com`, `mcp.apollo.io`, `mcp.atlassian.com`, `mcp.canva.com`, `api.clay.com`, `mcp.docusign.com`, `mcp.emergent.sh`, `www.expensify.com`, `gmailmcp.googleapis.com`, `calendarmcp.googleapis.com`, `drivemcp.googleapis.com`, `mcp.api.gusto.com`, `mcp.hubspot.com`, `ai-inc.mailchimp.com`, `ai-inc.quickbooks.intuit.com`, `mcp.monday.com`, `mcp.myob.com`, `mcp.notion.com`, `mcp.ramp.com`, `mcp.labs.ringcentral.com`, `setup.shopify.com`, `mcp.slack.com`, `mcp.squareup.com`, `business-api.tiktok.com`, `mcp.trello.com`, `mcp.wix.com`, `mcp.xero.com`, `mcp.zapier.com`, `claude-zohobooks.zohomcp.com`, `claude-zohocrm.zohomcp.com`, `claude-zohodesk.zohomcp.com`, `claude-zohoprojects.zohomcp.com` and `mcp.zoom.us`; the website you give `brand-style`, which reads it with Claude's own web tool; and, when you ask `build-connector` for a tool with no connector, the public MCP registry (`registry.modelcontextprotocol.io`), Zapier's app pages and that vendor's own API documentation.
- What runs on your computer for the onboarding: Find Skills runs `npx skills find` with `DISABLE_TELEMETRY=1` only after your yes to that search: it fetches the `skills` package from the npm registry (`registry.npmjs.org`) and sends your search words to the skills.sh catalogue (`skills.sh`), and it installs a skill only on your yes to that one skill. Claude Code Setup reads your code project and changes nothing. `NOTICES.md` lists every bundled part, its source, commit and licence.
- The [privacy policy](https://missinglinks.ai/privacy) covers the hosted service. This section covers what the plugin does on your side.

## Support

- Say "send feedback" or "report a problem": Claude drafts it in chat and, on your yes, delivers it to Missing Links support (missinglinks.ai/support) by the rule in `report.md`.

## Troubleshooting

- **"Set up Missing Links" does nothing.** Check that the plugin is added and switched on (Customize > Plugins), then start a new chat.
- **The Missing Links connector shows no tools.** Open the plugin's Connectors tab and sign in; if there are still none, add it by hand (see "How to use it"). The method still works from your record without it.
- **A page looks plain.** The two typefaces come from Google Fonts. Where they cannot load, the page uses your device's own and everything else works.
- **A scheduled check did not run.** A plugin cannot create a schedule by itself. Say "check my setup" and Claude offers each schedule again for you to press Schedule.
- **Your setup seems out of step with a new version.** Say "is my Missing Links up to date".

## What changed in 0.3.20 (2 Jan 2027)

- The small edition in Claude's plugin directory now has a version of its own, which moves only when its own text changes. Until now each release of this plugin gave that edition a new number, and Claude's directory took each as a new submission. Its build also knows the rest of what the directory names as a reason to refuse a change of text. Nothing changes in this plugin.

## What changed in 0.3.19 (2 Jan 2027)

- The small edition in Claude's plugin directory writes two file names with their folder again. Written alone, a name that ends in .md reads as a web address, and Claude's directory does not take a version by itself that names an address the served version does not have. What the edition does is unchanged, and nothing changes in this plugin.

## What changed in 0.3.18 (2 Jan 2027)

- The small edition in Claude's plugin directory shows the shape of a decision card, of a check result and of a link as quoted lines, no longer as a code block. Claude's directory does not take a new version by itself when a plugin with a code block changes its text, so that edition had stayed at 0.3.9 since 31 Dec 2026. What the edition does is unchanged, and nothing changes in this plugin.

## What changed in 0.3.17 (2 Jan 2027)

- Shorter descriptions of the plugin's skills, about 10,000 characters in all in place of about 22,000, so that your other skills keep more of theirs in the list Claude reads at the start of a chat. What each skill does, and its instructions, are unchanged.

## What changed in 0.3.16 (2 Jan 2027)

- Cash Runway 0.1.16: the line under the page's chain now asks for the money before the day it names, not by that day, because bills go first on a day; when that day is the day the plan is read, the line is left out.
- Cash Runway 0.1.16: for a cut without a lead time that would take effect after the first short day of the pot its line is in, the page says so under "Start by" and gives no start day.
- Cash Runway 0.1.16: its notes and instructions now say less where they said more than the plugin does.

## What changed in 0.3.15 (1 Jan 2027)

- Cash Runway 0.1.15: for a sale or other money coming in that takes time, the last day to start it is now one day earlier. Bills go first on a day, so money that came in on the first short day itself was too late for it.
- Cash Runway 0.1.15: for a cut that needs more notice than its lead time, the last day to start it now counts the notice. For money coming in with a lead time, or a cut with a lead time that names the pot its line is in, that can still be started in time, when the plan's own date is too late for the first short day, the page says what the start day is for and names the date the plan has.
- Cash Runway 0.1.15: a date written another way, such as 20270615, no longer leaves you without a page.

## What changed in 0.3.14 (1 Jan 2027)

- Cash Runway 0.1.14: for money that is not signed yet, the page now says when signing would make another account run short sooner, even in the same month. It names the income a sale would end. It also says when the money comes too late for the first day an account runs short.
- Cash Runway 0.1.14: for a signed sale or a cut, the page now also says when it makes another account run short some days sooner within the same month. When it makes its own account run short sooner, the page says so in words, not as a number of days below zero.
- Your saved brand page: the instructions now give its name with the date in front from the first step. If you only have the older folder "Missing Links", the page is kept there.
- This page now says that your record is not kept in My Atlas, so you can end up with two folders. It also gives the lattice page its name with the date in front.
- This page now names start.missinglinks.ai, where its last line links to. It is reached only when you open that link.
- The last line of this page, and of the five other plugins' pages, now says what the feedback page says about your taps: it counts them, not who you are.

## What changed in 0.3.13 (1 Jan 2027)

- Your list of missing links is now saved in your one folder, My Atlas, which other apps use too. It is a plain text file, also on Google Drive. If you only have the older folder "Missing Links", that one is still used. Nothing is saved before you say yes to the place, the words and who can see it. Lists saved before are still found.
- US estimated tax: the step that splits what is left into payments now counts a payment due today, as the tax rules beside it already did.
- Changing your colors: the instructions now name your saved brand page as it is named today, with the date in front.
- Cash Runway 0.1.13: for money that is not signed yet, the page says if signing would make you run short, or run short sooner.
- The page of each of the six plugins ends with a link where you can say, in three taps, whether it helped.

## What changed in 0.3.12 (31 Dec 2026)

- Cash Runway 0.1.12: when a move is itself what makes an account run short, such as a sale that ends an income, the page names the month. It said before that the account does not run short. A move that sends less to another pot, such as half the owner's pay, says what that pot no longer gets. It said "nothing in another pot" before, unless that pot ran short sooner. Where cash lasts to the end of the count, the page names the day the count stops, not only the month.
- US estimated tax: a payment that is due today counts as still to pay. It was left out before.
- Atlas: the onboarding and the start page said that the Atlas app is not ready and has no price. The app for your computer exists, as a separate product with a price of its own; what is still to come is Atlas inside Claude, and the texts now say which is which.
- Plugin Creator 0.1.10: the storyboard guide and the skill agree on which step is drawn as the missing link.
- The start page and the setup check say what 0.3.11 changed: no folder is made for reports, and each report needs its own yes, as `report.md` says. The plugin's own last words about that folder are gone; a folder you made stays yours, and reconcile helps you stop its shares.

## What changed in 0.3.11 (31 Dec 2026)

- After the word check and your yes to the exact words, the route and the subject, a report goes to Missing Links support by email, by the first route in `report.md` that applies: your own mail if Claude can send from it, otherwise an email link you open and send.
- The "Missing Links · reports" folder is retired, with its receipts, the "It works" and "Still broken" answers and follow-up files. If you made one, reconcile offers to stop each share on it, on its lanes and on single files in it, each on your yes, and never deletes your files; until each of those shares stops, whoever it was shared with may still read what is there.
- The start page's morning check has two steps now. If yours still looks for receipts, reconcile shows you the new wording to put in its place.

## What changed in 0.3.10 (31 Dec 2026)

- Starting with nothing connected goes further. Setup and the onboarding ask their first question before they open a file of the plugin. "Run radar" without a record asks for the one thing you are stuck on. Links between two areas can be found from what you tell Claude about each; no index of your notes is needed.
- The Atlas desktop app is optional, a separate and paid product. The check of your setup no longer calls it missing when you never chose it, and the pages say where it comes from.
- In Claude Code the two commands are `/missing-links:setup` and `/missing-links:onboarding`. This README named them without the first part before.
- Month end: the payroll check compares gross pay and the employer's taxes with the wage expense in the books. It took net pay before and raised a false alarm for every business with employees. A difference of 0.50 or more is flagged whether it is up or down.
- The cash forecast names a shortfall also where a bill or a fixed cost isn't known, if what is known falls short already. A cash forecast or a close packet that is there under the same name stays as it is; the new one gets the next free number.
- US 1099 forms: your accountant's packet says that a payment that has to be reported is subject to backup withholding where the payee has given no tax number.
- A board's long title no longer pushes the speaker and the arrows off the screen of a phone, a half-open phone or a laptop. The page check goes to every card of a board twice, by scrolling and by its dot, and names a button or a dot that nobody can reach. A page built where no browser opens ends with `BUILD NOT CHECKED` and the reason. A choice on a decide card needs a picture that is a drawing.
- The five plugins that install beside this one carry small repairs: founder-cash-runway 0.1.11, founder-life-arc 0.1.11, founder-evidence-docket 0.2.3, founder-patent-filing 0.2.11 and plugin-creator 0.1.9. When you have a My Atlas folder and an older one named Missing Links as well, they read My Atlas and no longer ask which one is yours.
- The small edition in Claude's plugin directory now also answers "was my call right?" when you have no card yet: it says so, and shows how a check works with a made-up card.

## What changed in 0.3.9 (31 Dec 2026)

- The five plugins that install beside this one now share one look and one folder rule. Their pages wear the colours of the Missing Links pages and open with a chain that shows what the answer rests on. Before the first question Claude looks for a folder named My Atlas among the files of the chat and in a drive you have connected, and it leaves every note there as it is. Each of the five still installs and works by itself.
- Each plugin's own README says what else changed in it: founder-cash-runway 0.1.10, founder-life-arc 0.1.10, founder-evidence-docket 0.2.2, founder-patent-filing 0.2.10 and plugin-creator 0.1.8.
- Each of the six plugins has an icon of its own.
- The icon of Missing Links is its own mark: three links, the middle one broken.
- Three sentences follow the official pages again: the rule on qualified business income takes up to 20% of that income off, not 20% off the tax; the higher safe harbour starts at USD 75,000 for a married person who files separately; and ServiceTrade lists access for other programs under Premium for fire protection.
- With the connector there, a new chat looks at the calls you kept and says first which one is overdue or comes next, with its date.
- Setup looks whether the connector gave its tools. If not, it says in one line what to add and where, and goes on without them. When you skip the questions, you still leave with a first missing link and one useful answer.
- The radar gets its search when a call is kept, and you see the exact words first. A link without one is named as not watched.
- Canva: without a template to fill in, Claude copies your own design, one copy for each row, and leaves the original as it is. A photo you say is in Canva already is looked for in your own folders, and a file from your computer goes there only when you chose it and said yes. A free account can upload too.
- Estimated US tax: the instalment due on 15 January 2027 is worked out as part of 2026, tax already withheld is asked for and counts, and an instalment you missed is shown apart and asked for once.
- Setup offers Intuit's newer QuickBooks plugin to a business in the United States now. Elsewhere it works from files exported from QuickBooks.
- What it costs is said in the same words in every place: "Nothing today. Nothing of yours is ever locked." The README, the start page and the onboarding promised more than that before.

## What changed in 0.3.8 (31 Dec 2026)

- Payment reminders: before it drafts anything, Claude shows the overdue invoices with the payments it found beside them, and asks you once which are already paid.
- The cash forecast starts from today's balance and counts each bill once. When it does not know your bills, your fixed costs or the sales still to come, it says what is missing and gives no net figure.
- US 1099 forms: a form that is due is filed on time also without a W-9, with the number left blank. The packet for your accountant names the kinds of payment that are left out.
- Whole steps and table rows that had been lost from the skills taken from Small Business are back.
- The other plugins of this marketplace carry repairs too: this year's US patent fees in Patent Filing 0.2.9, charts that can be read on a phone in Life Arc 0.1.9, a refused plan that is no longer overwritten in Cash Runway 0.1.9, and small repairs in Plugin Creator 0.1.7. The case file, Affairs in Order 0.2.1, is part of this release. Each plugin's own README says what changed in it.

## What changed in 0.3.7 (30 Dec 2026)

- The tax figures are those of 2026, with the 2027 ones beside them: brackets, wage base and due dates for estimated tax. The earlier version still had 2025.
- Canva: designs can be filled in from a template on the Pro and Teams plans too, not on Enterprise only. When you have no template that can be filled in, one of your own designs is offered instead, and you confirm it first. The upload limit is 50 MB.
- ServiceTrade needs its Premium plan before Claude can reach it.
- The year-end 1099 list knows the limit for payments made in 2027: USD 2,100.

## What changed in 0.3.6 (30 Dec 2026)

- The year-end 1099 list now takes the federal limit from the year the payment was made: USD 600 through 2025, USD 2,000 for 2026, inflation-adjusted from 2027. States may have their own limit.
- The list also leaves out card and business app payments (the processor reports them), keeps rent, royalties, law firms and backup withholding in view, and gives the 2027 due dates.

## What changed in 0.3.5 (28 Dec 2026)

- This version carries no change to Missing Links itself. It exists so that the updated Cash Runway and Patent Filing reach people who already installed them.

## What changed in 0.3.4 (28 Dec 2026)

- Setup now opens with what Missing Links is for and one made-up sample board, so you see what a card looks like before you tap anything. Showing it keeps nothing, and it is left out if you already keep a Missing Links record.
- When you name QuickBooks, the onboarding now says first that the older QuickBooks connector is due to stop working in January 2027. Until then, whether to connect it stays your choice.

## What changed in 0.3.3 (25 Dec 2026)

- The IndieStack helper is taken out. It never started, so the onboarding told people that a part was missing. If your Claude still lists a connector of that name, "check my setup" says so.
- The onboarding calls the installation incomplete only for a part this plugin does carry, and says once, in plain words, that the Unused Skills Report is not here yet.
- When the usual part for a gap is not in the plugin yet, `fix-a-gap` says so in plain words and names what it uses instead.
- The directory edition, the one made for Claude's plugin directory, now names its terms, documentation, support page and keywords in its manifest. Its README also says how to use it, what to try when something goes wrong, and that a card is not financial, legal, tax or medical advice.

## What changed in 0.3.2 (24 Dec 2026)

- What the Missing Links plugin does is unchanged: its skills, commands and connectors are the same as in 0.3.1.
- The version rises because the marketplace is released as one. This release carries fixes in two of its other plugins, founder-cash-runway (0.1.7) and founder-life-arc (0.1.8), and a corrected product link in those two and in founder-patent-filing (0.2.7). Each plugin's own README says what changed in it.
- One of this plugin's own tests compared the manifest with a fixed, older version number. It now compares it with the version in the plugin's own record.

## What changed in 0.3.1 (23 Dec 2026)

- The Missing Links plugin you install here is unchanged: its skills, commands and connectors are the same as in 0.3.0.
- The directory edition, the one made for Claude's plugin directory, is now a short chat-only edition. It reads only what you type or paste, keeps nothing and connects to nothing.
- The marketplace now also lists five more plugins besides Missing Links: founder-cash-runway, founder-life-arc, founder-evidence-docket, founder-patent-filing and plugin-creator.

## What changed in 0.3.0 (20 Dec 2026)

- One plugin: Missing Links now carries the onboarding for your business that was a plugin of its own. The onboarding, fix-a-gap, the Atlas seed with its brand and lattice pages, Anthropic's Small Business skills and the other bundled parts, with their notices and licences, are inside Missing Links. Their skills are called with this plugin's prefix, `missing-links:`, and the onboarding's command is `/onboarding`.
- The plugin carries the onboarding's connector entries: the business tools Small Business connects. None is required; each is connected only when you name that tool. IndieStack, a helper that ran on your computer, came with that version and has since been taken out.
- The directory edition, the one made for Claude's plugin directory, does not carry the onboarding: with its bundled skills it is larger than the directory takes.
- The onboarding's bundled Small Business skills are the ones that serve a founder or a family office. Its twenty skills for leads, outreach, ads, reviews, support tickets, hiring, payroll and stock are not carried, and the bundled files that named them no longer offer them; the notices list each change. The onboarding's connector entries all stay, and none is required.

## What changed in 0.2.15 (19 Dec 2026)

- The directory edition, the one made for Claude's plugin directory, now says throughout that a record is kept only in your own storage: its README, its setup and its declared setup no longer offer the hosted Missing Links service, which is in the marketplace edition.
- Feedback has one rule in both editions, in `report.md`: after the word check, and only on your yes to the exact words, the route and, for email, the subject, a report goes to Missing Links support by the first route that applies; a yes for one route never sends by another; an email link only opens a draft in your mail app and you press Send yourself. The hosted connector's own report sending was switched off on the server at that release and came back on 25 December 2026; since 0.3.11 no report goes that way, only by the email routes in `report.md`.
- The worked examples in the directory edition ask a question before each file or row they write, and wait for its yes.

## What changed in 0.2.14 (18 Dec 2026)

- The directory edition, the one made for Claude's plugin directory, no longer carries the Missing Links connector; the marketplace edition still does.
- New in this version: the main skill carries the answer-name step. Before your answer to a receipt is written, it gives the answer a name that sorts after the answers already saved for that receipt and is not one of their names. Two chats answering at the same moment are not put in order.

## What changed in 0.2.13 (17 Dec 2026)

- The pages kit's send check reads a trigger id written in double quotes as well as single quotes, so a page cannot slip a wrong thread past it that way.
- The start pack says a page in classic mode needs no `fire_trigger` call and no `mcp` capability, as the send rules already did.
- The start pack and the decision card say where a card's sealed guess is kept: in the place you chose for your record (your own storage, Drive, or the Missing Links service), and in the chat or the page's own record only when you keep no saved record.
- The main skill carries three worked examples, with invented people and decisions, each asking for your yes before anything is kept.
- New in this version: the main skill carries a report check. It reads a report's words, and your words for a "Still broken" answer, before they are written anywhere, and refuses three kinds: at least six words in a row copied from your record or notes; at least two capitalised words in a row, unless every one of them is a word of your own name or a common word, and any email address (this is how it looks for other people's names, so it does not catch a single first name or a name written without capitals: read the words yourself before you say yes); and passwords or keys (a password, secret, token or key name with a value, or a run shaped like a key). A refusal shows only the kind that matched and its line number, never the words themselves, and asks for the words again in general terms; nothing is written. No step in this version calls the check yet.
- The release's own listing tests are stricter, and a checkout without the full history now skips the history test it cannot run instead of failing it.

## What changed in 0.2.12 (16 Dec 2026)

- Carries the public privacy fixes; the release check runs the 37 listing tests.
- The directory edition's start pack, send rules and exemplars name only kit files it ships; the page template carries no dated record; the kit's check.js refuses the wrong-thread trigger id by its hash.

## What changed in 0.2.11 (16 Dec 2026)

- Answers from Exa that arrive with each probability rounded to four decimals (a total such as 1.0001) are accepted again, so their evidence counts in the sealed guess instead of dropping out.

## What changed in 0.2.10 (16 Dec 2026)

- Upgrading from 0.2.8: the morning check offers to stop sharing the old reports folder (your files in it stay yours) and to replace the old wording of the morning check and radar.
- Reports never include anything from your record, even paraphrased.
- The bisociation skill checks each idea against evidence you approve; it runs nothing on live systems by itself.

## What changed in 0.2.9 (15 Dec 2026)

- Setup starts in chat: your hosted space, your own storage and Atlas on your computer are told apart, and no Microsoft account is needed.
- You review the exact Exa question and any helper action before it runs. Unattended radar only previews, and the morning check only reads.
- Feedback stays in chat for you to review before anything is sent.

## What changed in 0.2.8 (15 Dec 2026)

- Helpers: the plugin carries Notion, Asana and HubSpot as optional connectors, and names Claude's own Gmail, Google Calendar, Google Drive and Microsoft 365. When an open missing link needs one, the gap skill offers it once and connects it only on your yes.

## What changed in 0.2.7 (15 Dec 2026)

- The skills call the Missing Links connector's own tools: `ml_index`, `ml_search` and `ml_fetch`. The Atlas app's connector keeps `atlas_index` and `atlas_search`.
- The Missing Links connector at `https://mcp.missinglinks.ai/mcp` is open to anyone. Each person signs in with their own account and gets their own empty, private space.
- The directory edition carries the Missing Links connector. Exa is added there from Claude's connector directory.

## What changed in 0.2.6 (13 Dec 2026)

- Nothing changes in this edition's skills, pages or setup.
- The repository is public. A second edition, `directory/missing-links`, is built from this one for Claude's plugin directory. It has the same skills, command and connectors, without the session hook, the page kit's build code and the tests, which the directory accepts only from verified publishers.

## What changed in 0.2.5 (12 Dec 2026)

- Missing Links is free. The seven-day link and the monthly price are gone from the method, the onboarding and the start-here text. Everything else the link said is unchanged: while the page is open, new releases reach you, the morning check keeps your setup in step, and incident reports are read.
- The start-of-session line no longer tells Claude what to do. Claude picks each skill by the skill's own description.
- Claude no longer guesses your preferences from its memory of other chats. It asks, or offers a guess from what you said in the chat you are in.
- The scripts that recorded a voice for storyboard pages are no longer part of the plugin. Pages still read aloud with the speaker in the top bar wherever the viewer has a live voice.
- Every skill says when it is used, and three short skills now carry their steps and guardrails in full.
- This README gains example prompts, support, troubleshooting, and the list of hosts the plugin reaches.

## What changed in 0.2.4 (11 Dec 2026)

- Nothing you use changes. This is the first version released by itself after the founder test, to show that new versions reach you without anyone pressing a button.

## What changed in 0.2.3 (11 Dec 2026)

- A stable release line: you get a new version only when one is released (see "Use it").
- Your words for the system, in one place (`references/words.md`), and what each one does.
- Keeping your setup in step can now also remove what a new version drops (`retired` in the declared state), on your yes.
- The page kit is cleaner: old copies of its parts are gone, and its notes no longer name the author or his own setup.
- Each service the plugin uses (Atlas, the Missing Links connector, Exa, your storage) is declared once: what it gives, how to tell it is connected, and what happens when it is not.
- The plugin's licence is now FSL-1.1-ALv2: source-available, and each version becomes Apache 2.0 two years after release (LICENSE).
- Every change to the plugin is checked before release: the plugin validates, every file's fingerprint matches, and the probability tests pass.

## What changed in 0.2.2 (10 Dec 2026)

- Plain wording in place of internal decision labels in the onboarding notes and the page kit. Nothing else changes.

## What changed in 0.2.1 (10 Dec 2026)

- Your onboarding taps now become a brand intelligence folder in your Missing Links folder. Ingestion reads it first, and every card is checked against it.

## What changed in 0.2.0 (10 Dec 2026)

- Adds the Missing Links connector, five more skills (including the radar) and the acceptance tests.
- Adds the page kit and the design system (missing-links-pages), and the declared state with its reconcile skill (missing-links-reconcile).
- Spells out the start-here onboarding as steps, and runs the radar once before the first missing link.
- Declares three schedules for you to confirm.
- Adds Atlas on your computer as a required part, with its setup steps and a check.
- The start-of-chat steps read your Missing Links Library first when the connector is connected.

## What changed in 0.1.1 (10 Dec 2026)

- `/setup` now runs the missing-links skill's own setup. In 0.1.0 it named a skill that wasn't in the plugin.
- The skill names the Exa tool it calls (`web_search_advanced_exa` with typed questions) and keeps a `score` answer out of the sealed guess.
- `scripts/bayes.py` is the hardened version: it passes all 39 acceptance tests and refuses bad input instead of turning it into a number.
- The guess of your pick and the guess of whether the decision held are sealed and scored apart.
- A session-start hook (Cowork and Claude Code only) reminds Claude to read your Missing Links first.
- The build cache folder is no longer in the zip.

Release: plugin 0.3.20, carrying boot pack r5 (9 Dec 2026) with the 12 Dec change to section 14 (free). Public, source-available under FSL-1.1-ALv2.

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
