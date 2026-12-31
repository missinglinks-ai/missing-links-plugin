# The storyboard working document

A shareable page the person can read on a phone, written before any build. Sections, in this order:

1. **Purpose.** Who it serves, by role, the job they hire it for, and the first real question. Done-when in one sentence, as that person's outcome, not as a build.
2. **Where it will be listed**, what the listing needs (manifest fields, licence, homepage, icon), and which decisions stay with the repository's owner (price, licence, name, icon).
3. **What already exists.** One card per step of the workflow: **EXISTS** (point to the skill, script, page or service), **PROPOSED** (what you would build) or **MISSING** (say what would fill it). Read the sources before writing a card and quote what you read; a storyboard written from memory packages what you think you do.
4. **The split.** What the plugin carries (method as skills, deterministic steps as scripts) against what stays at home (anything that touches a machine, needs a secret, or holds a licence that cannot travel).
5. **A diagram** of the parts and who signs in where, when there is a home side.
6. **Open questions**, each with a recommended answer, one decision per question.
7. **Slices.** No dates. Each starts when the one before it passes.
8. **Change log.**

## Draw it

Keep the storyboard and its pages in the job's private folder: one that only this account can open (on a Mac or on Linux `mkdir -m 700 <folder>` makes one, and `mine_run.py` makes the same), outside any repository and any folder that others share. Write the storyboard there as a new file, `storyboard.json` or another name if that one is taken, shaped like [assets/storyboard.example.json](../assets/storyboard.example.json) (`scripts/look.py --help` lists every key).

**Draw the file you wrote only when the person wants the page there.** It is a new file beside the storyboard, and whoever can open that folder can open it. So before each page look who can, also through a synced or a shared folder. Tell the person who that is, or that you cannot tell, and what they could read there: the job, its steps, what is still missing and what you are not sure of. Then wait for their yes to this page. A yes to an earlier one does not count: others may have been let in since.

`python "${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/look.py" "<private folder>/storyboard.json" --agreed`

- **Title**: the done-when, as that person's outcome. **Chain**: the steps of the workflow in order, two to seven, each with its state. Draw one of them as the missing link: of the steps marked MISSING, the one the rest depends on (none, once no step is missing). With more than seven steps, draw the seven the done-when leans on; the table under it holds them all.
- **Sections**: what already exists, the split, open questions with their recommended answers, slices with how each could pass falsely. **Sure** and **real**: how sure you are, and what would prove it.
- One file, no script, nothing fetched. The script puts the page beside the storyboard, so in the same private folder, as a new file each time (`storyboard-1.html`, `storyboard-2.html`), and prints only its number. `--agreed` says that they were told and said yes, and without it nothing is drawn. On Windows it makes none: go through the storyboard in words there. After a change offer to draw it again, and never change a page by hand. A storyboard with a fault in it gives no page, only the words on what is wrong. `--tokens` draws it in the person's own colours.

## Then a proof page

Once the storyboard is agreed, write a proof page: who it serves and the done-when; the **riskiest assumption**, a walking skeleton that tests it before any skill is written, and what would falsify it; slices with one proof each and a state per row (done, building, not built with the reason); and for each proof **how it could pass falsely**. Examples: a test passes only from an account the builder does not control; a check counts only when each planted bad case is seen refused; a parity check uses a real past job, not a toy; an action counts on the finished state, not on a submit acknowledgement. Keep both documents current at every change.

## Traps

- Read any record of already-agreed steps before proposing a sequence.
- When the plugin replaces something people did another way, find what actually gated it before. A standing permission one person held does not carry over to another person's account.
- Re-test any claim taken from an earlier draft against the current base before reusing it.
