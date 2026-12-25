import p from 'puppeteer-core';import path from 'path';import {pathToFileURL} from 'url';
const out=process.argv[2],b=await p.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=d3d11','--window-size=1440,810'],defaultViewport:{width:1440,height:810}});
const g=await b.newPage(),errs=[];g.on('console',m=>{if(['error','warn'].includes(m.type()))errs.push(m.text().slice(0,600))});g.on('pageerror',e=>errs.push('PAGE '+e.message));const t0=Date.now();
await g.goto(pathToFileURL(path.resolve('../Paderu 3D explorer.html')).href);
try{await g.waitForFunction('window.paderu&&!document.getElementById("load")',{timeout:30000})}catch(e){errs.push('LOAD '+await g.evaluate(()=>document.getElementById('msg')?.textContent))}
console.log('load',Date.now()-t0,'ms',await g.evaluate(()=>{const x=document.createElement('canvas').getContext('webgl2'),i=x.getExtension('WEBGL_debug_renderer_info');return x.getParameter(i.UNMASKED_RENDERER_WEBGL)}));
const w=ms=>new Promise(r=>setTimeout(r,ms)),shot=async n=>{await g.screenshot({path:`${out}/${n}.png`});console.log(n,JSON.stringify(await g.evaluate(()=>window.paderu?.info())))};
if(!errs.some(e=>/PAGE|LOAD/.test(e))){await w(3600);await shot('1_home');
 await g.evaluate(()=>paderu.toShop(paderu.M.shops.find(s=>s.n==='Golden Dew Restaurant')));await w(3200);await shot('2_shop');
 await g.click('#sv');await w(900);await shot('3_front');
 await g.evaluate(()=>{paderu.leave();paderu.walkHere(-10,-60)});await w(900);await shot('4_street');
 await g.evaluate(()=>{paderu.leave();document.getElementById('cx').click();paderu.set({x:-60,y:-160,d:190,az:.9,po:1.05})});await w(900);await shot('5_low');
 await g.evaluate(()=>paderu.set({x:-100,y:-300,d:4200,az:.4,po:1.2}));await w(900);await shot('6_far')}
console.log('ERRORS',[...new Set(errs)].slice(0,8));await b.close();
