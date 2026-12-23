# Missing Links marketplace

Public, source-available under FSL-1.1-ALv2 (see the `LICENSE` in each plugin folder). Six plugins, listed below. Each plugin's README says what is inside, what is left out, and how setup works.

## Where your data goes

You can use Missing Links in Claude without connecting our service. To keep a record, you can choose your own storage, such as Google Drive or OneDrive, or use the optional Missing Links service hosted on Microsoft Azure in Singapore. When Claude calls our service, we receive the information included in that request. We store the items you choose to save, such as notes, decisions and card responses. Disconnecting the service leaves saved items in place. See our [privacy policy](https://missinglinks.ai/privacy) for details and deletion options.

## Install

Add it in the Claude app: Customize > Plugins > Add marketplace, and give `missinglinks-ai/missing-links-plugin`. Then install **missing-links** and say "set up Missing Links", or install any plugin from the table below.

In Claude Code: `/plugin marketplace add missinglinks-ai/missing-links-plugin`, then `/plugin install <plugin>@missing-links`, for example `/plugin install missing-links@missing-links`.

## Plugins

| Plugin | What it does | Install in Claude Code |
|---|---|---|
| `missing-links` | The Missing Links method, its connectors, onboarding, page kit, design system, radar and a reconcile skill that keeps your setup in step. | `/plugin install missing-links@missing-links` |
| `founder-cash-runway` | Answer three cash questions for a founder or a household: the position now, the runway and scenarios, and burn against plan. | `/plugin install founder-cash-runway@missing-links` |
| `founder-life-arc` | Draw your net worth as one graded curve across your whole life, your company's arc beside it, and the way forward to a goal you name. | `/plugin install founder-life-arc@missing-links` |
| `founder-evidence-docket` | Untangle someone's affairs from voice notes, chat exports and photos of papers into one dated docket for a lawyer or a relative. | `/plugin install founder-evidence-docket@missing-links` |
| `founder-patent-filing` | Draft and prepare your own patent application for the UK IPO or IPOS Singapore. Claude stops at the office's final summary page; you sign in, submit and pay. | `/plugin install founder-patent-filing@missing-links` |
| `plugin-creator` | Turn a job you did with Claude into an installable marketplace plugin, and judge whether it is worth keeping. | `/plugin install plugin-creator@missing-links` |

## Folders

| Folder | What it is |
|---|---|
| `plugins/<name>` | One folder for each plugin in the table above: `missing-links`, `founder-cash-runway`, `founder-life-arc`, `founder-evidence-docket`, `founder-patent-filing` and `plugin-creator`. |
| `directory/missing-links` | The edition submitted to Claude's plugin directory: no hooks and no code files. `tools/build-directory.py` generates it from `plugins/missing-links`, so never edit it by hand. |

Development happens in a separate repository. Each release is published here as one commit.
