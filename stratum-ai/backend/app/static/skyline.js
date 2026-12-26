'use strict';
// Only illustrative geometry. No account or workspace data enters this scene.
const Skyline=(()=>{
 const host=$('login-art'),canvas=document.createElement('canvas'),g=canvas.getContext('2d');
 canvas.setAttribute('aria-hidden','true');host.append(canvas);
 const towers=[];
 for(let x=-3;x<=3;x++)for(let y=-3;y<=3;y++){
  const peak=Math.exp(-((x-1)**2+(y+1)**2)/3.7);
  towers.push({x,y,height:28+176*peak+34*(1+Math.sin(x*5+y*3)),delay:.035*(x+y+6)+.07*peak});
 }
 const ease=n=>1-(1-Math.max(0,Math.min(1,n)))**3;
 let began=0,raf=0,w=0,h=0,started=false;
 function size(){
  w=host.clientWidth;h=host.clientHeight;
  const ratio=Math.min(devicePixelRatio,2);
  canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
 }
 function poly(points,fill,edge,width=1){
  g.beginPath();points.forEach(([a,b],i)=>i?g.lineTo(a,b):g.moveTo(a,b));
  if(fill){g.closePath();g.fillStyle=fill;g.fill()}
  if(edge){g.lineWidth=width;g.strokeStyle=edge;g.stroke()}
 }
 function gradient(a,b,...colors){
  const z=g.createLinearGradient(...a,...b);colors.forEach((s,i)=>z.addColorStop(i/(colors.length-1),s));return z
 }
 function halo(x,y,r,c){
  const z=g.createRadialGradient(x,y,0,x,y,r);z.addColorStop(0,c);z.addColorStop(1,'#13e9b000');g.fillStyle=z;g.fillRect(x-r,y-r,2*r,2*r)
 }
 function draw(now){
  raf=0;if(!w||!h||!host.clientWidth)return;
  const t=TwinArt.reduce()?1:Math.min(1,(now-began)/3500);
  const angle=.38+.41*ease(t),cos=Math.cos(angle),sin=Math.sin(angle);
  const scale=Math.min(canvas.width/575,canvas.height/442)*(.83+.17*ease(t));
  g.resetTransform();g.clearRect(0,0,canvas.width,canvas.height);
  g.translate(canvas.width/2,canvas.height/2);g.scale(scale,scale);
  const P=(x,y,z=0)=>[(x*cos-y*sin)*46,83+(x*sin+y*cos)*23-z];
  halo(0,32,239,'#10b58a42');
  for(let j=-9;j<=9;j++){
   const a=j*.5,L=4.5;
   for(const flip of [true,false]){
    const line=k=>flip?P(k,a):P(a,k);
    poly([line(-L),line(L)],null,'#70d6c125',.78);
    const k=-L+11*(t-.012*(j+9))*1.45;
    if(k>-L&&k<L)poly([line(Math.max(-L,k-1.4)),line(k)],null,gradient(line(k-1.4),line(k),'#53ffd000','#a0ffed'),1.3)
   }
  }
  const corners=[[-1,-1],[1,-1],[1,1],[-1,1]];
  const base=z=>corners.map(([x,y])=>P(x*3.59,y*3.59,z));
  const floor=base(0),bottom=base(-10);
  poly([...floor.slice(1),...bottom.slice(1).reverse()],'#0a302c','#5eae9888');
  poly(floor,gradient(floor[3],floor[1],'#184f46','#0d2a26','#245b50'),'#b1ffe2bd');
  towers.sort((a,b)=>(a.x-b.x)*sin+(a.y-b.y)*cos);
  for(const {x,y,height,delay} of towers){
   const p=ease((t-delay)/.53),H=2+p*height;
   const points=z=>corners.map(([i,j])=>P(x+.444*i,y+.444*j,z));
   const foot=points(0),top=points(H),[cx,cy]=P(x,y,H);
   const shine=Math.max(0,1-Math.abs((t-.58)*24-(x+y+6))/2);
   const light=Math.min(87,29+height*.175+shine*25);
   const mint=(v,a=1)=>'hsla(164,78%,'+v+'%,'+a+')';
   for(const [a,b] of [[3,2],[2,1]]){
    const face=[top[a],top[b],foot[b],foot[a]];
    poly(face,gradient(top[a],foot[b],mint(light+(a===3?9:0),.93),mint(light*.62,.87),mint(14,.92)),'#a0f8e4b0',.95);
    poly(face,gradient([top[a][0],0],[top[b][0],0],'#ecffff33','#b9fffa00','#00292125','#c7fff629'));
    for(let z=7;z<H;z+=7)poly([a,b].map(i=>[top[i][0],top[i][1]+z]),null,'#bdfff82b',.65)
   }
   poly(top,gradient(top[3],top[1],mint(86),mint(light),mint(light*.68),mint(89)),'#d5fff6',1.1);
   const inner=top.map(([a,b])=>[cx+.84*(a-cx),cy+.84*(b-cy)]);
   poly([...inner,inner[0]],null,'#efffffa6',.65);
   if(shine>0)halo(cx,cy,36,mint(76,.47*shine));
  }
  if(t<1)raf=requestAnimationFrame(draw)
 }
 function enter(){
  if(started)return;
  started=true;size();began=performance.now();draw(began)
 }
 new ResizeObserver(()=>{
  if(!started||!host.clientWidth||w===host.clientWidth&&h===host.clientHeight)return;
  size();cancelAnimationFrame(raf);draw(performance.now())
 }).observe(host);
 return {enter}
})();
