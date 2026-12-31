---
name: missing-links-reconcile
description: Use when Missing Links is set up or updated, when the morning check finds a newer plugin version, when the person asks "is my Missing Links up to date" or "check my setup", and when anything Missing Links needs seems missing. Compares what this person has with what the plugin declares, and fixes each difference on their yes.
---

# Keep Missing Links in step

**Tools:** `missing-links` connector and `storage` connector.

The plugin declares what a Missing Links setup has: `references/declared.json`. It is the source of truth for the part that is the same for everyone. The person's own data never lives in the plugin: it lives where they chose: their hosted space on the Missing Links connector, or the "Missing Links" folder in their own storage. `manifest.json` there records what their setup actually has.

Every line in `declared.json` is an ability with a test, not just a file. A line with `on_missing: stop` that fails its test stops the work it serves.

## Steps

1. Read `references/declared.json` and the approved record if available. In report-only mode, return findings in chat only. Never run setup, run code, create a file, change a schedule, connect a service, write a card or update any field including `checked_at`. Report missing records as unknown. In interactive mode offer setup only on request.
2. For each line under `abilities`, `connectors`, `skills` and `schedules`, inspect its `probe` using read-only evidence here and mark it IN STEP, MISSING or DIFFERENT. A connector or ability that is optional (`required: false`, or an `on_missing` that begins with "optional") and that the person never chose is NOT CHOSEN instead: never call it required or missing, and offer no fix for it on the card. Say so only when you read their record and it shows no such choice, or when they say so themselves. If the record cannot be read, mark it UNKNOWN, say that the record could not be read, and keep its fix. The `missing-links` connector keeps its fix (how to add it by hand) whenever they keep a record there or say they added it and it gives no tools. Atlas on their own computer is optional too: with a record that shows no Atlas (`manifest.json` `atlas`), name it only when they ask. For each line under `retired`, run its `probe` and mark it GONE or STILL THERE, or UNKNOWN where the probe says it cannot tell. Skip any probe requiring code execution, a write or additional access. Mark it UNKNOWN. For `schedules`, also list the scheduled tasks this chat can see: compare what each task does, not only its name; a check found twice is DIFFERENT, and in a chat you offer to turn off the second copy, each on its own yes. Tasks in another project may not be visible from here: say so and name the checks to look for there.
3. Compare `version` with `manifest.json` `plugin`. If the plugin is newer, the person got a new release: list what changed (`changes` in `declared.json`) on one card.
4. Show one card: what is in step, what is missing or different, and for each fix the one tap it needs. Smallest fix first.
5. Stop here for report-only checks. Otherwise fix only changes the person approves individually.
   - a connector: they connect it on this plugin's Connectors tab, or, when that gives no tools, add it by hand (`missing-links/references/setup.md`, "Which connector tools are really here");
     For Gmail, Google Calendar, Google Drive and Microsoft 365 use Claude’s own connector settings. For Atlas use the desktop app. Offer a helper only for a specific need. Check the actual capability, not just a tool name.
   - a schedule: describe it in this conversation with its name, how often, and its instructions from `schedules` here, word for word; they confirm and press Schedule. The plugin cannot make a schedule by itself;
   - the record: write the missing file the method names (pack section 7).
   - something this version dropped: for each line under `retired` in `declared.json` that the person still has (an old schedule, an old skill copy, an old file in their Missing Links folder), say what it was and why it went, and remove it only on their yes. Never remove the person's own data.
6. Compare `plugin` (this version) and the installed schedules with `manifest.json`. Offer each field that differs on its own line, and update only the ones the person says yes to, with `checked_at`. Never write for a timestamp alone. Say what could not be checked.

**Which tool does what:** a probe looks either at the tool list (is a tool from the named connector there, such as `atlas_index` or `web_search_advanced_exa`) or at a file in the person's record. The record, `manifest.json` included, is read and written where the person keeps it: their hosted space through the Missing Links connector (`ml_fetch`, `ml_save`), or their own storage through its connector. In the hosted space each record file is one saved item whose title is its path, for example `manifest.json` or `radar/links.json`: find it with `ml_index`, open it with `ml_fetch`, and save it with `ml_save` reusing the slug from that item's `ml_index` reference, so it replaces the item instead of adding a second one.

Nothing is sent, shared, bought or connected without the person's yes for that one thing. Doing this twice changes nothing the second time.
