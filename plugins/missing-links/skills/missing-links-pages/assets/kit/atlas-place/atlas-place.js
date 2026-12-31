/* atlas-place v2 (kit/atlas-place/atlas-place.js), pasted inline after the deck is drawn.
   v2 adds WHAT'S NEW. The author, 3 Dec 2026 04:14Z: "it really needs a very very tight loop on 'you said this' and 'you showed this'...
   If it's something new that you want to show me on something that already existed, then it needs to be more guided...
   something blinks that says, 'Okay what's new? This is the place that I want you to focus on.'"
   init({...,news:{id:'<slide id>',ver:'<unique per update>',say:'<the same words the update message uses>',el:'<optional CSS selector>'}})
   An unseen news item wins over his last place: the page opens on that slide, the thing blinks, and a note says what is new.
   Once he has looked at it, place memory takes over again. Pass news:null when an update adds nothing new.
   v2.1 NEVER MOVE HIM MID-ROUND. The author, 3 Dec 2026 04:27Z: "when these artefacts are changed in place, the screen moves from the screen
   I'm at to the new screen, which is disruptive... I have to be able to go through the entire experience and then I do round 2."
   If he was on this page in the last 15 minutes, the page stays on his slide; the news shows as a tap-to-see note and a ringed dot.
   The author, 3 Dec 2026 03:37Z: "when I go to an artefact and I'm on page 4 and then I close the artefact, it remembers where I ended...
   every time I click it, it starts from the beginning and I don't know if I actually went through it."
   Remembers, per person: the last slide, and every slide seen. Reopens there, marks seen dots, and says so.
   Saved to db data/users/<id>/place-<key> (private to the viewer; needs capabilities db + user), with localStorage as a fast first guess. */
window.AtlasPlace=(function(){
  var st={key:'page',seen:{},slide:0,newsSeen:''},deck,dots,ids,db,uid,tm,ready=false,news=null,newsShown=false,deferred=false;
  function lsGet(){try{return JSON.parse(localStorage.getItem('atlas-place:'+st.key)||'null')}catch(e){return null}}
  function lsSet(v){try{localStorage.setItem('atlas-place:'+st.key,JSON.stringify(v))}catch(e){}}
  function cur(){return Math.round(deck.scrollLeft/Math.max(1,deck.clientWidth))}
  function mark(){if(!dots)return;[].forEach.call(dots.children,function(d,i){if(st.seen[ids[i]])d.setAttribute('data-seen','');else d.removeAttribute('data-seen')})}
  function note(t){var n=document.getElementById('atlas-place-note');if(!n){n=document.createElement('p');n.id='atlas-place-note';n.setAttribute('role','status');
      document.body.appendChild(n)}
    n.textContent=t;n.hidden=false;n.onclick=note.tap||null;n.style.cursor=note.tap?'pointer':'';note.tap=null;n.classList.toggle('new',!!note.isNew);clearTimeout(note.t);note.t=setTimeout(function(){n.hidden=true},note.isNew?12000:6000);note.isNew=false}
  function data(){return {slide:st.slide,id:ids[st.slide]||'',seen:Object.keys(st.seen),newsSeen:st.newsSeen,of:ids.length,at:new Date().toISOString()}}
  function save(){var v=data();lsSet(v);if(db&&uid){try{db.collection('data/users/'+uid).doc('place-'+st.key).set(v).catch(function(){})}catch(e){}}}
  function settle(){setTimeout(function(){try{window.AtlasClose&&AtlasClose.paint()}catch(e){}},0);var c=cur();st.slide=c;if(news&&newsShown&&ids[c]===news.id)st.newsSeen=news.ver;if(ids[c]&&!st.seen[ids[c]]){st.seen[ids[c]]=1;mark()}if(ready)save()}
  function onScroll(){clearTimeout(tm);tm=setTimeout(settle,350)}
  function showNews(){var i=ids.indexOf(news.id);if(i<0)return false;newsShown=true;deferred=false;var n0=document.getElementById('atlas-place-note');if(n0)n0.onclick=null;st.slide=i;
    deck.children[i].scrollIntoView({behavior:'auto',inline:'start',block:'nearest'});
    var c=deck.children[i],t=(news.el?c.querySelector(news.el):[].find.call(c.querySelectorAll('.fig,figure,.card,svg'),function(e){return e.getBoundingClientRect().width>24}))||c; /* the picture, never one of the card's icons, which are 15 pixels wide */t.classList.add('atlas-new');
    if(dots&&dots.children[i])dots.children[i].classList.add('atlas-new-dot');
    setTimeout(function(){t.classList.remove('atlas-new')},9000);
    note.isNew=true;note('New: '+news.say+' (slide '+(i+1)+' of '+ids.length+')');return true}
  function restore(v,from){if(!v)return;(v.seen||[]).forEach(function(k){if(ids.indexOf(k)>-1)st.seen[k]=1});
    if(v.newsSeen&&!st.newsSeen)st.newsSeen=v.newsSeen;mark();
    if(news&&st.newsSeen!==news.ver&&!deferred){var recent=v.at&&(Date.now()-Date.parse(v.at)<15*60e3);
      if(!recent){if(!newsShown)showNews();return}
      deferred=true;var k=ids.indexOf(news.id);if(dots&&dots.children[k])dots.children[k].classList.add('atlas-new-dot');
      setTimeout(function(){note.isNew=true;note.tap=showNews;note('New: '+news.say+'. Tap to see it, or carry on.')},50)}
    var i=v.id&&ids.indexOf(v.id)>-1?ids.indexOf(v.id):Math.min(v.slide||0,ids.length-1);
    if(i>0&&cur()===0){st.slide=i;deck.children[i].scrollIntoView({behavior:'auto',inline:'start',block:'nearest'});
      var n=Object.keys(st.seen).length;note('Picked up where you left off: slide '+(i+1)+' of '+ids.length+'. You have seen '+n+' of '+ids.length+'.')}}
  async function init(o){deck=o.deck;dots=o.dots;ids=o.ids;st.key=o.key||st.key;news=o.news&&o.news.id&&o.news.ver?o.news:null;
    var css=document.createElement('style');css.textContent='.dots button[data-seen]:not(.y):not(.c){background:var(--ink2)}#atlas-place-note{position:fixed;z-index:20;bottom:calc(env(safe-area-inset-bottom,0px) + 16px);left:16px;right:16px;margin:0 auto;max-width:420px;box-sizing:border-box;padding:8px 12px;border-radius:12px;background:var(--card,#fff);border:1px solid var(--rule,#ccc);box-shadow:0 6px 18px rgba(31,42,68,.12);font:13px/1.35 var(--text,system-ui);color:var(--ink,#222);text-align:center}#atlas-place-note.new{border:2px solid var(--seal,#c2412d);font-weight:600}.atlas-new{outline:3px solid var(--seal,#c2412d);outline-offset:4px;border-radius:12px;animation:atlasBlink 1s ease-in-out 6}.dots .atlas-new-dot{box-shadow:0 0 0 3px var(--seal,#c2412d)}@keyframes atlasBlink{50%{outline-color:transparent}}@media (prefers-reduced-motion:reduce){.atlas-new{animation:none}}';document.head.appendChild(css);
    st.seen[ids[0]]=1;restore(lsGet(),'local');if(news&&!newsShown&&!deferred&&st.newsSeen!==news.ver)showNews();mark();deck.addEventListener('scroll',onScroll);ready=true;
    addEventListener('pagehide',settle);document.addEventListener('visibilitychange',function(){if(document.visibilityState==='hidden')settle()});
    try{db=await claude.use('db');var u=await claude.use('user');uid=u&&await u.id()}catch(e){db=null}
    if(db&&uid){try{var s=await db.collection('data/users/'+uid).doc('place-'+st.key).get();var v=s&&(s.exists===undefined||s.exists)&&(typeof s.data==='function'?s.data():s);if(v&&v.at)restore(v,'db')}catch(e){}}
    save()}
  return {init:init,seen:function(){return Object.keys(st.seen)}};
})();
