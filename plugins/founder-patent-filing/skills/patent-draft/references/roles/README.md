# Role prompts

One prompt per role, close to the original 25-agent workflow. Where a helper agent is available,
hand it the prompt and only the input files it names; otherwise do the role yourself, one role at
a time, and write its output file before starting the next. Headings marked **US route only** are
kept from the original and apply only to a US filing; for the UK and Singapore read the section
"UK and Singapore route" in each prompt, the office facts files, and `formalities-checker.md`.

## Order of work

| Order | Prompt | Writes |
|---|---|---|
| 1 | invention-disclosure-analyzer.md | 01-disclosure.md |
| 1a | research-analyst.md, domain-expert.md (when the invention rests on outside facts) | corpus/, expert-review-1.md |
| 2 | prior-art-searcher.md | 02-prior-art.md, 02-own-public.md |
| 3 | patentability-assessor.md | 03-patentability.md (go / conditional / no-go) |
| 4 | claim-strategy-planner.md (UK route: also uk-ep-compliance-checker.md Parts A and B) | 04-claim-strategy.md |
| 5 | background-drafter.md | 05-background.md |
| 6 | summary-drafter.md (first draft) | 06-summary.md |
| 7 | detailed-description-drafter.md | 07-plan.md, 07-parts/, 07-detailed-description.md |
| 8 | claims-drafter.md, then the summary tie-up | 08-claims.md |
| 9 | abstract-drafter.md | 09-abstract.md |
| 10 | drawing-specifier.md; domain-expert.md second review | 10-drawing-specs.md, expert-review-2.md |
| 11 Pass 1 | claims-validator.md, prior-art-critic.md, enablement-checker.md (or enablement-part-a.md and enablement-part-b.md), clarity-reviewer.md, formalities-checker.md; UK route uk-ep-compliance-checker.md; US route only uspto-compliance-checker.md | rounds/rN/ |
| 11 Pass 2 | corpus-validator.md | rounds/rN/ |
| 12 | second-family-reviewer.md | optional, counts as part of a round |
| 13 | document-assembler.md | 15-assembled/ |
| 14 | filing-preparer.md | 16-filing-pack/ |

## Notes

- The research layer (research-analyst, domain-expert, corpus-validator) is generic: it has no
  field-specific content. The analyst has web access and builds `corpus/`; the expert has none and
  asks the analyst instead of guessing; the validator checks the reports against the library.
- enablement-part-a and enablement-part-b are an optional split of enablement-checker for a long
  specification; use either the whole checker or the split, not both.
- prior-art-critic, uk-ep-compliance-checker, formalities-checker and second-family-reviewer were
  added after the original workflow. They overlap with the original validators on purpose: the
  critic reads the claims against the closest art, the UK checker grades the UK practice rules,
  the formalities checker builds the claim-ceiling map.
- uspto-compliance-checker is for a US route only. Do not run it for a UK or Singapore filing.
- Counsel rules (24, in `../drafting-and-lodging-rules.md`) are graded PASS, PART or MISS in
  `../../assets/rule-grade.md`; each prompt names the rules it owns.
- Nothing is committed, versioned or uploaded by any role. Files stay in the working folder.
