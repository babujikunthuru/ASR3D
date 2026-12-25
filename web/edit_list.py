"""One-time source edit: use the user's spreadsheet, extend the map north, one shopfront per shop, far-away pins."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def edit(name, pairs):
    path = os.path.join(HERE, name)
    text = open(path, encoding="utf8").read()
    for old, new, *n in pairs:
        assert text.count(old) == (n[0] if n else 1), (name, text.count(old), old[:90])
        text = text.replace(old, new)
    open(path, "w", encoding="utf8").write(text)


edit("../geo.py", [
    ('os.path.join("data","osm_new","fresh.osm")):   #', 'os.path.join("data","osm_new","fresh.osm"),os.path.join("data","osm_new","north.osm")):   #'),
    ('''    for r in csv.DictReader(open(os.path.join(HERE,"data","buildings.csv"),encoding="utf8")):
''', '''    L=[]; seen=set()
    for f in ("buildings.csv","buildings_north.csv"):
        for r in csv.DictReader(open(os.path.join(HERE,"data",f),encoding="utf8")):
            if r["id"] not in seen: seen.add(r["id"]); L.append(r)
    for r in L:
'''),
    ("EXTRA=[(", '''EXTRA=[("Novani Ceiling Enterprises","hardware_store",18.1112763,82.6744464,0,"osm"),("Tea Treat","cafe",18.1113489,82.6744779,0,"osm"),("SRK Kirana","kirana",18.1114099,82.6744934,0,"osm"),("My Store Furniture","furniture",18.111461,82.6745115,0,"osm"),
 ('''),
    ('    return out,list(D["missing"])+[m for m in MISSING2 if m not in D["missing"]]',
     '    import userlist; return userlist.merge(out,list(D["missing"])+[m for m in MISSING2 if m not in D["missing"]],xy)')])
edit("../fetch_terrain.py", [("int(fy(18.120))", "int(fy(18.135))")])
edit("fetch_sat.py", [("near=(82.640,18.060,82.700,18.110)", "near=(82.640,18.060,82.700,18.1245)")])

LAYOUT = '''# ---------- own shopfront for every named shop, as close to its pin as possible ----------
OCCW=[]; BB=[(min(q[0] for q in b["p"]),min(q[1] for q in b["p"]),max(q[0] for q in b["p"]),max(q[1] for q in b["p"])) for b in live]
def hit(x,y,skip=-1): return any(b0[0]<=x<=b0[2] and b0[1]<=y<=b0[3] and i!=skip and inside(x,y,live[i]["p"]) for i,b0 in enumerate(BB))
def wall_slots(x,y,R):
    for i,b in enumerate(live):
        b0=BB[i]
        if b0[0]-R>x or b0[2]+R<x or b0[1]-R>y or b0[3]+R<y: continue
        p=b["p"]
        for j in range(len(p)):
            a,c=p[j],p[(j+1)%len(p)]; L=math.dist(a,c)
            if L<2.9 or segd(x,y,a,c)[0]>R: continue
            t=((c[0]-a[0])/L,(c[1]-a[1])/L); yield i,a,t,(t[1],-t[0]),L
LAY={}; STAND=[]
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
            if dr<7 or dr>45: continue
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
    for q in ("ph","note"):
        if s.get(q): e[q]=s[q]
    OUT.append(e)
OF=sorted(((s.get("off",0),s["n"]) for s in ORDER),reverse=True); print("LAYOUT placed",len(LAY),"of",len(ORDER),"| level",[sum(v["lv"]==k for v in LAY.values()) for k in range(4)],"| moved more than 12 m:",[(n,round(d)) for d,n in OF if d>12],"| far",[e["n"] for e in OUT if e.get("far")])
'''
path = os.path.join(HERE, "dump_scene.py"); text = open(path, encoding="utf8").read()
a = text.index("SG={}\n"); b = text.index("RD=[dict(")
text = text[:a] + LAYOUT + text[b:]
old = '.replace("if r: ROADS.append","ROADS.append")'
assert text.count(old) == 1
text = text.replace(old, old + '.replace("geo.xy(18.110,82.700)","geo.xy(18.1245,82.700)")')
text = text.replace('"signs",sum(bool(s["sign"]) for s in OUT),"unhosted",[s["n"] for s in OUT if s["sign"] and s["sign"]["b"]<0]', '"new small buildings",[s["n"] for s in OUT if s["sign"] and s["sign"]["b"]<0]')
open(path, "w", encoding="utf8").write(text)

edit("pack.py", [
    ("np.arange(X0+8,X0+264*24-8,st),np.arange(Y0+8,Y0+230*24-8,st)", "np.arange(X0+8,X0+(GNX-1)*24-8,st),np.arange(Y0+8,Y0+(GNY-1)*24-8,st)"),
    ('OCC=g["OCC"]; TOWN=g["TOWN"]', 'OCC=g["OCC"]; TOWN=g["TOWN"]; GNY,GNX=g["Z"].shape; SC=8   # SC: position steps per metre'),
    ("clip(0,461)", "clip(0,TOWN.shape[0]-1)"), ("clip(0,529)", "clip(0,TOWN.shape[1]-1)"),
    ("np.stack([tx-X0,ty-Y0],1)*10", "np.stack([tx-X0,ty-Y0],1)*SC"), ("np.round(pts*10)", "np.round(pts*SC)"),
    ("nx=265,ny=231", "nx=GNX,ny=GNY,sc=SC")])

edit("src/town.js", [
    ("p.push([bxy[k*2]/10+X0,bxy[k*2+1]/10+Y0])", "p.push([bxy[k*2]/M.sc+X0,bxy[k*2+1]/M.sc+Y0])"),
    ("export const loadImg=", "const FZ=bin(B.fz,Int16Array);export const hgtFar=(x,y)=>{const b=M.fbb,i=Math.max(0,Math.min(M.fnx-1,Math.round((x-b[0])/(b[2]-b[0])*(M.fnx-1)))),j=Math.max(0,Math.min(M.fny-1,Math.round((y-b[1])/(b[3]-b[1])*(M.fny-1))));return FZ[j*M.fnx+i]/10};\nexport const loadImg="),
    ("const shopCell=k=>/mobiles|electronics/.test(k)?24:/restaurant/.test(k)?25:", "const shopCell=k=>/mobiles|electronics/.test(k)?24:/clothing|tailor/.test(k)?21:/kirana|supermarket|fancy|footwear|xerox|juice|wines|coffee/.test(k)?20:/furniture|motorcycle|showroom/.test(k)?23:/jewellery/.test(k)?27:/salon|coaching|travel/.test(k)?30:/restaurant|cafe|chicken/.test(k)?25:"),
    # icons
    ("o:'M5 9h14l-1 11H6zM9 9a3 3 0 0 1 6 0'},", "o:'M5 9h14l-1 11H6zM9 9a3 3 0 0 1 6 0',d:'M8 4L3 8l3 4 2-1v9h8v-9l2 1 3-4-5-4a4 4 0 0 1-8 0z',r:'M5.500 13a3.500 3.500 0 1 0 .1 7a3.500 3.500 0 0 0-.1-7zM18.500 13a3.500 3.500 0 1 0 .1 7a3.500 3.500 0 0 0-.1-7zM5.500 16.500l4-6h6l3 6M15.500 10.500L14 7h3'},"),
    ("/restaurant|party/.test(k)?'f'", "/clothing|tailor|footwear|salon|jewellery/.test(k)?'d':/motorcycle|showroom/.test(k)?'r':/restaurant|party|cafe|juice|chicken/.test(k)?'f'"),
    ("/school|college/.test(k)?'s'", "/school|college|coaching/.test(k)?'s'"),
    ("/restaurant|party/.test(k)?['#b9281e','#ffe9a8']:", "/clothing|tailor/.test(k)?['#b01e63','#ffffff']:/footwear/.test(k)?['#7a3b1a','#ffe9c4']:/salon/.test(k)?['#d1357f','#ffffff']:/jewellery/.test(k)?['#7a0f1c','#ffd75e']:/fancy|xerox/.test(k)?['#e05a12','#ffffff']:/kirana|supermarket/.test(k)?['#1f7a34','#fff27a']:/wines/.test(k)?['#4a1030','#ffe27a']:/showroom|motorcycle/.test(k)?['#1c2f8a','#ffffff']:/furniture|coffee/.test(k)?['#5a3a1c','#ffe9c4']:/gov_office|post_office/.test(k)?['#9c1c1c','#ffffff']:/coaching/.test(k)?['#1b656c','#ffffff']:/cafe|juice|chicken/.test(k)?['#c4511a','#fff3c8']:/restaurant|party/.test(k)?['#b9281e','#ffe9a8']:"),
    ("export const label=k=>({", "export const label=k=>({clothing:'Clothes shop',tailor:'Tailor',salon:'Salon',clinic:'Clinic',cafe:'Cafe',juice:'Juice shop',chicken:'Chicken shop',kirana:'Kirana and general store',supermarket:'Supermarket',fancy:'Fancy and gift shop',xerox:'Xerox and stationery',jewellery:'Jewellery',footwear:'Footwear',motorcycle_repair:'Bike and car service',showroom:'Bike showroom',gov_office:'Government office',coaching:'Coaching centre',wines:'Liquor shop',furniture:'Furniture and home needs',coffee_shop:'Coffee products',")])

edit("src/landmarks.js", [
    ("for(const s of M.shops){const[bg,fg]", "for(const s of M.shops){if(s.far)continue;const[bg,fg]"),
    ("if(!s.sign)continue}\n", "if(!s.sign&&best)continue}\n"),
    ("const camp=/school|college|hospital|bus_station/", "const camp=/school|college|hospital|bus_station|office/")])

edit("src/main.js", [
    ("/10+M.X0", "/M.sc+M.X0", 3), ("/10+M.Y0", "/M.sc+M.Y0", 3),
    ("s.z3=(s.sign?bld", "s.z3=(s.far?W.hgtFar(...s.c)+20:s.sign?bld"),
    ("&&(!walk||d<130&&s.g!=='v')&&d<9000;", "&&(!walk||d<130&&s.g!=='v')&&d<(s.far?22000:9000);"),
    ("+(s.g==='m'?-250:", "+(s.far?-3000:s.g==='m'?-250:"),
    ("const toShop=s=>{sel=s;card(s);if(walk)return;", "const toShop=s=>{sel=s;card(s);if(walk)return;if(s.far){const k=Math.min(1,2300/Math.hypot(...s.c));go({x:s.c[0]*k,y:s.c[1]*k,d:3600,po:1.12,az:Math.atan2(-s.c[0],s.c[1])},1800);return}"),
    ("const SRC={", "const SRC={list:'Location from your Excel list',"),
    ("$('cs').textContent=SRC[s.src]+(", "$('cp1').hidden=!s.ph;$('cp1').textContent=s.ph?'Call '+s.ph:'';$('cp1').href='tel:'+(s.ph||'').replace(/[^+\\d]/g,'');for(const i of['wt','rt'])$(i).hidden=!!s.far;$('cs').textContent=SRC[s.src]+(s.note?'. '+s.note:'')+(s.far?'. About '+Math.round(Math.hypot(...s.c)/1000)+' km from the town centre, outside the 3D streets':'')+("),
    ("['m','Mobiles'],", "['m','Mobiles'],['d','Clothes and beauty'],"),
    ("['g','Petrol bunks'],", "['g','Petrol bunks'],['r','Bikes'],"),
    ("m.visible=m.position.distanceTo(cam.position)<1500}", "m.visible=m.position.distanceTo(cam.position)<(low?600:1500)}"),
    ("mine.forEach(put)", "mine.filter(d=>!M.shops.some(s=>s.n.toLowerCase()===d.n.toLowerCase())).forEach(put)"),
    # boards placed by the user stay on their wall even when building numbers change
    ("host:'real building'};if(d.b>=0&&bld[d.b]){const p=bld[d.b].p;", "host:'real building'};const ed=b=>Math.min(...b.p.map((a,i)=>{const c=b.p[(i+1)%b.p.length],dx=c[0]-a[0],dy=c[1]-a[1],L=dx*dx+dy*dy||1,t=clamp(((d.x-a[0])*dx+(d.y-a[1])*dy)/L,0,1);return Math.hypot(a[0]+dx*t-d.x,a[1]+dy*t-d.y)}));if(d.b>=0&&!(bld[d.b]&&ed(bld[d.b])<3)){let m=4;d.b=-1;bld.forEach((b,i)=>{if(Math.abs(b.c[0]-d.x)<80&&Math.abs(b.c[1]-d.y)<80){const e=ed(b);if(e<m){m=e;d.b=i}}})}if(d.b>=0&&bld[d.b]){const p=bld[d.b].p;")])
edit("src/page.html", [('<a class="b" id="gm"', '<a class="b" id="cp1" hidden></a><a class="b" id="gm"')])
print("edited")
