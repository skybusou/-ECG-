const fs=require('fs'),vm=require('vm');
const html=fs.readFileSync(process.env.HOME+'/workspace/ts-spaces/qiu-xiang-pan-ver-5-toratukushi-zuo/index.html','utf8');
const script=html.match(/<script>([\s\S]*)<\/script>/)[1].split('// ===== 描画 =====')[0];
let seed=1; Math.random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296;};
const ctx={document:{getElementById:()=>({classList:{toggle(){},remove(){}},disabled:false})},performance:{now:()=>0},window:{},console,Math};
vm.createContext(ctx);
vm.runInContext(script+`;globalThis.__api={
 setup(ax,ay){enterTask2Place(false);resetBigBalls();placePairAt(ax,ay);
   var init=BIG_BALLS.map(g=>({team:g.team,x:g.x,y:g.y}));
   var pair=balls.map(b=>({team:b.team,x:b.x,y:b.y}));
   confirmTask2();return{init,pair};},
 step(dt){physics(dt);},
 state(){return{ss:balls.map(b=>Math.hypot(b.vx,b.vy)),big:BIG_BALLS.map(g=>({team:g.team,speed:Math.hypot(g.vx,g.vy),d:spineInfo(g.x,g.y).d}))};}
};`,ctx);
const api=ctx.__api;
const PTS=[{name:'下曲線中央・外寄り(180,523) 球と重なる',x:180,y:523},
{name:'下曲線中央・さらに外(180,540) 重ならない',x:180,y:540},
{name:'下曲線中央・中央(180,499) 球と重なる',x:180,y:499}];
for(const p of PTS){
 let rows=[];
 for(let i=0;i<100;i++){
  seed=(20261215+i*7919)>>>0;
  const s0=api.setup(p.x,p.y);
  if(i===0)console.log(p.name,'pair',JSON.stringify(s0.pair),'bigInit',JSON.stringify(s0.init));
  let t=0;const entered=[null,null,null,null];
  while(t<180){api.step(1/60);t+=1/60;const s=api.state();
   for(let k=0;k<4;k++)if(entered[k]===null&&s.big[k].d<38)entered[k]=t;
   if(Math.round(t*60)%30===0&&s.ss.every(v=>v===0)&&s.big.every(g=>g.speed===0))break;}
  rows.push(entered);
 }
 const cnt=rows.map(e=>e.filter(v=>v!==null).length);
 console.log(p.name,'mean',(cnt.reduce((a,b)=>a+b,0)/100).toFixed(2),'dist',[0,1,2,3,4].map(n=>cnt.filter(c=>c===n).length).join('/'),
  'perBallEntered% (左緑/右赤/上緑/下赤)',[0,1,2,3].map(k=>rows.filter(e=>e[k]!==null).length).join('/'));
}
