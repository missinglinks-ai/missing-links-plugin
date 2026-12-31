# Storyboard builder: a new storyboard in one file and one command

The author, 3 Dec 2026 08:36Z: "we're storyboarding this over and over again... This seems like a storyboard skill with rubrics because we do it... We should be able to do it with low latency?"

Why it was slow: in two days we built about 25 storyboards. Each thread read about 45 KB of rules, copied a 40 to 60 KB approved page that was often on an older decision card (house-kit exemplars are from 2 Dec), then retrofitted versions by hand and ran four checks one at a time.

Now:
1. `node kit/storyboard/build.js new working/kit/<topic>/content.js`
2. Fill in the content only: title, header, key, trigger, news, SLIDES, plain-text article.
3. `node kit/storyboard/build.js build working/kit/<topic>/content.js working/kit/<topic>/<page>.html` builds from `template.html` and runs the polish check and the fit check in one go (about 20 s for a board of 3 cards, two minutes for one of 30). BUILD PASS is required.
4. Publish per kit/house-kit/SEND.md, then run said-check.js on the message.

`template.html` = the page shell on the current decision card (v2.4), filled with a fictional sample. When the decision card moves to a new version, refresh `template.html` from the first page built on it, put the fictional sample back (title, header, article, SLIDES, the atlas-ring label with `trigger:null`, ROUND_FROM, REDONE, and the place key and news), and check it with `node build.js extract template.html /tmp/c.js && node build.js build /tmp/c.js /tmp/rt.html`; the build is expected to fail the depth gate only. Every page after that gets the new version for free.
`extract` also pulls the content out of any existing storyboard, to move it onto the current kit.
The rules each card must meet: the storyboard skill, kit/house-kit/DECISION-CARD.md, polish-rubric.md.

## One page per topic, versioned (the author 3 Dec 2026 08:56Z)
"Yeah I like it and then we go on to the next version on the same artefact, is that right, so that we have actual provenance of the various job orders and linked outcomes in one versioned artefact?"
- The content `key` names the topic. After the first publish: `node build.js published <content.js> <artifact url>` records it in `pages.json`.
- Every later job on that topic publishes to the same artifact URL. `build` FAILS if `artifact` is not that URL, or if any past work order is missing from `orders`.
- Built: set `receipt` ({at, items:[{id,t,built,go or link}]}) and rebuild; the closing card becomes the receipt.
- He accepts: `node build.js next <content.js>` moves the receipt into `orders` (kept on a "Past work orders" card, newest first), bumps `version`, starts round 1. Write the new job, build, publish to the same URL. The page carries `<meta name="atlas-page-version">`.

## Voice on every card (the author 3 Dec 09:19Z: "At least I should be able to hear the things in voice, right? Right now there's no voiceover in any of the cards")
Every built page has a speaker in the top bar (voice.js, inlined by build). One tap and the card is read aloud, then each card as he arrives; tap again for quiet. On the Claude phone apps, Safari and Firefox the platform draws its own sound button in that slot and we follow it. A Claude voice needs `tts:{}` in the publish capabilities (SEND.md; send-check.js fails without it). Without a Claude voice the device voice reads; with neither, the speaker hides. Optional per card: `say:'what to read'`. Per page: `voice:{voice:'buttery',rate:1}` in content.js (his voice pick is still open; buttery is the default).

## Deeper, sourced, polished (the author 3 Dec 10:05Z: "we should actually go very deep, much deeper. For example why here, why now?... an interactive bibliography that you can just click and then it'll basically take you there")
- build FAILS on depth before any page is made: every Learn card needs `tie.why` (12+ words) and `tie.now` (8+ words); every Decide card's `whydo.why` 12+ words. Each must name something real: his words in quotes, a time or date, or the card it feeds. Stock lines ("every card after this builds on it", "sets the stage"...) fail.
- Every Learn card (and any card with `deep`) needs `sources:[{t, where, date, link:'https://...' or go:'<slide id>'}]`. "Go deeper · N sources" shows one tappable row per source (Open › / Go ›). (10:57Z) No separate Library card: the author on it at 10:52Z, "I have no idea what the screen means". Each card's "Go deeper · where this comes from" says "Tap Open to read the source itself", and a source used elsewhere shows "Also on card N". Any card the builder adds must say in plain words what it is and what a tap does, or the build fails.
- WHY NOW sits behind the tap with how sure / what if wrong, so the board stays at 45 words.
- Polish gates added to check.js: G14 nothing floats over a button (the "New:" note now sits inside the card), G15 arrowheads point the way the arrow travels (AR draws either way), G16 a label keeps air from the lines around it.
- The template's sample cards do not carry the depth fields, so `extract` + `build` of it fails the depth gate only, on purpose.

## Aha moment (the author 3 Dec 11:10Z: "another one would be an "aha moment" where we both noticed something or you noticed something... "Aha, I didn't actually see this connection." It might be an "area worth discovering"")
Optional on any card, beside Did you know: `aha:{who:'we'|'you'|'I', links:['A','B'], saw:'the connection', worth:'area worth discovering', go or link}`. Shows as a gold "Aha moment · A ↔ B" one tap away; read aloud by the speaker. The build fails filler: two different things linked, saw 10+ words naming something real (his words, a time, a card), no "it turns out / interesting".
- (13:05Z) An aha must cite where it came from: `bridge:'backend/bridges/<file>.json'` (a real result of a bridge finder) or `his_words:'<quote, time>'` when he noticed it or we noticed it together. A bridge with a gap is `gap:true` and shows as "Worth asking", a question not a finding. "Explore this pair ›" sends the pair back (kind 'aha candidate') to the person's Claude.
- (13:15Z) his_words must be byte-equal to a line in his own log: the thread reads that one part from the person's own log (2026-12-DD-HHMM.md) into its own scratch folder, never project files (the log holds private words), and runs `build ... --log <that file>`. His log is the only source; pages made for anyone else never are. Quotes on fenced subjects fail.
- (23:35Z) Exact passage, per the author 23:30Z: "Outside link needs to lead to the information directly linked to the claim". The build fails a source linking to a site's front door, and any linked source without `show` (the exact passage) or `rows` (the exact result) for its Read button. Internal `go` sources are fine as they are.

## Teaching voice (4 Dec 2026, voice.js v3)
The author 02:54Z: "This is a blackboard and the voice teaches while it draws."
1. On a card, write `teach:[['what the teacher says', upto], ...]` in drawing order. `upto` = the `--d` time of the last stroke that line draws (null on the last line = the rest). Cards with no `teach` are read from their text.
2. `node build.js build content.js page.html`
With sound on, each card's strokes wait and draw as their line is spoken by the speaker in the top bar.
Recorded voice (12 Dec 2026): the scripts that recorded a voice file for each card are no longer part of this kit. `voice.js` still plays recordings a page already carries (`window.STORY_AUDIO`, files at `voice/<card>.mp3`), and each recording carries a fingerprint of its card's words: once a card's words change, that card's recording switches off. The card is then read by the live voice where the viewer has one (a browser); inside the Claude phone apps, where pages get no live voice, a tap on the speaker says so in one line. A copy made as a NEW artifact keeps its recordings only if its files are copied too (Artifact publish files {"voice/x.mp3":{"artifact":"<source url>","path":"voice/x.mp3"}}).

## The one decide card (the default from 9 Dec 2026)
Every decide card with a `rubric` uses Rubric v4 (`rubric4.part.js`, which build.js inlines together with `ml-engine-v2.1.js`):
- Choices: with `preview`, a swipe strip, each choice's result full size above its row (gain and give); tap the row to pick. `rowsOnly:true` keeps the old See-it rows. A preview is markup that can draw, 40 characters of it or more. The build refuses a function, a sentence, and markup with no svg, img or table and no plain tag (a div, a p, a span, a heading, a list and the like) with a style or a class. No other kind of tag counts, such as a source or a template: put what draws in another way into a div with a class. Nothing after a script, a template or a math counts either, so put the drawing before them. It reads the text and does not render it, so it cannot tell whether the drawing shows: look at the page as well.
- Before the pick each choice says whose principle backs it; after the pick, the chance in words, where the voices lean, the sealed guess opened (`ml.seal.forecast` or `forecast`) and Change my pick. Numbers only behind "Show the working".
- Voices show their principle word for word, with thumbs and tuning by sentence ("What do you make of these voices?").
- `ml:{have,goal,link,closed,by}` adds the missing-link picture under the choices.
- Build gate: every choice needs at least one voice (a person or `you`) with lean +1 on it, or the build fails.
- `compose.js` builds a storyboard from cards on other pages (recipe of 'path#id>newId' refs); `kinds.part.js` draws the 15 kinds.
For example, `cards: ['pages/content.js#intro>opening']` takes the intro card from a file relative to the recipe and renames it opening.
