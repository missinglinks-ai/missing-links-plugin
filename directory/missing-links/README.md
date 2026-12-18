# Missing Links

> **Directory edition.** The same skills and command as the marketplace edition, without the Missing Links connector (it is in the marketplace edition and not in this one), without Exa (add Exa's own connector from Claude's connector directory) and without three things the Claude directory accepts only from verified publishers: the one-line session hook, the page kit's build code (Node) and the Python tests. Pages are built from the design system and the card rules carried here. For the build checks, add the marketplace `missinglinks-ai/missing-links-plugin` (https://github.com/missinglinks-ai/missing-links-plugin).

Missing Links finds the missing links in your goals and fills them. It searches what you share, in chat or in the notes you choose, for what is blocking each goal, names the one bottleneck (the missing link), and shows the fix as a decision card with real options and the odds in plain words. You tap to choose, and it checks later whether your call held.

You can use Missing Links in Claude without connecting our service. To keep a record, you can choose your own storage, such as Google Drive or OneDrive, or use the optional Missing Links service hosted on Microsoft Azure in Singapore. When Claude calls our service, we receive the information included in that request. We store the items you choose to save, such as notes, decisions and card responses. Disconnecting the service leaves saved items in place. See our [privacy policy](https://missinglinks.ai/privacy) for details and deletion options.

## How to use it

Install it one of two ways. Both give you the released plugin: a new version reaches you only after it has passed a test run as a new founder.

- **Claude app (claude.ai, desktop, Cowork):** Customize > Plugins > Add > Add marketplace, enter `missinglinks-ai/missing-links-plugin`, connect GitHub if it asks, then add **Missing Links**. Or, if you were sent a zip: Customize > Plugins > Add > Upload plugin, and choose the zip.
- **Claude Code:** `/plugin marketplace add missinglinks-ai/missing-links-plugin`, then `/plugin install missing-links@missing-links`. Without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` first.

Then:

1. Tell Claude what you want, what you tried and where progress stopped. You can start in chat without connecting anything.
2. For a saved record, ask to set up Missing Links. Choose your sources and approve each change. Microsoft 365 is optional for OneDrive users.

The words you can use with it are in `skills/missing-links/references/words.md`, for example "find the missing links", "show me the decision card" and "run radar".

After that, just bring any decision, choice or stuck goal to Claude. The method is always on hand, because this plugin carries it.

## Example prompts

- "Set up Missing Links. My notes are in OneDrive."
- "Find the missing links in my plan to hire a first salesperson."
- "Show me the decision card for choosing between the two suppliers, with the odds in plain words."
- "Run radar."
- "Is my Missing Links up to date?"

## What it costs

Nothing. Missing Links is free for good, and nothing of yours is locked. The Atlas desktop app described further down is a separate product with its own licence.

## What's included: connectors, skills, commands

- **Connectors** (the helpers on this plugin's Connectors tab, each person signs in with their own account; Exa from Claude's directory):
  - **Missing Links**: in the marketplace edition, not in this one. The method works from your record without it.
  - **Exa** (optional): typed probabilities from web evidence, used as one source among others. This edition does not carry it: add Exa's own connector from Claude's connector directory.
  - **Helpers** (optional, each with its own sign-in): **Notion** for notes and plans, **Asana** to turn a decided call into a dated task, **HubSpot** for the people and deals behind a decision. Claude's own Gmail, Google Calendar, Google Drive and Microsoft 365 connectors help too; they are in Claude's settings, not in this plugin. Claude offers a helper only when an open missing link needs it, and connects nothing without your yes.
- **Skills**:
  - **missing-links**: the method, the record format and the cards (boot pack r5), the setup in as few taps as possible, reports drafted in chat for you to send yourself, and plain-word odds.
  - **kdd-bisociation**: finds links between two areas nobody has connected, and tests each one.
  - **atlas-gap-discovery**: when the gap is a capability, looks for an existing template before anything is built.
  - **atlas-decision-storybook**: walks a big choice through, then carries out and keeps what you approved.
  - **atlas-context-discovery**: when one fact is missing, finds it just in time, with your consent.
  - **atlas-radar**: the radar. It looks for what would close each open missing link, checks approved searches with Exa when supported, and shows at most three a day.
  - **missing-links-pages**: builds your pages (the board, decision cards) in your own Claude, from the page kit and the Missing Links design system carried here.
  - **missing-links-reconcile**: keeps your setup in step with this plugin. It compares what this version declares with your setup, shows each difference, and fixes it on your yes.
- **Onboarding**: the start-here journey, spelled out as tap cards in chat (`skills/missing-links/references/onboarding.md`): ten taps about how you like things, where your notes live, what you want, and your radar topics. Skip any round.
- **Schedules, declared**: a morning check (daily, including whether your setup has drifted from this version; new versions arrive through the plugin's own update sync), the radar (daily) and a look-back (weekly). A plugin can't create scheduled tasks itself, so your Claude offers each one word for word and you press Schedule.
- **Commands**: `/setup` runs the setup.
- **Hooks**: none in this edition. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.
- **Checks**: `skills/missing-links-reconcile/references/declared.json` is this version's declared state: each ability with its test, the connectors, skills, schedules, pages, and the fingerprint of every file. The 39 acceptance tests on the probability code (`references/bayes.md`) and the 51 listing tests run in the marketplace edition.

**Atlas on your computer.** You can optionally use your own Atlas Library. If requested, setup walks you through it (`skills/missing-links/references/atlas-setup.md`): install the Atlas desktop app, enter its licence, press Connect so Atlas adds its own connector to Claude, then Claude places the method's skills and fills your Library in waves, after your yes. This needs the Claude desktop app, Claude Code or Cowork on that computer. The connector entry itself isn't in this plugin, because Atlas writes it for your computer when you press Connect; the plugin checks that it is there and stops the jobs that need it if it isn't.

**Your Library is yours.** Atlas is designed to turn your documents into a linked, sourced wiki in a folder you own: your material, linked Markdown pages, evidence records for the statements on those pages, your AI instructions and a history of the changes Atlas made. The aim is that you can take it to any AI tool that can read the files in a folder. That has not been tested end to end yet (`skills/missing-links/references/atlas-library.md`).

Not inside:
- Published pages. A page lives in the account that made it, so your Claude builds yours from the kit.
- Anything of the author's own: his record, notes, decisions, principles library, pages and example cards.

## Privacy and your data

- Your record lives, if you want one, in a folder named "Missing Links" in your own storage (for example OneDrive). Your Claude writes it after your yes.
- Reports and requests stay as drafts in chat. You review each one and decide whether to deliver it.
- This edition does not carry the Missing Links connector, so it reaches no hosted Missing Links space. In the marketplace edition, the hosted connector uses WorkOS sign-in and stores pages, boards, decisions, outcomes, taps and words you choose to save on Microsoft Azure in Singapore. It reads and searches your private space. This is separate from your local Atlas Library and optional record folder.
- Exa receives only searches you review and approve individually, including any options and questions. Without the required tools you can work from evidence you supply.
- With your approval Claude can run the bundled Python probability calculation offline in an isolated code tool. Without it you get a text comparison. The directory edition includes the Python source in Markdown.
- If you connect a helper (Notion, Asana, HubSpot), Claude reads or writes there only for the step you said yes to, under that service's own terms.
- Nothing is sent, shared, bought or connected without your yes for that one thing.
- The plugin does not read Claude's memory or your other chats. It works from what you say in the chat you are in and from the files you point it to.
- The plugin's own files carry no tracking code. Setup counts your taps only to tell you the number.
- Hosts the plugin reaches, and nothing else: `mcp.exa.ai` (only if you add Exa's own connector from Claude's directory), `mcp.notion.com`, `mcp.asana.com` and `mcp.hubspot.com` (the helpers, each only if you connect it), and `fonts.googleapis.com` with `fonts.gstatic.com` (pages built from the kit ask Google Fonts for two typefaces when they open in a browser: the first host sends the list, the second the font files; without them the page uses your device's own). `github.com` is also named here: the plugin's manifest links its source repository there, and the marketplace you add to install it is hosted there, so Claude fetches the plugin from it when you install or update; the plugin's own files make no request to it. `missinglinks.ai` is named for the same reason: the manifest gives it as the product's website, and the plugin's own files make no request to it. Three things are not on that list, and why: your own Atlas connector is local, written on your computer by the Atlas app when you press Connect, and is not carried in this plugin; your storage (OneDrive or Google Drive) is reached through Claude's own connector that you connect, and the plugin carries no storage address; and the template catalogue that the gap-discovery skill names (`artifacts.market`) has no approved release, so the plugin does not reach it and the skill reads only a catalogue snapshot you supply.
- The [privacy policy](https://missinglinks.ai/privacy) covers the hosted service. This section covers what the plugin does on your side.

## Support

- Ask for a draft in chat. Review it before deciding whether to send it to Missing Links support (missinglinks.ai/support).

## Troubleshooting

- **"Set up Missing Links" does nothing.** Check that the plugin is added and switched on (Customize > Plugins), then start a new chat.
- **No Missing Links connector.** This edition does not carry it; it is in the marketplace edition. The method works from your record without it.
- **A page looks plain.** The two typefaces come from Google Fonts. Where they cannot load, the page uses your device's own and everything else works.
- **A scheduled check did not run.** A plugin cannot create a schedule by itself. Say "check my setup" and Claude offers each schedule again for you to press Schedule.
- **Your setup seems out of step with a new version.** Say "is my Missing Links up to date".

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
- The directory edition's start pack, send rules and exemplars name only kit files it ships; the page template carries no dated record; the kit's check refuses the wrong-thread trigger id by its hash.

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
- `references/bayes.md` holds the hardened version, as code to save as `bayes.py`: it passes all 39 acceptance tests and refuses bad input instead of turning it into a number.
- The guess of your pick and the guess of whether the decision held are sealed and scored apart.
- A session-start hook (Cowork and Claude Code only) reminds Claude to read your Missing Links first.
- The build cache folder is no longer in the zip.

Release: plugin 0.2.14, carrying boot pack r5 (9 Dec 2026) with the 12 Dec change to section 14 (free). Public, source-available under FSL-1.1-ALv2.
