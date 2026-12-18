# The design system stylesheet

The components' stylesheet. Put it in a page's `<style>` after the tokens.

```css
/* Missing Links: base type and components. Colours, type steps, spacing, radius and shadow are tokens (tokens.json).
   Line heights and motion are not token families, so they are declared here. */
:root { --lh-tight: 1.15; --lh-body: 1.55; --ink-in: 900ms cubic-bezier(.4, 0, .2, 1); --fade-in: 400ms ease-out; --press: 120ms ease-out; --draw-budget: 3.5s; }
:root, [data-theme="light"] { color-scheme: light; }
[data-theme="dark"] { color-scheme: dark; }

/* ---------- Base type, for any brand ---------- */
html { background: var(--bg); color: var(--ink); }
body { font: var(--step-body)/var(--lh-body) var(--font-text); -webkit-font-smoothing: antialiased; }
h1, h2, h3, .display { font-family: var(--font-display); font-weight: 400; line-height: var(--lh-tight); letter-spacing: -.015em; text-wrap: balance; }
h1 { font-size: var(--step-h1); }
h2 { font-size: var(--step-h2); }
h3 { font-size: var(--step-h3); }
.hero { font-size: var(--step-hero); letter-spacing: -.02em; line-height: 1.04; }
.lede { font-size: 19px; color: var(--ink2); max-width: 32em; }
.small { font-size: var(--step-small); color: var(--ink2); }
.eyebrow { font: 700 12px/1.2 var(--font-text); letter-spacing: .08em; text-transform: uppercase; color: var(--ink2); }

/* ============================================================
   Brand Design System: components.css
   Every component reads only the semantic tokens from
   colors_and_type.css, so it re-skins with the brand.
   Phone first: one idea per screen, the main button in thumb reach.
   ============================================================ */

*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); }
:focus-visible { outline: 3px solid var(--seal); outline-offset: 2px; }

/* ---------- Top band ---------- */
.topband { display: flex; align-items: center; gap: var(--space-3); padding: 10px 16px; background: var(--band); color: var(--band-ink); }
.topband .name { font: 400 19px/1 var(--font-display); }
.topband .meta { margin-left: auto; font-size: 13px; color: var(--band-ink2); }
.mark { width: 44px; height: 22px; flex: none; }

/* ---------- Buttons ---------- */
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: var(--tap-min); padding: 0 22px; border: 0; border-radius: var(--radius-chip); font: 700 16px/1 var(--font-text); cursor: pointer; text-decoration: none; background: var(--ink); color: var(--on-ink); transition: transform var(--press); white-space: nowrap; }
.btn:active { transform: scale(.98); }
.btn.line { background: transparent; color: var(--ink); box-shadow: inset 0 0 0 2px var(--ink); min-height: 44px; padding: 0 16px; }
.btn.seal { background: var(--seal); color: var(--on-fill); }
.btn.ok { background: var(--ok); color: var(--on-fill); }
.btn.quiet { background: transparent; color: var(--ink2); min-height: 40px; padding: 0 10px; text-decoration: underline; text-underline-offset: 3px; }
.btn.block { width: 100%; }
.btn[disabled] { opacity: .45; cursor: not-allowed; }

/* ---------- Chips and badges ---------- */
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: var(--radius-chip); font: 700 12px/1.4 var(--font-text); border: 1.5px solid var(--rule); color: var(--ink2); background: var(--card); }
.chip.ours { background: var(--gold); border-color: var(--gold); color: var(--on-fill); }
.chip.good { background: var(--c1); border-color: var(--c1); color: var(--on-fill); }
.chip.strong { background: var(--ok); border-color: var(--ok); color: var(--on-fill); }
.chip.seal { color: var(--seal); border-color: var(--seal); background: transparent; }

/* ---------- Fields ---------- */
.fld { width: 100%; min-height: var(--tap-min); padding: 12px 14px; border: 2px solid var(--rule); border-radius: var(--radius-sm); background: var(--card); color: var(--ink); font: 16px/1.4 var(--font-text); }
.fld:focus { border-color: var(--ink); outline: none; }
.label { display: block; margin: 0 0 6px; font: 700 14px/1.3 var(--font-text); }
.hint { margin: 6px 0 0; font-size: 13px; color: var(--ink2); }

/* ---------- Card ---------- */
.card { position: relative; display: grid; align-content: start; align-items: start; gap: 10px; padding: 16px; border-radius: var(--radius-lg); background: var(--card); border: 1px solid var(--rule); box-shadow: var(--shadow); }
.card h3 { margin: 0; }
.card .eyebrow { margin: 0; }

/* ---------- Kind band: the first line of every card ---------- */
.kband { display: flex; align-items: center; gap: 6px; width: max-content; margin: 0; padding: 4px 10px; border-radius: var(--radius-chip); font: 700 var(--step-band)/1 var(--font-text); letter-spacing: .09em; text-transform: uppercase; color: var(--kc); background: color-mix(in srgb, var(--kc) 12%, transparent); border: 1.5px solid var(--kc); }
.kband svg { width: 15px; height: 15px; fill: none; stroke: var(--kc); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.kband.decide { --kc: var(--seal); }
.kband.thrown { --kc: var(--c1); }
.kband.learn  { --kc: var(--c3); }
.kband.use    { --kc: var(--c1); }
.kband.done   { --kc: var(--c6); }
.kband.fyi    { --kc: var(--ink2); }
.kband.alert  { --kc: var(--c4); }
.kband.score  { --kc: var(--c5); }
.kband.clash  { --kc: var(--c2); }
.kband.opportunity { --kc: var(--c0); }

/* ---------- Decide card parts ---------- */
.why { margin: 0; padding: 8px 12px; border-left: 3px solid var(--ink2); font-size: 14px; color: var(--ink2); }
.why b { color: var(--ink); }
.said { margin: 0; font: 400 17px/1.35 var(--font-display); color: var(--ink); }
.said::before { content: "\201C"; color: var(--c0); }
.said::after { content: "\201D"; color: var(--c0); }
.dyk { display: grid; gap: 4px; padding: 10px 12px; border-radius: var(--radius-md); background: color-mix(in srgb, var(--c3) 12%, var(--card)); border: 1.5px solid var(--c3); }
.dyk .dykh { display: flex; align-items: center; gap: 6px; font: 400 15px/1.2 var(--font-display); color: var(--c3); }
.dyk p { margin: 0; font-size: 14px; line-height: 1.45; }
.q { margin: 4px 0 0; font: 400 var(--step-q)/1.2 var(--font-display); text-wrap: balance; }

.tiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.tile { position: relative; display: grid; gap: 4px; justify-items: center; align-content: start; min-height: 112px; padding: 10px 8px; border-radius: 16px; border: 1.5px solid var(--rule); background: var(--card); color: var(--ink); font: 700 13px/1.25 var(--font-text); text-align: center; cursor: pointer; }
.tile svg { width: 100%; max-width: 120px; height: 56px; }
.tile .k { color: var(--ink2); margin-right: 2px; }
.tile.rec { border: 2px solid var(--ok); }
.tile .badge { position: absolute; top: 6px; right: 8px; font: 700 9.5px var(--font-text); letter-spacing: .06em; text-transform: uppercase; color: var(--ok); }
.tile.on { background: color-mix(in srgb, var(--ok) 16%, var(--card)); border-color: var(--ok); }
.tile.own { border-style: dashed; }

.more { font-size: 14px; color: var(--ink2); }
.more summary { cursor: pointer; font-weight: 700; color: var(--ink); }

/* Backed by: believable voices and one principle */
.rubric { display: grid; gap: 6px; padding: 10px 12px; border-radius: var(--radius-md); background: var(--wash); font-size: 13.5px; }
.rubric .voice { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; }
.rubric .bar { height: 6px; border-radius: 3px; background: var(--rule); overflow: hidden; }
.rubric .bar i { display: block; height: 100%; background: var(--ink); }
.rubric .principle { font-style: italic; color: var(--ink2); }

/* The missing link: which of the six, and how we know it closed */
.gap { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border-radius: var(--radius-md); border: 1.5px dashed var(--seal); background: color-mix(in srgb, var(--seal) 7%, transparent); font-size: 13.5px; }
.gap svg { width: 40px; height: 20px; flex: none; }
.gap b { color: var(--seal); }

/* Sealed guess: our guess of their pick, closed until they tap */
.sealed { display: inline-flex; align-items: center; gap: 6px; font: 700 12px/1 var(--font-text); color: var(--ink2); }
.sealed .wax { width: 14px; height: 14px; border-radius: 50%; background: var(--seal); box-shadow: inset 0 0 0 3px color-mix(in srgb, var(--seal) 60%, #000); }

/* Changed because you said: on a reworked card in the next round */
.moved { margin: 0; padding: 6px 10px; border-radius: 10px; font-size: 13px; border: 1.5px dashed var(--c4); background: color-mix(in srgb, var(--c4) 9%, transparent); }
.moved b { color: var(--c4); }

/* ---------- Parts in a drawing ---------- */
.part { border: 2px solid var(--pc, var(--ink)); background: color-mix(in srgb, var(--pc, var(--ink)) 13%, transparent); border-radius: 12px; }
.draw path, .draw line, .draw circle, .draw rect, .draw polyline { fill: none; stroke: var(--pc, var(--ink)); stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
.draw .fill { fill: color-mix(in srgb, var(--pc, var(--ink)) 13%, transparent); }
.draw text { fill: var(--ink); font: 700 11px var(--font-text); stroke: none; }
.inks path, .inks line, .inks circle, .inks rect, .inks polyline { stroke-dasharray: 400; stroke-dashoffset: 400; animation: ink var(--ink-in) forwards; animation-delay: var(--d, 0ms); }
.inks text { opacity: 0; animation: fade var(--fade-in) forwards; animation-delay: var(--d, 0ms); }
@keyframes ink { to { stroke-dashoffset: 0; } }
@keyframes fade { to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .inks * { animation: none !important; stroke-dashoffset: 0 !important; opacity: 1 !important; } }

/* ---------- Receipt: closes a job ---------- */
.receipt { position: relative; overflow: hidden; padding: 18px 16px 16px; background: var(--card); border: 1.5px solid var(--rule); border-radius: 6px; box-shadow: var(--shadow); font-size: 14px; }
.receipt::before { content: "RECEIPT"; position: absolute; inset: 40% -10% auto; text-align: center; transform: rotate(-18deg); font: 400 64px/1 var(--font-display); color: color-mix(in srgb, var(--ink) 6%, transparent); pointer-events: none; }
.receipt .head { display: flex; align-items: baseline; gap: 8px; font: 700 12px/1 var(--font-text); letter-spacing: .12em; }
.receipt .head s { color: var(--ink2); }
.receipt .stamp { position: absolute; top: 14px; right: 12px; padding: 4px 8px; border: 2.5px solid var(--ok); border-radius: 6px; color: var(--ok); font: 700 13px/1 var(--font-text); letter-spacing: .12em; transform: rotate(6deg); }
.receipt .line { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; padding: 10px 0; border-bottom: 1px dashed var(--rule); }
.receipt .line small { display: block; color: var(--ok); font-weight: 700; letter-spacing: .04em; }
.receipt .cost { display: flex; justify-content: space-between; padding-top: 10px; color: var(--ink2); }

/* ---------- Storyboard deck ---------- */
.deck { display: grid; grid-auto-flow: column; grid-auto-columns: min(100%, 420px); gap: 14px; overflow-x: auto; scroll-snap-type: x mandatory; padding: 4px 2px 12px; scrollbar-width: none; }
.deck::-webkit-scrollbar { display: none; }
.deck > * { scroll-snap-align: start; }
.dots { display: flex; gap: 6px; }
.dots i { width: 8px; height: 8px; border-radius: 50%; background: var(--rule); }
.dots i.on { background: var(--ink); }
.dots i.decide { box-shadow: 0 0 0 2px var(--seal); }

/* ---------- Bottom tab bar (phone) ---------- */
.tabbar { position: sticky; bottom: 0; display: grid; grid-template-columns: repeat(var(--tabs, 4), 1fr); background: var(--card); border-top: 1.5px solid var(--rule); }
.tabbar button { min-height: 52px; border: 0; background: none; color: var(--ink2); font: 700 12px var(--font-text); cursor: pointer; }
.tabbar button[aria-selected="true"] { color: var(--ink); box-shadow: inset 0 3px 0 var(--seal); }

/* ---------- The fifteen kinds (boot pack r5, section 11): the kinds the earlier set had no class for ---------- */
.kband.missing-link, .kband.action, .kband.send, .kband.connect { --kc: var(--seal); }
.kband.review { --kc: var(--c2); }
.kband.set-up { --kc: var(--c1); }
.kband.you { --kc: var(--c3); }

```
