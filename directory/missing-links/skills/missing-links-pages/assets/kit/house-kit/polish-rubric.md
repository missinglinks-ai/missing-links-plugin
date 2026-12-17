# Final-polish rubric v0 (2 Dec 2026)

Why: the author, 2 Dec 17:25 Bangkok: "we got to polish it... the text that is overlapping the things and the line is being drawn but the text is over the line... There should be a rubric for the final polishing to make sure that these sorts of obvious things are all polished and ironed out and the UI is actually being checked."

Method: top-1% rubric (hard gates first, then scored lines). It runs on every phone page and storyboard before the author sees it. His taps tune it (tuning-log.md beside this file).

## Gates (fail one = page is not shown to the author). Machine-checked by the kit's check
| Gate | What fails | How it is checked |
|---|---|---|
| G0 | Not built from the house kit (the author 2 Dec 21:11: the regression to a blank-page style) | marker meta atlas-house-kit, Young Serif + Atkinson Hyperlegible, drawn-in-place strokes |
| G1 | A drawn line runs through a label | samples each stroke and tests it against each label's inner box |
| G2 | A label sits on another label | label boxes overlap |
| G3 | A label is cut off by the edge of its drawing | label box outside the svg |
| G4 | A button (e.g. "draw again") covers a label | button box over svg text |
| G5 | The page scrolls sideways on a phone | scrollWidth > 390 px |
| G6 | A drawing takes longer than 3.5 s to finish | last delay + 1.1 s stroke time |

In the marketplace edition the kit's check runs these gates; a page built here is checked against them by eye. PASS is required before republish.

## Gates checked by eye (one screenshot per screen at 390 px, after drawings finish)
- G7 Nothing is mid-animation in the screenshot a person would see first (the hero drawing is complete within 3.5 s).
- G8 HTML labels and buttons never touch (e.g. replay button vs a label inside the drawing).
- G9 Every label in a drawing is readable at phone width (no text below about 9 px on screen).

## Scored 0 to 5
- **S1 Calm:** one idea per screen, nothing competing for the eye. 0 = cluttered; 5 = one picture, one line, one button.
- **S2 Drawn, not boxed:** ink strokes draw themselves and labels follow their stroke. 0 = static boxes; 5 = every label appears with the stroke it names.
- **S3 Thumb reach:** the one button sits in the bottom third, full width. 0 = hunt for it; 5 = always same place.
- **S4 Honest state:** the page never shows work as done that wasn't done (e.g. research: plan shown here, research done by Claude). 0 = fake progress; 5 = every animation matches something real.
- **S5 Every mark earns its place (the McKinsey filter).** the author, 6 Dec 16:00 Bangkok: "remember the importance of visuals and not wordiness. It is as much how you show information as much as what you show"; 16:03: "This is McKinsey filter (each thing on the slide needs to serve a purpose?)". Every word, line, colour, number and motion must answer: what does this tell him, or what does it let him do? If nothing, cut it. 0 = decoration and repeats; 5 = remove any one thing and the card loses meaning. Picture first; words only for what the picture cannot say. In Atlas the same idea is the deck-discipline line: sign-style content at McKinsey-grade discipline.
- **G-backed (gate in the kit's builder): every option is backed.** the author, 6 Dec 16:26: "Why would we put an option on there that there's not a single person that would vouch for? It doesn't really belong in there... the choices do need to be informed by something". On any card with a rubric, each option needs a believable person (Some or Close) or his own line pushing it up, or a fact in backs.<letter>. Otherwise cut it with cut:[...]; the rest are re-lettered A, B, C. The two sides of a clash stay in the picture, not as options.
- **S6 The picture fits the question (Dan Roam's six, Zelazny for charts).** the author, 6 Dec 16:34: "There must be some best visualisations out there... something that we could lean on... given that I'm visual." Who or what: a portrait (You, Send, FYI). How much: a chart (Score). Where: a map (Connect, who sees what). When: a timeline (Alert, Review, Done). How: a flowchart (Set-up, Action). Why: a multi-variable plot (Decide, Opportunity, Clash). Charts: message, then comparison (component, item, time series, frequency, correlation), then form (Zelazny, Say It With Charts). 0 = a picture that answers a different question; 5 = the picture type matches the card's question.

## Fix rule
Fix the drawing kit (helpers, spacing, speed), not one screen, so the fix holds on every page built from it.
