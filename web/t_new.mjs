// node t_new.mjs OUT part   (part = speed | tour | name)  -> checks of the new features
import {open,w} from './t_lib.mjs';
const [,,o,part]=process.argv,{b,g,errs,go,info}=await open({width:1366,height:768});
const T=(n,v,x='')=>console.log(v?'PASS':'FAIL',n,x),me=async()=>(await info()).walk,txt=s=>g.$eval(s,e=>e.textContent);

if(part==='speed'){
  const r=await g.evaluate(()=>{const p=paderu,{D}=p.flood(p.nearN(-17,55),-1);return{un:p.ST.filter(s=>D[s.a]>1e17).length,n:p.ST.length,places:p.M.shops.length,shops:p.M.shops.filter(s=>s.k!=='village'&&!s.far).map(s=>{const q=s.sign||s.gate,c=q?q.o:s.c;return D[p.nearN(...c)]<1e17?null:s.n}).filter(Boolean)}});
  T('every street can be reached',r.un===0,r.un+' of '+r.n+' cut off');
  T('every place can be reached',!r.shops.length,r.places+' places '+r.shops);
  await g.click('#stb');for(let i=0;i<6;i++)await g.click('#sl');
  await g.click('#go');await w(5000);let a=await me(),t=await txt('#sp');
  T('slowest bike',Math.abs(a.v*3.6-5)<.7,t+' real '+(a.v*3.6).toFixed(1));
  for(let i=0;i<4;i++)await g.click('#sf');
  await w(5000);a=await me();t=await txt('#sp');
  T('faster bike',Math.abs(a.v*3.6-parseFloat(t))<3,t+' real '+(a.v*3.6).toFixed(1));
  await g.click('#go');await w(2500);T('stop',Math.abs((await me()).v)<.05);
  await g.click('#bk');await g.click('#go');await w(2500);await g.screenshot({path:o+'/n_walk.png'});a=await me();
  T('walk',a.v>1.5&&!a.ride,a.say);
  await g.keyboard.down('ArrowLeft');await w(700);await g.keyboard.up('ArrowLeft');
  T('turn left',Math.sin((await me()).dir-a.dir)>.2);
}
if(part==='tour'){
  await g.click('#stb');for(let i=0;i<8;i++)await g.click('#sf');
  await g.click('#tour');let last=null,moved=0;
  for(let i=0;i<9;i++){await w(4500);const a=await me();if(last)moved+=Math.hypot(a.x-last.x,a.y-last.y);last=a;if(i===3)await g.screenshot({path:o+'/n_tour.png'})}
  const n=await g.evaluate(()=>paderu.seen.size);
  T('tour covers streets',n>=1&&moved>150,n+' streets, '+(moved|0)+' m; '+last.say);
  await g.click('#go');await w(2500);const a=await me();T('tour stops',Math.abs(a.v)<1&&!a.left);
  await go();T('tour remembered',await g.evaluate(()=>paderu.seen.size)===n);
}
if(part==='name'){
  await g.evaluate(()=>paderu.toStreet(paderu.M.shops.find(s=>s.n.startsWith('Singapore'))));
  await w(1500);await g.click('#nm');await g.type('#an','Test Kirana');await g.select('#at','shop');await g.click('#addf .m');
  T('stays in the street',!!(await me()));
  await g.mouse.click(330,290);await w(900);
  const r=await g.evaluate(()=>{const s=paderu.M.shops.find(s=>s.n==='Test Kirana');return s&&{sign:!!s.sign,host:s.host}});
  T('named from the street',!!(r&&r.sign),JSON.stringify(r));await g.screenshot({path:o+'/n_name.png'});
  await go();T('name kept after reload',await g.evaluate(()=>paderu.M.shops.some(s=>s.n==='Test Kirana')));
  await g.evaluate(()=>paderu.toShop(paderu.M.shops.find(s=>s.n==='Golden Dew Restaurant')));await w(2500);
  await g.evaluate(()=>document.getElementById('rt').click());await w(12000);const a=await me();
  T('ride there',!!(a&&a.ride),a&&a.say);
  await g.click('#q');await g.type('#q','petrol');await w(300);const l=await g.$$eval('#res button',l=>l.map(e=>e.textContent));
  T('search petrol',l.length>=4,l.join(' | '));
}
T('no page errors',!errs.length,errs.slice(0,3).join(' / '));await b.close();
