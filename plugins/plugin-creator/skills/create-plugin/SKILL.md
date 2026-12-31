---
name: create-plugin
description: Turn a job you did with Claude into an installable marketplace plugin and judge whether it is worth keeping. Storyboard the job, mine your own run logs for costly corrections, write the job card, package skills, scripts and one test per exception, run the checks before a pull request, and test whether the plugin beats a general model given a checklist. Use for "make this a plugin", "package this workflow", "is this plugin worth keeping". Not for changes to Claude's own interface.
---

# Create a plugin from a real run, then judge it

**Outcome.** A plugin that carries what was learned doing the job for real, passes the checks a plugin repository runs, and is judged on whether it beats a general model given a checklist. You prepare it; the person who owns the repository opens the pull request, sets price and licence, and releases.

Two lessons shape everything below.

- **The expertise is in the back-and-forth, not the final answer.** A plugin written from the deliverable is generic. The corrections, re-dos and rulings made during the run are what make it specific.
- **A plugin is a hire, and each relationship is judged apart.** The person hires an agent for an outcome, the agent hires the plugin for a job, the plugin does that job. Each fails for its own reason and needs its own fix.

**Their one folder first.** Before your first question, read `${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/references/one-folder.md` and do what it says. It tells how to find the person's own My Atlas folder and what to take from it. No such folder, or no way to reach it: carry on without it, and do not bring it up.

## When to use, and not

Use it to turn a workflow that has been run for real into a plugin, to finish one that is half built, or to check a package before submitting it. Not for a change to Claude's own interface or behaviour, and not for launching a product to buyers. If Anthropic's `plugin-dev` scaffold is installed, use it for the folder skeleton; this skill adds the real run, the log mining, the grading and the checks.

## The method, in order

1. **Name who it serves, the job and its outcomes.** One person or role, one real question they asked. Write a job card ([assets/job-card.example.json](assets/job-card.example.json)): the job, the situation, desired-outcome statements ("Minimize the likelihood of ..."), when an agent should hire the plugin and when it should stay out, the costly exceptions each tied to a test (written `tests/test_x.py::Class::test_name`, a method of a top-level `unittest.TestCase` class, the kind `unittest discover` finds by itself), and who judges. No real question, no plugin yet.
2. **Storyboard in a working document.** One card per step, each marked EXISTS, PROPOSED or MISSING; the riskiest assumption with a walking skeleton and what would falsify it; open questions with a recommended answer. Read what exists before writing the cards. Build on a vendor's own plugin when there is one. Then offer it as a page to read on a phone. When steps are still missing, the one of them that matters most is drawn as the missing link. See [references/storyboard.md](references/storyboard.md).
3. **Run the workflow for real** on that question with today's tools. The run is the specification. When an original workflow exists, run it whole first: it is the floor, not a ceiling.
4. **Mine the run.** Find the steps the answer used, the waste, the facts the user had to supply, and every correction. Use `scripts/mine_run.py` on the Claude Code transcript ([references/mining.md](references/mining.md)). Keep a `LEARNINGS.md` in your own working folder, outside the package and outside any repository, mapping each learning to where it lands: a skill line, a script check or a test. A learning with no landing place is not yet in the plugin.
5. **Sort each kept step into its form.** Judgment goes in a skill. A deterministic step (parse, file, checksum, simulate) goes in a script the skill calls, shipped inside the plugin. Lookup tables go in `references/`. A skill with under about 20 lines of judgment was really a script.
6. **One test per costly exception.** Write the exception as the user lived it: what was asked, what came back, the correction, the cost. Test the failure, its opposite (the case that must still pass) and an independent case. Perturb the input the way real data varies: case, spacing, punctuation, an alias, a similar name that must not match. Record that it fails before the fix and passes after. A test checks only things that exist in its own test setup; a check that needs a file or tool the cases lack fails every arm and measures nothing.
7. **Every answer is a mirror.** Mark each figure measured, stated or assumed. Give an overall confidence level. End with a ranked list of the documents that would sharpen the answer. Use the tools first; ask the user only for what they cannot reach.
8. **Package and check.** Manifest, README that says everything the plugin runs, reads or sends, tests, no private material, no caches. Run `scripts/plugin_preflight.py` ([references/submission.md](references/submission.md)); the package's own tests run only when you add `--run-tests`, with your rights and no sandbox. Run Claude's own `claude plugin validate <dir>`.
9. **Judge it** ([references/judging.md](references/judging.md)): apart for hiring, the job and the outcome; against a general model given a checklist, blind, with a grader from another model family where one is available. A tie leaves the claim open. Stay close to the proven workflow: a newer model adds depth, it does not justify cutting a step, and only the expert comparison in that file can (a split result leaves the step in).
10. **Independent review, at most three rounds.** Someone who did not build it reads it; fix blockers; run it cold on a fresh folder. Good enough is good enough, except for a finding that can lose a user's data.

## Tuning lives in this skill

Put correction handling inside the plugin's main job skill, never in a skill of its own (a separate tuning skill is loaded by itself far too rarely to matter). Fix the open result as the user corrects it, refresh every affected output, and keep confirmed facts. A repeated correction is a lead, never consent: for a recurring personal choice, show the smallest change, test it on a match and a near miss, and offer at most one optional, scoped save after delivery. No reply means no save.

## Hard lines

- No private data in a package: names, accounts, figures, case details, real dated quotes. A real-looking example is a leak even without a name; rewrite it as a labelled fiction with round numbers.
- Opportunity scores come only from customers' own importance and satisfaction ratings. Anything inferred from logs is a candidate, shown as "unrated".
- Do not push to the repository's main or work branch, tag, or change its settings. Hand the checked package to the person who submits.
- A plugin that acts in the world (prints, pays, files, sends) confirms each act in the user's own conversation.
- No single score spans plugins or relationships.

## Commands

```
python "${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/look.py" "<private folder>/storyboard.json" --agreed [--tokens "<their.css>"]
python ${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/mine_run.py mine <transcript.jsonl> --out <private folder>
python ${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/odi_eval.py check-card <job.json> --package <dir>
python ${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/odi_eval.py score <ratings.jsonl>
python ${CLAUDE_PLUGIN_ROOT}/skills/create-plugin/scripts/plugin_preflight.py <dir> --base-version <last released X.Y.Z>
```

Run your own package's tests as `python -B -I -m unittest discover -s tests` so no cache folder is left. That runs them directly, with your full rights and none of the preflight's protections; to run a package you did not write, use the preflight's `--run-tests`.
