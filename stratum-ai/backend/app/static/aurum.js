'use strict';
const Aurum=(()=>{
let paused=storage.get('aurum-paused')==='1';
const drawer=$('drawer'),body=$('drawer-body');
const getMonth=(key,long=false,year=true)=>new Intl.DateTimeFormat('en-US',{month:long?'long':'short',...(year?{year:'numeric'}:{}),timeZone:'UTC'}).format(new Date(key+'-01T00:00:00Z'));
const sum=(rows,key)=>rows.reduce((n,r)=>n+Math.round(r[key]*10000),0)/10000;
const dateIndex=key=>Number(key.slice(0,4))*12+Number(key.slice(5))-1;
const groups=[['more','more-menu'],['account','settings']];
function closeMenus(){
 for(const [trigger,pop] of groups){$(trigger).setAttribute('aria-expanded','false');$(pop).hidden=true}
}
for(const [trigger,pop] of groups){
 $(trigger).onclick=()=>{const open=$(pop).hidden;closeMenus();if(open){$(pop).hidden=false;$(trigger).setAttribute('aria-expanded','true')}};
}
document.addEventListener('click',e=>{if(!e.target.closest('.au-head'))closeMenus()});
document.addEventListener('focusin',e=>{if(!e.target.closest('.au-head'))closeMenus()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const open=groups.find(([id,p])=>!$(p).hidden);if(open){closeMenus();$(open[0]).focus()}}});
function navigate(id){
 closeMenus();if(drawer.open)drawer.close();
 document.querySelector('header').hidden=['overview','copilot'].includes(id);
 $('more').classList.toggle('active',!['overview','simulation','forecast'].includes(id));
 $('new-scenario').hidden=id==='simulation';
 if(id==='overview')requestAnimationFrame(refresh);
}
function refresh(){Pulse.resize()}
function motionLabel(){text('motion',paused?'Enable motion':'Reduce motion');document.body.classList.toggle('still',paused)}
$('motion').onclick=()=>{paused=!paused;storage.set('aurum-paused',paused?'1':'0');motionLabel();refresh()};
motionLabel();
function summary(s){
 const m=s.monthly,d=m.at(-1),prev=m.at(-2);
 if(!prev)return [getMonth(d.month)+' operating profit was ',el('strong',fmt(d.profit)),'. Import another month to compare performance.'];
 const diff=d.profit-prev.profit;
 const crossYear=d.month.slice(0,4)!==prev.month.slice(0,4);
 const causes=[['revenue',d.revenue-prev.revenue],['direct costs',prev.cost-d.cost],['expenses',prev.expense-d.expense]];
 const [key,delta]=causes.sort((a,b)=>Math.sign(diff)*(b[1]-a[1]))[0];
 const up=key==='revenue'?delta>0:delta<0;
 const phrase=(up?'Higher ':'Lower ')+key+' had the largest effect.';
 return [getMonth(d.month,true,crossYear)+' profit '+(diff===0?'held at ':diff>0?'rose ':'fell '),el('strong',fmt(diff===0?d.profit:Math.abs(diff))),' from '+getMonth(prev.month,true,crossYear)+'.'+(diff?' '+phrase:'')];
}
function populate(s){
 Pulse.open(s);
 $('explain').hidden=s.monthly.length<2;
}
function panel(title){
 text('drawer-title',title);body.replaceChildren();if(!drawer.open)drawer.showModal();drawer.scrollTop=0
}
function jump(label,page,cls='secondary'){return btn(label,()=>show(page),cls)}
function drivers(){
 const m=state.monthly,d=m.at(-1),prev=m.at(-2);if(!prev)return;
 panel('Operating profit change');
 const range=getMonth(prev.month)+' to '+getMonth(d.month);
 body.append(el('small',range),el('div',signed(d.profit-prev.profit),'value'),el('p','Each row shows how the change affected profit. Lower costs add to profit.'),
 row('Revenue change',signed(d.revenue-prev.revenue)),row('Direct cost effect',signed(prev.cost-d.cost)),row('Expense effect',signed(prev.expense-d.expense)));
 const box=el('div',undefined,'panel');
 const per=r=>r.quantity?fmt(r.revenue/r.quantity):'N/A';
 box.append(row('Units sold',num(prev.quantity)+' to '+num(d.quantity)),row('Revenue per unit',per(prev)+' to '+per(d)));
 body.append(box,el('p','Rounded values from recorded data. Product mix can change the average revenue per unit.','note'),btn('Run scenario',quick,'secondary'))
}
let viewRequest=0;
async function brief(){
 if(!state)return;
 panel('Intelligence brief');const seq=++viewRequest,s=state,d=s.monthly.at(-1);
 const description=el('p');description.append(...summary(s));
 body.append(el('small',s.business.name+' · '+getMonth(d.month)),el('div',fmt(d.profit),'value'),el('small','Latest monthly profit'),description);
 if(s.monthly.length>=2)body.append(btn('Explain the change',drivers,'link'));
 const forecast=el('div',undefined,'panel');
 forecast.append(el('h3','Demand outlook'),el('p','Checking recorded sales…'));
 const links=el('div',undefined,'actions');links.append(jump('Ask Copilot','copilot','primary'),jump('AI Studio','ai-studio'));
 body.append(forecast,el('p','Based on workspace figures and local models. Forecasts depend on historical patterns.','note'),links);
 try{
  const f=await api(s.monthly.length>=10?'ml-demand?horizon=1':'forecast?metric=quantity&horizon=1');
  if(seq!==viewRequest||s!==state)return;
  const pt=f.points[0];
  forecast.replaceChildren(el('h3','Demand outlook'),el('p',getMonth(pt.month)+' sales are estimated at '+num(pt.estimate)+' units.'),
    row('Selected model',f.model),row('Average error',num(f.mae)+' units'),row('Backtest months',num(f.backtest_points)),jump('View forecasts','forecast','link'));
 }catch(e){forecast.replaceChildren(el('h3','Demand outlook'),el('p',e.message),jump('Open data workspace','data','link'))}
}
function quick(){
 if(!state)return;panel('Run a scenario');const seq=++viewRequest;
 const m=state.monthly.slice(-3),title=m.length===1?getMonth(m[0].month):getMonth(m[0].month)+' – '+getMonth(m.at(-1).month);
 const out=el('div','Calculating…','value'),delta=el('div'),box=el('div',undefined,'panel'),bands=el('div'),actions=el('div',undefined,'actions');
 const assumptions={price:0,demand:0,cost:0,expense:0,volatility:10,elasticity:-.8};let timer,request=0;
 const transfer=btn('Open in Decision Lab',()=>applyAssumptions(assumptions,'Quick scenario'),'primary');
 async function run(){
  const id=++request;
  try{
   const r=await api('scenario',{...assumptions,save:false});
   if(id!==request||seq!==viewRequest)return;
   out.textContent=fmt(r.median);delta.textContent=signed(r.delta)+' vs '+fmt(r.baseline)+' baseline';
   bands.replaceChildren(row('Lower estimate · P10',fmt(r.p10)),row('Upper estimate · P90',fmt(r.p90)));transfer.disabled=false
  }catch(e){if(id===request){out.textContent='Unavailable';delta.textContent=e.message;bands.replaceChildren()}}
 }
 function schedule(){
  request++;clearTimeout(timer);transfer.disabled=true;delta.textContent='Updating simulation…';out.textContent='—';bands.replaceChildren();timer=setTimeout(run,100)
 }
 const controls=[];
 for(const [key,label] of [['price','Price change'],['demand','Demand change'],['cost','Unit cost change']]){
  const wrap=el('label'),input=el('input'),head=el('div',undefined,'range-label'),val=el('strong');
  input.type='range';input.min=-30;input.max=30;input.value=assumptions[key];input.setAttribute('aria-label',label);
  const sync=()=>{assumptions[key]=Number(input.value);val.textContent=(assumptions[key]>0?'+':'')+input.value+'%'};
  sync();controls.push({input,sync});input.oninput=()=>{sync();schedule()};
  head.append(el('span',label),val);wrap.append(head,input);box.append(wrap)
 }
 transfer.disabled=true;
 actions.append(transfer,btn('Reset changes',()=>{controls.forEach(({input,sync})=>{input.value=0;sync()});schedule()}));
 body.append(el('small','Median monthly profit · '+title),out,delta,box,bands,el('p','2,000 one-month trials with 10% demand volatility, −0.8 price elasticity and fixed expenses. Nothing is saved automatically.','note'),actions);run()
}
$('ai-brief').onclick=safe(brief);$('quick').onclick=safe(quick);$('explain').onclick=safe(drivers);
$('close-drawer').onclick=()=>drawer.close();
drawer.onclose=()=>{viewRequest++};
drawer.onclick=e=>{if(e.target===drawer){const r=drawer.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)drawer.close()}};
document.fonts.ready.then(()=>{if(state)refresh()});
return {navigate,refresh,populate,closeMenus}
})();
applyTheme(storage.get('stratum-theme','dark'));Pulse.init();startApplication();
