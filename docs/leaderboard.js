function ranked(p,source,selected){
  const ids=p.rows.filter(r=>Object.hasOwn(selected.raw,r.id));
  if(!ids.length)return [];
  const rows=[];
  for(const [i,s] of source.entries()){
    if(s.manual||!!s.plain!==!!selected.plain||!ids.every(r=>Object.hasOwn(s.raw,r.id)))continue;
    let exact=0,valid=0,ms=[];
    for(const row of ids){
      const raw=s.raw[row.id],g=grade(row,raw,p.spec);
      exact+=Number(s.plain?raw.trim()===row.expected.digits:g.status==='Passed');
      valid+=Number(!g.invalid);
      const latency=s.times?.[row.id];
      if(Number.isFinite(latency)&&latency>=0)ms.push(latency);
    }
    rows.push({i,name:s.name,exact,valid,count:ids.length,mean:ms.length===ids.length?ms.reduce((a,b)=>a+b,0)/ms.length:null});
  }
  return rows.sort((a,b)=>b.exact-a.exact);
}
function showRanks(){
  const board=$('rankings');
  board.replaceChildren();
  const rows=ranked(pack,runs,run);
  if(!rows.length){
    board.append(el('p','Import a run or comparison JSON to rank models on this pack.'));return;
  }
  board.append(el('small',(run.plain?'Plain digits':'Structured extraction')+' · '+rows[0].count+' selected cases · Only runs covering every selected ID qualify.'));
  const table=el('table',''),head=el('tr','');
  for(const label of ['Model','Exact','Valid JSON schema','Mean ms'])head.append(el('th',label));
  table.append(head);
  for(const entry of rows){
    const tr=el('tr',''),cell=el('td','');
    cell.append(el('b',entry.name));
    tr.append(cell,el('td',entry.exact+'/'+entry.count+' ('+(100*entry.exact/entry.count).toFixed(0)+'%)'),
      el('td',entry.plain?'—':entry.valid+'/'+entry.count),el('td',entry.mean===null?'—':entry.mean.toFixed(2)));
    table.append(tr);
  }
  board.append(table);
}
