(function(){
const tg=window.Telegram&&window.Telegram.WebApp;const $=id=>document.getElementById(id);
const st={tok:null,meta:null,cmds:[],key:'',asc:true};
const token=()=>sessionStorage.getItem('wa_t');const setToken=t=>t?sessionStorage.setItem('wa_t',t):sessionStorage.removeItem('wa_t');
const closeApp=()=>{try{if(tg&&tg.close)tg.close();else window.close()}catch(e){}};
const showGate=m=>{const g=$('gate'),p=g&&g.querySelector('p');if(g)g.classList.remove('hidden');if($('main'))$('main').classList.add('hidden');if(p&&m)p.textContent=m};
const showMain=()=>{if($('gate'))$('gate').classList.add('hidden');if($('main'))$('main').classList.remove('hidden')};
async function api(path,opt){opt=opt||{};const h=Object.assign({},opt.headers||{});if(opt.body&&!h['Content-Type'])h['Content-Type']='application/json';const r=await fetch(path,Object.assign({},opt,{headers:h}));if(!r.ok)throw new Error(await r.text()||r.status);const ct=r.headers.get('content-type')||'';return ct.includes('application/json')?r.json():r.text()}
const auth=()=>({Authorization:'Bearer '+st.tok});
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function tabs(){const nav=$('cmdNav');if(!nav)return;nav.innerHTML='';st.cmds.forEach(c=>{const b=document.createElement('button');b.className='nav-btn'+(c.key===st.key?' active':'');b.textContent='/'+c.key;b.onclick=()=>{st.key=c.key;tabs();page()};nav.appendChild(b)})}
function head(t,d,a=''){return `<div class="ph"><div><h2>${esc(t)}</h2><p>${esc(d)}</p></div>${a}</div>`}
function resWrap(){return `<div id="res" class="results"></div>`}
function setRes(rows){const r=$('res');if(!r)return;r.classList.add('show');r.innerHTML=rows.join('')}
function row(ok,t,m,cp=''){return `<div class="item ${ok?'ok':'bad'}"><div class="res-row"><div><div>${esc(t)}</div><div class="mono">${esc(m)}</div></div>${cp?`<button class="cp" data-copy="${esc(cp)}">Copy</button>`:''}</div></div>`}
function bindCopy(){document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.copy||'')}catch(e){}})}
function spin(btn,on,txt){if(!btn)return;btn.disabled=on;btn.textContent=on?'Processing...':txt}
function pills(items,id){return `<div class="row" id="${id}">${items.map((x,i)=>`<button type="button" class="pill ${i===0?'on':''}" data-v="${esc(x.v)}">${esc(x.t)}</button>`).join('')}</div>`}
function onPill(id){const n=$(id);if(!n)return;const get=()=>{const x=n.querySelector('.pill.on');return x?x.dataset.v:''};n.querySelectorAll('.pill').forEach(b=>b.onclick=()=>{n.querySelectorAll('.pill').forEach(x=>x.classList.remove('on'));b.classList.add('on')});return get}

async function renderChecker(c){
  const can=[{v:'single',t:'Single'},{v:'mass',t:'Mass'}].filter(x=>x.v==='single'?c.single:c.mass);
  $('page').innerHTML=head(c.title,'Batch auth validation workflow')+
    `<div class="field"><textarea id="ccs" class="ta mono" placeholder="Paste CCs here or drop a .txt file"></textarea></div>`+
    pills(st.cmds.filter(x=>x.type==='checker').map(x=>({v:x.key,t:x.title})),'gw')+
    pills(can,'md')+
    `<button id="go" class="btn">Check</button>`+resWrap();
  const gw=onPill('gw'),md=onPill('md');$('go').onclick=async()=>{const b=$('go');spin(b,true,'Check');try{const cards=($('ccs').value||'').split(/\n+/).map(x=>x.trim()).filter(Boolean);const r=await api('/api/tools/checker',{method:'POST',headers:auth(),body:JSON.stringify({command:gw(),mode:md(),cards})});setRes([row(true,`Live ${r.summary.live} | Charged ${r.summary.charged} | Dead ${r.summary.dead}`,`Total ${r.summary.total}`),...r.results.map(x=>row(x.status==='LIVE'||x.status==='CHARGED',x.status,`${x.card} | ${x.message}`,x.card))]);bindCopy()}catch(e){setRes([row(false,'Error',e.message)])}spin(b,false,'Check')}
}
async function renderBin(){ $('page').innerHTML=head('BIN Lookup','Lookup bank, country and card type')+`<div class="field"><textarea id="binIn" class="ta mono" placeholder="Paste BINs"></textarea></div><button id="binGo" class="btn">Lookup</button>`+resWrap();$('binGo').onclick=async()=>{const b=$('binGo');spin(b,true,'Lookup');try{const bins=($('binIn').value||'').split(/\s+/).filter(Boolean);const r=await api('/api/tools/bin-loop',{method:'POST',headers:auth(),body:JSON.stringify({bins})});setRes(r.items.map(x=>row(true,x.bin,`${x.bank} | ${x.country} | ${x.brand} ${x.type}`,x.bin)));bindCopy()}catch(e){setRes([row(false,'Error',e.message)])}spin(b,false,'Lookup')}}
async function renderGen(){ $('page').innerHTML=head('CC Generator','Generate from BIN patterns')+`<div class="field"><textarea id="gBin" class="ta mono" placeholder="411111xxxxxx"></textarea></div><div class="field"><input id="gAmt" class="in mono" value="10" placeholder="Amount"/></div><button id="gGo" class="btn">Generate</button>`+resWrap();$('gGo').onclick=async()=>{const b=$('gGo');spin(b,true,'Generate');try{const bins=($('gBin').value||'').split(/\s+/).filter(Boolean);const amount=+($('gAmt').value||10);const r=await api('/api/tools/cc-gen',{method:'POST',headers:auth(),body:JSON.stringify({bins,amount})});const rows=[];r.groups.forEach(g=>g.items.forEach(it=>rows.push(row(true,g.bin,it,it))));setRes(rows);bindCopy()}catch(e){setRes([row(false,'Error',e.message)])}spin(b,false,'Generate')}}
async function renderProxy(){ $('page').innerHTML=head('Proxy Checker','Validate proxy status and speed')+`<div class="field"><textarea id="pxIn" class="ta mono" placeholder="ip:port"></textarea></div><button id="pxGo" class="btn">Check Proxy</button>`+resWrap();$('pxGo').onclick=async()=>{const b=$('pxGo');spin(b,true,'Check Proxy');try{const lines=($('pxIn').value||'').split(/\s+/).filter(Boolean);const out=[];for(const p of lines){const r=await api('/api/tools/proxy-check',{method:'POST',headers:auth(),body:JSON.stringify({proxy:p})});out.push(row(!!r.ok,r.ok?'LIVE':'DEAD',`${p} | ${r.ip||''} | ${r.speed||''}`,p))}setRes(out);bindCopy()}catch(e){setRes([row(false,'Error',e.message)])}spin(b,false,'Check Proxy')}}
async function renderFake(){ $('page').innerHTML=head('Address Generator','Generate by country and fields')+`<div class="field"><input id="fkC" class="in mono" value="US" placeholder="Country code"/></div>`+pills([{v:'name',t:'Name'},{v:'email',t:'Email'},{v:'address',t:'Address'},{v:'city',t:'City'},{v:'state',t:'State'},{v:'zip',t:'ZIP'},{v:'phone',t:'Phone'}],'fkF')+`<button id="fkGo" class="btn">Generate Address</button>`+resWrap();onPill('fkF');$('fkGo').onclick=async()=>{const b=$('fkGo');spin(b,true,'Generate Address');try{const fields={};document.querySelectorAll('#fkF .pill').forEach(x=>fields[x.dataset.v]=x.classList.contains('on'));const r=await api('/api/tools/fake-address-adv',{method:'POST',headers:auth(),body:JSON.stringify({country:($('fkC').value||'US').trim(),fields})});setRes(Object.keys(r).map(k=>row(true,k,String(r[k]),String(r[k]))));bindCopy()}catch(e){setRes([row(false,'Error',e.message)])}spin(b,false,'Generate Address')}}
async function renderManage(){ $('page').innerHTML=head('Manage Proxies','Add, delete and export',{a:''})+`<div class="field"><input id="mpIn" class="in mono" placeholder="ip:port:user:pass"/></div><div class="row"><button id="mpAdd" class="rbtn">Add Proxy</button><button id="mpExp" class="rbtn">Export</button></div><div class="field"><input id="mpSearch" class="in" placeholder="Search proxy..."/></div><div id="pxList"></div>`;const draw=(items,q='')=>{$('pxList').innerHTML=items.filter(x=>!q||x.proxy.toLowerCase().includes(q.toLowerCase())).map(x=>`<div class="item"><div class="res-row"><div class="mono">${esc(x.proxy)}</div><button class="cp" data-del="${x.id}">Delete</button></div></div>`).join('');document.querySelectorAll('[data-del]').forEach(b=>b.onclick=async()=>{await api('/api/tools/proxies',{method:'DELETE',headers:auth(),body:JSON.stringify({id:+b.dataset.del})});await loadManage()})};const loadManage=async()=>{const r=await api('/api/tools/proxies',{headers:auth()});draw(r.items,$('mpSearch').value||'')};$('mpSearch').oninput=()=>loadManage();$('mpAdd').onclick=async()=>{try{await api('/api/tools/proxies',{method:'POST',headers:auth(),body:JSON.stringify({proxy:$('mpIn').value||''})});$('mpIn').value='';await loadManage()}catch(e){let m=e.message||'Error';try{const j=JSON.parse(m);if(j.detail)m=j.detail}catch(_){}alert(m)}};$('mpExp').onclick=async()=>{const r=await api('/api/tools/proxies/export',{headers:auth()});await navigator.clipboard.writeText(r.text||'')};await loadManage()}
async function renderGates(){ $('page').innerHTML=head('Gates','Real command list from DB')+`<div class="gate-head"><span class="gate-badge" id="gtN">0</span></div><div class="row"><input id="gtQ" class="in" placeholder="Search gate..."/><button id="gtS" class="sort-btn">A-Z</button></div><div id="gtL"></div>`;const draw=()=>{const q=($('gtQ').value||'').toLowerCase().trim();let a=st.cmds.filter(x=>x.type==='checker').filter(x=>!q||x.title.toLowerCase().includes(q)||x.key.includes(q));a.sort((x,y)=>st.asc?x.title.localeCompare(y.title):y.title.localeCompare(x.title));$('gtN').textContent=String(a.length);$('gtL').innerHTML=a.map(x=>`<div class="item"><div class="res-row"><div><div>${esc(x.title)}</div><div class="meta mono">/${esc(x.key)} · single ${x.single_cost||0} · mass ${x.mass_cost||0}</div></div><div class="row">${x.single?`<button class="cp" data-run="${x.key}:single">1X</button>`:''}${x.mass?`<button class="cp" data-run="${x.key}:mass">MASS</button>`:''}</div></div></div>`).join('');document.querySelectorAll('[data-run]').forEach(b=>b.onclick=()=>{const [k]=b.dataset.run.split(':');st.key=k;tabs();page()})};$('gtQ').oninput=draw;$('gtS').onclick=()=>{st.asc=!st.asc;$('gtS').textContent=st.asc?'A-Z':'Z-A';draw()};draw()}

async function page(){
  const c=st.cmds.find(x=>x.key===st.key)||st.cmds[0];if(!c)return;
  if(c.type==='checker')return renderChecker(c);
  if(c.key==='bin')return renderBin();
  if(c.key==='gen')return renderGen();
  if(c.key==='proxy')return renderProxy();
  if(c.key==='fake')return renderFake();
  if(c.key==='manage')return renderManage();
  return renderGates();
}

async function boot(){
  if(tg){try{tg.ready();tg.expand()}catch(e){}}
  $('closeBtn').onclick=closeApp;$('openMenu').onclick=renderGates;
  const init=(tg&&tg.initData)||'';if(!init)return showGate('Open this page from Telegram WebApp.');
  st.tok=token();if(!st.tok){const b=await api('/api/bootstrap',{method:'POST',body:JSON.stringify({initData:init})});st.tok=b.token;setToken(st.tok)}
  const m=await api('/api/stats',{headers:auth()});st.meta=m||{};$('appTitle').textContent=m.app_title||'My Ai';document.title=m.app_title||'My Ai';
  let list=[];
  try{
    const c=await api('/api/bot-commands',{headers:auth()});
    list=(c&&c.commands)||[];
  }catch(e){
    const c2=await api('/api/commands',{headers:auth()});
    list=((c2&&c2.commands)||[]).map(x=>({key:x.trigger,type:'checker',title:x.display_name||x.name||x.trigger,desc:'/'+x.trigger,single:x.single,mass:x.mass,single_cost:x.single_cost,mass_cost:x.mass_cost,mass_limit:x.mass_limit}));
  }
  const baseTools=[{key:'bin',type:'tool',title:'BIN Lookup'},{key:'proxy',type:'tool',title:'Proxy Checker'},{key:'gen',type:'tool',title:'CC Generator'},{key:'fake',type:'tool',title:'Address Generator'},{key:'manage',type:'tool',title:'Manage Proxies'}];
  const byKey=new Map();[...list,...baseTools].forEach(x=>{if(x&&x.key)byKey.set(x.key,x)});
  st.cmds=[...byKey.values()];
  if(!st.cmds.length)st.cmds=baseTools;
  st.key=(st.cmds[0]&&st.cmds[0].key)||'bin';
  tabs();await page();showMain();
}
boot().catch(e=>{console.error(e);setToken(null);showGate('Startup failed: '+(e.message||'error'))});
})();
