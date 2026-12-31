// Storyboard builder (kit/storyboard). The author 3 Dec 2026 08:36Z: "we're storyboarding this over and over again...
// This seems like a storyboard skill with rubrics because we do it... We should be able to do it with low latency?"
// A new storyboard = one content file + one command. Everything else (look, cards v2.4, close/receipt, ring, place, fit)
// comes from template.html, the newest page on the current decision card. Then every check runs in one go.
//
//   node build.js new <content.js>                 write a starter content file
//   node build.js extract <page.html> <content.js> pull the content out of an existing storyboard
//   node build.js build <content.js> <out.html> [--log <log part or folder>]   build, then run check.js deck + fit-check
//     --log: his Drive log part (2026-12-DD-HHMM.md) read into YOUR scratch folder, for a his_words aha; never copied to project files
//
// ONE PAGE PER TOPIC, VERSIONED (the author 3 Dec 08:56Z: "we go on to the next version on the same artefact... so that we have actual
// provenance of the various job orders and linked outcomes in one versioned artefact"). pages.json maps each key to its artifact URL.
// build FAILS if the key already has a page and content.artifact is not that URL, or if a past work order is missing from content.orders.
//   node build.js published <content.js> <artifact url>   record the URL after the first publish (writes artifact + version back)
//   node build.js next <content.js>                        after he accepts a receipt: receipt -> orders, version+1, round 1
// content.js exports: {title, header (short top-bar name), key, artifact, version, orders, receipt, trigger, round, roundFrom, redone, news, slides, article}
//   slides  = the JS text inside SLIDES=[ ... ] (objects as in the exemplars: id, kind, eb, t, why, tie, whydo, tiles, rec...)
//   article = HTML inside <article id="plain-text"> (plain text of every slide, for Atlas readers)
//   news    = {id, ver, say, el} or null; trigger = this page's own poke-only scheduled task id (SEND.md)
//   classic = true for a classic claude.ai project (no scheduled task): taps are kept, one comment at the closing tap (SEND.md, classic mode). Set trigger OR classic, never both.
const fs=require('fs'),path=require('path'),{execFileSync}=require('child_process');
const KIT=path.resolve(__dirname,'..'),T=fs.readFileSync(path.join(__dirname,'template.html'),'utf8');
const RX={
  title:/<title>[^<]*<\/title>/,
  header:/<h1>[^<]*<\/h1>/,
  article:/(<article id="plain-text"[^>]*>)([\s\S]*?)(<\/article>)/,
  ring:/AtlasRing\.config\(\{[^}]*\}\);/,
  slides:/const SLIDES=\[([\s\S]*?)\n\];\n/,
  roundFrom:/const ROUND_FROM=[^;\n]*;/,
  redone:/const REDONE=[^;\n]*;/,
  place:/AtlasPlace\.init\(\{deck,dots,ids:SLIDES\.map\(s=>s\.id\),key:'[^']*',news:[^\n]*\);/,
  round:/round:\d+/g,
};
const REG=path.join(__dirname,'pages.json');
const reg=()=>{try{return JSON.parse(fs.readFileSync(REG,'utf8'))}catch(e){return {}}};
const saveReg=r=>fs.writeFileSync(REG,JSON.stringify(r,null,1)+'\n');
const saveContent=(f,c)=>fs.writeFileSync(f,'module.exports='+JSON.stringify(c,null,1)+';\n');
// DEPTH (the author 3 Dec 10:05Z: "we should actually go very deep, much deeper. For example why here, why now? It's a good question but I don't think we're answering it properly")
// Every why line names something real: his words in quotes, a time or date, or the card/decision it feeds; never a stock phrase.
function cutChoices(s){if(!s||!Array.isArray(s.cut)||!s.choices)return;const keep=s.choices.filter(c=>!s.cut.includes(c[0])),map={};keep.forEach((c,i)=>{map[c[0]]=String.fromCharCode(65+i)});const rk=o=>{if(!o||typeof o!=='object')return o;const n={};for(const k in o){if(map[k])n[map[k]]=o[k];else if(!/^[A-Z]$/.test(k))n[k]=o[k]}return n};s.choices=keep.map(c=>[map[c[0]],...c.slice(1)]);for(const f of ['trade','orders','preview','backs'])if(s[f])s[f]=rk(s[f]);if(s.rec)s.rec=map[s.rec]||s.rec;if(s.rubric){for(const p of s.rubric.people||[])p.lean=rk(p.lean);if(s.rubric.you)s.rubric.you.lean=rk(s.rubric.you.lean)}s.cutFrom=s.cut;delete s.cut}
// A PICTURE, NOT CODE AND NOT A SENTENCE: a choice's preview is markup that can draw, so it holds an svg, an img, a table, or one of the PLAIN tags below with
// a style or a class that is not blank. Those are the tags that hold a page's text and boxes. No other kind of tag counts, whatever its class: a browser
// shows nothing for a source, a meta or a template, and drops a row or a cell that has no table around it. What draws in another way goes into a div with a
// class. The text is split into tags the way a browser splits it (the HTML standard, "Tokenization"): a comment, a doctype and an end tag are passed over
// whole; a value ends at its own quote, or without quotes at the next white space or >, so <p title= class=row> has a title and no class; of two attributes
// with one name the first counts; a value of nothing but white space is blank, also where it is written as &#32; or &Tab;; what stands in a textarea, a style
// and the like is text. Nothing is read from a script, a template or a math on: a template is never drawn, where a script ends hangs on the comments in it,
// and a math can hold text that looks like tags (CDATA). So the drawing stands before them.
// This reads the text and does not render it: it cannot tell whether the drawing shows, for one where it is hidden. Look at the page as well.
const HOLDS_TEXT=/^(?:textarea|title|style|xmp|iframe|noembed|noframes|noscript)$/,STOPS=/^(?:plaintext|script|template|math)$/;
const BLANK=/^(?:[ \t\n\f\r]|&#(?:0*(?:9|1[023]|32)(?!\d)|[xX]0*(?:[9aAcCdD]|20)(?![\da-fA-F]));?|&(?:Tab|NewLine);)*$/;
const PLAIN=new RegExp('^(?:a|abbr|address|article|aside|b|bdi|bdo|blockquote|button|cite|code|data|dd|del|details|dfn|div|dl|dt|em|fieldset|figcaption|figure|'
  +'footer|h[1-6]|header|hgroup|hr|i|ins|kbd|label|legend|li|main|mark|menu|nav|ol|output|p|pre|q|rt|ruby|s|samp|search|section|small|span|strong|sub|'
  +'summary|sup|time|u|ul|var)$');
function canDraw(x){let i=0;const eat=re=>{re.lastIndex=i;const m=re.exec(x);if(m)i=re.lastIndex;return m};
  while((i=x.indexOf('<',i))>=0){
    if(eat(/<!--(?:-?>|[^]*?(?:--!?>|$))|<(?:[!?]|\/(?![a-z]))[^>]*>?/iy))continue;
    const tag=eat(/<(\/?)([a-z][^ \t\n\f\r\/>]*)/iy);if(!tag){i++;continue}
    const name=tag[2].toLowerCase(),has={};let a;
    while(a=eat(/[ \t\n\f\r\/]*([^ \t\n\f\r\/>][^ \t\n\f\r\/>=]*)(?:[ \t\n\f\r]*=[ \t\n\f\r]*(?:"([^"]*)(?:"|$)|'([^']*)(?:'|$)|([^ \t\n\f\r>]*)))?/y)){
      const k=a[1].toLowerCase();if((k==='style'||k==='class')&&!(k in has))has[k]=!BLANK.test(a[2]||a[3]||a[4]||'')}
    if(!eat(/[ \t\n\f\r\/]*>/y))return false;                  // the text ends inside the tag, so a browser drops it
    if(tag[1])continue;if(STOPS.test(name))return false;if(/^(?:svg|img|table)$/.test(name)||(has.style||has.class)&&PLAIN.test(name))return true;
    if(HOLDS_TEXT.test(name)){const end=new RegExp('</'+name+'(?=[ \\t\\n\\f\\r/>])','gi');end.lastIndex=i;const e=end.exec(x);if(!e)return false;i=e.index}}
  return false}
function depth(c){const f=[];let S;try{S=eval('(['+c.slides+'\n])')}catch(e){return ['slides do not parse: '+e.message]}
  S.forEach(cutChoices);
  const words=x=>String(x||'').split(/\s+/).filter(Boolean).length;
  const anchored=x=>/["“”‘’']|\b\d{1,2}:\d{2}Z?\b|\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b|\b(card|slide|step|round) \d+\b|\byou (said|asked|picked|tapped|wrote)\b/i.test(String(x||''));
  const stock=/builds? on (it|this)|sets? the stage|foundation for|important to understand|good to know|context for (the )?(rest|what follows)|everything (else )?(after|that follows)/i;
  const line=(id,label,x,min)=>{if(!x){f.push(`${id}: ${label} is missing`);return}if(stock.test(x))f.push(`${id}: ${label} is a stock phrase ("${x}"). Say what it changes in his work, here and now.`);
    else if(words(x)<min)f.push(`${id}: ${label} is too thin (${words(x)} words, need ${min}+): "${x}"`);else if(!anchored(x))f.push(`${id}: ${label} names nothing real (his words in quotes, a time or date, or the card it feeds): "${x}"`)};
  for(const s of S){if(!s||s.final)continue;
    if(s.ml)f.push(...require('./missinglink-unified.part.js').gate(s,words));
    /* EVERY CHOICE BACKED (the author 9 Dec 11:42: "if there's no choice backing it, then why was that a choice in the first place? It means the selection of choices wasn't done well"):
       on a card that weighs voices, each choice needs at least one voice (a person or his own words) whose principle points to it. Find the principle that genuinely backs it, or replace the choice. */
    if(s.rubric&&Array.isArray(s.choices)){const R=s.rubric,V=[...(R.people||[]),...(R.you?[R.you]:[])];for(const c of s.choices){const k=c[0];if(!V.some(v=>v&&v.lean&&+v.lean[k]>0))f.push(`${s.id}: choice ${k} ("${c[1]}") has no voice whose principle points to it. Either add the principle that genuinely backs it (word for word, with its source) or replace it with a real alternative.`)}}/* unified missing link card carries the method (9 Dec) */
    if(s.kind==='learn'||s.tie){line(s.id,'tie.why (why this, here)',s.tie&&s.tie.why,12);line(s.id,'tie.now (why now)',s.tie&&s.tie.now,8)}
    if(s.kind==='decide'&&s.whydo&&!s.whydo.unknown)line(s.id,'whydo.why',s.whydo.why,12);
    // TRADE-OFFS (the author 6 Dec 10:03: "You gain this, you lose this... a trade-off thing for each choice"): every choice on a decide card says what it gains and gives up.
    // ONE BLOCK (the author 6 Dec 10:30-10:32 taps: trade-offs on each choice and in one block, "I don't want to scroll anywhere"; undo plus what would change my mind; our pick hidden on big calls, "highly tunable")
    if(s.kind==='decide'&&s.choices){if(!s.stop||words(s.stop)<6)f.push(`${s.id}: needs stop:'what would change our mind' (6+ words), shown under the choices`);
      // SIX STEPS AND HIS PRINCIPLES AT THE CHOICE (the author 6 Dec 10:49): where this sits in goal, problem, diagnose, design, act, review, and which of his own principles apply
      if(s.trade&&(!s.act||String(s.act).split(/\s+/).length<6))f.push(`${s.id}: needs act: what happens after his tap, who does what by when (6+ words) (the author 6 Dec 11:10: every word accounted for by the six steps)`);
      if(s.trade){const st=s.steps||{};if(!['goal','problem','diagnose','design','act','review'].includes(st.at))f.push(`${s.id}: needs steps.at (goal|problem|diagnose|design|act|review)`);for(const k of ['goal','problem','cause'])if(!st[k]||words(st[k])<4)f.push(`${s.id}: needs steps.${k} (4+ words)`);
        const P=s.principles||[];if(!P.length)f.push(`${s.id}: needs principles:[{t,words,date}], his own words that apply here`);for(const p of P)if(!p.words||!p.date||!/["“”']|\b\d{1,2}:\d{2}\b|\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b|standing/i.test(p.words+' '+p.date))f.push(`${s.id}: principle "${p.t}" needs his words and a date`)}
      if(s.trade){const pv=s.preview||{};for(const [k] of s.choices)if(typeof pv[k]!=='string'||pv[k].length<40||!canDraw(pv[k]))f.push(`${s.id}: choice ${k} needs preview.${k}: a picture of what he would actually get, as markup with an svg, an img, a table, or a plain tag (a div, a p, a span and the like) with a style or a class, before any script, template or math; a function or a sentence draws nothing (the author 6 Dec 10:36: "Need to show what that is so I can choose it")`)}
      // HIS RUBRIC, NOT OUR ADVICE (the author 6 Dec 11:41: "a rubric that you yourself can tune"; "believability-weighted decision making... applying some sort of formula"):
      // each person needs a rule, a basis for the number, wins R 0-3, explains E 1/0.5/0, leans only on real choices, and a source on the card naming them
      if(s.rubric){const R=s.rubric,K=s.choices.map(c=>c[0]),src=JSON.stringify(s.sources||[]);if(!Array.isArray(R.people)||R.people.length<2)f.push(`${s.id}: rubric needs at least two people`);
        for(const p of R.people||[]){if(!p.who||!p.line||!p.basis)f.push(`${s.id}: rubric person needs who, line (their rule) and basis (why that number)`);if(![0,1,2].includes(p.level))f.push(`${s.id}: ${p.who}: level must be 2 close (made this kind of call 3+ times and can explain how), 1 some (once or twice) or 0 not here (the author 6 Dec 11:53: three levels, not 0-3)`);
          for(const k of Object.keys(p.lean||{}))if(!K.includes(k)||![-1,0,1].includes(p.lean[k]))f.push(`${s.id}: ${p.who}: lean ${k} must be a choice and -1, 0 or 1`);const sur=String(p.who).split(' ').pop();if(!src.includes(sur))f.push(`${s.id}: ${p.who}: no source on the card names ${sur}`)}
        if(R.you&&!(s.principles||[]).some(p=>p.words===R.you.line))f.push(`${s.id}: rubric.you.line must be one of his principles, word for word`)}
      if(!Array.isArray(s.big))f.push(`${s.id}: needs big:[...] naming what makes it a big call ('hard to undo','money','other people','what we promise'), or [] for none`);
      else{const BT=['hard to undo','money','other people','what we promise'];for(const x of s.big)if(!BT.includes(x))f.push(`${s.id}: big '${x}' is not one of ${BT.join(', ')}`)}}
    // THE METHOD IS NOT OPTIONAL (the author 7 Dec 21:52: "Where is the believability weighting? The application of the lattice? Missing links? ... a new project does not utilize the artifacts we created here. Why?"):
    // every decide card carries the believability rubric (people from the Lattice plus his own line), the sealed guess of his pick, and the missing link it closes with a done-when
    if(s.kind==='decide'&&s.choices){
      if(!s.rubric)f.push(`${s.id}: needs rubric:{people:[...],you:{line,lean}}: believable people from the Lattice and one of his principles, weighted (the method, 7 Dec 21:52)`);
      const sl=s.seal||{};if(!/^[0-9a-f]{12,64}$/.test(String(sl.fp||''))||!sl.at)f.push(`${s.id}: needs seal:{fp,at}: the fingerprint of the sealed guess of his pick (seal() in the missing-links skill's scripts/bayes.py), saved before he sees the card, in the place the person chose for their record (their own storage, in Drive at working/lattice, or the Missing Links service; this chat or the page's own record only when they keep no saved record)`);
      const g=s.gap||{},GK=['knowledge','connection','awareness','capability','execution','feedback'];if(!GK.includes(g.kind))f.push(`${s.id}: needs gap.kind, the missing link this call closes: ${GK.join(', ')}`);if(!g.doneWhen||words(g.doneWhen)<6)f.push(`${s.id}: needs gap.doneWhen (6+ words): how we measure it to the end`)}
    if(s.kind==='decide'&&s.choices){const t=s.trade||{};for(const [k] of s.choices){const x=t[k];if(!x||words(x.gain)<3||words(x.give)<3)f.push(`${s.id}: choice ${k} needs trade.${k}={gain,give} (3+ words each), shown in the Trade-offs block`);else if(/our pick|we recommend|recommended/i.test(x.gain+' '+x.give))f.push(`${s.id}: trade.${k} must not reveal our pick`)}}
    // EVERY OPTION IS BACKED (the author 6 Dec 16:26: "Why would we put an option on there that there's not a single person that would vouch for? ... the choices do need to be informed by something"):
    // on any card with a rubric, each choice needs one believable person (level 1+) or his own line pushing it up, or a fact in backs.<k>; otherwise cut it
    if(s.rubric&&s.choices){const R=s.rubric,B=s.backs||{};for(const [k] of s.choices){const up=(R.people||[]).some(p=>p.level>0&&p.lean&&p.lean[k]>0)||(R.you&&R.you.lean&&R.you.lean[k]>0)||(B[k]&&words(B[k])>=4);if(!up)f.push(`${s.id}: choice ${k} is backed by nobody: no believable person, none of his lines and no fact pushes it up. Cut it, or name who or what backs it (backs.${k})`)}}
    if(s.aha){const a=s.aha,L=(a.links||[]).map(x=>String(x).trim().toLowerCase()).filter(Boolean);
      if(L.length<2||L[0]===L[1])f.push(`${s.id}: aha must connect two different things (links:['A','B'])`);
      line(s.id,'aha.saw (the connection)',a.saw,10);
      if(a.worth&&words(a.worth)<5)f.push(`${s.id}: aha.worth is too thin to be worth discovering: "${a.worth}"`);
      if(!a.bridge&&!a.his_words)f.push(`${s.id}: aha cites nothing: give bridge:'backend/bridges/<file>.json' (a real bridge-finder result) or his_words:'<his quote, with time>' when he or we noticed it together`);
      if(a.his_words&&!a.bridge){const li=process.argv.indexOf('--log'),LOGARG=li>0?process.argv[li+1]:null;let files=[];
        const add=d=>{try{const st=fs.statSync(d);if(st.isFile())files.push(d);else files.push(...fs.readdirSync(d).filter(x=>/^\d{4}-\d{2}-\d{2}-\d{4}\.md$/.test(x)).map(x=>path.join(d,x)))}catch(e){}};
        if(LOGARG)add(path.resolve(LOGARG));add(path.join(KIT,'conversation-log'));
        const hit=files.find(x=>/^\d{4}-\d{2}-\d{2}-\d{4}\.md$/.test(path.basename(x))&&fs.readFileSync(x,'utf8').includes(a.his_words));
        if(!hit)f.push(`${s.id}: aha.his_words is not byte-equal to any line of his log (read the part from the person's own log into your own scratch folder, never project files, and pass --log <that file>). A paraphrase fails.`);
        else a._log=hit;
        if(/\b(son|sons|wife|daughter|school|family|kids?)\b/i.test(a.his_words))f.push(`${s.id}: aha.his_words touches a fenced subject; use a bridge file or another quote`)}
      if(a.bridge&&!/^backend\/bridges\/[^\s]+\.json$/.test(a.bridge))f.push(`${s.id}: aha.bridge must be a bridge-finder file, backend/bridges/<file>.json`);
      if(/\b(interesting|it turns out|as expected|obviously|of course)\b/i.test(a.saw||''))f.push(`${s.id}: aha.saw reads like filler; say the connection itself`)}
    // EXACT PASSAGE (the author 3 Dec 23:30Z: "Outside link needs to lead to the information directly linked to the claim"): no front-door links
    for(const r of s.sources||[]){if(!r.link)continue;let u=null;try{u=new URL(r.link)}catch(e){f.push(`${s.id}: source "${r.t}" link is not a URL`);continue}
      const front=(u.pathname==='/'||u.pathname==='')&&!u.hash&&!u.search;
      if(front)f.push(`${s.id}: source "${r.t}" links to a front door (${u.host}); link the page that holds the claim, and put the exact passage in show or rows`);
      else if(!r.show&&!r.rows)f.push(`${s.id}: source "${r.t}" has a link but no show (the exact passage) or rows (the exact result), so Read has nothing to open`)}
    if((s.kind==='learn'||s.deep)&&!(s.sources||[]).some(r=>r.link||r.go||r.show||r.rows))f.push(`${s.id}: no source he can tap (sources:[{t, where, date, show (the exact passage) or rows, link or go}])`)}
  return f}
function provenance(c){const r=reg()[c.key];if(!r)return [];const f=[];
  if(r.artifact&&c.artifact!==r.artifact)f.push(`this topic already has a page: ${r.artifact}. Build the next version of it: set artifact to that URL and publish to it, never a new page.`);
  const have=new Set((c.orders||[]).map(o=>o.no));for(const no of r.orders||[])if(!have.has(no))f.push(`past work order ${no} is missing from orders: provenance must stay on the page.`);
  return f}
const q=s=>s==null?'null':"'"+String(s).replace(/\\/g,'\\\\').replace(/'/g,"\\'")+"'";
function extract(h){
  const g=(r,i=1)=>{const m=h.match(r);if(!m)throw new Error('template marker not found: '+r);return m[i]};
  const place=g(RX.place,0);
  return {title:g(/<title>([^<]*)<\/title>/),header:g(/<h1>([^<]*)<\/h1>/),
    key:(place.match(/key:'([^']*)'/)||[])[1],
    trigger:(g(RX.ring,0).match(/trigger:'([^']*)'/)||[])[1]||null,
    classic:/classic\s*:\s*true/.test(g(RX.ring,0))||undefined,
    round:+((h.match(/round:(\d+)/)||[])[1]||1),
    roundFrom:eval(g(RX.roundFrom,0).replace(/^const ROUND_FROM=/,'(').replace(/;$/,')')),
    redone:eval(g(RX.redone,0).replace(/^const REDONE=/,'(').replace(/;$/,')')),
    news:eval('('+place.replace(/^[\s\S]*news:/,'').replace(/\}\);$/,'')+')'),
    slides:g(RX.slides),article:g(RX.article,2)};
}
function build(c){
  for(const k of ['title','key','slides','article'])if(!c[k])throw new Error('content is missing '+k);
  let h=T;
  const rep=(r,s)=>{if(!r.test(h))throw new Error('template marker not found: '+r);r.lastIndex=0;h=h.replace(r,()=>s)};
  rep(RX.title,`<title>${c.title}</title>`);
  rep(RX.header,`<h1>${c.header||c.title}</h1>`);
  if(!RX.article.test(h))throw new Error('template marker not found: article');h=h.replace(RX.article,(m,a,b,z)=>a+c.article+z);
  rep(RX.ring,`AtlasRing.config({label:${q(c.title)},trigger:${q(c.trigger||null)}${c.classic?',classic:true':''}});`);
  rep(RX.slides,`const SLIDES=[${c.slides}\n];\n`);
  h=h.replace(/(const SLIDES=\[[\s\S]*?\n\];\n)/,(m)=>m+'KD.wire(SLIDES);MLU.wire(SLIDES);\n');/* KINDS PART: kd:{...} data becomes the kind's picture */
  rep(RX.roundFrom,`const ROUND_FROM=${q(c.roundFrom)};`);
  rep(RX.redone,`const REDONE=${JSON.stringify(c.redone||{})};`);
  const n=c.news?`{id:${q(c.news.id)},ver:${q(c.news.ver)},say:${q(c.news.say)}${c.news.el?`,el:${q(c.news.el)}`:''}}`:'null';
  rep(RX.place,`AtlasPlace.init({deck,dots,ids:SLIDES.map(s=>s.id),key:${q(c.key)},news:${n}});`);
  h=h.replace(RX.round,'round:'+(c.round||1));
  /* RECEIPTS LIVE APART (the author 6 Dec 10:33: "it sort of breaks the flow because I become a builder again... a separate artefact for it or some audit for it, but it doesn't belong here"): no receipt and no past-work-orders card on a storyboard; build-log.js publishes them on their own page. */
  const orders=[];
  const ordersSlide=orders.length?`\n,{id:'orders',kind:'fyi',eb:'Version ${c.version||1} · how this page got here',t:'Past work orders',more:'See the receipts',why:'Jobs you asked for on this page before, and what we built for each. Tap Try it now to open one.',full:()=>ORDERS.slice().reverse().map(o=>'<div class="rcpt" style="margin:0 0 12px"><div class="rh"><span><s>WORK ORDER</s> <b>RECEIPT</b></span><span>'+o.no+' · v'+o.version+'</span></div><div class="stamp">'+(o.accepted?'CLOSED':'BUILT')+'</div>'+o.items.map(it=>'<div class="ln"><span class="st">✓ DONE AND BUILT</span><b>'+it.t+'</b><span class="bt">'+it.built+'</span>'+(it.link?'<a class="try" href="'+it.link+'" target="_blank" rel="noopener">Try it now ›</a>':'')+'</div>').join('')+'</div>').join('')}`:'';
  const libSlide='';/* the separate Library card is gone (the author 10:52Z on it: "I have no idea what the screen means"); each card's own sources carry the back-links */
  h=h.replace(/const SLIDES=\[([\s\S]*?)(\n\{id:'signoff')/,(m,a,b)=>`const ORDERS=${JSON.stringify(orders)};\nconst SLIDES=[${a.replace(/,\s*$/,'')}${ordersSlide}${libSlide},${b}`);
  h=h.replace(/AtlasClose\.init\(\{btn:/,()=>`const RECEIPT=null;\nAtlasClose.init({${false?`receipt:RECEIPT,send:(k,w)=>AtlasRing.send({kind:k,text:'Receipt '+(RECEIPT.no||'')+' '+k+(w?': '+w:''),data:{version:${c.version||1},order:RECEIPT.no||null},close:true}),`:''}btn:`);
  h=h.replace(/<title>/,`<meta name="atlas-page-version" content="${c.version||1}${c.artifact?'; '+c.artifact:''}">\n<title>`);
  /* KINDS PART (kit addition 8 Dec 2026, the author "Execute" 22:10 BKK): every kind's look as a reusable drawing (KD.*), and the Missing Link band (kind 'missinglink'). */
  /* RUBRIC v3 (the author 8 Dec 22:37 BKK "Yes simpler + (more research grounded) tuning"): words on the face, tuning by sentence, weighing by engine v2.1. Swaps the template's Rubric v2. */
  {const R3=fs.readFileSync(path.join(__dirname,'rubric4.part.js'),'utf8'),EN=fs.readFileSync(path.join(__dirname,'ml-engine-v2.1.js'),'utf8').replace(/\nif \(typeof module[^\n]*/,'').replace(/Bayes'? ?rule/g,'odds rule'),a0=h.indexOf('window.Rubric=(function(){'),end='return {html:html,apply:apply,init:init,score:score,reflect:reflect,fmt:fmt};\n})();',a1=h.indexOf(end,a0);if(a0<0||a1<0)throw new Error('template marker not found: Rubric v2 (for rubric3.part.js)');h=h.slice(0,a0)+EN+'\nwindow.MLEngine=MLEngine;\n'+R3+h.slice(a1+end.length);
   const SP='Your rubric scores each choice. Top now: <strong data-rtop>';if(h.indexOf(SP)<0)throw new Error('template marker not found: rubric spine');h=h.replace(SP,()=>'Pick first. Your voices <strong data-rtop>').replace('data-rgo="${s.id}">Tune it</button>','data-rgo="${s.id}">Tune in your words</button>')}
  {const KP=fs.readFileSync(path.join(__dirname,'kinds.part.js'),'utf8'),at=h.indexOf('/* ---- bibliography');if(at<0)throw new Error('template marker not found: bibliography (for kinds.part.js)');h=h.slice(0,at)+KP+'\n'+fs.readFileSync(path.join(__dirname,'missinglink-unified.part.js'),'utf8')+'\n'+h.slice(at);/* MISSING LINK, UNIFIED (9 Dec, the author 09:23 BKK): lattice view + engine weighing on one card */
   const fy="fyi:['FYI',";if(!h.includes(fy))throw new Error('template marker not found: K.fyi band');
   h=h.replace(fy,()=>"missinglink:['MISSING LINK · WHAT STOPS THE GOAL','var(--gold,#b8891a)','<path d=\"M10 14l-2.5 2.5a3.2 3.2 0 0 1-4.5-4.5L6 9a3.2 3.2 0 0 1 4.5 0\"/><path d=\"M14 10l2.5-2.5a3.2 3.2 0 0 1 4.5 4.5L18 15a3.2 3.2 0 0 1-4.5 0\"/><path d=\"M9 3.5v2M3.5 9h2M15 20.5v-2M20.5 15h-2\"/>'],\n    "+fy)}
  if(!h.includes('/*VOICE*/'))throw new Error('template has no voice slot');
  h=h.replace('/*VOICE*/',()=>`window.STORY_VOICE=${JSON.stringify(c.voice||{voice:'buttery',rate:1})};\nwindow.STORY_URL=${JSON.stringify(c.artifact||'')};\n`+fs.readFileSync(path.join(__dirname,'voice.js'),'utf8'));
  // AUTO CARDS EXPLAIN THEMSELVES (the author 10:52Z: "I have no idea what the screen means"): every card the builder adds says, in plain words, what it is and what a tap does.
  for(const m of h.matchAll(/\{id:'(orders|library)',kind:'fyi',eb:'[^']*',t:'[^']*',why:'([^']*)'/g))if(!/\btap\b/i.test(m[2])||m[2].split(/\s+/).length<8)throw new Error(`automatic card ${m[1]} does not say plainly what it is and what a tap does`);
  return h;
}
// NOT CHECKED IS NOT FAILED, AND NOT PASSED: both checks open the page in a browser. Where the playwright library is not
// installed, or its browser does not start, the content is not at fault, so the build says why, names the check that did not
// run, and ends 2: the page is not shown yet. The check says so by ending with 20, and the build goes by that alone: any other end but a pass is a failure, and still ends 1.
// The library is looked for from the kit's own folder up and in NODE_PATH, never in the folder you build from: that would run whatever a project there calls playwright.
function check(out){
  let ok=true;const blind=[];const run=(name,f,a)=>{try{console.log(execFileSync('node',[f,...a],{encoding:'utf8',stdio:'pipe',maxBuffer:Infinity}).trim().split('\n').slice(-3).join('\n'))}catch(e){
    const said=((e.stdout||'')+(e.stderr||'')).trim();if(e.status===20){blind.push(name);console.log('not run, no browser opened: '+said)}else{ok=false;console.log(said)}}};
  console.log('== polish check (check.js deck)');run('polish check',path.join(KIT,'house-kit/check.js'),[out,'deck']);
  console.log('== fit check (folded, open, laptop)');run('fit check',path.join(KIT,'atlas-fit/fit-check.js'),[out]);
  console.log(!ok?'BUILD FAIL: fix the content (or the kit, if every page would fail) and build again.'
    :blind.length?'BUILD NOT CHECKED: the page is written, but it has had no '+blind.join(' and no ')+', because no browser opened for '+(blind[1]?'them':'it')+'. Do not show it yet. The look checks need the playwright library and its Chromium: build again where they are.'
    :'BUILD PASS: ready to publish per SEND.md, then said-check.js on your message.');
  process.exitCode=!ok?1:blind.length?2:0;     // and not process.exit(), which can cut off a long report
}
const [cmd,a,b]=process.argv.slice(2);
if(cmd==='extract'){const c=extract(fs.readFileSync(a,'utf8'));fs.writeFileSync(b,'module.exports='+JSON.stringify(c,null,1)+';\n');console.log('wrote',b)}
else if(cmd==='build'){const c=require(path.resolve(a));const pf=provenance(c),df=pf.length?[]:depth(c);
  if(pf.length||df.length){console.log(pf.length?'BUILD FAIL (one versioned page per topic):\n  '+pf.join('\n  '):'BUILD FAIL (depth: why here, why now, sources):\n  '+df.join('\n  '));process.exitCode=1}
  else{fs.writeFileSync(b,build(c));console.log('built',b);check(b)}}
else if(cmd==='published'){const c=require(path.resolve(a));const r=reg();const e=r[c.key]||{orders:[],versions:[]};
  if(e.artifact&&e.artifact!==b){console.log('FAIL: '+c.key+' already lives at '+e.artifact);process.exit(1)}
  e.artifact=b;e.title=c.title;c.artifact=b;c.version=c.version||1;e.versions=(e.versions||[]).filter(v=>v.version!==c.version).concat([{version:c.version,at:new Date().toISOString(),order:c.receipt?c.receipt.no||null:null}]);
  for(const o of c.orders||[])if(!e.orders.includes(o.no))e.orders.push(o.no);r[c.key]=e;saveReg(r);saveContent(path.resolve(a),c);console.log('recorded',c.key,'v'+c.version,'at',b)}
else if(cmd==='next'){const f=path.resolve(a),c=require(f);if(!c.receipt){console.log('no receipt to close');process.exit(1)}
  const R=c.receipt;R.no=R.no||('WO-'+R.at.slice(5,10).replace('-','')+'-'+R.at.slice(11,16).replace(':',''));
  c.orders=(c.orders||[]).concat([{no:R.no,at:R.at,version:c.version||1,accepted:!!R.accepted,items:R.items}]);
  c.receipt=null;c.version=(c.version||1)+1;c.round=1;c.roundFrom=null;c.redone={};saveContent(f,c);
  const r=reg();if(r[c.key]){if(!r[c.key].orders.includes(R.no))r[c.key].orders.push(R.no);saveReg(r)}
  console.log('order',R.no,'kept on the page; content is now version',c.version,'- write the new job, build, publish to',c.artifact)}
else if(cmd==='new'){fs.copyFileSync(path.join(__dirname,'starter-content.js'),a);console.log('wrote',a,'- fill it in, then: node build.js build',a,'<out.html>')}
else{console.log(fs.readFileSync(__filename,'utf8').split('\n').slice(0,14).join('\n'))}
