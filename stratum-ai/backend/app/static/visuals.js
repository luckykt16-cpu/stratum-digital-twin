'use strict';
const TwinArt=(()=>{
 const reduce=()=>document.body.classList.contains('still')||matchMedia('(prefers-reduced-motion: reduce)').matches;
 const palette=['#75fbd1','#a1bcb7','#23d6a1'];
 const ease=t=>1-(1-Math.min(1,Math.max(0,t)))**3;
 function paint(node,data,play=true,prev=null){
  const w=node.clientWidth,h=node.clientHeight;if(!w||!h)return;
  const d=Math.min(devicePixelRatio,2);
  // Navigation and font readiness can request the same frame during the reveal.
  const size=[w,h,d].join('/');
  if(!play&&!reduce()&&node.artSize===size&&node.artData===data)return;
  node.artSize=size;node.artData=data;
  cancelAnimationFrame(node.frame);
  const canvas=node.querySelector('canvas')||document.createElement('canvas');
  if(!canvas.parentNode)node.append(canvas);
  canvas.width=w*d;canvas.height=h*d;
  const g=canvas.getContext('2d'),scale=Math.min(w/620,h/360)*d;
  g.translate(w*d/2,h*d/2);g.scale(scale,scale);
  function path(points,fill,stroke,width=1){
   g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));
   if(fill){g.closePath();g.fillStyle=fill;g.fill()}if(stroke){g.strokeStyle=stroke;g.lineWidth=width;g.stroke()}
  }
  function grad(a,b,...cols){const z=g.createLinearGradient(...a,...b);cols.forEach((c,i)=>z.addColorStop(i/(cols.length-1),c));return z}
  function label(str,x,y,size=15){g.fillStyle='#e2fff7';g.font='500 '+size+'px DM, sans-serif';g.textAlign='center';g.fillText(str,x,y)}
  const total=data?.totals||[],start=performance.now(),motion=play&&!reduce();
  const metric=['Revenue','Costs',total[2]<0?'Loss':'Profit'];
  function draw(now){
   const t=motion?Math.min(1,(now-start)/(prev?650:2350)):1,u=ease(t);
   g.clearRect(-canvas.width/scale,-canvas.height/scale,2*canvas.width/scale,2*canvas.height/scale);
   node.columns=[];
   const v=total.map((n,i)=>prev?prev.totals[i]+(n-prev.totals[i])*u:n);
   const max=Math.max(...v.map(Math.abs))||1;
   const color=i=>i===2&&v[i]<0?'#ff997c':palette[i];
   if(data){
    // Skyline uses only the filtered totals. Each tower opens its metric.
    for(let i=-14;i<=14;i++)for(const side of [-1,1])path([[-350,100+i*19-side*142],[350,100+i*19+side*142]],null,'#69efce18');
    const block=(x,y,r,H,i)=>{
     const c=color(i),z=r*.44;
     const top=[[x-r,y-H],[x,y-H-z],[x+r,y-H],[x,y-H+z]];
     for(const s of [-1,1]){
      const a=[x+s*r,y-H],b=[x,y-H+z],p=[x,y+z],q=[x+s*r,y];
      path([a,b,p,q],grad(a,p,c+(s===1?'95':'ec'),'#144f48ba',c+'38'),c+'cd',1.25);
      for(let j=6;j<H;j+=6)path([[x+s*r,y-H+j],[x,y-H+j+z]],null,c+'44',.75)
     }
     path(top,grad(top[0],top[2],'#d8fff6',c,'#106656',c),c,1.5);
     const inset=top.map(([X,Y])=>[x+(X-x)*.88,y-H+(Y-y+H)*.88]);path([...inset,inset[0]],null,'#fff9',.8);
    };
    v.forEach((n,i)=>{
     const x=(i-1)*Math.min(540,w*d/scale*.32),H=Math.abs(n)/max*186*(prev?1:ease((t-i*.16)/.65));
     block(x,93,73,H,i);label(metric[i],x,154,22);
     node.columns.push({x:w/2+x*scale/d,halfWidth:79*scale/d,top:h/2+(55-H)*scale/d,bottom:h/2+165*scale/d})
    })
   }else{
    // Orbit is a decorative welcome illustration, independent of account data.
    const cut=2*Math.PI*.62;
    const point=(r,a,z)=>[r*Math.cos(a),r*Math.sin(a)*.51-z];
    for(let i=0;i<100;i++){const a=i*Math.PI/50;path([point(249,a,-12),point(i%5?255:263,a,-12)],null,'#98f4d891',1)}
    const sector=(from,to,z,c)=>{
     if(to<=from)return;
     const arc=(r,Z)=>Array.from({length:121},(_,i)=>point(r,from+(to-from)*i/120,Z));
     for(const r of [121,221])for(let i=0;i<120;i++){
      const a=from+(to-from)*i/120,b=from+(to-from)*(i+1)/120;
      if((Math.sin(a)>0)!==(r===221))continue;
      const l=21+20*Math.cos(a*4)**6+12*Math.cos(a*11)**8,f='hsl(164,'+(c===1?13:68)+'%,'+l+'%)';
      path([point(r,a,z),point(r,b,z),point(r,b,-44),point(r,a,-44)],f,f,1)
     }
     for(const a of [from,to])path([point(121,a,z),point(221,a,z),point(221,a,-44),point(121,a,-44)],c===1?'#68847d':'#168269','#b4ffe487');
     path([...arc(221,z),...arc(121,z).reverse()],grad([-183,-80],[170,83],...(c===1?['#536962','#e1f4ee','#789489','#324f48']:['#0f7957','#aeffdc','#28cf9b','#07614a','#9fffe2'])),'#eefff6bb',1.4);
     for(let j=126;j<221;j+=5)path(arc(j,z),null,'#ffffff35',.65)
    };
    const a=-.54,gap=Math.min(.035,cut/4,(2*Math.PI-cut)/4);
    sector(a,a+(cut-gap)*(prev?1:ease(t/.65)),13,1);
    sector(a+cut,a+cut+(2*Math.PI-cut-gap)*(prev?1:ease((t-.25)/.75)),13+39*(prev?1:ease((t-.48)/.52)),2);
   }
   if(t<1)node.frame=requestAnimationFrame(draw)
  }draw(start)
 }
 return {paint,palette,reduce}
})();
