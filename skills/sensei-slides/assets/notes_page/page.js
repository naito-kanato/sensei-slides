const secs=[...document.querySelectorAll('section')],links=[...document.querySelectorAll('nav a')];
let cur=0;
function mark(i){cur=i;secs.forEach((s,k)=>s.classList.toggle('cur',k===i));links.forEach((a,k)=>a.classList.toggle('on',k===i));
 try{follow(i)}catch(e){}}   // 右のサイドバーも、読んでいる枚へ付いていく（初めの1回は、まだ定義の前）
let goAt=0;   // 番号で飛んだ直後は、飛んだ先の印のまま（最後の枚は上まで送れず、前の枚が画面の上に残るため）
function go(i){i=Math.max(0,Math.min(secs.length-1,i));goAt=Date.now();secs[i].scrollIntoView({block:'start'});mark(i);history.replaceState(null,'','#s'+(i+1));}
const tgt=e=>e.target instanceof Element?e.target:document.body;
document.addEventListener('keydown',e=>{if(tgt(e).closest('input,textarea,.jsctl')||e.ctrlKey||e.metaKey||e.altKey)return;
 if(['ArrowRight','ArrowDown','j','PageDown',' '].includes(e.key)){e.preventDefault();go(cur+1);}
 if(['ArrowLeft','ArrowUp','k','PageUp'].includes(e.key)){e.preventDefault();go(cur-1);}});
// 印は、半分以上見えている枚のうち一番上の枚に付ける（縦に長い画面で2枚が見えているとき、下の枚に付くことがあった）。スクロールのたびに枚の位置から決める
function pickCur(){if(Date.now()-goAt<800)return;const H=innerHeight;
 for(let k=0;k<secs.length;k++){const r=secs[k].getBoundingClientRect();if(Math.min(r.bottom,H)-Math.max(r.top,0)>r.height/2){if(k!==cur)mark(k);return}}}
addEventListener('scroll',pickCur,{passive:true});addEventListener('resize',pickCur);
/* 読み込み直したとき（「新しい版を読みこむ」・F5）は、見ていた位置から始める。ページを離れるときに、画面のいちばん上に見えている原稿の段落と、その画面の中の高さを
   このタブに覚え、同じ段落を同じ高さに置く（作り直して枚や段落が増えてもずれないよう、段落の文で探す。無ければ同じ枚の頭）。前は番地の #s3 が勝ち、最後に番号で飛んだ枚の頭へ戻っていた。
   並びは、一覧が開く・画像がそろうまでに動くので、load のあとまで置き直す（そのあいだに自分で動かしたら触らない） */
const POSKEY='zemi-pos:'+location.pathname;let posOK=false,posTouched=false;
const POS=(()=>{try{const n=performance.getEntriesByType('navigation')[0];return n&&/^(reload|back_forward)$/.test(n.type)?JSON.parse(sessionStorage.getItem(POSKEY)||'null'):null}catch(e){return null}})();
const posP=s=>[...s.querySelectorAll('.notes p')],posTxt=p=>p.textContent.trim().slice(0,60);
function savePos(){if(!posOK&&!posTouched)return;const y=Math.max(0,document.querySelector('header').getBoundingClientRect().bottom)+4;
 for(let i=0;i<secs.length;i++){if(secs[i].getBoundingClientRect().bottom<=y)continue;
  const p=posP(secs[i]).find(q=>q.getBoundingClientRect().bottom>y);
  try{sessionStorage.setItem(POSKEY,JSON.stringify({s:i,t:p?posTxt(p):'',top:Math.round((p||secs[i]).getBoundingClientRect().top)}))}catch(e){}return}}
function restorePos(){if(!POS||posTouched||!secs.length)return;const s=secs[Math.min(POS.s,secs.length-1)],same=q=>posTxt(q)===POS.t;
 const p=POS.t&&(posP(s).find(same)||secs.flatMap(posP).find(same));
 scrollBy({top:(p||s).getBoundingClientRect().top-(p||!POS.t?POS.top:document.querySelector('header').offsetHeight+8),behavior:'instant'});pickCur()}
['wheel','touchstart','pointerdown','keydown'].forEach(t=>addEventListener(t,()=>{posTouched=true},{passive:true,capture:true}));
addEventListener('pagehide',savePos);addEventListener('beforeunload',savePos);
addEventListener('load',()=>{restorePos();setTimeout(restorePos,250);setTimeout(()=>{posOK=true},320)});
const h=location.hash.match(/^#s(\d+)$/);
if(POS){try{history.scrollRestoration='manual'}catch(e){}mark(Math.min(POS.s,secs.length-1));restorePos()}else if(h)go(+h[1]-1);else mark(0);

/* ================= コメント機能 =================
   文章：コメントモードで原稿の文章を選ぶ → その範囲にコメント（引用＋前後の文脈＋文字位置で記録）
   スライド：コメントモードでスライド画像をドラッグ → 囲んだ範囲にコメント（画像に対する 0〜1 の割合で記録）
   ライブのページ（http://localhost）だけが書ける：コメントは作業フォルダ（コメントの置き場）に自動で保存。ファイルで開いたページは読むだけ（RO） */
/* ライブ：live_server.py が出しているページ（http://localhost:…）のときだけ on になる（ファイルをじかに開いたときは偽） */
const LIVE_OK=/^https?:$/.test(location.protocol)&&/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
/* 読むだけ（RO）：ライブでないページ（ファイルをじかに開いた・人に渡した）。コメントと答えは全部見えるが、書けない（書こうとすると
   「AI に『ライブで開いて』と頼む」の案内）。コメントはページの中（答えの欄の comments。ライブのサーバーが live.json から入れる）から読む。
   このページのライブのサーバーが動いていれば、ライブの番地へ移る（下の liveProbe） */
const FILEMODE=!LIVE_OK&&document.body.dataset.mode==='file',FSA=FILEMODE&&typeof window.showDirectoryPicker==='function';
const RO=!LIVE_OK&&!FILEMODE;
/* 保存の鍵：ページの題。ライブのページは、ページの印（data-page-id。回の作業フォルダの live_id の乱数）も足す（題と名前が同じ別の作業フォルダのページが、前に同じ番地を
   使っていても、その保存を読まない）。DKEY：消した印（下の mergeC） */
const PAGE_ID=document.body.dataset.pageId||'';
const KEY='zemi-comments:'+document.title+(LIVE_OK&&PAGE_ID?'@'+PAGE_ID:''),DKEY=KEY+':deleted';
const $=s=>document.querySelector(s);
/* タイトルを押すと、枚の番号の列・枚数・操作の説明をたたむ・開く（どの幅でも）。狭い画面はたたんで始め、広い画面は前に選んだほう（ブラウザが覚える） */
const HFKEY='zemi-headfold',NARROW=matchMedia('(max-width:899px)');
try{$('header').classList.toggle('fold',NARROW.matches||localStorage.getItem(HFKEY)==='1')}catch(e){$('header').classList.toggle('fold',NARROW.matches)}
$('header h1').addEventListener('click',()=>{const f=$('header').classList.toggle('fold');if(!NARROW.matches)try{localStorage.setItem(HFKEY,f?'1':'0')}catch(e){}});
let C=[],on=false,drag=null,pop=null,IT=[];
const D0=(()=>{try{return JSON.parse(document.getElementById('cm-answers').textContent)||{}}catch(e){return{}}})(),A=Array.isArray(D0.answers)?D0.answers:[],
  AM=Object.fromEntries(A.map(a=>[a.id,a])),SEENKEY='zemi-seen:'+document.title,PANELKEY='zemi-panel:'+document.title,opened=new Set();
let seen={},selId=null,touched=0;
/* 答えの開け閉め：opened＝開いた答え、shut＝たたんだ答え（未読の答えは開いて出すが、「全部たたむ」・自分でたたんだものは閉じる） */
const shut=new Set();try{seen=JSON.parse(localStorage.getItem(SEENKEY)||'{}')}catch(e){}
/* ライブ：live_server.py が出しているページ（http://localhost:…）のときだけ on になる。ファイルをじかに開いたときは、今までどおり */
const LIVE={on:false,v:'',cv:null,path:'',html0:null,working:new Set(),wk:'',attend:false,got:new Set()};
const FIRST_SEEN=(()=>{try{return localStorage.getItem(SEENKEY)===null}catch(e){return false}})();
/* 消したコメント・追加のコメントの id（消した印）。重ねるとき（mergeC）に、別のタブや作業フォルダの保存から戻さないために残す */
let DEL=new Set();
function load(){if(RO){C=(Array.isArray(D0.comments)?D0.comments:[]).filter(c=>c&&typeof c==='object'&&typeof c.id==='string').map(c=>Object.assign({},c));legacyLoad();return}
  try{C=JSON.parse(localStorage.getItem(KEY)||'[]')}catch(e){C=[]}
  try{DEL=new Set((JSON.parse(localStorage.getItem(DKEY)||'[]')||[]).filter(x=>typeof x==='string'))}catch(e){}
  // ファイルで書ける形：ページに入っているコメント（置き場から入れた分）と、このブラウザの保存を重ねる（消した印は戻さない）
  if(FILEMODE&&Array.isArray(D0.comments))C=mergeC(D0.comments.filter(c=>c&&typeof c.id==='string'),C,DEL)}
function saveDel(){try{if(DEL.size)localStorage.setItem(DKEY,JSON.stringify([...DEL]))}catch(e){}}
function save(){if(RO)return;saveDel();try{localStorage.setItem(KEY,JSON.stringify(C))}catch(e){if(!LIVE.on&&!FSA)alert('ブラウザに保存できませんでした。「書き出し」でファイルに残してください。')}
  livePush();fsPush()}   // ライブ中は、作業フォルダ（comments/live.json）にも保存する
function saveLocal(){saveDel();try{localStorage.setItem(KEY,JSON.stringify(C))}catch(e){}}
/* 2つのコメントの集まりを重ねる（ライブで、作業フォルダの保存 a と、このページのコメント b）。全部を上書きしないで重ねるので、
   別のタブで書いた分・読めないあいだに書いた分が消えない。決まり：消した印（del）の id は、どちらにあっても戻さない。
   同じ id は、あとで書いた方（updated、なければ created の新しい方。同じなら a）。片方にしか無いものは足す。
   番号がぶつかったら、足す側（b にだけある物）の番号を付け直す（a の番号は、答えのキー #N に使われうるので変えない）。
   追加のコメント（replies）も同じ決まりで、コメントごとに重ねる */
const wrote=x=>x.updated||x.created||'';
function mergeRs(a,b,del){const out=(a||[]).filter(r=>!del.has(r.id)).map(r=>Object.assign({},r));
  (b||[]).forEach(r=>{if(del.has(r.id))return;const j=out.findIndex(x=>x.id===r.id);
    if(j>=0){if(wrote(r)>wrote(out[j]))out[j]=Object.assign({},r,{n:out[j].n});return}
    const k=Object.assign({},r);if(out.some(x=>x.n===k.n))k.n=out.reduce((m,x)=>Math.max(m,x.n||0),0)+1;out.push(k)});
  return out}
function mergeC(a,b,del){const out=[],by=new Map();
  (a||[]).forEach(c=>{if(del.has(c.id))return;const{lost,...k}=c;if(k.replies)k.replies=mergeRs(k.replies,[],del);out.push(k);by.set(k.id,k)});
  let top=out.reduce((m,c)=>Math.max(m,c.n||0),0);
  (b||[]).forEach(c=>{if(del.has(c.id))return;const{lost,...k}=c,o=by.get(c.id);
    if(!o){if(out.some(x=>x.n===k.n))k.n=++top;else top=Math.max(top,k.n);if(k.replies)k.replies=mergeRs(k.replies,[],del);out.push(k);by.set(k.id,k);return}
    const rs=(o.replies||k.replies)?mergeRs(o.replies,k.replies,del):null;
    if(wrote(k)>wrote(o)){const n=o.n;Object.keys(o).forEach(x=>{delete o[x]});Object.assign(o,k,{n})}
    if(rs)o.replies=rs;else delete o.replies});
  return out}
function nextN(){return C.reduce((m,c)=>Math.max(m,c.n),0)+1}
function uid(){return 'c'+Date.now().toString(36)+Math.random().toString(36).slice(2,6)}
function esc(s){return String(s).replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]))}
/* ---- コメントへのコメント（追加のコメント）：c.replies＝[{id, n, comment, created, updated?, of?, on?, quote?, rect?}]。番号は #3-1（もとの番号-追加の番号）。
   of・on はどこへのコメントか（of＝"#3" か "#3-1"、on＝ans 答えの文・fig 答えの図（rect は図に対する 0〜1 の割合）・cm コメントの文）。
   答えは id で引く（answers_add.py のキーは "#3-1"）。ページに入っている答えにだけある追加のコメントは PR に（ブラウザに無いもの。保存しない）（REPLY-BEGIN） */
let PR=new Map();
const RS=c=>{const P=PR.get(c.id);return P?[...(c.replies||[]),...P].sort((p,q)=>p.n-q.n):(c.replies||[])},ents=c=>[c,...RS(c)];
const keyOf=(c,r)=>'#'+c.n+(r?'-'+r.n:'');
function nextRn(c){return RS(c).reduce((m,r)=>Math.max(m,r.n||0),0)+1}
function findAny(id){for(const c of IT){if(c.id===id)return{c,r:null};const r=RS(c).find(x=>x.id===id);if(r)return{c,r}}return null}
function byKey(k){const m=String(k||'').match(/^#?(\d+)(?:-(\d+))?$/);if(!m)return null;const c=IT.find(x=>String(x.n)===m[1]);if(!c)return null;
  if(!m[2])return{c,r:null};const r=RS(c).find(x=>String(x.n)===m[2]);return r?{c,r}:null}
const ofText=(k,on)=>(L['of_'+on]||L.of_ans).replace('{k}',k);
const ofHtml=r=>esc(L['of_'+(r.on||'ans')]||L.of_ans).replace('{k}','<a class="rf" data-ref="'+esc(String(r.of).replace(/^#/,''))+'" title="'+esc(L.ref_t)+'">'+esc(r.of)+'</a>');
/* 書き出しに入れるコメントの項目（ページに入っている答えにしかないコメントに、追加のコメントを足すとき、このブラウザのコメントに写す） */
const CKEEP=['id','n','slide','kind','quote','start','end','prefix','suffix','rect','q','comment'];
function ensureC(id){let c=C.find(x=>x.id===id);if(c)return c;const p=IT.find(x=>x.id===id);if(!p)return null;
  c={};CKEEP.forEach(k=>{if(p[k]!==undefined)c[k]=p[k]});c.created=new Date().toISOString();C.push(c);return c}
/* （REPLY-END） */
/* ---- 動かせる図（答えの js。JSFIG-BEGIN） ----
   答えの欄の "jsfig"（描画部品 assets/jsfig.js。動かせる図のある答えがあるときだけ入る）と、答えの jsrc（図のスクリプト ans/名前.js の中身）を、
   ここで1回ずつ動かす（外のファイルは読まないので、ファイルをじかに開いても動く。図のスクリプトに誤りがあっても、ほかの図とページは動く）。
   一覧では止まった図（答えの fig）を出しておき、図が描けたら canvas とつまみに置きかえる（描けなければ止まった図のまま）。
   つまみの値は、答えの id と図の名前で覚える（一覧の描き直し・ライブの描き直し・大きく見る図で、値を保つ）。ライブで図のスクリプトが変わったときだけ、最初の値に戻る */
const JSR={},BLANK='data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
function runJs(src){try{const s=document.createElement('script');s.textContent=src;document.head.appendChild(s);s.remove()}catch(e){}}
function jsLib(src){if(!window.PF&&src)runJs(src);if(window.PF&&PF.words)PF.words({play:L.js_play,fail:L.js_fail,sep:L.js_sep})}
const jsNm=a=>a&&a.js?String(a.js).replace(/^.*\//,'').replace(/\.js$/,''):'';
function jsReg(){if(!window.PF)return;A.forEach(a=>{const n=jsNm(a);if(n&&a.jsrc&&JSR[n]!==a.jsrc){JSR[n]=a.jsrc;runJs(a.jsrc)}})}
const jsName=a=>{const n=jsNm(a);return n&&window.PF&&PF.has(n)?n:''};
function mountJs(root){if(!window.PF)return;
  root.querySelectorAll('img.ans-fig[data-js]').forEach(im=>{const an=im.closest('.ans');try{PF.mount(im,((an&&an.dataset.id)||'x')+'|'+im.dataset.js)}catch(e){}});
  /* 止まった図のない動かせる図が描けなかったら、空の枠を残さない */
  root.querySelectorAll('img.ans-fig[data-only]').forEach(im=>{const b=im.closest('.jsbox'),w=b&&b.querySelector('.figwait');if(w)w.textContent=L.js_none;const sh=im.closest('.ans-shot');if(sh)sh.remove()})}
/* （JSFIG-END） */
/* ---- 答えの文：組んだ式と、コメントの番号へのリンク（MATH-BEGIN） ----
   `[式] …` の行と、文の中の `$…$` を MathML に直す（ブラウザがそのまま組む。外の部品は読みこまないので、ファイルをじかに開いても出る）。
   書き方は TeX に近い：_ ^ { }、\frac{a}{b}、\sqrt{a}、\alpha・\Delta・\varphi などのギリシャ文字、
   \propto \approx \times \le \ge \to \langle \rangle \odot、\sin \cos \exp、\mathrm{mM}（単位）、\text{言葉}、\overline{a}、\left( \right)、
   アクセント \hat \bar \tilde \dot \ddot \vec、筆記体 \mathcal{M}（ℳ）。かな・漢字はそのまま書ける。x₀・A²・√(…) のような書き方も受ける。
   answers_add.py の MATH_CMD は、ここが知っている命令の一覧（足すときは両方に） */
const MSYM={alpha:'α',beta:'β',gamma:'γ',delta:'δ',epsilon:'ε',varepsilon:'ε',zeta:'ζ',eta:'η',theta:'θ',kappa:'κ',lambda:'λ',mu:'μ',nu:'ν',xi:'ξ',pi:'π',rho:'ρ',sigma:'σ',tau:'τ',phi:'ϕ',varphi:'φ',chi:'χ',psi:'ψ',omega:'ω',
  Gamma:'Γ',Delta:'Δ',Theta:'Θ',Lambda:'Λ',Sigma:'Σ',Phi:'Φ',Psi:'Ψ',Omega:'Ω',hbar:'ℏ',infty:'∞',partial:'∂',ell:'ℓ'};
const MOP={propto:'∝',approx:'≈',simeq:'≃',sim:'∼',times:'×',cdot:'⋅',pm:'±',mp:'∓',le:'≤',leq:'≤',ge:'≥',geq:'≥',ll:'≪',gg:'≫',neq:'≠',ne:'≠',to:'→',rightarrow:'→',leftarrow:'←',Rightarrow:'⇒',
  cdots:'⋯',ldots:'…',langle:'⟨',rangle:'⟩',equiv:'≡',sum:'∑',int:'∫',prod:'∏',mid:'|',lvert:'|',rvert:'|',odot:'⊙'};
const MACC={bar:'¯',hat:'ˆ',widehat:'ˆ',tilde:'˜',widetilde:'˜',dot:'˙',ddot:'¨',vec:'→'};
const MCALX={B:0x212C,E:0x2130,F:0x2131,H:0x210B,I:0x2110,L:0x2112,M:0x2133,R:0x211B};
const mcal=s=>[...s].map(c=>/[A-Z]/.test(c)?String.fromCodePoint(MCALX[c]||0x1D49C+c.charCodeAt(0)-65):c).join('');
const MFN=new Set(['sin','cos','tan','exp','log','ln','sinh','cosh','tanh','max','min','lim','arcsin','arccos','arctan']);
const MSUB='₀₁₂₃₄₅₆₇₈₉₊₋ₙₓₐₑₒ',MSUBT='0123456789+-nxaeo',MSUP='⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ',MSUPT='0123456789+-n';
function ansMathPre(t){let o='';
  for(let i=0;i<t.length;i++){const c=t[i];let j;
    if((j=MSUB.indexOf(c))>=0){let r='';while(i<t.length&&(j=MSUB.indexOf(t[i]))>=0){r+=MSUBT[j];i++}i--;o+='_{'+r+'}';continue}
    if((j=MSUP.indexOf(c))>=0){let r='';while(i<t.length&&(j=MSUP.indexOf(t[i]))>=0){r+=MSUPT[j];i++}i--;o+='^{'+r+'}';continue}
    if(c==='√'){if(t[i+1]==='('){let d=0,k=i+1;for(;k<t.length;k++){if(t[k]==='(')d++;else if(t[k]===')'&&--d===0)break}
        if(k<t.length){o+='\\sqrt{'+ansMathPre(t.slice(i+2,k))+'}';i=k;continue}}
      const m=t.slice(i+1).match(/^[A-Za-z0-9α-ωΑ-Ω]+/);if(m){o+='\\sqrt{'+m[0]+'}';i+=m[0].length;continue}}
    o+=c}
  return o}
function ansMath(src,block){const t=ansMathPre(String(src)),T=[];let i=0,m;
  const CJK=/^[　-ヿ㐀-鿿＀-￯]+/;
  while(i<t.length){const r=t.slice(i),c=t[i];
    if(/\s/.test(c)){i++;continue}
    if(m=r.match(/^\\(?:mathcal|mathscr)\s*(?:\{([A-Za-z\s]*)\}|([A-Za-z]))/)){T.push({k:'mi',v:mcal((m[1]||m[2]||'').replace(/\s/g,''))});i+=m[0].length;continue}
    if(m=r.match(/^[\uD800-\uDBFF][\uDC00-\uDFFF]/)){T.push({k:'mi',v:m[0]});i+=2;continue}
    if(m=r.match(/^\\(text|mathrm|mathit|mathbf|operatorname)\s*\{/)){let d=0,k=i+m[0].length-1;for(;k<t.length;k++){if(t[k]==='{')d++;else if(t[k]==='}'&&--d===0)break}
      T.push({k:m[1]==='text'?'text':'rm',v:t.slice(i+m[0].length,k)});i=k+1;continue}
    if(m=r.match(/^\\([A-Za-z]+)/)){T.push({k:'cmd',v:m[1]});i+=m[0].length;continue}
    if(m=r.match(/^\\([,;:! ])/)){T.push({k:'sp',v:m[1]===';'?.28:m[1]===':'?.22:m[1]==='!'?0:.17});i+=2;continue}
    if(m=r.match(/^\\(.)/)){T.push({k:'mo',v:m[1]});i+=2;continue}
    if('{}_^'.includes(c)){T.push({k:c});i++;continue}
    if(m=r.match(/^\d+(?:\.\d+)?/)){T.push({k:'mn',v:m[0]});i+=m[0].length;continue}
    if(m=r.match(CJK)){T.push({k:'text',v:m[0]});i+=m[0].length;continue}
    if(m=r.match(/^[A-Za-z]+/)){if(MFN.has(m[0])){T.push({k:'cmd',v:m[0]});i+=m[0].length;continue}T.push({k:'mi',v:c});i++;continue}
    if(/\p{L}/u.test(c)){T.push({k:'mi',v:c,up:/[Α-Ωℏ∂]/.test(c)});i++;continue}
    T.push({k:'mo',v:c==='-'?'−':c==="'"?'′':c});i++}
  let p=0;const pk=()=>T[p],row=n=>n.length===1?n[0]:'<mrow>'+n.join('')+'</mrow>';
  const mo=(v,st)=>'<mo'+(st?' stretchy="false"':'')+'>'+esc(v)+'</mo>';
  function group(){const x=pk();if(!x)return '<mrow></mrow>';if(x.k==='{'){p++;const n=list('}');if(pk()&&pk().k==='}')p++;return row(n)}return atom()}
  function atom(){const x=T[p++];if(!x)return '';
    if(x.k==='{'){p--;return group()}
    if(x.k==='mn')return '<mn>'+x.v+'</mn>';
    if(x.k==='mi')return '<mi'+(x.up?' mathvariant="normal"':'')+'>'+esc(x.v)+'</mi>';
    if(x.k==='text')return '<mtext>'+esc(x.v)+'</mtext>';
    if(x.k==='rm')return '<mi mathvariant="normal">'+esc(x.v)+'</mi>';
    if(x.k==='sp')return '<mspace width="'+x.v+'em"></mspace>';
    if(x.k==='mo')return mo(x.v,/[()\[\]|⟨⟩]/.test(x.v));
    if(x.k==='cmd'){const v=x.v;
      if(v==='frac'||v==='dfrac'||v==='tfrac'){const a=group(),b=group();return '<mfrac>'+a+b+'</mfrac>'}
      if(v==='sqrt')return '<msqrt>'+group()+'</msqrt>';
      if(v==='overline')return '<mover>'+group()+'<mo stretchy="true">‾</mo></mover>';
      if(MACC[v])return '<mover accent="true">'+group()+'<mo stretchy="false">'+MACC[v]+'</mo></mover>';
      if(v==='left'||v==='right'){const y=T[p++];if(!y||y.v==='.')return '';const s2=y.k==='cmd'?(MOP[y.v]||''):y.v;return '<mo stretchy="true">'+esc(s2)+'</mo>'}
      if(v==='quad')return '<mspace width="1em"></mspace>';if(v==='qquad')return '<mspace width="2em"></mspace>';
      if(MSYM[v])return '<mi'+(/[Α-Ωℏ∞∂]/.test(MSYM[v])?' mathvariant="normal"':'')+'>'+MSYM[v]+'</mi>';
      if(MOP[v])return mo(MOP[v],/[|⟨⟩]/.test(MOP[v]));
      if(MFN.has(v))return '<mrow><mi>'+v+'</mi><mo>&#x2061;</mo></mrow>';   // 1つの組に（V_{max} の添え字が2つに割れない）
      return '<mtext>\\'+esc(v)+'</mtext>'}
    return ''}
  function list(stop){const n=[];while(p<T.length&&pk().k!==stop){if(pk().k==='}'){p++;continue}
      let b;if(pk().k==='_'||pk().k==='^')b='<mrow></mrow>';else b=atom();let sub=null,sup=null;
      while(pk()&&(pk().k==='_'||pk().k==='^')){const w=T[p++].k,g=group();if(w==='_')sub=g;else sup=g}
      n.push(sub&&sup?'<msubsup>'+b+sub+sup+'</msubsup>':sub?'<msub>'+b+sub+'</msub>':sup?'<msup>'+b+sup+'</msup>':b)}
    return n}
  let out;try{out=list(null).join('')}catch(e){return esc(src)}
  return '<math'+(block?' display="block"':'')+'>'+out+'</math>'}
/* 文の中：$…$ は式、#12・#12-3 は、押すとそのコメントへ移るリンク（-3 の所は、そのコメント #12 へ） */
const ansTxt=t=>esc(t).replace(/#(\d+)(?:-(\d+))?(?![\d-])/g,(m,a,b)=>'<a class="rf" data-ref="'+a+(b?'-'+b:'')+'" title="'+esc(L.ref_t)+'">'+m+'</a>');
const ansInl=t=>String(t).split(/(\$[^$\n]+\$)/).map(x=>/^\$[^$\n]+\$$/.test(x)?ansMath(x.slice(1,-1),false):ansTxt(x)).join('');
/* 答えの1行：[式] の行は白い帯の組んだ式（\\ で行を分ける）、※ の行は小さい灰色、ほかは段落 */
function ansLine(l){const t=l.trim(),m=t.match(/^[\[［]\u5f0f[\]］]\s*(.*)$/);
  if(m)return '<div class="fx">'+m[1].replace(/^\$+|\$+$/g,'').split(/\\\\/).filter(x=>x.trim()).map(x=>'<div class="fxl">'+ansMath(x,true)+'</div>').join('')+'</div>';
  return t.startsWith('※')?'<p class="aside">'+ansInl(t)+'</p>':'<p>'+ansInl(l)+'</p>'}
/* たたんだ答えの頭に見せる1行：式の印を取る */
const ansPlain=t=>String(t||'').replace(/^[ \t　]*[\[［]\u5f0f[\]］]\s*/gm,'').replace(/\$/g,'').replace(/\\(?:text|mathrm)\{([^}]*)\}/g,'$1').replace(/\\[A-Za-z]+/g,' ').replace(/[{}]/g,'').replace(/\s+/g,' ').trim();
/* 式の行が欄より広いときは、字を少し縮めて収める（78% まで。それでも入らなければ横に送れる）。欄の幅・文字の大きさが変わるたびに合わせ直す */
const fxFit=el=>{const w=el.clientWidth;if(!w||el._w===w)return;el._w=w;el.style.fontSize='';const n=el.scrollWidth;
  if(n>w+1)el.style.fontSize=Math.max(78,Math.floor((w-4)/n*100))+'%'};
const fxRO=typeof ResizeObserver==='function'?new ResizeObserver(es=>es.forEach(e=>fxFit(e.target))):null;
/* （MATH-END） */
function notesOf(i){return secs[i].querySelector('.notes')}
function shotOf(i){return secs[i].querySelector('.shot')}
function setMode(v){if(v&&RO){roTell();return}on=v;document.body.classList.toggle('cm-on',on);$('#cm-mode').classList.toggle('on',on);if(!on)closePop();}

/* ---- 文章の範囲 <-> 文字位置 ---- */
function offset(root,node,off){const r=document.createRange();r.setStart(root,0);r.setEnd(node,off);return r.toString().length}
function locate(root,c){
  const T=root.textContent;
  if(T.slice(c.start,c.end)===c.quote)return [c.start,c.end];
  let best=null,score=-1,i=T.indexOf(c.quote);
  while(i>=0){
    const pre=T.slice(Math.max(0,i-c.prefix.length),i),suf=T.slice(i+c.quote.length,i+c.quote.length+c.suffix.length);
    let s=0;for(let k=1;k<=Math.min(pre.length,c.prefix.length)&&pre[pre.length-k]===c.prefix[c.prefix.length-k];k++)s++;
    for(let k=0;k<Math.min(suf.length,c.suffix.length)&&suf[k]===c.suffix[k];k++)s++;
    s-=Math.abs(i-c.start)/1e6;
    if(s>score){score=s;best=[i,i+c.quote.length]}
    i=T.indexOf(c.quote,i+1);
  }
  return best;
}
function wrap(root,a,b,c){
  const tw=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let pos=0,n,parts=[];
  while((n=tw.nextNode())){const L=n.nodeValue.length,s=Math.max(a,pos),e=Math.min(b,pos+L);
    if(s<e&&n.nodeValue.slice(s-pos,e-pos).trim())parts.push([n,s-pos,e-pos]);pos+=L;if(pos>=b)break;}
  parts.forEach(([n,x,y],k)=>{let t=n;if(x>0)t=t.splitText(x);if(y-x<t.nodeValue.length)t.splitText(y-x);
    const m=document.createElement('mark');m.className='cm-hl st-'+thSt(c)+(k===parts.length-1?' last':'');
    m.dataset.id=c.id;m.dataset.n=c.n;m.title='#'+c.n+' '+c.comment;t.parentNode.insertBefore(m,t);m.appendChild(t);});
}
function render(){
  document.querySelectorAll('mark.cm-hl').forEach(m=>m.replaceWith(...m.childNodes));
  secs.forEach(s=>{const r=s.querySelector('.notes');if(r)r.normalize();const l=s.querySelector('.cm-layer');if(l)l.innerHTML='';});
  IT=items();
  [...IT].sort((p,q)=>p.n-q.n).forEach(c=>{
    const i=c.slide-1;if(!secs[i]||c.kind==='answer')return;
    if(c.kind==='text'){const root=notesOf(i),pos=locate(root,c);c.lost=!pos;if(pos)wrap(root,pos[0],pos[1],c);}
    else{const d=document.createElement('div');d.className='cm-rect st-'+thSt(c);d.dataset.id=c.id;d.dataset.n=c.n;d.title='#'+c.n+' '+c.comment;
      const [x,y,w,hh]=c.rect;Object.assign(d.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});
      shotOf(i).querySelector('.cm-layer').appendChild(d);}
  });
  $('#cm-count').textContent=IT.reduce((s,c)=>s+ents(c).length,0);renderList();renderAnswers();peekFill();
}
function kindLabel(c){return c.kind==='text'?'原稿':c.kind==='answer'?c.q+' への答え':'スライドの範囲'}
function renderAnswers(){document.querySelectorAll('.qa-row').forEach(r=>{
  const c=C.find(c=>c.kind==='answer'&&c.q===r.dataset.q),b=r.querySelector('.qa-btn'),
    a=(c&&AM[c.id])||(!c&&A.find(a=>a.kind==='answer'&&a.q===r.dataset.q));
  r.querySelector('.qa-ans').textContent=c?c.comment:a?a.comment:'';b.textContent=c?r.dataset.q+' の答えを直す':r.dataset.q+' に答える';b.classList.toggle('done',!!c);
  let g=r.querySelector('.qa-badge');if(a&&!g){g=document.createElement('button');g.className='qa-badge';g.textContent=L.badge;b.after(g);}
  if(g){g.style.display=a?'':'none';if(a)g.dataset.id=a.id;}});}

/* ---- 入力欄（新規・編集） ---- */
function openPop(x,y,opt){
  if(RO){if(opt.tmp)opt.tmp.remove();roTell();return}   // 読むだけのページでは書かない
  if(!opt.peek)closePeek();pop=opt;const el=$('#cm-pop');   // peek：カードの中から書く追加のコメント（カードは出したまま）
  el.querySelector('.k').textContent=opt.label;
  const q=el.querySelector('.q');q.style.display=opt.quote?'block':'none';q.textContent=opt.quote||'';
  const ta=el.querySelector('textarea');ta.value=opt.text||'';const dk=draftKey(opt);if(DR[dk]){ta.value=DR[dk];toast(L.draft_back)}   // 書きかけを戻す
  el.querySelector('.del').style.display=opt.id||opt.rid?'inline-block':'none';
  el.classList.add('open');
  const W=el.offsetWidth,H=el.offsetHeight;
  el.style.left=Math.max(8,Math.min(innerWidth-W-8,x))+'px';el.style.top=Math.max(8,Math.min(innerHeight-H-8,y))+'px';
  setTimeout(()=>ta.focus(),0);popAt=performance.now();
}
/* 書きかけ（下書き）：小窓を、保存せずに外を押して閉じた・ほかの所を選んだときは、書きかけをこのブラウザに残し、同じ所をもう一度選ぶ・
   開くと戻す。保存した・「取消」を押した・空にして閉じたときは消す。どこへの書きかけかは、コメントの id か、選んだ所（枚・範囲）で見分ける */
const DRKEY='zemi-drafts:'+document.title+(LIVE_OK&&PAGE_ID?'@'+PAGE_ID:'');let DR={},popAt=0;try{DR=JSON.parse(localStorage.getItem(DRKEY)||'{}')||{}}catch(e){}
function draftKey(o){const d=o.data||(o.reply&&o.reply.data)||{};
  return JSON.stringify([o.id||'',o.rid||'',(o.reply&&o.reply.cid)||'',d.slide||'',d.kind||'',d.start,d.end,d.rect||'',d.of||'',d.on||'',o.id||o.rid?'':(o.quote||d.quote||'')])}
function saveDR(){try{if(Object.keys(DR).length)localStorage.setItem(DRKEY,JSON.stringify(DR));else localStorage.removeItem(DRKEY)}catch(e){}}
function closePop(keep){const el=$('#cm-pop');
  if(pop){const k=draftKey(pop),t=el.querySelector('textarea').value;
    if(keep!==false&&t.trim()&&t.trim()!==(pop.text||'').trim()){if(DR[k]!==t){DR[k]=t;saveDR();toast(L.draft_kept)}}
    else if(k in DR){delete DR[k];saveDR()}}
  el.classList.remove('open');if(pop&&pop.tmp)pop.tmp.remove();pop=null;}
/* 小窓の外をタップ・クリックしたら閉じる（書きかけは残す）。閉じるのは「押してすぐ離した」ときだけ：選択を広げるドラッグ・選択のつまみ・
   長押し・スクロール（pointercancel）では閉じない。離したあとに文が選ばれていれば（選んでいる最中）閉じない。開いた操作そのものも数えない */
let tapD=null;
document.addEventListener('pointerdown',e=>{tapD=pop&&!tgt(e).closest('#cm-pop')?{x:e.clientX,y:e.clientY,t:performance.now()}:null},true);
document.addEventListener('pointercancel',()=>{tapD=null},true);
document.addEventListener('pointerup',e=>{const d=tapD;tapD=null;if(!d||!pop||popAt>d.t)return;
  if(Math.hypot(e.clientX-d.x,e.clientY-d.y)>10||performance.now()-d.t>600)return;
  setTimeout(()=>{const s=getSelection();if(s&&!s.isCollapsed&&String(s).trim())return;if(pop&&popAt<d.t)closePop()},0)},true);
function commitPop(){
  if(!pop)return;const t=$('#cm-pop textarea').value.trim(),now=new Date().toISOString();let nr=null,nc=null;
  if(!t){if(pop.id||pop.rid)delC(pop.id||pop.rid);closePop(false);return;}
  if(pop.rid){const f=findAny(pop.rid);if(f&&f.r&&!f.r.page){f.r.comment=t;f.r.updated=now;}}
  else if(pop.reply){nc=ensureC(pop.reply.cid);   // 追加のコメント：そのコメントの replies のいちばん下に #N-M で足す
    if(nc){nc.replies=nc.replies||[];nr=Object.assign({id:uid(),n:nextRn(nc),comment:t,created:now},pop.reply.data);nc.replies.push(nr);}}
  else if(pop.id){const c=C.find(c=>c.id===pop.id);c.comment=t;c.updated=now;}
  else{const c=Object.assign({id:uid(),n:nextN(),comment:t,created:now},pop.data);C.push(c);}
  save();closePop(false);render();
  if(nr){selId=nr.id;touched=Date.now();render();const el=(PK.id?peekEl:$('#cm-list')).querySelector(`.rp[data-rid="${nr.id}"]`);   // 一覧（カードから書いたならカード）の、足した所を光らせる
    if(el){el.scrollIntoView({block:'nearest'});el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1600);}
    toast(L.added.replace('{k}',keyOf(nc,nr)));}
}
function delC(id){const f=findAny(id);DEL.add(id);if(f&&!f.r)(f.c.replies||[]).forEach(r=>DEL.add(r.id));
  if(f&&f.r){const c=C.find(x=>x.id===f.c.id);if(c)c.replies=(c.replies||[]).filter(x=>x.id!==id);if(selId===id)selId=f.c.id;}
  else C=C.filter(c=>c.id!==id);
  save();render();}
function editC(id,x,y){const f=findAny(id);if(!f||(f.r||f.c).page)return;const c=f.c,r=f.r;
  if(r){openPop(x,y,{rid:id,text:r.comment,quote:r.quote||'',label:keyOf(c,r)+' · '+L.reply});return;}
  openPop(x,y,{id,text:c.comment,quote:c.kind==='text'?c.quote:'',label:'#'+c.n+'　スライド '+c.slide+'・'+kindLabel(c)});}
function addReply(c,x,y,peek){openPop(x,y,{peek,label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply,reply:{cid:c.id,data:{}}});}
/* コメントモードで、一覧・カードの答えの文・コメントの文を選んだら、その部分への追加のコメント */
function listSel(){const s=getSelection();if(!s||s.isCollapsed||!s.rangeCount)return;const rg=s.getRangeAt(0);
  const sc=rg.startContainer.nodeType===1?rg.startContainer:rg.startContainer.parentElement,el=sc&&sc.closest('#cm-list .ans-b, #cm-list .t, #cm-peek .ans-b, #cm-peek .t');if(!el)return;
  const rr=rg.cloneRange();if(!el.contains(rg.endContainer))rr.setEnd(el,el.childNodes.length);
  const quote=rr.toString().replace(/\s+/g,' ').trim();if(!quote)return;
  const it=el.closest('.cm-item'),peek=!it,c=IT.find(x=>x.id===(it?it.dataset.id:PK.id));if(!c)return;
  const rp=el.closest('.rp'),r0=rp&&RS(c).find(x=>x.id===rp.dataset.rid),k=keyOf(c,r0),onv=el.classList.contains('ans-b')?'ans':'cm';
  const rs=rr.getClientRects(),b=rs[rs.length-1]||rr.getBoundingClientRect();s.removeAllRanges();
  openPop(b.left-120,b.bottom+8,{peek,label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply+' · '+ofText(k,onv),quote,reply:{cid:c.id,data:{of:k,on:onv,quote}}});}

/* ---- 文章を選んでコメント ---- */
document.addEventListener('mouseup',e=>{
  if(drag){endDrag(e);return;}
  if(on&&tgt(e).closest('#cm-list,#cm-peek .pk-b')){setTimeout(listSel,0);return;}
  if(!on||tgt(e).closest('#cm-pop,#cm-peek,.cm-panel,header'))return;
  setTimeout(()=>{
    const sel=getSelection();if(!sel.rangeCount||sel.isCollapsed)return;
    const r=sel.getRangeAt(0),sec=(r.startContainer.nodeType===1?r.startContainer:r.startContainer.parentNode).closest('section');
    if(!sec)return;const root=sec.querySelector('.notes');if(!root.contains(r.startContainer))return;
    let a=offset(root,r.startContainer,r.startOffset),b=root.contains(r.endContainer)?offset(root,r.endContainer,r.endOffset):root.textContent.length;
    const T=root.textContent;while(a<b&&/\s/.test(T[a]))a++;while(b>a&&/\s/.test(T[b-1]))b--;
    if(b-a<1)return;
    const quote=T.slice(a,b),i=secs.indexOf(sec),box=r.getBoundingClientRect();
    sel.removeAllRanges();
    openPop(box.left,box.bottom+8,{label:'スライド '+(i+1)+'・原稿へのコメント',quote,
      data:{slide:i+1,kind:'text',quote,start:a,end:b,prefix:T.slice(Math.max(0,a-40),a),suffix:T.slice(b,b+40)}});
  },0);
});

/* ---- スライドをドラッグで囲んでコメント ---- */
document.addEventListener('mousedown',e=>{
  if(!on||e.button!==0)return;
  const as=tgt(e).closest('#cm-list .ans-shot,#cm-peek .ans-shot');   // 一覧・カードの答えの図：囲んだ範囲への追加のコメント
  if(as){const it=as.closest('.cm-item'),cid=it?it.dataset.id:PK.id;if(!cid||tgt(e).closest('.cm-rect'))return;e.preventDefault();closePop();
    const l=as.querySelector('.cm-layer'),b=l.getBoundingClientRect(),tmp=document.createElement('div');tmp.className='cm-rect tmp';l.appendChild(tmp);
    const cv=as.querySelector('canvas.ans-fig');if(cv&&window.PF)PF.pause(cv);   // 動かせる図は、囲むあいだ止める
    drag={shot:as,b,x0:clamp((e.clientX-b.left)/b.width),y0:clamp((e.clientY-b.top)/b.height),tmp,ans:{cid,peek:!it,k:as.dataset.k,cv}};moveDrag(e);return;}
  const shot=tgt(e).closest('.shot');if(!shot||tgt(e).closest('.cm-rect'))return;
  e.preventDefault();closePop();
  const b=shot.getBoundingClientRect(),tmp=document.createElement('div');tmp.className='cm-rect tmp';
  shot.querySelector('.cm-layer').appendChild(tmp);
  drag={shot,b,x0:(e.clientX-b.left)/b.width,y0:(e.clientY-b.top)/b.height,tmp};moveDrag(e);
});
function clamp(v){return Math.max(0,Math.min(1,v))}
function dragRect(e){const d=drag,x1=clamp((e.clientX-d.b.left)/d.b.width),y1=clamp((e.clientY-d.b.top)/d.b.height);
  return [Math.min(d.x0,x1),Math.min(d.y0,y1),Math.abs(x1-d.x0),Math.abs(y1-d.y0)]}
function moveDrag(e){const [x,y,w,hh]=dragRect(e);Object.assign(drag.tmp.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});}
document.addEventListener('mousemove',e=>{if(drag)moveDrag(e)});
function endDrag(e){
  let [x,y,w,hh]=dragRect(e);const d=drag;drag=null;
  if(w*d.b.width<8&&hh*d.b.height<8){d.tmp.remove();return}   // クリックだけではコメントを始めない（囲んだときだけ）
  const rect=[x,y,w,hh].map(v=>Math.round(v*1000)/1000);
  Object.assign(d.tmp.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});
  if(d.ans){const c=IT.find(c=>c.id===d.ans.cid);if(!c){d.tmp.remove();return;}
    /* 動かせる図：囲んだときの絵（snap）とつまみの値（knobs）も入れる（comments_read.py が、その絵から切り抜き、つまみの値を出す） */
    const sn=d.ans.cv&&window.PF?PF.snap(d.ans.cv,960):null,data=Object.assign({of:d.ans.k,on:'fig',rect},sn?{snap:sn.url,snapwh:[sn.w,sn.h],knobs:sn.knobs}:{});
    openPop(e.clientX+12,e.clientY+12,{peek:d.ans.peek,label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply+' · '+ofText(d.ans.k,'fig'),tmp:d.tmp,reply:{cid:c.id,data}});return;}
  const i=secs.indexOf(d.shot.closest('section'));
  openPop(e.clientX+12,e.clientY+12,{label:'スライド '+(i+1)+'・スライドの範囲へのコメント',tmp:d.tmp,data:{slide:i+1,kind:'region',rect}});
}

/* ---- 既存のコメントを開く ----
   本文の印（文の印・スライドの範囲の枠・確認問題の札）を押したとき：一覧が開いていれば、一覧のその組へ。
   閉じていれば、一覧は開かずに、印のそばにカード（コメントと AI の答え）を出す（下の PEEK）。同じ印をもう一度押すと閉じる。
   コメントモードで印の上の文を選んだときは、新しいコメントのほうを優先する */
document.addEventListener('click',e=>{
  const t=tgt(e).closest('mark.cm-hl,.cm-rect:not(.tmp),.qa-badge');if(!t||t.closest('#cm-list,#cm-peek')||(on&&!getSelection().isCollapsed))return;
  if(panelOpen()){selectItem(t.dataset.id);return}
  if(PK.id&&PK.id===t.dataset.id){closePeek();return}
  openPeek(t.dataset.id,t,{x:e.clientX,y:e.clientY});
});

/* ---- 一覧・書き出し・読み込み ---- */
/* x：コメントか追加のコメント、k：その番号（#3・#3-1。答えの図を囲んだときの of になる） */
function ansHtml(x,k){const a=ansOf(x);if(!a)return '';const op=!shut.has(x.id)&&(opened.has(x.id)||unread(x));
  return `<div class="ans${op?' open':''}" data-id="${x.id}"><button class="ans-h"><b>${L.answer}</b>${unread(x)?`<span class="new">${L.unread}</span>`:''}`
    +`<span class="sum">${esc(ansPlain(a.text.split('\n')[0]).slice(0,60))}</span>${a.img||jsName(a)?`<span class="figmark">${jsName(a)?L.jsfig:L.fig}</span>`:''}</button><div class="ans-b">${ansIn(a,k)}</div></div>`;}
/* 答えの中身（文と図）。一覧の組と、印を押したときのカード（PEEK）で同じ物を出す */
function ansIn(a,k){const body=a.text.split('\n').filter(l=>l.trim()).map(ansLine).join('');
  /* 動かせる図（jn）：止まった図（a.img）を出しておき、renderList の mountJs で canvas とつまみに置きかえる。止まった図がまだ無い（確かめる前）ときは、スクリプトの図だけ */
  const jn=jsName(a),only=!!jn&&!a.img,def=jn&&PF._reg[jn];
  const im=a.img||only?`<span class="ans-shot${jn?' jsw':''}" data-k="${k}"><img class="ans-fig" src="${a.img||BLANK}" alt="${esc(a.alt||'')}"${a.img&&a.w?` width="${a.w}" height="${a.h}"`:''}${jn?` data-js="${esc(jn)}"`:''}${only?' data-only="1"':''} draggable="false"><span class="cm-layer"></span></span>`:'';
  const fig=jn?`<div class="jsbox" style="--ar:${(def.w/def.h).toFixed(3)}">${im}${only?`<span class="figwait">${esc(L.js_wait)}</span>`:''}</div>`:im;
  const later=a.figlater&&!a.img&&!jn?`<span class="figwait">${esc(L.fig_later)}</span>`:'';
  return body+fig+later}
/* 答えの図を囲んだ追加のコメント：囲んだ範囲の切り抜きを小さく見せる */
function rgnHtml(r){if(!r.rect||r.on!=='fig')return '';const f=byKey(r.of),a=f&&ansOf(f.r||f.c);const [x,y,w,h]=r.rect;
  /* 動かせる図を囲んだものは、囲んだときの絵（snap）から切り抜く */
  const sw=r.snap&&r.snapwh,src=sw?r.snap:a&&a.img,W=sw?r.snapwh[0]:a&&a.w,H=sw?r.snapwh[1]:a&&a.h;if(!src||!W||!H||!w||!h)return '';
  return `<div class="rgn" style="aspect-ratio:${w*W} / ${h*H}"><img src="${src}" alt="" draggable="false" style="width:${100/w}%;left:${-x/w*100}%;top:${-y/h*100}%"></div>`}
function repHtml(c,r,pick){const k=keyOf(c,r);
  return `<div class="rp st-${stOf(r)}${r.id===selId?' sel':''}${r.page?' page':''}" data-rid="${r.id}">
   <div class="k"><b>${k}</b>　${esc(L.reply)}${r.of?' · '+ofHtml(r):''}${tagOf(r,pick)}</div>
   ${r.quote?`<div class="q">${L.oq}${esc(r.quote.length>60?r.quote.slice(0,60)+'…':r.quote)}${L.cq}</div>`:''}${rgnHtml(r)}${r.knobs?`<div class="q">${esc(L.knobs)}${esc(r.knobs)}</div>`:''}
   <div class="t">${esc(r.comment)}</div>${stale(r)?`<div class="lost">${L.stale}</div>`:''}${loadOf(r,pick)}${ansHtml(r,k)}
   ${r.page?`<div class="pg">${L.page}</div>`:`<div class="acts"><button class="ed">${L.edit}</button></div>`}</div>`}
/* AI の問い（根の担当が先に入れた事前のコメント。"by":"ai"、根の問いは "root":true で札は「AI の問い（土台）」、マウスを乗せると1行の説明）の印。paper-live-diagram の一覧と同じ言葉。読む人の文ではないので「直す」は出さない */
const aiTag=c=>c.by==='ai'?`<span class="tag ai" title="${esc(c.root?L.ai_root_t:L.ai_t)}">${esc(c.root?L.ai_root:L.ai_q)}</span>`:'';
function renderList(){
  const L2=$('#cm-list'),all=shownIT(),E=IT.flatMap(ents);counts();
  if(!IT.length){L2.innerHTML=RO?`<p class="note">${esc(L.none_yet)}</p>`:'<p class="note">まだコメントはありません。「コメント」ボタン（C キー）でコメントモードにして、原稿の文章を選ぶか、スライドをドラッグで囲んでください。</p>';return;}
  const pick=LIVE.on&&E.some(x=>todoOf(x)&&LIVE.working.has(x.id));   // AI がいま答えているコメント（追加のコメントも）がある
  L2.innerHTML=fnote()+(all.slice().sort((p,q)=>p.slide-q.slide||p.n-q.n).map(c=>`<div class="cm-item st-${stOf(c)}${c.id===selId?' sel':''}${RS(c).some(r=>r.id===selId)?' sub':''}${c.page?' page':''}" data-id="${c.id}" data-slide="${c.slide}">
   <div class="k">${aiTag(c)}<b>#${c.n}</b>　スライド ${c.slide}・${kindLabel(c)}${tagOf(c,pick)}</div>
   ${c.kind!=='region'?`<div class="q">「${esc(c.quote.length>60?c.quote.slice(0,60)+'…':c.quote)}」</div>`:''}
   ${c.lost?'<div class="lost">原稿が変わって、選んだ文章が見つかりません</div>':''}
   <div class="t">${esc(c.comment)}</div>${stale(c)?`<div class="lost">${L.stale}</div>`:''}${loadOf(c,pick)}${ansHtml(c,keyOf(c))}
   ${c.page?`<div class="pg">${L.page}</div>`:aiTag(c)?'':`<div class="acts"><button class="ed">${L.edit}</button></div>`}${RS(c).map(r=>repHtml(c,r,pick)).join('')}
   <div class="more"><button class="rp-add" type="button" title="${esc(L.add_t)}">${esc(L.add)}</button></div></div>`).join('')||`<p class="note">${L.empty}</p>`);
  if(fxRO)L2.querySelectorAll('.fx').forEach(e=>fxRO.observe(e));
  mountJs(L2);
  /* 答えの図を囲んだ追加のコメントは、その図の上に枠と番号（#3-1）で出す */
  L2.querySelectorAll('.cm-item').forEach(it=>{const c=IT.find(x=>x.id===it.dataset.id);if(!c)return;
    RS(c).forEach(r=>{if(!r.rect||r.on!=='fig')return;const sh=[...it.querySelectorAll('.ans-shot')].find(s=>s.dataset.k===r.of);if(!sh)return;
      const d=document.createElement('div'),[x,y,w,hh]=r.rect;d.className='cm-rect st-'+stOf(r);d.dataset.id=r.id;d.dataset.n=c.n+'-'+r.n;d.title=keyOf(c,r)+' '+r.comment;
      Object.assign(d.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});sh.querySelector('.cm-layer').appendChild(d)})});
}
/* 一覧の上の絞り込み「すべて」「● 未読の答え」「未回答」（paper-live-diagram の一覧の絞り込みと同じ）。数はひと続き（もとのコメント＋追加のコメント）の数。
   押すと、一覧が当てはまるひと続きだけになる。押している物をもう一度押す・「すべて」・一覧の頭の「解除」で、すべてに戻る（2026-12-21。前は
   「次の未読へ移る」ボタンで、絞り込みに見えて戻し方が無かった）。絞り込みのあいだに当てはまったひと続きは、切り替えるまで残す
   （未読の答えを開くと「見た」になるが、読んでいる途中で一覧から消えないように）。本文の印などから、出ていないコメントを選んだら、すべてに戻す */
let filt='all';const FKEEP=new Set(),FP={new:c=>ents(c).some(unread),todo:c=>ents(c).some(todoOf)};
function shownIT(){if(filt==='all')return IT;IT.forEach(c=>{if(FP[filt](c))FKEEP.add(c.id)});return IT.filter(c=>FKEEP.has(c.id))}
function fnote(){if(filt==='all')return '';return `<p class="fnote">${esc(L.f_on.replace('{f}',filt==='new'?L.f_new:L.none).replace('{n}',shownIT().length).replace('{t}',IT.length))}<button class="fclear" type="button">${esc(L.f_clear)}</button></p>`}
function setFilt(f){filt=FP[f]?f:'all';FKEEP.clear();touched=Date.now();renderList();$('#cm-list').scrollTop=0}
function filtFor(c){if(filt!=='all'&&!FKEEP.has(c.id)){filt='all';FKEEP.clear()}}
function counts(){const n=IT.filter(FP.new).length,t=IT.filter(FP.todo).length,a=$('#cm-new'),b=$('#cm-todo'),z=$('#cm-all');
  a.hidden=!n&&filt!=='new';b.hidden=!t&&filt!=='todo';a.querySelector('span').textContent=n;b.querySelector('span').textContent=t;z.querySelector('span').textContent=IT.length;
  [[z,'all'],[a,'new'],[b,'todo']].forEach(([el,f])=>el.setAttribute('aria-pressed',String(filt===f)));$('#cm-st').hidden=!n&&!t&&filt==='all'}
$('#cm-all').onclick=()=>setFilt('all');$('#cm-new').onclick=()=>setFilt(filt==='new'?'all':'new');$('#cm-todo').onclick=()=>setFilt(filt==='todo'?'all':'todo');
document.addEventListener('click',e=>{if(tgt(e).closest('#cm-list .fclear'))setFilt('all')});
/* 答えを全部たたむ・全部開く。一覧の位置は、いちばん上に見えているコメントに合わせ直す。「全部開く」では、未読の印は外さない（まだ読んでいないので） */
function foldAll(close){const box=$('#cm-list'),top=box.getBoundingClientRect().top,first=[...box.querySelectorAll('.cm-item')].find(it=>it.getBoundingClientRect().bottom>top+12);
  const off=first?first.getBoundingClientRect().top-top:0;
  IT.flatMap(ents).forEach(x=>{if(!ansOf(x))return;if(close){shut.add(x.id);opened.delete(x.id)}else{shut.delete(x.id);opened.add(x.id)}});touched=Date.now();renderList();
  const it=first&&box.querySelector(`.cm-item[data-id="${first.dataset.id}"]`);if(it)box.scrollTop+=it.getBoundingClientRect().top-top-off}
$('#cm-fold').onclick=()=>foldAll(true);$('#cm-unfold').onclick=()=>foldAll(false);
$('#cm-list').addEventListener('click',e=>{touched=Date.now();if(e.target.closest('.jsctl'))return;const it=e.target.closest('.cm-item');if(!it)return;
  const id=it.dataset.id,c=IT.find(c=>c.id===id);if(!c)return;
  const rp=e.target.closest('.rp'),xid=rp?rp.dataset.rid:id;   // 追加のコメントの中を押したら、その追加のコメントを選ぶ
  const rc=e.target.closest('.cm-rect:not(.tmp)');if(rc){showItem(rc.dataset.id,true);return;}
  const f=e.target.closest('.ans-fig');if(f){if(!on)zoom(f);return;}   // コメントモードでは、答えの図は囲む所（拡大しない）
  if(e.target.closest('.rp-add')){const r=e.target.getBoundingClientRect();addReply(c,r.left-200,r.bottom+6);return;}
  if(e.target.closest('.ed')){const r=e.target.getBoundingClientRect();editC(xid,r.left-260,r.bottom+6);return;}
  if(e.target.closest('.ans-h')){const an=e.target.closest('.ans'),aid=an.dataset.id,op=!an.classList.contains('open');setSeen(aid);
    if(op){opened.add(aid);shut.delete(aid)}else{opened.delete(aid);shut.add(aid)}selId=aid;render();return;}
  if(getSelection&&!getSelection().isCollapsed)return;   // 答えの文を選んで写すときは移らない
  showItem(xid,true);});
/* そのコメントを選んで、一覧と本文をそこへ移す（一覧の組・コメントの目次・答えの中の #12 から）。
   inList：一覧の組を押したとき（一覧は動かさない）。ほかは一覧も、その組が見える所へ送る。
   id はコメントか追加のコメント（追加のコメントなら、一覧のその追加のコメントへ送り、そこを光らせる） */
function showItem(id,inList){const f=findAny(id);if(!f)return;const c=f.c,r=f.r,x=r||c;selId=id;touched=Date.now();filtFor(c);
  seenThread(c);if(ansOf(x)){opened.add(id);shut.delete(id)}if(!panelOpen())setPanel(true);render();
  const L2=$('#cm-list'),el=r?L2.querySelector(`.rp[data-rid="${id}"]`):L2.querySelector(`.cm-item[data-id="${id}"]`);
  if(el&&!inList){const t=el.getBoundingClientRect().top-L2.getBoundingClientRect().top+L2.scrollTop;
    if(t<L2.scrollTop||t+el.offsetHeight>L2.scrollTop+L2.clientHeight)L2.scrollTop=Math.max(0,t-6)}
  go(c.slide-1);touched=Date.now();
  if(r){if(el){el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1600);}return;}
  setTimeout(()=>document.querySelectorAll(`mark.cm-hl[data-id="${id}"],.cm-rect[data-id="${id}"],.qa-badge[data-id="${id}"]`).forEach(el=>{
    if(el.closest('#cm-list'))return;el.classList.add('flash');el.scrollIntoView({block:'center'});setTimeout(()=>el.classList.remove('flash'),1600);}),350);}
/* 答えの中の「#12」「#12-3」を押すと、そのコメント（#12-3 は追加のコメント #12-3 そのもの）へ移る（文を選んでいるときは移らない） */
document.addEventListener('click',e=>{const rf=tgt(e).closest('a.rf');if(!rf)return;e.preventDefault();e.stopPropagation();
  const sl=getSelection();if(sl&&!sl.isCollapsed)return;
  const f=byKey(rf.dataset.ref);
  if(!f){toast(L.ref_none.replace('{n}','#'+rf.dataset.ref));return}
  if(rf.closest('#cm-peek')){peekGo((f.r||f.c).id);return}   // カードの中の #12：一覧は開かず、そのコメントの印へ移って、そのカードを出す
  showItem((f.r||f.c).id)},true);
/* ---- 答え（answers_add.py がページの <script id="cm-answers"> に入れる。ブラウザのコメントを消しても、別のブラウザでも出る） ---- */
/* c はコメントか追加のコメント（どちらも答えは id で引く） */
function ansOf(c){return AM[c.id]||null}
function unread(c){const a=ansOf(c);return !!a&&seen[c.id]!==a.at}
function stale(c){const a=ansOf(c);return !!a&&!c.page&&a.comment!==c.comment}
function stOf(c){return !ansOf(c)||stale(c)?'none':unread(c)?'unread':'ans'}
function todoOf(c){return !c.page&&(!ansOf(c)||stale(c))}
/* ひと続き（もとのコメント＋追加のコメント）の印の色（本文の印）：どれかが未回答なら橙、どれかが未読なら青、そろえば緑 */
function thSt(c){const E=ents(c);return E.some(x=>!ansOf(x)||stale(x))?'none':E.some(unread)?'unread':'ans'}
/* ひと続きのどれかを選ぶと、未読の答えは開いたまま、全部を「見た」にする */
function seenThread(c){ents(c).forEach(x=>{if(unread(x)&&!shut.has(x.id))opened.add(x.id);setSeen(x.id)})}
/* 回答中＝AI が拾ったコメント。AI がライブに付いていて（LIVE.attend）、ほかに拾ったコメントがないときは、届いたばかりのコメントも回答中。
   AI がいま別のコメントに答えているあいだに届いたコメントは「順番待ち」 */
function wkOf(c,pick){return LIVE.on&&todoOf(c)&&(LIVE.working.has(c.id)||(LIVE.attend&&!pick))}
function tagOf(c,pick){if(wkOf(c,pick))return `<span class="tagn work" title="${esc(L.working_t)}">${L.working}</span>`;
  if(LIVE.on&&pick&&todoOf(c))return `<span class="tagn wait" title="${esc(L.queued_t)}">${L.queued}</span>`;
  return !ansOf(c)?`<span class="tagn">${L.none}</span>`:''}
function loadOf(c,pick){return wkOf(c,pick)?`<div class="ansload" role="status"><span class="sp"></span>${esc(L.writing)}<div class="sk"></div><div class="sk"></div><div class="sk"></div></div>`:''}
/* 一覧に出すコメント：このブラウザのコメントと、ページに入っている答えにだけあるコメント（page）。
   追加のコメントへの答え（kind:'reply'）は、もとのコメントの下へ（ブラウザに無ければ PR に。もとのコメントも無ければ、答えの写し pc から） */
function items(){const ids=new Set(C.map(c=>c.id)),rids=new Set();C.forEach(c=>(c.replies||[]).forEach(r=>rids.add(r.id)));
  const all=[...C,...A.filter(a=>a.kind!=='reply'&&!ids.has(a.id)).map(a=>Object.assign({page:true},a))];PR=new Map();
  A.filter(a=>a.kind==='reply'&&!rids.has(a.id)).forEach(a=>{let p=all.find(c=>c.id===a.parent);
    if(!p){p=Object.assign({page:true},a.pc||{id:a.parent,n:a.n,slide:a.slide,kind:'text',quote:'',comment:''});all.push(p)}
    if(!PR.has(p.id))PR.set(p.id,[]);PR.get(p.id).push({page:true,id:a.id,n:a.rn,comment:a.comment,quote:a.quote,of:a.of,on:a.on,rect:a.rect,knobs:a.knobs})});
  PR.forEach(v=>v.sort((p,q)=>p.n-q.n));
  return all}
function setSeen(id){const a=AM[id];if(a&&seen[id]!==a.at){seen[id]=a.at;try{localStorage.setItem(SEENKEY,JSON.stringify(seen))}catch(e){}}}
function panelOpen(){return $('#cm-panel').classList.contains('open')}
function setPanel(v,remember){if(v)closePeek();$('#cm-panel').classList.toggle('open',v);document.body.classList.toggle('panel-open',v);$('#cm-open').setAttribute('aria-expanded',String(v));
  if(remember)try{localStorage.setItem(PANELKEY,v?'open':'closed')}catch(e){}}
function selectItem(id){const f=findAny(id);if(!f)return;const c=f.c;selId=id;touched=Date.now();filtFor(c);setPanel(true);
  seenThread(c);if(ansOf(f.r||c)){opened.add(id);shut.delete(id)}render();
  const el=f.r?document.querySelector(`.rp[data-rid="${id}"]`):document.querySelector(`.cm-item[data-id="${id}"]`);if(el){el.scrollIntoView({block:'nearest'});el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1200);}}
function follow(i){if(!panelOpen()||Date.now()-touched<2500)return;const el=document.querySelector(`.cm-item[data-slide="${i+1}"]`);if(!el)return;
  const L2=$('#cm-list');L2.scrollTo({top:el.offsetTop-L2.offsetTop-6,behavior:'smooth'});}
/* ---- 印を押したときのカード（PEEK-BEGIN） ----
   一覧が閉じているとき、本文の印を押すと、一覧は開かずに、印のそばに小さなカードを出す（一覧を開くと本文が狭くなって読みにくいので）。
   中身は一覧の組と同じ：選んだ文・コメント・AI の答え（組んだ式・#12 のリンク・答えの図。動かせる図は一覧と同じつまみで動き、値も一覧と共有）・
   追加のコメントとその答え。答えが無ければ「まだ答えていません」（ライブで AI が書いているあいだは、一覧と同じ「AI が答えを書いています」）。
   コメントを足すのはカードの中でもできる（いちばん下の「＋ コメントを足す」。コメントモードなら、答えの文を選ぶ・図を囲む）。直す・消すは一覧で（カードの「一覧で開く」）。開いたら、一覧で選んだときと同じく、そのひと続きの答えを「見た」にする。
   カードはページと一緒に流れる（印のそばにいる）。スマホの幅（600px まで）は、下から出る（印はシートの上に見える所へ送る）。
   閉じる：カードの外をタップ・クリック（押してすぐ離したときだけ。スクロール・長押し・文を選ぶでは閉じない）、Esc、×、同じ印をもう一度。
   一覧を開く・新しいコメントを書き始めると閉じる。ライブで答えが届くと、中身だけ描き直す（変わったときだけ。スクロールの位置は保つ）。
   大きさは、幅 600px・高さ画面の2/3まで（中身が短ければ中身の高さ。印の上にも下にも入らないときは、印を画面の上の方へ送って下に出す）。上の欄（番号・場所の行）をつかむと、ウィンドウのように動かせる（下の「つかんで動かす」） */
const PK={id:null,sub:null,at:0,html:'',moved:false},PK_SHEET=matchMedia('(max-width:600px)');
const peekEl=(()=>{const d=document.createElement('div');d.id='cm-peek';d.className='cm-peek';d.hidden=true;d.setAttribute('role','dialog');d.setAttribute('aria-label',L.pk_label);
  d.innerHTML=`<div class="pk-h" title="${esc(L.pk_move)}"><span class="pk-k"></span><button class="pk-list" type="button" title="${esc(L.pk_list_t)}">${esc(L.pk_list)}</button>`
    +`<button class="pk-x" type="button" title="${esc(L.pk_close)}" aria-label="${esc(L.pk_close)}">×</button></div><div class="pk-b"></div>`
    +`<div class="pk-f"><button class="rp-add" type="button" title="${esc(L.add_t)}">${esc(L.add)}</button></div>`;
  document.body.appendChild(d);return d})();
/* 答えの欄：答えがあれば一覧と同じ中身（いつも開いた形）。無ければ、AI が書いている印か「まだ答えていません」 */
function pkAns(x,k,pick){const a=ansOf(x);
  if(a)return `<div class="ans open" data-id="${x.id}"><div class="pk-ah">${esc(L.answer)}</div><div class="ans-b">${ansIn(a,k)}</div></div>`;
  return loadOf(x,pick)||`<p class="pk-none">${esc(L.pk_none)}</p>`}
function peekHtml(c){const pick=LIVE.on&&IT.flatMap(ents).some(x=>todoOf(x)&&LIVE.working.has(x.id));
  return `<div class="pk-c">${c.kind!=='region'&&c.quote?`<div class="q">${L.oq}${esc(c.quote)}${L.cq}</div>`:''}<div class="t">${esc(c.comment)}</div>`
    +`${stale(c)?`<div class="lost">${L.stale}</div>`:''}${pkAns(c,keyOf(c),pick)}</div>`
    +RS(c).map(r=>`<div class="rp" data-rid="${r.id}"><div class="k"><b class="st-${stOf(r)}">${keyOf(c,r)}</b>　${esc(L.reply)}${r.of?' · '+ofHtml(r):''}</div>`
      +`${r.quote?`<div class="q">${L.oq}${esc(r.quote)}${L.cq}</div>`:''}${rgnHtml(r)}<div class="t">${esc(r.comment)}</div>`
      +`${stale(r)?`<div class="lost">${L.stale}</div>`:''}${pkAns(r,keyOf(c,r),pick)}</div>`).join('')}
/* 中身を入れる（render のたびに呼ぶ。変わっていなければ触らない）。カードの元の印にも印（.peek）を付け直す（render で印は作り直される） */
function peekFill(){if(!PK.id)return;const f=findAny(PK.id);if(!f){closePeek();return}const c=f.c;
  document.querySelectorAll('mark.cm-hl,.cm-rect,.qa-badge').forEach(m=>m.classList.toggle('peek',m.dataset.id===c.id&&!m.closest('#cm-list')));
  const h=`${aiTag(c)}<b class="st-${thSt(c)}">#${c.n}</b>　${esc(kindLabel(c))}`,b=peekHtml(c);if(h+b===PK.html)return;PK.html=h+b;
  peekEl.querySelector('.pk-k').innerHTML=h;const box=peekEl.querySelector('.pk-b'),st=box.scrollTop;box.innerHTML=b;
  if(fxRO)box.querySelectorAll('.fx').forEach(e=>fxRO.observe(e));mountJs(box);box.scrollTop=st}
/* el：押した印（無ければ画面の真ん中に出す）。pt：押した所（文の印が2行にまたがるとき、押した行のそばに出す） */
function openPeek(id,el,pt){const f=findAny(id);if(!f)return;closePop();
  const rs=el?[...el.getClientRects()]:[],r=el?(pt&&rs.find(q=>pt.x>=q.left-2&&pt.x<=q.right+2&&pt.y>=q.top-2&&pt.y<=q.bottom+2))||rs[0]||el.getBoundingClientRect():null;   // 先に測る（render で印は作り直される）
  PK.id=f.c.id;PK.sub=f.r?f.r.id:null;PK.at=performance.now();PK.html='';PK.moved=false;selId=id;touched=Date.now();
  seenThread(f.c);render();putPeek(r,pt)}
/* 出して、置いたときの様子を覚える（pt：押した所。置くときにページを送ったら、その分ずらす。y：ページの位置、h：高さ。refitPeek が使う） */
function putPeek(r,pt){const y0=scrollY;placePeek(r,pt);PK.pt=pt?{x:pt.x,y:pt.y-(scrollY-y0)}:null;PK.y=scrollY;PK.h=peekEl.offsetHeight}
function placePeek(r,pt){const d=peekEl,sh=PK_SHEET.matches;d.hidden=false;d.classList.toggle('sheet',sh);d.classList.toggle('mid',!sh&&!r);d.style.maxHeight='';d.style.left=d.style.top='';
  if(sh){if(r&&r.bottom>innerHeight*.38)nowScroll(()=>scrollBy(0,r.top-innerHeight*.18));return}   // 下から出るシートに印が隠れないよう、印を上の方へ
  if(!r)return;
  const hb=Math.max(0,$('header').getBoundingClientRect().bottom);   // 上の欄（題・ボタン）には重ねない
  const W=d.offsetWidth,H=d.offsetHeight;let below=innerHeight-r.bottom-16,above=r.top-hb-16,top;
  if(H>below&&H>above){const y0=scrollY;nowScroll(()=>scrollBy(0,r.top-hb-24));const dy=scrollY-y0;   // 上にも下にも入らないときは、印を上の方へ送って、下に高さ（画面の2/3まで）をとる
    if(dy){r=new DOMRect(r.left,r.top-dy,r.width,r.height);below=innerHeight-r.bottom-16;above=r.top-hb-16}}
  if(H<=below||below>=above){if(H>below)d.style.maxHeight=Math.max(160,below)+'px';top=r.bottom+8}   // 下に入らなければ、広いほうへ（入るだけの高さにして、中を送る）
  else{if(H>above)d.style.maxHeight=above+'px';top=r.top-8-d.offsetHeight}
  const x=pt&&pt.x>=r.left-2&&pt.x<=r.right+2?pt.x:r.left;   // 押した所のそば（押した所が分からなければ印の左端）
  const fh=d.offsetHeight,room=innerHeight-hb-16;if(fh>room)d.style.maxHeight=Math.max(120,room)+'px';   // 画面が低くて上にも下にも入らないときは、印に重なっても画面の中に収める
  d.style.left=Math.max(8,Math.min(document.documentElement.clientWidth-W-8,x-28))+scrollX+'px';
  d.style.top=Math.max(hb+8,Math.min(innerHeight-d.offsetHeight-8,top))+scrollY+'px'}
/* 出したあとで中身の高さが変わったとき（答えの図があとから読みこまれる・ライブで答えが入る）と、窓の大きさが変わったときに、画面からはみ出さないよう置き直す。
   開いてからページを送っていたら置き直さない（カードはページと一緒に流れる）。動かしたカードは、その位置のまま画面の中に収める */
function refitPeek(){const d=peekEl;if(!PK.id||pkD||d.classList.contains('sheet')||d.classList.contains('mid')||Math.abs(scrollY-PK.y)>2)return;
  if(PK.moved){const r=d.getBoundingClientRect();peekAt(r.left,r.top);PK.h=d.offsetHeight;return}
  const ms=[...document.querySelectorAll('mark.cm-hl.peek,.cm-rect.peek,.qa-badge.peek')],rs=ms.flatMap(m=>[...m.getClientRects()]),p=PK.pt;
  const r=(p&&rs.find(q=>p.x>=q.left-2&&p.x<=q.right+2&&p.y>=q.top-2&&p.y<=q.bottom+2))||rs[0];if(r)putPeek(r,p)}
if(window.ResizeObserver)new ResizeObserver(()=>{if(PK.id&&Math.abs(peekEl.offsetHeight-PK.h)>1)refitPeek()}).observe(peekEl);
function closePeek(){if(!PK.id)return;PK.id=PK.sub=null;PK.html='';peekEl.hidden=true;peekEl.querySelector('.pk-b').innerHTML='';
  document.querySelectorAll('.peek').forEach(m=>m.classList.remove('peek'))}
/* 滑らせずにすぐ動かす（ページは scroll-behavior:smooth。測る前に位置を決めたいとき） */
function nowScroll(fn){const R=document.documentElement.style;R.scrollBehavior='auto';try{fn()}finally{R.scrollBehavior=''}}
/* カードの中の #12：そのコメントの印へ移って、そのカードを出す（#12-3 は、カードの中のその追加のコメントへ送る） */
function peekGo(id){const f=findAny(id);if(!f)return;
  const keep=PK.moved&&!peekEl.classList.contains('sheet')?peekEl.getBoundingClientRect():null;   // 動かしたカードは、その位置のまま中身だけ替える
  const el=[...document.querySelectorAll(`mark.cm-hl[data-id="${f.c.id}"],.cm-rect[data-id="${f.c.id}"],.qa-badge[data-id="${f.c.id}"]`)].find(x=>!x.closest('#cm-list'));
  if(el)nowScroll(()=>el.scrollIntoView({block:'center'}));openPeek(id,el||null);
  if(keep&&!peekEl.classList.contains('sheet')){peekEl.classList.remove('mid');peekEl.style.maxHeight='';peekAt(keep.left,keep.top);PK.moved=true}
  const rp=f.r&&peekEl.querySelector(`.rp[data-rid="${f.r.id}"]`);
  if(rp){const box=peekEl.querySelector('.pk-b');box.scrollTop=rp.getBoundingClientRect().top-box.getBoundingClientRect().top+box.scrollTop-6;rp.classList.add('flash');setTimeout(()=>rp.classList.remove('flash'),1600)}}
peekEl.addEventListener('click',e=>{const t=tgt(e);
  if(t.closest('.pk-x')){closePeek();return}
  if(t.closest('.pk-list')){const id=PK.sub||PK.id;closePeek();selectItem(id);return}
  const ad=t.closest('.rp-add');if(ad){const f=findAny(PK.id),r=ad.getBoundingClientRect();if(f)addReply(f.c,r.left,r.bottom+6,true);return}
  const fg=t.closest('.ans-fig');if(fg&&!on&&!t.closest('.jsctl'))zoom(fg)});   // コメントモードでは、答えの図は囲む所（拡大しない）
/* 外をタップ・クリックしたら閉じる（コメントの小窓と同じ決まり。大きく見る図の上は数えない。別の印を押したときは、その印のカードに替わる） */
let pkT=null;
document.addEventListener('pointerdown',e=>{pkT=PK.id&&!tgt(e).closest('#cm-peek,#cm-zoom,#cm-pop')?{x:e.clientX,y:e.clientY,t:performance.now()}:null},true);
document.addEventListener('pointercancel',()=>{pkT=null},true);
document.addEventListener('pointerup',e=>{const d=pkT;pkT=null;if(!d||!PK.id||PK.at>d.t)return;
  if(Math.hypot(e.clientX-d.x,e.clientY-d.y)>10||performance.now()-d.t>600)return;
  setTimeout(()=>{const s=getSelection();if(s&&!s.isCollapsed&&String(s).trim())return;if(PK.id&&PK.at<d.t)closePeek()},0)},true);
addEventListener('resize',()=>{if(!PK.id)return;if(PK_SHEET.matches!==peekEl.classList.contains('sheet')){closePeek();return}
  if(!peekEl.classList.contains('sheet')&&!peekEl.classList.contains('mid')){const r=peekEl.getBoundingClientRect();peekEl.style.left=Math.max(8,Math.min(document.documentElement.clientWidth-r.width-8,r.left))+scrollX+'px';refitPeek()}});
/* つかんで動かす：上の欄（番号・場所の行）をドラッグすると、ウィンドウのように動く（マウス・タッチ）。画面の外へは出さない。
   上の欄のボタン（一覧で開く・×）は今までどおり押せる。動かしているあいだは閉じない（押し始めがカードの中なので、外を押したことにならない）。
   下から出るシート（スマホの幅）は動かさない。別の印を押して開き直すと、その印のそばに出し直す（動かした位置は覚えない：開いた印のそばに出るほうが、どれの答えかが分かる） */
function peekAt(x,y){   // 右の端は、スクロールバーを除いた幅（clientWidth）で見る（innerWidth だとスクロールバーの下に入る）
  const d=peekEl,hb=Math.max(0,$('header').getBoundingClientRect().bottom),room=innerHeight-hb-16;
  if(d.offsetHeight>room)d.style.maxHeight=Math.max(120,room)+'px';   // 画面が低いときは、入る高さにして中を送る
  const W=d.offsetWidth,H=d.offsetHeight;
  d.style.left=Math.max(8,Math.min(document.documentElement.clientWidth-W-8,x))+scrollX+'px';d.style.top=Math.max(hb+8,Math.min(innerHeight-H-8,y))+scrollY+'px'}
let pkD=null;
peekEl.querySelector('.pk-h').addEventListener('pointerdown',e=>{if(e.button||tgt(e).closest('button')||peekEl.classList.contains('sheet'))return;
  const d=peekEl,r=d.getBoundingClientRect();d.classList.remove('mid');d.style.maxHeight='';peekAt(r.left,r.top);   // 下に入らず低くしていた高さは、つかんだら元（画面の2/3まで）に戻す
  const q=d.getBoundingClientRect();pkD={id:e.pointerId,dx:e.clientX-q.left,dy:e.clientY-q.top};d.classList.add('drag');
  try{e.currentTarget.setPointerCapture(e.pointerId)}catch(_){}e.preventDefault()});
document.addEventListener('pointermove',e=>{if(!pkD||e.pointerId!==pkD.id)return;peekAt(e.clientX-pkD.dx,e.clientY-pkD.dy);PK.moved=true});
const pkEnd=e=>{if(!pkD||e.pointerId!==pkD.id)return;pkD=null;peekEl.classList.remove('drag');PK.y=scrollY;PK.h=peekEl.offsetHeight};
document.addEventListener('pointerup',pkEnd);document.addEventListener('pointercancel',pkEnd);
/* （PEEK-END） */
/* 大きく見る。動かせる図は、大きい図を作り直す（つまみの値は、一覧の図と共有。大きい図でも動かせる） */
function zoom(el){const z=$('#cm-zoom'),im=z.querySelector('img'),jb=z.querySelector('.jsbig');jb.innerHTML='';jb.style.display='none';im.style.display='';
  if(el.tagName==='CANVAS'){const big=window.PF&&PF.build(el.dataset.js,el.dataset.key||'x',el.getAttribute('aria-label')||'','jsfig');if(!big)return;
    const ar=(big.cv.style.aspectRatio||'').split('/').map(Number);jb.style.setProperty('--ar',ar[0]>0&&ar[1]>0?ar[0]/ar[1]:1.5);
    jb.appendChild(big.cv);jb.appendChild(big.ctl);jb.style.display='block';im.style.display='none';z.classList.add('open');return}
  im.src=el.src;im.alt=el.alt;z.classList.add('open');}
function unzoom(){const z=$('#cm-zoom');z.classList.remove('open');z.querySelector('.jsbig').innerHTML='';}
$('#cm-zoom').onclick=e=>{if(tgt(e).closest('.jsbig'))return;unzoom()};
$('#cm-list').addEventListener('scroll',()=>{touched=Date.now()},{passive:true});
/* ---- 一覧の幅（左の縁をドラッグ。ダブルクリックで元の幅）と、文字の大きさ（A− A＋ の7段階） ----
   どちらもブラウザが覚える（zemi-listw・zemi-listfs。デッキごとではなく共通）。値は :root の --listw・--ls なので、描き直し（ライブも）では変わらない */
const LWKEY='zemi-listw',LSKEY='zemi-listfs',FS=[.9,1,1.15,1.3,1.45,1.6,1.8];
function memGet(k){try{return localStorage.getItem(k)}catch(e){return null}}
function memSet(k,v){try{if(v==='')localStorage.removeItem(k);else localStorage.setItem(k,String(v))}catch(e){}}
function setLW(w){const R=document.documentElement.style;if(w)R.setProperty('--listw',w+'px');else R.removeProperty('--listw')}
function clampW(w){return Math.round(Math.max(300,Math.min(w,1100,innerWidth-420)))}   // 本文（スライドと原稿）に 420px は残す
let fsI=FS.indexOf(+(memGet(LSKEY)||1));if(fsI<0)fsI=1;
function setFS(i){fsI=Math.max(0,Math.min(FS.length-1,i));document.documentElement.style.setProperty('--ls',FS[fsI]);
  $('#cm-fs-dn').disabled=fsI===0;$('#cm-fs-up').disabled=fsI===FS.length-1;
  document.querySelectorAll('#cm-list .fx').forEach(el=>{el._w=0;fxFit(el)})}
{const w0=+memGet(LWKEY)||0;if(w0)setLW(clampW(w0));
 addEventListener('resize',()=>{const w=+memGet(LWKEY)||0;if(w)setLW(clampW(w))});
 setFS(fsI);
 const dn=$('#cm-fs-dn'),up=$('#cm-fs-up'),g=$('#cm-grip');dn.title=L.fs_dn;up.title=L.fs_up;g.title=L.grip_t;
 dn.onclick=()=>{setFS(fsI-1);memSet(LSKEY,FS[fsI])};up.onclick=()=>{setFS(fsI+1);memSet(LSKEY,FS[fsI])};
 let dragW=false;
 g.addEventListener('pointerdown',e=>{dragW=true;try{g.setPointerCapture(e.pointerId)}catch(_){}document.body.classList.add('cm-drag');e.preventDefault()});
 g.addEventListener('pointermove',e=>{if(dragW)setLW(clampW(innerWidth-e.clientX))});
 const end=()=>{if(!dragW)return;dragW=false;document.body.classList.remove('cm-drag');
   const w=parseInt(document.documentElement.style.getPropertyValue('--listw'))||0;memSet(LWKEY,w||'')};
 g.addEventListener('pointerup',end);g.addEventListener('pointercancel',end);
 g.addEventListener('dblclick',()=>{setLW(0);memSet(LWKEY,'')})}
function exportData(list){return{format:'zemi-comments',version:1,deck:document.title.replace(/ 原稿$/,''),page_id:PAGE_ID,
  html:LIVE.path||decodeURIComponent(location.pathname),
  slides:secs.length,exported:new Date().toISOString(),
  comments:[...(list||C)].sort((p,q)=>p.slide-q.slide||p.n-q.n).map(({lost,...c})=>c),
  ...(DEL.size?{deleted:[...DEL]}:{})}}   // deleted：消した印（ライブで、別のタブ・作業フォルダの保存と重ねるときに、消したものを戻さない。AI の道具は読まない）
function asText(list){const d=exportData(list);let s=`# コメント：${d.deck}（${d.comments.length}件）\n`,last=0;
  d.comments.forEach(c=>{if(c.slide!==last){s+=`\n## スライド ${c.slide}\n`;last=c.slide;}
    s+=c.kind==='answer'?`- #${c.n} ${c.q} への答え（問題：${c.quote}）\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`
      :c.kind==='text'?`- #${c.n} 原稿「${c.quote}」\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`
      :`- #${c.n} スライドの範囲（左${Math.round(c.rect[0]*100)}%・上${Math.round(c.rect[1]*100)}%・幅${Math.round(c.rect[2]*100)}%・高さ${Math.round(c.rect[3]*100)}%）\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`;
    /* コメントへのコメントは、もとのコメントの下に「↳ #3-1」で（どこへのコメントかと、選んだ文も） */
    (c.replies||[]).forEach(r=>{s+=`  ↳ ${keyOf(c,r)} ${L.reply}${r.of?' · '+ofText(r.of,r.on||'ans'):''}${r.quote?' '+L.oq+r.quote+L.cq:''}\n    → ${r.comment.replace(/\n/g,'\n      ')}\n`});});
  return s;}
/* 書き出すファイル名：ページの名前のまま（01_生成AIは何をしているか → 01_生成AIは何をしているか_コメント.json）。
   どの講座のコメントかは、中の html（書き出したページの場所）で AI が見分ける（comments_read.py） */
function exportName(){return fileBase()+'_コメント.json'}
function fileBase(){const f=(LIVE.path||decodeURIComponent(location.pathname)).split('/').pop()||'';return f.replace(/_(原稿|script)\.html$/,'').replace(/\.html$/,'')||document.title.replace(/ 原稿$/,'')}
/* 書き出し（ファイルで書ける形で、File System Access の無いブラウザ・ライブが止まったとき）：保存先は資料フォルダの README
   （00_README.md の「書き出しの保存先」）で決まる。ページには保存先の名前だけを入れ、絶対パスは入れない（原稿のページを人に渡すと、
   ユーザー名やフォルダの場所が見えるため）。ダウンロードフォルダへ保存し、AI が comments_read.py で読むときに、JSON の html
   （書き出したときのページの場所）の隣の README から保存先を決めて移す */
const SAVE_NAME=document.body.dataset.saveName||'';
function idb(){return new Promise((ok,ng)=>{const r=indexedDB.open('zemi-comments',1);r.onupgradeneeded=()=>r.result.createObjectStore('kv');r.onsuccess=()=>ok(r.result);r.onerror=()=>ng(r.error);})}
async function kv(k,v){const db=await idb();return new Promise((ok,ng)=>{const t=db.transaction('kv',v===undefined?'readonly':'readwrite'),s=t.objectStore('kv');
  const r=v===undefined?s.get(k):v===null?s.delete(k):s.put(v,k);r.onsuccess=()=>ok(r.result);r.onerror=()=>ng(r.error);})}
/* 一覧の上の説明の1行は、ページの形ごとに1つ（msgBase）。知らせ（toast）は一覧の上にも出すが、しばらくしたら形の1行に戻す
   （前は知らせで上書きしたままで、形と合わない文が残った） */
function msgBase(){return RO?L.ro_write:FILEMODE?(FSA?L.fs_msg:L.fs_msg_exp).split('{d}').join(DL_SUB):LIVE.on?'':L.fs_msg_exp}   // ライブ中は説明の1行を出さない（保存も答えも見れば分かる。知らせだけ出す。2026-12-21）
function note(s){const m=$('#cm-msg');m.textContent=s;clearTimeout(m._h);m._h=setTimeout(()=>{m.textContent=msgBase()},8000)}
function toast(s){const t=$('#cm-toast');t.textContent=s;t.classList.add('open');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('open'),6000);note(s);}
/* ---- ファイルで書ける形（ライブのサーバーが立たないとき。AI が live_server.py --no-live でこの形にする）----
   正本はコメントの置き場（このページの隣の コメント/<名前>/）。ページはそこへ書けないので、窓口を通す：
   窓口＝ダウンロードの中の専用のフォルダ <ダウンロード>/sensei-slides-comments/（AI のスクリプトが先に作る。この PC の中だけ）。
   書く者ごとにファイルを分ける（同じファイルを2者が上書きして消し合わない）：ページが書くのは <頭>.comments.json（このページの
   コメント全部）、スクリプトが書くのは <頭>.answers.json（答えと、正本のコメントの写し）。<頭>（DLB）は決まった名前で、中身にもページの印。
   AI の道具（live_wait.py・live_server.py）が、comments を2つのタブと同じ決まりで正本へ重ね、正本が変わるたびに answers を書き直す。
   ページは answers を数秒おきに読む（開いたまま答えが出る）。
   ダウンロードのフォルダ全体は選ばせない：ファイルで開いたページ（file://）は、ブラウザの中でページどうし保存の置き場
   （IndexedDB・許可）を分け合う（Chromium・Chrome・Edge で確かめた）ので、全体の許可とその扱い（ハンドル）を残すと、あとで開いた
   別のローカルの HTML がダウンロードの中を読み書きできうる。専用のフォルダなら、触れるのはコメントのファイルだけ。
   Chrome・Edge（File System Access）：最初にコメントを保存したとき、案内の小窓を出し、その「OK」を押した操作をきっかけに、
   ダウンロードのフォルダでウィンドウを開く（startIn）。選んだフォルダは名前で確かめ、専用のフォルダでなければ同じ小窓で知らせて選び直す。
   選んだフォルダはこのブラウザ（IndexedDB）に1つ覚え（全部のページで共通）、許可が切れたら、そう出して聞き直す。
   File System Access の無いブラウザ（Firefox・Safari）は「書き出し」1つだけ（同じ名前で、ダウンロードの直下へ。AI の道具は名前の形と
   中身の印で拾う。答えはページを開き直すと出る）。保存はいつもこのブラウザにもする（失わない） */
const SKILL='sensei-slides',DL_SUB=SKILL+'-comments';
const FST={dir:null,busy:false,dirty:false,st:''};
// 窓口のファイルの決まった名前の頭（notes_html.py がページに入れる data-dl）。ページが書くのは .comments.json、スクリプトが書くのは .answers.json
const DLB=document.body.dataset.dl||DL_SUB+'_'+(fileBase().replace(/[\\/:*?"<>|\s]+/g,'_').slice(0,24)||'page')+'_'+(PAGE_ID||'0').slice(0,8);
function dlName(){return DLB+'.comments.json'}
function fsNote(st,err){FST.st=st;const el=$('#live-st'),dot=$('#live-dot');if(!FILEMODE)return;
  dot.hidden=false;dot.textContent=FSA?(st==='ok'?L.fs_dot:L.fs_dot_wait):L.fs_dot_exp;dot.title=(FSA?L.fs_dot_t:L.fs_exp_t).replace('{f}',dlName()).replace('{d}',DL_SUB);
  const m=(st==='ask'?L.fs_ask:st==='lapsed'?L.fs_lapsed+` <a href="#" id="fs-allow">${esc(L.fg_allow)}</a>`:st==='fail'?L.fs_fail.replace('{e}',esc(err||'')):'').split('{d}').join(DL_SUB);
  el.hidden=!m;el.className='live-st'+(st==='fail'||st==='lapsed'?' bad':'');el.innerHTML=m;
  const a=$('#fs-allow');if(a)a.onclick=e=>{e.preventDefault();fsPush()}}
function fsOk(d){return String(d&&d.name||'')===DL_SUB}   // 専用のフォルダだけ（ダウンロードのフォルダそのもの・ほかのフォルダは断る）
async function fsWrite(){const f=await FST.dir.getFileHandle(dlName(),{create:true}),w=await f.createWritable();
  await w.write(JSON.stringify(exportData(),null,1));await w.close()}
/* ウィンドウを開く前の案内の小窓（kind：first＝はじめて選ぶ・wrong＝選び間違えた・again＝許可が切れた）。「OK」（again は
   「許可する」）を押した操作をきっかけにウィンドウを開く。「やめる」ならコメントはこのブラウザに残る。案内は押す物の名前と順だけ */
function fsAsk(kind){return new Promise(res=>{let g=$('#fs-guide');
  if(!g){g=document.createElement('div');g.id='fs-guide';g.className='fs-guide';g.setAttribute('role','dialog');g.setAttribute('aria-modal','true');document.body.appendChild(g)}
  const head=(kind==='wrong'?L.fg_wrong:kind==='again'?L.fg_again:L.fg_head).split('{d}').join(DL_SUB);
  g.innerHTML=`<div class="box"><p class="h">${esc(head)}</p>`
    +(kind==='again'?'':`<ol>${L.fg_steps.split('{d}').join(DL_SUB).split('|').map(s=>`<li>${esc(s)}</li>`).join('')}</ol><p class="note">${esc(L.fg_note)}</p>`)
    +`<div class="row"><button class="cancel" type="button">${esc(L.fg_cancel)}</button><button class="ok" type="button">${esc(kind==='again'?L.fg_allow:L.fg_pick)}</button></div></div>`;
  g.hidden=false;const done=v=>{g.hidden=true;res(v)};
  g.querySelector('.ok').onclick=()=>done(true);g.querySelector('.cancel').onclick=()=>done(false);g.querySelector('.ok').focus()})}
async function fsSave(){
  try{
    if(!FST.dir)FST.dir=await kv('dl:'+SKILL).catch(()=>null)||null;
    if(FST.dir){let p=await FST.dir.queryPermission({mode:'readwrite'});
      if(p!=='granted'){if(!(await fsAsk('again'))){fsNote('ask');return}       // 許可が切れた（開き直した）：短い案内から聞き直す
        p=await FST.dir.requestPermission({mode:'readwrite'})}
      if(p!=='granted'){fsNote('ask');return}}
    else{for(let kind='first';;kind='wrong'){
        if(!(await fsAsk(kind))){fsNote('ask');return}
        const d=await window.showDirectoryPicker({id:'zemi-dl',mode:'readwrite',startIn:'downloads'});
        if(fsOk(d)){FST.dir=d;await kv('dl:'+SKILL,d).catch(()=>{});break}}}   // 違うフォルダ：同じ小窓で知らせて、選び直す
    await fsWrite();fsNote('ok');fsPoll()}
  catch(e){if(e&&(e.name==='AbortError'||e.name==='SecurityError'||e.name==='NotAllowedError')){fsNote('ask');return}
    FST.dir=null;fsNote('fail',e&&e.message)}}
/* 保存のたびに呼ぶ。書いているあいだ・小窓を出しているあいだの保存は、終わったあとに1回にまとめて書く（書くのはいつも全部） */
async function fsPush(){if(!FSA)return;FST.dirty=true;if(FST.busy)return;FST.busy=true;
  try{while(FST.dirty){FST.dirty=false;await fsSave();if(FST.st!=='ok')break}}finally{FST.busy=false}}
/* 窓口の答えのファイル（スクリプトが書く <頭>.answers.json：答えと、正本のコメントの写し）を数秒おきに読む。変わっていれば、
   コメントは2つのタブと同じ決まりで重ね（正本が先。消した印は戻さない）、答えはライブと同じように出す（開いたまま AI の答えが出る）。
   許可が切れていれば読まずに、そうページに出す（黙って古いままにしない） */
async function fsPull(){if(!FST.dir)return;let f;
  try{if(await FST.dir.queryPermission({mode:'readwrite'})!=='granted'){FST.dir=null;fsNote('lapsed');return}
    f=await (await FST.dir.getFileHandle(DLB+'.answers.json')).getFile()}
  catch(e){return}                     // まだ無い（AI がまだ書いていない）
  if(f.lastModified===FST.at)return;let d;
  try{d=JSON.parse(await f.text())}catch(e){return}   // 書きかけ：次に読む
  if(!d||d.page_id!==PAGE_ID)return;FST.at=f.lastModified;
  (Array.isArray(d.deleted)?d.deleted:[]).forEach(x=>{if(typeof x==='string')DEL.add(x)});
  const sv=(Array.isArray(d.comments)?d.comments:[]).filter(c=>c&&typeof c==='object'&&typeof c.id==='string');
  const next=mergeC(sv,C,DEL);let ch=JSON.stringify(next)!==JSON.stringify(C);
  if(ch){C=next;saveDel();try{localStorage.setItem(KEY,JSON.stringify(C))}catch(e){}}
  const M=Object.assign({},A0M),got=[];(Array.isArray(d.answers)?d.answers:[]).forEach(a=>{M[a.id]=a});
  Object.keys(AM).forEach(k=>{if(!(k in M)){delete AM[k];ch=true}});
  Object.keys(M).forEach(k=>{if(JSON.stringify(AM[k])!==JSON.stringify(M[k])){if(!AM[k]||AM[k].at!==M[k].at)got.push(k);AM[k]=M[k];ch=true}});
  if(ch){A.splice(0,A.length,...Object.values(AM));if(A.some(a=>a.jsrc)){if(!window.PF&&d.jsfig)jsLib(d.jsfig);jsReg()}liveRender(got)}
  LIVE.ready=true}
function fsPoll(){if(FST.poll)return;FST.poll=setInterval(fsPull,3000);fsPull()}
/* 開いたとき：前に選んだ窓口の許可が残っていれば、すぐ読み始める。切れていれば、そう出す（「許可する」を押すと聞き直す） */
async function fsResume(){const d=await kv('dl:'+SKILL).catch(()=>null);if(!d)return;
  let p='';try{p=await d.queryPermission({mode:'readwrite'})}catch(e){}
  if(p==='granted'){FST.dir=d;fsNote('ok');fsPoll()}else fsNote('lapsed')}
async function doExport(){
  if(!C.length){toast('コメントがありません');return;}
  const name=FILEMODE?dlName():exportName(),body=JSON.stringify(exportData(),null,1);   // ファイルで書ける形は、AI の道具が探す決まった名前
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([body],{type:'application/json'}));
  a.download=name;document.body.appendChild(a);a.click();a.remove();
  toast('「'+name+'」を保存しました（'+C.length+'件、ダウンロードフォルダ）。AI に「コメントに答えて」と伝えれば、'
    +(SAVE_NAME?'README の保存先「'+SAVE_NAME+'」へ移してから読みます。':'そこから読みます。'));
}
$('#cm-export').onclick=doExport;
$('#cm-export2').onclick=doExport;
$('#cm-copy').onclick=async()=>{const s=asText();
  try{await navigator.clipboard.writeText(s)}catch(e){const t=document.createElement('textarea');t.value=s;document.body.appendChild(t);t.select();document.execCommand('copy');t.remove();}
  note('コメントを文章でコピーしました（チャットに貼り付けられます）。');};
/* 「⋯」：文章でコピー・読み込み（ふだんは使わないので、しまっておく） */
$('#cm-more').onclick=()=>{const x=$('#cm-extra');x.hidden=!x.hidden;$('#cm-more').setAttribute('aria-expanded',String(!x.hidden))};
$('#cm-import').onclick=()=>$('#cm-file').click();
$('#cm-file').onchange=async e=>{const f=e.target.files[0];if(!f)return;
  try{const d=JSON.parse(await f.text());let k=0;(d.comments||[]).forEach(c=>{const o=C.find(x=>x.id===c.id);
    DEL.delete(c.id);(c.replies||[]).forEach(r=>DEL.delete(r.id));   // 読み込んだコメントは、前に消した印があっても戻す（自分で選んだファイル）
    if(o){(c.replies||[]).forEach(r=>{o.replies=o.replies||[];if(o.replies.some(x=>x.id===r.id))return;   // 持っていない追加のコメントだけ足す
        if(o.replies.some(x=>x.n===r.n))r.n=nextRn(o);o.replies.push(r);k++;});return;}
    if(C.some(x=>x.n===c.n))c.n=nextN();C.push(c);k++;});save();render();note(k+'件を読み込みました。');}
  catch(err){alert('読み込めませんでした: '+err.message)}e.target.value='';};
/* 「全部消す」のボタンは置かない（押しまちがえると、コメントが全部なくなる。ライブでは作業フォルダの live.json からも）。消すのは1件ずつ（「直す」→「削除」） */
/* ---- 確認問題に答える（コメントモードでなくても使える） ---- */
document.addEventListener('click',e=>{const b=tgt(e).closest('.qa-btn');if(!b)return;
  const r=b.closest('.qa-row'),i=secs.indexOf(b.closest('section')),c=C.find(c=>c.kind==='answer'&&c.q===r.dataset.q),bb=b.getBoundingClientRect();
  openPop(bb.left,bb.bottom+6,{id:c&&c.id,text:c?c.comment:'',quote:r.dataset.text,label:r.dataset.q+' への答え（スライド '+(i+1)+'）',
    data:{slide:i+1,kind:'answer',q:r.dataset.q,quote:r.dataset.text}});});
$('#cm-mode').onclick=()=>setMode(!on);
$('#cm-open').onclick=()=>setPanel(!panelOpen(),true);
$('#cm-pop .ok').onclick=commitPop;$('#cm-pop .cancel').onclick=()=>closePop(false);   // 取消：書きかけも消す
$('#cm-pop .del').onclick=()=>{if(!pop||!(pop.id||pop.rid))return;const c=pop.id&&C.find(c=>c.id===pop.id);
  if(confirm(pop.rid?L.del_r:c&&(c.replies||[]).length?L.del_with:'このコメントを消しますか？')){delC(pop.id||pop.rid);closePop(false);}};
document.addEventListener('keydown',e=>{
  if(tgt(e).closest('#cm-pop')){if(e.key==='Escape'){e.preventDefault();closePop();}
    if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();commitPop();}return;}
  if(e.key==='Escape'&&PK.id&&!$('#cm-zoom').classList.contains('open')){e.preventDefault();closePeek();return}   // カードの中のつまみにいても閉じる
  if(tgt(e).closest('input,textarea,.jsctl')||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='c'||e.key==='C'){e.preventDefault();setMode(!on);}
  if(e.key==='l'||e.key==='L'){e.preventDefault();setPanel(!panelOpen(),true);}
  if(e.key==='Escape'){if($('#cm-zoom').classList.contains('open'))unzoom();else if(pop)closePop();else if(panelOpen())setPanel(false);else if(on)setMode(false);}
});
/* ---- ライブ：開いたまま、コメントを作業フォルダに保存し、答えを読みこんで出す ----
   live_server.py が出しているページ（http://localhost:ポート/）のときだけ動く（ファイルをじかに開いたときは LIVE_OK が偽で、何もしない）。
   ・コメント：save() のたびに、いまの全部（「書き出し」と同じ形）を POST /live/comments へ送る → 作業フォルダ/comments/live.json
   ・答え：GET /live/state をくり返し呼ぶ（変わるまでサーバーが最大 20 秒待って返す）。answers.json が変わったら A・AM に入れて描き直す
   描き直しは、書きかけ（小窓・範囲を囲んでいる途中）のあいだは待つ。一覧の位置は、いちばん上に見えているコメントで合わせ直す */
const DQ='doc='+encodeURIComponent(document.title.replace(/ 原稿$/,''))+(PAGE_ID?'&page='+encodeURIComponent(PAGE_ID):''),A0M=Object.assign({},AM);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function liveNote(){const el=$('#live-st'),dot=$('#live-dot');dot.hidden=!LIVE.on;if(!LIVE.on){el.hidden=true;return}
  const bad=LIVE.down||LIVE.other||LIVE.saved===false||!!LIVE.unread;el.className='live-st'+(bad?' bad':'');
  document.body.classList.toggle('save-bad',LIVE.saved===false||!!LIVE.down||!!LIVE.other);   // 作業フォルダに保存できない：書き出しを出すdot.className=bad?'bad':'';
  dot.textContent=bad?L.live_bad:L.live;dot.title=bad?'':L.live_t;
  const idle=!bad&&!LIVE.newer&&LIVE.ready&&!LIVE.attend&&C.some(c=>ents(c).some(todoOf));   // 答えていないコメントがあるのに、AI が待っていない
  el.hidden=!(bad||LIVE.newer||idle);
  el.innerHTML=LIVE.other?esc(L.live_other):LIVE.down?esc(L.live_down):LIVE.unread?esc(L.live_unread.replace('{f}',LIVE.unread)):LIVE.saved===false?esc(L.live_unsaved)
    :LIVE.newer?esc(L.live_newer)+`<button id="live-reload" type="button" title="${esc(L.reload_t)}">${esc(L.reload)}</button>`
    :idle?esc(L.live_idle)+`<button id="live-copy" type="button">${esc(L.copy)}</button>`:'';}
$('#live-st').addEventListener('click',e=>{if(e.target.closest('#live-reload'))location.reload();
  if(e.target.closest('#live-copy')){const done=()=>toast(L.copied);try{navigator.clipboard.writeText(L.resume).then(done,()=>toast(L.resume))}catch(x){toast(L.resume)}}});
function livePush(){if(!LIVE.on)return;liveNote();LIVE.dirty=true;clearTimeout(LIVE.pushT);LIVE.pushT=setTimeout(liveSend,250)}
/* 保存は、ページが最後に読んだ・書いた作業フォルダの版（LIVE.cv）を添えて送る。そのあいだに別のタブが保存していれば、サーバーは
   書かずに 409 を返すので、読みこんで重ねて（mergeC）から送り直す。live.json が読めない（503。サーバーは上書きしない）ときは、
   印（LIVE.resync）を付け、読めるようになってから、まず読みこんで重ねてから送る。どちらも、ページに無いコメント
   （別のタブで書いた分）を上書きで消さないため。別の作業フォルダのサーバー（421）には送らない */
async function liveSend(){if(!LIVE.on||LIVE.pushing||!LIVE.dirty||LIVE.other)return;LIVE.pushing=true;let ok=false;
  try{for(let i=0;i<5;i++){
      if(LIVE.resync){if(!(await liveComments()))break;liveRender()}
      LIVE.dirty=false;
      const r=await fetch('/live/comments?'+DQ+'&base='+encodeURIComponent(LIVE.cv||''),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(exportData())});
      if(r.ok){LIVE.cv=(await r.json()).cv;ok=true;break}
      LIVE.dirty=true;
      if(r.status===421){liveOther(true);break}
      if(r.status===409){LIVE.resync=true;continue}      // 別のタブが先に保存した：読みこんで重ねて、すぐ送り直す
      if(r.status===503)LIVE.resync=true;
      break}}catch(e){LIVE.dirty=true}
  LIVE.pushing=false;
  if(ok){const was=LIVE.saved;LIVE.saved=true;if(was===false)liveNote();if(LIVE.dirty)liveSend();return}
  if(LIVE.other)return;
  if(LIVE.saved!==false){LIVE.saved=false;liveNote()}clearTimeout(LIVE.pushT);LIVE.pushT=setTimeout(liveSend,2000)}
/* 作業フォルダのコメントを読みこんで、このページのコメントと重ねる（ライブでは、こちらが元。別のタブで書いた分もここから入る）。
   このページにだけある分（サーバーが止まっていた・live.json が読めなかった・別のタブと同時に書いた）が残れば、送り直す。
   読みこめたら true（読めない 503 なら LIVE.resync を付けて false） */
async function liveComments(){let d;try{const r=await fetch('/live/comments?'+DQ);if(!r.ok){if(r.status===503)LIVE.resync=true;if(r.status===421)liveOther(true);return false}d=await r.json()}catch(e){return false}
  LIVE.cv=d.cv;LIVE.resync=false;const sv=d.data&&Array.isArray(d.data.comments)?d.data:null;
  const svC=sv?sv.comments.filter(c=>c&&typeof c==='object'&&typeof c.id==='string'):[],svDel=sv&&Array.isArray(sv.deleted)?sv.deleted:[];
  svDel.forEach(x=>{if(typeof x==='string')DEL.add(x)});
  const next=mergeC(svC,C,DEL),sd=new Set(svDel);
  const mine=JSON.stringify(next)!==JSON.stringify(mergeC(svC,[],DEL))||[...DEL].some(x=>!sd.has(x));
  C=next;saveLocal();if(mine)livePush();return true}
/* 別の作業フォルダのサーバー：送るのも読むのもやめ、そう出す（ほかのページのコメントを混ぜない）。戻れば（on=false）また始める */
function liveOther(on){if(!!LIVE.other===on)return;LIVE.other=on;liveNote();if(on)toast(L.live_other_t)}
/* サーバーの状態を、ページのデータ（A・AM）に入れる。ページに入っていた答えに、answers.json の答えを重ねる。
   作業フォルダの読めないファイル（answers.json・live.json）は、前に読めた答えを出したまま、そう出す */
function liveApply(s){LIVE.v=s.v;if(!s.same){const u=(s.unreadable||[]).join(', ');if(u!==(LIVE.unread||'')){LIVE.unread=u;liveNote()}}
  if(s.same||!s.answers)return;const got=[];let ch=false;
  if(s.page)LIVE.path=s.page;
  const M=Object.assign({},A0M);s.answers.forEach(a=>{M[a.id]=a});
  Object.keys(AM).forEach(k=>{if(!(k in M)){delete AM[k];ch=true}});
  Object.keys(M).forEach(k=>{if(JSON.stringify(AM[k])!==JSON.stringify(M[k])){if(!AM[k]||AM[k].at!==M[k].at)got.push(k);AM[k]=M[k];ch=true}});
  if(ch){A.splice(0,A.length,...Object.values(AM));if(A.some(a=>a.jsrc)){if(window.PF)jsReg();else liveLib()}}   // 動かせる図：スクリプトが変わった図だけ読み直す
  const wk=(s.working||[]).slice().sort().join('\n');
  if(wk!==LIVE.wk){LIVE.wk=wk;LIVE.working=new Set(s.working||[]);ch=true}
  if(!!s.attend!==LIVE.attend){LIVE.attend=!!s.attend;ch=true}
  if(ch)liveNote();
  if(LIVE.html0==null)LIVE.html0=s.html;else if(s.html!==LIVE.html0&&!LIVE.newer){LIVE.newer=true;liveNote()}
  if(ch)liveRender(got)}
/* 動かせる図の描画部品：ファイルのページに入っていなければ（動かせる図の答えが、ライブで初めて来た）、サーバーから読む */
function liveLib(){if(LIVE.lib)return;LIVE.lib=1;const sc=document.createElement('script');sc.src='/live/jsfig.js';
  sc.onload=()=>{jsLib('');jsReg();liveRender()};document.head.appendChild(sc)}
/* 書きかけのあいだは描き直さない（小窓の入力が消える）。文を選んでいるだけなら、8 秒まで待つ */
function liveBusy(){if(drag||pop)return 2;const sl=getSelection();return sl&&!sl.isCollapsed?1:0}
function liveRender(got){if(!LIVE.pend)LIVE.pendAt=performance.now();LIVE.pend=true;(got||[]).forEach(k=>LIVE.got.add(k));clearTimeout(LIVE.rT);LIVE.rT=setTimeout(liveFlush,80)}
function liveFlush(){if(!LIVE.pend)return;const busy=liveBusy();
  if(busy===2||(busy===1&&performance.now()-LIVE.pendAt<8000)){
    if(busy===2&&LIVE.got.size&&!LIVE.told){LIVE.told=true;toast(L.live_hold)}
    clearTimeout(LIVE.rT);LIVE.rT=setTimeout(liveFlush,600);return}
  LIVE.pend=false;LIVE.told=false;const box=$('#cm-list'),top=box.getBoundingClientRect().top;let an=null;
  for(const it of box.querySelectorAll('.cm-item')){const r=it.getBoundingClientRect();if(r.bottom>top+4){an={id:it.dataset.id,off:r.top-top};break}}
  render();
  if(an){const it=box.querySelector(`.cm-item[data-id="${an.id}"]`);if(it)box.scrollTop+=it.getBoundingClientRect().top-top-an.off}
  const ls=LIVE.ready?[...LIVE.got].map(k=>{const f=findAny(k);return f?keyOf(f.c,f.r):''}).filter(Boolean):[];LIVE.got.clear();
  if(ls.length)toast(L.live_got+ls.slice(0,4).join(' ')+(ls.length>4?L.more:''))}
async function liveStart(){if(!LIVE_OK)return;let s=null;
  try{const r=await fetch('/live/state?'+DQ);if(r.ok)s=await r.json()}catch(e){}
  if(s&&s.other){LIVE.on=true;document.body.classList.add('live');liveOther(true)}   // この番地では、別の作業フォルダのライブが動いている
  else if(!s||!s.live)return;
  else{LIVE.on=true;document.body.classList.add('live');await liveComments();liveApply(s);
  if(FIRST_SEEN){A.forEach(a=>{seen[a.id]=a.at});try{localStorage.setItem(SEENKEY,JSON.stringify(seen))}catch(e){}}}   // この番地ではじめて開いたときは、いまある答えを全部「見た」として始める
  $('#cm-msg').textContent=msgBase();
  clearTimeout(LIVE.rT);LIVE.pend=true;LIVE.pendAt=0;liveFlush();LIVE.ready=true;liveNote();
  try{if(matchMedia('(min-width:900px)').matches&&localStorage.getItem(PANELKEY)!=='closed')setPanel(true);}catch(e){}
  for(;;){s=null;const t0=performance.now();
    try{const r=await fetch('/live/state?'+DQ+'&v='+encodeURIComponent(LIVE.v)+'&wait=20');if(r.ok)s=await r.json()}catch(e){}
    if(s&&s.other){LIVE.down=false;liveOther(true);await sleep(2500);continue}
    if(LIVE.other&&s&&s.live){liveOther(false);toast(L.live_back);await liveComments();liveRender()}
    if(!s||!s.live){if(!LIVE.down){LIVE.down=true;liveNote();toast(L.live_stop)}await sleep(2500);continue}
    if(LIVE.down){LIVE.down=false;liveNote();toast(L.live_back);if(LIVE.dirty)liveSend()}
    if(s.same){if(performance.now()-t0<300)await sleep(1000);continue}
    if(s.cv!==LIVE.cv&&!LIVE.dirty&&!LIVE.pushing){await liveComments();liveRender()}   // 別のタブで書かれたコメント
    liveApply(s)}}

jsLib(D0.jsfig);jsReg();
/* ---- 読むだけのページ（RO）：案内・前のコメント・ライブへ移る ---- */
/* 書こうとしたとき：案内は1か所だけ。一覧が開いていれば、上の1行（msgBase と同じ文）を光らせる。閉じていれば下の知らせ */
function roTell(){if(!panelOpen()){toast(L.ro_write);return}const m=$('#cm-msg');m.textContent=msgBase();m.classList.remove('flash');void m.offsetWidth;m.classList.add('flash')}
/* 前の版のページ（ファイルで開いて書けた）で書いて、このブラウザにだけ残っているコメント（LEG）。ページの中に無い（ライブに届いていない）ものだけ。
   失わないよう、件数と「書き出し」「文章でコピー」を出す（書き出しは、AI が次にコメントを読むときに拾う。live_wait.py の始め）。
   ライブの番地へは自動では移らない（ライブのページはブラウザの保存の置き場が別で、このコメントは付いていかない） */
let LEG=[];const HKEY=KEY+':handed';
function legacyLoad(){let old=[],handed=new Set();try{old=JSON.parse(localStorage.getItem(KEY)||'[]')||[]}catch(e){}
  try{handed=new Set(JSON.parse(localStorage.getItem(HKEY)||'[]')||[])}catch(e){}
  const have=new Set();C.forEach(c=>{have.add(c.id);(c.replies||[]).forEach(r=>have.add(r.id))});A.forEach(a=>have.add(a.id));
  LEG=(Array.isArray(old)?old:[]).filter(c=>c&&typeof c.id==='string'&&!handed.has(c.id)&&[c,...(c.replies||[])].some(x=>!have.has(x.id)))}
function legacyNote(){const el=$('#live-st');if(!LEG.length){el.hidden=true;return}
  const n=LEG.reduce((s,c)=>s+1+(c.replies||[]).length,0);el.hidden=false;el.className='live-st bad';
  el.innerHTML=esc(L.ro_left.replace('{n}',n))+`<button id="leg-export" type="button">${esc(L.ro_export)}</button><button id="leg-copy" type="button">${esc(L.ro_copy)}</button>`
    +(LIVE.url?`<a id="leg-live" href="${esc(LIVE.url)}">${esc(L.ro_live)}</a>`:'')}
function legacyDone(){try{const h=new Set(JSON.parse(localStorage.getItem(HKEY)||'[]')||[]);LEG.forEach(c=>h.add(c.id));localStorage.setItem(HKEY,JSON.stringify([...h]))}catch(e){}}
$('#live-st').addEventListener('click',async e=>{
  if(e.target.closest('#leg-export')){const body=JSON.stringify(exportData(LEG),null,1),a=document.createElement('a');a.href=URL.createObjectURL(new Blob([body],{type:'application/json'}));
    a.download=exportName();document.body.appendChild(a);a.click();a.remove();toast(L.ro_exported.replace('{f}',exportName()));legacyDone()}
  if(e.target.closest('#leg-copy')){const t=asText(LEG);try{await navigator.clipboard.writeText(t);toast(L.copied)}catch(x){toast(L.ro_copy_fail)}}});
/* このページのライブのサーバーが動いているか：番地はページの印から決まる（livelib.default_port と同じ計算）。画像を1枚読むだけで問い合わせ、
   サーバーは「このページの印か」だけを答える（印が合えば小さな画像、違えば 404。コメントも作業の場所も返さない）。合えばライブの番地へ移る */
function livePort(){return /^[0-9a-f]{16}$/.test(PAGE_ID)?8900+parseInt(PAGE_ID.slice(0,8),16)%200:0}
function liveProbe(){const port=livePort();if(!RO||!port)return;const url='http://localhost:'+port+'/',im=new Image();let over=false;
  const t=setTimeout(()=>{over=true;im.src=''},3000);
  im.onload=()=>{if(over)return;clearTimeout(t);LIVE.url=url;if(LEG.length)legacyNote();else location.replace(url+location.hash)};
  im.onerror=()=>clearTimeout(t);
  im.src=url+'live/ping.png?page='+encodeURIComponent(PAGE_ID)+'&t='+Date.now()}
if(FILEMODE){document.body.classList.add('fmode');document.body.classList.toggle('fsa',FSA);fsNote(FSA?'':'exp');if(FSA)fsResume()}
if(RO){document.body.classList.add('ro');const d=$('#live-dot');d.hidden=false;d.textContent=L.ro;d.title=L.ro_t}
/* 確認問題の答えの欄の見出し：ページの形ごとの文（notes_html.py が入れるのはライブの文。前は形を問わず書き出しを前提にした文で、ライブと食い違った） */
document.querySelectorAll('.qa-h').forEach(h=>{h.textContent=RO?L.qa_ro:FILEMODE?(FSA?L.qa_fs:L.qa_exp):L.qa_live});
$('#cm-msg').textContent=msgBase();
load();render();if(RO){legacyNote();liveProbe()}
/* 広い画面では、コメントか答えがあればサイドバーを開いて始める（閉じたら覚える）。狭い画面は閉じて始め、印を押すと下から出る */
try{if(matchMedia('(min-width:900px)').matches&&localStorage.getItem(PANELKEY)!=='closed'&&IT.length)setPanel(true);}catch(e){}
restorePos();
liveStart();
