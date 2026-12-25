import p from 'puppeteer-core';import path from 'path';import {pathToFileURL} from 'url';
const out=process.argv[2],b=await p.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=d3d11'],defaultViewport:{width:1440,height:810}});
const g=await b.newPage(),errs=[];g.on('console',m=>{if(['error','warn'].includes(m.type()))errs.push(m.text().slice(0,500))});g.on('pageerror',e=>errs.push('PAGE '+e.message+(e.stack||'').slice(0,300)));
await g.goto(pathToFileURL(path.resolve('../Paderu 3D explorer.html')).href);
try{await g.waitForFunction('window.paderu&&!document.getElementById("load")',{timeout:25000})}catch(e){errs.push('LOAD '+await g.evaluate(()=>document.getElementById('msg')?.textContent))}
const w=ms=>new Promise(r=>setTimeout(r,ms)),info=()=>g.evaluate(()=>window.paderu?.info()),shot=async n=>{await g.screenshot({path:`${out}/${n}.png`});const i=await info();console.log(n,JSON.stringify({w:i?.walk,ms:Math.round(i?.ms*10)/10,q:i?.quality,calls:i?.calls}))};
if(!errs.length){await w(3000);await shot('a_home');await g.click('#stw');await w(700);const s0=(await info()).walk;await g.click('#go');await w(4000);const s1=(await info()).walk;await shot('b_walk');console.log('WALKED m',Math.hypot(s1.x-s0.x,s1.y-s0.y).toFixed(1),'in 4 s');
 const d0=(await info()).walk.dir;await g.keyboard.down('ArrowLeft');await w(700);await g.keyboard.up('ArrowLeft');const d1=(await info()).walk.dir;await g.keyboard.down('ArrowRight');await w(700);await g.keyboard.up('ArrowRight');const d2=(await info()).walk.dir;console.log('LEFT turns by',(d1-d0).toFixed(2),'RIGHT by',(d2-d1).toFixed(2));
 await g.click('#go');await w(600);console.log('STOP speed',(await info()).walk.v);await g.click('#bk');await g.click('#go');await w(4500);await shot('c_bike');await g.click('#go');await w(300);
 await g.evaluate(()=>paderu.travel(paderu.M.shops.find(s=>s.n==='G-Mobiles'),true));await w(3000);await shot('d_route');await g.click('#vw');await w(1200);await shot('e_eyes');
 console.log('ROUTES',await g.evaluate(()=>{const P=paderu,o=P.M.shops.find(s=>s.n==='Golden Dew Restaurant').c;let ok=0,bad=[];for(const s of P.M.shops)P.path(o[0],o[1],...s.c)?ok++:bad.push(s.n);return ok+' reachable; not: '+bad.join(', ')}))}
console.log('ERRORS',[...new Set(errs)].slice(0,6));await b.close();
