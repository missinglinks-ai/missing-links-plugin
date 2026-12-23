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

## Then a proof page

Once the storyboard is agreed, write a proof page: who it serves and the done-when; the **riskiest assumption**, a walking skeleton that tests it before any skill is written, and what would falsify it; slices with one proof each and a state per row (done, building, not built with the reason); and for each proof **how it could pass falsely**. Examples: a test passes only from an account the builder does not control; a check counts only when each planted bad case is seen refused; a parity check uses a real past job, not a toy; an action counts on the finished state, not on a submit acknowledgement. Keep both documents current at every change.

## Traps

- Read any record of already-agreed steps before proposing a sequence.
- When the plugin replaces something people did another way, find what actually gated it before. A standing permission one person held does not carry over to another person's account.
- Re-test any claim taken from an earlier draft against the current base before reusing it.
