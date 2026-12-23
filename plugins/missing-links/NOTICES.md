# Notices

This plugin bundles work by others, each at a pinned commit, under its own licence. `tests/bundled.json` holds, for every bundled file, its path in the source and the sha256 of the upstream file; `tests/test_one_onboarding.py` checks them. Our own files (the `one-onboarding` and `fix-a-gap` skills, the onboarding command, `.mcp.json`, this file, the README and the tests) are under the licence in `LICENSE` (FSL-1.1-ALv2). Bundled files keep their own licences.

| Part | Source repository | Commit | Path in source | Licence | In this folder |
|---|---|---|---|---|---|
| Small Business, the plugin less twenty skills | anthropics/knowledge-work-plugins | cda82fc853026cda5cfac488ea6d931cf5c89859 | `small-business/` (version 1.35.4) | Apache-2.0 | `skills/` (its skills, less the twenty left out), `shared/`, and `small-business/` (its README, plugin manifest, connector manifest and licence text in `LICENSE`) |
| Claude Code Setup | anthropics/claude-plugins-official | c9308d8f85c0dd11919e9c9620743e5246980241 | `plugins/claude-code-setup/skills/claude-automation-recommender/` and its references | Apache-2.0 | `skills/claude-automation-recommender/`, licence text in its `LICENSE.txt` (the plugin's `LICENSE`) |
| Claude Skills Analyzer (web skill) | hirefrank/hirefrank-marketplace | 6d953466b108b0293443396b56fbea28d7dcfe86 | `plugins/claude-skills-analyzer/skills/workflow-pattern-analyzer-web/` | MIT, (c) 2025 Frank Harris | `skills/workflow-pattern-analyzer-web/`, licence text in its `LICENSE.txt` (the repository's `LICENSE`) |
| Find Skills | vercel-labs/skills | 97dc068369c333513f644050f39315cb745d73d4 | `skills/find-skills/SKILL.md` | MIT, (c) 2026 Vercel | `skills/find-skills/`, licence text in its `LICENSE.txt` (the repository's `LICENSE`) |
| Unused Skills Report | tsetse012/unused-skills-report | 9e841ee24678bfef577ae02417ba0f34ea7b4cb8 | root `SKILL.md` and its script | MIT, (c) 2026 subin | Not yet: pending (see below) |
| IndieStack | Pattyboi101/indiestack | 11f8939 | connector entry only | MIT (software) | One entry in `.mcp.json` |

## Changed files

The Claude Skills Analyzer and Find Skills files are unchanged. So are most Small Business and Claude Code Setup files. Changes were made in these five cases only:

- **Small Business.** This repository's merge gate refuses any change that contains the names of two payment services. Lines in Small Business that name them are therefore removed, or edited by deleting the names (and, where a sentence or a line around them needed it, the words that went with them) so that rules and peer services on the same line survive. The connector manifest loses the two connector entries. One reference file whose name holds one of the names is left out. Nothing else is changed for that reason.
- **Claude Code Setup.** Lines naming one of those payment services are removed or edited the same way. The web-search MCP section in `references/mcp-servers.md` is removed, because this plugin carries no such server.
- **Small Business, for the seed's brand page.** In `skills/brand-style/SKILL.md` and `shared/voice-profile.md`, one line each is edited by adding, at its end, where to read the brand page a Missing Links seed may hold (`skills/one-onboarding/references/seed-brand.md`), and in `shared/voice-profile.md` that the page stands in, field by field, only for a line the profile lacks. In `skills/brand-style/SKILL.md`, two more lines are edited so that a first run looks for that page before capture and captures only the fields it lacks. The rest of both files is unchanged.
- **Small Business, for a founder and a family office.** Twenty of its skills are not bundled: they serve neither a founder nor a family office. `tests/bundled.json` lists each of their files under `omitted`. In the files that stay, a line that routed to one of them, offered it or listed it is removed, or edited by deleting the name and the words that went with it; a line that counted or numbered the entries around them is edited to the new count or number. The files, and what changed in each:
  - `skills/smb-router/SKILL.md`: the routing rows, bucket entries, command pair and hiring note that named them are removed; the quick start and the "Can I make payroll?" row route to `cash-flow-snapshot`, whose own description takes "will I make payroll"; the command, pair and bucket counts follow; the customers table and bucket, left with no entry, are removed.
  - `skills/smb-router/reference/connector-map.md`: their rows in the skill and command tables are removed; the command heading and its note give five command folders.
  - `skills/smb-onboard/SKILL.md`: the stack examples, the growth quick-win and the cadence offer no longer name them.
  - `skills/smb-onboard/reference/onboard-checklist.md`: the headache rows, the enrichment note, the recipe rungs and the readiness note that named them are removed; the remaining rungs are renumbered.
  - `skills/business-pulse/SKILL.md`, `skills/canva-creator/SKILL.md`, `skills/cash-flow-snapshot/SKILL.md`, `skills/close-month/SKILL.md`, `skills/content-strategy/SKILL.md`, `skills/inbox-manager/SKILL.md`, `skills/invoice-chase/SKILL.md`, `skills/monday-brief/SKILL.md`, `skills/proposal-builder/SKILL.md` and `skills/social-content-engine/SKILL.md`: a next-step offer that named one of them is removed, or points to a bundled skill the router already routes that phrase to.
  - `skills/inbox-manager/reference/handoffs.md`, `reference/digest_format.md` and `reference/triage_rules.md`: the inquiry handoff and its lines in the worked example are removed, so an inquiry stays in the inbox and is triaged like any other mail; the handoff counts follow.
  - `skills/month-end-prep/SKILL.md` and `reference/v2_sources.md`: the sentence that sent payroll detail on to a payroll skill no longer names it.
  - `shared/chain-seams.md`, `shared/crm-of-record.md`, `shared/currency-and-locale.md`, `shared/document-format.md`, `shared/personal-data.md`, `shared/quickbooks-report-traps.md`, `shared/tenant-scope.md`, `shared/untrusted-content.md` and `shared/voice-profile.md`: the skills a rule governs, or that read the file, are listed without them, and an example sentence that named one is removed; each rule itself is unchanged.
  - `small-business/README.md`: its skill list names only the bundled skills, and its counts are theirs.
- **Small Business examples, labelled fictional.** In `skills/cash-flow-snapshot/reference/examples/worked-example.md` and `skills/tax-season-organizer/reference/examples/year-end-1099.md`, two copies already changed above, the title line ends "(fictional example)". The bundled examples that keep their upstream bytes are not edited.

Every changed file carries a "Changed by Missing Links" marker near its top that lists the upstream line numbers removed or edited. `tests/bundled.json` records, for each changed file, the upstream sha256, the sha256 of the changed copy and the same line numbers. It also records, under `omitted`, the sha256 of each file left out: the one whose name holds a payment service's name, and each file of the twenty skills left out, with its upstream path. A diff of the upstream file at the pinned commit against the bundled copy shows only the marker and the listed lines.

Small Business's skills and connectors carry this plugin's prefix, `missing-links:`, where its text says `small-business:`.

## Pending parts

**Unused Skills Report** is not in this folder yet: no byte-identical copy of the pinned commit could be made and checked when this folder was built. When it arrives, each file and its sha256 go into `tests/bundled.json`. Until then the onboarding says the installation is incomplete and skips that lens.

The parts below are routes the `fix-a-gap` skill names. They are not bundled: none of them is in this folder, and no copy from a package registry or a repackaging stands in for one. They are recorded as pending because the build host cannot reach github.com. Any of them may be vendored later, byte-for-byte from its pinned commit, only where its licence allows redistribution; that change adds its files and their sha256 to `tests/bundled.json`. Until then `fix-a-gap` says the part is pending and takes a bundled fallback. A commit shown short was not checked against the repository. Paths and licences are recorded as declared for this plugin, not read from the source, so each of these rows in `tests/bundled.json` carries `"licence_verified": false`.

| Part | Source repository | Commit | Path in source | Licence |
|---|---|---|---|---|
| MCP Server Dev | anthropics/claude-plugins-official | c9308d8f85c0dd11919e9c9620743e5246980241 | `plugins/mcp-server-dev/` | Apache-2.0 |
| Skill Creator | anthropics/claude-plugins-official | c9308d8f85c0dd11919e9c9620743e5246980241 | `plugins/skill-creator/` | Apache-2.0 |
| Hookify | anthropics/claude-plugins-official | c9308d8f85c0dd11919e9c9620743e5246980241 | `plugins/hookify/` | Apache-2.0 |
| mcp-builder | anthropics/skills | c82f95bc9d46 | `skills/mcp-builder/` | Apache-2.0 |
| legal/ | anthropics/knowledge-work-plugins | cda82fc853026cda5cfac488ea6d931cf5c89859 | `legal/` | Apache-2.0 |
| finance/ | anthropics/knowledge-work-plugins | cda82fc853026cda5cfac488ea6d931cf5c89859 | `finance/` | Apache-2.0 |
| operations/ | anthropics/knowledge-work-plugins | cda82fc853026cda5cfac488ea6d931cf5c89859 | `operations/` | Apache-2.0 |
| productivity/ | anthropics/knowledge-work-plugins | cda82fc853026cda5cfac488ea6d931cf5c89859 | `productivity/` | Apache-2.0 |
| test-driven-development | obra/superpowers | 522986dabe61 | `skills/test-driven-development/` | MIT, (c) 2025 Jesse Vincent |
| verification-before-completion | obra/superpowers | 522986dabe61 | `skills/verification-before-completion/` | MIT, (c) 2025 Jesse Vincent |
| Chart Contract | tmusser/chart-contract | faaaa9f | `LICENSE` | not known until its LICENSE, the pending file, is read |

## Not bundled

The three document skills from anthropics/skills are named by `fix-a-gap` but are not bundled and not pending: this plugin bundles only parts under Apache-2.0 or MIT, as read at the pinned commit, and the licence of these three was not read in this repository (`"licence_verified": false`). `fix-a-gap` gives a hand-off line instead: the person can install them themselves from Anthropic. A commit shown short was not checked against the repository.

| Part | Source repository | Commit | Path in source | Licence |
|---|---|---|---|---|
| xlsx | anthropics/skills | c82f95bc9d46 | `skills/xlsx/` | not read in this repository |
| docx | anthropics/skills | c82f95bc9d46 | `skills/docx/` | not read in this repository |
| pdf | anthropics/skills | c82f95bc9d46 | `skills/pdf/` | not read in this repository |

## IndieStack entry

The `indiestack` entry in `.mcp.json` is the one IndieStack publishes for MCP clients in its package README (`uvx --from indiestack indiestack-mcp`), with the package held at version 1.20.0, the release whose README gave the entry. Only the entry is bundled; the package is fetched by `uvx` and runs under its own MIT licence. Its search queries go to IndieStack's hosted catalogue, whose terms are IndieStack's own.
