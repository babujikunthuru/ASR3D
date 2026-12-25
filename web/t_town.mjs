// TOWN=chinthapalli node t_town.mjs OUT part   (part: views | walk | switch)  -> checks for the second town
import {open,w} from './t_lib.mjs';
const [,,o,part]=process.argv,{b,g,errs,info}=await open(process.argv[3]==='phone'?{width:390,height:800,deviceScaleFactor:2,isMobile:true,hasTouch:true}:{width:1366,height:768}),shot=n=>g.screenshot({path:`${o}/${n}.png`});
if(part==='views'){await w(1500);await shot('1_home');
  console.log(await g.evaluate(()=>{const p=paderu,{D}=p.flood(p.nearN(438,-459),-1);return JSON.stringify({title:document.title,places:p.M.shops.length,trees:p.info().near,boards:{dir:p.SG.nDir,vil:p.SG.nVil,point:p.SG.nPt},streets:p.ST.length,unreached:p.ST.filter(s=>D[s.a]>1e17).length,noRoad:p.M.shops.filter(s=>s.k!=='village'&&!s.far).filter(s=>{const q=s.sign||s.gate,c=q?q.o:s.c;return D[p.nearN(...c)]>1e17}).map(s=>s.n),noBoard:p.M.shops.filter(s=>s.k!=='village'&&!s.far&&!s.sign&&!s.gate).map(s=>s.n)})}));
  console.log(await g.evaluate(()=>paderu.SG.log.map(l=>l.at+' | '+l.turns.join(' / ')+' | '+l.rows.join(', ')).join('\n')));
  await g.evaluate(()=>paderu.set({x:100,y:-150,d:420,az:.6,po:1.0}));await w(1800);await shot('2_town');
  await g.evaluate(()=>paderu.set({x:0,y:0,d:6000,az:.3,po:1.15}));await w(1800);await shot('3_far')}
if(part==='walk'){for(const[i,n]of['Union Bank of India','APSRTC Bus Stand','HP Petrol Bunk','Police Station','Rk Fashion','Government Area Hospital'].entries()){await g.evaluate(n=>{const s=paderu.M.shops.find(s=>s.n.startsWith(n)),q=s.sign||s.gate,d=Math.min(14,Math.max(6,(q.clear||8)-1)),a=Math.atan2(-q.n[1],-q.n[0]);paderu.enter(q.o[0]+q.n[0]*d,q.o[1]+q.n[1]*d,a,false)},n);await w(1300);await shot('w'+i)}
  await g.click('#exit');await w(500);await g.click('#stb');await w(600);await g.evaluate(()=>paderu.travel(paderu.M.shops.find(s=>s.n==='APSRTC Bus Stand'),true));for(let k=0;k<6;k++)await g.click("#sf");await w(2500);await shot('w_ride');let i;for(let k=0;k<50;k++){await w(1000);i=await info();if(i.walk.left==null)break}console.log('RIDE',i.walk.say,'speed test ms',i.ms.toFixed(1))}
if(part==='phone'){await w(1500);await shot('ph');await g.tap('#stw');await w(1500);await shot('ph2')}
if(part==='switch'){await shot('s_before');const t=()=>g.evaluate(()=>document.title+' | '+paderu.M.shops.length+' | '+document.querySelector('#tw [aria-pressed=true]').textContent);console.log(await t());
  for(const n of['chinthapalli','paderu']){await Promise.all([g.waitForNavigation({timeout:20000}),g.click(`#tw [data-t=${n}]`)]);await w(600);await g.waitForFunction(n=>window.paderu&&!document.getElementById('load')&&document.title.toLowerCase().startsWith(n),{timeout:40000},n);await w(2800);console.log('switched to',await t())}
  await g.type('#q','apollo');await w(300);console.log('search',await g.evaluate(()=>document.querySelector('#res').textContent.slice(0,80)))}
console.log(part,'errors',errs);await b.close();
