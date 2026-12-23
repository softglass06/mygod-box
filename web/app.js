'use strict';
/* ==========================================================================
   《神说》像素沙盒 · 前端
   ========================================================================== */
const $ = (s, r = document) => r.querySelector(s);
let MW=80,MH=48;
const T = 32, CW = 1280, CH = 768;
const CAMP = [21, 12];
const LAYERS = ['情感','意志', '认知', '记忆', '因果', '概念'];
const LAYER_DESC = {
  '意志':'强制离开原伴侣并趋向目标。',
  '情感': '让心先于意志动起来。本人清楚知道，是你改了这份爱。',
  '认知': '本人确信自己从始至终爱的就是对方，会重新解释过往。',
  '记忆': '过去的爱情记忆里，同行的人都换成了对方。',
  '因果': '从今往后，无论怎么绕路，都会与对方重逢。',
  '概念': '对本人而言，“爱”这个字只指向对方，其余牵念都淡去。',
};
const ABILITIES = ['长寿', '丰产', '医术', '先知', '通感', '金石手'];
const ABILITY_DESC = {
  '长寿': '寿数延长二十余载。',
  '丰产': '每次采集带回的粮食近乎翻倍。',
  '医术': '营地少受意外与病痛侵扰，染病的人也能被治愈。',
  '先知': '能隐约看见命运的纹路：蒸汽灵感积累更快，营地信仰更凝聚。',
  '通感': '能感到旁人的悲喜：营地信仰更凝聚，人心更安稳。',
  '金石手': '敲打金石时如有神助：蒸汽造物的灵感积累更快。',
  '灵视': '在长久的祈愿中睁开眼，看见了常人看不见的东西。（自悟）',
  '巧手': '摸索久了，手里自然有分寸：采集更多，也更懂机械。（自悟）',
  '静心': '失去过、也熬过来的人：营地少受意外与瘟疫侵扰。（自悟）',
};
const COSTS = { twist_love: 15, resurrect: 30, build_altar: 10, bless: 8, dream: 3, harvest: 12, rain: 10 };
const COST_DISASTER = { '洪水': 25, '旱灾': 18, '瘟疫': 28 };
const COST_SHAPE = { '拔山': 20, '引水成湖': 15, '育林': 8 };
const DISASTERS = ['洪水', '旱灾', '瘟疫'];
const DISASTER_DESC = {
  '洪水': '河水漫过河岸：冲走大半存粮，可能有人被卷走；约 12 日内采集减半。',
  '旱灾': '毒日头晒裂田土：立刻折损 25 份存粮；约 18 日内采集减半。',
  '瘟疫': '寒热在营地蔓延：数人染病卧床，需要医治或祈愿；约 20 日。',
};
const SHAPES = ['拔山', '引水成湖', '育林'];
const SHAPE_DESC = {
  '拔山': '在目标处拔起 3×3 的山峦，永久改变地形；山不可通行。',
  '引水成湖': '让 3×3 的大地陷成湖水；水不可通行。',
  '育林': '让 3×3 的荒地长成树林；林不可通行，但可采集。',
};
const DEFAULT_NAMES = ['a', 'b', 'c', 'd'];
const NAME_HINTS = [
  '性情沉稳，惜字如金，却把身边人记在心里。和b相依为命。',
  '性情温婉，总把最好的留给身边人。a的伴侣。',
  '沉默寡言，认准的事十年不改。心里装着b。',
  '生性倔强，只信亲眼所见。和a从小认识。',
];
const C = {
  grass: '#557f4c', grass2: '#59844e', grass3: '#739b56',
  water: '#23658a', water2: '#3487ab', water3: '#74c3cc',
  sand: '#b99c69', sand2: '#b09662', sandDark: '#907348',
  camp: '#93694a', camp2: '#a67f59', camp3: '#7c5941',
  tree: '#204837', tree2: '#2b6641', treeHi: '#65a051', trunk: '#3a2b20',
  field: '#4d4a2c', field2: '#6a6437', crop: '#8aa45c',
  hutWall: '#d9a86b', hutRoof: '#8d4233', hutRoof2: '#c4653f', window: '#e8c88a',
  stone: '#7a8794', stoneDark: '#596470', stoneLight: '#a9b6c2', gold: '#e8c88a',
  skin: '#e3b68d', skin2: '#c9956d',
};
let S = null;
let pos = {};
let selectedId = null;
let twistPick = null;
let pausingWorld = false;
let pendingTwist = null, pendingAbility = null;
let pendingShape = null, pendingDisaster = null;
let currentPreview = null, currentToken = null, pendingFlow = null, modalKind = null;
let currentPrayer = null;
let oathSeenPrayers = new Set();
let currentOathId = null;
let meetTurns = [], meetLast = null, talkPending = false;
let descendForced = false;
const OATH_NAMES = ['江照', '叶蘅', '闻舟', '苏砚'];
const isOath = () => !!(S && S.era === 'oath');
let entryOpen = false, entryStep = 1, entryMode = null;
let seenNotice = 0, noticeInit = false;
let ctxInfo = null;
let hoverId = null;
let polling = false;
let cardCache = { id: null, html: '' };
let hudCache = '';
let rafStarted = false;
let lastFrameT = performance.now();
/* ------------------------------------------------------------------ 工具 */
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}
function escAttr(s) {
  return esc(s).replace(/'/g, '&#39;');
}
function toast(text) {
  const root = $('#toastRoot');
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = text;
  root.appendChild(el);
  setTimeout(() => el.remove(), 2600);
  while (root.children.length > 3) root.removeChild(root.firstChild);
}
async function post(action, body = {}) {
  let res;
  try {
    res = await fetch('/api/' + action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}),
    });
  } catch (e) {
    toast('本地服务没有回应，请确认程序还在运行。');
    throw e;
  }
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (!res.ok) {
    const msg = (data && data.error) || '出了点意外，请再试一次。';
    toast(msg);
    const err = new Error(msg);
    err.handled = true;
    throw err;
  }
  return data;
}
/* ------------------------------------------------------------------ 状态轮询 */
let gameExited=false, failedPolls=0;
const retiredSessions=new Set();
async function poll() {
  if(gameExited)return;
  if (polling) return;
  polling = true;
  try {
    const res = await fetch('/api/state', { cache: 'no-store',signal:AbortSignal.timeout(10000) });
    if(!res.ok)throw new Error('读取世界失败');
    applyState(await res.json());
    failedPolls=0;
  } catch (e) {
    if(++failedPolls===3)toast('暂时无法同步世界，正在重连。');
    if(failedPolls===1)console.error(e)
  }
  finally { polling = false; }
}
function applyState(s, opts = {}) {
  if(gameExited)return;
  if (!s || typeof s !== 'object') return;
  const wasStarted = !!(S && S.started);
  if(retiredSessions.has(s.session))return;
  if(S?.session && s.session && S.session!==s.session){
    retiredSessions.add(S.session);
    closeModal();hideCtx();hudCache='';selectedId=null;twistPick=null;
    entryOpen=true;
  }else if(S && s.rev<S.rev)return;
  if ((s.visit?.id||null)!==(S?.visit?.id||null) || !wasStarted) {
    selectedAnimal=null;selectedId=null; twistPick=null; hideCtx(); clearNotices();pos={};$('#omens').replaceChildren();
    cam={x:0,y:0,z:s.visit?2.4:1};
    if (S?.visit && !s.visit) closeModal();
  }
  const returningHome=!!S?.visit&&!s.visit;
  const cameBack=S?.journey&&!s.journey;
  const prevAnimals=S?.wild?.animals;
  S = s;
  if(prevAnimals&&s.wild?.animals){
    const nowT=performance.now(),prev={};
    for(const a of prevAnimals)if(a.id)prev[a.id]=a;
    for(const a of s.wild.animals){
      const o=prev[a.id];
      if(o&&(o.x!==a.x||o.y!==a.y)&&Math.abs(o.x-a.x)+Math.abs(o.y-a.y)<=3)faunaAnim[a.id]={fx:o.x,fy:o.y,tx:a.x,ty:a.y,t0:nowT};
      else if(o)delete faunaAnim[a.id];
    }
  }else faunaAnim={};
  if(cameBack&&s.returnNews){
    if(s.returnNews.era==='oath')setTimeout(()=>showReturnNews(s.returnNews),0);
    else if(!s.danger?.length)toast('已返回 · 经过 '+s.returnNews.days+' 日，人口从 '+s.returnNews.start+' 变为 '+s.returnNews.end);
  }
  if(s.map){
    MW=s.map.w;MH=s.map.h;
    [CAMP[0],CAMP[1]]=s.map.camp||[21,12];
    if(!wasStarted||entryOpen||(!s.visit&&cam.z===1&&cam.x===0&&cam.y===0&&returningHome))homeView()
  }
  document.body.classList.toggle('visiting',!!s.visit);
  document.body.classList.toggle('oath', !!(s.started && s.era === 'oath'));
  if (!s.started) {
    if (!entryOpen) {
      entryOpen = true;
      entryStep = 1;
      entryMode = null;
      renderEntry();
    }
    return;
  }
  if (!wasStarted || entryOpen) {
    lastLetter=0;shownEvents.clear();chatter.clear();spoken.clear();battleStart.clear();$('#omens').replaceChildren();
    entryOpen = false;
    closeModal();
    $('#entry').hidden = true;
    $('#game').hidden = false;
    startCanvas();
    // 读档/重开局时，已有祈愿不自动弹窗；只弹此后新到的。
    oathSeenPrayers = new Set((s.prayers || []).map(pr => pr.id));
  }
  for (const p of s.people) {
    if (!p.alive) continue;
    const q = pos[p.id];
    if (!q) pos[p.id] = { x: p.x, y: p.y, tx: p.x, ty: p.y };
    else { q.tx = p.x; q.ty = p.y; }
  }
  if (selectedId && !s.people.find(p => p.id === selectedId)) {
    selectedId = null;
    twistPick = null;
    cardCache = { id: null, html: '' };
  }
  if (twistPick && !s.people.find(p => p.id === twistPick.source && p.alive)) twistPick = null;
  renderHud();
  updateCard();
  updateHint();
  checkLetters();
  if (!s.visit) handleNotices(!!opts.fresh);
  if (!s.visit) maybeAutoPrayer();
  if (s.started && s.era==='oath' && !s.visit && s.oath?.pendingDescent && !modalKind && !entryOpen) {
    openForcedDescent(s.oath.pendingDescent);
  }
}
setInterval(poll, 220);
/* ------------------------------------------------------------------ 入口界面 */
function starsHtml(seed) {
  let x = (seed * 2654435761) >>> 0;
  const r = () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0; return x / 4294967296; };
  let h = '<div class="stars">';
  for (let i = 0; i < 96; i++) {
    const big = r() > 0.82 ? ' big' : '';
    h += `<i class="${big}" style="left:${(r() * 100).toFixed(2)}%;top:${(r() * 100).toFixed(2)}%;animation-delay:${(r() * 4).toFixed(2)}s;animation-duration:${(3 + r() * 4.5).toFixed(2)}s"></i>`;
  }
  return h + '</div>';
}
function paintMoon(el){
 const TAU=Math.PI*2,sky=document.querySelector('#sky');
 function rand(seed){let n=seed;return ()=>((n=Math.imul(1664525,n)+1013904223>>>0)/4294967296)}
 function canvas(el){
  const {width:w,height:h}=el.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);
  el.width=w*d;el.height=h*d;
  const c=el.getContext('2d'); c.scale(d,d);return [c,w,h]
 }
 function dot(c,x,y,r,color){c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,TAU);c.fill()}
 function glow(c,x,y,r,color,alpha=1){
  c.save();c.globalAlpha=alpha;
  const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color+(color.length===4?'0':'00'));
  c.fillStyle=g;c.fillRect(x-r,y-r,r*2,r*2); c.restore()
 }
 function star(c,x,y,r,gold=false){
  glow(c,x,y,r*4,gold?'#f4c272':'#c4e1ff',.27);
  c.fillStyle=gold?'#ffe2ae':'#eff7ff';
  c.beginPath();c.moveTo(x,y-r*1.6);c.quadraticCurveTo(x,y,x+r,y);c.quadraticCurveTo(x,y,x,y+r*1.6);c.quadraticCurveTo(x,y,x-r,y);c.quadraticCurveTo(x,y,x,y-r*1.6);c.fill()
 }
 function orb(el){
  const [c,w,h]=canvas(el),rng=rand(243);
  c.translate(w/2,h*.53);
  const r=Math.min(h*.262,w*.185);
  c.scale(r/100,r/100);
  glow(c,0,0,173,'#849bba',.44);
  glow(c,-18,-44,148,'#b3cde9',.56);
  for(let i=0;i<1200;i++){
   const a=rng()*TAU,v=106+Math.pow(rng(),1.7)*230;
   dot(c,Math.cos(a)*v,Math.sin(a)*v*.69,rng()*.62,'rgba(216,220,235,'+rng()*.58+')')
  }
  function ellipse(a,b,t,alpha,start=0,end=TAU){
   c.beginPath();c.ellipse(0,0,a,b,t,start,end);
   c.strokeStyle='rgba(217,192,152,'+alpha+')';c.lineWidth=.61;c.stroke()
  }
  ellipse(149,149,0,.20);ellipse(156,156,0,.36);ellipse(150,150,0,.6,3.45,4.34);
  ellipse(235,63,-.29,.4);ellipse(249,68,-.29,.14);ellipse(219,87,.4,.16);
  for(let i=0;i<144;i++){
    c.rotate(TAU/144);c.strokeStyle=i%6?'#dcc9a64b':'#f2d098ba';c.lineWidth=i%6?.55:1;
    c.beginPath();c.moveTo(0,-156);c.lineTo(0,-(i%6?158:162));c.stroke()
  }
  for(const [x,y,s] of [[-155,16,4],[142,-64,3],[0,-156,7],[-209,83,2],[216,-83,4],[0,156,4]])star(c,x,y,s,true);
  c.save();c.beginPath();c.arc(0,0,100,0,TAU);c.clip();
  const g=c.createRadialGradient(-44,-65,1,-15,-20,130);
  [[0,'#ffffff'],[.16,'#f5f8ff'],[.34,'#dce6f2'],[.52,'#aabace'],[.72,'#636f84'],[.84,'#414e65'],[.945,'#8e9aaf'],[1,'#d2dfee']].forEach(([a,b])=>g.addColorStop(a,b));
  c.fillStyle=g;c.fillRect(-100,-100,200,200);
  glow(c,-45,-61,57,'#fff',.47);
  const rim=c.createRadialGradient(0,0,85,0,0,100);
  rim.addColorStop(0,'#d4e5ff00');rim.addColorStop(.87,'#d4e5ff44');rim.addColorStop(1,'#eef6ffef');
  c.fillStyle=rim;c.fillRect(-100,-100,200,200);c.restore();
  glow(c,-54,-84,42,'#fff',.34)
 }
 if(el && el.clientWidth)orb(el);
}
window.addEventListener('resize',()=>{paintMoon($('#orb'));});
function renderEntry() {
  const el = $('#entry');
  el.hidden = false;
  $('#game').hidden = true;
  const stars = starsHtml(entryStep * 13 + 7);
  if (entryStep === 1) {
    el.innerHTML = `${stars}
      <div class="entry-inner">
        <canvas id="orb"></canvas><div class="entry-brand">神 说</div><small class="edition">万物有灵 · 2.0 先行版</small>
        <div class="entry-sub">永恒之中，万物未生。</div>
        <div class="entry-question">你是否选择超脱世俗的一切，<br>凭自身度过永恒？</div>
        <div class="mode-cards">
          <button class="mode-card" data-act="chooseMode" data-v="free">
            <span class="mode-title">是 · 超脱</span>
            <span class="mode-desc">创造模式：自由权柄、无消耗。想怎么拨弄人间都可以——只能开启新世界，不能载入或复刻入世存档。</span>
            <span class="mode-tag">创造模式 · 自由权柄</span>
          </button>
          <button class="mode-card" data-act="chooseMode" data-v="faith">
            <span class="mode-title">否 · 入世</span>
            <span class="mode-desc">你是人间的神。世人向你祈祷，你回应什么，人间就长出什么。信仰有限，化身会受伤，权柄也会失去。</span>
            <span class="mode-tag">主玩法 · 祈愿回应</span>
          </button>
        </div>
        <div class="entry-foot">入世：祈愿驱动、信仰有限。<br>超脱：独立的创造模式，保留旧日自由权柄。</div>
        <div class="entry-ai"><button class="link-btn" data-act="settings">AI 设置（可选）</button></div>
      </div>`;
    paintMoon($('#orb'));
  } else if (entryMode === 'faith') {
    el.innerHTML = `${stars}
      <div class="entry-inner">
        <div class="entry-brand small">入世</div>
        <button class="preset-card" data-act="quickStart">
          <span class="preset-title">推荐初玩</span>
          <span class="preset-desc">小世界 80 × 48 · 中州 · 人间 · 4 位本族初民 · 0 个其他氏族 · 文明迅速 · 既定情缘</span>
          <span class="preset-note">从江照、叶蘅、闻舟、苏砚四人的旧事开始。第 9 日，会有人为心上人跪下。</span>
          <span class="preset-go">一键开始 ›</span>
        </button>
        <details class="custom oath-more"><summary>更多设置</summary>
          <div class="origins setup">
            <label>出生地 <select id="region"><option selected>中州</option><option>东海</option><option>西漠</option><option>北原</option><option>南疆</option><option>随机</option></select></label>
            <label>世界大小 <select id="worldSize">${[80,160,320,640].map(n=>'<option value="'+n+'">'+n+' × '+n*.6+'</option>').join('')}</select></label>
            <label>生存 <select id="hard"><option>乐土</option><option selected>人间</option><option>苦难</option><option>绝境</option></select></label>
          </div>
          <div class="setup">
            <label class="land">初民命运 <select id="destiny"><option value="fixed" selected>既定命运</option><option value="random">随机人生</option><option value="custom">亲手编织</option></select></label>
          </div>
          <div class="setup lineage">
            <label>本族初民 <input id="count" type="number" value="4" min="0" max="24"></label>
            <label>其他氏族 <select id="groups"><option value="0" selected>无</option><option value="1">1 族</option><option value="2">2 族</option><option value="3">3 族</option><option value="4">4 族</option></select></label>
            <label>血缘 <select id="kin"><option value="strict">近亲禁婚</option><option value="risk">遗传风险</option><option value="free">不限</option></select></label>
            <label>文明 <select id="pace"><option selected>迅速</option><option>标准</option><option>漫长</option><option>永世</option></select></label>
            <small>每族四人，共居河湾。下方仅编写本族前四人。零人口需同时关闭其他氏族。</small></div>
          <div class="land" id="profiles" hidden></div>
          <div class="names-grid">
            ${DEFAULT_NAMES.map((n, i) => `
              <div class="name-card">
                <div class="name-idx">${['其一', '其二', '其三', '其四'][i]}</div>
                <input class="name-input" data-i="${i}" value="${escAttr(OATH_NAMES[i])}" maxlength="12" placeholder="由他们自己取名">
                <div class="name-hint">${esc(NAME_HINTS[i])}</div>
              </div>`).join('')}
          </div>
          <div class="entry-actions">
            <button class="ghost-btn" data-act="entryBack">上一步</button>
            <button class="primary-btn" data-act="entryStart">落名，世界开始</button>
          </div>
        </details>
        <div class="entry-foot">入世：初始信仰 30；回应祈愿会消耗信仰，信众与祭坛每日积攒香火。<br>你只能通过回应祈愿影响世界——没有右键神力，也没有自由输入的神谕。</div>
        <div class="entry-ai"><button class="link-btn" data-act="settings">AI 设置（可选）</button></div>
      </div>`;
  } else {
    el.innerHTML = `${stars}
      <div class="entry-inner">
        <div class="entry-brand small">世界的来处</div>
        <div class="origins">
          <label><input type="radio" name="origin" value="create" checked> 神爱世人<small>塑造河湾，命名初民</small></label>
          <label><input type="radio" name="origin" value="foreign"> 外神降临<small>四年后抵达，世间已有往事</small></label>
        </div>
        <div class="origins setup"><label>出生地 <select id="region"><option>中州</option><option>东海</option><option>西漠</option><option>北原</option><option>南疆</option><option>随机</option></select></label><label>世界大小 <select id="worldSize">${[80,160,320,640].map(n=>'<option value="'+n+'">'+n+' × '+n*.6+'</option>').join('')}</select></label><label>生存 <select id="hard"><option>乐土</option><option selected>人间</option><option>苦难</option><option>绝境</option></select></label></div><details class="custom"><summary>自定义世界</summary>
<div class="setup">        <label class="land">初民命运 <select id="destiny"><option value="fixed">既定命运</option><option selected value="random">随机人生</option><option value="custom">亲手编织</option></select></label></div>
        <div class="setup lineage">
<label>本族初民 <input id="count" type="number" value="4" min="0" max="24"></label>
<label>其他氏族 <select id="groups"><option value="0">无</option><option value="1">1 族</option><option selected value="2">2 族</option><option value="3">3 族</option><option value="4">4 族</option></select></label>
<label>血缘 <select id="kin"><option value="strict">近亲禁婚</option><option value="risk">遗传风险</option><option value="free">不限</option></select></label>
<label>文明 <select id="pace"><option>迅速</option><option>标准</option><option selected>漫长</option><option>永世</option></select></label>
<small>每族四人，共居河湾。下方仅编写本族前四人。零人口需同时关闭其他氏族。</small></div>
<div class="land" id="profiles" hidden></div>
        <div class="names-grid">
          ${DEFAULT_NAMES.map((n, i) => `
            <div class="name-card">
              <div class="name-idx">${['其一', '其二', '其三', '其四'][i]}</div>
              <input class="name-input" data-i="${i}" value="" maxlength="12" placeholder="由他们自己取名">
              <div class="name-hint">${esc(NAME_HINTS[i])}</div>
            </div>`).join('')}
        </div></details>
        <div class="entry-actions">
          <button class="ghost-btn" data-act="entryBack">上一步</button>
          <button class="primary-btn" data-act="entryStart">落名，世界开始</button>
        </div>
        <div class="entry-foot">超脱 · 创造模式：神力无穷，保留自由权柄。只能开启新世界，不能载入或复刻入世存档。名字可以清空，让他们自己取名。进入世界后，点击小人就能知道他们是谁。</div>
      </div>`;
  }
}
document.addEventListener('input',event=>{
  if(event.target.id==='count'){
    const n=Number(event.target.value);
    document.querySelectorAll('.name-card').forEach((el,i)=>el.hidden=i>=n);
  }
});
function afterStart(res) {
  pos = {};
  selectedId = null;
  twistPick = null;
  currentPreview = null;
  currentToken = null;
  pendingFlow = null;
  currentPrayer = null;
  cardCache = { id: null, html: '' };
  oathSeenPrayers = new Set();
  hudCache = '';
  clearNotices();
  noticeInit = true;
  seenNotice = 0;
  entryOpen = false;
  closeModal();
  applyState(res, { fresh: true });
}
async function startWorld() {
  const inputs = [...document.querySelectorAll('.name-input')];
  const names = inputs.map(i => i.value.trim());
  try {
    const origin = entryMode === 'faith' ? 'create' : $('input[name=origin]:checked').value;
    const body = { mode: entryMode, names:origin==='foreign'?DEFAULT_NAMES:names, origin, count:+$('#count').value,groups:+$('#groups').value,kin:$('#kin').value,hard:$('#hard').selectedIndex,pace:$('#pace').selectedIndex,size:+$('#worldSize').value, fate:origin==='foreign'?'fixed':$('#destiny').value,profiles:readProfiles(),region:$('#region').value };
    if (entryMode === 'faith') body.era = 'oath';
    const res = await post('start', body);
    afterStart(res);
  } catch (e) { /* toast 已提示 */ }
}
async function quickStart() {
  try {
    const res = await post('start', {
      mode: 'faith', era: 'oath', origin: 'create',
      names: OATH_NAMES.slice(), count: 4, groups: 0, kin: 'strict',
      hard: 1, pace: 0, size: 80, fate: 'fixed', profiles: [], region: '中州',
    });
    afterStart(res);
  } catch (e) { /* toast 已提示 */ }
}
/* ------------------------------------------------------------------ HUD */
// Preserve the button under the pointer while a new day is rendered.
$('#hud').addEventListener('pointerdown',e=>{
  const button=e.target.closest('button');
  if(button && e.button===0)button.setPointerCapture(e.pointerId);
});
function patchHud(html){
  const root=$('#hud');
  const template=document.createElement('template');
  template.innerHTML=html;
  function sync(parent,next){
    for(let i=0;i<next.childNodes.length;i++){
      const a=parent.childNodes[i],b=next.childNodes[i];
      if(!a){parent.append(b.cloneNode(true));continue}
      if(a.isEqualNode(b))continue;
      if(a.nodeName!==b.nodeName){a.replaceWith(b.cloneNode(true));continue}
      if(a.nodeType===3){a.data=b.data;continue}
      for(const attr of [...a.attributes])if(!b.hasAttribute(attr.name))a.removeAttribute(attr.name);
      for(const attr of b.attributes)if(a.getAttribute(attr.name)!==attr.value)a.setAttribute(attr.name,attr.value);
      sync(a,b)
    }
    while(parent.childNodes.length>next.childNodes.length)parent.lastChild.remove()
  }
  sync(root,template.content)
}
function renderHud() {
  if (!S || !S.started) return;
  const sp = [['⏸', 0], ['1×', 1], ['3×', 3], ['10×', 10]].map(([l, v]) =>
    `<button class="spd ${S.speed === v ? 'on' : ''}" data-act="speed" data-v="${v}" title="时间流速">${l}</button>`).join('');
  if (S.visit) {
    if (S.era === 'oath') {
      const me = selfPerson();
      const key = 'visitoath' + S.visit.id + '-' + S.day + '-' + S.speed + '-' + Number(S.faith || 0) + '-' + (S.visit.jailed ? 1 : 0);
      if (hudCache === key) return;
      patchHud('<div class="hud-left">入世 · 凡间 · <b>' + esc(me.name) + '</b>　神历 ' + S.year + ' 年 ' + S.dayOfYear + ' 日' + (S.visit.forced ? ' · 神临之约' : '') + '</div><div class="speeds">' + sp + '</div><div class="hud-right"><span class="faith-chip"><span>信仰</span><b>' + Number(S.faith || 0).toFixed(1) + '</b><span class="faith-rate">+' + Number(S.faithRate || 0).toFixed(2) + '/日</span></span>' + (S.visit.jailed ? '<span class="tag sick">被囚</span>' : '') + '<button class="hud-btn" data-act="oathLedger">神迹簿</button><button class="hud-btn" data-act="near">身边的生灵</button><button class="hud-btn" data-act="depart">离开凡间</button></div>');
      hudCache = key; return;
    }
    if (hudCache === 'visit' + S.visit.id + '-' + S.day + '-' + S.speed) return;
    const me = selfPerson();
    patchHud('<div class="hud-left">凡间 2.0 先行 · ' + esc(me.name) + '　神历 ' + S.year + ' 年 ' + S.dayOfYear + ' 日</div><div class="speeds">' + sp + '</div><div class="hud-right">' + (S.visit.aware ? '<button class="hud-btn" data-act="inner">心中交谈</button>' : '') + '<button class="hud-btn" data-act="archive">读史</button><button class="hud-btn" data-act="near">身边的生灵</button><button class="hud-btn" data-act="depart">离开凡间</button></div>');
    hudCache = 'visit' + S.visit.id + '-' + S.day + '-' + S.speed; return;
  }
  if (S.era === 'oath') {
    const faith = `<button class="faith-chip oath-faith" data-act="faithDetail" title="查看香火明细"><span>信仰</span><b>${Number(S.faith).toFixed(1)}</b><span class="faith-rate">+${Number(S.faithRate).toFixed(2)}/日</span></button>`;
    const pop = S.oath?.population ?? S.people.filter(p => p.alive).length;
    const html = `
      <div class="hud-left">
        <div class="brand">神说 <small class="edition">入世</small></div>
        <div class="date">神历 <b>${S.year}</b> 年 · ${S.legacy?.season||''} 第 ${S.dayOfYear} 日</div>
      </div>
      <div class="hud-mid">
        <div class="speeds">${sp}<button class="spd skip-years" data-act="skip" title="暂离人间，跳过若干年">${S.journey ? '返回' : '跨年'}</button></div>
        <span class="food-chip pop-chip">人口 <b>${pop}</b></span>
        <span class="food-chip watch-chip" title="被眷顾者的祈愿优先；命悬一线时你可施以庇护">眷顾 <b>${S.oath?.watchedCount ?? 0}/${S.oath?.watchLimit ?? 2}</b></span>
      </div>
      <div class="hud-right">
        ${faith}
        <button class="hud-btn ${S.prayers.length ? 'alert' : ''}" data-act="prayers">祈愿${S.prayers.length ? `<i>${S.prayers.length}</i>` : ''}</button>
        <button class="hud-btn" data-act="oathLedger">神迹簿</button>
        <button class="hud-btn" data-act="roster">众生</button>
        <button class="hud-btn" data-act="chronicle">大事</button>
        <button class="hud-btn" data-act="descend">下凡</button>
        <button class="hud-btn" data-act="settings">设置</button>
      </div>`;
    if (html !== hudCache) {
      hudCache = html;
      patchHud(html);
    }
    return;
  }
  const faith = S.mode === 'free'
    ? `<div class="faith-chip"><span class="faith-inf">神力 · 无穷</span><span class="faith-rate">超脱</span></div>`
    : `<div class="faith-chip"><span>信仰</span><b>${Number(S.faith).toFixed(1)}</b><span class="faith-rate">+${Number(S.faithRate).toFixed(1)}/日</span></div>`;
  const html = `
    <div class="hud-left">
      <div class="brand">神说 <small class="edition">2.0 先行</small></div>
      <div class="date">神历 <b>${S.year}</b> 年 · ${S.legacy?.season||''} 第 ${S.dayOfYear} 日${S.oldFaith ? ' <span class="tag gold">旧纪世存档</span>' : ''}</div>
    </div>
    <div class="hud-mid">
      <div class="speeds">${sp}<button class="spd skip-years" data-act="skip" title="暂离人间，跳过若干年">${S.journey?"返回":"跨年"}</button></div>
      ${resources()}
    </div>
    <div class="hud-right">
      ${faith}
      <button class="hud-btn" data-act="focusList">关注</button>
      <button class="hud-btn ${S.prayers.length ? 'alert' : ''}" data-act="prayers">${S.silent?'祈愿 · 静默':'祈愿'}${S.prayers.length ? `<i>${S.prayers.length}</i>` : ''}</button>
      <button class="hud-btn" data-act="archive">史书</button>
      <button class="hud-btn" data-act="moreWorld">万象</button>
    </div>`;
  if (html !== hudCache) {
    hudCache = html;
    patchHud(html);
  }
}
function updateHint() {
  const el = $('#mapHint');
  if (!el || !S || !S.started) return;
  if(S.journey){el.textContent='跨年中 · 已过 '+(S.day-S.journey.begin)+' / '+(S.journey.end-S.journey.begin)+' 日 · 点击返回可提前结束';return}
  if(S.era==='oath'&&S.visit){
    if(S.visit.jailed){el.textContent='被囚 · 与看守周旋、顺从要求或设法破禁';el.style.color='#f0b7c4';return}
    el.textContent=(S.visit.forced&&!S.visit.met_anyone?'神临之约 · 至少与一人交谈后才能离开凡间 · ':'')+'化身 · 可穿山渡水 · WASD 或点击行走 · 靠近后按 E 交谈 · '+(S.speed?('每 '+(120/S.speed)+' 秒过一天'):'时间已暂停，点倍率继续');
    el.style.color='';
    return;
  }
  if(S.era==='oath'){
    el.textContent=(S.speed?'滚轮缩放 · 拖动巡游 · 点击小人查看 · 右键人物可眷顾':'已暂停 · 点倍率继续 · 点击小人查看');
    el.style.color='';
    return;
  }
  if(S.visit?.bound){el.textContent='受困 · 找设伏者交涉，或让时间流逝两日后移动脱身';return}
  if(S.visit){el.textContent=(S.visit.wounds?'受伤 · ':'')+(S.visit.kind==='host'?'附身':'化身 · 可穿山渡水')+' · WASD 或点击行走 · E 交谈 · '+(S.speed?('每 '+(120/S.speed)+' 秒过一天'):'时间已暂停，点倍率继续')+'';return;}
  if (twistPick) {
    const p = S.people.find(x => x.id === twistPick.source);
    el.textContent = `为${p ? p.name : 'TA'}选择情感对象 · 点地图上的小人，或右侧关系列表 · Esc 取消`;
    el.style.color = '#f0b7c4';
  } else {
    el.textContent = (S.map.origin?'故土 '+S.map.origin+' · ':'')+(S.speed?'滚轮缩放 · 拖动巡游 · 点击小人查看 · 右键施为':'已暂停 · 点倍率继续 · 右键施为')+'';
    el.style.color = '';
  }
}
/* ------------------------------------------------------------------ 通知条 */
function clearNotices() {
  const stack = $('#noticeStack');
  if (stack) stack.innerHTML = '';
}
function pauseWorld(msg) {
  if (!S || !S.started) return;
  if (S.speed === 0 || pausingWorld) return;
  pausingWorld = true;
  post('speed', { value: 0 }).then(res => {
    applyState(res);
    if (msg) toast(msg);
  }).catch(() => {}).finally(() => { pausingWorld = false; });
}
function handleNotices(fresh) {
  const ns = S.notices || [];
  if (fresh) { seenNotice = 0; noticeInit = true; }
  if (!noticeInit) {
    noticeInit = true;
    seenNotice = ns.length ? Math.max(...ns.map(n => n.id)) : 0;
    return;
  }
  for (const n of ns) {
    if (n.id > seenNotice) {
      seenNotice = n.id;
      if(n.kind==='prayer' && (S.silent || !citizen(n.pid)?.watched || !S.prayers.some(p=>p.pid===n.pid && p.day===n.day)))continue;
      if(S.era==='oath' && n.kind==='prayer'){
        const pr=S.prayers.find(p=>p.pid===n.pid);
        if(!pr || !(pr.spotlight || pr.watched || pr.urgent))continue;
      }
      pushNotice(n);
    }
  }
  document.querySelectorAll('[data-wish]').forEach(el=>{
    if(!S.prayers.some(p=>String(p.id)===el.dataset.wish))el.remove();
  });
}
function pushNotice(n) {
  const stack = $('#noticeStack');
  if (!stack) return;
  const el = document.createElement('div');
  el.className = 'notice kind-' + n.kind + (n.pid ? ' clickable' : '');
  el.innerHTML = `<span class="n-day">第${n.day}日</span><span>${esc(n.text)}</span>`;
  if (n.pid) {
    el.dataset.act = 'openPerson';
    el.dataset.id = n.pid;
  }
  if(n.kind==='prayer'){
    const pr=S.prayers.find(p=>p.pid===n.pid);
    if(S.era==='oath'){
      if(!pr)return;
      el.dataset.act='openPrayer';el.dataset.id=pr.id;delete el.dataset.pid;
      el.innerHTML='<span class="n-day">第'+n.day+'日</span><span>'+esc(pr.name)+'跪在地上，向你祈祷。</span><span class="wishGoal">'+esc(pr.summary)+'</span>';
      el.dataset.wish=pr.id;
    }else if(pr){el.innerHTML+='<span class="wishGoal">'+esc(pr.summary)+'</span>'+dismissBtn(pr.id);el.dataset.wish=pr.id;}
  }
  stack.appendChild(el);
  while (stack.children.length > 3) stack.removeChild(stack.firstChild);
  if(el.dataset.wish)return;
  setTimeout(() => {
    el.classList.add('out');
    setTimeout(() => el.remove(), 450);
  }, 6800);
}
/* ------------------------------------------------------------------ 人物卡 */
let selectedAnimal=null;
let faunaAnim={};
function moteAt(pt){
  for(const [uid,pos] of Object.entries(S?.wild?.motes||{})){
    const mx=pos[0]*T+15,my=pos[1]*T+15;
    if(Math.hypot(pt.x-mx,pt.y-my)<=16)return {uid,pos};
  }
  return null;
}
function animalAt(pt){
  return S.wild.animals.find(a=>Math.abs(pt.x-a.x*T-16)<=17 &&
    Math.abs(pt.y-a.y*T-(a.flying?2:16))<=(a.flying?21:16))
}
function inspectAnimal(id){
  selectedAnimal=id;selectedId=null;cardCache={id:null,html:''};updateCard()
}
function animalCard(a){
  const c=S.wild.clans?.[a.pack],mind=a.mind;
  const where=S.map.names?.[S.map.regions?.[a.y]?.[a.x]]||'河湾';
  const prefer={水:'东海 · 岛岸与水泽',火:'西漠 · 沙丘与暖地',风:'北原 · 冰原与旷野',土:'南疆 · 山林与岩壁',雷:'中州 · 平野与田地'};
  const state=S.wild.raiders.includes(a.id)?'围攻村庄':a.vengeance?'追击仇敌':a.flee>S.day?'逃离险地':a.prey?'追猎':a.kind?.includes('鲸')||a.kind?.includes('鲤')?'浮游':a.flying?'巡飞':'游荡';
  const kin=S.wild.animals.filter(b=>a.pack&&b.pack===a.pack&&b.id!==a.id);
  const canvas=document.createElement('canvas');
  canvas.width=90;canvas.height=78;
  const g=canvas.getContext('2d');
  g.translate(29,a.flying?42:20);
  drawAnimals(g,(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h)},S.wild,[{...a,x:0,y:0}],true);
  return `<div class="card-top"><img width="80" alt="" src="${canvas.toDataURL()}"><div><div class="card-sub">生灵图鉴 · ${where} · ${a.x}, ${a.y}</div><h2>${esc(mind?.name||a.kind)}</h2></div><button class="x" data-act="closeCard">×</button></div>
  <div class="bio">${esc(a.kind)} · ${state} · ${mind?'已开智':'未开智'}</div>
  <div class="stats"><span class="stat">生命<b>${a.hp??'—'} / ${a.maxHp??'—'}</b></span><span class="stat">特性<b>${esc(a.element||'无')} × ${a.strength||0}</b></span></div>
  <h4>偏好栖息地</h4><div class="mem">${prefer[a.element]||'草地与林缘'}</div>
  <h4>族群</h4><div class="mem">${esc(c?.name||(a.pack?a.species+'第'+(Number(a.pack.slice(a.species.length))+1)+'群':'无'))} · 同群 ${kin.length} 只<br>${esc((c?.arts||[]).join('、')||'暂无传承')}</div>
  ${mind?'<h4>性情与经历</h4><div class="mem">'+['好奇','亲和','勇气'].map((k,i)=>k+' '+mind.traits[i]).join('　')+'<br>'+mind.events.map(esc).join('<br>')+'</div>':''}
  ${kin.map(b=>'<button class="mini-btn" data-act="animalInfo" data-id="'+escAttr(b.id)+'">'+esc(b.mind?.name||b.kind+' · '+b.id.slice(1))+'</button>').join('')}`
}
function updateCard() {
  const el = $('#card');
  if (!el) return;
  if(selectedAnimal&&S?.started&&!S.visit&&!selectedId){
    const a=S.wild.animals.find(b=>b.id===selectedAnimal);
    if(a){
      el.hidden=false;
      const key=JSON.stringify([a,S.wild.clans?.[a.pack],S.day]);
      if(key!==cardCache.key){el.innerHTML=animalCard(a);cardCache={id:a.id,key}}
      return
    }
    selectedAnimal=null
  }
  if (!S || !S.started || !selectedId) {
    el.hidden = true;
    if (cardCache.id !== null) {
      el.innerHTML = '';
      cardCache = { id: null, html: '' };
    }
    return;
  }
  const p = S.people.find(x => x.id === selectedId);
  if (!p) {
    selectedId = null;
    el.hidden = true;
    return;
  }
  const html = cardHtml(p);
  if (cardCache.id === p.id && cardCache.html === html) return;
  const st = el.scrollTop;
  el.hidden = false;

  el.innerHTML = html;

  el.scrollTop = st;
  cardCache = { id: p.id, html };
}
function oathCardHtml(p) {
  const alive = p.alive;
  const job = p.job || '无业';
  let h = `<div class="card-top">
      <div><div class="card-sub">${alive ? '在世' : '已故'} · ${p.age} 岁 · ${esc(p.traits.label)}</div><h2>${esc(p.name)}</h2></div>
      <button class="x" data-act="closeCard" aria-label="关闭">✕</button>
    </div>`;
  h += `<p class="bio">${esc(p.traits.desc)}。${alive ? `此刻${esc(p.activity)}。` : `第 ${p.diedDay} 日${esc(p.cause)}。`}</p>`;
  const tags = [`<span class="tag gold">${esc(p.sex === 'f' ? '女' : '男')} · ${esc(job)}</span>`];
  if (p.isChild) tags.push('<span class="tag">孩童</span>');
  if (p.sick) tags.push(`<span class="tag sick">染病 · 余 ${p.sickDays} 日</span>`);
  if (p.watched) tags.push('<span class="tag gold">眷顾中</span>');
  if (p.hero) tags.push('<span class="tag gold">英雄</span>');
  if (p.authority) tags.push(`<span class="tag pink">持有权柄 · ${esc(p.authority)}</span>`);
  if (p.prayer) tags.push('<span class="tag gold">正在祈愿</span>');
  h += `<div class="tags">${tags.join('')}</div>`;
  const rel = p.publicRelations || {};
  const relRow = (label, listHtml) => `<div class="mem"><span>${label}</span>${listHtml}</div>`;
  const refLink = x => x.alive ? `<button class="link-btn" data-act="openPersonFromModal" data-id="${x.id}">${esc(x.name)}</button>` : `${esc(x.name)}（已故）`;
  let relHtml = '';
  if (rel.partner) relHtml += relRow('伴侣', rel.partner.alive ? refLink(rel.partner) : `已故的${esc(rel.partner.name)}`);
  if (rel.parents?.length) relHtml += relRow('父母', rel.parents.map(refLink).join('、'));
  if (rel.children?.length) relHtml += relRow('子女', rel.children.map(refLink).join('、'));
  if (rel.siblings?.length) relHtml += relRow('手足', rel.siblings.map(refLink).join('、'));
  if (relHtml) h += `<h4>公开关系</h4>${relHtml}`;
  if (p.prayer) {
    h += `<div class="prayer-box">
      <div class="pb-title"><span>TA 正在向你祈愿</span><span class="pb-kind">${esc(p.prayer.kindLabel || '心愿')}</span></div>
      <p>「${esc(p.prayer.text)}」<span class="wishGoal">${esc(p.prayer.summary)}</span></p>
      <button class="mini-btn gold" data-act="openPrayer" data-id="${p.prayer.id}">打开祈愿 · 回应</button>
    </div>`;
  }
  const obs = [...(p.observations || [])].reverse();
  h += `<h4>近来可见</h4>` + (obs.length
    ? obs.slice(0, 8).map(o => `<div class="mem"><span>第${o.day}日</span>${o.clue?'<span class="tag pink" style="margin-right:5px">线索</span>':''}${esc(o.text)}</div>`).join('')
    : '<div class="mem">还没有什么值得留意的。</div>');
  const evs = [...(p.publicEvents || [])].reverse();
  if (evs.length) h += `<h4>参与的大事</h4>` + evs.slice(0, 6).map(e => `<div class="mem"><span>第${e.day}日</span>${esc(e.text)}</div>`).join('');
  if (alive && p.watched) {
    const cost = Number(p.protectionCost || 0);
    const afford = cost <= Number(S.faith || 0);
    h += `<div class="watch-hint"><span>你眷顾着${esc(p.name)}。已受庇护 ${p.savedCount || 0} 次；下次命悬一线时，庇护需要 ${cost} 点信仰${afford ? '' : '（以眼下香火还付不起）'}。</span></div>`;
  }
  if (alive) {
    const wl = S.oath?.watchLimit ?? 2, wc = S.oath?.watchedCount ?? 0;
    const full = !p.watched && wc >= wl;
    h += `<div class="card-actions"><button class="act-btn ${p.watched || !full ? 'gold' : ''}" data-act="watch" data-id="${p.id}">${p.watched ? '取消眷顾' : full ? `眷顾 TA（已满 ${wc}/${wl}）` : `眷顾 TA（${wc}/${wl}）`}</button></div>`;
    if (full) h += `<p class="hint-small">同时只能眷顾 ${wl} 人。先放开一位，才能把目光转向${esc(p.name)}。</p>`;
  }
  return h;
}
function cardHtml(p) {
  if (S && S.era === 'oath') return oathCardHtml(p);
  const alive = p.alive;
  const job = p.job || '无业';
  const tags = elements(p.id).map(t=>'<span class="tag gold">'+t+'</span>');
  if(p.militia)tags.push('<span class="tag gold">'+esc(p.militia)+' · 击杀 '+p.defeats+'</span>');
  if(p.beastLore?.length)tags.push('<span class="tag teal">兽族传授 · '+esc(p.beastLore.join('、'))+'</span>');
  if(p.meatDays>30)tags.push('<span class="tag sick">营养不良 · '+p.meatDays+' 日无肉</span>');
  if(p.mandate)tags.push('<span class="tag gold">'+esc(p.mandate)+'</span>');
  if(p.madUntil>S.day)tags.push('<span class="tag sick">疯乱 · 剩余 '+(p.madUntil-S.day)+' 日</span>');

  if (p.partnerName) tags.push(`<span class="tag pink">伴侣 · ${esc(p.partnerName)}</span>`);
  if (p.prayer) tags.push('<span class="tag gold">正在祈愿</span>');
  if (p.sick) tags.push(`<span class="tag sick">染病 · 余 ${p.sickDays} 日</span>`);
  for (const a of p.abilities) {
    const src = (p.abilitySrc || {})[a] === '悟' ? '自悟' : '恩赐';
    tags.push(`<span class="tag ${src === '自悟' ? 'teal' : 'blue'}">${src} · ${esc(a)}</span>`);
  }
  for (const t of p.twists) tags.push(`<span class="tag pink">心被扭曲 · 对${esc(t.targetName)} · ${esc(t.layer==='情感'?'爱慕':t.layer)}</span>`);
  const hungerLabel = p.hunger >= 60 ? `饥饿 (${p.hunger})` : p.hunger >= 25 ? '有些饿' : '饱足';
  let h = `<div class="card-top">
      <div><div class="card-sub">${alive ? '在世' : '已故'} · ${p.age} 岁 · ${esc(job)} · ${esc(p.traits.label)}</div><h2>${esc(p.name)}</h2></div>
      <button class="x" data-act="closeCard" aria-label="关闭">✕</button>
    </div>`;
  h += `<p class="bio">${esc(p.traits.desc)}。${alive ? `此刻${esc(p.activity)}。` : `第 ${p.diedDay} 日${esc(p.cause)}。`}</p>`;
  h+=soulCard(p);
  if (tags.length) h += `<div class="tags">${tags.join('')}</div>`;
  if (alive) {
    h += `<div class="stats">
      <span class="stat">职业<b>${esc(job)}</b></span>
      <span class="stat">心绪<b>${esc(p.mood)}</b></span>
      <span class="stat">信仰<b>${p.faith}</b></span>
      <span class="stat">饱腹<b>${hungerLabel}</b></span>
    </div>`;
  }
  if (p.prayer) {
    h += `<div class="prayer-box">
      <div class="pb-title"><span>TA 正在祈愿</span><span class="pb-kind">${esc(p.prayer.kindLabel || '心愿')}</span></div>
      <p>「${esc(p.prayer.text)}」<span class="wishGoal">${esc(p.prayer.summary)}</span>${dismissBtn(p.prayer.id)}</p>
      <div class="pb-note">第 ${p.prayer.day} 日跪下，这是TA第 ${p.prayerCount || 1} 次祈愿。赐福、丰收或甘霖，都会让相应的祈愿得到回应。</div>
    </div>`;
  }
  if (alive && !p.watched && p.echo) h+='<div class="thought-box"><small>第 '+p.echo.day+' 日 · '+esc(p.echo.mood)+'</small><p>'+esc(p.echo.line)+'</p></div>';
  if (alive && p.watched) {
    const meta = p.thought ? `第 ${p.thoughtDay} 日 · ${p.thoughtSrc === 'ai' ? 'AI 独白' : '本地独白'}` : '尚未聆听';
    h += `<div class="thought-box">
      <div class="tb-head"><span>心语</span><small>${meta}</small></div>
      <p>${p.thought ? '「' + esc(p.thought) + '」' : '……'}</p>
      <button class="mini-btn" data-act="monologue" data-id="${p.id}">${p.thought ? '再听一次' : '聆听心声'}</button>
    </div>`;
  } else if (alive && !p.watched) {
    h += `<div class="watch-hint">
      <span>你还没有注视${esc(p.name)}。</span>
      <button class="mini-btn gold" data-act="watch" data-id="${p.id}">关注 · 听TA心语</button>
      <div class="hint-small">右键人物可赐福或扭曲情感。</div>
    </div>`;
  }
  if (twistPick && twistPick.source === p.id) {
    h += `<div class="pick-banner"><span>点地图上的小人，或点下方关系里的人：选择情感对象</span><button class="mini-btn" data-act="cancelTwistPick">取消</button></div>`;
  }
  const tab=twistPick?'关系':bioTab.id===p.id?bioTab.name:'';
  h+='<div class="bio-tabs">'+['关系','生平','能力','家族'].map(name=>
    `<button data-act="bioTab" data-id="${p.id}" data-v="${name}" aria-pressed="${tab===name}">${name}</button>`).join('')+'</div>';
  if(tab==='家族'){
  if(p.heritage){
    const a=p.heritage;
    h+='<section><h4>家谱与师承 · '+(a.clan?'氏族 '+a.clan:'本族')+' · 农艺 '+a.skill+'</h4><p>父母　'+esc(a.parents.join('、')||'未记载')+'<br>子女　'+esc(a.children.join('、')||'无')+'<br>师父　'+esc(a.master)+'　养亲　'+esc(a.guardian)+'<br>家产　工具 '+a.tools+' 件 · 土地 '+a.plots+' 块</p><p>'+Object.entries(a.gifts).sort((x,y)=>y[1]-x[1]).map(([k,v])=>esc(k)+' '+v).join('　')+'</p></section>'
  }
  }
  if(tab==='能力'){
    h+='<div class="mem">'+esc(elements(p.id).join(' · ')||'尚无元素特性')+'</div>';
  if (p.abilities && p.abilities.length) {
    h += `<h4>能力</h4>` + p.abilities.map(a => {
      const src = (p.abilitySrc || {})[a] === '悟' ? '自悟' : '恩赐';
      return `<div class="mem"><span>${src}</span><b>${esc(a)}</b> · ${esc(ABILITY_DESC[a] || '')}</div>`;
    }).join('');
  }
  }
  if(tab==='关系'){
  const rels = (p.rel || []).filter(r => r.pid !== p.id);
  h += `<h4>关系</h4>`;
  const picking = twistPick && twistPick.source === p.id;
  h += rels.map(r => {
    let label = r.partner ? '伴侣' : r.love >= 70 ? '依恋' : r.love >= 40 ? '亲近' : r.love >= 20 ? '友善' : '平淡';
    if (r.hate >= 20) label = '憎恨';
    return `<button class="rel-row ${r.alive ? '' : 'dead'}" data-act="${picking ? 'pickTarget' : 'selectPerson'}" data-id="${r.pid}">
      <span class="rel-name">${esc(r.name)}${r.alive ? '' : ' †'}</span>
      <span class="rel-bar"><span class="rel-fill" style="width:${Math.max(2, Math.min(100, r.love))}%"></span></span>
      <span class="rel-love">${r.love}</span>
      <span class="rel-tag ${picking ? 'pick-tag' : ''}">${picking ? '选TA' : label}</span>
    </button>`;
  }).join('');
  if (p.twists.length) {
    h += `<h4>生效中的扭曲　<button class="link-btn" data-act="release" data-id="${p.id}">归还本心</button></h4>` + p.twists.map(t =>
      `<div class="mem"><span>第${t.day}日</span>对${esc(t.targetName)} · ${esc(t.layer==='情感'?'爱慕':t.layer)} · ${t.aware ? '本人知道' : '本人不知'}</div>`).join('');
  }
  }
  if(tab==='生平'){
  h += `<h4>记忆　<button class="link-btn" data-act="journal" data-id="${p.id}">翻阅生平 ↗</button></h4>`;
  const mem = [...(p.memory || [])].reverse().slice(0, 6);
  h += mem.length
    ? mem.map(m => `<div class="mem"><span>第${m.day}日</span>${esc(m.text)}</div>`).join('')
    : `<div class="mem">还没有留下什么记忆。</div>`;
  }
  if (alive && p.watched) {
    h += `<div class="card-actions">
      <button class="act-btn ${p.watched ? '' : 'gold'}" data-act="watch" data-id="${p.id}">${p.watched ? '取消注视' : '关注 TA'}</button>
    </div>`;
  } else if(!alive) {
    h += `<div class="card-actions"><button class="act-btn gold wide" data-act="actResurrect" data-id="${p.id}">复活</button></div>`;
  }
  return h;
}
function selectPerson(id) {
  selectedAnimal=null;
  const p = S && S.people.find(x => x.id === id);
  if (!p) return;
  if (twistPick && id !== twistPick.source && p.alive) {
    pickTarget(id);
    return;
  }
  selectedId = id;
  twistPick = null;
  pendingTwist = null;
  cardCache = { id: null, html: '' };
  hideCtx();
  updateCard();
  updateHint();
  if (p.alive && p.prayer) pauseWorld('时间已暂停，可以慢慢读这份祈愿。');
}
/* ------------------------------------------------------------------ 弹窗基础 */
function openModal(html, opts = {}) {
  modalKind = opts.kind || '';
  $('#modalRoot').innerHTML = `<div class="overlay"><div class="modal ${opts.wide ? 'wide' : ''}">${html}</div></div>`;
}
function closeModal() {
  $('#modalRoot').innerHTML = '';
  modalKind = null;
}
function closeModalSafe() {
  if(modalKind==='danger')return;
  if(modalKind==='forced')return;
  if (modalKind === 'question' || modalKind === 'preview') { flowCancel(); return; }
  if (['layer', 'ability', 'dream', 'shape', 'disaster'].includes(modalKind)) { closeSubModal(); return; }
  closeModal();
}
function closeSubModal() {
  pendingTwist = null;
  pendingAbility = null;
  pendingShape = null;
  pendingDisaster = null;
  twistPick = null;
  closeModal();
  updateCard();
  updateHint();
}
/* ------------------------------------------------------------------ 神谕流转 */
function handleFlow(r) {
  if (!r) return;
  if (r.status === 'reply') {
    pendingFlow = null;
    showReply(r.text, r.source);
    return;
  }
  if (r.status === 'question') {
    pendingFlow = { token: r.token, source: r.source, notes: r.notes || [], field: r.question.field };
    showQuestion(r);
  } else if (r.status === 'preview') {
    pendingFlow = { token: r.token, source: r.source, notes: r.notes || [] };
    currentToken = r.token;
    currentPreview = r.preview;
    showPreview(r);
  }
}
function showQuestion(res) {
  const q = res.question;
  pendingFlow.field = q.field;
  let body = '';
  if (q.kind === 'choice') {
    body = `<div class="q-options">${q.options.map(o =>
      `<button class="q-opt" data-act="qAnswer" data-v="${escAttr(o.value)}">
        <span class="q-opt-label">${esc(o.label)}</span>
        <span class="q-opt-hint">${esc(o.hint || '')}</span>
      </button>`).join('')}</div>`;
  } else {
    body = `<div class="q-text">
      <input id="qInput" class="text-input" maxlength="${q.maxlength || 80}" placeholder="${escAttr(q.placeholder || '')}">
      <button class="primary-btn" data-act="qTextSubmit">确定</button>
    </div>`;
  }
  const notes = (res.notes || []).length
    ? `<div class="notes">${res.notes.map(n => `<span>${esc(n)}</span>`).join('')}</div>` : '';
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">确认目标 · ${esc(res.source || '本地')}</div><h3>${esc(q.title)}</h3></div>
      <button class="x" data-act="flowCancel" aria-label="取消">✕</button>
    </div>
    <p class="q-reason">${esc(q.reason || '')}</p>
    ${notes}
    ${body}
    <div class="modal-foot"><button class="ghost-btn" data-act="flowCancel">取消</button></div>
  `, { kind: 'question' });
  if (q.kind === 'text') {
    setTimeout(() => {
      const inp = $('#qInput');
      if (!inp) return;
      inp.focus();
      inp.addEventListener('keydown', ev => {
        if (ev.key === 'Enter') { ev.preventDefault(); submitTextAnswer(); }
      });
    }, 0);
  }
}
async function submitAnswer(value) {
  if (!pendingFlow) return;
  try {
    const r = await post('answer', { token: pendingFlow.token, field: pendingFlow.field, value });
    handleFlow(r);
  } catch (e) { /* toast 已提示 */ }
}
function submitTextAnswer() {
  const inp = $('#qInput');
  if (!inp) return;
  const v = inp.value.trim();
  if (!v) { toast('写下一句话吧。'); return; }
  submitAnswer(v);
}
function showPreview(res) {
  const p = res.preview;
  const notes = (res.notes || []).length
    ? `<div class="notes">${res.notes.map(n => `<span>${esc(n)}</span>`).join('')}</div>` : '';
  const cost = p.mode === 'free'
    ? '神力无穷 · 无代价'
    : `消耗信仰 <b>${p.cost}</b>　现有 ${Number(p.faith).toFixed(1)}`;
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">影响全村</div><h3>${esc(p.title)}</h3></div>
      <button class="x" data-act="flowCancel" aria-label="取消">✕</button>
    </div>
    <div class="preview-box">
      <div class="pv-understand"><span>我的理解</span>${esc(p.understanding)}</div>
      <ul class="pv-lines">${p.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>
      <p class="pv-limits">${esc(p.limits)}</p>
    </div>
    ${notes}
    <div class="pv-cost ${p.can_confirm ? '' : 'bad'}">${cost}${p.reason ? `<div class="pv-reason">${esc(p.reason)}</div>` : ''}</div>
    <div class="modal-foot">
      <button class="ghost-btn" data-act="flowCancel">再想想</button>
      <button class="primary-btn" data-act="confirmDecree" ${p.can_confirm ? '' : 'disabled'}>确认施展</button>
    </div>
  `, { kind: 'preview' });
}
function showReply(text, source) {
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">无法施展 · ${esc(source || '本地')}</div><h3>当前无法施展</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="reply-text">${esc(text)}</p>
    <div class="modal-foot"><button class="primary-btn" data-act="closeModal">知道了</button></div>
  `, { kind: 'reply' });
}
function flowCancel() {
  if (pendingFlow && pendingFlow.token) {
    post('cancel', { token: pendingFlow.token }).catch(() => {});
  }
  pendingFlow = null;
  currentPreview = null;
  currentToken = null;
  twistPick = null;
  pendingTwist = null;
  pendingAbility = null;
  pendingShape = null;
  pendingDisaster = null;
  closeModal();
  if (S && S.started) { updateCard(); updateHint(); }
}
async function startIntent(intent) {
  try {
  hideCtx();
    const r = await post('intent', { intent });
    if(r.status==='preview' && !r.preview.can_confirm){await post('cancel',{token:r.token});return toast(r.preview.reason||'当前无法施展')}
    if(r.status==='preview' && intent.action!=='disaster'){
      currentToken=r.token;
      await confirmDecree();
    }else handleFlow(r);
  } catch (e) { /* toast 已提示 */ }
}
async function confirmDecree() {
  if (!currentToken) return;
  const btn = document.querySelector('[data-act="confirmDecree"]');
  if (btn) btn.disabled = true;
  try {
    const res = await post('confirm', { token: currentToken });
    currentPreview = null;
    currentToken = null;
    pendingFlow = null;
    twistPick = null;
    closeModal();
    applyState(res);
    toast(res.land?.undo?'已施展 · 当日可在史书的「神迹」中撤回':'已施展。');
  } catch (e) {
    poll();
  }
}
/* ------------------------------------------------------------------ 人物卡触发的权柄 */
function openLayerModal() {
  if (!pendingTwist) return;
  const a = S.people.find(p => p.id === pendingTwist.person);
  const b = S.people.find(p => p.id === pendingTwist.target);
  if (!a || !b) return;
  openModal(`
    <div class="modal-head">
      <h3>${esc(a.name)} 对 ${esc(b.name)}</h3>
      <button class="x" data-act="closeSubModal">×</button></div>
      <div class="feelings">${['情感','憎恨','恐惧'].map(v=>
        `<button class="act-btn" data-act="chooseLayer" data-v="${v}">${v==='情感'?'爱慕':v}</button>`).join('')}</div>
  `, { kind:'layer' });
}
function openBlessModal() {
  if (!pendingAbility) return;
  const p = S.people.find(x => x.id === pendingAbility.person);
  if (!p) return;
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">赐福 · 选择才能</div><h3>赐予${esc(p.name)}哪一种恩赐？</h3></div>
      <button class="x" data-act="closeSubModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">恩赐会一直留在TA身上${p.prayer ? '，也会回应TA此刻跪着的祈愿' : ''}。</p>
    <div class="q-options">${[...ABILITIES,p.mandate?'收回神使':'神使'].map(k =>
      `<button class="q-opt" data-act="chooseAbility" data-v="${k}">
        <span class="q-opt-label">${k}</span>
        <span class="q-opt-hint">${esc(ABILITY_DESC[k]||'自主救病、赈粮与安抚')}</span>
      </button>`).join('')}</div>
  `, { kind: 'ability' });
}
async function requestMonologue(id) {
  toast((S.ai && S.ai.enabled) ? 'TA 正在开口……' : '正在聆听……');
  try {
    const res = await post('monologue', { id });
    applyState(res);
    if (S.ai && S.ai.enabled) toast('AI 写下了新的心语');
  } catch (e) { /* toast 已提示 */ }
}
/* ------------------------------------------------------------------ 列表弹窗 */
function showReplyListCheck() { /* placeholder */ }
function showRoster() {
  if (!S || !S.started) return;
  if (S.era === 'oath') return showOathRoster();
  const sorted = [...S.people].sort((a, b) => (b.alive - a.alive) || (b.age - a.age));
  const rows = sorted.map(p => {
    const tags = [];
    if (p.watched) tags.push('<span>被注视</span>');
    if (p.prayer) tags.push('<span>祈愿中</span>');
    if (p.sick) tags.push('<span class="sick">染病</span>');
    if (p.partnerName) tags.push(`<span class="rose">伴侣·${esc(p.partnerName)}</span>`);
    for (const a of p.abilities) tags.push(`<span>${((p.abilitySrc || {})[a] === '悟' ? '自悟·' : '') + esc(a)}</span>`);
    if (!p.alive) tags.push('已故');
    const sub = p.alive ? `${p.job || '无业'} · ${p.traits.label} · ${p.activity}` : `${p.job || ''} · 第 ${p.diedDay} 日${p.cause}`;
    return `<button class="list-row" data-act="openPersonFromModal" data-id="${p.id}">
      <span class="lr-main"><span class="lr-name">${esc(p.name)}${p.alive ? '' : ' †'} <small style="color:#8d97a6;font-weight:400;font-size:12px"> ${p.age} 岁 · ${escape(p.sex === 'f' ? '女' : '男')}</small></span><span class="lr-sub">${esc(sub)}</span></span>
      <span class="lr-tags">${tags.join(' ')}</span>
    </button>`;
  }).join('');
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">众生</div><h3>这片土地上的 ${S.people.length} 个人</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">点一个人，查看TA此刻在做什么、爱着谁、记着什么。已故的人也在名单里。</p>
    ${rows}
  `, { wide: true, kind: 'roster' });
}
function escape(s) { return esc(s); }
function showPrayers() {
  if (!S || !S.started) return;
  if (S.era === 'oath') return showOathPrayers();
  pauseWorld('已暂停时间，可以慢慢看这些祈愿。');
    const rows=S.letters.slice().reverse().sort((a,b)=>(b.priority??150)-(a.priority??150)).map(e=>{
      const p=citizen(e.pid),ask=e.kind==='问';
      let body='<article class="missive"><small>第 '+e.day+' 日 · '+esc(e.kind)+' · '+esc(p?.name||'佚名')+'</small><p>'+esc(e.text)+'</p>';
      if(ask){
        const opts=e.options||e.text.replace(/^我该/,'').replace(/？$/,'').split('，还是');
        body+=opts.slice(0,2).map((v,i)=>'<button class="path" data-act="guide" data-id="'+e.id+'" data-pick="'+('AB'[i])+'">'+('AB'[i])+'　'+esc(v)+'</button>').join('');
      }
      if(e.kind==='异心')body+='<button class="mini-btn gold" data-act="guide" data-id="'+e.id+'" data-punish="1">警告并收回神赐</button>';
      return body+'<button class="mini-btn" data-act="guide" data-id="'+e.id+'">'+(ask?'不回复，让对方自己决定':e.kind==='异心'?'宽恕':'收起')+'</button></article>';
    });
  const list = S.prayers || [];
  const body = list.length ? list.map((pr, idx) => `
    <div class="wishRow"><button class="prayer-list-item ${pr.watched ? 'watched' : ''}" data-act="openPersonFromModal" data-id="${pr.pid}">
      <span class="pli-head">
        <span>${idx + 1}. ${pr.watched ? '★ ' : ''}${esc(pr.name)}的祈愿 <em class="pli-kind">${esc(pr.kindLabel || '心愿')}</em></span>
        <small>第 ${pr.day} 日 · ${pr.resonance?'灵性 '+pr.resonance+' · ':''}第 ${pr.count} 次 · 还会停留 ${pr.expiresIn} 日 · 点击查看TA</small>
      </span>
      <span class="pli-text">「${esc(pr.text)}」<strong class="wishGoal">${esc(pr.summary)}</strong></span>
    </button>${dismissBtn(pr.id)}</div>`).join('')
    : '<p class="empty-note">此刻没有人在祈愿。饥饿、病痛、心碎、暗恋与牵挂家人的人，都可能跪下来。</p>';
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">众生愿</div><h3>此刻的祈愿</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <button class="act-btn gold" data-act="silent">${S.silent?'恢复聆听祈愿':'一键不回应所有祈愿'}</button>
    <p class="q-reason">${S.silent?'沉默中。新祈愿不再提醒。':'开启后，当前和未来的祈愿均视为未回应，信仰与记忆照常变化。'}</p>
    <p class="q-reason">时间已暂停。被注视者的祈愿排在最前；其余按痛苦程度与许愿频率排列。祈愿会停留约 ${list.length ? Math.max(...list.map(x => x.expiresIn)) + 1 : 14} 日；赐福、丰收或甘霖，都会让相应的祈愿得到回应。</p>
    ${body}${rows.join("")}
  `, { wide: true, kind: 'prayers' });
}
function showOathPrayers() {
  pauseWorld('已暂停时间，可以慢慢看这些祈愿。');
  const list = S.prayers || [];
  const body = list.length ? list.map((pr, idx) => `
    <button class="prayer-list-item ${pr.watched ? 'watched' : ''}" data-act="openPrayer" data-id="${pr.id}">
      <span class="pli-head">
        <span>${idx + 1}. ${pr.watched ? '★ ' : ''}${esc(pr.name)}的祈愿 <em class="pli-kind">${esc(pr.kindLabel || '心愿')}</em>${pr.urgent ? '<em class="pli-kind urgent">急</em>' : ''}</span>
        <small>第 ${pr.day} 日 · 还会停留 ${pr.expiresIn} 日</small>
      </span>
      <span class="pli-text">「${esc(pr.text)}」<strong class="wishGoal">${esc(pr.summary)}</strong></span>
    </button>`).join('')
    : '<p class="empty-note">此刻没有人在祈愿。疾病、饥饿、心碎、暗恋与牵挂家人的人，都可能跪下来。</p>';
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">众生愿</div><h3>此刻的祈愿</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">回应祈愿需要花费信仰；信仰来自信众每日的香火（+${Number(S.faithRate || 0).toFixed(2)}/日），眼下有 ${Number(S.faith || 0).toFixed(1)}。被眷顾者与急迫的祈愿排在最前。过时未回应，也会被记作你的沉默。</p>
    ${body}
  `, { wide: true, kind: 'prayers' });
}
async function openPrayerCard(id) {
  oathSeenPrayers.add(id);
  pauseWorld();
  try {
    const r = await post('prayer', { op: 'options', id });
    currentPrayer = { id, options: r.options || [], prayer: r.prayer, faith: r.faith, key: null, params: null };
    renderPrayerCard(r.prayer, r.options || [], r.faith);
  } catch (e) { currentPrayer = null; }
}
function maybeAutoPrayer() {
  if (!S || S.era !== 'oath' || S.visit || S.journey || entryOpen || modalKind) return;
  if (S.oath?.pendingDescent) return;
  const fresh = (S.prayers || []).find(pr => pr.spotlight && !oathSeenPrayers.has(pr.id));
  if (!fresh) return;
  oathSeenPrayers.add(fresh.id);
  openPrayerCard(fresh.id);
}
function renderPrayerCard(pr, options, faith) {
  if (!pr) return;
  const related = (pr.relatedNames || []).length ? ` · 相关：${esc(pr.relatedNames.join('、'))}` : '';
  const opts = options.map(o => `
      <button class="q-opt oath-opt ${o.available ? '' : 'unavailable'}" data-act="prayOption" data-key="${escAttr(o.key)}" ${o.available ? '' : 'disabled'}>
        <span class="q-opt-label">${esc(o.label)}<small class="opt-cost">${o.cost ? o.cost + ' 信仰' : '不耗信仰'}</small>${o.authority ? `<small class="opt-auth">${esc(o.authority)}</small>` : ''}</span>
        <span class="q-opt-hint">${esc(o.hint)}${o.available ? '' : `<b class="opt-reason">${esc(o.reason)}</b>`}</span>
      </button>`).join('');
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">第 ${pr.day} 日 · ${esc(pr.kindLabel || '心愿')} · 还会停留 ${pr.expiresIn} 日</div><h3>${esc(pr.name)}的祈愿</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="prayer-quote">「${esc(pr.text)}」</p>
    <p class="q-reason">${esc(pr.summary)}${related}${pr.textSrc === 'ai' ? ' · 由 AI 润色文辞' : ''}</p>
    <p class="q-reason">当前信仰：<b>${Number(faith).toFixed(1)}</b> · 每日香火 +${Number(S.faithRate || 0).toFixed(2)}</p>
    <div class="q-options">${opts}</div>
    <p class="hint-small">选项不可用时会写明原因。回应之后不可更改。</p>`, { kind: 'prayer', wide: true });
}
function prayOption(el) {
  if (!currentPrayer) return;
  const key = el.dataset.key;
  const opt = (currentPrayer.options || []).find(o => o.key === key);
  if (!opt || !opt.available) return;
  currentPrayer.key = key;
  currentPrayer.params = opt.params || null;
  if (opt.cost > 0) {
    const p = currentPrayer.prayer || {};
    openModal(`
      <div class="modal-head">
        <div><div class="modal-kicker">${esc(p.name || '')}的祈愿 · 确认回应</div><h3>${esc(opt.label)}</h3></div>
        <button class="x" data-act="openPrayer" data-id="${currentPrayer.id}" aria-label="返回">✕</button>
      </div>
      <p class="q-reason">${esc(opt.confirm || opt.hint)}</p>
      <p class="pv-cost">需要花费 <b>${opt.cost}</b> 点信仰（现有 ${Number(S.faith).toFixed(1)}，回应后约剩 ${Number(S.faith - opt.cost).toFixed(1)}）。</p>
      <div class="modal-foot">
        <button class="ghost-btn" data-act="openPrayer" data-id="${currentPrayer.id}">再想想</button>
        <button class="primary-btn" data-act="prayConfirm">确认回应</button>
      </div>`, { kind: 'prayer' });
  } else {
    prayConfirm();
  }
}
async function prayConfirm() {
  if (!currentPrayer || !currentPrayer.key) return;
  const { id, key, params } = currentPrayer;
  try {
    const body = { op: 'respond', id, key };
    if (params) body.params = params;
    const res = await post('prayer', body);
    currentPrayer = null;
    applyState(res);
    showReceipt(res.receipt);
  } catch (e) {
    openPrayerCard(id);
  }
}
function showReceipt(r) {
  if (!r) return;
  const lines = (r.lines || []).map(l => `<p>${esc(l)}</p>`).join('');
  const rx = r.reaction;
  const reaction = rx ? `<div class="talk-stage receipt-react"><div class="turn npc"><div class="turn-who">${esc(rx.who || '')}</div>${rx.note ? `<div class="turn-note">${esc(rx.note)}</div>` : ''}<div class="turn-bubble">${esc(rx.text || '')}</div></div>${rx.hint ? `<div class="turn narr">${esc(rx.hint)}</div>` : ''}</div>` : '';
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">神迹回执 · 第 ${r.day} 日</div><h3>${esc(r.title || '回应')}</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="reply-text">${esc(r.summary || '')}</p>
    ${reaction}
    <div class="receipt-lines">${lines}</div>
    ${S && S.era === 'oath' ? '<p class="hint-small">此后几日，留意大事与人物近况——你的选择会在人间慢慢长出余波。</p>' : ''}
    <div class="modal-foot">
      <button class="ghost-btn" data-act="closeModal">合上</button>
      ${r.pid ? `<button class="mini-btn gold" data-act="receiptPerson" data-id="${escAttr(r.pid)}">看看${esc(r.name || 'TA')}现在怎样</button>` : ''}
    </div>`, { kind: 'receipt' });
}
function showOathRoster() {
  pauseWorld();
  const sorted = [...S.people].sort((a, b) => (b.alive - a.alive) || (b.age - a.age));
  const rows = sorted.map(p => {
    const tags = [];
    if (p.watched) tags.push('<span>眷顾</span>');
    if (p.hero) tags.push('<span class="gold">英雄</span>');
    if (p.authority) tags.push(`<span>权柄·${esc(p.authority)}</span>`);
    if (p.prayer) tags.push('<span>祈愿中</span>');
    if (p.sick) tags.push('<span class="sick">染病</span>');
    if (p.partnerName) tags.push(`<span class="rose">伴侣·${esc(p.partnerName)}</span>`);
    if (!p.alive) tags.push('已故');
    const sub = p.alive ? `${p.job || '无业'} · ${p.traits.label} · ${p.activity}` : `${p.job || ''} · 第 ${p.diedDay} 日${p.cause}`;
    return `<button class="list-row" data-act="openPersonFromModal" data-id="${p.id}">
      <span class="lr-main"><span class="lr-name">${esc(p.name)}${p.alive ? '' : ' †'} <small style="color:#8d97a6;font-weight:400;font-size:12px"> ${p.age} 岁 · ${p.sex === 'f' ? '女' : '男'}</small></span><span class="lr-sub">${esc(sub)}</span></span>
      <span class="lr-tags">${tags.join(' ')}</span>
    </button>`;
  }).join('');
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">众生</div><h3>这片土地上的 ${S.people.length} 个人</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">点一个人，查看公开关系、近来可见的举动与TA的祈愿。内心的想法不会写在脸上。<br>你只能同时眷顾 ${S.oath?.watchLimit ?? 2} 人（现 ${S.oath?.watchedCount ?? 0}/${S.oath?.watchLimit ?? 2}）：被眷顾者的祈愿优先，命悬一线时你可以庇护TA——第一次免费，之后越来越贵。</p>
    ${rows}
  `, { wide: true, kind: 'roster' });
}
function showLedger() {
  if (!S || S.era !== 'oath') return;
  pauseWorld();
  const info = S.oath || {};
  const auths = info.authorities || {};
  const reforge = info.reforge || {};
  const stateWord = s => s === 'active' ? '可用' : s === 'sealed' ? '尚未解封' : '已失落';
  const authHtml = Object.entries(auths).map(([name, a]) => {
    const lv = a.levelName || ('一阶');
    let tail = '';
    if (a.state === 'sealed' && a.unlockPop) tail = ` · 需人口 ${a.unlockPop}`;
    else if (a.state === 'lost' && a.holderName) tail = ` · 在${esc(a.holderName)}手中`;
    else if (a.state === 'active' && a.nextLevelPop) tail = ` · ${lv}（人口 ${a.nextLevelPop} 再升）`;
    else if (a.state === 'active') tail = ` · ${lv}`;
    let extra = '';
    if (a.state === 'lost') {
      if (reforge[name]) extra = ` <span class="reforge-bar">重铸中 · 还需 ${reforge[name].remaining} 日</span>`;
      else extra = ` <button class="mini-btn" data-act="reforge" data-name="${escAttr(name)}">香火重铸（${200} 信仰 / 120 日）</button>`;
    }
    return `<span class="auth-chip ${escAttr(a.state)}">${esc(name)} · ${stateWord(a.state)}${tail}</span>${extra}`;
  }).join('');
  const ledger = [...(info.ledger || [])].reverse();
  const rows = ledger.map(e => {
    const tags = [];
    if (e.actor === 'nature') tags.push('天灾 · 非你所为');
    else if (['prayer_unanswered', 'prayer_refused'].includes(e.kind)) tags.push('沉默');
    else if (String(e.kind).startsWith('prayer_twisted')) tags.push('扭曲');
    else if (e.kind === 'prayer_granted') tags.push('应允');
    if (e.authority) tags.push(e.authority);
    if (e.public) tags.push('公开'); else tags.push('私下');
    return `<article class="missive oath-entry">
      <small>第 ${e.day} 日 · ${esc(tags.join(' · '))}</small>
      <p>${esc(e.summary)}</p>
    </article>`;
  }).join('');
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">神迹簿 · 你做过与没做的事</div><h3>权柄与账本</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <h4>权柄 · 人口 ${info.population ?? ''}</h4>
    <div class="auth-grid">${authHtml}</div>
    <p class="q-reason">人口增长会解封与升级权柄：6 人起基础权柄升二阶，8 人解封启迪，10 人升三阶，12 人解封灾劫。升级后的回应更强也更贵。失落的权柄只能等持有者死亡、归还，或以香火重铸慢慢长回来。</p>
    <h4>神迹账本 · ${ledger.length}</h4>
    ${rows || '<p class="empty-note">账本还是空的。回应一次祈愿，这里就会记下第一笔。</p>'}
  `, { wide: true, kind: 'ledger' });
}
function showChronicle() {
  if (!S || S.era !== 'oath') return;
  pauseWorld();
  const events = [...((S.oath || {}).worldEvents || [])].reverse();
  const nameOf = id => { const p = citizen(id); return p ? p.name : '佚名'; };
  const rows = events.map(e => {
    const who = (e.pids || []).map(id => `<button class="link-btn" data-act="openPersonFromModal" data-id="${escAttr(id)}">${esc(nameOf(id))}</button>`).join('、');
    return `<article class="missive"><small>第 ${e.day} 日</small><p>${esc(e.text)}</p>${who ? `<small>涉及：${who}</small>` : ''}</article>`;
  }).join('');
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">人间大事</div><h3>河湾的大事记</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">这里只记公开发生过的事和牵涉其中的人；人心怎么想，要你自己去看。</p>
    ${rows || '<p class="empty-note">还没有什么大事发生。</p>'}
  `, { wide: true, kind: 'chronicle' });
}
function faithDetail() {
  if (!S || S.era !== 'oath') return;
  const info = S.oath || {};
  const bd = info.breakdown || (S.oath && S.oath.breakdown) || {};
  const rates = info.rates || {};
  const pb = rates.person_day_base != null ? rates.person_day_base : 0.15;
  const pv = rates.person_day_devotion != null ? rates.person_day_devotion : 0.45;
  const pf = rates.child_factor != null ? rates.child_factor : 0.5;
  const pa = rates.altar_day != null ? rates.altar_day : 0.22;
  const ph = rates.hero_day != null ? rates.hero_day : 0.22;
  const row = (label, val, note) => `<div class="civ-row"><span class="civ-key">${label}</span><span><b>+${Number(val || 0).toFixed(3)}/日</b>${note ? ' · ' + note : ''}</span></div>`;
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">香火明细</div><h3>信仰从哪里来</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">眼下有 <b>${Number(S.faith || 0).toFixed(1)}</b> 点信仰。信仰来自活着的人公开表现出的虔诚、祭坛与英雄/高虔诚者；内心的怨恨不会立刻减少香火，却可能在别处发作。</p>
    ${row('信众香火', bd.believers, `每人每日 ${pb}~${Number(pb + pv).toFixed(2)} 点（按公开虔诚，孩子×${pf}）`)}
    ${row('祭坛与神殿', bd.altars, `每座每日 +${pa}`)}
    ${row('英雄与高虔诚者', bd.heroes, `每人每日 +${ph}`)}
    <p class="pv-cost">合计 <b>+${Number(bd.total || S.faithRate || 0).toFixed(2)}/日</b> · 上限 999</p>`, { kind: 'faith' });
}
function showCiv() {
  if (!S || !S.started) return;
  const steam = S.steam || { insight: 0, rate: 0, inventions: [], next: null };
  const invHtml = (steam.inventions || []).length ? steam.inventions.map(x =>
    `<div class="civ-item"><b>${esc(x.name)}</b><small>第 ${x.day} 日 · ${esc(x.inventor)} 造</small><p>${esc(x.desc)}</p></div>`).join('')
    : '<p class="empty-note">还没有蒸汽造物。木匠、抄书人与有「金石手」「巧手」的人会慢慢积累灵感。</p>';
  let prog = '';
  if (steam.next) {
    const pct = Math.min(100, Math.round(steam.insight / steam.next.need * 100));
    prog = `<div class="steam-next">
      <div class="sn-head"><span>下一件：${esc(steam.next.name)}</span><small>灵感 ${steam.insight} / ${steam.next.need}（+${steam.rate}/日）</small></div>
      <div class="sn-bar"><i style="width:${pct}%"></i></div>
      <p>${esc(steam.next.desc)}</p>
    </div>`;
  } else {
    prog = '<p class="q-reason">三件蒸汽造物都已问世。</p>';
  }
  const alive = S.people.filter(p => p.alive);
  const jobs = {};
  for (const p of alive) (jobs[p.job || '无业'] = jobs[p.job || '无业'] || []).push(p.name);
  const jobHtml = Object.entries(jobs).map(([j, names]) =>
    `<div class="civ-row"><span class="civ-key">${esc(j)}</span><span>${names.map(esc).join('、')}</span></div>`).join('');
  const gifted = [], awakened = [];
  for (const p of S.people) {
    for (const a of (p.abilities || [])) {
      ((p.abilitySrc || {})[a] === '悟' ? awakened : gifted).push(`${p.name}·${a}`);
    }
  }
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">世道</div><h3>营地的文明与非凡</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">${S.legacy?.pace?['采集','狩猎','木作','农耕','草药','文字','蒸汽研究'][[5,12,30,60,100,200].filter(n=>S.legacy.progress>=S.legacy.pace*n).length]:''} · 每年春天，族人凭观察与创造积累经验。少年七岁拜师，十六岁出师。田契和收成见账簿。</p><h4 class="civ-h">蒸汽造物</h4>
    <p class="q-reason">进入蒸汽研究阶段后，木匠、工匠、抄书人、史学家、神学家，以及拥有「金石手」「巧手」「先知」的人贡献最多。第一台机器大约需要 25 点灵感。</p>
    ${prog}
    ${invHtml}
    <h4 class="civ-h">职业</h4>
    ${jobHtml}
    <p class="q-reason">抄书人会成长为史学家，为营地记下重大事件；虔信并亲历神迹的人可能自悟「灵视」成为神学家；经历失去的人可能自悟「静心」；造出第一台机器的木匠会自悟「巧手」。</p>
    <h4 class="civ-h">非凡能力</h4>
    <div class="civ-row"><span class="civ-key">神赐</span><span>${gifted.length ? gifted.map(esc).join('、') : '尚无'}</span></div>
    <div class="civ-row"><span class="civ-key">自悟</span><span>${awakened.length ? awakened.map(esc).join('、') : '尚无'}</span></div>
  `, { wide: true, kind: 'civ' });
}
function costText(kind, sub) {
  return S.mode === 'free' ? '∞ 无代价' : '信 ' + (kind === 'disaster' ? COST_DISASTER[sub] : COST_SHAPE[sub]);
}
function openShapeModal(tile) {
  if (!tile) return;
  pendingShape = tile;
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">改天换地 · 在此处</div><h3>要把这片地变成什么？</h3></div>
      <button class="x" data-act="closeSubModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">落点中心：第 ${tile[0]} 列、第 ${tile[1]} 行，影响周围 3×3。地形会永久改变。</p>
    <div class="q-options">${SHAPES.map(k =>
      `<button class="q-opt" data-act="chooseShape" data-v="${k}">
        <span class="q-opt-label">${k}<small class="opt-cost">${costText('terraform', k)}</small></span>
        <span class="q-opt-hint">${esc(SHAPE_DESC[k])}</span>
      </button>`).join('')}</div>
  `, { kind: 'shape' });
}
function openDisasterModal() {
  pendingDisaster = true;
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">天灾</div><h3>降下哪一种天灾？</h3></div>
      <button class="x" data-act="closeSubModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">天灾落在整座河湾营地上，不会区分善恶。</p>
    <div class="q-options">${DISASTERS.map(k =>
      `<button class="q-opt" data-act="chooseDisaster" data-v="${k}">
        <span class="q-opt-label">${k}<small class="opt-cost">${costText('disaster', k)}</small></span>
        <span class="q-opt-hint">${esc(DISASTER_DESC[k])}</span>
      </button>`).join('')}</div>
  `, { kind: 'disaster' });
}
/* ------------------------------------------------------------------ 设置 */
function showSettings() {
  const a = (S && S.ai) || { baseUrl: 'https://api.deepseek.com', model: 'deepseek-flash', hasKey: false, enabled: false, calls: 0, lastError: '' };
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">设置</div><h3>AI 与这个世界</h3><button class="hud-btn" data-act="bubbleSwitch">切换村民对白</button><button class="hud-btn" data-act="quietMode">静观世界 · Tab 返回</button></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <div class="set-block">
      <p class="set-note">填一次密钥并保存即可持续使用。启用后，每次与居民或超凡生物交谈都会将话语和相关记忆发往所填接口，可能产生费用。注视人物时，AI 也可参与心语与感情选择。</p>
      <label>接口地址
        <input id="aiBase" class="text-input" value="${escAttr(a.baseUrl || 'https://api.deepseek.com')}" placeholder="https://api.deepseek.com">
      </label>
      <label>模型
        <input id="aiModel" class="text-input" value="${escAttr(a.model || 'deepseek-flash')}" placeholder="deepseek-flash">
      </label>
      <label>API Key
        <input id="aiKey" class="text-input" type="password" value="" placeholder="${a.hasKey ? '已保存（留空则保持不变）' : 'sk-...'}" autocomplete="off">
      </label>
      <label class="check"><input id="aiEnabled" type="checkbox" ${a.switchedOn!==false ? 'checked' : ''}> 启用 AI</label>
      <div class="set-status">当前：${a.enabled ? '已配置 · ' + esc(a.model) : '未接入（本地规则运行）'} · 本次已调用 ${a.calls || 0} 次${a.lastError ? ' · 最近错误：' + esc(a.lastError) : ''}</div>
      <div class="modal-foot">
        <button class="ghost-btn" data-act="aiClear">清除密钥</button>
        <button class="ghost-btn" data-act="probe">保存并测试连接</button><button class="primary-btn" data-act="saveConfig">保存</button>
      </div>
      <button class="ghost-btn" data-act="quitGame">保存并退出游戏</button>
      <p class="set-small">密钥明文保存在本机，EXE 使用 %LOCALAPPDATA%/ShenShuoSandbox04/config.json。测试会向上述接口发一条简短请求，可能产生少量费用。</p>
    </div>
    ${(S && S.started) ? `<hr class="sep">
    <div class="set-block">
      <div class="set-danger-title">重新创世</div>
      <p class="set-note">放弃当前世界与存档，回到最初的提问。这个动作不能撤回。</p>
      <button class="ghost-btn danger" data-act="askReset">新创一界</button>
    </div>` : ''}
  `, { kind: 'settings' });
}
async function saveConfig(test=false) {
  const base_url = $('#aiBase').value.trim();
  const model = $('#aiModel').value.trim();
  const key = $('#aiKey').value.trim();
  const enabled = $('#aiEnabled').checked;
  try {
    const r = await post('config', { base_url, model, key, enabled });
    if (S) S.ai = r.ai;
    hudCache = '';
    if(test && !r.ai.enabled){toast('请填写密钥并勾选启用 AI。');return;}
    if(test){
      const status=$('.set-status'), keyField=$('#aiKey');
      if(keyField){keyField.value='';keyField.placeholder=r.ai.hasKey?'已保存（留空则保持不变）':'请填写密钥';}
      if(status)status.textContent='配置已保存，正在测试…';
      const result=await post('probe');
      if(status)status.textContent=result.message;
      if(S)S.ai=result.ai;
      toast(result.message);
      return;
    }
    closeModal();
    if (S && S.started) renderHud();
    toast(r.ai.enabled ? '已保存配置，尚未测试连接' : '已保存（AI 未启用）');
  } catch (e) { /* toast 已提示 */ }
}
async function aiClear() {
  const base_url = $('#aiBase').value.trim() || 'https://api.deepseek.com';
  const model = $('#aiModel').value.trim() || 'deepseek-flash';
  try {
    const r = await post('config', { base_url, model, clear_key: true, enabled: false });
    if (S) S.ai = r.ai;
    hudCache = '';
    closeModal();
    if (S && S.started) renderHud();
    toast('密钥已清除');
  } catch (e) { /* toast 已提示 */ }
}
function askReset() {
  openModal(`
    <div class="modal-head">
      <div><div class="modal-kicker">重新创世</div><h3>确定放弃这个世界？</h3></div>
      <button class="x" data-act="closeModal" aria-label="关闭">✕</button>
    </div>
    <p class="q-reason">当前存档会被清空，河湾会重新回到一片没有名字的荒野。这个动作不能撤回。</p>
    <div class="modal-foot">
      <button class="ghost-btn" data-act="closeModal">再想想</button>
      <button class="primary-btn" data-act="doReset">新创一界</button>
    </div>
  `, { kind: 'resetConfirm' });
}
async function doReset() {
  try {
    const res = await post('reset', {});
    closeModal();
    pos = {};
    selectedId = null;
    twistPick = null;
    currentPreview = null;
    currentToken = null;
    pendingFlow = null;
    cardCache = { id: null, html: '' };
    hudCache = '';
    clearNotices();
    noticeInit = false;
    S = null;
    entryOpen = false;
    entryStep = 1;
    entryMode = null;
    applyState(res);
    toast('世界重新归于寂静');
  } catch (e) { /* toast 已提示 */ }
}
/* ------------------------------------------------------------------ 点击事件总控 */
const ACTIONS = {
  chooseMode(el) { entryMode = el.dataset.v; entryStep = 2; renderEntry(); },
  entryBack() { entryStep = 1; renderEntry(); },
  entryStart() { startWorld(); },
  quickStart() { quickStart(); },
  openPrayer(el) { openPrayerCard(el.dataset.id); },
  prayOption(el) { prayOption(el); },
  prayConfirm() { prayConfirm(); },
  receiptPerson(el) { closeModal(); selectPerson(el.dataset.id); },
  oathLedger() { showLedger(); },
  chronicle() { showChronicle(); },
  faithDetail() { faithDetail(); },
  speed(el) {
    post('speed', { value: Number(el.dataset.v) }).then(applyState).catch(() => {});
  },
  prayers() { pauseWorld('已暂停时间，可以慢慢看这些祈愿。'); showPrayers(); },
  roster() { pauseWorld(); showRoster(); },
  civ() { pauseWorld();showCiv(); },
  settings() { showSettings(); },
  closeModal() { closeModal(); },
  closeSubModal() { closeSubModal(); },
  flowCancel() { flowCancel(); },
  confirmDecree() { confirmDecree(); },
  qAnswer(el) { submitAnswer(el.dataset.v); },
  qTextSubmit() { submitTextAnswer(); },
  closeCard() { selectedAnimal=null;selectedId = null; twistPick = null; updateCard(); updateHint(); },
  selectPerson(el) { selectPerson(el.dataset.id); },
  openPerson(el) { selectPerson(el.dataset.id); hideCtx(); },
  openPersonFromModal(el) { closeModal(); selectPerson(el.dataset.id); },
  pickTarget(el) { pickTarget(el.dataset.id); },
  cancelTwistPick() { twistPick = null; pendingTwist = null; updateCard(); updateHint(); },
  actTwist(el) {
    const p = S.people.find(x => x.id === el.dataset.id);
    if (!p) return;
    if (p.isChild) { toast('TA还是个孩子，这份权柄落不下去。'); return; }
    selectPerson(p.id);
    twistPick = { source: p.id };
    pendingTwist = null;
    updateCard();
    updateHint();
    toast('选择情感对象：点地图上的小人，或右侧关系里的人');
  },
  actBless(el) { pendingAbility = { person: el.dataset.id }; openBlessModal(); },
  actResurrect(el) { startIntent({ action: 'resurrect', person: el.dataset.id }); },
  chooseLayer(el) {
    if (!pendingTwist) return;
    const t = pendingTwist;
    pendingTwist = null;
    twistPick = null;
    closeModal();
    updateCard();
    updateHint();
    startIntent({ action: 'twist_love', person: t.person, target: t.target, layer: el.dataset.v });
  },
  chooseAbility(el) {
    if (!pendingAbility) return;
    const person = pendingAbility.person;
    pendingAbility = null;
    closeModal();
    if(['神使','收回神使'].includes(el.dataset.v))return story('empower',{id:person,right:el.dataset.v==='神使'?'神使':''});
    startIntent({ action: 'bless', person, ability: el.dataset.v });
  },
  watch(el) {
    const id = el.dataset.id;
    if (S.era === 'oath') {
      post('watch', { id }).then(res => {
        applyState(res);
        const p = res.people.find(x => x.id === id);
        if (p) toast(p.watched ? '你开始眷顾' + p.name + '了。' : '你不再眷顾' + p.name + '了。');
      }).catch(() => {});
      return;
    }
    if(!S.people.find(p=>p.id===el.dataset.id).watched)return chooseWatch(el.dataset.id);
    post('watch', { id: el.dataset.id }).then(res => {
      applyState(res);
      const p = res.people.find(x => x.id === el.dataset.id);
      if (p && p.watched) toast('你开始注视TA了。也许可以让TA说点什么。');
    }).catch(() => {});
  },
  monologue(el) {
    if (S && S.era === 'oath') { toast('入世中只能看TA公开的举动，听不见心语。'); return; }
    requestMonologue(el.dataset.id);
  },
  async probe(el){
    if(!$('#aiEnabled').checked)return toast('请先勾选启用 AI。');
    el.disabled=true;
    try{await saveConfig(true)}finally{el.disabled=false}
  },
  saveConfig() { saveConfig(); },
  aiClear() { aiClear(); },
  async quitGame() {
    if(!confirm('保存当前世界并关闭本地游戏服务？'))return;
    try {
      await post('quit');
      gameExited=true; S=null;
      document.body.innerHTML='<div class="entry-inner"><h2>世界已保存，游戏已退出</h2><p>可以关闭此页。下次双击程序即可继续。</p></div>';
      window.stop();
    }catch{}
  },
  askReset() { askReset(); },
  doReset() { doReset(); },
  ctxAltar() { const c = ctxInfo; hideCtx(); if (c) startIntent({ action: 'build_altar', tile: [c.x, c.y] }); },
  ctxTerraform() { const c = ctxInfo; hideCtx(); if (c) openShapeModal([c.x, c.y]); },
  ctxDisaster() { hideCtx(); openDisasterModal(); },
  ctxRain() { hideCtx(); startIntent({ action: 'rain' }); },
  ctxHarvest() { hideCtx(); startIntent({ action: 'harvest' }); },
  chooseShape(el) {
    const tile = pendingShape;
    pendingShape = null;
    closeModal();
    if (tile) startIntent({ action: 'terraform', shape: el.dataset.v, tile });
  },
  chooseDisaster(el) {
    pendingDisaster = null;
    closeModal();
    startIntent({ action: 'disaster', disaster: el.dataset.v });
  },
  closeCtx() { hideCtx(); },
};
function pickTarget(id) {
  if (!twistPick || !S) return;
  const source = twistPick.source;
  if (id === source) { toast('不能选同一个人。'); return; }
  const p = S.people.find(x => x.id === id);
  if (!p || !p.alive) { toast('请选一个活着的人。'); return; }
  pendingTwist = { person: source, target: id };
  openLayerModal();
}
document.addEventListener('click', e => {
  if (e.target.classList && e.target.classList.contains('overlay')) {
    closeModalSafe();
    return;
  }
  if (e.target.id === 'map') {
    onCanvasClick(e);
    return;
  }
  const el = e.target.closest ? e.target.closest('[data-act]') : null;
  if (!el) {
    if (!(e.target.closest && (e.target.closest('#ctxmenu') || e.target.closest('#card')))) hideCtx();
    return;
  }
  const fn = ACTIONS[el.dataset.act];
  if(el.closest('#ctxmenu'))hideCtx();
  if (fn) {
    e.preventDefault();
    fn(el);
  }
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (!$('#ctxmenu').hidden) { hideCtx(); return; }
    if (modalKind) { closeModalSafe(); return; }
    if (twistPick) { twistPick = null; pendingTwist = null; updateCard(); updateHint(); return; }
    if (selectedId) { selectedId = null; updateCard(); updateHint(); return; }
  }
});
/* ------------------------------------------------------------------ 画布：像素世界 */
const cv = $('#map');
const ctx = cv.getContext('2d');
ctx.imageSmoothingEnabled = false;
function startCanvas() {
  if (rafStarted) return;
  rafStarted = true;
  lastFrameT = performance.now();
  requestAnimationFrame(frame);
}
function frame(now) {
  if(gameExited)return;
  requestAnimationFrame(frame);
  if (!S || !S.started || $('#game').hidden) { lastFrameT = now; return; }
  const dt = Math.min(0.1, (now - lastFrameT) / 1000);
  lastFrameT = now;
  for (const id in pos) {
    const q = pos[id];
    const k = Math.min(1, dt * 9);
    q.x += (q.tx - q.x) * k;
    q.y += (q.ty - q.y) * k;
  }
  drawWorld(now);
}
function hash2(x, y) {
  let n = (Math.imul(x, 374761393) + Math.imul(y, 668265263)) ^ (x << 5);
  n = Math.imul(n ^ (n >>> 13), 1274126177) >>> 0;
  return (n % 1000) / 1000;
}
function baseGrass(g, ox, oy, h) {
  g.fillStyle = h < 0.33 ? C.grass : (h < 0.66 ? C.grass2 : C.grass);
  g.fillRect(ox, oy, T, T);
}
function drawTile(g, x, y, type, now) {
  const ox = x * T, oy = y * T, h = hash2(x, y);
  if(type===-1){g.fillStyle='#09131c';g.fillRect(ox,oy,T,T);return}
  if(type===11 || type===12 || type===13){
    const ice=type===11,sand=type===12;
    const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(ox+x,oy+y,w,h)};
    rect(0,0,T,T,ice?'#afcedd':sand?'#d2a565':'#75ae70');
    const x=3+Math.floor(h*10),y=6+Math.floor(h*1000)%14;
    if(ice){
      rect(x,y,12,3,'#d6ebf2');rect(x+9,y-3,7,3,'#d6ebf2');
      if(h<.25){rect(4,24,7,2,'#89b4c9');rect(10,22,9,2,'#89b4c9')}
    }else if(sand){
      rect(x,y,12,2,'#e9c383');rect(x+7,y+2,9,2,'#c39453');rect(x+8,y+9,3,2,'#b68b52')
    }else{
      rect(x,y,3,8,'#437654');rect(x-3,y+2,3,4,'#c5d788');rect(x+4,y,3,5,'#b1da80')
    }
  }else if (type === 0) {
    baseGrass(g, ox, oy, h);
    if(S.legacy?.season==='冬'||S.legacy?.season==='秋'){
      g.fillStyle=S.legacy.season==='冬'?'#dceafa66':'#d597332e';g.fillRect(ox,oy,T,T)
    }
    g.fillStyle = C.grass3;
    if (h > 0.15) g.fillRect(ox + 4 + ((h * 21) | 0) % 18, oy + 6 + ((h * 53) | 0) % 20, 4, 4);
    if (h < 0.12) { g.fillStyle = '#d9b97c'; g.fillRect(ox + 18, oy + 20, 4, 4); }
    else if (h > 0.9) { g.fillStyle = '#b58bd0'; g.fillRect(ox + 10, oy + 10, 4, 4); }
  } else if (type === 1 || type===10) {
    g.fillStyle = C.water; g.fillRect(ox, oy, T, T);
    const ph = now / 620 + x * 0.7 + y * 0.45;
    const wx = ((Math.sin(ph) + 1) * 5) | 0;
    g.fillStyle = C.water2;
    g.fillRect(ox + 4 + wx % 8, oy + 8, 10, 4);
    g.fillRect(ox + 16 - wx % 6, oy + 21, 8, 4);
    if (((x + y + ((now / 900) | 0)) % 5) === 0) { g.fillStyle = C.water3; g.fillRect(ox + 10, oy + 14, 8, 4); }
  } else if (type === 2) {
    g.fillStyle = h < 0.5 ? C.sand : C.sand2; g.fillRect(ox, oy, T, T);
    g.fillStyle = C.sandDark;
    g.fillRect(ox + 6 + ((h * 31) | 0) % 14, oy + 8 + ((h * 71) | 0) % 16, 4, 4);
    g.fillRect(ox + 20 - ((h * 17) | 0) % 10, oy + 22, 4, 4);
  } else if (type === 3) {
    baseGrass(g, ox, oy, h);
    g.fillStyle='#28463380';g.fillRect(ox+3,oy+22,27,7);
    if(h<.37){
      g.fillStyle=C.trunk;g.fillRect(ox+13,oy+18,6,11);
      for(let i=0;i<3;i++){
        let u=ox+3+i*3,v=oy+19-8*i;
        g.fillStyle='#1b4337';g.fillRect(u,v,26-i*6,6);
        g.fillStyle='#347655';g.fillRect(u+3,v-5,20-i*6,8);
        g.fillStyle='#76a855';g.fillRect(u+5,v-5,5,4)
      }
      return
    }
    g.fillStyle = C.trunk; g.fillRect(ox + 12, oy + 18, 8, 10);
    g.fillStyle = C.tree;
    g.fillRect(ox + 8, oy, 16, 4); g.fillRect(ox + 4, oy + 4, 24, 4);
    g.fillRect(ox, oy + 8, 32, 8); g.fillRect(ox + 4, oy + 16, 24, 4);
    g.fillStyle = C.tree2;
    g.fillRect(ox + 8, oy + 4, 8, 4); g.fillRect(ox + 16, oy + 8, 8, 4); g.fillRect(ox + 4, oy + 12, 8, 4);
    g.fillStyle = C.treeHi;
    g.fillRect(ox + 8, oy + 8, 4, 4); g.fillRect(ox + 20, oy + 12, 4, 4);
  } else if (type === 4) {
    g.fillStyle = C.camp; g.fillRect(ox, oy, T, T);
    g.fillStyle = C.camp2;
    g.fillRect(ox + 4 + ((h * 13) | 0) % 8, oy + 6 + ((h * 37) | 0) % 8, 4, 4);
    g.fillStyle = C.camp3;
    g.fillRect(ox + 20 - ((h * 11) | 0) % 6, oy + 22, 6, 4);
    if (x === CAMP[0] && y === CAMP[1]) {
      const f = ((now / 130) | 0) % 3;
      g.fillStyle = 'rgba(8,6,4,.35)'; g.fillRect(ox + 14, oy + 18, 10, 10);
      g.fillStyle = '#6b4a2e'; g.fillRect(ox + 7, oy + 23, 18, 4);
      g.fillStyle = '#8a5d38'; g.fillRect(ox + 10, oy + 19, 12, 4);
      g.fillStyle = '#f08a3c'; g.fillRect(ox + 12, oy + 13 - (f === 0 ? 2 : 0), 8, 9);
      g.fillStyle = '#ffcf6b'; g.fillRect(ox + 14, oy + 12 + (f === 1 ? 2 : 0), 4, 8);
      g.fillStyle = '#fff3c9'; g.fillRect(ox + 14, oy + 18, 4, 4);
    }
  } else if (type === 5) {
    g.fillStyle = C.field; g.fillRect(ox, oy, T, T);
    g.fillStyle = C.field2;
    for (let i = 0; i < 4; i++) g.fillRect(ox + 4, oy + 5 + i * 7, 24, 3);
    const field=S.legacy?.fields?.find(f=>f.x===x&&f.y===y);
    if(field&&!field.sown)return;
    g.fillStyle = S.legacy?.season==='春'?'#89ba53':C.crop;
    for (let i = 0; i < 3; i++) if (hash2(x * 3 + i, y) > 0.35) g.fillRect(ox + 6 + i * 8, oy + 4 + i * 3 + (i % 2), 3, 3);
  } else if (type === 6) {
    baseGrass(g, ox, oy, h);
    g.fillStyle = C.hutWall; g.fillRect(ox + 4, oy + 14, 24, 14);
    g.fillStyle = C.trunk; g.fillRect(ox + 12, oy + 20, 8, 8);
    g.fillStyle = C.hutRoof;
    g.fillRect(ox + 12, oy, 8, 4); g.fillRect(ox + 8, oy + 4, 16, 4);
    g.fillRect(ox + 4, oy + 8, 24, 4); g.fillRect(ox, oy + 12, 32, 4);
    g.fillStyle = C.hutRoof2;
    g.fillRect(ox + 8, oy + 4, 8, 2); g.fillRect(ox + 16, oy + 10, 10, 2);
    g.fillStyle = C.window; g.fillRect(ox + 18, oy + 18, 6, 6);
    g.fillStyle='#5b372b';g.fillRect(ox+4,oy+15,25,2);g.fillRect(ox+6,oy+17,2,11);g.fillRect(ox+21,oy+18,1,7);g.fillRect(ox+23,oy+2,4,8);
    g.fillStyle='#de8150';g.fillRect(ox+5,oy+9,15,2);g.fillRect(ox+10,oy+5,12,2);
  } else if (type === 7) {
    baseGrass(g, ox, oy, h);
    g.fillStyle = C.stoneDark; g.fillRect(ox + 4, oy + 24, 24, 6);
    g.fillStyle = C.stone; g.fillRect(ox + 6, oy + 20, 20, 6);
    g.fillStyle = C.stoneLight; g.fillRect(ox + 12, oy + 11, 8, 11);
    g.fillStyle = C.stone; g.fillRect(ox + 8, oy + 8, 16, 4);
    const f = ((now / 170) | 0) % 2;
    g.fillStyle = '#f3c56b'; g.fillRect(ox + 14, oy + 1 + (f ? 2 : 0), 4, 7);
    g.fillStyle = '#fff0c2'; g.fillRect(ox + 14, oy + 4 + (f ? 2 : 0), 4, 3);
    g.fillStyle = C.gold; g.fillRect(ox + 13, oy + 19, 6, 4);
  } else if (type === 8) {
    baseGrass(g, ox, oy, h);
    g.fillStyle = 'rgba(0,0,0,.3)'; g.fillRect(ox + 8, oy + 26, 18, 4);
    g.fillStyle = '#8d99a6'; g.fillRect(ox + 10, oy + 10, 12, 16); g.fillRect(ox + 12, oy + 6, 8, 4);
    g.fillStyle = '#5f6b78'; g.fillRect(ox + 15, oy + 12, 3, 11); g.fillRect(ox + 12, oy + 15, 9, 3);
  } else if (type === 9) {
    g.fillStyle = '#3a4756'; g.fillRect(ox, oy, T, T);
    g.fillStyle = '#4c5b6d'; g.fillRect(ox + 12, oy + 2, 8, 4); g.fillRect(ox + 8, oy + 6, 16, 6);
    g.fillRect(ox + 4, oy + 12, 24, 8); g.fillRect(ox, oy + 20, 32, 12);
    g.fillStyle = '#68788c'; g.fillRect(ox + 14, oy + 6, 4, 4); g.fillRect(ox + 10, oy + 12, 6, 4); g.fillRect(ox + 20, oy + 16, 6, 4);
    g.fillStyle = '#a8b6c8'; g.fillRect(ox + 14, oy + 2, 4, 4); g.fillRect(ox + 8, oy + 10, 4, 4);
    g.fillStyle = '#2c3644'; g.fillRect(ox + 12, oy + 22, 8, 10);
  }
}
function drawGlow(g, now) {
  // 营火与祭坛的暖光
  const gx = CAMP[0] * T + 16, gy = CAMP[1] * T + 16;
  const r = 58 + 4 * Math.sin(now / 350);
  const gr = g.createRadialGradient(gx, gy, 2, gx, gy, r);
  gr.addColorStop(0, 'rgba(255,170,76,.22)');
  gr.addColorStop(1, 'rgba(255,170,76,0)');
  g.fillStyle = gr; g.fillRect(gx - r, gy - r, r * 2, r * 2);
  for (const a of S.altars || []) {
    const ax = a.x * T + 16, ay = a.y * T + 12;
    const gr2 = g.createRadialGradient(ax, ay, 2, ax, ay, 42);
    gr2.addColorStop(0, 'rgba(232,200,138,.22)');
    gr2.addColorStop(1, 'rgba(232,200,138,0)');
    g.fillStyle = gr2; g.fillRect(ax - 42, ay - 42, 84, 84);
  }
}
function drawInventions(g, now) {
  const inv = (S.steam && S.steam.inventions) || [];
  for (const it of inv) {
    const tx = it.tile[0] * T, ty = it.tile[1] * T;
    if (it.key === '水车') {
      const cx = tx + 16, cy = ty + 14, r = 11;
      g.save(); g.translate(cx, cy);
      g.fillStyle = '#3a2b20'; g.fillRect(-2, -2, 4, 18);
      g.strokeStyle = '#8a6a44'; g.lineWidth = 3; g.beginPath(); g.arc(0, 0, r, 0, Math.PI * 2); g.stroke();
      g.rotate(now / 900);
      g.strokeStyle = '#d9b06c'; g.lineWidth = 2;
      for (let i = 0; i < 4; i++) { g.rotate(Math.PI / 4); g.beginPath(); g.moveTo(-r, 0); g.lineTo(r, 0); g.stroke(); }
      g.restore();
      g.fillStyle = 'rgba(220,235,245,.5)';
      const st = ((now / 500) % 1);
      g.fillRect(cx - 6, cy - 20 - st * 12, 4, 4);
      g.fillRect(cx + 4, cy - 24 - ((st + 0.5) % 1) * 12, 4, 4);
    } else if (it.key === '灯') {
      const cx = tx + 16, cy = ty + 16;
      g.fillStyle = '#3a2b20'; g.fillRect(cx - 2, cy - 4, 4, 16);
      g.fillStyle = '#d9b06c'; g.fillRect(cx - 5, cy - 12, 10, 8);
      g.fillStyle = '#fff0c2'; g.fillRect(cx - 2, cy - 10, 4, 4);
      const r = 30 + 4 * Math.sin(now / 400);
      const gr = g.createRadialGradient(cx, cy - 8, 2, cx, cy - 8, r);
      gr.addColorStop(0, 'rgba(255,220,150,.35)'); gr.addColorStop(1, 'rgba(255,220,150,0)');
      g.fillStyle = gr; g.fillRect(cx - r, cy - 8 - r, r * 2, r * 2);
    } else if (it.key === '织机') {
      const cx = tx + 2, cy = ty + 6;
      g.fillStyle = '#4a3b30'; g.fillRect(cx, cy + 14, 28, 4);
      g.fillStyle = '#6d5946'; g.fillRect(cx + 2, cy + 2, 4, 16); g.fillRect(cx + 22, cy + 2, 4, 16);
      g.fillStyle = '#8a755c'; g.fillRect(cx + 4, cy + 5, 20, 6);
      const sh = (Math.sin(now / 300) + 1) / 2;
      g.fillStyle = '#e8c88a'; g.fillRect(cx + 6 + sh * 14, cy + 6, 4, 4);
    }
  }
}
function drawWeather(g, now) {
  const w = S.weather || {};
  if (S.day < (w.drought_until || 0)) {
    g.fillStyle = 'rgba(214,150,60,.10)'; g.fillRect(0,0,MW*T,MH*T);
    for (let y = 0; y < MH; y++) {
      for (let x = 0; x < MW; x++) {
        if (S.map.tiles[y][x] === 5) {
          g.fillStyle = 'rgba(90,70,40,.55)';
          g.fillRect(x * T + 4, y * T + 8, 24, 3);
          g.fillRect(x * T + 10, y * T + 18, 16, 3);
        }
      }
    }
  }
  if (S.day < (w.flood_until || 0)) {
    for (let y = 0; y < MH; y++) {
      for (let x = 0; x < MW; x++) {
        const t = S.map.tiles[y][x];
        if ([1, 3, 6, 7, 8, 9].includes(t)) continue;
        let near = false;
        for (let dy = -2; dy <= 2 && !near; dy++) {
          for (let dx = -2; dx <= 2; dx++) {
            const nx = x + dx, ny = y + dy;
            if (nx >= 0 && nx < MW && ny >= 0 && ny < MH && S.map.tiles[ny][nx] === 1) { near = true; break; }
          }
        }
        if (near) {
          g.fillStyle = 'rgba(40,110,180,.42)'; g.fillRect(x * T, y * T, T, T);
          const off = ((Math.sin(now / 500 + x + y) + 1) * 7) | 0;
          g.fillStyle = 'rgba(150,200,240,.4)';
          g.fillRect(x * T + off % 20, y * T + 12, 10, 3);
        }
      }
    }
  }
  if (S.day < (w.plague_until || 0)) {
    g.fillStyle = 'rgba(130,170,110,.06)'; g.fillRect(0,0,MW*T,MH*T);
    for (let i = 0; i < 18; i++) {
      const x = (i * 173 + Math.sin(now / 3000 + i) * 40) % CW;
      const y = (i * 97 + ((now / 40) % CH)) % CH;
      g.fillStyle = 'rgba(170,200,150,.10)'; g.fillRect(x, y, 6, 6);
    }
  }
}
function personPos(id) {
  const p = S.people.find(x => x.id === id);
  if (!p) return null;
  const q = pos[id] || { x: p.x, y: p.y };
  return { x: q.x * T + T / 2, y: q.y * T + T / 2 };
}
function drawHeart(g, x, y, r, color, scale = 1) {
  g.save(); g.translate(x, y); g.scale(scale, scale);
  g.fillStyle = color; g.beginPath();
  g.moveTo(0, r * 0.85);
  g.bezierCurveTo(-r * 1.5, -r * 0.15, -r * 0.65, -r * 1.25, 0, -r * 0.35);
  g.bezierCurveTo(r * 0.65, -r * 1.25, r * 1.5, -r * 0.15, 0, r * 0.85);
  g.fill(); g.restore();
}
function drawStar(g, x, y, r, color) {
  g.save(); g.translate(x, y); g.fillStyle = color; g.beginPath();
  for (let i = 0; i < 10; i++) {
    const rr = i % 2 ? r * 0.45 : r;
    const a = -Math.PI / 2 + i * Math.PI / 5;
    g.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
  }
  g.closePath(); g.fill(); g.restore();
}
const battleStart=new Map();
function drawBattle(g,now){
  const active=(S.fx||[]).filter(f=>['箭','矛','挡护','击杀','扑击'].includes(f.kind)&&f.tile);
  for(const id of battleStart.keys())if(!active.some(f=>f.id===id))battleStart.delete(id);
  for(const f of active){
    if(!battleStart.has(f.id))battleStart.set(f.id,now);
    const elapsed=now-battleStart.get(f.id),shot=f.tile.length===4;
    const t=elapsed/(shot?320:680);
    if(t>1)continue;
    const [x,y,tx,ty]=f.tile;
    g.save();g.translate((x+.5)*T,(y+.4)*T);
    if(shot){
      const dx=(tx-x)*T,dy=(ty-y)*T,h=f.kind==='矛'?25:11;
      g.translate(t*dx,t*dy-4*h*t*(1-t));g.rotate(Math.atan2(dy-4*h*(1-2*t),dx));
      g.fillStyle='#f3c377';g.fillRect(f.kind==='矛'?-26:-17,-1,f.kind==='矛'?26:17,3);
      g.fillStyle='#fff1c4';g.beginPath();g.moveTo(5,0);g.lineTo(-3,-4);g.lineTo(-3,4);g.fill()
    }else{
      g.globalAlpha=1-t;g.strokeStyle=f.kind==='挡护'?'#85ffde':'#ffbc69';g.lineWidth=3;
      g.beginPath();g.arc(0,0,6+t*24,0,Math.PI*2);g.stroke();
      for(let i=0;i<8;i++){g.rotate(Math.PI/4);g.fillStyle=g.strokeStyle;g.fillRect(10+t*32,-2,7,4)}
      g.fillStyle='#fff2cb';g.font='bold 15px sans-serif';g.textAlign='center';g.fillText(f.kind,0,-22-t*20)
    }
    g.restore()
  }
}
function drawFx(g, now) {
  for (const f of S.fx || []) {
    if (f.kind === 'twist' && f.a && f.b) {
      const a = personPos(f.a), b = personPos(f.b);
      if (!a || !b) continue;
      const pulse = 0.5 + 0.28 * Math.sin(now / 300);
      g.save();
      g.strokeStyle = `rgba(224,138,157,${pulse})`; g.lineWidth = 3;
      g.setLineDash([8, 6]); g.lineDashOffset = -now / 60;
      g.beginPath(); g.moveTo(a.x, a.y - 10); g.lineTo(b.x, b.y - 10); g.stroke();
      g.restore();
      drawHeart(g, (a.x + b.x) / 2, (a.y + b.y) / 2 - 20, 9, '#f19bb0', 1 + 0.08 * Math.sin(now / 250));
    } else if (f.kind === 'pray' && f.a) {
      const p = personPos(f.a); if (!p) continue;
      const pulse = 0.5 + 0.4 * Math.sin(now / 280);
      g.save(); g.strokeStyle = `rgba(232,200,138,${pulse})`; g.lineWidth = 2;
      g.beginPath(); g.arc(p.x, p.y - 6, 24 + 3 * Math.sin(now / 280), 0, Math.PI * 2); g.stroke(); g.restore();
    } else if (f.kind === 'hearts' && f.a && f.b) {
      const a = personPos(f.a), b = personPos(f.b); if (!a || !b) continue;
      for (let i = 0; i < 3; i++) {
        const ph = ((now / 900 + i * 0.33) % 1);
        drawHeart(g, (a.x + b.x) / 2 + Math.sin(ph * 6 + i) * 10, (a.y + b.y) / 2 - 24 - ph * 26, 5, `rgba(241,155,176,${1 - ph})`, 1);
      }
    } else if (['bless', 'resurrect', 'dream'].includes(f.kind) && f.a) {
      const p = personPos(f.a); if (!p) continue;
      for (let i = 0; i < 6; i++) {
        const ang = (i / 6) * Math.PI * 2 + now / 900;
        const rr = 20 + 4 * Math.sin(now / 280 + i);
        g.fillStyle = f.kind === 'dream' ? 'rgba(160,190,240,.8)' : 'rgba(244,220,174,.85)';
        g.fillRect(p.x + Math.cos(ang) * rr - 2, p.y - 8 + Math.sin(ang) * rr - 2, 4, 4);
      }
    } else if (f.kind === 'harvest' && f.tile) {
      for (let i = 0; i < 8; i++) {
        const ph = ((now / 1100 + i * 0.13) % 1);
        const x = (f.tile[0] + (i % 4) - 1.5) * T + 16 + Math.sin(i * 3) * 10;
        const y = (f.tile[1] + ((i / 4) | 0) - 0.5) * T - ph * 18;
        g.fillStyle = `rgba(244,210,130,${0.85 - ph * 0.7})`;
        g.fillRect(x, y, 4, 4);
      }
    } else if (f.kind === 'altar' && f.tile) {
      const x = f.tile[0] * T + 16, y = f.tile[1] * T + 16;
      const pulse = 0.4 + 0.35 * Math.sin(now / 300);
      g.save(); g.strokeStyle = `rgba(232,200,138,${pulse})`; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, 20 + 4 * Math.sin(now / 300), 0, Math.PI * 2); g.stroke(); g.restore();
    } else if (f.kind === 'death' && f.tile) {
      const x = f.tile[0] * T + 16, y = f.tile[1] * T + 16;
      g.strokeStyle = 'rgba(200,200,200,.35)'; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, 14, 0, Math.PI * 2); g.stroke();
    }
  }
}
function drawPreview(g, now) {
  const hl = currentPreview && currentPreview.highlight;
  if (!hl) return;
  const pulse = 0.5 + 0.4 * Math.sin(now / 260);
  if (hl.person) {
    const p = personPos(hl.person);
    if (p) {
      g.save(); g.strokeStyle = `rgba(232,200,138,${pulse})`; g.lineWidth = 3;
      g.beginPath(); g.arc(p.x, p.y - 6, 22, 0, Math.PI * 2); g.stroke(); g.restore();
    }
  }
  if (hl.target) {
    const b = personPos(hl.target);
    if (b) {
      g.save(); g.strokeStyle = `rgba(224,138,157,${pulse})`; g.lineWidth = 3;
      g.beginPath(); g.arc(b.x, b.y - 6, 22, 0, Math.PI * 2); g.stroke(); g.restore();
      const a = hl.person && personPos(hl.person);
      if (a) {
        g.save(); g.strokeStyle = 'rgba(224,138,157,.85)'; g.lineWidth = 4;
        g.beginPath(); g.moveTo(a.x, a.y - 10); g.lineTo(b.x, b.y - 10); g.stroke(); g.restore();
        drawHeart(g, (a.x + b.x) / 2, (a.y + b.y) / 2 - 18, 8, '#f19bb0', 1 + 0.06 * Math.sin(now / 250));
      }
    }
  }
  if (hl.tile) {
    const area = hl.area || 1;
    const tx = hl.tile[0] * T + 16, ty = hl.tile[1] * T + 16;
    const half = area * T / 2;
    g.save(); g.strokeStyle = `rgba(232,200,138,${pulse})`; g.lineWidth = 3;
    if (area > 1) {
      g.fillStyle = `rgba(232,200,138,${0.08 + 0.05 * Math.sin(now / 260)})`;
      g.fillRect(tx - half + 2, ty - half + 2, half * 2 - 4, half * 2 - 4);
    }
    g.strokeRect(tx - half + 2, ty - half + 2, half * 2 - 4, half * 2 - 4);
    g.restore();
  }
}
function aliveBelow(p){
  return S.people.some(q=>q.alive&&q.id!==p.id&&Math.abs(q.x-p.x)<.82&&q.y>p.y&&q.y-p.y<1.9);
}
function drawPerson(g, p, now) {
  const q = pos[p.id] || { x: p.x, y: p.y };
  const cx = q.x * T + T / 2;
  const feetY = q.y * T + T * 0.86;
  const flying=p.pathElement==='风'&&elements(p.id).some(t=>t.includes('三阶'))&&p.alive;
  if(p.shield>S.day){g.save();g.strokeStyle='#ffe398';g.fillStyle='#ffcb482f';g.lineWidth=2;g.beginPath();g.arc(cx,feetY-11,20,0,Math.PI*2);g.fill();g.stroke();g.restore()}
  const child = p.isChild;
  const sc = child ? 0.74 : 1;
  const isSel = selectedId === p.id || S.visit?.id===p.id;
  const isHover = hoverId === p.id;
  const isPick = twistPick && twistPick.source !== p.id;
  g.save();
  g.translate(cx, feetY);
  g.scale(sc, sc);
  g.fillStyle = 'rgba(0,0,0,.38)';
  g.beginPath(); g.ellipse(0, 2, 12, 5, 0, 0, Math.PI * 2); g.fill();
  if(flying)g.translate(0,-13+Math.sin(now/240)*3);
  if (isSel || isHover || isPick) {
    g.strokeStyle = isPick ? 'rgba(224,138,157,.9)' : isSel ? 'rgba(232,200,138,.95)' : 'rgba(255,255,255,.45)';
    g.lineWidth = 2;
    g.beginPath(); g.ellipse(0, 2, 16, 8, 0, 0, Math.PI * 2); g.stroke();
  }
  const female = p.sex === 'f';
  const robe = S.visit?.id===p.id?'#2d756a':female ? '#a55d76' : '#4d719b';
  const robeHi = S.visit?.id===p.id?'#75bd98':female ? '#c47f97' : '#6d93bf';
  const hair = female ? '#3a2a25' : '#2a2420';
  g.fillStyle = '#2b2a30'; g.fillRect(-6, -8, 4, 8); g.fillRect(2, -8, 4, 8);
  g.fillStyle = robe; g.fillRect(-8, -22, 16, 15);
  g.fillStyle = robeHi; g.fillRect(-8, -22, 4, 15); g.fillRect(4, -22, 4, 4);
  g.fillStyle = robeHi; g.fillRect(-10, -20, 3, 9); g.fillRect(7, -20, 3, 9);
  g.fillStyle = C.skin; g.fillRect(-6, -34, 12, 12);
  g.fillStyle = C.skin2; g.fillRect(-6, -24, 12, 2);
  g.fillStyle = hair; g.fillRect(-7, -37, 14, 6); g.fillRect(-8, -34, 3, 9); g.fillRect(5, -34, 3, 9);
  if (female) { g.fillRect(-9, -30, 3, 7); g.fillRect(6, -30, 3, 7); }
  g.fillStyle = '#2a211d'; g.fillRect(-3, -29, 2, 2); g.fillRect(2, -29, 2, 2);
  g.fillStyle='#58382a';g.fillRect(-8,-14,16,2);g.fillStyle='#ffd189';g.fillRect(-2,-14,4,2);
  if(p.duty?.startsWith('护送')){
    g.fillStyle='#8fded5';g.fillRect(7,-20,10,11);g.fillRect(9,-9,6,3);
    g.fillStyle='#345c61';g.fillRect(11,-19,2,10);g.fillRect(8,-16,8,2);
  }else if(p.duty?.startsWith('投矛手')){
    g.fillStyle='#ad7947';g.fillRect(11,-37,3,36);g.fillStyle='#ffe8b1';g.fillRect(10,-40,5,7);g.fillRect(12,-44,1,5)
  }else if(p.duty?.startsWith('弓箭手')){
    g.strokeStyle='#f6c476';g.lineWidth=2;g.beginPath();g.arc(6,-17,14,-1.3,1.3);g.closePath();g.stroke()
  }else if(!p.duty&&['矿工','伐木工','木匠','工匠'].includes(p.job)){
    g.fillStyle='#704126';g.fillRect(11,-25,2,20);
    g.fillStyle='#bdd0d5';g.fillRect(7,-26,p.job==='矿工'?12:7,4);
    if(p.job==='矿工'){g.fillStyle='#7d7881';g.fillRect(-8,-37,16,6);g.fillStyle='#ffc965';g.fillRect(-2,-37,4,5)}
  }else if(['神学家','史学家','抄书人'].includes(p.job)){
    g.fillStyle=p.job==='神学家'?'#7f3032':'#315157';g.fillRect(-8,-38,16,6);g.fillRect(-5,-41,10,4);
    g.fillStyle='#e9b350';g.fillRect(-8,-34,16,2);g.fillRect(-2,-22,4,6)
  }
  if (p.abilities && p.abilities.length) { g.fillStyle = C.gold; g.fillRect(-2, -44, 4, 4); }
  g.restore();
  const topY = feetY - (child ? 27 : 40);
  if (p.prayer) {
    const pulse = 1 + 0.08 * Math.sin(now / 220);
    g.save(); g.translate(cx, topY - 8); g.scale(pulse, pulse);
    g.fillStyle = 'rgba(232,200,138,.95)';
    g.beginPath(); g.arc(0, 0, 10, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#241808'; g.font = 'bold 12px "Microsoft YaHei",sans-serif';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('祷', 0, 1);
    g.restore();
  } else if (p.sick) {
    g.save(); g.translate(cx, topY - 8);
    g.fillStyle = 'rgba(176,208,156,.95)';
    g.beginPath(); g.arc(0, 0, 10, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#1d2a18'; g.font = 'bold 12px "Microsoft YaHei",sans-serif';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('病', 0, 1);
    g.restore();
  } else if (p.twists && p.twists.length) {
    const aware = p.twists[p.twists.length - 1].layer === '情感';
    drawHeart(g, cx, topY - 8, 7, aware ? '#f19bb0' : '#d67f95', 1 + 0.05 * Math.sin(now / 300));
  }
  if(S.visit && !isHover && aliveBelow(p))return;
  g.font = '13px "Microsoft YaHei UI","Microsoft YaHei",sans-serif';
  if(!p.watched && p.id!==selectedId && p.id!==hoverId)return;
  g.textAlign = 'center'; g.textBaseline = 'top';
  const nameW = g.measureText(p.name).width;
  if (p.watched) drawStar(g, cx - nameW / 2 - 10, feetY + 15, 4.5, C.gold);
  g.lineWidth = 3; g.strokeStyle = 'rgba(4,7,11,.88)';
  g.strokeText(p.name, cx, feetY + 8);
  g.fillStyle = p.watched ? '#f3d9a4' : (isSel ? '#ffffff' : '#e8e3d6');
  g.fillText(p.name, cx, feetY + 8);
}
function drawRain(g, now) {
  g.save();
  g.strokeStyle = 'rgba(160,195,235,.32)'; g.lineWidth = 1.6;
  const tick = (now / 16) | 0;
  for (let i = 0; i < 110; i++) {
    const x = (i * 97 + tick * 13) % CW;
    const y = (i * 53 + tick * 47) % CH;
    g.beginPath(); g.moveTo(x, y); g.lineTo(x - 4, y + 13); g.stroke();
  }
  g.restore();
}
function drawWorld(now) {
  const g = ctx;
  g.fillStyle = '#0b131c';
  g.fillRect(0, 0, CW, CH);
  follow();
  const scale=Math.round(cam.z*100)+'%';if($('#scale').textContent!==scale)$('#scale').textContent=scale;
  g.save();g.scale(cam.z,cam.z);g.translate(-cam.x,-cam.y);
  const tiles = S.map.tiles;
  if(cam.z<=Math.max(.3,40/MW)+.001){
    atlas(g,tiles);drawWeather(g,now);g.restore();finishLight(g,now);return;
  }
  g.fillStyle=C.grass;g.fillRect(cam.x,cam.y,CW/cam.z,CH/cam.z);
  for (let y = Math.floor(cam.y/T); y < Math.min(MH,(cam.y+CH/cam.z)/T); y++) {
    for (let x = Math.floor(cam.x/T); x < Math.min(MW,(cam.x+CW/cam.z)/T); x++) drawTile(g, x, y, tiles[y][x], now);
  }
  for(const m of S.land?.marks||[]){
    if(m.policy!=='守护')continue;
    for(const [x,y] of m.cells)if(tiles[y][x]===3){
      g.fillStyle='#ffda70';g.fillRect(x*T+11,y*T+24,11,3);
      g.fillRect(x*T+18,y*T+25,3,5);
    }
  }
  drawVillage(g);
  drawGlow(g, now);
  drawInventions(g, now);
  drawWeather(g, now);
  if(!S.visit)drawFx(g, now);
  drawPreview(g, now);
  const alive = S.people.filter(p => p.alive);
  alive.sort((a, b) => {
    const pa = pos[a.id] || a, pb = pos[b.id] || b;
    return pa.y - pb.y;
  });
  for (const p of alive) {
    if(S.visit && dist(p,selfPerson())>9) continue;
    drawPerson(g,S.visit?{...p,watched:false,prayer:null,twists:[]}:p,now);
  }
  drawBattle(g,now);
  g.restore();
  drawSpeech(g,alive);
  finishLight(g,now);
}
function finishLight(g,now){
  if (S.weather && S.day < S.weather.rain_until) drawRain(g, now);
  if(S.visit){
    const p=selfPerson(),unit=T*cam.z;
    const x=((p.x+.5)*T-cam.x)*cam.z,y=((p.y+.5)*T-cam.y)*cam.z;
    const mist=g.createRadialGradient(x,y,unit*3.7,x,y,unit*7.25);
    mist.addColorStop(0,'rgba(9,19,28,0)');
    mist.addColorStop(.48,'rgba(9,19,28,.17)');
    mist.addColorStop(.82,'rgba(9,19,28,.82)');
    mist.addColorStop(1,'#09131c');
    if(S.visit.kind==='host'){
      // Feather the shadows on the visible side of walls.
      const mask=document.createElement('canvas');
      mask.width=mask.height=17;
      const m=mask.getContext('2d');
      m.fillStyle='#09131c';
      for(let i=-8;i<=8;i++)for(let j=-8;j<=8;j++){
        if(S.map.tiles[Math.round(p.y)+j]?.[Math.round(p.x)+i]===-1)m.fillRect(i+8,j+8,1,1)
      }
      g.save();g.imageSmoothingEnabled=true;
      g.drawImage(mask,x-8.5*unit,y-8.5*unit,17*unit,17*unit);g.restore()
    }
    g.fillStyle=mist;g.fillRect(0,0,CW,CH);
  }
  // 轻微的夜色暗角
  const vg = g.createRadialGradient(CW / 2, CH / 2, CH * 0.42, CW / 2, CH / 2, CW * 0.72);
  vg.addColorStop(0, 'rgba(0,0,0,0)');
  vg.addColorStop(1, 'rgba(0,0,0,.34)');
  g.fillStyle = vg; g.fillRect(0, 0, CW, CH);
}
/* ------------------------------------------------------------------ 画布交互 */
function canvasPoint(e) {
  const r = cv.getBoundingClientRect();
  return {
    x: cam.x+((e.clientX - r.left) / r.width) * CW/cam.z,
    y: cam.y+((e.clientY - r.top) / r.height) * CH/cam.z,
  };
}
function personAt(lx, ly) {
  if (!S) return null;
  let best = null, bestD = 1e9;
  for (const p of S.people) {
    if (!p.alive) continue;
    const q = pos[p.id] || p;
    const cx = q.x * T + T / 2, cy = q.y * T + T / 2;
    const dx = lx - cx, dy = ly - cy;
    if (Math.abs(dx) <= 18 && dy >= -24 && dy <= 22) {
      const d = dx * dx + dy * dy;
      if (d < bestD) { bestD = d; best = p; }
    }
  }
  return best;
}
function onCanvasClick(e) {
  if (!S || !S.started) return;
  hideCtx();
  const pt = canvasPoint(e);
  if(dragged){dragged=false;return;}
  const p = personAt(pt.x, pt.y);
  const tile=[Math.floor(pt.x/T),Math.floor(pt.y/T)];
  const site=S.town.sites.find(a=>a.cells.some(c=>c[0]===tile[0]&&c[1]===tile[1]));
  if(!twistPick&&site&&!p&&S.era!=='oath'&&(S.visit||!animalAt(pt))){
    if(S.visit&&dist(selfPerson(),site)>3)return travel(...tile);
    return openSite(site)
  }
  if(S.visit){
    if(p && dist(p,selfPerson())<=3) return p.id===S.visit.id?ACTIONS.near():meet(p);
    const animal=animalAt(pt);
    if(animal?.species&&dist(animal,selfPerson())<=3)return meet(animal);
    return travel(Math.floor(pt.x/T),Math.floor(pt.y/T));
  }
  if (twistPick) {
    if (p && p.alive) {
      if (p.id === twistPick.source) { toast('不能选同一个人。'); return; }
      pickTarget(p.id);
    } else {
      toast('请点一个活着的人。');
    }
    return;
  }
  const beast=animalAt(pt);
  if(p&&beast&&selectedId===p.id){inspectAnimal(beast.id);return}
  if (p) { selectPerson(p.id);return }
  if(beast&&beast.species){inspectAnimal(beast.id);return}
  if (S.era === 'oath') {
    const mote=moteAt(pt);
    if(mote)toast('一份无主的「'+mote.uid[0]+'」之特性——人、兽或凡物靠近都能拾取。');
    return;
  }
  if(beast){inspectAnimal(beast.id);return}
  const tx = Math.floor(pt.x / T), ty = Math.floor(pt.y / T);
  if (tx < 0 || tx >= MW || ty < 0 || ty >= MH) return;
  const grave = S.people.find(q => !q.alive && q.grave && q.grave[0] === tx && q.grave[1] === ty);
  if (grave) { selectPerson(grave.id); return; }
  const type = S.map.tiles[ty][tx];
  if(type===3){
    const forest=[...S.land.marks].reverse().find(m=>m.policy&&m.cells.some(([x,y])=>x===tx&&y===ty));
    if(forest)return showLand(forest.id);
    toast('自然林 · 居民可自行来此伐木');return;
  }
  hideCtx();
}
function showCtx(e, tx, ty) {
  const wrap = $('#mapwrap');
  const rect = wrap.getBoundingClientRect();
  let px = e.clientX - rect.left + 10;
  let py = e.clientY - rect.top + 10;
  px = Math.max(6, Math.min(px, rect.width - 206));
  py = Math.max(6, Math.min(py, rect.height - 290));
  ctxInfo = { x: tx, y: ty };
  const cost = a => {
    if (S.mode === 'free') return '∞';
    if (a === 'disaster') return '信 ' + Math.min(...Object.values(COST_DISASTER)) + ' 起';
    if (a === 'terraform') return '信 ' + Math.min(...Object.values(COST_SHAPE)) + ' 起';
    return '信 ' + COSTS[a];
  };
  const menu = $('#ctxmenu');
  const point=canvasPoint(e);
  const person=personAt(point.x,point.y) || S.people.find(p=>!p.alive&&p.grave?.[0]===tx&&p.grave[1]===ty);
  const animal=animalAt(point);
  const button=(act,label,id='',extra='')=>`<button class="ctx-btn" data-act="${act}" data-id="${escAttr(id)}" ${extra}>${label}</button>`;
  const group=(name,items)=>`<details><summary class="ctx-btn">${name} <small>›</small></summary>${items}</details>`;
  const price=n=>S.mode==='free'?'':`<small>信 ${n}</small>`;
  if (S.era === 'oath') {
    if (person && person.alive) {
      menu.innerHTML = button('selectPerson', esc(person.name) + ' · 查看', person.id) +
        button('watch', person.watched ? '取消眷顾' : '眷顾', person.id);
    } else if (person) {
      menu.innerHTML = button('selectPerson', esc(person.name) + ' · 查看', person.id);
    } else {
      menu.hidden = true;
      return;
    }
  } else if(person){
    const p=person;
    menu.innerHTML=button('selectPerson',esc(p.name)+' · 查看',p.id)+(p.alive?
      button('watch',p.watched?'取消关注':'关注',p.id)+button('actBless','赐福',p.id)+
      (p.isChild?'':button('actTwist','扭曲情感',p.id))+
      (p.twists.length?button('release','归还本心',p.id):''):
      button('actResurrect','复活'+price(30),p.id));
  }else if(animal){
    menu.innerHTML=button('animalInfo',esc(animal.kind)+' · 查看',animal.id)+button('packs','山海兽谱');
  }else{
    menu.innerHTML=group('地貌',SHAPES.map(k=>button('shapeHere',k+price(COST_SHAPE[k]),k)).join(''))+
      group('自然',button('ctxRain','甘霖 · 全村'+price(10))+button('ctxHarvest','丰收 · 全村'+price(12))+button('ore','矿脉'+price(10)))+
      group('建造',button('ctxAltar','祭坛'+price(COSTS.build_altar))+Object.entries(S.town.cost).map(([k,c])=>button('createHere',k+price(c[3]),k)).join(''))+
      group('灾难 · 全村',DISASTERS.map(k=>button('disasterHere',k+price(COST_DISASTER[k]),k)).join(''));
    for(const m of S.land.marks){
      if(m.tile&&!m.cells.some(c=>c[0]===tx&&c[1]===ty))continue;
      menu.innerHTML+=button('restoreLand',m.tile?'恢复地貌':'平息'+esc(m.kind),m.id);
      if(m.policy)menu.innerHTML+=button('landPolicy',m.policy==='守护'?'解除庇护':'庇护森林',m.id,
        'data-policy="'+(m.policy==='守护'?'采伐':'守护')+'"');
    }
  }
  menu.querySelectorAll('details').forEach(d=>{
    d.querySelector('summary').onclick=e=>{e.preventDefault();d.onmouseenter()};
    d.onmouseenter=()=>{
    menu.querySelectorAll('details').forEach(o=>o.open=o===d);
    menu.style.top=Math.max(4,Math.min(py,rect.height-menu.offsetHeight-5))+'px';
    };
  });
  menu.style.left = px + 'px';
  menu.style.top = py + 'px';
  menu.hidden = false;
  menu.style.left=Math.max(4,Math.min(px,rect.width-menu.offsetWidth-5))+'px';
  menu.style.top=Math.max(4,Math.min(py,rect.height-menu.offsetHeight-5))+'px';
}
function hideCtx() {
  const menu = $('#ctxmenu');
  if (menu) menu.hidden = true;
}
cv.addEventListener('mousemove', e => {
  if (!S || !S.started) return;
  const pt = canvasPoint(e);
  const p = personAt(pt.x, pt.y);
  hoverId = p ? p.id : null;
  cv.style.cursor = p||animalAt(pt) ? 'pointer' : (twistPick ? 'crosshair' : 'default');
});
cv.addEventListener('mouseleave', () => { hoverId = null; });
cv.addEventListener('contextmenu', e => {
  e.preventDefault();
  if(!S?.started||S.visit)return;
  const pt=canvasPoint(e);
  showCtx(e,Math.floor(pt.x/T),Math.floor(pt.y/T));
});
/* ------------------------------------------------------------------ 启动 */
renderEntry();
poll();
// 凡间视角
let cam={x:0,y:0,z:1}, drag=null,dragged=false,route=0,moving=false;
const selfPerson=()=>S.people.find(p=>p.id===S.visit.id);
const dist=(p,q)=>Math.max(Math.abs(p.x-q.x),Math.abs(p.y-q.y));
function homeView(){
  cam={x:(CAMP[0]+.5)*T-CW/2,y:(CAMP[1]+.5)*T-CH/2,z:S.visit?2.4:1};
  follow()
}
function follow(){
  if(S.visit){
    const p=pos[S.visit.id]||selfPerson();
    cam.x=(p.x+.5)*T-CW/2/cam.z;cam.y=(p.y+.5)*T-CH/2/cam.z;
  }
  cam.x=Math.max(0,Math.min(MW*T-CW/cam.z,cam.x));
  cam.y=Math.max(0,Math.min(MH*T-CH/cam.z,cam.y));
}
function zoom(f,pt){
  const old=cam.z;
  cam.z=Math.min(4,Math.max(S.visit?1.6:40/MW,old*f));
  cam.x+=(pt?pt.x-cam.x:CW/2/old)*(1-old/cam.z);
  cam.y+=(pt?pt.y-cam.y:CH/2/old)*(1-old/cam.z);
  follow();hideCtx();
}
cv.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY>0?.84:1.19,canvasPoint(e))},{passive:false});
cv.addEventListener('pointerdown',e=>{
  dragged=false;
  if(!S.visit && !e.button)drag=[e.clientX,e.clientY,cam.x,cam.y];
});
window.addEventListener('pointermove',e=>{
  if(!drag)return;
  const dx=drag[0]-e.clientX,dy=drag[1]-e.clientY;
  if(Math.abs(dx)+Math.abs(dy)>4)dragged=true;
  if(dragged){
    cam.x=drag[2]+dx*CW/cv.clientWidth/cam.z;
    cam.y=drag[3]+dy*CH/cv.clientHeight/cam.z;
    follow();hideCtx();
  }
});
window.addEventListener('pointerup',()=>drag=null);
function panel(title,body,sub='神说 · 人间'){
  ++route;
  openModal('<div class="modal-head"><div><div class="modal-kicker">'+esc(sub)+'</div><h3>'+esc(title)+'</h3></div><button class="x" data-act="closeModal">✕</button></div><div class="earth">'+body+'</div>',{kind:'earth'});
}
function choices(items,act){
  return items.map(([id,title,desc])=>'<button class="path" data-act="'+act+'" data-id="'+escAttr(id)+'">'+esc(title)+'<small>'+esc(desc)+'</small></button>').join('');
}
async function changeView(action,b){
  try{
    const res=await post(action,b);closeModal();applyState(res);
    if(res.visit){
      descendForced=false;
      toast(res.era==='oath'?'已下凡 · 走近居民按 E 或点击对方，用选项交谈':'已降临 · 点击附近的人或超凡生物，或按 E 交谈');
    }
  }catch{}
}
async function travel(x,y){
  const n=++route;
  while(n===route && S.visit && !modalKind){
    if(moving){await new Promise(r=>setTimeout(r,35));continue;}
    moving=true;
    try{
      const s=await post('walk',{x,y});applyState(s);
      if(s.visit?.bound){toast('遭到埋伏！你暂时无法离开。按 E 寻人交涉。');break}
      if(!s.visit || (selfPerson().x===x && selfPerson().y===y))break;
    }catch{break;}finally{moving=false;}
    await new Promise(r=>setTimeout(r,125));
  }
}
document.addEventListener('keydown',e=>{
  if(!S?.visit||modalKind||e.target.matches('input,textarea,select'))return;
  const k=e.key.toLowerCase(), p=selfPerson();
  if(k==='e')return ACTIONS.near();
  const v=({a:[-1,0],d:[1,0],w:[0,-1],s:[0,1],arrowleft:[-1,0],arrowright:[1,0],arrowup:[0,-1],arrowdown:[0,1]})[k];
  if(v){e.preventDefault();if(!moving) travel(Math.round(p.x)+v[0],Math.round(p.y)+v[1]);}
});
document.addEventListener('change',e=>{
  if(e.target.name==='origin')$('[data-act=entryStart]').textContent=e.target.value==='foreign'?'进入第五年':'落名，世界开始';
});
function showReturnNews(r){
  if(!r)return;
  const rowsWatch=(r.watched||[]).map(w=>`<div class="mem"><span>${w.alive?'在世':'已故'}</span>${esc(w.name)}${w.alive?'':' · 第 '+(w.day??'?')+' 日'+esc(w.cause||'')+'去世'}</div>`).join('');
  const deaths=(r.deaths||[]).map(t=>`<div class="mem"><span>死讯</span>${esc(t)}</div>`).join('');
  const wDeaths=(r.watchedDeaths||[]).map(d=>`<div class="mem"><span>你离开时</span>${esc(d.name)}${esc(d.cause||'')}了（第 ${d.day} 日）。</div>`).join('');
  const events=(r.events||[]).slice(-12).map(e=>`<div class="mem"><span>第${e.day}日</span>${esc(e.text)}</div>`).join('');
  const ledger=(r.ledger||[]).slice(-8).map(e=>`<div class="mem"><span>第${e.day}日</span>${esc(e.summary)}</div>`).join('');
  openModal(`<div class="modal-head"><div><div class="modal-kicker">归来摘要 · 你离开了 ${r.days} 日</div><h3>你离开以后的人间</h3></div><button class="x" data-act="closeModal" aria-label="关闭">✕</button></div>
    <p class="q-reason">人口从 ${r.start} 变为 ${r.end} · 信仰 ${r.faith}（+${Number(r.faithRate||0).toFixed(3)}/日）。</p>
    ${wDeaths?`<h4>你错过的人</h4>${wDeaths}`:''}
    ${rowsWatch?`<h4>你眷顾的人</h4>${rowsWatch}`:''}
    ${(deaths&&!wDeaths)?`<h4>死讯</h4>${deaths}`:''}
    ${events?`<h4>这段日子的大事</h4>${events}`:''}
    ${ledger?`<h4>与你的因果</h4>${ledger}`:''}
    <div class="modal-foot"><button class="primary-btn" data-act="closeModal">回到人间</button></div>`,{kind:'returnNews',wide:true});
}
function oathDescendItems(){
  return [['new','化身 · 远来的旅人','取一个新名字，亲自走入河湾。'],
    ['host','附身 · 借一双眼睛','借一个凡人的身体行动（入世中不能心中交谈）。'],
    ...(S.sleepers||[]).map(p=>[p.id,'唤醒 · '+p.name,'继续这段旅程。'])];
}
function openForcedDescent(year){
  if(!S||S.era!=='oath'||S.visit)return;
  descendForced=true;
  ++route;
  openModal(`<div class="modal-head"><div><div class="modal-kicker">神临之约 · 第 ${S.year} 年</div><h3>天上一载，人间一年。你该下去看看了。</h3></div></div>
    <p class="q-reason">年末了。必须选择一具化身下凡；至少与一名凡人交谈后才能离开凡间。化身不耗信仰。</p>
    <div class="q-options">${choices(oathDescendItems(),'vessel')}</div>`,{kind:'forced',wide:true});
}
function oathVessel(el){
  const kind=el.dataset.id;
  const forced=descendForced;
  if(kind==='new'){
    if(forced)return openModal(`<div class="modal-head"><div><div class="modal-kicker">神临之约 · 化身</div><h3>旅人的名字</h3></div></div><p class="q-reason">二十五岁，来自远方。凡人会记得你说过的话。</p><input id="vname" class="text-input" value="沈川" maxlength="12"><select id="vsex" class="text-input" style="margin-top:8px"><option value="m">男</option><option value="f">女</option></select><div class="modal-foot"><button class="primary-btn" data-act="incarnate">在营火旁醒来</button></div>`,{kind:'forced'});
    return panel('旅人的名字','<input id="vname" class="text-input" value="沈川" maxlength="12"><select id="vsex" class="text-input" style="margin-top:8px"><option value="m">男</option><option value="f">女</option></select><p class="q-reason">二十五岁，来自远方。凡人会记得你说过的话。</p><button class="primary-btn" data-act="incarnate">在营火旁醒来</button>','下凡 · 化身');
  }
  if(kind==='host'){
    const people=S.people.filter(p=>p.alive&&!p.isChild&&p.id!==(S.visit||{}).id);
    if(forced)return openModal(`<div class="modal-head"><div><div class="modal-kicker">神临之约 · 附身</div><h3>借谁的眼睛？</h3></div></div><p class="q-reason">附身不会让宿主察觉你的存在。点一个人。</p><div class="q-options">${people.map(p=>`<button class="q-opt" data-act="host" data-id="${p.id}"><span class="q-opt-label">${esc(p.name)}</span><span class="q-opt-hint">${esc(p.job||'')} · ${p.age} 岁</span></button>`).join('')}</div>`,{kind:'forced'});
    return panel('借谁的眼睛？',choices(people.map(p=>[p.id,p.name,(p.job||'')+' · '+p.age+' 岁']),'host'),'下凡 · 附身');
  }
  return changeView('enter',{kind:'wake',id:kind,forced:forced});
}
function openOathDepart(){
  pauseWorld();
  const v=S.visit;if(!v)return;
  if(v.jailed)return openModal(`<div class="modal-head"><div><div class="modal-kicker">被囚 · 强行离魂</div><h3>要丢下这具身体吗？</h3></div><button class="x" data-act="closeModal">✕</button></div><p class="q-reason">你被${esc(v.jailInfo?.byName||'看守')}囚禁着，不能直接离开。强行离魂会耗 100 点信仰；信仰不足时，会失去一项仍在你手中的权柄。</p><p class="pv-cost">现有信仰：<b>${Number(S.faith||0).toFixed(1)}</b></p><div class="modal-foot"><button class="ghost-btn" data-act="closeModal">再等等</button><button class="primary-btn" data-act="oathLeaveForce">强行离魂</button></div>`,{kind:'depart'});
  if(v.forced&&!v.met_anyone)return openModal(`<div class="modal-head"><div><div class="modal-kicker">神临之约</div><h3>还不能离开</h3></div><button class="x" data-act="closeModal">✕</button></div><p class="q-reason">至少与一名凡人交谈过后，才能离开凡间。走近一个人，按 E 或点击对方，先打个招呼吧。</p><div class="modal-foot"><button class="primary-btn" data-act="closeModal">知道了</button></div>`,{kind:'depart'});
  if(v.kind==='host')return changeView('leave',{});
  panel('离开以后',choices([['independent','自由生活','留在河湾，自己决定日后的人生。'],['sleep','沉睡','时间停驻，下次可从降临菜单唤醒。'],['vanish','消散','身体永久消失，交谈过的人仍保有记忆。']],'fate'),'离开凡间');
}
async function oathMeet(p){
  if(!p)return toast('对方已经走远。');
  if(dist(p,selfPerson())>3)return toast('请走到对方三格以内。');
  currentOathId=p.id;meetTurns=[];meetLast=null;talkPending=false;
  pauseWorld();
  try{const r=await post('talk',{id:p.id});meetTurns=Array.isArray(r.turns)?r.turns.slice():[];renderOathMeet(p,r);}catch{}
}
async function oathTalk(choice){
  const p=S.people.find(x=>x.id===currentOathId);
  if(!p||talkPending)return;
  talkPending=true;
  const body={id:p.id};if(choice)body.choice=choice;
  document.querySelectorAll('.modal .oath-opt').forEach(b=>b.disabled=true);
  let wait=document.querySelector('.modal .talk-wait');
  if(!wait){
    wait=document.createElement('div');wait.className='talk-wait';wait.textContent='对方正在斟酌……';
    const opts=document.querySelector('.modal .q-options');
    if(opts)opts.before(wait);
  }
  try{
    const r=await post('talk',body);
    if(r.closed){talkPending=false;closeModal();currentOathId=null;meetTurns=[];await poll();return;}
    if(r.ended){
      talkPending=false;closeModal();currentOathId=null;meetTurns=[];
      await poll();
      openModal(`<div class="modal-head"><div><div class="modal-kicker">化身陨落</div><h3>你回到了天上</h3></div><button class="x" data-act="closeModal">✕</button></div><p class="reply-text">${esc(r.line||'你的化身死去了。')}</p><p class="q-reason">化身陨落会让你损失信仰，甚至失去一项权柄；休养七日后才能再次下凡。</p><div class="modal-foot"><button class="primary-btn" data-act="closeModal">回到天上</button></div>`,{kind:'defeat'});
      return;
    }
    if(Array.isArray(r.turns))meetTurns.push(...r.turns);
    const q=S.people.find(x=>x.id===currentOathId)||p;
    renderOathMeet(q,r);
  }catch(e){
    if(!e?.handled)toast('对话没有送达，请再试一次。');
    if(meetLast)renderOathMeet(p,meetLast);
  }finally{talkPending=false;}
}
function meetTurnHtml(t){
  if(!t)return '';
  if(t.who==='narr')return `<div class="turn narr">${esc(t.text||'')}</div>`;
  if(t.who==='you')return `<div class="turn you"><div class="turn-who">${esc(t.name||'你')}<span class="turn-self">（你）</span></div>${t.note?`<div class="turn-note">${esc(t.note)}</div>`:''}<div class="turn-bubble">${esc(t.text||'')}</div></div>`;
  return `<div class="turn npc"><div class="turn-who">${esc(t.name||'对方')}${t.ai?'<span class="ai-tag">AI</span>':''}</div>${t.note?`<div class="turn-note">${esc(t.note)}</div>`:''}<div class="turn-bubble">${esc(t.text||'')}</div></div>`;
}
function renderOathMeet(p,r){
  meetLast=r;
  const ctx=r.context||p||{};
  const jail=r.jail;
  const name=ctx.realName||ctx.name||p.name||'陌生人';
  const choicesHtml=(r.choices||[]).map(c=>`<button class="q-opt oath-opt ${c.kind==='followup'?'followup':''} ${c.disabled?'unavailable':''}" data-act="oathChoice" data-key="${escAttr(c.key)}" ${c.disabled?'disabled':''}>
      <span class="q-opt-label">${c.kind==='followup'?'<span class="fu-tag">追问</span>':''}${esc(c.label)}${c.kind==='menu'?'<span class="menu-arrow"> ›</span>':''}${c.authority?`<small class="opt-auth">${esc(c.authority)}</small>`:''}</span>
      ${(c.hint||c.reason)?`<span class="q-opt-hint">${c.hint?esc(c.hint):''}${c.disabled&&c.reason?`<b class="opt-reason">${esc(c.reason)}</b>`:''}</span>`:''}
    </button>`).join('');
  let extra='';
  if(ctx.observations?.length)extra+=`<p class="q-reason talk-clues">可见线索：${ctx.observations.map(esc).join('；')}</p>`;
  if(ctx.prayer)extra+=`<p class="q-reason talk-clues">TA 正在祈愿：${esc(ctx.prayer.summary)}</p>`;
  if(ctx.authority)extra+=`<p class="q-reason talk-clues">TA 手里握着权柄「${esc(ctx.authority)}」。</p>`;
  if(jail)extra+=`<div class="jail-box"><b>被囚 · ${esc(jail.byName)}</b> 看守着你。${jail.demand?`要求：${esc(jail.demand.label)}（${jail.demand.cost} 信仰）`:`过几日会有人来提要求（第 ${jail.demandDue} 日）。`}${jail.refusals?` 已拒绝 ${jail.refusals} 次。`:''}${jail.complied?` 已顺从 ${jail.complied} 次。`:''}</div>`;
  let aiNote='';
  if(r.ai){
    if(r.ai.used)aiNote=`<div class="ai-note ok">✦ 这段回应由 AI 润色</div>`;
    else if(r.ai.error)aiNote=`<div class="ai-note warn">⚠ AI 台词生成失败：${esc(r.ai.error)} · 已改用本地台词</div>`;
    else if(r.ai.configured===false)aiNote=`<div class="ai-note">本地台词 · AI 未启用</div>`;
  }else if(r.sClass&&r.met&&r.choices?.length&&r.turns?.length){
    aiNote=`<div class="ai-note">本地台词 · 未请求 AI</div>`;
  }
  const stage=meetTurns.length?meetTurns.map(meetTurnHtml).join(''):`<div class="turn narr">对方没有开口。</div>`;
  openModal(`<div class="modal-head">
      <div><div class="modal-kicker">${r.met?esc(ctx.job||'凡人'):'未通姓名'}${ctx.age!=null?` · ${ctx.age} 岁`:''}</div><h3>${esc(r.met?name:'陌生人')}${r.met&&r.sClass?'<span class="s-tag">S 级人物</span>':''}</h3></div>
      <button class="x" data-act="closeMeet" aria-label="关闭">✕</button>
    </div>
    ${extra}
    <div class="talk-stage" id="talkStage">${stage}</div>
    ${aiNote}
    ${r.menuTitle?`<div class="talk-trail">${esc(r.menuTitle)}</div>`:''}
    <div class="q-options">${choicesHtml||'<p class="empty-note">对方不再多言。</p>'}</div>`,{kind:'meet',wide:true});
  const st=$('#talkStage');if(st)st.scrollTop=st.scrollHeight;
}
async function meet(p){
  if(!p)return toast('对方已经走远。');
  if(dist(p,selfPerson())>3)return toast('请走到对方三格以内。');
  if(isOath()&&S.visit)return oathMeet(p);
  pauseWorld();
  panel(p.name,'<div id="lines">正在聆听…</div><form id="chatForm"><input maxlength="200" autocomplete="off" placeholder="也可以自己说一句…"><button class="primary-btn">说话</button></form>',
    (p.id===S.visit.id?'意识深处':p.job)+' · 时间已暂停 · '+(S.ai.enabled?'AI 对话，故障时本地回应':'本地回应 · 可问爱、往事、神明'));
  const form=$('#chatForm'), inp=form.querySelector('input'), btn=form.querySelector('button');
  const topics=document.createElement('div');
  topics.className='talk-topics';
  form.before(topics);
  const groups=[
    ['聊聊近况',['introduce','life','past','family']],
    [(p.species?'栖地与族群':'探问心事'),['habitat','kin','welcome','hint','detail','promise','0','1','2','3','recall','expose']],
    ['打听见闻',['news','report','verify','years']],
    ['试探身份',['probe','reveal','deny','admit']]
  ];
  function showChoices(r,last,section=null){
    topics.replaceChildren();
    const o=r.options;
    function button(label,action,tag,id){
      const el=document.createElement('button');
      el.className='mini-btn';el.textContent=label;el.dataset[tag]=id;
      el.onclick=()=>{if(!btn.disabled)action()};
      topics.append(el);
    }
    const available=keys=>keys.filter(k=>Object.hasOwn(o,k));
    const urgent=available(['free','calm','apology','press']);
    const mystery=available(groups[1][1]);
    let next=[];
    if(urgent.length)next=urgent;
    else if(section!==null)next=available(groups[section][1]);
    else if(last==='habitat'||last==='kin')next=available([last==='kin'?'habitat':'kin','respect','doubt']);
    else if(last==='respect')next=available(['welcome','years','news']);
    else if(last==='hint')next=available(['detail','listen','doubt']);
    else if(last==='detail'||/^[0-3]$/.test(last))next=mystery;
    else if(last==='introduce')next=available(['life','habitat','years','hint','news']);
    else if(['probe','reveal','years'].includes(last))next=available(['deny','admit','reveal','doubt']);
    else if(['life','family','past','news','report','verify','recall','promise'].includes(last))
      next=available(['listen','doubt','report','verify','expose']).slice(0,4);
    else if(last==='listen')next=available(['detail','hint','family','years','news']).slice(0,3);

    const status=document.createElement('div');
    status.className='talk-trail';
    status.textContent=[section!==null?groups[section][0]:next.length?'接下来怎么说':'选择话题',r.stance].filter(Boolean).join(' · ');
    topics.append(status);
    if(next.length&&!urgent.length)button('↩ 换个话题',()=>showChoices(r,null),'back','topics');
    if(!next.length){
      groups.forEach(([label,keys],i)=>{
        if(available(keys).length)button(label+'　›',()=>showChoices(r,null,i),'topic',i)
      });
    }else{
      for(const key of next)button(o[key],()=>send('',key),'choice',key);
    }
    if(r.clues?.length&&(section===1||next.some(k=>mystery.includes(k)))){
      const note=document.createElement('div');
      note.className='talk-notes';note.textContent='线索 · '+r.clues.join('　');topics.append(note)
    }
  }
  async function send(text,choice){
    topics.setAttribute('inert','');btn.disabled=true;btn.textContent='聆听…';
    try{
      const r=await post('talk',{id:p.id,text,choice});
      if(r.ended){closeModal();await poll();toast('这具身体已经死去，你回到了天上。');return}
      if(!form.isConnected)return;
      const log=$('#lines');
      log.innerHTML=r.history.map(h=>'<div class="mine">'+esc(h.ask)+'</div><div class="them">'+esc(h.reply)+'<small>第 '+h.day+' 日 · '+esc(h.source)+'</small></div>'+(h.event?'<div class="talk-notes">'+esc(h.event)+'</div>':'')).join('')||'<p>你们还没有说过话。</p>';
      showChoices(r,choice);
      log.scrollTop=log.scrollHeight;inp.value='';
    }catch{}finally{btn.disabled=false;btn.textContent='说话';topics.removeAttribute('inert');}
  }
  form.onsubmit=e=>{e.preventDefault();if(inp.value.trim()&&!btn.disabled)send(inp.value);};
  send('');
}
Object.assign(ACTIONS,{
  zoomIn(){zoom(1.25)},zoomOut(){zoom(.8)},home(){homeView()},
  descend(){
    pauseWorld();
    if(S&&S.era==='oath'){descendForced=false;panel('以何身入世？',choices(oathDescendItems(),'vessel'),'入世 · 下凡');return;}
    panel('以何身入世？',choices([['new','化身 · 远来的旅人','取一个新名字，亲自走入河湾。'],['host','附身 · 借一双眼睛','可选择是否让宿主感知你的存在。'],
      ...S.sleepers.map(p=>[p.id,'唤醒 · '+p.name,'继续这段旅程。'])],'vessel'));
  },
  vessel(el){
    if(S&&S.era==='oath')return oathVessel(el);
    const kind=el.dataset.id;
    if(kind==='new')return panel('旅人的名字','<input id="vname" value="沈川" maxlength="12"><select id="vsex"><option value="m">男</option><option value="f">女</option></select><p>二十五岁，来自远方。凡人会记得你说过的话。</p><button class="primary-btn" data-act="incarnate">在营火旁醒来</button>');
    if(kind==='host')return panel('借谁的眼睛？','<label><input type="checkbox" id="aware"> 让宿主感知我，并能在心中交谈</label>'+
      choices(S.people.filter(p=>p.alive).map(p=>[p.id,p.name,p.job+' · '+p.age+' 岁']),kind));
    changeView('enter',{kind:'wake',id:kind});
  },
  incarnate(){
    if(S&&S.era==='oath')return changeView('enter',{kind:'new',name:$('#vname').value,sex:$('#vsex').value,forced:descendForced});
    changeView('enter',{kind:'new',name:$('#vname').value,sex:$('#vsex').value});
  },
  host(el){
    if(S&&S.era==='oath')return changeView('enter',{kind:'host',id:el.dataset.id,aware:false,forced:descendForced});
    changeView('enter',{kind:'host',id:el.dataset.id,aware:$('#aware').checked});
  },
  inner(){meet(selfPerson())},
  near(){
    pauseWorld();
    if(isOath()){
      const list=S.people.filter(p=>p.alive&&p.id!==S.visit.id&&dist(p,selfPerson())<=3).map(p=>[p.id,p.name+' · '+(p.job||'')]);
      panel('身边的人',choices(list,'meet')||'三格之内无人，往营火旁走走吧。','入世 · 凡间');
      return;
    }
    panel('身边的生灵',choices(S.people.concat(S.wild.animals.filter(a=>a.species).map(a=>({...a,alive:true}))).filter(p=>p.alive&&p.id!==S.visit.id&&dist(p,selfPerson())<=3).map(p=>[p.id,p.name,p.job]),'meet')||'三格之内无人，往营火旁走走吧。');
  },
  meet(el){meet(S.people.concat(S.wild.animals).find(p=>p.id===el.dataset.id))},
  depart(){
    if(S&&S.era==='oath')return openOathDepart();
    pauseWorld();
    if(S.visit.kind==='host')return changeView('leave',{});
    panel('离开以后',choices([['independent','自由生活','留在河湾，自己决定日后的人生。'],['sleep','沉睡','时间停驻，下次可从降临菜单唤醒。'],['vanish','消散','身体永久消失，交谈过的人仍保有记忆。']],'fate'));
  },
  fate(el){changeView('leave',{fate:el.dataset.id})},
  oathChoice(el){oathTalk(el.dataset.key)},
  closeMeet(){closeModal();currentOathId=null},
  oathLeaveForce(){changeView('leave',{force:true,fate:'vanish'})},
  reforge(el){post('oath',{op:'reforge',name:el.dataset.name}).then(res=>{applyState(res);showLedger();toast('开始以香火重铸权柄。');}).catch(()=>{})},
  async archive(){
    if(S.speed)applyState(await post('speed',{value:0}));
    const r=await post('archive');
    const records=(r.accounts||[]).slice().reverse();
    const tales=records.map(e=>{
      if(!e.versions)return '<p class="them">第 '+e.day+' 日 · '+esc(e.text)+'</p>';
      const side=(key,label)=>{
        const chain=e.versions[key];
        return '<section><b>'+label+'</b>'+chain.map((v,i)=>'<p><small>'+(i?'第 '+v.day+' 日':'初记')+'</small><br>'+esc(v.text)+'</p>').join('')+'</section>'
      };
      const changed=Object.values(e.versions).some(v=>v.length>1);
      return '<details class="council parallel"><summary>第 '+e.day+' 日　'+esc(e.kind)+' · '+esc(e.clan)+(changed?'　✦ 异文':'')+'</summary><p>神明所见　'+esc(e.fact)+'</p><div>'+side('human','河湾记载')+side('beast','兽族传述')+'</div></details>'
    }).join('');
    const compare=records.length?'<details class="records"><summary>'+(S.visit?'河湾口传':'两族对读')+' · '+records.length+'</summary>'+tales+'</details>':'';
    const items=r.items.reverse(), heroes=items.filter(n=>n.kind==='人物');
    const rows=heroes.map(n=>{
      const p=citizen(n.pid);
      return '<article class="missive"><small>第 '+n.day+' 日 · '+esc(n.name||p?.name||'佚名')+'</small><p>'+esc(n.text)+'</p>'+(!p?.alive?'已故':p.watched?'已注视':'<button class="mini-btn gold" data-act="observe" data-id="'+escAttr(n.pid)+'">静默注视</button>')+'</article>'
    });
    const log=items.filter(n=>n.kind!=='人物').map(n=>'<div class="them"><small>第 '+n.day+' 日 · '+(n.kind==='history'?'史书':n.kind==='faith'?'讲章':'实录')+'</small>'+esc(n.text)+'</div>');
    panel('河湾纪事',(S.visit?'':'<button class="path" data-act="land">神迹与撤回</button>')+compare+(rows.length?'<details open><summary>人物志 · '+rows.length+'</summary>'+rows.join('')+'</details>':'')+log.join('')||'尚无记载','第 '+S.day+' 日 · 已暂停 · 关闭后点倍率继续');
  },
  async journal(el){
    pauseWorld();
    const id=el.dataset.id;
    const r=await post('journal',{id});
    panel(S.people.find(p=>p.id===id).name+' · 生平',choices(r.kin,'journal')+(r.items.slice().reverse().map(m=>'<div class="mem"><span>第 '+m.day+' 日</span>'+esc(m.text)+'</div>').join('')||'尚无记录。'),'生平 · 已暂停 · 关闭后点倍率继续');
  }
});
function dismissBtn(id){
  return '<button class="wishX" data-act="dismiss" data-id="'+escAttr(String(id))+'" title="不回应这份祈愿" aria-label="不回应这份祈愿">×</button>';
}
async function silence(body){
  try{
    let s=await post('silence',body);
    document.querySelectorAll('.kind-prayer').forEach(n=>n.remove());
    if(modalKind==='prayers')closeModal();
    applyState(s);
    if(s.prayers.length)showPrayers();
    toast(s.silent?'已保持沉默，祈愿不再提醒':body.all===false?'恢复聆听':'这一次，你没有回答。');
  }catch{}
}
Object.assign(ACTIONS,{
  silent(){silence({all:!S.silent})},
  dismiss(el){silence({id:el.dataset.id})}
});
const chatter=new Map(), spoken=new Map();
function speechLevel(p,s){
  if(['护幼','迎敌','出征','求救'].includes(s.kind))return 0;
  const key=s.kind+'|'+s.text, token=key+'|'+s.until;
  if(spoken.get(p.id)?.token===token)return spoken.get(p.id).level;
  const prev=chatter.get(key);
  const level=prev&&S.day-prev.day<30?prev.count:0;
  spoken.set(p.id,{token,level});
  chatter.set(key,{day:S.day,count:level+1});
  if(chatter.size>200)chatter.delete(chatter.keys().next().value);
  return level
}
const workLines={
  '补种':['我去栽棵树。','这块地还湿着，正好栽苗。','小树可别让羊啃了。','等它长大，孩子们就有树荫了。'],
  '伐木':['树要倒了，退后些！','往旁边让让，别让树枝砸着！','再一斧就倒了！','听见响了吗？快躲开！'],
  '采矿':['石缝里有铁！','看这矿纹，还能往下挖。','得把这些矿石运回去。','这一镐震得我手发麻。']
};
function drawSpeech(g,people){
  const boxes=[];
  g.save();
  g.font='bold 16px "Microsoft YaHei",sans-serif';
  g.textAlign='left';g.textBaseline='middle';
  for(const p of people){
    const s=quietBubbles?null:p.speech;
    if(!s||s.until<S.day||(S.visit&&dist(selfPerson(),p)>6))continue;
    const q=pos[p.id]||p,cx=((q.x+.5)*T-cam.x)*cam.z,cy=(q.y*T-cam.y)*cam.z;
    if(cx<0||cx>CW||cy<0||cy>CH)continue;
    const repeat=speechLevel(p,s);
    if(repeat>=2)continue;
    const height=repeat?25:34;
    g.font=(repeat?'12px':'bold 15px')+' "Microsoft YaHei",sans-serif';
    const lines=workLines[s.kind];
    const words=lines?lines[(s.until*7+p.name.charCodeAt(0)+s.kind.length)%lines.length]:s.text;
    const line=repeat?words:p.name+' · '+s.kind+'  '+words,w=Math.min(CW-10,g.measureText(line).width+24);
    const x=Math.max(4,Math.min(CW-w-4,cx-w/2));
    let y=Math.max(6,cy-60);
    while(boxes.some(b=>Math.abs(y-b.y)<42&&x<b.x+b.w&&x+w>b.x))y+=44;
    if(y+height>CH)continue;
    boxes.push({x,y,w});
    g.beginPath();g.roundRect(x,y,w,height,9);
    g.fillStyle='#111722ef';g.fill();g.strokeStyle=s.kind==='争执'?'#ed927e':'#efce96';g.stroke();
    g.fillStyle='#fff2d8';g.fillText(line,x+12,y+height/2,w-24);
  }
  g.restore();
}
function showLand(focus){
  pauseWorld();
  const data=S.land;
  const marks=data.marks.slice().reverse().sort((a,b)=>Number(b.id===focus)-Number(a.id===focus));
  const rows=marks.map(m=>{
    const pos=m.tile?' · '+m.tile.join(', ')+' · 余 '+m.cells.length+' 格':' · 余 '+(m.until-S.day)+' 日';
    const policy=m.policy?'<div class="grove">'+['采伐','守护'].map(v=>'<button data-act="landPolicy" data-id="'+m.id+'" data-policy="'+v+'" class="hud-btn '+(m.policy===v?'descend':'')+'">'+v+'</button>').join('')+'</div>':'';
    return '<section class="earthMark"><small>第 '+m.day+' 日'+pos+'</small><b>'+esc(m.kind)+'</b> <button class="link-btn" data-act="restoreLand" data-id="'+m.id+'">'+(m.tile?'修复地貌':'平息灾害')+'</button>'+policy+'</section>';
  }).join('');
  panel('神迹记录', (data.undo?'<button class="primary-btn" data-act="undoLand">撤回最近一次改地或天灾</button><p>仅限当日。恢复施法前整个世界，包括生死、信仰和存粮。</p>':'')+
    '<p>山湖满两年后逐年消退。修复地貌或平息灾害会保留已经发生的死亡、损失和记忆。</p>'+
    '<p>近林可供采伐。守护林系有金绳。伐木四棵可成为伐木工。</p>'+
    (rows||'<p>暂无可修复的神迹。</p>'),'河湾 · 木材 '+data.wood+' · 时间已暂停');
}
async function landAction(body){
  try{
    const s=await post('land',body);
    applyState(s);
    if(body.op==='policy')showLand(Number(body.id));
    else if(body.op!=='release')closeModal();
    toast(({release:'本心已归还',undo:'已回到施法前',restore:'神迹已收回',policy:'林地约定已更新'})[body.op]);
  }catch{}
}
Object.assign(ACTIONS,{
  land(){hideCtx();showLand()},
  landPolicy(el){landAction({op:'policy',id:el.dataset.id,policy:el.dataset.policy})},
  restoreLand(el){landAction({op:'restore',id:el.dataset.id})},
  undoLand(){if(confirm('回到最近一次改地或天灾前？这会撤销该次施法后同日的其他变化。'))landAction({op:'undo'})},
  release(el){landAction({op:'release',id:el.dataset.id})}
});
// 众生有灵
document.addEventListener('change',e=>{
  if(e.target.id!=='destiny')return;
  document.querySelectorAll('.name-input').forEach((el,i)=>{if(['random','strangers'].includes(e.target.value)&&el.value===DEFAULT_NAMES[i])el.value='';else if(e.target.value==='fixed'&&!el.value)el.value=DEFAULT_NAMES[i]});
  const area=$('#profiles');
  area.hidden=e.target.value!=='custom';
  document.querySelectorAll('.name-hint').forEach(x=>x.hidden=e.target.value!=='fixed');
  if(!area.children.length)area.innerHTML=[0,1,2,3].map(i=>`<div class="profile">
  初民 ${i+1}<input type="number" min="18" max="65" value="24" title="年龄">
  <input placeholder="职业"><input placeholder="性格"><input placeholder="过往"><input placeholder="秘密">
  <select><option value="-1">独自前来</option>${[0,1,2,3].filter(x=>x!==i).map(x=>'<option value="'+x+'">初民 '+(x+1)+'</option>').join('')}</select>
  <select><option>暗恋</option><option>伴侣</option><option>挚友</option><option>手足</option></select><select title="性别"><option value="">默认性别</option><option value="m">男</option><option value="f">女</option></select></div>`).join('')
});
function readProfiles(){
  return [...document.querySelectorAll('.profile')].map(row=>{
    const [age,job,trait,past,secret,to,bond,sex]=[...row.querySelectorAll('input,select')].map(x=>x.value);
    return {age,job,trait,past,secret,to,bond,sex}
  })
}
function portrait(p){
  const seed=[...p.id+p.name].reduce((x,c)=>(x*31+c.charCodeAt(0))>>>0,3);
  const cv=document.createElement('canvas');cv.width=cv.height=40;
  const g=cv.getContext('2d');
  const r=(c,...boxes)=>boxes.forEach(b=>{g.fillStyle=c;g.fillRect(...b)});
  const dark='#241d29',light='#ffdb9d',gold='#db9d54',skin=['#e5a272','#bf805e','#efa87c'][seed%3],
    hair=p.age>55?'#bab8ad':['#603128','#412936','#913f25','#4d3940','#bd7337'][(seed>>4&255)%5],
    cloth=({神学家:'#813d50',矿工:'#667185',史学家:'#486280',草医:'#40826c'})[p.job]||['#437574','#994e39','#795681'][seed%3];
  r('#192537',[0,0,40,40]);r('#374558',[3,6,34,34],[6,3,28,34]);r('#676052',[7,8,26,24],[10,5,20,26]);
  for(let i=0;i<18;i++)r('#af9767',[(i*13)%36+2,3+(i*7)%24,1,1]);
  r(dark,[12,6,16,23],[9,10,21,15],[7,14,24,7],[13,26,13,7],[7,30,25,10],[3,34,33,6]);
  r(hair,[10,10,17,14],[13,7,13,6],[8,14,6,6]);
  r('#9e5747',[16,22,9,10],[12,16,17,8],[15,22,12,5]);
  r(skin,[15,13,13,11],[17,21,9,5],[12,18,3,4]);r(light,[26,14,2,6],[22,20,2,1],[19,24,6,1]);
  r(hair,[12,11,8,5],[13,14,3,6],[18,10,7,4],[24,12,4,3]);
  if(p.sex==='f')r(hair,[10,17,3,15],[8,25,5,7],[12,23,2,5]);else if(seed%2)r(hair,[15,23,3,4],[17,26,8,2],[25,24,2,2]);
  r(dark,[16,16,5,1],[24,16,4,1],[18,18,2,2],[25,18,2,2],[21,23,3,1]);
  r('#fff1c8',[17,18,1,2],[24,18,1,2],[13,21,1,2]);
  r(cloth,[8,31,24,9],[4,35,31,5],[12,29,4,4],[24,29,5,3]);
  r(dark,[12,32,3,8],[15,34,11,6],[26,31,2,9]);r(gold,[12,30,4,2],[15,32,4,2],[19,34,4,3],[23,32,3,2],[26,30,3,2]);
  r(light,[20,34,2,2],[6,34,4,1],[29,32,2,1]);
  if(p.job==='矿工'||p.job==='工匠'){r('#51536a',[10,8,19,6],[13,5,12,5]);r(gold,[8,12,23,2],[21,7,5,6]);r(light,[22,8,3,3])}
  if(['神学家','抄书人','史学家'].includes(p.job)){r(cloth,[9,8,20,5],[12,5,14,6],[16,3,7,3]);r(gold,[10,12,19,1],[20,6,2,4])}
  return '<img class="bust" alt="像素立绘" src="'+cv.toDataURL()+'">'
}
const citizen=id=>S.people.find(x=>x.id===id);
function soulCard(p){
  let html=p.watched?`<div class="soul">${portrait(p)}<span>${p.awareWatch?'感知到神明':'隐秘注视'} · ${p.shield>S.day?'护盾至第'+p.shield+'日':'生平存录'}<br>${esc(p.plan||p.job)}</span></div>`:'';
  if(p.epitaph||p.familyText)html+='<p class="bio">'+esc(p.epitaph||p.familyText)+'</p>';
  if(p.alive&&p.age>=18){
    for(const i of p.ideas)html+=`<p class="bio">${i.kind} · ${esc(citizen(i.target)?.name)} · ${esc(i.words)}<br>${i.remaining?'还会触发 '+i.remaining+' 次':'已经发生'} <button class="mini-btn" data-act="forget" data-idea="${i.id}" data-id="${p.id}">停止暗示</button></p>`
  }
  return html
}
function chooseWatch(id){
  pauseWorld();
  panel('关注 · '+citizen(id).name,choices([[id,'悄悄注视','不让对方知道你的存在。'],[id,'让对方察觉','这次注视将留在记忆里。']],'observe'));
  document.querySelectorAll('[data-act="observe"]')[1].dataset.aware='1'
}
let lastLetter=0;
const shownEvents=new Set();
function openHighlight(h){
  shownEvents.add(h.id);
  $('#omens').querySelector('[data-id="'+h.id+'"]')?.remove();
  pauseWorld();
  const p=citizen(h.pid);
  panel((h.urgent?'危局':'人物志')+' · '+(p?.name||'河湾'),'<p>'+esc(h.text)+'</p>'+
    (p?.alive?(p.watched?'已注视　':'<button class="path" data-act="observe" data-id="'+escAttr(p.id)+'">静默关注</button>'):'')+
    '<button class="mini-btn" data-act="dismissEvent" data-id="'+h.id+'">略过</button>','第 '+h.day+' 日 · 已暂停 · 关闭后点倍率继续');
}
function checkLetters(){
  const e=S.danger[0];
  if(e){
    if(modalKind==='danger'&&$('#crisis')?.dataset.id===String(e.id))return;
    ++route;hideCtx();
    if(S.era==='oath'){
      const p=citizen(e.pid);const cost=Number(e.cost||0);const can=Number(S.faith||0)>=cost-1e-9;
      openModal(`<div class="earth" id="crisis" data-id="${e.id}"><div class="modal-kicker">第 ${e.day} 日 · 时间静止 · 庇护（第 ${e.count||1} 次）</div><h2>${esc(p?.name||'有人')} 命悬一线</h2>
      <p>若不出手，命运将是「${esc(e.cause)}」。</p>
      <p class="pv-cost">${cost?`庇护需要 <b>${cost}</b> 点信仰（现有 ${Number(S.faith||0).toFixed(1)}）`:'这是第一次庇护，不耗信仰'}</p>
      ${can?'':`<p class="pv-reason">信仰不足（还差 ${(cost-Number(S.faith||0)).toFixed(1)}），你伸不出手。</p>`}
      <p class="hint-small">60 秒内不作决定，或你不在凡间时，视为不救。</p>
      <div class="q-options">
        <button class="q-opt" data-act="rescue" data-id="1" ${can?'':'disabled'}><span class="q-opt-label">庇护${cost?`（花 ${cost} 信仰）`:''}</span><span class="q-opt-hint">金光护住TA，至少守护五日。时间保持暂停。</span></button>
        <button class="q-opt" data-act="rescue" data-id="0"><span class="q-opt-label">不救</span><span class="q-opt-hint">让命运继续。这会记入你的神迹簿。</span></button>
      </div></div>`,{kind:'danger'});
      return;
    }
    openModal(`<div class="earth" id="crisis" data-id="${e.id}"><div class="modal-kicker">第 ${e.day} 日 · 时间静止</div><h2>${S.visit?'远方有人':esc(citizen(e.pid)?.name||'有人')} 命悬一线</h2>
    <p>若不出手，命运将是「${esc(e.cause)}」。</p>${choices([[1,'降下护盾','至少守护五日，直到当前灾害过去。时间保持暂停。'],[0,'让命运继续','接受这次死亡。']],'rescue')}</div>`,{kind:'danger'});
    return
  }
  if(modalKind==='danger')closeModal();
  if(S.era==='oath')return;
  const tray=$('#omens');
  for(const node of [...tray.children]){
    if(!S.highlights.some(h=>h.id===+node.dataset.id))node.remove();
  }
  if(!S.visit&&!modalKind){

    for(const h of [...S.highlights].sort((a,b)=>Number(!!b.urgent)-Number(!!a.urgent))){
      if(tray.childElementCount>=2)break;
      if(shownEvents.has(h.id))continue;
      shownEvents.add(h.id);
      const b=document.createElement('button');
      b.dataset.act='readHighlight';b.dataset.id=h.id;
      b.innerHTML='<small>'+(h.urgent?'危局':'人物志')+'　·　第 '+h.day+' 日</small><strong>'+esc(citizen(h.pid)?.name||'佚名')+'</strong>'+esc(h.text)+'<small>查看事迹　›</small>';
      tray.append(b);
      setTimeout(async()=>{
        if(!b.isConnected)return;
        b.remove();
        try{applyState(await post('story',{op:'seen',id:h.id}))}catch{}
      },30000);
    }
  }
  const l=S.letters.at(-1);
  if(l&&l.id>lastLetter&&!S.visit){
    lastLetter=l.id;
    if(!S.silent&&citizen(l.pid)?.watched)toast(citizen(l.pid)?.name+' · '+l.text+'（查看祈愿）')
  }
}
async function story(op,b,done){
  try{const res=await post('story',{op,...b});closeModal();applyState(res);if(!res.danger.length&&done)done()}catch{}
}
Object.assign(ACTIONS,{
  readHighlight(el){const h=S.highlights.find(x=>x.id===+el.dataset.id);if(h)openHighlight(h)},
  dismissEvent(el){story('guide',{id:+el.dataset.id})},
  rescue(el){story('rescue',{id:S.danger[0].id,save:!!+el.dataset.id},()=>toast('已暂停，选择倍率继续。'))},
  async observe(el){
    const id=el.dataset.id;
    try{const res=await post('watch',{id,aware:!!el.dataset.aware});closeModal();applyState(res);selectPerson(id)}catch{}
  },
  guide(el){
    const d=el.dataset;
    story('guide',{id:+d.id,punish:!!d.punish,pick:d.pick},showPrayers)
  },
  shapeHere(el){startIntent({action:'terraform',tile:[ctxInfo.x,ctxInfo.y],shape:el.dataset.id})},
  disasterHere(el){startIntent({action:'disaster',disaster:el.dataset.id})},
  createHere(el){story('build',{kind:el.dataset.id,pos:[ctxInfo.x,ctxInfo.y],wonder:true})},
  animalInfo(el){inspectAnimal(el.dataset.id)
  },
  forget(el){story('forget',{id:el.dataset.id,idea:+el.dataset.idea})}
})
function openSite(a){
  pauseWorld();
  const k=a.kind,reading=a.hp&&['教堂','图书馆'].includes(k);
  panel((a.wonder?'奇观 · ':'')+k,`<p>${a.status} · 耐久 ${a.hp} · ${S.town.effect[k]}</p>`+
    (reading?'<canvas id="room" width="180" height="66"></canvas>'+ (choices(S.town.books.map((b,i)=>[i,b.title,b.author+' 著',b.kind]).filter(b=>b[3]===k).reverse(),'book')||'尚无人动笔。'):''));
  if(!reading)return;
  const g=$('#room').getContext('2d');
  const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h)};
  rect(0,0,180,66,'#292130');
  for(let j=0;j<6;j++)for(let i=0;i<13;i++)rect(i*15-7*(j%2),j*6,14,5,'#504050');
  for(let j=0;j<6;j++)rect(0,36+j*5,180,4,j%2?'#67423b':'#724c40');
  rect(73,36,34,30,'#a34539');rect(75,36,30,30,'#762d38');
  for(const x of [33,84,135]){
    rect(x,6,12,21,'#382c32');rect(x+2,4,8,20,'#f1b563');rect(x+1,8,10,16,'#ffda8b');rect(x+5,4,2,21,'#75483c');rect(x,13,12,2,'#75483c')
  }
  for(const x of [5,112]){
    if(k==='图书馆')for(let y=12;y<40;y+=9){
      rect(x,y,63,10,'#32252a');rect(x,y+8,63,2,'#b77948');
      for(let i=2;i<62;i+=3)rect(x+i,y+1+i%3,2,7-i%3,['#6f9394','#d79846','#934835','#8b6943'][(i+y)%4])
    }
    for(let y=k==='教堂'?37:48;y<65;y+=11){
      rect(x,y,62,7,'#3d2427');rect(x,y,62,2,'#cf8c52');rect(x+2,y+2,58,3,'#925437')
    }
  }
  rect(80,31,20,8,'#af6741');rect(84,29,12,3,'#fff0c2');
  for(const x of [77,102]){rect(x,27,1,7,'#eee5cf');rect(x,24,1,3,'#ffbf46')}
}
Object.assign(ACTIONS,{
  site(el){openSite(S.town.sites.find(a=>a.id===+el.dataset.id))},
  book(el){const b=S.town.books[+el.dataset.id];panel(b.title,`<article class="page">${esc(b.text)}</article><button class="mini-btn" data-id="${el.dataset.id}" data-act="saveBook">抄录为 TXT</button>`,b.author+' 著 · '+b.kind)},
  saveBook(el){const b=S.town.books[+el.dataset.id],a=document.createElement('a');a.href=URL.createObjectURL(new Blob([b.title+'　'+b.author+'\n\n'+b.text],{type:'text/plain;charset=utf-8'}));a.download=b.title+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}
});
let atlasImage,atlasMap,atlasSeason;
function terrainPalette(){
  const sample=document.createElement('canvas');
  sample.width=T*4;sample.height=T;
  const pen=sample.getContext('2d',{willReadFrequently:true});
  return Array.from({length:14},(_,type)=>{
    pen.fillStyle=C.grass;pen.fillRect(0,0,T*4,T);
    for(let x=0;x<4;x++)drawTile(pen,x,0,type,0);
    const data=pen.getImageData(0,0,T*4,T).data;
    const rgb=[0,0,0];
    for(let n=0;n<data.length;n+=4)for(let k=0;k<3;k++)rgb[k]+=data[n+k];
    return rgb.map(v=>Math.round(v*4/data.length))
  })
}
function atlas(g,tiles){
  if(atlasMap!==tiles||atlasSeason!==S.legacy?.season){
    atlasSeason=S.legacy?.season;
    atlasMap=tiles;atlasImage=document.createElement('canvas');atlasImage.width=MW;atlasImage.height=MH;
    const a=atlasImage.getContext('2d'),im=a.createImageData(MW,MH);
    const colors=terrainPalette();
    for(let y=0;y<MH;y++)for(let x=0;x<MW;x++){
      const c=colors[tiles[y][x]],i=(y*MW+x)*4,v=(x*37+y*53+x*y)%19-9;
      im.data[i]=c[0]+v;im.data[i+1]=c[1]+v;im.data[i+2]=c[2]+v;im.data[i+3]=255
    }
    a.putImageData(im,0,0)
  }
  g.imageSmoothingEnabled=false;g.drawImage(atlasImage,0,0,MW*T,MH*T);
  for(const a of S.wild.animals.filter(a=>a.species)){
    const u=(a.flying?7:3)/cam.z;
    g.fillStyle='#34283b';g.fillRect(a.x*T-1/cam.z,a.y*T-1/cam.z,u+2/cam.z,u+2/cam.z);
    g.fillStyle=S.wild.raiders.includes(a.id)?'#ff4538':a.flying?'#ffdf79':'#d2fcff';g.fillRect(a.x*T,a.y*T,u,u)
  }
  g.fillStyle='#8e3b33';for(const a of S.town.sites)g.fillRect(a.x*T,a.y*T,T,T);
  g.font='bold '+16/cam.z+'px serif';g.textAlign='center';g.lineWidth=4/cam.z;
  for(const [name,[x,y]] of Object.entries(S.map.centres||{'河湾':CAMP})){
    const label=(x===CAMP[0]&&y===CAMP[1]?'◆ ':'')+name;
    g.strokeStyle='#142023cc';g.fillStyle='#fff0c6';g.strokeText(label,x*T,y*T);g.fillText(label,x*T,y*T)
  }
}
function drawVillage(g){
  const r=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h)};
  drawFauna(g,r);
  for(const [mx,my,left] of S.wild.rocks){
  if(!left){r(mx*T+6,my*T+14,19,6,'#665743');continue}
  g.save();g.translate(mx*T+16,my*T+16);g.scale(left>12?1:left>6?.78:.56,left>12?1:left>6?.78:.56);g.translate(-16,-16);
  for(let i=0;i<6;i++){let x=i*4,y=12+(i-3)**2;r(x,y,9,10,'#4a4350');r(x,y,7,6,'#93939a');r(x+2,y+1,3,2,'#e3ad69')}
  g.restore()}
  for(const a of S.town.sites){
    if(a.kind==='木桥'&&a.hp){
      for(const [i,j] of a.cells){
        for(let x=0;x<T;x+=8){r(i*T+x,j*T+4,8,24,'#633f30');r(i*T+x,j*T+5,7,20,'#cb925b')}
        for(const y of [2,24]){r(i*T,j*T+y,T,3,'#754832');r(i*T+2,j*T+y-4,4,8,'#4f3027')}
      }
      continue
    }
    const x=a.x*T,y=a.y*T;
    r(x-4,y+18,43,13,'#3b34294a');
    if(!a.hp){if(a.status==='在建')for(let j=0;j<Math.max(1,6-Math.ceil((a.due-S.day)/2));j++)r(x,y+24-j*4,32,3,'#bd8e5a');for(let i=0;i<3;i++)r(x+4+i*11,y,3,28,'#715036');r(x,y+9,32,3,'#cca471');continue}
    const holy=a.kind==='教堂',book=a.kind==='图书馆';
    const roof=holy?'#50648a':book?'#36766a':a.kind==='工坊'?'#64556b':'#aa5039';
    r(x-2,y,36,28,'#54342c');r(x,y+3,32,22,'#deb577');r(x+21,y-17,6,19,'#6a4943');
    if(holy){r(x+10,y-32,12,27,'#ecd597');r(x+13,y-26,6,9,'#67473b');r(x+8,y-35,16,4,roof);r(x+13,y-41,6,7,roof)}
    for(let j=0;j<7;j++){
      r(x+3*j-5,y+3-3*j,42-j*6,4,'#513237');r(x+3*j-4,y+2-3*j,40-j*6,3,roof);
      for(let u=j%2;u<5-j*.75;u++)r(x+3*j-4+u*7,y+2-3*j,3,1,'#f1be794d')
    }
    for(const u of [2,23]){r(x+u,y+10,7,10,'#553632');r(x+u+1,y+11,5,6,'#ffdc73');r(x+u+3,y+10,1,8,'#784634')}
    r(x+11,y+12,10,15,'#5c3a31');r(x+12,y+14,7,12,'#875039');r(x+17,y+19,2,2,'#efd28a');
    if(a.wonder){g.fillStyle='#ffe189';g.font='bold 17px serif';g.fillText('✦',x+24,y-18)}
  }
}
let bioTab={},quietBubbles=false;
const stockNames=['人口','粮','木','石','铁','肉'];
function stocks(){return [S.people.filter(p=>p.alive).length,Math.floor(S.stockpile),S.town.wood,S.town.stone,S.town.iron,S.wild.meat]}
function resources(){
 const old=S.wild.trend.filter(a=>a[0]<=S.day-30).at(-1);
 return '<button class="ledger" data-act="ledger" title="查看库存、近30日净变化与元素">'+stocks().map((n,i)=>{
 const diff=old?n-old[i+1]:0;
 return '<span>'+stockNames[i]+' <b>'+n+'</b>'+(diff?'<small style="color:'+(diff>0?'#a5ddb3':'#ffa589')+'">'+(diff>0?'+':'')+diff+'</small>':'')+'</span>'
 }).join('')+'</button>'
}
function drawFauna(g,r){
 const z=S.wild;
 for(const [x,y] of z.stumps){r(x*T+9,y*T+15,14,9,'#704531');r(x*T+8,y*T+14,16,4,'#d3a26c')}
 for(const [x,y] of z.flames||[]){
   r(x*T+3,y*T+9,22,21,'#f35622bc');r(x*T+8,y*T+4,12,23,'#ffbb32');r(x*T+12,y*T+16,6,12,'#fff2b0')
 }
 if(S.town.worker?.route.length===0){
    const [x,y]=S.town.mine,angle=Math.sin(performance.now()/85);
    g.save();g.translate(x*T+16,y*T+17);g.rotate(angle);r(-2,-21,4,23,'#80552b');r(-10,-23,20,5,'#dae1ed');g.restore()
 }
 for(const c of Object.values(z.clans||{})){
   if(S.visit||!c.home||!z.animals.some(a=>a.id===c.chief))continue;
   g.save();g.translate(c.home[0]*T,c.home[1]*T);
   const hue=c.war?'#ff785f':c.trust>=2?'#8de3cd':'#f2ce83';
   r(-2,20,36,8,'#17283166');r(4,9,23,16,'#684939');r(11,14,8,11,'#302c32');
   for(let i=0;i<5;i++)r(12-i*3,-3+i*3,7+i*6,3,i===4?'#62442b':hue);
   r(26,-11,2,34,'#503c2c');r(28,-11,12,8,hue);
   for(let i=0;i<c.level;i++)r(29+i*3,-9,2,4,'#2a3837');
   g.restore()
 }
 const now=performance.now();
 for(const [uid,pos] of Object.entries(z.motes||{})){
   const col=({水:'#71dcff',火:'#ff8548',土:'#efc074',雷:'#c1a3ff',风:'#93f4c2'})[uid[0]]||'#fff';
   const bob=Math.sin(now/380+(pos[0]+pos[1]))*2.5;
   g.save();g.translate(pos[0]*T+15,pos[1]*T+15+bob);
   g.globalAlpha=.22+Math.sin(now/300+pos[0])*.06;g.fillStyle=col;g.beginPath();g.arc(0,0,17,0,Math.PI*2);g.fill();
   g.globalAlpha=1;g.fillStyle=col;g.beginPath();g.arc(0,0,6.5,0,Math.PI*2);g.fill();
   g.fillStyle='#ffffffdd';g.fillRect(-1.5,-1.5,3,3);g.restore();
 }
 const animals=z.animals.concat(Array.from({length:z.herd},(_,i)=>({kind:'羊',x:CAMP[0]-2+i%3,y:CAMP[1]+3+Math.floor(i/3)})));
 drawAnimals(g,r,z,animals)
}
function drawAnimals(g,r,z,animals,portrait=false){
 const PAL={火:['#ffb36b','#b8421f'],水:['#8fe6ff','#2f6f95'],风:['#9df3cf','#2f7a63'],土:['#f2d79a','#8a6a3d'],雷:['#d9c1ff','#5a4490']};
 for(const a of animals){
  const kind=a.kind||'',sheep=kind==='羊',deer=kind.includes('鹿'),magic=Object.values(z.spirits).includes(a.id);
  const flying=!!a.flying,whale=kind.includes('鲸'),fish=kind.includes('鲤'),aquatic=whale||fish,winged=flying&&!aquatic;
  const fur=sheep?'#f4edd3':kind.includes('鹿')?'#c49357':kind.includes('麒麟')?'#8fe0d0':kind.includes('狐')?'#e67437':kind.includes('风狼')?'#aab4c2':kind.includes('雷狼')||kind.includes('雷兽')?'#8f86b8':kind.includes('岩羊')?'#c2bbab':kind.includes('磐岳')?'#9a8f7d':kind.includes('泽岳')||kind.includes('巨龟')?'#6f9a7a':kind.includes('熔岩')?'#c2502a':kind.includes('炎雷')?'#b04a6b':kind.includes('岚岩')?'#9aa58d':kind.includes('震岳')?'#8a7fa8':magic?'#dffaff':'#717485';
  let ax=a.x,ay=a.y;
  const an=a.id?faunaAnim[a.id]:null;
  if(!portrait&&an){const k=Math.min(1,(performance.now()-an.t0)/420),e=k*k*(3-2*k);ax=an.fx+(an.tx-an.fx)*e;ay=an.fy+(an.ty-an.fy)*e;if(k>=1)delete faunaAnim[a.id]}
  g.save();g.translate(ax*T,ay*T);
  if(!portrait && selectedAnimal===a.id){
    g.strokeStyle='#ffdf92';g.lineWidth=2;g.beginPath();g.arc(16,12,25,0,Math.PI*2);g.stroke()
  }
  if(magic){
    const color={水:'#71dcff',火:'#ff8548',土:'#efc074',雷:'#c1a3ff',风:'#93f4c2'}[a.element];
    g.strokeStyle=color;g.lineWidth=2;g.beginPath();g.ellipse(15,25,17,7,0,0,Math.PI*2);g.stroke();
    if(z.clans?.[a.pack]?.arts.length){r(14,-12,3,9,color);r(11,-9,9,3,color)}
  }
  if(!portrait&&!S.visit&&a.mind&&z.clans?.[a.pack]?.chief===a.id){
    g.save();g.font='bold 12px sans-serif';g.textAlign='center';g.lineWidth=3;
    g.strokeStyle='#182520';g.fillStyle='#ffe3a2';
    const y=flying?-36:-18;
    g.strokeText(a.mind.name,15,y);g.fillText(a.mind.name,15,y);g.restore()
  }
  if(a.hp<a.maxHp){r(4,-7,24,3,'#472625');r(4,-7,Math.ceil(24*a.hp/a.maxHp),3,'#df7554')}
  if(a.vengeance||z.raiders.includes(a.id)){r(14,-15,4,8,'#f34');r(14,-5,4,3,'#f34')}
  if(aquatic){
    const pal=PAL[a.element]||PAL.水,big=whale?(a.strength>=5?1.55:1.15):(a.strength>=3?1.15:0.85);
    r(-8,22,48,7,'#16263544');g.translate(14,12);g.scale(big,big);g.translate(-14,-12);
    g.translate(0,Math.sin(performance.now()/420+(a.id?a.id.length:0))*2);
    r(-2,6,30,16,pal[1]);r(2,2,24,12,pal[0]);r(22,-2,10,12,pal[1]);r(4,18,18,5,pal[0]);
    r(-8,8,8,5,pal[1]);r(-12,4,6,6,pal[1]);r(-12,14,6,5,pal[1]);
    r(8,8,3,3,'#13202a');r(26,12,2,12,pal[0]);r(14,0,2,5,pal[0]);
    if(whale){r(12,4,5,4,pal[0])}
    else {r(0,10,4,4,pal[0]);r(2,16,6,3,pal[0]);r(16,5,7,3,pal[0])}
    if(magic){g.shadowBlur=12;g.shadowColor=pal[0];r(12,4,5,4,pal[0])}
    g.restore();continue
  }
  if(winged){
    const pal=PAL[a.element]||PAL.风,blue=a.kind==='巨鸟'||a.element==='风'||a.element==='雷';
    const isBird=/鸟|隼|鹏|枭|凤凰|鸢/.test(kind);
    const wing=isBird?pal[0]:(blue?'#d6ecfb':'#4d7969'),edge=isBird?pal[1]:(blue?'#515687':'#28384a');
    r(-5,21,45,7,'#16263550');g.translate(0,-14+Math.sin(performance.now()/300)*3);
    for(const side of [-1,1]){
      g.save();g.translate(12,13);g.scale(side,1);g.rotate(.35*Math.sin(performance.now()/180));
      for(let j=0;j<7;j++){r(j*5,-j*3,6,22-j,edge);r(j*5,-j*3,5,17-j,wing)}
      g.restore()
    }
    r(5,2,15,29,edge);r(8,1,10,26,wing);r(9,-6,9,9,wing);r(11,-10,5,5,isBird?'#f3ab37':pal[0]);
    if(!isBird)for(let j=0;j<6;j++)r(10+j*2,26+j*4,7-j,5,edge);
    if(magic){g.shadowBlur=12;g.shadowColor=pal[0];r(12,6,6,5,pal[0])}
    g.restore();continue
  }
  if(a.strength>=5)g.scale(1.55,1.55);else if(a.strength>=3)g.scale(1.4,1.4);
  if(magic){g.shadowBlur=12;g.shadowColor=({火:'#ff693a',水:'#66ecff',风:'#94ffaa',土:'#ffc858',雷:'#d59bff'})[a.id[0]];r(12,0,6,5,g.shadowColor)}
  r(4,23,24,4,'#14271855');r(7,17,3,8,'#493934');r(18,17,3,8,'#493934');
  r(5,12,17,9,fur);r(19,8,8,9,sheep||kind.includes('岩羊')?'#65564b':fur);r(24,10,2,2,'#241e21');
  r(18,5,3,4,fur);r(3,10,4,5,fur);
  if(deer){r(20,2,2,7,'#674735');r(16,4,5,2,'#674735');r(10,14,3,2,'#ffe9bf')}
  else if(sheep)r(7,9,11,4,fur);
  else if(kind.includes('岩羊')){r(17,4,3,5,'#6f6657');r(22,4,3,5,'#6f6657');r(0,9,5,4,fur)}
  else if(kind.includes('狐')){r(16,3,3,5,fur);r(21,3,3,5,fur);r(0,8,6,6,fur);r(2,13,4,3,'#f6d9b8');if(kind.includes('九尾')){r(-4,4,4,8,'#ffb36b');r(-6,8,4,7,'#ffcf8a')}}
  else if(kind.includes('麒麟')){r(18,2,2,6,'#e8f7c9');r(23,3,2,5,'#e8f7c9');r(0,7,5,5,'#d8f4e6')}
  else if(kind.includes('狼')){r(17,3,3,5,fur);r(22,3,3,5,fur);r(1,10,4,4,fur);r(22,11,2,2,'#ffe9bf')}
  else r(0,8,4,5,fur);
  g.restore()
 }
}
document.addEventListener('keydown',e=>{
 if(e.key==='Tab'&&S?.started&&!S.visit&&!e.target.matches('input,textarea,select')&&!document.querySelector('.modal')){
 e.preventDefault();document.body.classList.toggle('observeOnly')}
});
Object.assign(ACTIONS,{
 resumeView(){document.body.classList.remove("observeOnly")},
 bioTab(el){
   const {id,v}=el.dataset;
   if(twistPick)return;
   bioTab=bioTab.id===id&&bioTab.name===v?{}:{id,name:v};
   updateCard()
 },
 ore(){const {x,y}=ctxInfo;hideCtx();story('ore',{x,y},()=>toast('岩层隆起，矿脉显露。'))},
 focusList(){
   pauseWorld();
   const rows=S.people.filter(p=>p.watched).sort((a,b)=>Number(!!b.prayer)-Number(!!a.prayer)).map(p=>
     '<div class="deputy"><button class="path soul" data-act="openPersonFromModal" data-id="'+p.id+'">'+portrait(p)+'<span>'+esc(p.name)+' · '+esc(p.job)+'<small>'+esc(p.alive?(p.prayer?'正在向你祈愿':p.activity):p.epitaph)+'</small></span></button>'+
     '</div>');
   panel('特别关注',rows.join('')||'注视一位居民，即可在这里找到对方。','点击画像查看人物')
 },
 relics(){
  pauseWorld();
  const z=S.wild, items=Object.entries(z.spirits), live=S.people.filter(p=>p.alive);
  const options=live.map(p=>`<option value="${esc(p.id)}">${esc(p.name)} · ${p.pathElement||'未定系'}</option>`).join('');
  const graves=S.people.filter(p=>!p.alive&&items.some(([,v])=>v===p.id));
  const boxes=[...new Set(items.map(([,v])=>v).filter(v=>v?.startsWith('vault:')))];
  const overview='<h3>元素守恒 · 共 '+Object.keys(z.spirits).length+' 份</h3><p>同系 1 / 3 / 5 份升阶。每份让祷告多停留两日，关注者仍然优先。</p>'+[...'火水风土雷'].map((k,i)=>{
 const entries=Object.entries(z.spirits).filter(([id])=>id.startsWith(k));
 const people=S.people.filter(p=>entries.some(([,v])=>p.id===v));
 const wild=entries.filter(([,v])=>z.animals.some(a=>a.id===v)).length;
 return '<p><b>'+k+' · 野外 '+wild+'/'+entries.length+'</b>　'+['生火 → 冶炼 → 火海','引水增粮 → 润泽 → 唤雨','御风 → 疾行 → 飞行','岩甲 → 采矿筑山 → 点石成金','电能 → 短距闪现 → 长距闪现'][i]+'<br>'+people.map(p=>esc(p.name)+(p.alive?'':'（随葬）')+' × '+entries.filter(([,v])=>v===p.id).length).join('、')+'</p>'
 }).join('')+'';
  panel('超凡 · 遗匣',overview+`<p>时间会磨损意志，却不会磨损超凡。分开承接会撕裂残志。无人知晓匣中还剩多少旧念。</p>
  <h3>随葬特性</h3>${graves.map(p=>`<button class="path" data-act="relicGrave" data-id="${esc(p.id)}">封存 · ${esc(p.name)}（${items.filter(([,v])=>v===p.id).length} 份）</button>`).join('')||'暂无'}
  <h3>封存中的遗匣</h3>${boxes.map((v,i)=>`<fieldset><legend>遗匣 ${i+1} · ${z.sealedDay?.[v]!=null?'已封存 '+(S.day-z.sealedDay[v])+' 日':'年代不详'}</legend>
  ${items.filter(([,o])=>o===v).map(([k])=>`<label><input type="checkbox" value="${esc(k)}" checked> ${esc(k)}　</label>`).join('')}
  <p><select>${options}</select></p><button class="path" data-act="relicOpen" data-id="${esc(v)}">将勾选的特性交给此人</button></fieldset>`).join('')||'尚无遗匣。可封存随葬特性。'}`,'一年六十日 · 启封后立即吸收')
 },
 relicGrave(el){story('relic',{mode:'grave',owner:el.dataset.id},ACTIONS.relics)},
 relicOpen(el){
  const box=el.closest('fieldset'),keys=[...box.querySelectorAll('input:checked')].map(e=>e.value);
  if(!keys.length)return toast('请勾选特性');
  story('relic',{mode:'open',owner:el.dataset.id,target:box.querySelector('select').value,keys},ACTIONS.relics)
 },
 ledger(){
 pauseWorld();const z=S.wild;
 const a=S.legacy;
 const book=a?.season?'<h3>'+a.season+' · 余粮可食 '+a.days+' 日</h3><p>在世 '+S.people.filter(p=>p.alive).length+' 人 · 历代 '+S.people.length+' 人 · 其中未满十六岁 '+S.people.filter(p=>p.alive&&p.isChild).length+' 人</p><p>仓容 '+a.capacity+' 份 · 粮窖 '+a.stores+' 座 · 超出部分露天存放，腐败加快。</p><p>本季采集 +'+a.gather+'　消耗 −'+a.eaten+'　腐败 −'+a.loss+'<br>耕田 '+a.fields.length+' 块 · 最近秋收 '+a.harvest+' 份</p><details><summary>氏族记事与田契</summary>'+a.fields.map(f=>'<p>田 ('+f.x+','+f.y+') · '+esc(S.people.find(p=>p.id===f.owner)?.name||'无主')+' · 地力 '+f.soil+' · '+(f.sown?'在田':'休耕')+'</p>').join('')+a.log.slice().reverse().map(t=>'<p>'+esc(t)+'</p>').join('')+'</details>':'';
 panel('河湾账簿',book+stocks().map((n,i)=>{
 const data=z.trend.map(row=>row[i+1]).concat(n),max=Math.max(1,...data),min=Math.min(...data);
 const line=data.map((v,j)=>j*208/Math.max(1,data.length-1)+','+(31-28*(v-min)/Math.max(1,max-min))).join(' ');
 return '<div class="stockline">'+stockNames[i]+' '+n+'<svg viewBox="0 0 210 34" width="210"><polyline points="'+line+'" stroke="#936027" stroke-width="2" fill="none"/></svg>'+min+' – '+max+'</div>'
 }).join('')+'<p>圈养羊 '+z.herd+' · 野外动物 '+z.animals.length+' · '+['口耳相传','刻字记事','书馆传习'][z.script]+'</p><h3>兽群与村庄</h3><p>金 '+z.gold+' · '+(z.bows?'已制铁弩，可对空':'尚无铁弩，无法狩猎飞兽')+' · 木矛 '+(z.spears||0)+' · 围攻者 '+z.raiders.length+'</p><p>每人每十日需一份肉，超过三十日缺肉会减产，患病时死亡风险加倍。</p>'+(z.lesson?'<p>第 '+z.lesson.day+' 日的教训 · '+esc(z.lesson.text)+'</p>':'')+z.animals.filter(a=>a.strength>1).sort((a,b)=>b.strength-a.strength).slice(0,8).map(a=>'<div>'+esc(a.kind)+' · '+a.strength+' 份 · ('+a.x+', '+a.y+')</div>').join('')+z.log.slice(-12).reverse().map(([d,m])=>'<div>第 '+d+' 日　'+esc(m)+'</div>').join(''),'第 '+(z.trend[0]?.[0]||S.day)+' – '+S.day+' 日 · 各项独立刻度')
 },
 packs(){
   pauseWorld();
   const z=S.wild, clans=z.clans||{};
   const info={水:'共疗 · 每季为受伤同族恢复一点生命；族人引水增粮、润泽病患、高阶唤雨',火:'合猎 · 五格内有同族时伤害增加一点',风:'巡游 · 追猎时多走一步',土:'筑巢 · 兽群争斗时减伤一点，至少受到一点伤害',雷:'疾袭 · 主动出击时胜算提高'};
   const records=Object.entries(clans).filter(([,c])=>c.name).sort((a,b)=>Number(!!b[1].war)-Number(!!a[1].war)).map(([id,c])=>{
     const kin=z.animals.filter(a=>a.pack===id), chief=kin.find(a=>a.id===c.chief), m=chief?.mind;
     const state=!kin.length?'消亡':c.war?'交战':c.peace>S.day?'休战':c.policy;
     const rel=c.relations, clamp=n=>Math.max(-10,Math.min(10,n));
     const ties=!rel?.known?'未相遇 · 双方尚不知晓彼此':(rel.first?'第 '+rel.first+' 日初遇':'往来始于旧历')+
       '　河湾对本部 '+clamp(rel.human+rel.humanBias)+'　本部对河湾 '+clamp(c.trust+rel.beastBias)+
       '<br>传述影响　河湾 '+rel.humanBias+' · 本部 '+rel.beastBias+'　通使 '+rel.envoys+' 次'+
       (c.war?'　'+esc(rel.initiator||'兽族')+'先宣战':c.peace>S.day?'　休战至第 '+c.peace+' 日':rel.pact>S.day?'　盟约至第 '+rel.pact+' 日':'');
     const portrait=m?['好奇','亲和','勇气'].map((t,i)=>t+' '+m.born[i]+' → '+m.traits[i]).join('　'):'';
     const history=c.memory.slice().reverse().map(([d,t])=>'<p>第 '+d+' 日　'+esc(t)+'</p>').join('');
     return '<details class="council" '+(c.war?'open':'')+'><summary>'+esc(c.name)+'　'+esc(c.path)+' · '+esc(state)+'　'+kin.length+' 只</summary>'+
       '<p>族地 ('+c.home.join(', ')+')　'+['营地','粮仓','议事厅','传习所'][c.level]+'　储肉 '+c.stores+'　木材 '+c.timber+'</p>'+
       '<p>开智 '+kin.filter(a=>a.mind).length+' 位　主持者 '+esc(m?.name||'暂缺')+'　'+portrait+'</p>'+
       '<p>'+ties+'</p><p>'+['尚未通言','手势往来','能互致问候'][c.words]+'　成交 '+c.deals+' 次　'+(c.craft?'已学储粮':'')+'</p>'+
       '<p>'+esc(c.reason)+'</p>'+history+'</details>'
   });
   const rows=Object.entries(info).map(([k,v])=>{
     const kin=z.animals.filter(a=>a.species&&a.id.startsWith(k));
     const groups=[...new Set(kin.map(a=>a.pack))].map(id=>{
       const c=clans[id], members=kin.filter(a=>a.pack===id);
       return '<p>'+esc(members[0].species)+' · 第 '+(Number(id.slice(members[0].species.length))+1)+' 群　'+members.length+' 只　'+(members.length<2?'独行':(c?.days||0)+' 日共居')+'　'+(c?.arts.map(t=>info[t].split(' ')[0]).join('、')||'尚在摸索')+'</p>'
     });
     return '<article class="missive"><b>'+k+'　'+v+'</b>'+ (groups.join('')||'<p>已无族群</p>')+'</article>'
   });
   panel('山海兽谱',(records.join('')||'<p>还没有兽族开智。共同生活、聚合与受伤都可能促成觉醒。</p>')+'<h3>五系技艺</h3>'+rows.join(''),'展开族名查看经历与选择 · 金旗为族地，青旗表示友好，红旗表示交战')
 },
 moreWorld(){
 pauseWorld();panel('万象','<div class="realm">'+[['roster','众生'],['civ','文明'],['packs','兽族'],['ledger','资源'],['relics','超凡'],['settings','设置']].map(([act,label])=>'<button data-act="'+act+'">'+label+'</button>').join('')+'</div>')
 },
 skip(){if(S.journey)return post('speed',{value:0}).then(applyState).catch(()=>{});panel('暂离人间',choices([10,50,100].map(n=>[n,'离去 '+n+' 年','关注者遇险时提前返回']),'away'))
 },
 quietMode(){closeModal();document.body.classList.add('observeOnly')},
 bubbleSwitch(){quietBubbles=!quietBubbles;toast(quietBubbles?'已隐藏对白':'已显示对白')},
 observeOnly(){closeModal();document.body.classList.add('observeOnly')},
 away(el){
   el.disabled=true;
   story('away',{years:+el.dataset.id}).finally(()=>el.disabled=false)
 }
})
function elements(id){
 return [...'火水风土雷'].flatMap(k=>{
 const n=Object.entries(S.wild.spirits).filter(([a,b])=>a.startsWith(k)&&b===id).length;
 return n&&citizen(id)?.pathElement!==k?[k+' · 沉寂 × '+n]:n?[k+' · '+(n>=5?'三':n>=3?'二':'一')+'阶 × '+n]:[]
 })
}
