# Send must work on every page (house kit v1, 3 Dec 2026)

The author, 3 Dec 2026 03:15Z: "I can't send messages from within the artefact. That's very poor design. This is one of those things where I say it once and then now I have to say it over and over again."
Same failure on 2 Dec 23:59Z (Video Storyboards v1: "not sending in artifact").

**Cause both times:** the page showed Send, but the publish did not declare the trigger fallback (`mcp`), or the page had no trigger id (`trigger:null`). The comment hop alone is not reliable on his phone, so the tap was only saved, never delivered.

## The four steps, every page, every publish
1. **Your own scheduled task.** `create_trigger` (poke-only, no schedule, bound to your own session), prompt: "the author tapped on <page>. Read the fired text and the page db (review, taps), act, reply in the thread." Never reuse another thread's trigger id. The template starts with `trigger:null`.
2. **Wire it.** `AtlasRing.config({label:'<page>', trigger:'trig_<yours>'})`. check.js G0 fails `trigger:null` or a missing trigger.
3. **Publish with exactly these capabilities** on the first publish (later publishes carry them forward):
   ```json
   {"comments":{},"db":{},"user":{},"tts":{},"assets":{},"mcp":{"servers":[{"server":"Claude Code Remote","tools":["fire_trigger"]}]}}
   ```
   `tts` (added 3 Dec 09:30Z) lets every card be heard in a Claude voice (kit/storyboard/voice.js; the author 09:19Z "At least I should be able to hear the things in voice").
   ```
   ```
4. **Post-publish check.** `Artifact read` the URL (no path), copy the JSON inside `<artifact-stored-declaration>`, then run
   `node /mnt/project-files/kit/house-kit/send-check.js <file> '<that JSON>'`. PASS is required before the author is told about the page. Republishing another thread's page is not allowed: tell its thread instead.

Optional fifth: tap one Yes yourself in a Playwright run is not possible (no claude.use outside claude.ai), so the receipt line on the page ("✓ Claude has it") is the live proof on the author's first tap. If he ever sees "Saved... Claude was not reached", treat it as this failure.


## Note on every screen (the author 4 Dec 01:00Z)
"I should also be able to comment on all of the screens ... I should be able to attach screenshots." Paste kit/house-kit/screen-note.js inline after atlas-ring.js and call `ScreenNote.init()` once. It puts a small "✎ Note" button on every screen: words plus a screenshot (pick, take or paste), rung to the owning thread as AtlasRing kind 'note' with the screen id and picture url. Needs `assets:{}` in capabilities for the picture (owner/editors); words work without it. Since 4 Dec 01:10Z the storyboard template (kit/storyboard/template.html) carries it already, as an inline button at the foot of each screen (never floating); check.js leaves its words out of the 45-word count. If the publish warns the page references "assets" it does not declare, add `"assets":{}` to your capabilities so the screenshot button shows. Live: The Day's Ledger v25.

## Classic mode: a classic claude.ai project (4 Dec 2026)
Use it when the page lives in a **classic claude.ai project**: there is no session to bind a scheduled task to, so there is no trigger id. There the only road to Claude is a comment, and on his phone the Claude app leaves the page after every comment, so a page that sends each tap never gets him past the first card. In a session project (one where you can `create_trigger`), keep the four steps above and do not use classic mode.

What the page does in classic mode (atlas-ring v2): every tap before the closing one is kept in the page's record (db `taps`, `held:true`) and nothing is sent; the card says "Kept on this page · 21:40. Nothing is sent yet: it all goes to Claude in one message when you tap the last card." The closing tap sends ONE comment with every kept tap listed, oldest first, and says "✓ Claude has it · 21:52 · with your 4 earlier taps". If the comment road is missing or not available, the closing tap is saved only and the page says "Saved 21:52. Claude was not reached: tap the last card again, or say it in the chat." (nothing checks the record later in a classic project, so it never promises a later read), and the kept taps ride with the next closing tap that does reach Claude. Kept taps survive a reload (they are read back from db `taps`).

How to declare it:
1. Storyboards (build.js): in content.js set `trigger: null, classic: true`. The build writes `AtlasRing.config({label:'<title>',trigger:null,classic:true});` and the template's closing button already passes `close:true`.
2. Hand-built pages: paste atlas-ring v2 (kit/atlas-ring/atlas-ring.js) and write
   ```js
   AtlasRing.config({label:'<page name>', classic:true});
   ```
   and pass `close:true` on the closing tap: `AtlasRing.send({kind:'approve', text:words, data:{...}, el:btn, statusEl:st, close:true})`. Kinds `approve`, `next-round`, `accept` and `question` count as closing even without it.
3. Publish with `{"comments":{},"db":{},"user":{},"tts":{},"assets":{}}` (no `mcp` needed). `send-check.js` passes a classic page without `fire_trigger`.

check.js G0 passes a page with `classic:true` and no trigger; it still fails a page with neither ("Send not wired"), a page with both ("Send wired two ways"), and `classic:true` with the old v1 ring pasted (v1 ignores the flag and sends every tap). With a trigger id set, the ring behaves exactly as v1.
