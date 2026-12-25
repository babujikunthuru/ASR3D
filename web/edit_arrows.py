"""One-time source edit: arrows on direction boards follow the real road angle (steps of 45 degrees), distinct per road."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def edit(name, pairs):
    path = os.path.join(HERE, name)
    text = open(path, encoding="utf8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (name, text.count(old), old[:80])
        text = text.replace(old, new)
    open(path, "w", encoding="utf8").write(text)


edit("src/textures.js", [
    ("g.rotate({L:-Math.PI/2,S:0,R:Math.PI/2}[r.a]);", "g.rotate(r.a*Math.PI/4);"),
    ("rows of {a:'L'|'S'|'R',n,te,km}", "rows of {a,n,te,km}; a = arrow in 45 degree steps, 0 ahead, + right")])
edit("src/landmarks.js", [
    ("return d>.6?'L':d<-.6?'R':'S'};",
     "return Math.max(-3,Math.min(3,-d/(Math.PI/4)))};"),
    # one arrow per road leaving the junction, kept in left-to-right order
    ("rows=[];for(const w of ws){const run=len(w.p.slice(b))/1000,a=ws.length>1?turn(w.p,Math.min(q,w.p.length-2)):'S';",
     "rows=[],gr={};for(const w of ws)(gr[key(w.p[Math.min(i,w.p.length-1)])]??=[]).push(w);const gs=Object.values(gr).map(l=>({l,d:turn(l[0].p,Math.min(q,l[0].p.length-2))})).sort((x,y)=>x.d-y.d);gs.forEach(e=>e.a=Math.round(e.d));const mid=gs.reduce((m,e,j)=>Math.abs(e.d)<Math.abs(gs[m].d)?j:m,0);for(let j=mid+1;j<gs.length;j++)gs[j].a=Math.max(gs[j].a,gs[j-1].a+1);for(let j=mid-1;j>=0;j--)gs[j].a=Math.min(gs[j].a,gs[j+1].a-1);for(const w of ws){const run=len(w.p.slice(b))/1000,a=gs.find(e=>e.l.includes(w)).a;"),
    ("rows.sort((x,y)=>'LSR'.indexOf(x.a)-'LSR'.indexOf(y.a)||byKm(x,y));",
     "rows.sort((x,y)=>x.a-y.a||byKm(x,y));if(rows.length>7)rows.splice(rows.findIndex(r=>r.n==='Munchingiputtu'),1);"),
    ("X.dirBoard(rows.slice(0,6)),3.4,3.4*(150*Math.min(6,rows.length)+20)/768)", "X.dirBoard(rows),3.4,3.4*(150*rows.length+20)/768)"),
    (".map(t=>({a:'S',", ".map(t=>({a:0,"),
    ("const a=turn(p,k);if(a!=='S'){", "const a=Math.round(turn(p,k));if(a){"),
    ("  return{nDir,nVil,nPt,out}}", "  return{nDir,nVil,nPt,out,log}}"),
    ("const used=[];const place=", "const used=[],log=[];const place="),
    ("if(place(ws[0].p,b,()=>X.dirBoard(rows)", "log.push({at:[ws[0].p[b][0]|0,ws[0].p[b][1]|0],turns:gs.map(e=>(e.d*45).toFixed(0)+' deg'),rows:rows.map(r=>r.n+' '+r.a)});if(place(ws[0].p,b,()=>X.dirBoard(rows)")])
edit("t_signs.mjs", [("console.log('errors',errs);", "for(const l of await g.evaluate(()=>paderu.SG.log))console.log(l.at.join(),'|',l.turns.join(' / '),'|',l.rows.join(', '));console.log('errors',errs);")])
print("edited")
