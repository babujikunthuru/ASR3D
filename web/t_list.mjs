// node t_list.mjs OUT rows.json -> every spreadsheet row must be in the town, searchable, near its pin, with its phone number
import {open,w} from './t_lib.mjs';import fs from 'fs';
const [,,o,f]=process.argv,R=JSON.parse(fs.readFileSync(f,'utf8')),{b,g,errs}=await open({width:1366,height:768});
const r=await g.evaluate(R=>{const M=paderu.M,out={ok:0,far:[],lost:[],bad:[],moved:[]};for(const q of R){const x=(q.lon-M.lon0)*M.kx,y=(q.lat-M.lat0)*M.ky,s=M.shops.find(s=>s.n===q.n&&s.src===(q.src||'list')&&Math.hypot(s.c[0]-x,s.c[1]-y)<3);if(!s){(M.missing.includes(q.n)?out.lost:out.bad).push(q.n);continue}
  if((s.ph||'')!==q.ph)out.bad.push(q.n+' phone');if(s.far){out.far.push(s.n);continue}const g=s.sign||s.gate;if(!g){out.bad.push(q.n+' no board');continue}const d=Math.hypot(g.o[0]-x,g.o[1]-y);if(d>30)out.moved.push(q.n+' '+Math.round(d)+' m');out.ok++}
  const c={};M.shops.forEach(s=>c[s.n]=(c[s.n]||0)+1);out.twice=Object.keys(c).filter(k=>c[k]>1);out.total=M.shops.filter(s=>s.k!=='village').length;out.villages=M.shops.length-out.total;out.missing=M.missing;return out},R);
console.log(JSON.stringify(r,null,1));
for(const[n,q]of process.env.TOWN?[['s_far','KGBV (Kasturba Gandhi Balika Vidyalaya)'],['s_ph','Rk Fashion']]:[['s_far','Matsyagundam'],['s_ph','AROMA Restaurant']]){await g.evaluate(n=>paderu.toShop(paderu.M.shops.find(s=>s.n===n)),q);await w(3500);await g.screenshot({path:o+'/'+n+'.png'})}
console.log('errors',errs);await b.close();
