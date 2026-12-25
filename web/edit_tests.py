"""One-time edit: calm satellite glare colours; tests follow the new list; new check compares the town with the Excel file."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def edit(name, pairs):
    path = os.path.join(HERE, name)
    text = open(path, encoding="utf8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (name, text.count(old), old[:90])
        text = text.replace(old, new)
    open(path, "w", encoding="utf8").write(text)


edit("pack.py", [("rgb=q[\"rgb\"].astype(np.float32); nd=q[\"ndvi\"];",
     "rgb=q[\"rgb\"].astype(np.float32); nd=q[\"ndvi\"]; _l=rgb.mean(0,keepdims=True); _w=np.clip((_l-105)/50,0,1); rgb=rgb*(1-_w)+_w*_l*np.array([1.08,1.0,.88],np.float32)[:,None,None];   # glare on metal roofs becomes plain dust colour\n")])
edit("t_new.mjs", [("filter(s=>s.k!=='village').map(s=>{const q", "filter(s=>s.k!=='village'&&!s.far).map(s=>{const q")])
edit("t_add.mjs", [
    ("await g.evaluate(()=>document.querySelector('#miss button').click());", "const NM=await g.evaluate(()=>{const b=document.querySelector('#miss button');b.click();return b.textContent});"),
    ("await g.evaluate(()=>paderu.M.shops.some(s=>s.n==='MK Mobiles'&&s.sign))", "NM,await g.evaluate(n=>paderu.M.shops.some(s=>s.n===n&&!!s.sign&&s.src==='you'),NM)")])
open(os.path.join(HERE, "list_json.py"), "w", encoding="utf8").write('''"""python list_json.py OUT.json  -> the user's spreadsheet rows as JSON, for t_list.mjs"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import userlist
json.dump(userlist.rows(), open(sys.argv[1], "w", encoding="utf8"), ensure_ascii=False)
''')
open(os.path.join(HERE, "t_list.mjs"), "w", encoding="utf8").write('''// node t_list.mjs OUT rows.json -> every spreadsheet row must be in the town, searchable, near its pin, with its phone number
import {open,w} from './t_lib.mjs';import fs from 'fs';
const [,,o,f]=process.argv,R=JSON.parse(fs.readFileSync(f,'utf8')),{b,g,errs}=await open({width:1366,height:768});
const r=await g.evaluate(R=>{const M=paderu.M,out={ok:0,far:[],lost:[],bad:[],moved:[]};for(const q of R){const x=(q.lon-M.lon0)*M.kx,y=(q.lat-M.lat0)*M.ky,s=M.shops.find(s=>s.n===q.n&&s.src==='list'&&Math.hypot(s.c[0]-x,s.c[1]-y)<3);if(!s){(M.missing.includes(q.n)?out.lost:out.bad).push(q.n);continue}
  if((s.ph||'')!==q.ph)out.bad.push(q.n+' phone');if(s.far){out.far.push(s.n);continue}const g=s.sign||s.gate;if(!g){out.bad.push(q.n+' no board');continue}const d=Math.hypot(g.o[0]-x,g.o[1]-y);if(d>30)out.moved.push(q.n+' '+Math.round(d)+' m');out.ok++}
  const c={};M.shops.forEach(s=>c[s.n]=(c[s.n]||0)+1);out.twice=Object.keys(c).filter(k=>c[k]>1);out.total=M.shops.filter(s=>s.k!=='village').length;out.villages=M.shops.length-out.total;out.missing=M.missing;return out},R);
console.log(JSON.stringify(r,null,1));
for(const[n,q]of[['s_far','Matsyagundam'],['s_ph','AROMA Restaurant']]){await g.evaluate(n=>paderu.toShop(paderu.M.shops.find(s=>s.n===n)),q);await w(3500);await g.screenshot({path:o+'/'+n+'.png'})}
console.log('errors',errs);await b.close();
''')
print("edited")
