// TOWN=chinthapalli node t_missing.mjs OUT  -> search finds new names, a name without location can be placed on a wall
import {open,w} from './t_lib.mjs';const o=process.argv[2],{b,g,errs}=await open({width:1366,height:768});
for(const t of(process.argv[3]||'twahs,ann,kgbv').split(',')){await g.$eval('#q',e=>e.value='');await g.type('#q',t);await w(250);console.log('search',t,'->',await g.$$eval('#res button',l=>l.map(e=>[...e.children].map(c=>c.textContent).join(' / ')).join(' | ')))}
await g.screenshot({path:o+'/search.png'});await g.click('#res button');await w(300);console.log('add form',await g.evaluate(()=>[document.getElementById('an').value,document.getElementById('at').value].join(' / ')));
await g.keyboard.press('Escape');console.log('errors',errs);await b.close();
