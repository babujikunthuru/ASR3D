"""Keeps every house off the roads of the 3D view.  node roads.mjs && python clear_roads.py   (python clear_roads.py --check only counts)
A house that stands on a road is moved straight back from it. If other houses are in the way it is cut back at the road side instead. Reads the untouched houses in raw/houses/, writes static/world/ and static/town/."""
import os, sys, json, glob, math, time, shutil, numpy as np, shapely
from shapely import affinity
from shapely.geometry import Polygon, LineString, Point
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ST = os.path.join(HERE, "..", "static"); SRC = os.path.join(HERE, "raw", "houses"); N = 65536; LAT = 110680.0
REC = np.dtype([("x", "<u2"), ("y", "<u2"), ("l", "u1"), ("w", "u1"), ("a", "u1"), ("f", "u1")])
metre = lambda v: np.where(v <= 160, v / 5, 32 + (v - 160.) * 1.5); size = lambda m: np.where(m <= 32, np.floor(np.maximum(m, .2) * 5 + 1e-6), np.minimum(255, 160 + np.floor((m - 32) / 1.5))).astype(np.uint8)
lon = lambda u: u / N * 360 - 180; lat = lambda v: np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * v / N)))); xof = lambda lo: (lo + 180) / 360 * N; yof = lambda la: (1 - np.arcsinh(np.tan(np.radians(la))) / np.pi) / 2 * N
GAP = lambda c: {-1: 1.2, 0: .2, 1: .6}.get(c, 1.3)          # free ground between the edge of the road and the wall

def load(src):
    A = []; world = os.path.join(src, "world")
    for f in sorted(glob.glob(os.path.join(world, "*.bin"))):
        x, y = map(int, os.path.basename(f)[:-4].split("_")); b = open(f, "rb").read(); n = np.frombuffer(b, "<u2", 256); r = np.frombuffer(b, REC, offset=512); c = np.repeat(np.arange(256), n); u = x * 16 + (c & 15) + r["x"] / 65535; v = y * 16 + (c >> 4) + r["y"] / 65535
        A.append(np.stack([u, v, metre(r["l"].astype(float)), metre(r["w"].astype(float)), r["a"] / 256 * math.pi, r["f"], r["l"], r["w"], r["a"]], 1))
    return np.concatenate(A), {t: json.load(open(os.path.join(src, "town", t + ".json"), encoding="utf8")) for t in ("chinthapalli", "paderu")}
def save(B, towns):
    out = os.path.join(ST, "world"); cx, cy = B[:, 0].astype(int), B[:, 1].astype(int); r = np.zeros(len(B), REC); r["x"] = np.round((B[:, 0] - cx) * 65535); r["y"] = np.round((B[:, 1] - cy) * 65535); r["f"] = B[:, 5]; r["l"], r["w"], r["a"] = B[:, 6], B[:, 7], B[:, 8]
    fk = (cx >> 4) * 10000 + (cy >> 4); ck = (cy & 15) * 16 + (cx & 15); o = np.lexsort((ck, fk)); r, fk, ck = r[o], fk[o], ck[o]; s = np.flatnonzero(np.r_[True, fk[1:] != fk[:-1], True]); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    for a, b in zip(s[:-1], s[1:]): open(os.path.join(out, f"{fk[a] // 10000}_{fk[a] % 10000}.bin"), "wb").write(np.bincount(ck[a:b], minlength=256).astype("<u2").tobytes() + r[a:b].tobytes())
    for t, d in towns.items(): open(os.path.join(ST, "town", t + ".json"), "w", encoding="utf8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))

def rect(l, w, a, x=0., y=0.): c, s = math.cos(a), math.sin(a); return Polygon([(x + p * c - q * s, y + p * s + q * c) for p, q in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))])
def deepest(P, roads):                                            # the road this shape stands on most: how deep, and the way out
    best = 0, None
    for line, need, c in roads:
        d = line.distance(P)
        if d >= need - .02: continue
        m = P.centroid; q = line.interpolate(line.project(m)); vx, vy = m.x - q.x, m.y - q.y; k = math.hypot(vx, vy)
        if k < .3: s = line.project(m); a, b = line.interpolate(max(0, s - 1)), line.interpolate(s + 1); vx, vy = a.y - b.y, b.x - a.x; k = math.hypot(vx, vy) or 1
        vx, vy = vx / k, vy / k; near = shapely.get_coordinates(P); ref = k if k >= .3 else 0; dep = need - min(ref + ((near[:, 0] - m.x) * vx + (near[:, 1] - m.y) * vy).min(), d if d > 0 else 1e9)
        if dep > best[0]: best = dep, (vx, vy)
    return best
def free(P, others, was): return sum(P.intersection(o).area for o in others) <= was + max(.6, .03 * P.area)
def clear(P, roads, others):                                      # -> new shape or None, and what was done
    if deepest(P, roads)[1] is None: return P, "ok"
    was = sum(P.intersection(o).area for o in others); Q = P; go = 0
    for _ in range(12):
        d, v = deepest(Q, roads)
        if v is None: break
        Q = affinity.translate(Q, v[0] * (d + .05), v[1] * (d + .05)); go = math.hypot(Q.centroid.x - P.centroid.x, Q.centroid.y - P.centroid.y)
        if go > 14: break
    good = deepest(Q, roads)[1] is None and go <= 14
    if good and free(Q, others, was): return Q, "moved"
    return (Q if good else None), "blocked"
def trim(l, w, a, roads):                                         # cut a rectangle back at the road side; returns l, w, dx, dy
    x = y = 0.
    for _ in range(14):
        d, v = deepest(rect(l, w, a, x, y), roads)
        if v is None: return l, w, x, y
        c, s = math.cos(a), math.sin(a); pl, pw = v[0] * c + v[1] * s, -v[0] * s + v[1] * c; long = abs(pl) >= abs(pw); q = max(abs(pl if long else pw), .7); cut = (d + .05) / q
        if long: l -= cut; k = math.copysign(cut / 2, pl); x += k * c; y += k * s
        else: w -= cut; k = math.copysign(cut / 2, pw); x -= k * s; y += k * c
        if l < 2.6 or w < 2.6: return None
    return None
G = {}
def setup(): 
    R = json.load(open(os.path.join(HERE, "raw", "roads3d.json"))); G["c"] = [r[0] for r in R]; G["need"] = [r[1] / 2 + GAP(r[0]) for r in R]; G["ll"] = [np.array(r[2]) for r in R]; G["tree"] = shapely.STRtree([LineString(r[2]) for r in R])
def roads_near(lo, la, r, kx):                                    # roads around a place, in metres from it
    e = [(G["ll"][i], G["need"][i], G["c"][i]) for i in G["tree"].query(shapely.box(lo - r / kx, la - r / LAT, lo + r / kx, la + r / LAT))]
    return [(LineString((p - (lo, la)) * (kx, LAT)), n, c) for p, n, c in e]
def work(job):
    if not G: setup()
    out = []
    for i, me, nb in job:
        lo, la, l, w, a = me; kx = 111320 * math.cos(math.radians(la)); P = rect(l, w, a); roads = roads_near(lo, la, math.hypot(l, w) / 2 + 30, kx); oth = [rect(q[2], q[3], q[4], (q[0] - lo) * kx, (q[1] - la) * LAT) for q in nb]; Q, how = clear(P, roads, oth)
        if how == "ok": continue
        if how == "moved": m = Q.centroid; out.append((i, how, lo + m.x / kx, la + m.y / LAT, l, w)); continue
        t = trim(l, w, a, roads)
        if t and t[0] * t[1] > .5 * l * w: out.append((i, "cut back", lo + t[2] / kx, la + t[3] / LAT, t[0], t[1])); continue
        if Q is not None and math.hypot(Q.centroid.x, Q.centroid.y) < 9 and all(Q.intersection(o).area < .35 * Q.area for o in oth): m = Q.centroid; out.append((i, "moved", lo + m.x / kx, la + m.y / LAT, l, w)); continue
        out.append((i, "cut back", lo + t[2] / kx, la + t[3] / LAT, t[0], t[1]) if t else (i, "left out", lo, la, l, w))
    return out
def on_road(B):                                                   # which houses touch the free strip, and how many stand on the road itself
    lo, la = lon(B[:, 0]), lat(B[:, 1]); kx = 111320 * np.cos(np.radians(la)); r = np.hypot(B[:, 2], B[:, 3]) / 2 + 6; bx = shapely.box(lo - r / kx, la - r / LAT, lo + r / kx, la + r / LAT); hi, ri = G["tree"].query(bx, predicate="intersects"); K = np.array(G["need"])[ri]; gap = np.array([GAP(c) for c in G["c"]])[ri]
    c, s = np.cos(B[:, 4]), np.sin(B[:, 4]); q = np.stack([np.stack([B[:, 2] / 2 * p * c - B[:, 3] / 2 * t * s, B[:, 2] / 2 * p * s + B[:, 3] / 2 * t * c], 1) for p, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1); POLY = shapely.polygons(q); ll = G["ll"]; n = np.array([len(l) for l in ll]); seg = shapely.linestrings(np.concatenate([(ll[j] - (lo[i], la[i])) * (kx[i], LAT) for i, j in zip(hi, ri)]), indices=np.repeat(np.arange(len(hi)), n[ri])); D = shapely.distance(POLY[hi], seg)
    return np.unique(hi[D < K - .02]), np.unique(hi[D < K - gap - .15]), D, hi, ri
def towns_clear(t, d):                                            # detailed towns: whole corners move, and shop fronts go with their wall
    lo0, la0, kx, ky = d["lon0"], d["lat0"], d["kx"], d["ky"]; tr = shapely.box(*d["box"]); R = [(LineString((G["ll"][i] - (lo0, la0)) * (kx, ky)), G["need"][i], G["c"][i]) for i in G["tree"].query(tr)]; T = shapely.STRtree([r[0] for r in R]); H = [np.array(b[3:], float).reshape(-1, 2) / 10 for b in d["b"]]; S = [Polygon(h) for h in H]; ST_ = shapely.STRtree(S); n = {}; sign = {}
    for s in d["shops"]:
        if s.get("s") and s["s"]["b"] >= 0: sign.setdefault(s["s"]["b"], []).append(s["s"])
    for i, P in enumerate(S):
        if not P.is_valid or P.area < 1: continue
        rd = [R[j] for j in T.query(P.buffer(20))]
        if deepest(P, rd)[1] is None: continue
        oth = [S[j].buffer(0) for j in ST_.query(P.buffer(14)) if j != i]; Q, how = clear(P, rd, oth); h = H[i]; new = None
        if how == "moved": new = h + (Q.centroid.x - P.centroid.x, Q.centroid.y - P.centroid.y)
        else:                                                     # slide only the corners that are too near
            g = h.copy()
            for _ in range(14):
                X = Polygon(g); d0, v = deepest(X, rd) if X.is_valid else (0, None)
                if v is None: break
                c = X.centroid; dep = (g[:, 0] - c.x) * v[0] + (g[:, 1] - c.y) * v[1]; lim = dep.min() + d0 + .05; g += np.maximum(0, lim - dep)[:, None] * v
            X = Polygon(g); ok = X.is_valid and X.area > max(6, .4 * P.area) and deepest(X, rd)[1] is None
            if ok: new = g; how = "cut back"
            elif Q is not None and math.hypot(Q.centroid.x - P.centroid.x, Q.centroid.y - P.centroid.y) < 10: new = h + (Q.centroid.x - P.centroid.x, Q.centroid.y - P.centroid.y); how = "moved"
            else: how = "left out"
        n[how] = n.get(how, 0) + 1
        if new is None: d["b"][i] = None; continue
        for s in sign.get(i, []):                                 # the shop front keeps its place along the wall
            o = np.array(s["o"], float); m = len(h); e = min(range(m), key=lambda j: LineString([h[j], h[(j + 1) % m]]).distance(Point(o))); a, b = h[e], h[(e + 1) % m]; f = np.clip(np.dot(o - a, b - a) / max(np.dot(b - a, b - a), .01), 0, 1); a2, b2 = new[e], new[(e + 1) % m]; k = b2 - a2; L = np.hypot(*k) or 1; nn = np.array([k[1], -k[0]]) / L; off = np.dot(o - (a + (b - a) * f), s["n"]); p = a2 + k * f + nn * max(off, .05); s["o"] = [round(float(p[0]), 2), round(float(p[1]), 2)]; s["n"] = [round(float(nn[0]), 4), round(float(nn[1]), 4)]; s["w"] = round(min(s["w"], float(L)), 2)
        d["b"][i][3:] = [int(v) for v in np.round(new * 10).ravel()]; H[i] = new; S[i] = Polygon(new)
    gone = [i for i, b in enumerate(d["b"]) if b is None]; new_no = np.cumsum([b is not None for b in d["b"]]) - 1
    for s in d["shops"]:
        if s.get("s") and s["s"]["b"] >= 0: s["s"] = None if d["b"][s["s"]["b"]] is None else {**s["s"], "b": int(new_no[s["s"]["b"]])}
    d["b"] = [b for b in d["b"] if b is not None]; left = 0
    loose = 0
    for s in d["shops"]:                                          # small shops of their own at the road
        if s.get("s") and s["s"]["b"] < 0:
            o, nn, w = np.array(s["s"]["o"]), np.array(s["s"]["n"]), s["s"]["w"] / 2; q = np.array([-nn[1], nn[0]]); mk = lambda o: Polygon([o - nn * .4 - q * w, o - nn * .4 + q * w, o - nn * 5.2 + q * w, o - nn * 5.2 - q * w]); P = mk(o); rd = [R[j] for j in T.query(P.buffer(20))]; Q, how = clear(P, rd, [])
            if how == "moved": s["s"]["o"] = [round(float(o[0] + Q.centroid.x - P.centroid.x), 2), round(float(o[1] + Q.centroid.y - P.centroid.y), 2)]; loose += 1
            elif how != "ok": s["s"] = None                      # no room for a hut: its board goes on the nearest wall
    for b in d["b"]:
        P = Polygon(np.array(b[3:], float).reshape(-1, 2) / 10); left += P.is_valid and deepest(P, [(r[0], r[1] - .15, r[2]) for r in (R[j] for j in T.query(P.buffer(12)))])[1] is not None
    print(t, len(d["b"]), "houses;", n, "| small shops moved", loose, "| still too near:", left, flush=True)
if __name__ == "__main__":
    t0 = time.time(); setup()
    if not os.path.exists(SRC): os.makedirs(SRC); shutil.copytree(os.path.join(ST, "world"), os.path.join(SRC, "world")); shutil.copytree(os.path.join(ST, "town"), os.path.join(SRC, "town"))
    check = "--check" in sys.argv; B, towns = load(ST if check else SRC); near, on, D, hi, ri = on_road(B); C = np.array(G["c"]); W = np.array(G["need"]); dep = np.zeros(len(B)); np.maximum.at(dep, hi, W[ri] - D)
    print(len(B), "houses outside the two towns; on a road", len(on), "| nearer than the free strip", len(near), f"{time.time()-t0:.0f}s", flush=True)
    for name, k in (("rail", C == -1), ("dirt", C == 0), ("small", C == 1), ("main", C >= 3)): m = k[ri] & (D < W[ri] - .02); print("  ", name, len(np.unique(hi[m])), "deep m:", np.round(np.percentile((W[ri] - D)[m], [50, 90, 99]), 1) if m.any() else "")
    if check:
        for t, d in towns.items():
            R = G["tree"]; c = 0; tot = len(d["b"])
            for b in d["b"]:
                h = np.array(b[3:], float).reshape(-1, 2) / 10; P = Polygon(h); lo, la = d["lon0"] + h[:, 0].mean() / d["kx"], d["lat0"] + h[:, 1].mean() / d["ky"]; e = 30; c += any(LineString((G["ll"][i] - (d["lon0"], d["lat0"])) * (d["kx"], d["ky"])).distance(P) < G["need"][i] - GAP(G["c"][i]) - .15 for i in R.query(shapely.box(lo - e / d["kx"], la - e / d["ky"], lo + e / d["kx"], la + e / d["ky"])))
            print(t, "on a road", c, "of", tot)
        sys.exit()
    lo, la = lon(B[:, 0]), lat(B[:, 1]); me = np.stack([lo, la, B[:, 2], B[:, 3], B[:, 4]], 1); tree = shapely.STRtree(shapely.points(lo, la)); jobs = []
    for i in near: e = 32 / 105000; jobs.append((int(i), tuple(me[i]), [tuple(me[j]) for j in tree.query(shapely.box(lo[i] - e, la[i] - e, lo[i] + e, la[i] + e)) if j != i]))
    res = []
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(work, [jobs[i:i + 400] for i in range(0, len(jobs), 400)]): res += r
    how = {}; keep = np.ones(len(B), bool)
    for i, h, x, y, l, w in res:
        how[h] = how.get(h, 0) + 1
        if h == "left out": keep[i] = False; continue
        B[i, 0], B[i, 1] = xof(x), yof(y)
        if h == "cut back": B[i, 6], B[i, 7] = size(l), size(w); B[i, 2], B[i, 3] = metre(B[i, 6]), metre(B[i, 7])
    B = B[keep]; print(how, f"{time.time()-t0:.0f}s", flush=True)
    for t, d in towns.items(): towns_clear(t, d)
    save(B, towns); print("written", f"{time.time()-t0:.0f}s")
