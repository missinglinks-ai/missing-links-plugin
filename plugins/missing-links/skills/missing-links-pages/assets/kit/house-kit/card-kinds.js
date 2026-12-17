/* LOOKS (the author 6 Dec 19:31-19:35, Card Looks, 14 taps, all on the standard look): send = their screen (phone); connect = who sees what grid;
   decide = rows and rubric bars; review = the Army's four questions; score = Few bullet graph + weeks; alert = safety sign (signal word, if ignored,
   to avoid, time left); opportunity = effort x payoff 2x2; setup = steps with owner chips + loop; clash = evidence grid (ACH); you = trait radar;
   learn = draw-on; action/use = one full-width button (s.button); fyi = one-line ticker, picture behind a tap; done = DONE stamp + s.proof. */
/* card-kinds v1 (kit/house-kit/card-kinds.js). The author 3 Dec 2026 05:34Z asked for board-game-style card categories; picked at 05:39Z
   (Drawn Decisions round 3, all on our pick A): every card carries a top band with its kind and mark, on every storyboard from the next one.
   DECIDE = red seal, the ONLY kind with the seal, band "DECIDE · YOUR BALL"; LEARN = teal bulb; USE = blue key; DONE = green tick; FYI = grey eye.
   Use: put KindBand('decide') as the first child of each slide's content; slide objects carry kind:'decide'|'learn'|'use'|'done'|'fyi'.
   Needs part-colours.css (--c1 blue, --c3 teal, --c6 green) and the template's --seal, --ink2. Drawn reference: the card-kinds pattern in kit/house-kit/EXEMPLARS.md (KM/KC). */
window.KindBand=(function(){
  var K={decide:['DECIDE · YOUR BALL','var(--seal)','<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>'],
    learn:['LEARN','var(--c3)','<circle cx="12" cy="10" r="6"/><path d="M9.5 16.5h5M10 20h4"/>'],
    use:['USE','var(--c1)','<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v3M21 12v2"/>'],
    action:['ACTION · ONE STEP, ONE TAP','var(--seal)','<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>'],
    done:['DONE','var(--c6)','<path d="M5 12.5l4.5 4.5L19 7.5"/>'],
    score:['SCORE · COUNT AGAINST GOAL','var(--c5)','<path d="M5 20V12M10 20V8M15 20V14M20 20V5"/><path d="M3 20h18"/>'],
    alert:['ALERT · NEEDS YOUR EYES','var(--c4)','<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>'],
    opportunity:['OPPORTUNITY · WORTH A LOOK','var(--c0)','<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5l-5.3 2.9 1.2-6-4.5-4.1 6-.7z"/>'],
    setup:['SET-UP · EACH TICK NEEDS PROOF','var(--c1)','<path d="M4 6l2 2 3-3M4 13l2 2 3-3"/><path d="M12 7h8M12 14h8M12 20h8"/>'],
    clash:['CLASH · TWO SIDES DISAGREE','var(--c2)','<path d="M3 8h7M3 16h7M14 8h7M14 16h7"/><path d="M13 4l-2 16"/>'],
    you:['YOU · YOUR PORTRAIT, YOUR DIALS','var(--c3)','<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4.5-6 8-6s7 2 8 6"/>'],
    connect:['CONNECT · LEAST ACCESS, YOUR YES','var(--seal)','<path d="M9 2v6M15 2v6"/><path d="M6 8h12v4a6 6 0 0 1-12 0z"/><path d="M12 18v4"/>'],
    send:['SEND · NOTHING LEAVES WITHOUT YOUR TAP','var(--seal)','<path d="M3 11l18-8-8 18-2-8z"/><path d="M11 13l10-10"/>'],
    review:['REVIEW · WHAT HAPPENED','var(--c2,#7b4bb3)','<path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v5h5"/><path d="M12 8v4l3 2"/>'],
    fyi:['FYI','var(--ink2)','<path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6z"/><circle cx="12" cy="12" r="2.5"/>']};
  var css=document.createElement('style');css.textContent='.kband{display:flex;align-items:center;gap:6px;margin:0 0 6px;padding:4px 10px;border-radius:999px;width:max-content;font:700 10.5px/1 var(--text,system-ui);letter-spacing:.09em;color:var(--kc);background:color-mix(in srgb,var(--kc) 12%,transparent);border:1.5px solid var(--kc)}.kband svg{width:15px;height:15px;fill:none;stroke:var(--kc);stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.kband[data-kind=decide] svg circle:last-child{fill:var(--kc)}.kband[data-ball]{transition:color .3s,border-color .3s,background .3s}';
  document.head.appendChild(css);
  /* card-kinds v2 = decision card v2.0 (the author 3 Dec 2026 07:18Z, on a closing card's "DECIDE · YOUR BALL" band: "When I click "Decide" can this change?
     Because it says "Your ball" and then I click the button, shouldn't it be like, "Okay I threw the ball, now it's done"?").
     A Decide band has three states: open "DECIDE · YOUR BALL" (red seal) -> thrown "DECIDED · BALL WITH US" (the moment he taps) -> built "DONE · BUILT"
     (slide.built=true). KindDots.paint() sets every Decide band from ans; the closing card flips when its button is sent (atlas-close v3.1 calls paint).
     Set one by hand: KindBand.set(bandOrSection,'open'|'thrown'|'built'|'accepted').
     v2.2 (the author 07:33Z, receipt): built = "BUILT · YOUR OK" (the ball is back with him, red); accepted = "DONE · JOB CLOSED" (green) only at his Accept. */
  var S={accepted:['DONE · JOB CLOSED','var(--c6)','<path d="M3 12.5l4 4L15 7"/><path d="M10 15.5l1.5 1.5L21 7.5"/>'],open:['DECIDE · YOUR BALL','var(--seal)',K.decide[2]],thrown:['DECIDED · BALL WITH US','var(--c1)','<path d="M5 12.5l4.5 4.5L19 7.5"/>'],built:['BUILT · YOUR OK','var(--seal)','<path d="M5 12.5l4.5 4.5L19 7.5"/>']};
  function band(kind){var k=K[kind]||K.fyi;return '<p class="kband" data-kind="'+(K[kind]?kind:'fyi')+'"'+(kind==='decide'?' data-ball="open" role="status"':'')+' style="--kc:'+k[1]+'"><svg viewBox="0 0 24 24" aria-hidden="true">'+k[2]+'</svg>'+k[0]+'</p>'}
  band.set=function(el,state){if(!el)return;var b=el.matches&&el.matches('.kband')?el:(el.querySelector('.kband[data-kind=decide]')||el.querySelector('.kband'));if(!b||!S[state]||b.getAttribute('data-ball')===state)return;var k=S[state];
    b.setAttribute('data-ball',state);b.style.setProperty('--kc',k[1]);b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+k[2]+'</svg>'+k[0]};
  return band;
})();

/* card-closers v1 (the author 3 Dec 2026 06:37Z, circling Yes / Change on a LEARN card: "If it's learn and there's a feedback thing,
   it's a bit odd, right? It can be comments, for example, rather than yes/no").
   Only DECIDE cards ask Yes / Change (or picks). LEARN, USE, DONE and FYI cards close with "Got it" + "Add a comment".
   Use: in slideHtml, s.kind==='decide' ? tapHtml(s) : KindClose(s.kind,s.id)  (the say box with id say-<id> / w-<id> stays as it is).
   Taps record v:'got' or v:'comment' (with words). Send a comment by AtlasRing as kind 'comment'; it is answered in the next publish.
   Settled rule: pass only DECIDE slide ids to AtlasClose. A LEARN/FYI card never blocks "every slide is yes"; a comment on it is
   worked into the next round like a change note, but it does not turn Approve into Next round. check.js G10 fails a non-decide
   card that shows Yes / Change. */
window.KindClose=function(kind,id){
  if(kind==='decide')return '';
  return '<div class="tap kclose" data-kind="'+kind+'"><button class="y got" data-s="'+id+'" data-v="got">Got it</button><button class="c cm" data-s="'+id+'" data-v="comment">Add a comment</button></div>';
};

/* card-finder v1 = decision card v1.4 (the author 3 Dec 2026 06:41Z: "I don't know where the decide cards are").
   Use after the dots are drawn: KindDots(dots, SLIDES, ans). Decide slides' dots get the red seal ring; a "Your calls" chip is added
   to the top bar (before the dots) and jumps to the next Decide card he has not answered. Call KindDots.paint() whenever ans changes. */
window.KindDots=(function(){var o={};
  var css=document.createElement('style');css.textContent='.dots button.kd{box-shadow:0 0 0 2px var(--seal)}.calls{all:unset;cursor:pointer;flex:none;font:700 11px var(--text,system-ui);letter-spacing:.04em;color:var(--seal);border:1.5px solid var(--seal);border-radius:999px;padding:4px 9px;white-space:nowrap}.calls:focus-visible{outline:3px solid var(--seal);outline-offset:2px}.calls.done{color:var(--ok,#3f6b4a);border-color:var(--ok,#3f6b4a)}';document.head.appendChild(css);
  function ids(){return (o.slides||[]).filter(function(s){return s.kind==='decide'&&!s.final}).map(function(s){return s.id})}
  function balls(){(o.slides||[]).forEach(function(s){if(s.kind!=='decide'&&!s.final)return;var sec=document.getElementById('s-'+s.id);if(!sec||!window.KindBand||!KindBand.set)return;
    if(s.final&&sec.querySelector('.acrc'))return;var st=s.built?'built':(s.final?(sec.querySelector('.bigbtn.done,#approve.done')?'thrown':'open'):((o.ans&&o.ans[s.id])?'thrown':'open'));KindBand.set(sec,st)})}
  function paint(){balls();if(!o.btn)return;var d=ids(),open=d.filter(function(id){return !(o.ans&&o.ans[id])});
    o.btn.textContent=open.length?'Your calls · '+open.length:'Your calls ✓';o.btn.classList.toggle('done',!open.length);
    o.btn.setAttribute('aria-label',open.length?open.length+' decisions wait for you. Go to the next one':'Every decision on this page is answered')}
  function init(dots,slides,ans){o={dots:dots,slides:slides,ans:ans};var d=ids();
    (slides||[]).forEach(function(s,i){if(s.kind==='decide'&&dots.children[i]){dots.children[i].classList.add('kd');dots.children[i].setAttribute('aria-label',(dots.children[i].getAttribute('aria-label')||'')+' (your call)')}});
    if(!d.length)return;var b=document.createElement('button');b.className='calls';b.type='button';o.btn=b;dots.parentNode.insertBefore(b,dots);
    b.onclick=function(){var open=ids().filter(function(id){return !(o.ans&&o.ans[id])});var id=(open[0]||ids()[0]);var el=document.getElementById('s-'+id);if(el)el.scrollIntoView({behavior:'smooth',inline:'start',block:'nearest'})};paint()}
  init.paint=paint;return init;})();

/* card-moved v1 = decision card v1.7 (the author 3 Dec 2026 07:08Z: "that answer that I gave also adjusts other things... some others might become no.
   That's the whole alignment, thoughtful disagreement process"). In a next round, every card reworked because of an answer elsewhere carries
   s.moved={because:'card 3: "your words"', what:'what changed'}; put KindMoved(s) right after KindBand. Add the id to REDONE so it asks again. */
window.KindMoved=function(s){if(!s||!s.moved)return '';var e=function(t){return String(t||'').replace(/[&<>]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})};
  if(!document.getElementById('kmoved-css')){var c=document.createElement('style');c.id='kmoved-css';c.textContent='.kmoved{margin:0 0 6px;padding:6px 10px;border-radius:10px;font-size:13px;line-height:1.4;border:1.5px dashed var(--c4,#cf6f22);background:color-mix(in srgb,var(--c4,#cf6f22) 9%,transparent);color:var(--ink,#222)}.kmoved b{color:var(--c4,#cf6f22);font-weight:700}';document.head.appendChild(c)}
  return '<p class="kmoved"><b>Changed because you said</b> '+e(s.moved.because)+(s.moved.what?'. '+e(s.moved.what):'')+'</p>'};

/* card-tie v1 = decision card v2.1 (the author 3 Dec 2026 07:29Z: "The onus is also to make sure that the teaching gives enough information. I think right now
   the teaching gives you concepts but it doesn't tie it all together, right? Why is that thing being taught and why is it important in our design?
   What if the research is wrong, right, because sometimes the research is actually wrong").
   Every LEARN card and every card with a Did you know box carries s.tie = {why, sure, ifwrong}:
     why     = one line: what this changes in OUR design / which call it feeds ("So card 5 caps open decisions at 10, not 25.")
     sure    = how sure we are, plainly ("Strong in teams; untested on one person.")
     ifwrong = what we would see, and what we would do then ("If you finish fewer with a cap, we lift it.")
   KindTie(s) shows "why" in view and keeps "how sure / if it is wrong" one tap away. Put it right after the Did you know box. */
window.KindTie=(function(){
  var css=document.createElement('style');css.textContent='.ktie{margin:6px 0 2px;border-left:3px solid var(--c1,#3a6ea5);padding:2px 0 2px 9px;font-size:13.5px;line-height:1.38}.ktie .kt1{margin:0}.ktie .kt1 b{font:700 12px var(--text,system-ui);letter-spacing:.04em;color:var(--c1,#3a6ea5)}.ktie details{margin-top:3px}.ktie summary{cursor:pointer;font:700 12.5px var(--text,system-ui);color:var(--ink2,#666);list-style:none}.ktie summary::before{content:"+ "}.ktie details[open] summary::before{content:"– "}.ktie summary:focus-visible{outline:3px solid var(--seal,#c33);outline-offset:2px}.ktie .kt2{margin:3px 0 0;color:var(--ink,#222)}';document.head.appendChild(css);
  function e(x){return String(x||'').replace(/[&<>]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})}
  return function(s){var t=s&&s.tie;if(!t)return '';return '<div class="ktie"><p class="kt1"><b>WHY THIS, HERE</b> '+e(t.why)+'</p>'+(t.sure||t.ifwrong?'<details><summary>How sure, and what if it is wrong?</summary><p class="kt2">'+e(t.sure)+(t.sure&&t.ifwrong?' ':'')+e(t.ifwrong)+'</p></details>':'')+'</div>'};
})();

/* card-why v1 = decision card v2.3 (the author 3 Dec 2026 07:44Z: "Maybe some things are just "drop it" or "why are we even doing this?" The Elon rule, I think,
   sounds like a universal filter that we should be like, "why are we doing this again?""; 07:46Z: "No I think that's wrong, right? I don't know if we should
   drop it or not. I think it's like, "Why are we doing this again?" It should already have been researched. If the answer is "I actually don't know why
   we're doing this," maybe you know something I don't. If not then maybe "drop it" is the recommendation and it should have already found out: by dropping
   it, you know what actually happens. What are the benefits?").
   Every Decide card carries s.whydo, researched BEFORE it reaches him:
     {why:'why we are doing this, one line', ifdrop:'what actually happens if we drop it', gain:'what dropping it gains'}
   or, when we honestly found no reason: {unknown:true, ifdrop, gain} -> the card says so and our pick (rec) must be the drop option (s.drop = its key).
   No "Drop it" button on every card: dropping is an option only when it is the honest answer. KindWhy(s) renders it; put it right after the title. */
window.KindWhy=(function(){
  var css=document.createElement('style');css.textContent='.kwhy{margin:4px 0 8px;border-left:3px solid var(--seal,#c33);padding:2px 0 2px 9px;font-size:13.5px;line-height:1.38}.kwhy .kw1{margin:0}.kwhy .kw1 b{font:700 12px var(--text,system-ui);letter-spacing:.04em;color:var(--seal,#c33)}.kwhy details{margin-top:3px}.kwhy summary{cursor:pointer;font:700 12.5px var(--text,system-ui);color:var(--ink2,#666);list-style:none}.kwhy summary::before{content:"+ "}.kwhy details[open] summary::before{content:"– "}.kwhy summary:focus-visible{outline:3px solid var(--seal,#c33);outline-offset:2px}.kwhy .kw2{margin:3px 0 0}';document.head.appendChild(css);
  function e(x){return String(x||'').replace(/[&<>]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})}
  return function(s){var w=s&&s.whydo;if(!w)return '';
    var head=w.unknown?'We found no good reason. You may know one; if not, our pick is to drop it.':e(w.why);
    return '<div class="kwhy"><p class="kw1"><b>WHY ARE WE DOING THIS?</b> '+head+'</p>'+(w.ifdrop||w.gain?'<details><summary>If we drop it</summary><p class="kw2">'+e(w.ifdrop)+(w.gain?' Gain: '+e(w.gain):'')+'</p></details>':'')+'</div>'};
})();
