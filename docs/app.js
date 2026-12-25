'use strict';
const $=id=>document.getElementById(id);
const el=(tag,text,cls='')=>{const node=document.createElement(tag);node.textContent=text;node.className=cls;return node};
const labels={'hinglish-address':['अ','Hinglish addresses','Text'],'indic-digits':['१२','Indic digits','5 scripts'],'bharat-invoice':['₹','Bharat invoices','Hindi & English']};
let data,key,pack,runs,run,current,visible;
const sessions={};
const norm=s=>s.normalize('NFC').trim().replace(/\s+/gu,' ').toLowerCase();
function distance(a,b){
  const ref=Array.from(a);
  let prev=Array.from({length:ref.length+1},(_,i)=>i);
  for(const ch of b){
    const next=[prev[0]+1];
    ref.forEach((c,j)=>next.push(Math.min(prev[j+1]+1,next[j]+1,prev[j]+Number(c!==ch))));
    prev=next;
  }
  return prev[ref.length];
}
function diagnostic(cases,spec){
  let valid=0,covered=0,edits=0,chars=0,plain=0,count=0;
  for(const row of cases){
    if(row.status==='Unscored')continue;
    count++;
    const bare=spec.fields.length===1&&spec.fields[0]==='digits';
    const raw=run.raw[row.id].trim();
    if(bare&&raw===row.expected.digits)plain++;
    if(!row.invalid)valid++;
    else if(!bare||!/^\d+$/.test(raw))continue;
    covered++;
    for(const k of spec.fields){
      edits+=distance(row.expected[k],row.invalid?raw:row.values[k]);
      chars+=Array.from(row.expected[k]).length;
    }
  }
  const cer=chars?(100*edits/chars).toFixed(2)+'%':'N/A';
  return count?'Schema valid '+valid+'/'+count+' · Character error rate '+cer+' · Coverage '+covered+'/'+count+(run.plain?' · Bare digits exact '+plain+'/'+count:''):'';
}
function grade(row,raw,spec){
  if(raw===undefined)return {status:'Unscored',values:{}};
  let values;
  try{
    values=JSON.parse(raw);
    const keys=Object.keys(values);
    const tokens=raw.match(/"(?:\\.|[^"\\])*"\s*:/g)||[];
    if(!values||Array.isArray(values)||typeof values!=='object'||keys.length!==tokens.length||
       keys.length!==spec.fields.length||spec.fields.some(k=>typeof values[k]!=='string'))throw Error();
  }catch{return {status:'Failed',values:{},invalid:true,wrong:spec.fields}}
  const wrong=spec.fields.filter(k=>spec.patterns[k]?values[k]!==row.expected[k]:norm(values[k])!==norm(row.expected[k]));
  return {values,wrong,status:wrong.length?'Failed':'Passed'};
}
function choose(k,index=0){
  key=k;pack=data[k];runs=sessions[k];run=runs[index];
  $('source').replaceChildren(...runs.map((r,i)=>new Option(r.name,i)));$('source').selectedIndex=index;
  for(const b of $('packs').children)b.setAttribute('aria-pressed',b.dataset.key===key);
  $('filter').value='All';$('search').value='';$('list').scrollTop=0;render();
}
function render(id){
  showRanks();
  const cases=pack.rows.map(r=>({...r,...grade(r,run.raw[r.id],pack.spec)}));
  $('metrics').textContent=diagnostic(cases,pack.spec);
  const passed=cases.filter(r=>r.status==='Passed').length;
  const count=cases.filter(r=>r.status!=='Unscored').length;
  $('score').textContent=count?passed+' / '+count+' exact ('+(passed*100/count).toFixed(1)+'%)':'No predictions yet';
  $('detail').textContent=count+' of '+cases.length+' scored';
  $('fill').style.width=(count?100*passed/count:0)+'%';
  const q=norm($('search').value);
  visible=cases.filter(r=>($('filter').value==='All'||$('filter').value===r.status)&&norm([r.id,r.group,r.input,...Object.values(r.expected)].join(' ')).includes(q));
  $('list').replaceChildren(...visible.map((r,i)=>{
    const b=el('button','','item'),top=el('div','','spread');
    top.append(el('b',r.id.toUpperCase(),'id'),el('small',r.status,'tag '+r.status.toLowerCase().slice(0,4)));
    b.append(top,el('span',r.group||r.input));b.onclick=()=>show(i);return b;
  }));
  $('empty').hidden=!!visible.length;$('caseView').hidden=!visible.length;
  if(visible.length)show(Math.max(0,visible.findIndex(r=>r.id===id)));
}
function show(i){
  current=visible[i];
  const r=current;
  Array.from($('list').children).forEach((b,j)=>b.classList.toggle('active',i===j));
  const active=$('list').children[i],box=$('list');
  if(active.offsetTop-box.offsetTop<box.scrollTop||active.offsetTop-box.offsetTop+active.offsetHeight>box.scrollTop+box.clientHeight)box.scrollTop=active.offsetTop-box.offsetTop;
  $('caseTitle').textContent='Case '+r.id.toUpperCase()+(r.group?' · '+r.group:'');
  $('prev').disabled=i===0;$('next').disabled=i===visible.length-1;
  $('sample').textContent=r.input;
  if(r.image){const img=new Image();img.alt=r.input;img.src='data:image/png;base64,'+r.image;$('sample').replaceChildren(img)}
  $('status').textContent=r.invalid?'Invalid JSON or schema':r.status;
  $('body').replaceChildren(...pack.spec.fields.map(k=>{
    const tr=el('tr',''),bad=r.wrong?.includes(k);
    tr.append(el('td',k),el('td',r.expected[k]),el('td',r.values[k]??'—',bad?'fail':''),el('td',!r.wrong?'—':bad?'✕':'✓',bad?'fail':'pass'));return tr;
  }));
  $('note').textContent=r.invalid?'Raw output: '+run.raw[r.id]:pack.spec.instruction;
  $('download').disabled=!Object.keys(run.raw).length;
}
function importReport(report){
  const p=data[report.pack];
  if(!Object.hasOwn(data,report.pack)||report.sha256!==p.digest)throw Error('Pack or version mismatch. Use a report from the current 50-case pack.');
  const incoming=(report.runs||[report]).map(x=>{
    const raw=Object.create(null),times=Object.create(null);
    for(const r of x.results){
      if(!p.rows.some(row=>row.id===r.id)||typeof r.raw!=='string'||Object.hasOwn(raw,r.id))throw Error('Invalid or duplicate prediction.');
      raw[r.id]=r.raw;times[r.id]=r.ms;
    }
    if(!Object.keys(raw).length)throw Error('No predictions in this file.');
    return {times,plain:report.mode==='plain-digits',name:'Imported · '+String(x.model||'run'),raw};
  });
  if(!incoming.length)throw Error('No completed runs in this report.');
  const list=sessions[report.pack],idx=list.length;list.push(...incoming);choose(report.pack,idx);
}
$('importBtn').onclick=()=>$('file').click();
$('file').onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try{if(file.size>10000000)throw Error('File exceeds 10 MB.');importReport(JSON.parse(await file.text()));$('error').textContent=''}
  catch(err){$('error').textContent='Import failed. '+err.message}finally{e.target.value=''}
};
$('source').onchange=()=>choose(key,$('source').selectedIndex);
$('filter').onchange=$('search').oninput=()=>render();
$('prev').onclick=()=>show(visible.indexOf(current)-1);
$('next').onclick=()=>show(visible.indexOf(current)+1);
$('edit').onclick=()=>{
  $('instruction').textContent=pack.spec.instruction+(key==='indic-digits'?' Bare digits count toward character error rate. Strict scoring requires a JSON object with the digits key.':'');
  $('raw').value=run.raw[current.id]??JSON.stringify(Object.fromEntries(pack.spec.fields.map(k=>[k,''])),null,2);
  $('modal').showModal();
};
$('closeBtn').onclick=()=>$('modal').close();
$('apply').onclick=()=>{
  const id=current.id;run=runs.find(r=>r.manual);run.raw[id]=$('raw').value;
  $('source').selectedIndex=runs.indexOf(run);$('filter').value='All';$('modal').close();render(id);
};
$('download').onclick=()=>{
  const results=pack.rows.filter(r=>Object.hasOwn(run.raw,r.id)).map(r=>({id:r.id,raw:run.raw[r.id],ms:run.times?.[r.id],...grade(r,run.raw[r.id],pack.spec)}));
  const blob=new Blob([JSON.stringify({pack:key,sha256:pack.digest,model:run.name,mode:run.plain?'plain-digits':'structured',results},null,2)],{type:'application/json'});
  const a=el('a','');a.href=URL.createObjectURL(blob);a.download=key+'-scores.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
async function init(){
  const response=await fetch('./packs.json');if(!response.ok)throw Error('Pack download failed');
  data=await response.json();
  for(const [k,[glyph,label,caption]] of Object.entries(labels)){
    const p=data[k],b=el('button','','pack'),title=el('div',label);
    title.append(el('small',p.rows.length+' cases · '+caption));b.append(el('span',glyph,'glyph'),title);
    b.dataset.key=k;b.onclick=()=>choose(k);$('packs').append(b);
    sessions[k]=[{name:'Manual predictions',manual:true,raw:Object.create(null)}];
    if(p.rows[0].baseline)sessions[k].unshift({name:'Rule-based baseline',raw:Object.fromEntries(p.rows.map(r=>[r.id,r.baseline]))});
  }
  choose('hinglish-address');
}
init().catch(err=>{$('error').textContent=err.message;$('score').textContent='Reload to retry'});
