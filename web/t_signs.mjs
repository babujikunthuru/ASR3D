// node t_signs.mjs OUT  -> pictures of the boards at the main junctions, with the map open for comparing arrows
import {open,w} from './t_lib.mjs';
const o=process.argv[2],t0=Date.now(),{b,g,errs}=await open({width:1366,height:768});console.log('load incl. 2.7 s wait',Date.now()-t0,'ms');
const spots=[[-350,-735],[0,-400],[560,2200],[250,-800]];
for(const[i,c]of spots.entries()){
  // boards that name three or more places are the junction boards: pick the tallest near each spot
  const r=await g.evaluate(c=>{const L=paderu.SG.out.map(s=>({s,d:Math.hypot(s[0]-c[0],s[1]-c[1])})).filter(q=>q.d<260);const G=paderu.LK.G.children.filter(m=>m.geometry.parameters).map(m=>({m,h:m.geometry.parameters.height,w:m.geometry.parameters.width}));for(const q of L){q.h=Math.max(0,...G.filter(k=>k.w>3.3&&k.w<3.5&&Math.hypot(k.m.position.x-q.s[0],-k.m.position.z-q.s[1])<.6).map(k=>k.h))}L.sort((a,b)=>b.h-a.h||a.d-b.d);const q=L[0];if(!q)return null;const[x,y,n]=q.s,t=[-n[1],n[0]];paderu.enter(x+n[0]*9+t[0]*2.2,y+n[1]*9+t[1]*2.2,Math.atan2(-n[1],-n[0]),false);return[x|0,y|0,q.h]},c);
  await w(1500);await g.screenshot({path:`${o}/j${i}.png`});console.log(i,r);
}
for(const l of await g.evaluate(()=>paderu.SG.log))console.log(l.at.join(),'|',l.turns.join(' / '),'|',l.rows.join(', '));console.log('errors',errs);await b.close();
