# Missing Links marketplace

Public, source-available under FSL-1.1-ALv2 (see `plugins/missing-links/LICENSE`). One plugin, `missing-links`. Its README says what is inside, what is left out, and how setup works.

## Where your data goes

You can use Missing Links in Claude without connecting our service. To keep a record, you can choose your own storage, such as Google Drive or OneDrive, or use the optional Missing Links service hosted on Microsoft Azure in Singapore. When Claude calls our service, we receive the information included in that request. We store the items you choose to save, such as notes, decisions and card responses. Disconnecting the service leaves saved items in place. See our [privacy policy](https://missinglinks.ai/privacy) for details and deletion options.

## Install

Add it in the Claude app: Customize > Plugins > Add marketplace, and give `missinglinks-ai/missing-links-plugin`. Then install **missing-links** and say "set up Missing Links".

In Claude Code: `/plugin marketplace add missinglinks-ai/missing-links-plugin`, then `/plugin install missing-links@missing-links`.

## Folders

| Folder | What it is |
|---|---|
| `plugins/missing-links` | The plugin this marketplace installs. |
| `directory/missing-links` | The edition submitted to Claude's plugin directory: no hooks and no code files. `tools/build-directory.py` generates it from `plugins/missing-links`, so never edit it by hand. |

Development happens in a separate repository. Each release is published here as one commit.
