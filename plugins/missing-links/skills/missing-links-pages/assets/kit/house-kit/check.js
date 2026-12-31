// Final-polish check (rubric: working/rubrics/ui-polish/rubric.md).
// Usage: node check.js <page.html> <steps|deck> [width]
// Renders the artifact file at phone width, walks every screen, and reports:
//  G1 text crossed by a drawn line   G2 text on text   G3 text clipped by its drawing
//  G4 a control covering text        G5 page scrolls sideways   G6 drawing takes > 3.5 s
//  G10 a LEARN/USE/DONE/FYI card asks Yes / Change
//  G14 a floating note covers a button   G15 an arrowhead points backwards   G16 a label tight against a line (3 Dec 10:05Z)
//  G7 svg text spills out of / cramped in its own shape   G8 svg label under 8.5px tall (approved exemplars sit at 9-10)   G9 label not drawn in with its strokes
const fs=require('fs');const path=require('path');const os=require('os');const {pathToFileURL}=require('url');const crypto=require('crypto');
const [file,mode='steps',W='390']=process.argv.slice(2);
const end=code=>process.stdout.write('',()=>process.exit(code));     // not before all that was said is written. 20: no browser opened, so the look was not checked
const INPAGE=()=>{
  const out=[];const R=e=>e.getBoundingClientRect();
  const hit=(a,b,pad=0)=>a.left+pad<b.right&&b.left+pad<a.right&&a.top+pad<b.bottom&&b.top+pad<a.bottom;
  const vis=e=>{const r=R(e);return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'&&e.closest('[hidden]')===null&&e.closest('.pvs')===null};/* a choice's small preview is a thumbnail of the full picture, hidden from readers; the full-size picture is checked when open (6 Dec 12:56) */
  const scope=document.querySelector('.slide.cur')||document;
  scope.querySelectorAll('svg').forEach(svg=>{
    if(!vis(svg))return;
    const texts=[...svg.querySelectorAll('text')].filter(vis);
    const shapes=[...svg.querySelectorAll('path,circle,line,polyline')].filter(s=>{const st=getComputedStyle(s);return st.stroke!=='none'&&parseFloat(st.strokeWidth)>0});
    const sr=R(svg);
    texts.forEach((t,i)=>{
      const r=R(t);const inner={left:r.left+1.5,right:r.right-1.5,top:r.top+r.height*.25,bottom:r.bottom-r.height*.15};
      if(r.left<sr.left-1||r.right>sr.right+1||r.top<sr.top-1||r.bottom>sr.bottom+1)out.push(['G3 clipped',t.textContent]);
      texts.slice(i+1).forEach(u=>{if(hit(inner,R(u)))out.push(['G2 text on text',t.textContent+' / '+u.textContent])});
      for(const s of shapes){if(!s.getTotalLength)continue;const L=s.getTotalLength(),m=s.getScreenCTM();if(!m)continue;
        const n=Math.max(40,Math.ceil(L/2));let crossed=false;
        for(let k=0;k<=n;k++){const p=s.getPointAtLength(L*k/n);const x=m.a*p.x+m.c*p.y+m.e,y=m.b*p.x+m.d*p.y+m.f;
          if(x>inner.left&&x<inner.right&&y>inner.top&&y<inner.bottom){crossed=true;break}}
        if(crossed){out.push(['G1 line through text',t.textContent]);break}}
      // G7 text spills out of its own shape (funnel thread 3 Dec: "low quality... terrible"): if the text's centre sits in a closed shape, the text must fit inside it
      const cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2;
      const boxes=[...svg.querySelectorAll('rect,circle,ellipse')].filter(vis).map(R).filter(b=>cx>b.left&&cx<b.right&&cy>b.top&&cy<b.bottom&&b.width<sr.width*.95);
      if(boxes.length){const b=boxes.sort((x,y)=>x.width*x.height-y.width*y.height)[0];if(r.left<b.left-1||r.right>b.right+1||r.top<b.top-1||r.bottom>b.bottom+1)out.push(['G7 text spills out of its shape',t.textContent]);
        else if(r.left-b.left<3||b.right-r.right<3)out.push(['G7 text cramped against its shape edge',t.textContent])}
      // G8 label too small at phone size
      if(r.height<8.5&&t.textContent.trim().length>1)out.push(['G8 label too small ('+r.height.toFixed(1)+'px)',t.textContent]);
      // G9 drawn as we talk: in a drawing whose strokes come in on a delay, every label comes in on its own delay too
      if(svg.querySelector('[style*="--d"]')&&!t.closest('[style*="--d"]')&&!t.style.getPropertyValue('--d'))out.push(['G9 label not drawn in with its strokes (no --d)',t.textContent]);
    });
  });
  // G13 why are we doing this (the author 3 Dec 07:46Z: "It should already have been researched... by dropping it, you know what actually happens. What are the benefits?"): every Decide card (not the close) shows KindWhy
  document.querySelectorAll('.slide').forEach(sec=>{const kb=sec.querySelector('.kband[data-kind=decide]');if(!kb||sec.querySelector('#review,.final'))return;if(!sec.querySelector('.kwhy,.spine'))out.push(['G13 Decide card does not say why we are doing this (whydo + KindWhy)',(sec.querySelector('h2')||{}).textContent||''])});
  // G12 teaching ties together (the author 3 Dec 07:29Z: "Why is that thing being taught and why is it important in our design? What if the research is wrong"): every LEARN card and every Did you know box carries KindTie (why this here; how sure / if it is wrong)
  document.querySelectorAll('.slide').forEach(sec=>{/* every slide, not only .cur */const learn=sec.querySelector('.kband[data-kind=learn]'),dyk=sec.querySelector('.dyk');if((learn||dyk)&&!sec.querySelector('.ktie details'))out.push(['G12 teaching not tied to the decision: add tie:{why,sure,ifwrong} and KindTie(s)',(sec.querySelector('h2')||{}).textContent||''])});
  // G11 a board, not a page of words (the author 3 Dec 07:09: "A lot of words again, not enough tiles... it should be teaching on a board... not more revealed than is necessary"): at most 45 words show on a slide before a tap; reasons and lists go behind <details> or a tile
  document.querySelectorAll('.slide').forEach(sec=>{/* every slide, not only .cur; the review and the receipt are lists, not boards */if(sec.querySelector('#review,.final,.rcpt,.libcard'))return;const svgw=[...sec.querySelectorAll('svg text')].map(t=>t.textContent).join(' ').split(/\s+/).filter(Boolean).length;
    const wc=x=>(x||'').split(/\s+/).filter(y=>/[A-Za-z0-9]/.test(y)).length;const chrome=[...sec.querySelectorAll('.kband,.eb,[data-replay],.dykh,summary,.badge,.kt1>b,.kw1>b,.pl>b,#atlas-place-note,.snb')].reduce((n,e)=>n+wc(e.innerText),0);const rows=[...sec.querySelectorAll('.tap.rows,.stopl,.bigc,.dec,.spine,.avr,.rub,.mlu,.mlu-pic,.rvw,.sendb,.connb')].reduce((n,e)=>n+wc(e.innerText),0);/* the one decision block (the author 6 Dec 10:31) is the tap itself; G17 holds it to one screen */const w=wc(sec.innerText)-svgw-chrome-rows;/* kit chrome (bands, eyebrows, Did you know, Tell me more, letters) does not count */if(w>45)out.push(['G11 too many words before a tap ('+w+', max 45): one drawing + tiles, the rest behind Tell me more',(sec.querySelector('h2')||{}).textContent||''])});
  // G17 one block, no scrolling (the author 6 Dec 10:31: "I don't want to scroll anywhere, I want all the information there in one sort of block"): on a one-block decide card the choices and the stop line end within the first screen
  document.querySelectorAll('.slide').forEach(sec=>{const t=sec.querySelector('.tap.rows');if(!t)return;const top=sec.getBoundingClientRect().top,stop=sec.querySelector('.stopl')||t;const end=stop.getBoundingClientRect().bottom-top+sec.scrollTop*0;const room=innerHeight-(document.querySelector('.bar')||{offsetHeight:0}).offsetHeight;if(end>room+2)out.push(['G17 the decision block runs past the first screen ('+Math.round(end)+'px of '+Math.round(room)+'): shorten the trade-offs or the question',(sec.querySelector('h2')||{}).textContent||''])});
  // G10 only DECIDE cards ask Yes / Change (the author 3 Dec 06:37Z: "If it's learn and there's a feedback thing, it's a bit odd... It can be comments")
  scope.querySelectorAll('.kband[data-kind]').forEach(kb=>{if(kb.dataset.kind==='decide'||kb.dataset.kind==='review'||kb.dataset.kind==='send'||kb.dataset.kind==='connect'||['score','alert','opportunity','setup','clash','you'].includes(kb.dataset.kind))return;/* a review asks him adopt, revise, retire or leave open: a call, like decide (6 Dec 12:50) */const sec=kb.closest('.slide,section')||scope;
    if([...sec.querySelectorAll('button[data-v="yes"],button[data-v="change"]')].some(vis))out.push(['G10 '+kb.dataset.kind.toUpperCase()+' card asks Yes / Change: use KindClose (Got it + Add a comment)',(sec.querySelector('h2')||{}).textContent||'']);});
  // G14 nothing floats over a button (the author 3 Dec 10:05Z, circled the "New: Round 1" note sitting on Got it / Add a comment)
  [...document.querySelectorAll('body *')].filter(e=>{const p=getComputedStyle(e).position;return (p==='fixed'||p==='sticky')&&vis(e)&&!e.closest('.bar')}).forEach(f=>{
    [...scope.querySelectorAll('button,a,summary')].filter(b=>vis(b)&&!f.contains(b)&&!b.contains(f)).forEach(b=>{if(hit(R(f),R(b),1))out.push(['G14 floating note covers a button',(f.textContent||'').trim().slice(0,30)+' / '+(b.textContent||'').trim().slice(0,20)])})});
  // G15 arrowheads point the way the arrow travels (the author 3 Dec 10:05Z, circled a reply arrow whose head pointed away from "your agent")
  scope.querySelectorAll('svg').forEach(svg=>{if(!vis(svg))return;const ps=[...svg.querySelectorAll('path')].map(p=>({p,n:(p.getAttribute('d')||'').match(/-?\d+(\.\d+)?/g)})).filter(o=>o.n);
    const lines=ps.filter(o=>/^\s*M[^LCQAHVZ]*L[^LCQAHVZ]*$/i.test(o.p.getAttribute('d'))&&o.n.length===4).map(o=>o.n.map(Number));
    ps.filter(o=>/^\s*M[^L]*L[^L]*L[^L]*$/i.test(o.p.getAttribute('d'))&&o.n.length===6).forEach(o=>{const [a,b,c,d,e,f]=o.n.map(Number);
      const ln=lines.find(l=>(Math.abs(l[2]-c)<1.5&&Math.abs(l[3]-d)<1.5)||(Math.abs(l[0]-c)<1.5&&Math.abs(l[1]-d)<1.5));if(!ln)return;
      const [sx,sy]=Math.abs(ln[2]-c)<1.5&&Math.abs(ln[3]-d)<1.5?[ln[0],ln[1]]:[ln[2],ln[3]];
      const dx=c-sx,dy=d-sy,bx=(a+e)/2,by=(b+f)/2;if((c-bx)*dx+(d-by)*dy<0)out.push(['G15 arrowhead points backwards',(svg.getAttribute('aria-label')||svg.textContent||'').trim().slice(0,40)])})});
  // G16 a label keeps a little air from the strokes around it (the author 3 Dec 10:05Z: "some polishing that could be done for these")
  scope.querySelectorAll('svg').forEach(svg=>{if(!vis(svg))return;const sh=[...svg.querySelectorAll('path,line,polyline')].filter(s=>{const st=getComputedStyle(s);return st.stroke!=='none'&&parseFloat(st.strokeWidth)>0&&s.getTotalLength});
    [...svg.querySelectorAll('text')].filter(vis).forEach(t=>{const r=R(t);const box={left:r.left-2,right:r.right+2,top:r.top+r.height*.12,bottom:r.bottom+1};
      for(const s of sh){const L=s.getTotalLength(),m=s.getScreenCTM();if(!m)continue;const n=Math.max(40,Math.ceil(L/2));let near=false;
        for(let k=0;k<=n;k++){const q=s.getPointAtLength(L*k/n);const x=m.a*q.x+m.c*q.y+m.e,y=m.b*q.x+m.d*q.y+m.f;if(x>box.left&&x<box.right&&y>box.top&&y<box.bottom){near=true;break}}
        if(near){out.push(['G16 label tight against a line',t.textContent]);break}}})});
  const ctrls=[...scope.querySelectorAll('button,a')].filter(vis);
  const texts=[...scope.querySelectorAll('svg text')].filter(vis).filter(t=>!t.closest('.pvs'));/* a choice's small preview is a picture inside its own See-it button, hidden from readers (6 Dec 12:56) */
  ctrls.forEach(c=>texts.forEach(t=>{if(!c.contains(t)&&hit(R(c),R(t),1))out.push(['G4 control over text',(c.textContent||'').trim().slice(0,20)+' / '+t.textContent])}));
  if(document.documentElement.scrollWidth>innerWidth+1)out.push(['G5 sideways scroll',document.documentElement.scrollWidth+'px']);
  let maxd=0;scope.querySelectorAll('svg [style*="--d"]').forEach(e=>{const d=parseFloat(e.style.getPropertyValue('--d'))||0;if(d>maxd)maxd=d});
  if(maxd+1.1>3.5)out.push(['G6 slow drawing',(maxd+1.1).toFixed(1)+'s']);
  return out;
};
(async()=>{
  const html=fs.readFileSync(file,'utf8');
  // G0 built from the house kit (kit/house-kit/): marker, house type, drawn-in-place ink. Fail = not shown to the author.
  const g0=[];if(!/name="atlas-house-kit"/.test(html))g0.push('no house-kit marker (start from kit/storyboard/template.html)');
  if(!/Young\+Serif/.test(html)||!/Atkinson\+Hyperlegible/.test(html))g0.push('not the house type (Young Serif + Atkinson Hyperlegible)');
  if(!/pathLength="1"/.test(html))g0.push('no drawn-in-place ink strokes');
  if(!/@media\s*\(prefers-color-scheme:\s*dark\)/.test(html))g0.push('system dark mode lost: no @media (prefers-color-scheme:dark) block (a find-and-replace on color-scheme:dark can rewrite it)');
  // G0 place memory (the author 3 Dec 03:37Z: "it remembers where I ended... I don't know if I actually went through it")
  if(mode==='deck'&&/>\s*Approve\b/i.test(html)&&!/AtlasClose\.init\(/.test(html))g0.push('closing button says Approve even when he asked for changes: paste kit/atlas-close/atlas-close.js and call AtlasClose.init (the author 3 Dec 04:25Z)');
  if(mode==='deck'&&/class="tap|class=\\"tap|'tap /.test(html)&&!/\.dyk\b/.test(html))g0.push('decision slides lack the teaching box: use the decide-by-storyboard format (Did you know? box, question line, picture tiles; START-PACK 14)');
  if(mode==='deck'&&/\.dyk\b/.test(html)&&/class="tap|'tap /.test(html)&&!/KindBand\(/.test(html))g0.push('cards have no kind band: paste kit/house-kit/card-kinds.js and start each slide with KindBand(kind) (the author 3 Dec 05:39Z; START-PACK 15)');
  {const recs=[...html.matchAll(/\brec\s*:\s*['"]([A-Da-d])['"]/g)].map(m=>m[1].toUpperCase());if(recs.length>=3&&recs.every(r=>r==='A'))g0.push('our pick is option A on every choice slide ('+recs.length+'): vary where the recommended option sits (START-PACK 16)');}
  if(mode==='deck'&&/\.dyk\b/.test(html)&&/class="tap|'tap /.test(html)&&!/BlindPick\.init\(/.test(html))g0.push('our pick shows before he taps on decisions that matter: paste kit/house-kit/blind-pick.js and call BlindPick.init (the author 3 Dec 05:42Z; START-PACK 18)');
  if(mode==='deck'&&!/AtlasFit\.init\(/.test(html))g0.push('does not fit the open Fold: paste kit/atlas-fit/atlas-fit.js, call AtlasFit.init({deck}) and run kit/atlas-fit/fit-check.js (START-PACK 19)');
  // G0 decision-card version (the author 3 Dec 06:41Z: "make sure we're doing proper versioning for decide cards"; kit/house-kit/DECISION-CARD.md)
  {const CUR=2.4;const hasDecide=/kind\s*:\s*['"]decide['"]|class="tap picks|'tap picks/.test(html);const m=html.match(/name="atlas-decision-card"\s+content="v(\d+\.\d+)"/);
   if(mode==='deck'&&hasDecide&&!m)g0.push('Decide cards with no card version: add <meta name="atlas-decision-card" content="v'+CUR+'"> and build to kit/house-kit/DECISION-CARD.md');
   else if(m&&parseFloat(m[1])<CUR)g0.push('Decide cards on v'+m[1]+', current is v'+CUR+': bring them up per kit/house-kit/DECISION-CARD.md');
   if(mode==='deck'&&/\.dyk\b|kind\s*:\s*['"]learn['"]/.test(html)&&!/\$\{\s*KindTie\(|\+\s*KindTie\(/.test(html))g0.push('teaching does not say why it is here or what if it is wrong: give LEARN and Did you know cards tie:{why,sure,ifwrong} and render KindTie(s) (decision card v2.1; the author 3 Dec 07:29Z)');
   if(mode==='deck'&&hasDecide&&!/card-kinds v2/.test(html))g0.push('Decide band stays "YOUR BALL" after he answers: paste card-kinds v2 (KindDots.paint flips it to DECIDED · BALL WITH US; decision card v2.0; the author 3 Dec 07:18Z "shouldn\'t it be like, Okay I threw the ball, now it\'s done")');
   if(mode==='deck'&&hasDecide&&!/\$\{\s*KindWhy\(|\+\s*KindWhy\(/.test(html))g0.push('Decide cards do not answer "why are we doing this?": give each whydo:{why,ifdrop,gain} (or unknown:true with drop as our pick) and render KindWhy(s) (decision card v2.3; the author 3 Dec 07:44Z-07:46Z)');
   {const src=html.replace(/\/\*[\s\S]*?\*\//g,'').replace(/(^|[^:'"\\])\/\/[^\n]*/g,'$1');let nd=0;for(const m of src.matchAll(/kind\s*:\s*['"]decide['"]/g)){const a=src.lastIndexOf('{id',m.index),b=src.indexOf('{id',m.index+5);const seg=src.slice(a<0?m.index:a,b<0?m.index+400:b);if(!/final\s*:\s*true/.test(seg))nd++}/* the closing card (final:true) and comments do not count *//* ONE GO (the author 6 Dec 18:06: "give me decision card 4 choices for all cards in one go, 16 taps"): his newer word lifts the batch of five on a page that quotes it */const oneGo=/oneGoAsked\s*:\s*['"][^'"]{20,}/.test(src);if(mode==='deck'&&nd>5&&!oneGo)g0.push('more than 5 Decide cards in one deck ('+nd+'): batch asks into fives (decision card v2.3; the author 3 Dec 07:44Z "Batch it into 5")');}
   if(/AtlasClose\.init\(/.test(html)&&!/atlas-close v4\.1/.test(html))g0.push('receipt is not a real receipt or can be painted over: paste atlas-close v4.1 (decision card v2.4; the author 3 Dec 07:50Z "look like an actual receipt... redirected to the place so that I can try it immediately")'+'; was: paste atlas-close v4 (decision card v2.2; the author 3 Dec 07:33Z "it should be surfaced again as a receipt... that\'s when the job is done")');
   if(/const RECEIPT=\{/.test(html)&&/items\s*:\s*\[\s*\{/.test(html)&&!/\b(go|link)\s*:\s*['"]/.test(html.slice(html.indexOf('const RECEIPT='),html.indexOf('const RECEIPT=')+3000)))g0.push('receipt lines have no place to try it: give each item go:\'s-<slide>\' or link (decision card v2.4)');
   if(/const RECEIPT=\{[^}]*items\s*:\s*\[\s*\{/.test(html)&&!/receipt\s*:\s*RECEIPT/.test(html))g0.push('RECEIPT defined but not passed: AtlasClose.init({..., receipt:RECEIPT, send}) (decision card v2.2)');
   if(/AtlasClose\.init\(/.test(html)&&!/atlas-close v3\.1/.test(html))g0.push('closing card band does not flip when sent: paste atlas-close v3.1 (decision card v2.0)');
   if(/AtlasClose\.init\(/.test(html)&&!/atlas-close v3/.test(html))g0.push('review rows do not go to their cards: paste atlas-close v3 (decision card v1.9; the author 3 Dec 07:15Z "I should be able to click to the decision that wasn\'t made... There should be navigation there")');
   if(/AtlasClose\.init\(/.test(html)&&(!/atlas-close v2/.test(html)||!/AtlasClose\.init\(\{[\s\S]{0,400}?review\s*:/.test(html)))g0.push('closing card can say all yes over his comments: paste atlas-close v2 and pass review:<element>, slides:SLIDES (decision card v1.5; the author 3 Dec 07:02Z)');
   if(/BlindPick\.init\(/.test(html)&&!/blind-pick v2/.test(html))g0.push('old blind pick: paste blind-pick v2 so he can switch to our pick after the reveal (decision card v1.6; the author 3 Dec 07:03Z)');
   {const rd=html.match(/const REDONE=\{([^}]*)\}/);if(rd&&rd[1].trim()&&!/moved\s*:\s*\{/.test(html))g0.push('next round redid cards without saying why: give each redone card moved:{because,what} and KindMoved(s) (decision card v1.7; ROUNDS.md 7; the author 3 Dec 07:08Z)');}
   if(mode==='deck'&&hasDecide&&!/KindDots\(/.test(html))g0.push('Decide cards are hard to find: call KindDots(dots,SLIDES,ans) from card-kinds.js (decision card v1.4)');}
  if(!/--c1\s*:/.test(html))g0.push('no colour per part: paste kit/house-kit/part-colours.css (the author tapped A, 3 Dec 04:20Z)');
  if(mode==='deck'&&!/AtlasPlace\.init\(/.test(html))g0.push('page does not remember where he was: paste kit/atlas-place/atlas-place.js and call AtlasPlace.init({deck,dots,ids,key})');
  if(mode==='deck'&&/AtlasPlace\.init\(/.test(html)){
    if(!/showNews/.test(html)||!/deferred/.test(html))g0.push('old atlas-place: paste atlas-place v2.1 (what is new opens first and blinks, but never moves him mid-round; the author 3 Dec 04:14Z, 04:27Z)');
    if(!/AtlasPlace\.init\(\{[\s\S]{0,400}?news\s*:/.test(html))g0.push('AtlasPlace.init has no news: say what is new on this update ({id,ver,say}) or write news:null when nothing is new');}
  // G0 Send wiring (the author 3 Dec 03:15Z: "I can't send messages from within the artefact... I say it once and then now I have to say it over and over again"). A page with taps must ring its own thread.
  if(/AtlasRing|data-v="yes"|bigbtn/.test(html)){
    // the real config calls, not usage examples inside a /* */ comment (the full atlas-ring.js header carries examples): every call in the page can wire the send, and every trigger id inside each
    const src=html.replace(/\/\*[\s\S]*?\*\//g,'');const cfg=[...src.matchAll(/AtlasRing\.config\(\{[^}]*\}\)/g)].map(m=>m[0]).join('\n');
    const hasTrig=/trigger\s*:\s*(['"])trig_[A-Za-z0-9]+\1/.test(cfg),isClassic=/classic\s*:\s*true\b/.test(cfg);
    // every trigger id that ever appeared in this kit's own files (check.js and kit/storyboard/template.html, over the repository's history), held as the first 16 hex characters of their SHA-256: that prefix is enough to tell these ids from any other, and it keeps the line under the data floor's key pattern; no page may ring one
    const REFUSED=['a97fa2b38f6f04c7','d5d2271b3b90eb39'];
    const wrongThread=[...cfg.matchAll(/trigger\s*:\s*(['"])(trig_[A-Za-z0-9]+)\1/g)].some(m=>REFUSED.includes(crypto.createHash('sha256').update(m[2]).digest('hex').slice(0,16)));
    // classic mode (4 Dec 2026, SEND.md): a classic claude.ai project has no scheduled task; the ring keeps every tap and sends one comment at the closing tap
    if(!/AtlasRing\.send|window\.AtlasRing/.test(html))g0.push('no atlas-ring: taps cannot reach Claude (paste kit/atlas-ring/atlas-ring.js)');
    else if(hasTrig&&isClassic)g0.push('Send wired two ways: AtlasRing.config has both a trigger id and classic:true. Pick one: trigger:\'trig_...\' in a session project, or classic:true (no trigger) in a classic claude.ai project. See kit/house-kit/SEND.md');
    else if(!hasTrig&&!isClassic)g0.push('Send not wired: AtlasRing.config has neither a trigger id nor classic:true. Session project: make your own poke-only scheduled task (create_trigger, bound to your session) and set trigger:\'trig_...\'. Classic claude.ai project (no scheduled tasks): set classic:true and pass close:true on the closing tap. See kit/house-kit/SEND.md');
    else if(isClassic&&!/cfg\.classic/.test(html))g0.push('classic:true is set but the pasted atlas-ring is v1, which ignores it and sends every tap: paste atlas-ring v2 (kit/atlas-ring/atlas-ring.js)');
    else if(wrongThread)g0.push('Send rings the wrong thread: trigger is one this kit\'s own files have used (an audit thread). Make your own scheduled task. See kit/house-kit/SEND.md');
    if(!/fire_trigger/.test(html))g0.push('Send not wired: no fire_trigger call in the page');
  }
  if(g0.length&&!process.env.SKIP_G0){console.log('G0 not built from the house kit\n  '+g0.join('\n  '));console.log('FAIL: G0');return end(1)}
  // the page, with a whole document around it, and its copy in the computer's temporary folder, which stays there, as it always has
  const whole='<!doctype html><html><head><meta charset=utf8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover"><style>[hidden]{display:none!important}body{margin:0}</style></head><body>'+html+'</body></html>',tmp=path.join(os.tmpdir(),'polish-'+path.basename(file));
  let b,lib;const none=e=>{console.log(e.message.split('\nRequire stack')[0].trim().slice(0,400));return end(20)};try{lib=require('playwright')}catch(e){return none(e)}fs.writeFileSync(tmp,whole);try{b=await lib.chromium.launch()}catch(e){return none(e)}/* loaded here, after G0, so the kit gate runs wherever Node runs */
  const p=await b.newPage({viewport:{width:+W,height:800},reducedMotion:'reduce'});
  const errs=[];p.on('pageerror',e=>errs.push(e.message));
  // the browser has the address of the copy, and gets the page from here, each time it asks for it: two checks at once of pages with one name write the same copy
  let home;await p.route(u=>{const at=u.href.split(/[?#]/)[0];return at===(home??=at)},r=>r.fulfill({contentType:'text/html;charset=utf-8',body:whole}));
  await p.goto(pathToFileURL(tmp).href);await p.waitForTimeout(300);
  const report={};let fails=0;
  const run=async name=>{const r=await p.evaluate(INPAGE);const u=[...new Set(r.map(x=>x.join(': ')))];report[name]=u;fails+=u.length};
  if(mode==='deck'){
    const n=await p.evaluate(()=>document.getElementById('deck').children.length);
    for(let i=0;i<n;i++){await p.evaluate(i=>{const d=document.getElementById('deck');[...d.children].forEach((c,j)=>c.classList.toggle('cur',j===i));d.children[i].scrollIntoView({inline:'start'})},i);await p.waitForTimeout(150);await run('slide '+(i+1))}
  }else{
    // walk the free page by its big button, choosing the first option wherever one is needed
    for(let guard=0;guard<40;guard++){
      const name=await p.evaluate(()=>document.querySelector('#stage .eb')?.textContent||'?');
      await run(name);
      const moved=await p.evaluate(async()=>{
        const sleep=ms=>new Promise(r=>setTimeout(r,ms));
        const click=s=>{const e=document.querySelector(s);if(e){e.click();return true}return false};
        click('.opt');document.querySelectorAll('.grp').forEach(g=>g.querySelector('.chip')?.click());
        if(document.querySelector('.pair .pick')&&!document.querySelector('#map')){document.querySelectorAll('.pair').forEach(r=>r.querySelector('.pick').click());await sleep(400);return 'pick'}
        const go=document.querySelector('#go');if(!go)return false;
        if(go.getAttribute('aria-disabled')==='true'){const sk=document.querySelector('#skip');if(sk){sk.click();return 'skip'}return false}
        if(/^Back to my kit/.test(go.textContent))return false;
        go.click();return 'go'});
      if(!moved)break;await p.waitForTimeout(250);
      if(await p.evaluate(()=>!!document.querySelector('#buy'))){await run('atlas');await p.evaluate(()=>document.querySelector('#after').click());await p.waitForTimeout(250);await run('after');break}
    }
  }
  await b.close();
  for(const [k,v] of Object.entries(report))if(v.length)console.log(k+'\n  '+v.join('\n  '));
  if(errs.length)console.log('Script errors:',errs);
  console.log((fails||errs.length)?`FAIL: ${fails} issue(s) on ${Object.values(report).filter(v=>v.length).length} of ${Object.keys(report).length} screens`:`PASS: ${Object.keys(report).length} screens clean`);
  end(fails||errs.length?1:0);
})();
