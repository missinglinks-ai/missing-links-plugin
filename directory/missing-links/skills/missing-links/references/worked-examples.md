# Worked examples

These are invented people and invented decisions. They show the order of the steps and where the person's yes is asked: use them as a pattern, and never copy their words to a real person. They leave out the odds and the sealed guesses, which the skill still asks for. `calls_record`, `calls_due` and `calls_outcome` are tools of the Missing Links connector; where it is not connected, the pack's own record steps apply, with the same yes before anything is kept.

## Example 1: a first call, kept after a yes

Fictional example. Ines, an invented person, sells hand-made soap from a made-up market stall.

- Her words, kept as she said them: "I keep running out of the lavender bars on Saturdays and I never know how many to make."
- Option A: make a double batch every week. Gains: no empty shelf. Gives up: money sitting in soap that may not sell.
- Option B: count what sold each Saturday and make that many, plus a few. Gains: less waste. Gives up: ten minutes of counting every week.
- Her pick: B.
- The missing link it closes: Noticing. She knows how to make soap; what was missing was seeing what sold.
- Done when: the lavender bars last until closing on two Saturdays running.
- Check date: in one week.

Then ask, and wait:

> Shall I keep this? I would keep: your words above, the two options, your pick (B), the missing link (Noticing), the done-when, and a check in one week. Nothing else.

Ines: "yes"

Only after that yes, call `calls_record` with `confirm`, holding exactly those lines and nothing more. Check the result says it was kept before telling her it was.

## Example 2: the check date arrives, and it is not yet

Fictional example. One week later, `calls_due` brings back the same call with Ines.

- Say what is due in one line: the lavender bars, done when they last until closing on two Saturdays running.
- Ask how it went, and wait.
- Ines: "Not yet. I counted last Saturday but forgot this one."
- Not yet is a normal answer, not a failure. Say so in one line.
- Agree a new check date with her: in two weeks.

Then ask, and wait:

> Shall I keep this? I would keep: not yet, your words "Not yet. I counted last Saturday but forgot this one.", and a new check in two weeks. The call stays open.

Ines: "yes"

Only after that yes, call `calls_outcome` with `confirm`, result `not_yet` and the new check date. The call stays open, and comes back through `calls_due` in two weeks.

## Example 3: their own third way

Fictional example. Tobin, an invented person, runs a made-up moving business with two vans.

- His words, kept as he said them: "I need to stop answering the phone during jobs. I lose the thread."
- Option A: hire someone part-time for the phone. Gains: every call answered. Gives up: a wage each month.
- Option B: send every call to voicemail and ring back at lunch. Gains: costs nothing. Gives up: some callers will not wait.
- Tobin turns both down, in his own words: "Neither. My brother already keeps the booking sheet. He can take the calls two afternoons a week, and I take the rest after work."
- His own third way is a win: the method always counts "my own words" as an option, and he found the link himself.
- The missing link it closes: Joining up. The help was already there; it was not joined to the phone.
- Done when: no job is broken off by a call for two weeks.
- Check date: in two weeks.

Then ask, and wait:

> Shall I keep this? I would keep: your own way, as `own`, in your words exactly as above, the two options you turned down, the missing link (Joining up), the done-when, and a check in two weeks.

Tobin: "yes"

Only after that yes, call `calls_record` with `confirm`, the pick kept as `own` with his words.

Two weeks later, `calls_due` brings it back. Tobin: "It worked. Not one call during a job."

> Shall I keep this? I would keep: it held, your words "It worked. Not one call during a job.", and the call closed.

Tobin: "yes"

Only after that second yes, call `calls_outcome` with `confirm` and result `held`: his own way was the pick, and it held. The call is closed.

At a check, result `own` is only for a person who went another way than the pick, and it needs what they said.
