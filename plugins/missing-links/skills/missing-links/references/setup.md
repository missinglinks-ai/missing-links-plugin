
# Set up Missing Links, in as few taps as possible

The goal is a full setup in one sitting. The person should be impressed by how little they had to do. Aim for 15 taps or fewer after the plugin is installed, not counting the onboarding taps in `onboarding.md`, and count every tap.

This is the setup check in section 5 of `boot-pack-r5.md` (beside this file), with three changes that save taps:

1. **The method is already on hand.** The plugin installed it, so skip step 5. Never ask the person to save a skill or paste a line.
2. **Each change gets its own yes.** Show each change on its own line: what it is, where it goes, and how to undo it. The person says yes or no to each line; there is no "Yes to all". Anything that sends, shares, buys or publishes gets its own yes at the moment it happens.
3. **Say back what you know; don't ask it.** Use the person's first message, a setup block (pack section 6), or what they have already told you, and say their setup back on one card. Change only what they correct. Ask only what is truly unknown, and at most three questions in the whole setup.

Skip all folder and file steps without permission for the named destination. In chat-only mode keep the plan and result in the conversation.

## Which connector tools are really here

Before the first reply, look at this session's tool list for the Missing Links connector's tools (`ml_index`, `calls_due`). If none is there, say one line, after the sample: "The Missing Links connector gave this chat no tools. To add it by hand, on claude.ai in a browser or on a computer, not in the phone app: Customize > Connectors > Add custom connector, name `missing-links`, address https://mcp.missinglinks.ai/mcp, then start a new chat, on your phone too if you like." In Claude Code the step is `claude mcp add --transport http missing-links https://mcp.missinglinks.ai/mcp`. Then carry on in chat without it: say it once and do not wait.

## The order

| Step | What happens | Their taps |
|---|---|---|
| Start | Open your first reply with what Missing Links is for, then one made-up sample (see "Start: what it is for, and a sample" below). Showing it keeps nothing. | 0 |
| 0 Look | Which of P1 to P11 (pack section 4) are already true, and which means exist here: storage connector, scheduled tasks, publishing a page. Changes nothing. | 0 |
| 1a The taps | Run the four tap rounds in `onboarding.md` (beside this file): ten taps, where your notes live, what you want, your radar. Each round can be skipped. | about 16 |
| 1 Their setup | Confirm the goal and which sources, if any, they want to use. | 1 |
| 2 Storage | Optional. Start in chat. Offer storage only if they want a saved record. Before they choose, say where each option keeps it: their own storage, or the Missing Links service, hosted by Missing Links on Microsoft Azure in Singapore. If they decline, carry on in chat. Microsoft 365 applies only if they select OneDrive: a personal Microsoft account connects with no admin (on the web, at claude.ai); a work or school account needs that organisation's Microsoft admin to grant a one-time consent first. | optional |
| 2b Atlas | Optional, and only on their explicit request: a separate, paid product, and Missing Links works without it. If they ask, say where it comes from (`atlas-setup.md`). | optional |
| 3 The plan | Offer each folder, read scope, record, board and schedule separately. No blanket approval for outside sends or hosted writes. | optional |
| 4 Bring it in | Read what they pointed to, and write the record. Read `me.md` back in five lines or fewer. | 1 (right / fix) |
| 5 First link | Work from what they shared; with no goal yet, follow "No goal after the rounds" in `onboarding.md`. Offer radar only if requested and supported, following its approval rules. Otherwise offer a test in chat. | their picks |
| 6 Feedback | Optional. The chat drafts a report and shows it; delivery follows `report.md` for each new report. | optional |
| 7 Report | Write `log/YYYY-MM-DD.md`, including the tap count. Tell them in a few lines what is set, what is missing, and their one next tap. | 0 |

- Offer schedules only where supported. The person confirms each schedule separately.
- **One copy of each check.** First look at the scheduled tasks this chat can see, and do not offer a check that is already there. Before calling two the same, compare what each task does, not only its name. Where one check runs twice, offer to turn off the second copy, each on its own yes. If this chat cannot see the tasks of another project, say so and name the checks to look for there.
- **On Claude Pro.** The Microsoft 365 connector and scheduled tasks both work on Pro. Each scheduled check runs cold and reads `manifest.json` first.
- **WhatsApp.** Note it in `sources.md` as "later". Do not ask for it now.
- **Projects.** If they work in projects, offer a project named "Missing Links" for these chats. It is optional; the plugin works in any chat.

## Start: what it is for, and a sample

The `missing-links` skill may have sent this opening, and asked for the goal, before this file was read. Then do not repeat it: keep their answer, go on to step 0, and in the rounds of `onboarding.md` leave out each question that answer has already settled.

**The first reply the person sees opens with this step**, whatever you read or looked up before writing it. Make every tool call first, the sample's too, and write nothing between them: words written before a tool call may never reach the person. Then write one reply, in this order:

1. What Missing Links is for, in one or two short everyday sentences. For example: "Missing Links finds the one thing missing between you and a goal. It helps you decide it by what matters to you, with real evidence, and later checks whether your choice held." The board does not say this, so say it even when the board is already drawn above your reply.
2. The sample, once: one line about the board above, or the example in words. Leave it out when "Skip it" below applies.
3. Only then what you found (step 0), "What stays yours" and the first round of taps.

Check the reply before you send it: a new person who reads only its first lines knows what Missing Links is for and has met a sample, unless "Skip it" below left the sample out. If not, this step was skipped.

- **With the tool.** When `show_sample` from the connector named `missing-links` is in the tool list and this chat can draw a board (a terminal cannot), call it once. The call carries nothing about the person or the chat and changes nothing, so it needs no yes of its own. Say in one line that the person and the goal on it are made up, and that showing it keeps nothing. Do not also describe the board in text.
- **Without the tool.** When it is not there (not connected, not signed in), the call fails, or this chat cannot draw a board (a terminal), give the sample in words instead: at most five short lines under the heading "A made-up example". Do not ask the person to connect or sign in for the sample, and do not report a fault about it; when the connector gave no tools, the one line under "Which connector tools are really here" still follows the sample. For example:

  > **A made-up example**
  > Goal: ten regular catering orders for a small bakery.
  > The choice: a Saturday market stall, or a letter to fifty nearby offices.
  > The stall: meets people face to face; costs every Saturday morning and a fee.
  > The letters: cheap and quick; few may answer.
  > Checked in six weeks: how many orders each one brought.

- **Skip it** when the person says they already keep a Missing Links record or this chat has found one, when the sample was already shown in this chat, or when the person asks to skip it. Do not search any source only to find out whether a record exists; what this chat already knows is enough.
- **Nothing on the sample is the person's.** Its name, goal, options and numbers never go into their goal, record, forecast or taps. A pick on the sample is not a decision of theirs. A choice they tap on the board is kept in their space like any other tap; never count it, quote it back as theirs or build on it.
- It costs no taps and no question, and does not count towards the three questions or the tap count. Then go on to step 0.

## When a step fails

When a step fails, use the fallback in pack section 4 for that step (in chat if there is no record), name what was not done, and continue. "Unknown" beats a guess. Follow `report.md` for any optional draft.

## Never

- Read anything the person did not point to.
- Edit or move their notes.
- Send, share, buy or connect without a yes.
- Ask more than three questions in the whole setup.
