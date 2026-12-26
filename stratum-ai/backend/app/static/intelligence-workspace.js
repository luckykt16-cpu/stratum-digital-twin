'use strict';
const IntelligenceWorkspace=(()=>{
 let current=null,focus='profit',epoch=0;
 const map=$('iw-map'),nodes=$('iw-nodes');
 const keys=['products','revenue','forecast','costs','profit','risk'];
 const scope=()=>$('iw-scope').value||null;
 const scopeLabel=()=>scope()?'Records through '+scope():'All recorded history';
 function format(v,unit){return v==null?'Unavailable':unit==='money'?fmt(v):num(v)}
 function reset(){
  epoch++;current=null;focus='profit';$('iw-scope').replaceChildren(new Option('All recorded history',''),...(state?.monthly||[]).map(m=>new Option('Through '+m.month,m.month)));
  $('iw-content').hidden=true;$('iw-empty').hidden=true;fill('iw-agents',[]);text('iw-status','');text('iw-review-status','Calculated evidence is available without a model.');
  text('iw-chat-scope',scopeLabel()+' · Saved documents are available across periods.');
 }
 async function open(){
  if(current&&current.as_of===scope()){requestAnimationFrame(drawLinks);return}
  const run=++epoch;const cutoff=scope();$('iw-content').hidden=true;$('iw-empty').hidden=true;
  text('iw-status','Reading your saved records…');
  try{
   const r=await api('intelligence-workspace'+(cutoff?'?as_of='+encodeURIComponent(cutoff):''));
   if(run!==epoch)return;current=r;
   text('iw-chat-scope',scopeLabel()+' · Saved documents are available across periods.');
   if(!r.rows){$('iw-empty').hidden=false;text('iw-status','No financial records in this scope.');return}
   text('iw-status',r.period.start+' – '+r.period.end+' · '+r.currency+' · '+num(r.rows)+' rows');
   $('iw-content').hidden=false;render();
  }catch(e){if(run===epoch)text('iw-status',e.message)}
 }
 function askPrompt(q){
  $('question').value=q;$('iw-chat').scrollIntoView({block:'start',behavior:TwinArt.reduce()?'instant':'smooth'});$('question').focus({preventScroll:true})
 }
 function render(){
  fill('iw-nodes',keys.map(key=>{
   const n=current.components.find(c=>c.id===key);
   const b=btn('',()=>select(key),'iw-node');b.dataset.component=key;b.setAttribute('aria-pressed',String(key===focus));
   const cube=el('span',undefined,'iw-cube');cube.setAttribute('aria-hidden','true');cube.append(el('i'),el('i'),el('i'));
   const copy=el('span',undefined,'iw-node-copy');copy.append(el('small',n.label),el('strong',format(n.value,n.unit)));
   b.append(cube,copy);return b
  }));
  select(focus);
  fill('iw-agents',current.agents.map(a=>{
   const article=el('article',undefined,'iw-agent');article.dataset.agent=a.id;
   const heading=el('div',undefined,'iw-agent-heading');const icon=el('span',undefined,'iw-agent-icon');icon.setAttribute('aria-hidden','true');
   const title=el('div');title.append(el('h3',a.role),el('small',a.focus));heading.append(icon,title);
   article.append(heading,el('small',a.kind==='unavailable'?'Insufficient history':a.kind==='estimate'?'Estimate':a.kind==='signal'?'Rule-based signal':'Recorded evidence','iw-evidence-label'),el('p',a.evidence),el('p',a.action,'iw-action'));
   const ai=el('div',undefined,'iw-ai-review');ai.hidden=true;article.append(ai,btn('Ask Copilot ↗',()=>askPrompt(a.prompt),'link iw-ask'));return article
  }));
  text('iw-review-status','Calculated evidence is available without a model.');
  renderTrend();requestAnimationFrame(drawLinks)
 }
 function select(key){
  const n=current?.components.find(c=>c.id===key);if(!n)return;focus=key;
  for(const b of nodes.children)b.setAttribute('aria-pressed',String(b.dataset.component===key));
  const box=el('div',undefined,'iw-inspector-content');box.append(el('small','Selected component'),el('h3',n.label),el('strong',format(n.value,n.unit),'iw-inspector-value'),el('p',n.detail));
  for(const [label,v] of n.facts)box.append(row(label,typeof v==='number'?num(v):v));
  box.append(btn('Ask about '+n.label.toLowerCase()+' ↗',()=>askPrompt(n.prompt),'secondary'));
  fill('iw-inspector',[box]);requestAnimationFrame(drawLinks)
 }
 function drawLinks(){
  if(!current||map.clientWidth<20||!nodes.children.length)return;
  const c=canvasCtx('iw-links');if(!c)return;const {ctx,w,h}=c,rect=map.getBoundingClientRect();
  const point=k=>{const b=nodes.querySelector('[data-component="'+k+'"]').getBoundingClientRect();return [b.left+b.width/2-rect.left,b.top+b.height/2-rect.top]};
  ctx.lineWidth=1.4;
  const lines=[['products','revenue'],['revenue','profit'],['costs','profit'],['revenue','forecast'],['profit','risk']];
  for(const [a,b] of lines){
   const p=point(a),q=point(b),active=a===focus||b===focus;
   ctx.strokeStyle=active?'#6dd8f6':'#8196b355';ctx.setLineDash(a==='profit'&&b==='risk'||b==='forecast'?[5,6]:[]);
   ctx.beginPath();ctx.moveTo(...p);ctx.lineTo(...q);ctx.stroke()
  }ctx.setLineDash([]);
 }
 function renderTrend(){
  const box=$('iw-chart');box.replaceChildren();
  const m=current.monthly;if(m.length<2){box.append(el('p','At least two recorded months are needed for a trend.'));return}
  const c=el('canvas');c.id='iw-trend';c.setAttribute('role','img');c.setAttribute('aria-label','Monthly revenue, total costs and operating profit');box.append(c);
  const detail=el('details');detail.append(el('summary','View exact monthly values'));const table=el('table'),thead=el('thead'),tr=el('tr');
  ['Month','Revenue','Costs','Profit'].forEach(k=>tr.append(el('th',k)));thead.append(tr);table.append(thead);
  const body=el('tbody');m.forEach(r=>{const tr=el('tr');[r.month,fmt(r.revenue),fmt(r.cost+r.expense),fmt(r.profit)].forEach(v=>tr.append(el('td',v)));body.append(tr)});table.append(body);
  const scroll=el('div',undefined,'scroll');scroll.append(table);detail.append(scroll);box.append(detail);
  requestAnimationFrame(drawTrend)
 }
 function drawTrend(){
  if(!$('iw-trend')||!current)return;const m=current.monthly;
  plot('iw-trend',m.map(x=>x.month),[{color:'--iw-rev',values:m.map(x=>x.revenue)},{color:'--iw-cost',values:m.map(x=>x.cost+x.expense)},{color:'--iw-profit',values:m.map(x=>x.profit)}])
 }
 function agentResult(id,content){
  const target=$('iw-agents').querySelector('[data-agent="'+id+'"] .iw-ai-review');if(!target)return;target.hidden=false;target.textContent=content
 }
 $('iw-scope').onchange=()=>{current=null;fill('conversation',[]);open()};
 new ResizeObserver(()=>{drawLinks();drawTrend()}).observe(map);
 return {reset,open,scope,scopeLabel,agents:()=>current?.agents||[],epoch:()=>epoch,agentResult,redraw:()=>{drawLinks();drawTrend()}}
})();
