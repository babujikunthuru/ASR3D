"""Turns the raw map data into the files the app carries: road network, warnings, village boards, rivers, search list, 3D town.
Run after extract_osm.py and fetch_overture.py:  python build_region.py"""
import os, sys, json, math, pickle, re, struct, time, hashlib, subprocess
from collections import Counter, defaultdict
import numpy as np, duckdb, shapely
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "raw"); ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(os.path.dirname(HERE), "static", "data"); os.makedirs(OUT, exist_ok=True)
import area as area_
AREA = area_.make()[0]; shapely.prepare(AREA); W, S, E, N = AREA.bounds
KY = 110680.0; KX = 111320 * math.cos(math.radians((S + N) / 2)); T0 = time.time()
def log(*a): print(f"{time.time()-T0:5.0f}s", *a, flush=True)
def dist(a, b): return math.hypot((a[0] - b[0]) * KY, (a[1] - b[1]) * 111320 * math.cos(math.radians(a[0])))   # (lat, lon) pairs, metres
def dump(name, o):
    p = os.path.join(OUT, name); open(p, "w", encoding="utf8").write(json.dumps(o, ensure_ascii=False, separators=(",", ":"))); log(name, os.path.getsize(p) // 1024, "KB")

nodes, ways, rels = {}, {}, []
for f in ("south.pickle", "east.pickle"):
    a, b, c = pickle.load(open(os.path.join(RAW, f), "rb")); nodes.update(a); ways.update(b); rels += c
rels = [([tuple(m) for m in r[0]], r[1]) for r in {(tuple(r[0]), r[1]) for r in rels}]
k_ = list(nodes); in_ = shapely.contains_xy(AREA, [nodes[k][1] for k in k_], [nodes[k][0] for k in k_]); nodes = {k: nodes[k] for k, y in zip(k_, in_) if y}
k_ = list(ways); xy = np.array([(q[2], q[1]) for k in k_ for q in ways[k][0]]); in_ = shapely.contains_xy(AREA, xy[:, 0], xy[:, 1]); at_ = np.cumsum([0] + [len(ways[k][0]) for k in k_]); ways = {k: ways[k] for i, k in enumerate(k_) if in_[at_[i]:at_[i + 1]].any()}; del xy, in_, at_, k_   # only what touches the area
rels = [r for r in rels if any(m[0] == "w" and m[1] in ways for m in r[0])]
log("nodes", len(nodes), "ways", len(ways), "restrictions", len(rels))

# ---------- villages and where each one begins ----------
SIZE = {"city": 9000, "town": 2500, "village": 900, "hamlet": 500}
def plain(s): return re.sub(r"\s+", " ", s or "").strip()
def is_latin(s): return bool(s) and all(ord(c) < 0x250 for c in s)
V = []
for la, lo, t in nodes.values():
    if t.get("place") not in SIZE: continue
    en = next((plain(t[k]) for k in ("name:en", "name", "int_name") if is_latin(t.get(k))), ""); te = t.get("name:te") or ("" if is_latin(t.get("name", "")) else t.get("name", ""))
    te = re.sub(r"\s*(\(.*?\)|-2)", "", te) if any(0xC00 <= ord(c) < 0xC80 for c in te) else ""
    if en or te: V.append(dict(n=en or te, te=te, la=la, lo=lo, k=t["place"]))
order = {"city": 0, "town": 1, "village": 2, "hamlet": 3}; V.sort(key=lambda v: order[v["k"]])
# spelling used in the user's own lists
for v in V:
    if dist((v["la"], v["lo"]), (17.8705, 82.3518)) < 2500 and v["n"].lower().startswith(("chintap", "chintha")): v["n"], v["te"] = "Chinthapalli", "చింతపల్లి"
log("villages", Counter(v["k"] for v in V), "with Telugu name", sum(1 for v in V if v["te"]))
C = 50.0; gx = lambda lo: (lo - W) * KX / C; gy = lambda la: (la - S) * KY / C; NX, NY = int(gx(E)) + 1, int(gy(N)) + 1
b = duckdb.sql(f"select lat, lon from '{os.path.join(RAW, 'buildings.parquet').replace(chr(92), '/')}' where lon between {W} and {E} and lat between {S} and {N}").fetchnumpy()
H = np.zeros((NY, NX), np.float32); np.add.at(H, (gy(b["lat"]).astype(int).clip(0, NY - 1), gx(b["lon"]).astype(int).clip(0, NX - 1)), 1)
dens = ndimage.uniform_filter(H, 5) * 25; urban = ndimage.binary_closing(dens >= 8, iterations=4) & (ndimage.uniform_filter(H, 3) > 0)
P = np.array([(gy(v["la"]), gx(v["lo"])) for v in V]); cells = np.argwhere(urban); best = np.full(len(cells), 9.0); lab = np.full(len(cells), -1)
for k, R in SIZE.items():
    ids = np.array([i for i, v in enumerate(V) if v["k"] == k], int)
    if not len(ids): continue
    d, j = cKDTree(P[ids]).query(cells + .5); r = d * C / R
    if k == "city": r = np.where(r < .6, 0, r)
    m = (r < best) & (r <= 1); best[m] = r[m]; lab[m] = ids[j[m]]
L = np.zeros((NY, NX), np.int32); L[cells[:, 0], cells[:, 1]] = lab + 1
comp, _ = ndimage.label(L > 0); keep = np.zeros((NY, NX), bool)
for i, v in enumerate(V):      # houses count as this village only when they join up with its centre
    y, x = int(P[i][0]), int(P[i][1]); w = 10; y0, x0 = max(0, y - w), max(0, x - w); win = L[y0:y + w + 1, x0:x + w + 1] == i + 1
    if win.any():
        for c in set(comp[y0:y + w + 1, x0:x + w + 1][win]):
            R = int(SIZE[v["k"]] / C) + 2; sl = (slice(max(0, y - R), y + R), slice(max(0, x - R), x + R)); keep[sl] |= (comp[sl] == c) & (L[sl] == i + 1)
L[~keep] = 0
yy, xx = np.mgrid[-5:6, -5:6]; lone = 0
for i, v in enumerate(V):
    y, x = int(P[i][0]), int(P[i][1]); w = 6
    if not (L[max(0, y - w):y + w + 1, max(0, x - w):x + w + 1] == i + 1).any():
        lone += 1; r = 4 if v["k"] == "village" else 3
        for dy, dx in zip(*np.where(yy * yy + xx * xx <= r * r)):
            q, p = y + dy - 5, x + dx - 5
            if 0 <= q < NY and 0 <= p < NX and L[q, p] == 0: L[q, p] = i + 1
log("village areas done;", lone, "villages without mapped houses use a small circle")
def label(la, lo):
    y, x = int(gy(la)), int(gx(lo)); return int(L[y, x]) if 0 <= y < NY and 0 <= x < NX else 0

# ---------- road network ----------
CLS = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "track", "path"]
SPEED = [90, 62, 52, 46, 40, 30, 22, 12, 14, 12, 5]
SAME = {"road": "unclassified", "footway": "path", "pedestrian": "path", "steps": "path", "bridleway": "path", "cycleway": "path"}
F = dict(fwd=1, back=2, round=4, bridge=8, tunnel=16, nocar=32, nofoot=64, link=128, rough=256, island=512, nobike=1024)
ROUGH = {"unpaved", "gravel", "dirt", "ground", "earth", "mud", "sand", "compacted", "fine_gravel", "grass", "pebblestone", "rock"}
R = {}
for i, (p, t) in ways.items():
    h = t.get("highway")
    if not h or t.get("area") == "yes": continue
    link = h.endswith("_link"); c = SAME.get(h, h.replace("_link", ""))
    if c not in CLS: continue
    if t.get("access") in ("no", "private") and t.get("motor_vehicle") not in ("yes", "permissive", "designated", "destination") and t.get("foot") not in ("yes", "designated"): continue
    R[i] = (p, t, CLS.index(c), link)
use = Counter()
for p, *_ in R.values():
    for n in p: use[n[0]] += 1
    use[p[0][0]] += 1; use[p[-1][0]] += 1
nid, nla, nlo = {}, [], []
def node(n):
    if n[0] not in nid: nid[n[0]] = len(nla); nla.append(n[1]); nlo.append(n[2])
    return nid[n[0]]
names, nameix = [""], {"": 0}
def nm(s):
    if s not in nameix: nameix[s] = len(names); names.append(s)
    return nameix[s]
KIND = dict(bump=1, signal=2, rail=3, toll=4, bridge=5, ford=6, village_in=10, village_out=11)
def kind_at(t):
    if t.get("traffic_calming") not in (None, "no", "island", "choker", "chicane"): return "bump"
    if t.get("highway") == "traffic_signals": return "signal"
    if t.get("railway") == "level_crossing": return "rail"
    if t.get("barrier") == "toll_booth": return "toll"
    if t.get("ford") in ("yes", "stepping_stones"): return "ford"
ed = []; shp = []; ev = []; wayedges = defaultdict(list); riverlines, rivermeta = [], []
for i, (p, t) in ways.items():
    if t.get("waterway") in ("river", "stream", "canal") and t.get("tunnel") not in ("yes", "culvert"): riverlines.append(shapely.LineString([(q[2], q[1]) for q in p])); rivermeta.append((t["waterway"], next((plain(t[k]) for k in ("name:en", "name") if is_latin(t.get(k))), "")))
rtree = shapely.STRtree(riverlines); log("water lines", Counter(k for k, _ in rivermeta), "named", sum(1 for _, n in rivermeta if n))
turnsum = lambda p: sum(abs((math.atan2(p[k + 1][2] - p[k][2], p[k + 1][1] - p[k][1]) - math.atan2(p[k][2] - p[k - 1][2], p[k][1] - p[k - 1][1]) + math.pi) % (2 * math.pi) - math.pi) for k in range(1, len(p) - 1))
for i, (p, t, c, link) in R.items():
    p = [n for k, n in enumerate(p) if k == 0 or n[0] != p[k - 1][0]]
    if len(p) < 2: continue
    fl = (F["link"] if link else 0) | (F["bridge"] if t.get("bridge", "no") != "no" else 0) | (F["tunnel"] if t.get("tunnel", "no") not in ("no", "culvert") else 0)
    rnd = t.get("junction") in ("roundabout", "circular"); one = t.get("oneway", "yes" if rnd or c == 0 else "no")
    fl |= F["round"] if rnd else 0; fl |= F["back"] if one == "-1" else F["fwd"] if one in ("yes", "1", "true") else F["fwd"] | F["back"]
    mv = t.get("motor_vehicle", t.get("vehicle", "")); w = t.get("width", "")
    if c == 10 or mv in ("no", "private") or t.get("motorcar") == "no": fl |= F["nocar"]
    if c == 10 and t.get("motorcycle") not in ("yes", "designated") or mv in ("no", "private") or t.get("motorcycle") == "no": fl |= F["nobike"]
    if t.get("foot") == "no" or c == 0: fl |= F["nofoot"]
    if t.get("surface") in ROUGH or t.get("tracktype") in ("grade3", "grade4", "grade5"): fl |= F["rough"]
    m = sum(dist(p[k - 1][1:], p[k][1:]) for k in range(1, len(p))); bend = math.degrees(turnsum(p)) / max(m, 200) * 1000      # degrees of turning per km: ghat roads are slow
    sp = SPEED[c] * (.75 if link else 1) * (.6 if fl & F["rough"] and c < 9 else 1) / (1 + min(bend, 2500) / 1300)
    try: sp = min(sp, float(re.match(r"\d+", t["maxspeed"]).group()))
    except (KeyError, AttributeError): pass
    name = next((plain(t[k]) for k in ("name:en", "name") if is_latin(t.get(k))), ""); ni = nm(name + "\t" + plain(t.get("ref", "")).replace(";", " / ")) if name or t.get("ref") else 0
    s = 0
    for k in range(1, len(p)):
        if k < len(p) - 1 and use[p[k][0]] < 2: continue
        q = p[s:k + 1]; s = k; e = len(ed); d = 0.0; a, z = node(q[0]), node(q[-1]); mid = []
        for j in range(len(q)):
            if j: d += dist(q[j - 1][1:], q[j][1:])
            kd = kind_at(nodes[q[j][0]][2]) if q[j][0] in nodes else None
            if kd and (j < len(q) - 1 or k == len(p) - 1 or kd != "signal"): ev.append((e, d, KIND[kd], 0))
            if 0 < j < len(q) - 1: mid.append((q[j][1], q[j][2]))
        ln = shapely.LineString([(x[2], x[1]) for x in q]); hit = None
        if c < 10:
            for w_ in rtree.query(ln, predicate="intersects"):
                kd, rn = rivermeta[w_]
                if hit is None or (kd == "river", bool(rn)) > (hit[0] == "river", bool(hit[1])): hit = (kd, rn, ln.intersection(riverlines[w_]))
        if fl & F["bridge"]: ev.append((e, d / 2, KIND["bridge"], nm("\t" + hit[1]) if hit and hit[1] else 0))
        elif hit and hit[0] == "river" and not fl & F["tunnel"]:       # a road over a river that nobody marked as a bridge
            g = hit[2]; g = g if g.geom_type == "Point" else shapely.get_coordinates(g)[0]; g = g if hasattr(g, "x") else shapely.Point(g)
            ev.append((e, float(np.clip(ln.project(g, normalized=True), 0, 1)) * d, KIND["bridge"] if c <= 4 else KIND["ford"], nm("\t" + hit[1]) if hit[1] else 0))
        if c < 10:                                                       # village boundary crossings
            prev = label(*q[0][1:]); d0 = 0.0
            for j in range(1, len(q)):
                sl = dist(q[j - 1][1:], q[j][1:]); st = max(1, int(sl / 10))
                for u in range(1, st + 1):
                    now = label(q[j - 1][1] + (q[j][1] - q[j - 1][1]) * u / st, q[j - 1][2] + (q[j][2] - q[j - 1][2]) * u / st)
                    if now != prev:
                        at = d0 + sl * (u - .5) / st
                        if prev: ev.append((e, at, KIND["village_out"], prev - 1))
                        if now: ev.append((e, at, KIND["village_in"], now - 1))
                        prev = now
                d0 += sl
        ed.append((a, z, max(d, .5), c, max(3, round(sp)), fl, ni)); shp.append(mid); wayedges[i].append(e)
log("junctions", len(nla), "road pieces", len(ed), "km", round(sum(e[2] for e in ed) / 1000)); log("events", {k: sum(1 for x in ev if x[2] == v) for k, v in KIND.items()})

# pieces not joined to the main network
par = list(range(len(nla)))
def find(x):
    while par[x] != x: par[x] = par[par[x]]; x = par[x]
    return x
for e in ed: par[find(e[0])] = find(e[1])
big = Counter(find(e[0]) for e in ed).most_common(1)[0][0]; isl = [find(e[0]) != big for e in ed]; log("pieces cut off from the network", sum(isl))
# one-way traps are handled by the search itself; turn restrictions become (from piece, via node, to piece)
ban = []; atnode = defaultdict(list)
for e, x in enumerate(ed):
    for v in {x[0], x[1]}: atnode[v].append(e)
for mem, kind in rels:
    f = [r for t_, r, ro in mem if ro == "from"]; to = [r for t_, r, ro in mem if ro == "to"]; via = [r for t_, r, ro in mem if ro == "via" and t_ == "n"]
    if len(f) != 1 or len(to) != 1 or len(via) != 1 or via[0] not in nid: continue
    v = nid[via[0]]; src = [e for e in atnode[v] if e in wayedges.get(f[0], ())]; dst = [e for e in atnode[v] if e in wayedges.get(to[0], ())]
    if not src or not dst: continue
    if kind.startswith("no_"): ban += [(x, v, z) for x in src for z in dst]
    elif kind.startswith("only_"): ban += [(x, v, z) for x in src for z in atnode[v] if z not in dst and z != x]
log("banned turns", len(ban))

q6 = lambda v: int(round(v * 1e6)); sx, sy, so = [], [], [0]
for (a, z, *_), mid in zip(ed, shp):
    y, x = q6(nla[a]), q6(nlo[a]); pts = [(q6(u), q6(v)) for u, v in mid] + [(q6(nla[z]), q6(nlo[z]))]
    for k, (py, px) in enumerate(pts):
        n = max(1, math.ceil(max(abs(py - y), abs(px - x)) / 32000)); y0, x0 = y, x
        for u in range(1, n + 1):
            if k == len(pts) - 1 and u == n: break                       # the far junction itself is not stored
            ny, nx = round(y0 + (py - y0) * u / n), round(x0 + (px - x0) * u / n); sy.append(ny - y); sx.append(nx - x); y, x = ny, nx
        y, x = (y, x) if k == len(pts) - 1 else (py, px)
    so.append(len(sx))
ev.sort(); A = lambda v, t: np.array(v, t)
arr = dict(nlat=A([q6(v) for v in nla], "<i4"), nlon=A([q6(v) for v in nlo], "<i4"), ea=A([e[0] for e in ed], "<u4"), eb=A([e[1] for e in ed], "<u4"), elen=A([e[2] for e in ed], "<f4"),
           ename=A([e[6] for e in ed], "<u4"), so=A(so, "<u4"), evE=A([x[0] for x in ev], "<u4"), evO=A([x[1] for x in ev], "<f4"), evV=A([x[3] for x in ev], "<u4"), ban=A(ban, "<u4").ravel(),
           eflag=A([e[5] | (F["island"] if i else 0) for e, i in zip(ed, isl)], "<u2"), sx=A(sx, "<i2"), sy=A(sy, "<i2"), ecls=A([e[3] for e in ed], "u1"), espd=A([e[4] for e in ed], "u1"), evK=A([x[2] for x in ev], "u1"))
blob = b"".join(v.tobytes() + b"\0" * (-v.nbytes % 4) for v in arr.values()); ver = hashlib.sha256(blob).hexdigest()[:12]
head = json.dumps(dict(version=ver, names=names, villages=[[v["n"], v["te"], round(v["la"], 6), round(v["lo"], 6), order[v["k"]]] for v in V], arrays=[[k, v.dtype.str.strip("<|"), len(v)] for k, v in arr.items()]), ensure_ascii=False, separators=(",", ":")).encode()
head += b" " * (-len(head) % 4); open(os.path.join(OUT, "roads.bin"), "wb").write(struct.pack("<I", len(head)) + head + blob); log("roads.bin", os.path.getsize(os.path.join(OUT, "roads.bin")) // 1024, "KB, version", ver)

# ---------- things drawn on the map ----------
def at(e, off):
    a, z = ed[e][:2]; p = [(nla[a], nlo[a])] + shp[e] + [(nla[z], nlo[z])]
    for k in range(1, len(p)):
        d = dist(p[k - 1], p[k])
        if off <= d or k == len(p) - 1:
            f = min(1, off / d) if d else 0; return p[k - 1][0] + (p[k][0] - p[k - 1][0]) * f, p[k - 1][1] + (p[k][1] - p[k - 1][1]) * f
        off -= d
feat = lambda g, pr: dict(type="Feature", geometry=g, properties=pr); pt = lambda la, lo: dict(type="Point", coordinates=[round(lo, 6), round(la, 6)])
seen, marks = {}, []
for e, o, k, v in ev:
    if k > 6: continue
    la, lo = at(e, o); key = (k, round(la * 3000), round(lo * 3000))
    if key in seen: continue
    seen[key] = 1; marks.append(feat(pt(la, lo), dict(k=k, n=names[v].split("\t")[-1] if v else "", c=ed[e][3], l=round(ed[e][2]) if k == 5 else 0)))
boards = defaultdict(list)
for top in (4, 5):                                                  # main roads first; small roads only for villages that have nothing else
    had = {v for v, p in boards.items() if p}
    for e, o, k, v in ev:
        if k in (10, 11) and ed[e][3] <= top and (top == 4 or v not in had):
            la, lo = at(e, o)
            if all(dist((la, lo), q) > 450 for q in boards[v]): boards[v].append((la, lo))
fc = lambda f: dict(type="FeatureCollection", features=f)
dump("marks.json", fc(marks)); dump("boards.json", fc([feat(pt(*p), dict(v=v, n=V[v]["n"], te=V[v]["te"], r=order[V[v]["k"]])) for v, ps in boards.items() for p in ps]))
near_town = shapely.box(82.1, 17.7, 82.8, 18.2); riv = []
for g, (k, n) in zip(riverlines, rivermeta):
    if k == "river" or n or g.intersects(near_town):
        s_ = g.simplify(.00004); riv.append(feat(dict(type="LineString", coordinates=[[round(x, 5), round(y, 5)] for x, y in s_.coords]), dict(k=k[0], n=n)))
dump("rivers.json", fc(riv))

# ---------- search list ----------
KINDS = ["village", "shop", "food", "lodge", "fuel", "hospital", "pharmacy", "bank", "atm", "school", "temple", "church", "mosque", "bus", "rail", "police", "post", "gov", "nature", "repair", "fun", "place", "air"]
RULE = [("atm", r"\batm\b"), ("bank", r"bank|credit_union"), ("fuel", r"fuel|gas_station|petrol|charging"), ("pharmacy", r"pharmacy|chemist|drugstore"), ("hospital", r"hospital|clinic|doctor|dentist|health|medical|diagnostic|physician|surgeon|maternity|laborator|optician"),
        ("lodge", r"hotel_lodge|lodg|hotel|hostel|resort|guest_house|motel|accommodation|camp"), ("food", r"restaurant|cafe|fast_food|food_court|bakery|coffee|juice|tiffin|bar$|\bbar\b|ice_cream|sweet|eat|dining|chicken|diner|pizza|tea"), ("bus", r"bus_st|bus_station|transit"),
        ("rail", r"train_station|railway|station$"), ("air", r"^airport|aerodrome"), ("police", r"police"), ("post", r"post_office|courier"), ("temple", r"hindu|temple"), ("church", r"church|christian|cathedral"), ("mosque", r"mosque|muslim"),
        ("temple", r"place_of_worship|religious"), ("school", r"school|college|university|education|coaching|kindergarten|library|research_office|tutor|training"), ("repair", r"repair|motorcycle_|car_|automotive|tyre|tire|mechanic"),
        ("nature", r"peak|mountain|waterfall|viewpoint|beach|lake|park|garden|cave|attraction|nature|dam$|reservoir|hot_spring"), ("fun", r"cinema|theat|stadium|sports|gym|museum|monument|statue|playground|swimming"),
        ("gov", r"gov|townhall|courthouse|public_service|fire_station|office_government|embassy|community_centre"), ("shop", r"shop|store|market|retail|cloth|tailor|salon|kirana|mobiles|jewel|fancy|xerox|footwear|furniture|wines|mall|boutique|beauty|hardware|showroom|supermarket|electronics|grocery|natural_gas")]
def kind_of(*s):
    t = " ".join(x or "" for x in s).lower()
    for k, r in RULE:
        if re.search(r, t): return KINDS.index(k)
    return KINDS.index("place")
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
PL = []; grid = defaultdict(list)
def add(n, k, la, lo, ph="", te="", src=0, alt="", far=200):
    n = plain(n); key = norm(n)
    if not n or len(n) > 90 or not shapely.contains_xy(AREA, lo, la): return
    g = (int(la * 400), int(lo * 400))
    for y in (-1, 0, 1):
        for x in (-1, 0, 1):
            for j in grid[g[0] + y, g[1] + x]:
                o = PL[j]
                if dist((la, lo), (o[2], o[3])) < far and (norm(o[0]) == key or len(key) > 6 and (key in norm(o[0]) or norm(o[0]) in key and len(norm(o[0])) > 6)):
                    if o[1] == 0 and k != 0:                          # a village is not a business: never give it a phone number, and keep "Village X Police Station" as its own place
                        if norm(o[0]) != key: continue
                        return
                    o[4] = o[4] or ph; return
    grid[g].append(len(PL)); PL.append([n, k, round(la, 6), round(lo, 6), ph or "", te or "", src, alt])
for v in V: add(v["n"], 0, v["la"], v["lo"], te=v["te"], src=2)
code = "import sys,json;sys.path.insert(0,sys.argv[1]);import geo;o=geo.shops()[0];print(json.dumps([[s['n'],s['k'],*geo.ll(*s['c']),s.get('ph',''),s.get('alt','')] for s in o]))"
for town in ("chinthapalli", "paderu"):          # the user's own lists always win
    r = subprocess.run([sys.executable, "-c", code, ROOT], env=dict(os.environ, TOWN=town, PYTHONUTF8="1"), capture_output=True, text=True, encoding="utf8", cwd=ROOT, check=True); L_ = json.loads(r.stdout)
    for n, k, la, lo, ph, alt in L_: add(n, kind_of(k, n if k in ("shop", "office") else ""), la, lo, ph, src=1, alt=alt, far=25)
    log(town, "places from the user's list and earlier work", len(L_))
WANT = ("amenity", "shop", "tourism", "office", "healthcare", "leisure", "historic", "natural", "railway", "aeroway", "man_made", "public_transport", "highway")
def osm_place(t, la, lo):
    n = next((t[k] for k in ("name:en", "name") if is_latin(t.get(k))), None); g = [f"{k}_{t[k]}" if k == "office" else t[k] for k in WANT if k in t]
    if t.get("place") in ("suburb", "neighbourhood", "quarter", "locality") and n: add(n, KINDS.index("place"), la, lo, te=t.get("name:te", ""), src=2); return
    if t.get("religion") and "place_of_worship" in g: g.append(t["religion"])
    if t.get("highway") and t["highway"] != "bus_stop" or t.get("railway") and t["railway"] not in ("station", "halt"): return
    if t.get("railway"): g = ["train_station"]; n = n and (n if "station" in n.lower() else n + " Railway Station")
    if n and g: add(n, kind_of(*g), la, lo, t.get("phone") or t.get("contact:phone", ""), t.get("name:te", ""), 2)
for la, lo, t in nodes.values(): osm_place(t, la, lo)
for p, t in ways.values():
    if "highway" not in t and "waterway" not in t and "name" in t: osm_place(t, sum(q[1] for q in p) / len(p), sum(q[2] for q in p) / len(p))
log("places so far", len(PL))
for la, lo, n, c1, c2, st, cf, ph in duckdb.sql(f"select lat,lon,name,cat,cat2,status,conf,phone from '{os.path.join(RAW, 'places.parquet').replace(chr(92), '/')}' where name is not null and conf>=0.45 order by conf desc").fetchall():
    if st and "closed" in st.lower() or not is_latin(n) or not (c1 or c2): continue
    add(n, kind_of(c1, c2), la, lo, ph, src=3)
vt = cKDTree(P * C); VR = np.array([SIZE[v["k"]] for v in V])
for o in PL:                                                    # "in Paderu", so that same names can be told apart
    q = (gy(o[2]) * C, gx(o[3]) * C); i = label(o[2], o[3]) - 1
    if i < 0 or o[1] == 0:
        c = [(np.hypot(*(P[j] * C - q)) / VR[j], j) for j in vt.query(q, 8)[1] if o[1] or V[j]["k"] in ("city", "town") and V[j]["n"] != o[0]]; i = min(c)[1] if c else -1
        if o[1] == 0:
            big_ = [(np.hypot(*(P[j] * C - q)), j) for j in range(len(V)) if V[j]["k"] in ("city", "town") and V[j]["n"] != o[0]]; i = min(big_)[1] if big_ else -1
    o.append(int(i))
dump("places.json", dict(kinds=KINDS, list=PL)); log("places", len(PL), Counter(KINDS[o[1]] for o in PL).most_common())

# ---------- 3D Chinthapalli ----------
SC = json.load(open(os.path.join(ROOT, "data", "chinthapalli", "web_scene.json"), encoding="utf8")); la0, lo0 = 17.8705, 82.3518; ky = 110574 + 1115 * math.sin(math.radians(la0)) ** 2; kx = 111320 * math.cos(math.radians(la0))
bl = []
for x in SC["b"]:
    ring = [[round(lo0 + q[0] / kx, 6), round(la0 + q[1] / ky, 6)] for q in x["p"]]; bl.append(feat(dict(type="Polygon", coordinates=[ring + ring[:1]]), dict(h=round(x["f"] * 3.2 + .4, 1))))
dump("town3d.json", fc(bl)); log("all done")
