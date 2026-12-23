# Judging a plugin: three relationships, scored in ODI terms

A plugin is not judged on its own. The person hires an agent for an outcome; the agent hires the plugin for one job; the plugin brings the skills that do it. Each can fail alone and needs a different fix, so each is measured alone. A single end-to-end score cannot tell them apart.

The test: **a plugin earns its place by improving a specific underserved outcome, measurably, on work it has not seen.** When a free general workflow does as well, saying so is a result.

| Relationship | Question | Measure |
|---|---|---|
| Person hires the agent | Is the need underserved? | Opportunity from the person's own ratings |
| Agent hires the plugin | Did the agent pick it when it should, and stay out when it should not? | Selection accuracy on requests incl. near misses, unnecessary hires, clarify-or-decline |
| Plugin does the job | Did it deliver, and was that worth more than the alternative? | Verified completion, errors prevented, minutes saved including corrections, whether the recipient could act |
| Afterwards | Would they hire it again? | Repeat use and later satisfaction at an agreed date |

Test the plugin twice: once when the agent chose it, once when it is selected deliberately. A failed selection is fixed in the description; a failed execution in the skills and scripts.

## The job card

Written before the build; checked by `scripts/odi_eval.py check-card <job.json> --package <dir>`. Fields: `plugin`, `job`, `situation`, `outcomes` (each with an `id` and a statement "Minimize the time / likelihood / effort of ..." or "Increase the ..."), `hire` (`hire_when`, `skip_when`), `exceptions` (each with `consequence` and a `test` path that exists in the package), `measurement` (`hiring`, `job`, `outcome`), `evaluator`, `decision_rule`. An outcome may carry a `rating` only when `"source": "customer"`.

Each exception is a regression test (SKILL.md step 6): record the red count before the fix and after; a test never seen red proves nothing, and one that catches only the exact string it was written from has not caught the exception.

## Opportunity, from customers only

Ask each participant, per outcome, importance and current satisfaction, each 1 to 5, **before showing any solution**. Within one outcome and segment: I = 10 x the share rating importance 4 or 5; S = 10 x the share rating satisfaction 4 or 5; Opportunity = I + max(I - S, 0), 0 to 20, above about 10 underserved. Use anonymous participant codes, keep segments apart, print no score for a cell with too few pairs. `odi_eval.py score ratings.jsonl` refuses any row not marked as a customer rating and any duplicate answer. Until real ratings exist the opportunity is **unrated**. Corrections in logs only nominate outcomes; an outcome corrected five times may still be unimportant.

## The comparison

Freeze before running: a real request captured before its answer was known (kept in a private folder, never in the package or the repository), the acceptable result, the disqualifying mistakes, the evidence required. Save the assertions with a hash before the run. Give the same records and tools to each arm: a general model alone; the same model with a plain checklist; a general workflow; the plugin chosen by the agent; the plugin selected deliberately. Run a familiar case, a new case with the same job, and an adjacent request where the plugin should stay out. Keep each business in one split. Judge blind, with the order of inputs reversed as a stability test, by a judge that is not the author, from another model family where one is available. Count unanswered and ceiling cases openly: when every arm scores full marks, the comparison measured nothing, and the report says so.

## The decision rule

Keep the plugin when it enables a verified result the stronger alternative could not reach, or demonstrably reduces errors or effort on new work. A serious safety failure blocks unattended use. **A tie leaves the claim open.** Promote a change only when it improves the job (prevents an error, removes a user intervention, reduces effort), not when it only improves scores on rehearsed cases. A plugin that wins only where a checklist also wins belongs in a free foundation; one that wins on underserved outcomes on new work can be charged for.

## Cutting a step: the expert comparison

Trust a shorter version only after this test on the same past case: the original workflow whole; the full plugin; the plugin with the expert's rules; a short-brief version with the same rules; the documents as filed, as the expert's reference. Distil the expert's real pass into numbered rules, score every draft PASS, PART or MISS per rule, then blind paired judging by judges who did not draft. Keep case text on one private machine; only numbers and rule labels leave. A split result leaves the step in. Rules distilled from an expert's pass carry most of the quality, but they teach to the test, and one model family drafting every arm leaves "newer models are better" untested; say so.

## Shared tuning changes

For a change shared across users, run an offline replay in development: one observable failure with its cost and a counterexample; fictional matched cases including missing and contradictory evidence, a harmless change, another business, a one-off and a retirement, with new examples held back; the original and the candidate on identical inputs; the verified result and the save decision judged separately; then rerun the failure, its opposite and new jobs, keep the failed run, and roll back a change that loses an important control.

Never compute one score across plugins or relationships, show an inferred rating as a customer's, let the author or the plugin's own model judge its output, or ask importance and satisfaction after demonstrating the plugin.
