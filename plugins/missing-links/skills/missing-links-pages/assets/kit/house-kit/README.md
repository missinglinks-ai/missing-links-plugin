# House kit: start every page here

**Rule (project instructions, the author's tap "Add the rule", 2 Dec 2026 ~21:11 Bangkok):** every new page starts as a copy of this kit and must pass the polish check before the author sees it.

Why: on 2 Dec a new thread built a page from a blank file and lost the approved style. The author: "Look at the previous storyboard drawn in place and all of that was completely thrown out this time. How do we make sure this failure mode doesn't happen?" Taste kept as words in memory gets lost; taste kept as files survives.

## What's here
| File | What it is |
|---|---|
| `../storyboard/template.html` | The storyboard deck every build starts from, filled with a fictional sample: top bar, swipe slides, Yes/Change taps, Approve, atlas-ring (every tap reaches Claude), plain-text article for later reads. Replace the SLIDES array and the article; keep everything else. |
| `EXEMPLARS.md` | The approved patterns and what to copy from each. Read it before you design. |
| `check.js` | The polish check. `node check.js <page.html> deck` (storyboards) or `steps` (free page). Gate G0 fails anything not built from this kit. PASS required. |
| `../atlas-close/` | Closing button says "Do the next round with my feedback" until every slide is yes; only then "Approve" (the author 3 Dec 04:25Z). |
| `ROUNDS.md` | Change notes are reworked at once but staged; the closing tap publishes round 2; never move him mid-round (the author 3 Dec 04:27Z). |
| `../atlas-fit/` | Every screen, folded phone first: two panes on the open Fold, same card kept on resize; fit-check.js at three sizes (3 Dec). |
| `blind-pick.js` | On decisions that matter he picks first, then sees our pick; taps logged as agreed, deferred or differed (the author 3 Dec 05:43Z). |
| `card-kinds.js` | Kind band on every card: DECIDE (seal), LEARN, USE, DONE, FYI (the author 3 Dec 05:39Z). `KindClose(kind,id)`: only DECIDE asks Yes / Change; other kinds close with Got it + Add a comment (06:37Z, START-PACK 22, check.js G10). |
| `decision-slide.css` | Decision slide format: quote, Did you know?, question, picture tiles (the author approved 3 Dec 05:20Z). Pattern: decide-by-storyboard in kit/house-kit/EXEMPLARS.md. |
| `part-colours.css` | Colour per part on every page, light and dark (the author tapped A, 3 Dec 04:20Z). Paste after the template :root. |
| `said-check.js` | What we say = what he sees: the update message must name the page by its title and use its `news.say` words (3 Dec, START-PACK step 9). |
| `SEND.md` + `send-check.js` | Send must reach Claude: own scheduled task, declared capabilities, post-publish check (3 Dec). |
| `polish-rubric.md` | What the gates mean, plus the scored lines (calm, drawn not boxed, thumb reach, honest state). |

## The look, in one breath
Ink on parchment: navy ink, paper, one vermilion seal for what matters, green for done and gold for drifting. Young Serif headings with Atkinson Hyperlegible text. Drawings ink themselves in, with labels fading in after their stroke (helpers `P O F T svg RP` in the template), and finish within 3.5 s. Phone first, one idea per screen, and the one button within thumb reach. Dark mode is in the tokens.

## Steps for any thread
**Storyboards (3 Dec 08:50Z): use kit/storyboard/build.js instead of steps 1 to 3. It builds from the current decision-card template and runs every check in one command.**
1. Copy `../storyboard/template.html` into `working/kit/<your-topic>/`.
2. Change only the content: title, header name, SLIDES, article, the atlas-ring label and your own poke-only scheduled task.
3. Run `node /mnt/project-files/kit/house-kit/check.js <file> deck` until it passes, then take one phone screenshot and look at it. Wire Send per SEND.md.
4. Publish with the SEND.md capabilities, run send-check.js on the stored declaration (PASS required), then tell the person it is published.

When a new look is approved, describe its pattern in `EXEMPLARS.md`; never add the page itself, its link or its approval record. If a kit change helps every page, fix it here, not in one page.

**Decision card versions:** read `DECISION-CARD.md`. Every page with Decide cards declares `<meta name="atlas-decision-card" content="v1.4">` and calls `KindDots(dots,SLIDES,ans)`; check.js G0 fails a missing or older version (the author 3 Dec 06:41Z, START-PACK 23).
