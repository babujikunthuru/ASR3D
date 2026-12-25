"""Shared loaders: OSM + Overture + shop list, in metres from the town centre. Environment variable TOWN picks the town (default paderu)."""
import os, csv, json, re, math
import xml.etree.ElementTree as ET
HERE=os.path.dirname(os.path.abspath(__file__))
TOWN=os.environ.get("TOWN","paderu"); PADERU=TOWN=="paderu"
TOWNS={"paderu":dict(o=(18.087,82.668),sw=(18.060,82.640),ne=(18.1245,82.700)),"chinthapalli":dict(o=(17.8705,82.3518),sw=(17.8460,82.3225),ne=(17.8995,82.3815))}
LAT0,LON0=TOWNS[TOWN]["o"]
DATA=os.path.join(HERE,"data") if PADERU else os.path.join(HERE,"data",TOWN)
OSM_FILES=("export.osm","map.osm",os.path.join("data","osm_new","fresh.osm"),os.path.join("data","osm_new","north.osm")) if PADERU else (os.path.join("data",TOWN,"town.osm"),)
KY=110574+1115*math.sin(math.radians(LAT0))**2*1.0
KX=111320*math.cos(math.radians(LAT0))
def xy(lat,lon): return ((lon-LON0)*KX,(lat-LAT0)*KY)
def ll(x,y): return (LAT0+y/KY, LON0+x/KX)

def osm():
    nodes,ntags,ways,rels={}, {}, {}, {}
    for f in OSM_FILES:   # newest last, so current edits win
        r=ET.parse(os.path.join(HERE,f)).getroot()
        tg=lambda e:{t.get("k"):t.get("v") for t in e.findall("tag")}
        for n in r.findall("node"):
            nodes[n.get("id")]=xy(float(n.get("lat")),float(n.get("lon")))
            t=tg(n)
            if t: ntags[n.get("id")]=t
        for w in r.findall("way"): ways[w.get("id")]=([d.get("ref") for d in w.findall("nd")],tg(w))
        for q in r.findall("relation"): rels[q.get("id")]=([(m.get("type"),m.get("ref"),m.get("role")) for m in q.findall("member")],tg(q))
    W={i:([nodes[k] for k in nd if k in nodes],t) for i,(nd,t) in ways.items()}
    return nodes,ntags,W,rels

def rings_of(rel,W):
    """Join outer member ways of a multipolygon into closed rings (complete ones only)."""
    segs=[list(W[r][0]) for ty,r,ro in rel[0] if ty=="way" and ro!="inner" and r in W and len(W[r][0])>1]
    out=[]
    while segs:
        c=segs.pop()
        go=True
        while c[0]!=c[-1] and go:
            go=False
            for i,s in enumerate(segs):
                if s[0]==c[-1]: c+=s[1:]
                elif s[-1]==c[-1]: c+=s[::-1][1:]
                else: continue
                segs.pop(i); go=True; break
        if c[0]==c[-1] and len(c)>3: out.append(c)
    return out

def buildings(raw=False):
    out=[]
    L=[]; seen=set()
    for f in ("buildings.csv","buildings_north.csv") if PADERU else ("buildings.csv",):
        for r in csv.DictReader(open(os.path.join(DATA,f),encoding="utf8")):
            if r["id"] not in seen: seen.add(r["id"]); L.append(r)
    for r in L:
        ring=r["wkt"].split("((")[1].split(")")[0]
        p=[xy(float(b),float(a)) for a,b in (q.split() for q in ring.split(","))][:-1]
        ar=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))/2
        if ar<0: p.reverse()
        if abs(ar)>6: out.append(dict(p=p,a=abs(ar),k=r["class"]))
    if raw or PADERU: return out
    fl=os.path.join(DATA,"floors.csv")                       # measured heights (see use_heights.py)
    if os.path.exists(fl):
        F={(r["x"],r["y"]):int(r["floors"]) for r in csv.DictReader(open(fl))}
        for b in out: b["rf"]=F.get((str(round(b["p"][0][0],2)),str(round(b["p"][0][1],2))))
        for u in json.load(open(os.path.join(DATA,"unmapped.json"))):   # seen by satellite, not in any building map
            p=[xy(*q) for q in u["p"]]; ar=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(4))/2
            if ar<0: p.reverse()
            out.append(dict(p=p,a=abs(ar),k="",rf=u["f"]))
    return out

def inside(x,y,p):
    c=False
    for i in range(len(p)):
        (x1,y1),(x2,y2)=p[i-1],p[i]
        if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: c=not c
    return c
def segd(x,y,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/L))
    q=(a[0]+t*dx,a[1]+t*dy); return math.hypot(x-q[0],y-q[1]),q
def polyd(x,y,p): return 0.0 if inside(x,y,p) else min(segd(x,y,p[i-1],p[i])[0] for i in range(len(p)))

DUP={"Paderu Bus Stand","GMR Polytechnic Boys Hostel","Government Residencial Polytechnic College","Medical College",
     "Integrated Tribal Development Agency Itda","Punjab National Bank - ATM","Paderu","GES Dokuluru","Vasavi Electricals and Hardware"}
# real places found after the first map: name, kind, lat, lon, whole-area?, source
EXTRA=[("Novani Ceiling Enterprises","hardware_store",18.1112763,82.6744464,0,"osm"),("Tea Treat","cafe",18.1113489,82.6744779,0,"osm"),("SRK Kirana","kirana",18.1114099,82.6744934,0,"osm"),("My Store Furniture","furniture",18.111461,82.6745115,0,"osm"),
 ("Petrol bunk","fuel",18.0903111,82.6687937,1,"osm"),("Petrol bunk","fuel",18.0995273,82.6726662,1,"osm"),("Union Bank of India ATM","atm",18.0872821,82.6678904,0,"osm"),
 ("Public toilets","toilets",18.0875123,82.6680084,1,"osm"),("Indira Gandhi statue","statue",18.0878572,82.6684818,1,"osm"),("Alluri Sitarama Raju statue","statue",18.0877591,82.6681843,1,"osm"),
 ("Chinthalaveedhi Post Office","post_office",18.108848,82.673679,0,"overture"),("Old Bus Stand","bus_station",18.080353,82.664689,1,"overture"),("APSRTC Bus Depot, Paderu","bus_station",18.088544,82.669387,1,"osm"),
 ("Kanaka Rao Kirana & General Store","shop",18.080503,82.664323,0,"web"),("Vanjangi Tribal Abbai","travel",18.08316,82.66738,0,"overture"),("Vanjangi Camping Tents","travel",18.0894,82.66878,0,"overture")]
MISSING2=["Sri Venkataramana Theatre","Sri Venkateswara Inn","Lakshmi Clinic","Apple Dental Clinic","Sri Modamamba Vidya Mandira"]
FIX={"Chiutalaveedhi":"Chinthalaveedhi"}
BAD_TE={"Chinna Kotturu"}      # its Telugu name on the map is a different village
# Chinthapalli: places on the open maps that are not in the user's list
EXTRA_CHINTHAPALLI=[("Coffee Guesthouse","lodge",17.8644673,82.3551252,0,"osm"),("Delhivery Courier and Cargo","office",17.86835,82.3529,0,"osm"),
 ("Bajaj Motorcycles (Varun Motors)","showroom",17.86569,82.35562,0,"overture"),("Govt Primary School","school",17.87011,82.35133,0,"overture"),
 # Government of India, PMGSY rural facilities (geo-tagged on the spot, 2019)
 ("GTWA High School","school",17.87348585,82.35018596,0,"gov"),("Santha (weekly market)","market",17.87281469,82.34887185,1,"gov"),("Grama Panchayat Office, Chintapalli","gov_office",17.87066856,82.35064104,0,"gov"),
 ("Grama Panchayat Office, Chowdupalli","gov_office",17.88630774,82.34230915,0,"gov"),("Agriculture Market Yard, Chowdupalli","market",17.88214847,82.34505277,0,"gov"),("RITI (ITI), Pentapadu","college",17.85703914,82.32284963,0,"gov")]
def villages():
    o=[]
    for n in ET.parse(os.path.join(HERE,"data","osm_new","fresh.osm") if PADERU else os.path.join(DATA,"town.osm")).getroot().findall("node"):
        t={x.get("k"):x.get("v") for x in n.findall("tag")}
        if t.get("place") in("village","hamlet","quarter","neighbourhood") and "name" in t: o.append(dict(n=FIX.get(t["name"],t["name"]),te=re.sub(r"\s*(\(.*?\)|-2)","","" if t["name"] in BAD_TE else t.get("name:te","")),k=t["place"],c=xy(float(n.get("lat")),float(n.get("lon")))))
    return o
def shops():
    if not PADERU:
        import userlist; return userlist.merge([dict(n=n,k=k,c=xy(la,lo),area=bool(a),src=s_) for n,k,la,lo,a,s_ in EXTRA_CHINTHAPALLI],[],xy)
    s=open(os.path.join(HERE,"Paderu 3D shop map.html"),encoding="utf8").read()
    D=json.loads(re.search(r"const D=(\{.*?\});\n",s,re.S).group(1))
    out=[]
    for p in D["places"]:
        c=xy(*p["ll"]) if "ll" in p else tuple(p["c"])
        out.append(dict(n=p["n"],k=p["k"],c=c,area=bool(p.get("area")),src="pluscode" if "ll" in p else "osm"))
    P=list(csv.DictReader(open(os.path.join(HERE,"data","places.csv"),encoding="utf8")))
    for r in P:
        la,lo=float(r["lat"]),float(r["lon"])
        if abs(la-18.080595)<2e-6 and abs(lo-82.663994)<2e-6: continue      # shared fallback point
        if r["name"] in DUP or not r["cat"] or "camp" in r["name"].lower() or r["cat"]=="travel_service": continue
        out.append(dict(n=r["name"],k=r["cat"],c=xy(la,lo),area=False,src="overture",conf=float(r["confidence"])))
    out+=[dict(n=n,k=k,c=xy(la,lo),area=bool(a),src=s_) for n,k,la,lo,a,s_ in EXTRA]
    for o in out:
        if o["n"]=="Government Hospital Paderu": o["k"]="hospital"
    import userlist; return userlist.merge(out,list(D["missing"])+[m for m in MISSING2 if m not in D["missing"]],xy)
