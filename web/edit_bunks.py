"""One-time source edit: temple board clear of balconies, petrol bunks on their own ground, bus back window."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def edit(name, pairs):
    path = os.path.join(HERE, name)
    text = open(path, encoding="utf8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (name, text.count(old), old[:80])
        text = text.replace(old, new)
    open(path, "w", encoding="utf8").write(text)


edit("../geo.py", [
    ('("Petrol bunk","fuel",18.0903111,82.6687937,0,"osm"),("Petrol bunk","fuel",18.0995273,82.6726662,0,"osm")',
     '("Petrol bunk","fuel",18.0903111,82.6687937,1,"osm"),("Petrol bunk","fuel",18.0995273,82.6726662,1,"osm")')])

edit("src/town.js", [
    ("bal=front&&up&&R()<.42&&w>2.5,m=pt((j+.5)/k);",
     "bal0=front&&up&&R()<.42&&w>2.5,m=pt((j+.5)/k),nosign=!(taken.get(bi)||[]).some(s=>Math.hypot(s.o[0]-m[0],s.o[1]-m[1])<(s.w+w)/2+.6);"),
    ("for(let f=0;f<b.f;f++){const z0=zf+f*FH,",
     "for(let f=0;f<b.f;f++){const bal=bal0&&(f>1||nosign),z0=zf+f*FH,")])

edit("src/main.js", [
    ("-5.04,2.25", "-5.1,2.25"), ("-5.05,1.2,0,", "-5.11,1.2,0,"), ("-5.05,1.2,1,", "-5.12,1.2,1,"),
    ("-5.05,1.2,-1,", "-5.12,1.2,-1,"), ("-5.06,.72", "-5.12,.72"),
    ("window.paderu={SG,", "window.paderu={flood,nearN,SG,")])

NEW = r'''    if(W.fuel(s)){const cl=lin(bg);let best=null;// free 12 x 8 m spot closest to the mapped point, open side towards the road
      for(let i=0;i<allPts.length;i+=2){const x=allPts[i],y=allPts[i+1];if(Math.hypot(x-s.c[0],y-s.c[1])>70)continue;const j=i+2<allPts.length&&Math.hypot(allPts[i+2]-x,allPts[i+3]-y)<9?i+2:i-2,l=Math.hypot(allPts[j]-x,allPts[j+1]-y)||1,t=[(allPts[j]-x)/l,(allPts[j+1]-y)/l];for(const e of[1,-1])for(const d of[10.5,13]){const n=[t[1]*e,-t[0]*e],c=[x-n[0]*d,y-n[1]*d],q=Math.hypot(c[0]-s.c[0],c[1]-s.c[1]);if(best&&q>=best.q)continue;let ok=near2(allPts,...c)[0]>9;for(let u=-6;ok&&u<=6;u+=2)for(let v=-4;ok&&v<=5;v+=1.5)if(at(c[0]+n[1]*u+n[0]*v,c[1]-n[0]*u+n[1]*v)>=0)ok=false;if(ok)best={q,c,n}}}
      if(best){const{c,n}=best,t=[-n[1],n[0]],z=hgt(...c);W.box(b,c,t,n,14,9,z-.5,.62,lin('#8f8c84'));W.box(b,c,t,n,12,7.5,z+4.9,.35,WT);W.box(b,c,t,n,12.2,7.7,z+5.2,.95,cl);W.box(b,c,t,n,12.25,7.75,z+5.28,.1,lin('#ffd83a'));for(const k of[-4,4])W.box(b,[c[0]+t[0]*k,c[1]+t[1]*k],t,n,.4,.4,z-.3,5.3,WT);for(const k of[-2.2,2.2]){const f=[c[0]+t[0]*k,c[1]+t[1]*k];W.box(b,f,t,n,2.4,1.1,z-.2,.5,WT);W.box(b,f,t,n,.9,.55,z+.3,1.7,cl);W.box(b,f,t,n,.7,.6,z+1.25,.42,lin('#1c2a30'))}panel(X.board(s.n,'',bg,fg,7,.82,ic),c[0]+n[0]*3.86,c[1]+n[1]*3.86,z+5.7,n,7,.82,false);if(!s.sign)s.gate={o:[c[0]+n[0]*4,c[1]+n[1]*4],n,w:12,clear:6};
        for(const k of[7.6,-7.6]){const q=[c[0]+t[0]*k+n[0]*3.5,c[1]+t[1]*k+n[1]*3.5];if(at(...q)>=0||near2(allPts,...q)[0]<4.6)continue;const zq=hgt(...q);W.box(b,q,t,n,.35,.35,zq-.5,5,GR);W.box(b,q,n,t,2.3,.3,zq+4,2.2,cl);panel(X.board(s.n,'Petrol  Diesel',bg,fg,2.2,2.1),q[0],q[1],zq+5.1,t,2.2,2.1,true);break}}
      if(!s.sign)continue}
'''
path = os.path.join(HERE, "src", "landmarks.js")
text = open(path, encoding="utf8").read()
a = text.index("    if(W.fuel(s)){let c=0;")
b = text.index("  }\n  return{b,G,panel")
text = text[:a] + text[b:]
k = text.index("    if(!s.sign&&!/village/.test(s.k)){// campus")
text = text[:k] + NEW + text[k:]
old = "o.position.set(x+n[0]*.09*s,z,-(y+n[1]*.09*s))"
assert text.count(old) == 1
text = text.replace(old, "o.position.set(x+n[0]*(both?.17:.09)*s,z,-(y+n[1]*(both?.17:.09)*s))")
open(path, "w", encoding="utf8").write(text)
print("edited")
