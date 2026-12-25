"""One-time source edit: quick building lookup by 20 m squares; allow shops that stand far back from the road."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
path = os.path.join(HERE, "dump_scene.py"); text = open(path, encoding="utf8").read()
for old, new in [
    ('def hit(x,y,skip=-1): return any(b0[0]<=x<=b0[2] and b0[1]<=y<=b0[3] and i!=skip and inside(x,y,live[i]["p"]) for i,b0 in enumerate(BB))',
     '''SQ={}
for i,b0 in enumerate(BB):
    for u in range(int(b0[0]//20),int(b0[2]//20)+1):
        for v in range(int(b0[1]//20),int(b0[3]//20)+1): SQ.setdefault((u,v),[]).append(i)
def hit(x,y,skip=-1): return any(i!=skip and inside(x,y,live[i]["p"]) for i in SQ.get((int(x//20),int(y//20)),()))'''),
    ("def clearance(o,n):", "def clearance0(o,n):"),
    ("if dr<7 or dr>45: continue", "if dr<7 or dr>200: continue")]:
    assert text.count(old) == 1, old[:60]
    text = text.replace(old, new)
text = text.replace("LAY={}; STAND=[]", '''def clearance(o,n):
    d=1.0
    while d<40:
        if hit(o[0]+n[0]*d,o[1]+n[1]*d): return d
        d+=.5
    return 40
LAY={}; STAND=[]; import time; T0=time.time()''')
text = text.replace('OF=sorted(', 'print("LAYOUT seconds",round(time.time()-T0,1)); OF=sorted(', 1)
open(path, "w", encoding="utf8").write(text)
print("edited")
