
# Set up Missing Links, in as few taps as possible

The goal is a full setup in one sitting. The person should be impressed by how little they had to do. Aim for 15 taps or fewer after the plugin is installed, not counting the onboarding taps in `onboarding.md`, and count every tap.

This is the setup check in section 5 of `boot-pack-r5.md` (beside this file), with three changes that save taps:

1. **The method is already on hand.** The plugin installed it, so skip step 5. Never ask the person to save a skill or paste a line.
2. **Each change gets its own yes.** Show each change on its own line: what it is, where it goes, and how to undo it. The person says yes or no to each line; there is no "Yes to all". Anything that sends, shares, buys or publishes gets its own yes at the moment it happens.
3. **Say back what you know; don't ask it.** Use the person's first message, a setup block (pack section 6), or what they have already told you, and say their setup back on one card. Change only what they correct. Ask only what is truly unknown, and at most three questions in the whole setup.

Skip all folder and file steps without permission for the named destination. In chat-only mode keep the plan and result in the conversation.

## The order

| Step | What happens | Their taps |
|---|---|---|
| 0 Look | Which of P1 to P11 (pack section 4) are already true, and which means exist here: storage connector, scheduled tasks, publishing a page. Changes nothing. | 0 |
| 1a The taps | Run the four tap rounds in `onboarding.md` (beside this file): ten taps, where your notes live, what you want, your radar. Each round can be skipped. | about 16 |
| 1 Their setup | Confirm the goal and which sources, if any, they want to use. | 1 |
| 2 Storage | Optional. Start in chat. Offer storage only if they want a saved record. Before they choose, say where each option keeps it: their own storage, or the Missing Links service, hosted by Missing Links on Microsoft Azure in Singapore. If they decline, carry on in chat. Microsoft 365 applies only if they select OneDrive: a personal Microsoft account connects with no admin (on the web, at claude.ai); a work or school account needs that organisation's Microsoft admin to grant a one-time consent first. | optional |
| 2b Atlas | Optional. After a useful first step, offer the separate desktop app. Only proceed on explicit request. | optional |
| 3 The plan | Offer each folder, read scope, record, board and schedule separately. No blanket approval for outside sends or hosted writes. | optional |
| 4 Bring it in | Read what they pointed to, and write the record. Read `me.md` back in five lines or fewer. | 1 (right / fix) |
| 5 First link | Work from what they shared. Offer radar only if requested and supported, following its approval rules. Otherwise offer a test in chat. | their picks |
| 6 Feedback | Optional. The chat drafts a report and shows it; delivery follows `report.md` for each new report. | optional |
| 7 Report | Write `log/YYYY-MM-DD.md`, including the tap count. Tell them in a few lines what is set, what is missing, and their one next tap. | 0 |

- Offer schedules only where supported. The person confirms each schedule separately.
- **On Claude Pro.** The Microsoft 365 connector and scheduled tasks both work on Pro. Each scheduled check runs cold and reads `manifest.json` first.
- **WhatsApp.** Note it in `sources.md` as "later". Do not ask for it now.
- **Projects.** If they work in projects, offer a project named "Missing Links" for these chats. It is optional; the plugin works in any chat.

## When a step fails

When a step fails, use the fallback in pack section 4 for that step (in chat if there is no record), name what was not done, and continue. "Unknown" beats a guess. Follow `report.md` for any optional draft.

## Never

- Read anything the person did not point to.
- Edit or move their notes.
- Send, share, buy or connect without a yes.
- Ask more than three questions in the whole setup.
