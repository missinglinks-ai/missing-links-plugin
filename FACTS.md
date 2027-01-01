# Missing Links: facts for the website and the directory listing

This page is the source of truth for what the Missing Links plugin and connector do with people's data. The privacy, terms and docs pages at missinglinks.ai should say the same thing. Updated 25 December 2026.

## What it is

- **Plugins:** this repository lists six plugins in `.claude-plugin/marketplace.json`: `missing-links`, `founder-cash-runway`, `founder-life-arc`, `founder-evidence-docket`, `founder-patent-filing` and `plugin-creator`, each at `plugins/<name>`. The rest of this page describes the Missing Links plugin and its connector. The edition submitted to Claude's plugin directory is `directory/missing-links`. It holds two Markdown skills and no connector. It keeps nothing and sends nothing.
- **Connector:** a remote MCP server at `https://mcp.missinglinks.ai/mcp`. The plugin bundles it. It can also be added on its own as a connector.
- **Optional helpers**: Notion (`https://mcp.notion.com/mcp`), Asana (`https://mcp.asana.com/v2/mcp`) and HubSpot (`https://mcp.hubspot.com/anthropic`), plus Claude's built-in Gmail and Google Calendar and Exa from Claude's connector directory. The gap skill offers a helper only when a missing link needs one, and connects it only after the person says yes. Claude talks to each helper directly under that company's own terms. Connecting a helper does not automatically copy results into the hosted space. Review each outside request and hosted save. Microsoft sign-in and OneDrive are optional.

## Sign-in

- WorkOS AuthKit (OAuth 2.1 with PKCE, dynamic client registration and client ID metadata documents). People sign in with Google, Microsoft, an email code or an email and password.
- Anyone can sign in. There is no allow-list.
- The unsigned 401 challenge points to `/.well-known/oauth-protected-resource/mcp`. The root metadata path also works.
- WorkOS handles email at sign-in. The connector uses the signed token’s issuer and subject to identify the space.

## What the server stores

- The server identifies spaces with a keyed fingerprint of issuer and user ID. It needs no email or name for that lookup. Text saved by a person can contain personal data.
- When Claude calls the connector, the server receives the information in that request. Disconnecting the connector leaves saved items in place.
- The hosted space holds saved pages, boards, decisions, outcomes, taps and words. This is separate from optional user-selected storage and the local Atlas Library.
- The application uses IP addresses in memory for rate limits. Verify platform diagnostics separately before making a broader promise.
- Application logs exclude arguments, messages, tokens and email. The target is tool, timing and outcome only with 30-day retention. Verify deployed fields and retention before publication.
- `space_delete` removes the contents of the hosted space, or contact support@missinglinks.ai. Separate usage counters and operational logs expire independently. Copies saved elsewhere stay there.

## Where it runs

- Microsoft Azure Container Apps, region Southeast Asia (Singapore). Storage is Azure Files, and secrets are in Azure Key Vault.
- DNS is at Cloudflare, DNS only: Cloudflare does not proxy or see connector traffic.
- The website is hosted by OpenAI's ChatGPT Sites. Support email is handled by Fastmail.

## Tools to verify before submission

| Tool | What it does | Kind |
|---|---|---|
| ml_index | Lists what is in the person's space | read |
| ml_search | Searches their saved items | read |
| ml_fetch | Opens one saved item | read |
| ml_save | Saves or replaces a page or board. Only pages have revisions. | write |
| ml_delete | Deletes a page or board | destructive |
| show_board | Draws their board in the chat | read |
| show_cards | Draws decision cards in the chat | read |
| taps_record | Records a card tap (only the cards call it) | write |
| my_words | Reads back their own recorded words | read |
| calls_record | Records a decision with a date to check it | write |
| calls_due | Lists decisions due for a check | read |
| calls_outcome | Records how a decision turned out | write |
| my_space | Shows their space and its size | read |
| space_delete | Deletes their whole space | destructive |

## Who, where, law

- Contact for help and privacy: support@missinglinks.ai.
- Terms: governed by the laws of Singapore. For people aged 18 and over.
- Operator line (bottom of privacy and terms only): "Missing Links is operated by Spark Fund Family Office Pte. Ltd., Singapore."
- Plugin licence: FSL-1.1-ALv2, for all six plugins.

## Anthropic's rules to check the pages against

- Connector submission: https://claude.com/docs/connectors/building/submission
- Connector review criteria: https://claude.com/docs/connectors/building/review-criteria
- Connector authentication: https://claude.com/docs/connectors/building/authentication
- Plugin submission: https://claude.com/docs/plugins/submit
- Plugin pre-submission checklist: https://claude.com/docs/plugins/pre-submission-checklist
