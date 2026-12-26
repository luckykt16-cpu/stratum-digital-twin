'use strict';
const Pulse=(()=>{
 const labels=['Revenue','Costs','Profit'],keys=['revenue','costs','profit'];
 let records=[], filtered=[],cc='',view=null,months=[];
 const pretty=v=>moneyFormatter(cc).format(v);
 const month=m=>new Intl.DateTimeFormat('en',{month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(m+'-01T00:00:00Z'));
 const fmtDay=s=>new Date(s+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
 const money=(v)=>Math.round(v*1e4)/1e4;
 const sum=(data,key)=>money(data.reduce((total,r)=>total+Math.round(r[key]*10000),0)/10000);
 const elBox=(cls,...children)=>{const d=el('div',undefined,cls);d.append(...children);return d};
 function resize(play=false){
  for(const id of ['welcome-art','main-art']){
   if($(id).clientWidth&&(id!=='main-art'||view))TwinArt.paint($(id),id==='main-art'?view:null,play);
  }
 }
 function init(){
  const art=$('main-art');
  function columnAt(event){
   const rect=art.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top;
   return art.columns?.findIndex(c=>Math.abs(x-c.x)<=c.halfWidth&&y>=c.top&&y<=c.bottom)??-1
  }
  art.onpointermove=e=>{art.style.cursor=columnAt(e)>=0?'pointer':''};
  art.onclick=e=>{
   const metric=$('metrics').children[columnAt(e)];
   if(metric){metric.focus({preventScroll:true});metric.click()}
  };
  let frame,width=document.body.clientWidth;
  new ResizeObserver(()=>{
   if(width===document.body.clientWidth)return;
   width=document.body.clientWidth;
   cancelAnimationFrame(frame);
   frame=requestAnimationFrame(()=>resize())
  }).observe(document.body);
  $('upload-start').onclick=()=>$('starter').click();
  $('starter').onchange=()=>readFile();
  $('file-currency').onchange=()=>readFile($('file-currency').value);
  $('cancel-file').onclick=clearImport;
  $('edit-business').onclick=()=>{
   Aurum.closeMenus();$('profile-name').value=$('name').value;
   $('profile-currency').replaceChildren(...Array.from($('currency').options,o=>o.cloneNode(true)));
   $('profile-currency').value=state.business.currency;$('profile-currency').disabled=!!state.monthly.length;
   text('profile-error','');$('profile-dialog').showModal()
  };
  $('dismiss').onclick=()=>$('profile-dialog').close();
  $('business-form').onsubmit=async e=>{e.preventDefault();try{
   await api('profile',{name:$('profile-name').value,currency:$('profile-currency').value});$('profile-dialog').close();await load()
  }catch(e){text('profile-error',e.message)}};
  $('range').onchange=()=>{$('dates').hidden=$('range').value!=='custom';filter()};
  $('range-start').onchange=$('range-end').onchange=()=>filter();
  $('cost-shift').oninput=simulate;$('cost-reset').onclick=()=>{$('cost-shift').value=0;simulate()};
  $('drill-close').onclick=()=>$('drill').close();
  $('drill').onclose=()=>fill('drill-body',[]);
 }
 let ticket=0,ready=null;
 function clearImport(){ticket++;ready=null;$('inspect').hidden=true;$('starter').value='';$('choose-code').hidden=true;$('commit-file').disabled=true;msg('')}
 async function readFile(code=''){
  const file=$('starter').files[0];if(!file)return;
  const t=++ticket;ready=null;if(!code)$('choose-code').hidden=true;$('inspect').hidden=false;$('commit-file').disabled=true;
  text('file-review','Checking '+file.name+'…');fill('column-list',[]);
  try{
   if(file.size>5000000)throw Error('Choose a file under 5 MB.');
   const arr=new Uint8Array(await file.arrayBuffer());let raw='';
   for(let i=0;i<arr.length;i+=8192)raw+=String.fromCharCode(...arr.subarray(i,i+8192));
   if(file.name.toLowerCase().endsWith('.csv')){
    const header=new TextDecoder().decode(arr.slice(0,8192)).split(/\r?\n/)[0].split(',').slice(0,40);
    fill('column-list',header.map(c=>el('span',c.trim().slice(0,80))))
   }
   const payload={filename:file.name,content:btoa(raw),name:state.business.name,currency:code||'',append:true};
   const r=await api('import',payload);if(ticket!==t)return;
   fill('column-list',r.columns.map(c=>el('span',c)));
   text('file-review',file.name+' · '+r.currency+' · '+r.accepted+' valid rows'+(r.rejected?' · Correct '+r.rejected+' rejected rows first. Check row '+r.errors[0].row+'.':''));
   if(r.rejected)return;
   ready={...payload,currency:r.currency,confirm_replace:true};
   $('commit-file').disabled=false;
  }catch(e){
   if(t!==ticket)return;text('file-review',e.message);
   if(/choose a valid iso currency|was selected/i.test(e.message)){
    $('choose-code').hidden=false;$('file-currency').replaceChildren(...Array.from($('currency').options,o=>o.cloneNode(true)));$('file-currency').value=''
   }
  }finally{if(ticket===t)$('inspect').scrollIntoView({block:'nearest'})}
 }
 $('commit-file').onclick=async()=>{
  if(!ready)return;
  $('commit-file').disabled=true;$('upload-start').disabled=$('cancel-file').disabled=true;
  try{await api('import',ready);clearImport();await load();window.scrollTo(0,0)}
  catch(e){text('file-review',e.message);$('commit-file').disabled=false}
  finally{$('upload-start').disabled=$('cancel-file').disabled=false}
 };
 function login(){Skyline.enter()}
 function welcome(){view=null;records=[];filtered=[];months=[];clearImport();TwinArt.paint($('welcome-art'),null,true)}
 function open(s){start(s.source_rows,s.business.currency,s.money_scale)}
 function start(rows,currency,scale){
  cc=currency;view=null;records=rows.map(([date,product,quantity,r,c,e])=>({date,product,quantity,revenue:r/scale,direct:c/scale,expense:e/scale,costs:(c+e)/scale,profit:(r-c-e)/scale}));
  $('range').value='all';$('dates').hidden=true;$('cost-shift').value=0;
  $('range-start').value=records[0].date;$('range-end').value=records.at(-1).date;filter()
 }
 function filter(){
  const mode=$('range').value,end=records.at(-1).date;
  let a=$('range-start').value,b=$('range-end').value;
  $('no-pulse').hidden=true;$('pulse-body').hidden=false;
  if(mode!=='custom'){
   b=end;a=records[0].date;
   if(mode!=='all'){let d=new Date(end.slice(0,7)+'-01T00:00:00Z');d.setUTCMonth(d.getUTCMonth()+1-Number(mode));a=d.toISOString().slice(0,10)}
  }
  filtered=records.filter(r=>r.date>=a&&r.date<=b);
  if(!a||!b||!filtered.length){
   $('pulse-body').hidden=true;$('no-pulse').hidden=false;text('no-pulse',!a||!b||a>b?'Choose a valid date range.':'No records in this period.');text('pulse-period',cc);view=null;return
  }
  const groups=new Map();
  filtered.forEach(r=>{const m=r.date.slice(0,7);if(!groups.has(m))groups.set(m,[]);groups.get(m).push(r)});
  months=[...groups.keys()];
  const first=month(months[0]),last=month(months.at(-1));
  const description=mode==='custom'?fmtDay(a)+' – '+fmtDay(b):first===last?first:first+' – '+last;
  text('pulse-period',description+'   ·   '+cc+'   ·   '+filtered.length+' rows');
  const prev=view;
  view={totals:keys.map(k=>sum(filtered,k)),series:[...groups.values()].map(rows=>keys.map(k=>sum(rows,k))),first,last};
  metrics(prev);bridge();simulate();
  TwinArt.paint($('main-art'),view,true,prev);
  const diff=prev?money(view.totals[2]-prev.totals[2]):0;
  const gaps=months.some((m,i)=>i&&Number(m.slice(0,4))*12+Number(m.slice(5))-Number(months[i-1].slice(0,4))*12-Number(months[i-1].slice(5))!==1);
  const note=months.length===1?'One recorded month. A trend needs at least two.':gaps?'Only recorded months are shown. Missing months are excluded.':'Select a metric to inspect its sources.';
  text('move-note',prev?'Profit '+(diff===0?'unchanged':(diff>0?'up ':'down ')+pretty(Math.abs(diff)))+' from the previous selection. '+note:note)
 }
 function spark(values,k){
  const c=el('canvas');c.width=360;c.height=86;c.setAttribute('aria-hidden','true');
  const g=c.getContext('2d'),hi=Math.max(...values),lo=Math.min(...values);
  const x=i=>5+349*i/(values.length-1),y=v=>hi===lo?43:72-(v-lo)*59/(hi-lo);
  const color=TwinArt.palette[k];g.strokeStyle=color;g.lineWidth=4;g.lineJoin='round';g.beginPath();
  values.forEach((v,i)=>i?g.lineTo(x(i),y(v)):g.moveTo(x(i),y(v)));g.stroke();
  g.lineTo(354,86);g.lineTo(5,86);g.closePath();let grad=g.createLinearGradient(0,0,0,86);grad.addColorStop(0,color+'50');grad.addColorStop(1,color+'00');g.fillStyle=grad;g.fill();
  g.fillStyle=color;g.beginPath();g.arc(354,y(values.at(-1)),5,0,Math.PI*2);g.fill();return c
 }
 function metrics(prev){
  fill('metrics',labels.map((name,i)=>{
   const b=btn('',()=>drill(i),'metric');b.style.setProperty('--key',TwinArt.palette[i]);
   const v=view.totals[i],diff=prev?money(v-prev.totals[i]):0;
   b.setAttribute('aria-haspopup','dialog');if(i===2&&v<0)b.style.setProperty('--key','#f79389');
   const value=el('strong',pretty(v));b.append(elBox('metricname',el('i'),el('span',name),el('span','↗')),value);
   if(diff){const tag=el('small',(diff>0?'+':'−')+pretty(Math.abs(diff))+' vs previous selection',diff*(i===1?-1:1)>0?'gain':'loss');b.append(tag);if(!TwinArt.reduce())value.animate([{opacity:.45,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:430})}
   b.append(months.length>1?spark(view.series.map(s=>s[i]),i):el('small','1 month'));return b
  }))
 }
 function bar(name,value,lo,hi,min,max,tone){
  const track=el('div',undefined,'track'),fill=el('i');track.append(fill);
  fill.style.left=100*(Math.min(lo,hi)-min)/(max-min||1)+'%';fill.style.width=100*Math.abs(hi-lo)/(max-min||1)+'%';fill.style.background=tone;
  return elBox('measure',el('span',name),track,el('b',pretty(value)))
 }
 function paintBars(id,bars){
  const prev=Array.from($(id).querySelectorAll('.track i'),n=>({width:n.style.width,left:n.style.left}));
  fill(id,bars);
  if(!TwinArt.reduce())$(id).querySelectorAll('.track i').forEach((n,i)=>{
   if(prev[i])n.animate([prev[i],{width:n.style.width,left:n.style.left}],{duration:240,easing:'ease-out'})
  })
 }
 function bridge(){
  const [r,c,p]=view.totals,d=sum(filtered,'direct'),e=sum(filtered,'expense'),a=Math.min(0,p),pal=TwinArt.palette;
  text('margin',r?(100*p/r).toFixed(1)+'% margin':'Margin unavailable');
  paintBars('bridge',[bar('Revenue',r,0,r,a,r,pal[0]),bar('Direct costs',-d,r-d,r,a,r,pal[1]),bar('Expenses',-e,p,r-d,a,r,pal[1]),bar('Profit',p,0,p,a,r,p<0?'#f39988':pal[2])])
 }
 function simulate(){
  const rate=Number($('cost-shift').value);
  text('shift-value',(rate>0?'+':'')+rate+'%');
  const [r,c,p]=view.totals,v=money(p-c*rate/100),a=Math.min(0,p,v),z=Math.max(0,p,v);
  paintBars('compare-profit',[bar('Baseline',p,0,p,a,z,'#95a4b7'),bar('Simulated',v,0,v,a,z,TwinArt.palette[2])])
 }
 function drill(i){
  const key=keys[i],box=$('drill-body');box.replaceChildren();
  text('drill-title',labels[i]+' · '+pretty(view.totals[i]));
  box.append(el('p',$('pulse-period').textContent),el('h3','Monthly trend'));
  if(months.length>1){
   box.append(spark(view.series.map(s=>s[i]),i));const list=el('details');list.append(el('summary','Monthly amounts'));months.forEach((m,j)=>list.append(row(month(m),pretty(view.series[j][i]))));box.append(list)
  }else box.append(el('p','A trend needs two or more months.'));
  const products=new Map();
  for(const r of filtered)products.set(r.product,money((products.get(r.product)||0)+r[key]));
  box.append(el('h3','By product or service'));
  if(products.size<2)box.append(el('p','Only one product or service is recorded. No breakdown available.'));
  else{const list=elBox('product-amounts');for(const [p,v] of [...products].sort((a,b)=>b[1]-a[1]))list.append(row(p,pretty(v)));box.append(list)}
  const table=el('table'),head=el('tr');for(const col of ['Date','Product','Units','Revenue','Direct cost','Expense','Profit'])head.append(el('th',col));table.append(head);
  const more=btn('Show more rows',next,'secondary');let offset=0;
  function next(){for(const r of filtered.slice(offset,offset+50)){const tr=el('tr');for(const v of [r.date,r.product,r.quantity,...[r.revenue,r.direct,r.expense,r.profit].map(pretty)])tr.append(el('td',v));table.append(tr)}offset+=50;more.hidden=offset>=filtered.length}
  next();box.append(el('h3','Source rows · '+filtered.length),elBox('scroll',table),more);$('drill').showModal();$('drill').scrollTop=0
 }
 return {init,login,welcome,open,resize}
})();
