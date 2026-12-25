"""Step 1 (Blender python): reuse build_paderu.py's logic and dump plain data. Never saves a .blend."""
import sys,os,json,math,numpy as np
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
src=open(os.path.join(ROOT,"build_paderu.py"),encoding="utf8").read().split("# ---------- trees ----------")[0].replace("if r: ROADS.append","ROADS.append").replace("geo.xy(18.060,82.640),geo.xy(18.110,82.700)","geo.xy(*geo.TOWNS[geo.TOWN]['sw']),geo.xy(*geo.TOWNS[geo.TOWN]['ne'])")
exec(compile(src.replace("os.path.abspath(__file__)","r'%s'"%os.path.join(ROOT,"build_paderu.py")),"build","exec"))
cl=lambda v:round(float(v),2)
def clearance0(o,n):
    d=1.0
    while d<40:
        x,y=o[0]+n[0]*d,o[1]+n[1]*d
        if any(abs(b["c"][0]-x)<60 and abs(b["c"][1]-y)<60 and inside(x,y,b["p"]) for b in live): return d
        d+=.5
    return 40
BL=[]
for b in live:
    p=b["p"]; mask=0
    for i in range(min(len(p),30)):
        a,c=p[i],p[(i+1)%len(p)]; L=math.dist(a,c)
        if L<2.6: continue
        n=((c[1]-a[1])/L,-(c[0]-a[0])/L); m=((a[0]+c[0])/2,(a[1]+c[1])/2); d,q=near(BIG,*m); v=(q[0]-m[0],q[1]-m[1])
        if d<20 and v[0]*n[0]+v[1]*n[1]>.6*d: mask|=1<<i
    BL.append(dict(p=[[cl(x),cl(y)] for x,y in p],f=b["fl"],m=mask,k=b["k"]))
# ---------- own shopfront for every named shop, as close to its pin as possible ----------
OCCW=[]; BB=[(min(q[0] for q in b["p"]),min(q[1] for q in b["p"]),max(q[0] for q in b["p"]),max(q[1] for q in b["p"])) for b in live]
SQ={}
for i,b0 in enumerate(BB):
    for u in range(int(b0[0]//20),int(b0[2]//20)+1):
        for v in range(int(b0[1]//20),int(b0[3]//20)+1): SQ.setdefault((u,v),[]).append(i)
def hit(x,y,skip=-1): return any(i!=skip and inside(x,y,live[i]["p"]) for i in SQ.get((int(x//20),int(y//20)),()))
def wall_slots(x,y,R):
    for i,b in enumerate(live):
        b0=BB[i]
        if b0[0]-R>x or b0[2]+R<x or b0[1]-R>y or b0[3]+R<y: continue
        p=b["p"]
        for j in range(len(p)):
            a,c=p[j],p[(j+1)%len(p)]; L=math.dist(a,c)
            if L<2.9 or segd(x,y,a,c)[0]>R: continue
            t=((c[0]-a[0])/L,(c[1]-a[1])/L); yield i,a,t,(t[1],-t[0]),L
def clearance(o,n):
    d=1.0
    while d<40:
        if hit(o[0]+n[0]*d,o[1]+n[1]*d): return d
        d+=.5
    return 40
LAY={}; STAND=[]; import time; T0=time.time()
ORDER=[s for s in SH if not s["area"] and X0+30<s["c"][0]<X1-30 and Y0+30<s["c"][1]<Y1-30]
for s in ORDER:
    x,y=s["c"]; W0=min(9,max(3.2,len(s["n"])*.3)); best=None; dn=min((polyd(x,y,b["p"]) for i,b in enumerate(live) if BB[i][0]-60<x<BB[i][2]+60 and BB[i][1]-60<y<BB[i][3]+60),default=99)
    for i,a,t,n,L in wall_slots(x,y,34):
        m=(a[0]+t[0]*L/2,a[1]+t[1]*L/2)
        if hit(m[0]+n[0]*1.6,m[1]+n[1]*1.6,i) or hit(m[0]+n[0]*3.2,m[1]+n[1]*3.2,i): continue
        dr,q=near(RP,*m); v=(q[0]-m[0],q[1]-m[1]); dv=math.hypot(*v) or 1; cs=(n[0]*v[0]+n[1]*v[1])/dv
        if cs<.1: continue
        for w in sorted({min(W0,L*.96),min(max(3,W0*.7),L*.96)},reverse=True):
            k=w/2+L*.02
            while k<=L-w/2:
                c=(a[0]+t[0]*k,a[1]+t[1]*k); d=math.dist(c,(x,y)); base=d+9*(1-cs)+.25*min(dr,40)+(0 if w>=W0*.9 else 1.5)
                if best is None or base<best[0]:
                    for lv in range(min(3,live[i]["fl"]+1)):
                        if any(u[4]==lv and u[3]==i and math.dist(c,u[0])<(w+u[2])/2+.25 and u[1][0]*n[0]+u[1][1]*n[1]>.5 for u in OCCW): continue
                        if best is None or base+lv*13<best[0]: best=(base+lv*13,c,n,w,i,lv,d)
                        break
                k+=.6
    if best and (dn<=9 or best[6]<16):
        _,c,n,w,i,lv,d=best; OCCW.append((c,n,w,i,lv)); o=(c[0]+n[0]*(.26 if lv else .4),c[1]+n[1]*(.26 if lv else .4)); s["host"]="real building"; s["off"]=d
        LAY[id(s)]=dict(o=[cl(o[0]),cl(o[1])],n=[round(n[0],4),round(n[1],4)],w=cl(w),lv=lv,b=i,clear=clearance(o,n))
        for e in (4,9): stamp(c[0]+n[0]*e,c[1]+n[1]*e,4)
        continue
    # no building was mapped there: a small one on free ground next to the pin, facing the road
    w=max(4.2,min(8,len(s["n"])*.3)); dp=5.2; pick=None
    for dx in range(-24,25,2):
        for dy in range(-24,25,2):
            e=math.hypot(dx,dy)
            if e>24 or pick and e>=pick[0]: continue
            f=(x+dx,y+dy); dr,q=near(RP,*f)
            if dr<7 or dr>400: continue
            n=((q[0]-f[0])/dr,(q[1]-f[1])/dr); t=(-n[1],n[0]); pts=[(f[0]+t[0]*w*u-n[0]*g,f[1]+t[1]*w*u-n[1]*g) for u in(-.6,-.2,.2,.6) for g in(-2.5,0,2.6,5.6)]
            if any(hit(*p_) for p_ in pts) or min(near(RP,*p_)[0] for p_ in pts[1::4])<5.5 or any(math.dist(f,u)<11 for u in STAND): continue
            pick=(e,f,n)
    s["host"]="stand-in"
    if pick:
        _,f,n=pick; STAND.append(f); s["off"]=pick[0]; o=(f[0]+n[0]*.4,f[1]+n[1]*.4)
        LAY[id(s)]=dict(o=[cl(o[0]),cl(o[1])],n=[round(n[0],4),round(n[1],4)],w=cl(w),lv=0,b=-1,clear=clearance(o,n)); stamp(f[0]-n[0]*2.5,f[1]-n[1]*2.5,6); stamp(f[0]+n[0]*4,f[1]+n[1]*4,4)
    else: print("NO ROOM",s["n"])
OUT=[]
for s in SH:
    la,lo=geo.ll(*s["c"]); g=LAY.get(id(s)); e=dict(n=s["n"],k=s["k"],c=[cl(s["c"][0]),cl(s["c"][1])],ll=[round(la,6),round(lo,6)],src=s["src"],host=s.get("host","campus"),sign=g)
    if not(X0+30<s["c"][0]<X1-30 and Y0+30<s["c"][1]<Y1-30): e["far"]=1; e["host"]="far"
    for q in ("ph","note","alt"):
        if s.get(q): e[q]=s[q]
    OUT.append(e)
print("LAYOUT seconds",round(time.time()-T0,1)); OF=sorted(((s.get("off",0),s["n"]) for s in ORDER),reverse=True); print("LAYOUT placed",len(LAY),"of",len(ORDER),"| level",[sum(v["lv"]==k for v in LAY.values()) for k in range(4)],"| moved more than 12 m:",[(n,round(d)) for d,n in OF if d>12],"| far",[e["n"] for e in OUT if e.get("far")])
RD=[dict(r=r,n=nm if nm not in RW else "",p=[[cl(x),cl(y)] for x,y in q]) for q,r,nm in ROADS]
rw={r:w for w,r in RW.values()}
WT=[dict(w=11 if t["waterway"]=="river" else 4,p=[[cl(x),cl(y)] for x,y in q]) for p,t in W.values() if t.get("waterway") in("river","stream") and len(p)>1 for q in clip(resample(p,6))]
json.dump(dict(b=BL,shops=OUT,roads=RD,rw=rw,water=WT,missing=MISSING,villages=[dict(n=v["n"],te=v["te"],k=v["k"],c=[cl(v["c"][0]),cl(v["c"][1])]) for v in geo.villages() if X0+30<v["c"][0]<X1-30 and Y0+30<v["c"][1]<Y1-30],X0=X0,Y0=Y0,ZB=ZB),open(os.path.join(geo.DATA,"web_scene.json"),"w",encoding="utf8"),ensure_ascii=False)
np.savez_compressed(os.path.join(geo.DATA,"web_grids.npz"),Z=Z[::2,::2],OCC=OCC,TOWN=TOWN,WOOD=WOOD)
print("DUMP buildings",len(BL),"shops",len(OUT),"new small buildings",[s["n"] for s in OUT if s["sign"] and s["sign"]["b"]<0],"roads",len(RD),"water",len(WT),"grid",Z[::2,::2].shape)
