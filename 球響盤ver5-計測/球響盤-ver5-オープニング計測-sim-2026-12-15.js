const fs=require('fs'),vm=require('vm');
let html=fs.readFileSync(process.env.HOME+'/workspace/ts-spaces/qiu-xiang-pan-ver-5-toratukushi-zuo/index.html','utf8');
let script=html.match(/<script>([\s\S]*)<\/script>/)[1].split('// ===== 描画 =====')[0];
let seed=1; Math.random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296;};
const ctx={document:{getElementById:()=>({classList:{toggle(){},remove(){}},disabled:false})},performance:{now:()=>0},window:{},console,Math};
vm.createContext(ctx);
vm.runInContext(script+`;globalThis.__api={startOpening,physics,
snap(){return {tama:balls.map(b=>Math.hypot(b.vx,b.vy)),kyuu:BIG_BALLS.map(g=>Math.hypot(g.vx,g.vy))}},
phaseFn(){return phase},totalFn(){return bumperTotal},
resetBig(){const init=[[70,290],[290,290],[180,65],[180,515]];BIG_BALLS.forEach((g,i)=>{g.x=init[i][0];g.y=init[i][1];g.px=g.x;g.py=g.y;g.vx=0;g.vy=0;});}};`,ctx);
const api=ctx.__api;
function trial(idx){
 seed=(20261215+idx*7919)>>>0; api.resetBig(); api.startOpening();
 let t=0,lastTotal=0,lastChange=0;
 while(api.phaseFn()==='opening'&&t<300){
   api.physics(1/60); t+=1/60;
   if(api.totalFn()!==lastTotal){lastTotal=api.totalFn();lastChange=t;}
   if(Math.round(t*60)%60===0){
     let s=api.snap();
     if(s.tama.every(v=>v===0)&&s.kyuu.every(v=>v===0)) break;
   }
 }
 let s=api.snap();
 return {idx,t:+t.toFixed(2),reached:api.phaseFn()!=='opening',total:api.totalFn(),lastChange:+lastChange.toFixed(2),
   movingTama:s.tama.filter(v=>v>10).length,movingKyuu:s.kyuu.filter(v=>v>10).length};
}
let start=parseInt(process.argv[2]),n=parseInt(process.argv[3]),out=process.argv[4];
let res=[]; for(let i=start;i<start+n;i++){let r=trial(i);res.push(r);console.log(JSON.stringify(r));}
fs.writeFileSync(out,JSON.stringify(res));
