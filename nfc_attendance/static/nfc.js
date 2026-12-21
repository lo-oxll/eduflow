const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(p,o={}){
  const h={'Content-Type':'application/json'};
  try{const sc=localStorage.getItem('nfc_school');if(sc)h['X-School-Id']=sc;}catch(e){}
  const r=await fetch(BASE+p,{method:o.method||'GET',headers:h,body:o.body?JSON.stringify(o.body):undefined});
  if(r.status===401&&!location.pathname.endsWith('/login')){location.href=window.NFC_LOGIN_URL||(BASE+'/');return new Promise(()=>{});}
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
  return j;
}
function beep(ok){try{const a=new(window.AudioContext||window.webkitAudioContext)(),o=a.createOscillator(),g=a.createGain();o.connect(g);g.connect(a.destination);o.frequency.value=ok?880:220;g.gain.value=.1;o.start();o.stop(a.currentTime+(ok?.15:.4));}catch(e){}}
function onScan(cb){const es=new EventSource(BASE+'/api/events'+location.search);es.onmessage=e=>cb(JSON.parse(e.data));}
async function refreshStatus(){try{const s=await api('/api/status'),b=$('#rs');b.textContent=s.state==='ready'?'القارئ جاهز':(s.msg||s.state);b.className='badge '+(s.state==='ready'?'ok':'bad');}catch(e){}}
setInterval(refreshStatus,3000);refreshStatus();
function holdEnroll(){
  const p=()=>{if(document.visibilityState==='visible')api('/api/enroll/hold',{method:'POST',body:{}}).catch(()=>{});};
  p();setInterval(p,4000);
}
const _sb=$('#simbtn');if(_sb)_sb.addEventListener('click',()=>simulate());
async function simulate(){const u=$('#simuid').value.trim();if(u)await api('/api/simulate',{method:'POST',body:{uid:u,reader_key:window.SIM_READER||''}});}

(async function schoolPicker(){
  const box=$('#schoolPick');if(!box)return;
  try{
    const list=await api('/api/schools');let cur=null;
    try{cur=localStorage.getItem('nfc_school');}catch(e){}
    box.innerHTML='<option value="">كل المدارس</option>'+list.map(s=>`<option value="${s.id}"${String(s.id)===cur?' selected':''}>${esc(s.name)}${s.enabled?'':' (NFC معطّل)'}</option>`).join('');
    box.onchange=()=>{try{box.value?localStorage.setItem('nfc_school',box.value):localStorage.removeItem('nfc_school');}catch(e){}location.reload();};
  }catch(e){}
})();
