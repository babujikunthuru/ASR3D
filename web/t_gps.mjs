// TOWN=... node t_gps.mjs OUT case   (here | exact | other | far | rough | denied)  -> starting from the person's real location
import {open,w} from './t_lib.mjs';
const [,,o,k]=process.argv,ch=process.env.TOWN==='chinthapalli',P={here:[17.866355,82.355939,10],exact:[17.86905,82.35272,8],other:[18.0872,82.668,10],far:[17.7231,83.3013,20],rough:[17.8704,82.3515,4000],denied:null}[k];
const {b,g,errs,info}=await open({width:1366,height:768},P),T=(n,v,x='')=>console.log(v?'PASS':'FAIL',k,n,x),dlg=()=>g.evaluate(()=>document.getElementById('loc').hidden?null:document.getElementById('loct').textContent+' ['+[...document.querySelectorAll('#loc .r button')].filter(e=>!e.hidden).map(e=>e.textContent).join(' | ')+']');
console.log('secure page',await g.evaluate(()=>isSecureContext+' '+location.protocol));
if(k==='denied'){const c=await b.target().createCDPSession();await c.send('Browser.setPermission',{permission:{name:'geolocation'},setting:'denied'})}
const off=a=>g.evaluate((a,b)=>{const M=paderu.M,i=paderu.info().walk;return i&&Math.hypot(i.x-(b-M.lon0)*M.kx,i.y-(a-M.lat0)*M.ky)},a[0],a[1]);
if(k==='here'||k==='exact'){
  await g.click('#mel');await w(2600);await g.screenshot({path:o+'/me_'+k+'.png'});T('blue dot',await g.evaluate(()=>!document.getElementById('meh').hidden));
  await g.click('#stw');await w(900);let d=await off(P);const inB=await g.evaluate((a,b)=>{const M=paderu.M;return paderu.at((b-M.lon0)*M.kx,(a-M.lat0)*M.ky)>=0},P[0],P[1]);/* a pin inside a building starts on the nearest road */T('walk starts at real place',d!==null&&d<(inB?30:8),(inB?'pin is inside a building, ':'')+d?.toFixed(1)+' m away; '+(await info()).walk.say);await g.screenshot({path:o+'/st_'+k+'.png'});
  await g.click('#exit');await w(300);
  // a new device position must be used the next time
  const Q=[17.8691,82.3529,9];await g.setGeolocation({latitude:Q[0],longitude:Q[1],accuracy:Q[2]});await w(1200);
  await g.evaluate(()=>paderu.toShop(paderu.M.shops.find(s=>s.n==='Union Bank of India')));await w(1500);await g.click('#rt');await w(500);d=await off(Q);T('ride starts at the new place',d!==null&&d<25,d?.toFixed(1)+' m away');
  for(let i=0;i<4;i++)await g.click('#sf');let i;for(let n=0;n<40;n++){await w(1000);i=await info();if(i.walk.left==null)break}T('reached',/reached|Ahead|On your/.test(i.walk.say)&&i.walk.left==null,i.walk.say)}
else{await g.click('#stw');await w(k==='denied'?1500:1200);const t=await dlg();T('asks where you are',!!t&&!(await info()).walk,t);await g.screenshot({path:o+'/dlg_'+k+'.png'});
  if(k==='other'){await Promise.all([g.waitForNavigation({timeout:20000}),g.click('#loco')]);await w(800);await g.waitForFunction('window.paderu&&!document.getElementById("load")',{timeout:30000});await w(2800);await g.click('#stw');await w(1000);const i=await info();T('other town opens and starts there',!!i.walk&&(await g.title()).startsWith('Paderu')&&await off(P)<20,i.walk?.say)}
  else{await g.click('#locm');await w(300);await g.mouse.click(640,430);await w(900);const i=await info();T('starts at the clicked place',!!i.walk,i.walk?.say)}}
console.log('errors',errs);await b.close();
