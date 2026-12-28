# Mining the run and the back-and-forth

A plugin written from the final deliverable carries the answer. A plugin written from the corrections carries the judgment that produced it.

## Sources, in this order

1. **The original long run** that produced the deliverable. For each correction, record what the model did, what the person said, and what changed. These are the plugin's sharpest lines.
2. **Rules the person stated** during or after the run, in conversation or in memory files. A rule is something the plugin must carry or must not cross.
3. **Other sessions** near the same domain that refined the method.

## The miner

`scripts/mine_run.py mine <transcript.jsonl> --out <private folder>` reads only the transcript you name (find it in your own `~/.claude/projects`) and writes `mine.json` and `mine.md` into the output folder: the ordered tool steps, repeated identical calls (waste), failed calls, the typed messages that look like corrections, and the messages that answered an assistant question (facts the user had to supply). Rows copied into a forked or resumed session are counted once. Text the harness injects is dropped.

The correction cues are a lead list, not a verdict. They also catch a rule given in passing ("Good, never overwrite one"), which reads like praise. Read each hit in context and classify it:

| Signal | It becomes |
|---|---|
| The user corrects a result | Check for an error, a missing source, an existing rule or a personal preference first |
| The user supplies missing information | Look in permitted sources first; ask only for a fact that changes the result |
| The user redirects the approach | A change to the workflow's steps |
| A tool fails or is worked around | A script, with a test |
| The user rejects the output | An acceptance criterion in the job card |
| The user reuses or forwards the output | Evidence of value for the repeat-hire measure |

## Privacy and LEARNINGS.md

The output holds the person's own words: private folder only, never in the plugin, never pasted into a pull request. Real developer turns and prompts stay there too and serve only as the held-out scoring half. A learning that carries a private fact is generalised into the rule it teaches, or stays out. Keep `LEARNINGS.md` in the same private working folder, outside the plugin and any repository. One row per learning: the learning in one line, its evidence (where, graded measured, stated or assumed), where it lands (a skill line, a script check, a test name), and its state (IN, or OUT with the reason). The count of IN rows is the plugin's non-generic measure; report it.
