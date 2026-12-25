// node shots2.mjs OUT "name;name;..."  -> stands in front of each named place and takes a picture (files q0.png, q1.png ...)
import {open,w} from './t_lib.mjs';
const [,,o,list]=process.argv,{b,g,errs}=await open({width:1366,height:768});
for(const[i,n]of list.split(';').entries()){
  if(n.startsWith('@')){const[x,y,d]=n.slice(1).split(',').map(Number);await g.evaluate((x,y,d)=>{if(paderu.info().walk)paderu.leave();paderu.go({x,y,d,po:1,az:.4})},x,y,d);await w(3200)}
  else{await g.evaluate(n=>{const s=paderu.M.shops.find(s=>s.n.startsWith(n)),q=s.sign||s.gate,d=Math.min(13,Math.max(6,(q.clear||8)-1)),a=Math.atan2(-q.n[1],-q.n[0]);paderu.enter(q.o[0]+q.n[0]*d,q.o[1]+q.n[1]*d,a,false)},n);await w(1300)}
  await g.screenshot({path:`${o}/q${i}.png`});
}
console.log('errors',errs);await b.close();
