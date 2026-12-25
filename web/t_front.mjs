// TOWN=... node t_front.mjs OUT "name;name"  -> what the "Stand in front" button shows
import {open,w} from './t_lib.mjs';const [,,o,list]=process.argv,{b,g,errs}=await open({width:1366,height:768});await w(1500);
for(const[i,n]of list.split(';').entries()){await g.evaluate(n=>{paderu.leave();paderu.toShop(paderu.M.shops.find(s=>s.n.startsWith(n)))},n);await w(300);console.log(await g.$eval('#card',e=>e.innerText.replace(/\n+/g,' | ')));await g.click('#sv');await w(1500);await g.screenshot({path:`${o}/f${i}.png`})}
console.log('errors',errs);await b.close();
