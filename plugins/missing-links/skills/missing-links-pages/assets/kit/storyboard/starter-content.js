// Starter content for a new storyboard. Fill in, then: node kit/storyboard/build.js build <this file> <out.html>
// Rules every card must meet are in the storyboard skill and kit/house-kit/DECISION-CARD.md (current v2.4).
// Drawing helpers from the template: svg(viewBox, inner, altText), B box, T text, P path, O circle, AR arrow, RP replay;
// times are seconds after the card opens (all ink done by 3.5 s). Colours p0..p6 / c0..c6 = part colours.
module.exports={
 title:'Name of the page as his card shows it',
 header:'Short name',             // top bar, two or three words
 key:'short-unique-key',           // one page per topic: the key names the topic (pages.json)
 artifact:null,                    // set by 'build.js published' after the first publish; every later version goes to this URL
 version:1, orders:[],             // past work orders (moved here by 'build.js next' after he accepts a receipt)
 receipt:null,                     // once built: {at, items:[{id,t,built,go or link}]}; the closing card becomes the receipt
 trigger:null,                     // this page's own poke-only scheduled task (SEND.md); check.js fails until set
 round:1, roundFrom:null, redone:{},
 voice:{voice:'buttery',rate:1},  // read aloud by the speaker in the top bar; a card may add say:'what to read'
 news:{id:'learn1',ver:'r1',say:'Round 1: one line saying what is new'},
 slides:`
{id:'learn1',kind:'learn',tie:{why:'Card 2 asks you to pick X; without this, its three options look the same.',now:'You asked for it at 09:19Z, and card 2 is blocking the build.',sure:'How sure we are.',ifwrong:'What we would see if it is wrong, and what we would do.'},
 eb:'Learn',t:'One idea, in a few words.',
 why:'One line of teaching.',
 deep:'The longer reasons, behind Go deeper.',
 aha:{who:'we',bridge:'backend/bridges/REPLACE.json',/* or his_words:'...' ; gap:true when the bridge file has a gap (shows as a question) */links:['the first thing','the second thing'],saw:'Card 3 of "ANOTHER PAGE" and this card both ask the same thing: say what it is.',worth:'what it could lead to, in one line',go:'decide1'},  // optional, only when it is a real new connection
 sources:[{t:'Where this idea comes from',where:'Atlas',date:'3 Dec',show:'The exact sentence that backs the claim on this card.',link:'https://claude.ai/artifact/REPLACE#the-passage'},{t:'The card it feeds',go:'decide1'}],
 t2:'Shown when the screen opens wider (open Fold): one more useful line.',t3:'Shown on the widest screens: the source, with its date.',
 full:()=>\`<div class="mapbox">\${svg('0 0 360 150',B(40,30,120,80,0,'p1')+T(100,74,'before',.3,{z:11})+AR(170,70,200,.8)+B(210,30,120,80,1,'p6')+T(270,74,'after',1.3,{z:11}),'Before, an arrow, after')}\${RP}</div>\`},

{id:'decide1',kind:'decide',whydo:{why:'You said "THEIR WORDS" (date): name the job it unblocks and since when.',ifdrop:'What actually happens if we drop it.',gain:'The gain.'},
 eb:'Your call · small, easy to undo',t:'Verb-first question, about twelve words?',
 why:'One line of context.',
 deep:'More, one tap away.',
 sources:[{t:'The research behind the options',where:'web',date:'3 Dec',rows:[['Option','Result'],['A','what was measured'],['B','what was measured']],link:'https://claude.ai/artifact/REPLACE#results'}],
 t2:'Wider screen: what each option costs.',t3:'Widest: where this decision is used next.',
 full:()=>\`<div class="mapbox">\${svg('0 0 360 120',B(20,20,100,70,0,'p1')+B(130,20,100,70,.2,'p3')+B(240,20,100,70,.4,'p6'),'Three options drawn as boxes')}\${RP}</div>\`,
 choices:[
  ['A','First option',()=>B(42,14,36,36,0,'p1')],
  ['B','Second option',()=>B(42,14,36,36,0,'p3')],
  ['C','Third option',()=>B(42,14,36,36,0,'p6')]],
 rec:'A',why_rec:'why our pick, in one line.'},

{id:'signoff',kind:'decide',eb:'Your call',t:'Did this land?',final:true}`,
 article:`
<h2>Page name. Plain text</h2>
<p>Date. Round 1. Sources: his words with times.</p>
<section><h3>One idea</h3><p>Plain text of card 1.</p></section>
<section><h3>Question</h3><p>A, B, C, D own words.</p></section>
<section><h3>Did this land?</h3></section>
`};
