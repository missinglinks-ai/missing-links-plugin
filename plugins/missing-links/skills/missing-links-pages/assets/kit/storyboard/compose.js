// Compose: a storyboard from a list of cards (kit addition, 8 Dec 2026; the author 22:10 BKK "Execute" on
// "design each card kind on its own page, combine them into a storyboard on request").
//
//   node compose.js <recipe.js> <out-dir>      writes <out-dir>/content.js, then builds <out-dir>/<key>.html with build.js (all gates run)
//
// recipe.js exports {title, header, key, roundFrom, news, voice?, signoff:'the closing question', cards:[...]}. Each card is ONE of:
//   'path/to/slides.raw.js#cardId'   or   'path/to/content.js#cardId'   take that card as it is from any page's source
//        (paths are relative to the recipe; a content.js is required so its slides text comes with its own values filled in)
//   'path#cardId>newId'                same, renamed (when two pages use the same card id)
//   '{id:...,kind:...}'                a card written here, as slide text (use KD.<kind>({...}) for its picture)
// The closing decide card (final) is added from signoff. The plain-text article is made from every card's eyebrow, title and why.
const fs=require('fs'),path=require('path'),{execFileSync}=require('child_process');
// one card's text out of a slides string: from "{id:'x'" to its matching brace, skipping strings and template literals
function cut(src,id){const at=src.search(new RegExp(`\\{id:\\s*['"]${id.replace(/[-]/g,'\\-')}['"]`));if(at<0)return null;
  let d=0,i=at,q=null;for(;i<src.length;i++){const c=src[i];
    if(q){if(c==='\\'){i++;continue}if(c===q)q=null;else if(q==='`'&&c==='$'&&src[i+1]==='{'){/* ${...} inside a template: count its braces too */let e=1;i+=2;for(;i<src.length&&e;i++){if(src[i]==='{')e++;else if(src[i]==='}')e--}i--}continue}
    if(c==="'"||c==='"'||c==='`'){q=c;continue}if(c==='{')d++;else if(c==='}'){d--;if(!d)return src.slice(at,i+1)}}
  return null}
function slidesOf(file){if(/content\.js$/.test(file)){delete require.cache[require.resolve(file)];return require(file).slides}return fs.readFileSync(file,'utf8')}
function card(ref,base){if(/^\s*\{/.test(ref))return ref.trim();
  const m=ref.match(/^(.+?)#([\w-]+)(?:>([\w-]+))?$/);if(!m)throw new Error('card reference not understood: '+ref);
  const file=path.resolve(base,m[1]);let txt=cut(slidesOf(file),m[2]);if(!txt)throw new Error(`card ${m[2]} not found in ${file}`);
  /* a card taken from another page drops that page's 'changed because you said' note: it was about that page's last round */
  txt=txt.replace(/,?\s*moved:\{because:(?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"),what:(?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")\}/,'');
  return m[3]?txt.replace(/^\{id:\s*['"][\w-]+['"]/,`{id:'${m[3]}'`):txt}
const strip=x=>String(x||'').replace(/<[^>]+>/g,'').replace(/\s+/g,' ').trim();
function article(slides,title){let S;try{S=eval('(['+slides+'\n])')}catch(e){throw new Error('composed slides do not parse: '+e.message)}
  return `<h2>${title}</h2>\n`+S.map((s,i)=>`<p><b>${i+1}. ${strip(s.eb)}</b> ${strip(s.t)} ${strip(s.why)}</p>`).join('\n')}
const [rf,outDir]=process.argv.slice(2);if(!rf||!outDir){console.log(fs.readFileSync(__filename,'utf8').split('\n').slice(0,14).join('\n'));process.exit(0)}
const R=require(path.resolve(rf)),base=path.dirname(path.resolve(rf));
/* recipe.moved = {cardId:{because,what}}: this round's own 'changed because you said' note for a redone card */
const parts=R.cards.map(c=>card(c,base)).map(t=>{const id=(t.match(/^\{id:\s*['"]([\w-]+)/)||[])[1],mv=R.moved&&R.moved[id];return mv?t.replace(/^\{id:\s*['"][\w-]+['"]/,m=>m+',moved:'+JSON.stringify(mv)):t});const ids=parts.map(p=>(p.match(/^\{id:\s*['"]([\w-]+)/)||[])[1]);
const dup=ids.filter((x,i)=>ids.indexOf(x)!==i);if(dup.length)throw new Error('two cards share an id: '+dup.join(', ')+' (rename one: path#id>newId)');
/* recipe.closing = raw slide text: ends the deck with that card instead of a sign-off, for a call that lives on another page (one page per call, 9 Dec 11:04) */
const slides='\n'+parts.join(',\n\n')+(R.closing?',\n\n'+R.closing:`,\n\n{id:'signoff',kind:'decide',eb:'Your call',t:${JSON.stringify(R.signoff||'Is this storyboard right?')},final:true}`);
const content={title:R.title,header:R.header||R.title,key:R.key,artifact:R.artifact||null,version:R.version||1,orders:[],receipt:null,trigger:null,classic:true,
  round:R.round||1,roundFrom:R.roundFrom||null,redone:R.redone||{},voice:R.voice||{voice:'buttery',rate:1},news:R.news||null,slides,article:article(slides,R.title)};
fs.mkdirSync(outDir,{recursive:true});const cf=path.join(outDir,'content.js');fs.writeFileSync(cf,'module.exports='+JSON.stringify(content,null,1)+';\n');
console.log(`composed ${parts.length} cards (+ closing card) into ${cf}: ${ids.join(', ')}`);
try{execFileSync('node',[path.join(__dirname,'build.js'),'build',cf,path.join(outDir,R.key+'.html')],{stdio:['ignore','inherit','inherit']})}
catch(e){process.exitCode=e.status||1}     // what the build says goes out as it comes, and its exit is this one's
