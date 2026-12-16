# House kit v1: patterns to copy

The approved looks, described by what to copy from each. The pages themselves are not in this kit. Where another kit file names `exemplars/<name>.html`, use the pattern with that name here.

A storyboard starts from `kit/storyboard/template.html`, which `kit/storyboard/build.js` fills from one content file. The template's own cards are a fictional sample: a build replaces the title, the header name, SLIDES, the plain-text article, the atlas-ring label and the trigger.

| Pattern | Use it for | What to copy |
|---|---|---|
| audit-storyboard | any storyboard | Top bar, swipe slides, Yes / Change taps, a closing card, and a plain-text article kept in step with the slides. |
| free-page | a public page walked one step at a time | One idea per step and one big button within thumb reach. |
| bi-studio-storyboard | a storyboard that explains a product | Its slide shapes. Add place memory, the closing review and part colours (START-PACK 9 to 12). |
| decide-by-storyboard | any storyboard that asks for a choice | A one-line quote of the person's own words, the teal "Did you know?" box (`.dyk`), one question line (`.q`), then the answers as 2x2 hand-drawn tiles (`.tap.picks`): A to C drawn, D a pen for their own words, and an "our pick" badge. |
| card-kinds-storyboard | every storyboard | A top band on every card with its kind and mark: DECIDE (red seal, the only kind with the seal, "DECIDE · YOUR BALL"), LEARN (teal, bulb), USE (blue, key), DONE (green, tick), FYI (grey, eye). Drawn by `KindBand` in `card-kinds.js`. |

Drawings keep their labels at least 8.5px tall at phone size, inside their shapes (check.js G7 and G8).

## Stamp on every page built from the kit

`<meta name="atlas-house-kit" content="v1">`, on line 2 beside the title. The template carries it. check.js G0 fails any page without it.

## Adding a pattern

Describe what to copy, in words. Leave out page links, version ids, scheduled task ids, approval times and anything a real person answered: this kit is public.
