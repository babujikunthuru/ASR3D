"""Floors for every mapped building from the 2023 height raster, and built-up spots that have no mapped building. Run: TOWN=chinthapalli python use_heights.py -> DATA/floors.csv, DATA/unmapped.json"""
import csv, json, math, os, numpy as np, geo
from rasterio.features import rasterize, shapes, sieve
from rasterio.transform import from_origin
from rasterio.warp import transform
from PIL import Image, ImageFilter
z = np.load(os.path.join(geo.DATA, "heights.npz")); h, p, b = z["h"].astype(np.float32), z["p"].astype(np.float32), z["b"]; H, W = h.shape; T = from_origin(b[0], b[3], 1, 1)
B = geo.buildings(raw=True); L = [geo.ll(*q) for x in B for q in x["p"]]; xs, ys = transform("EPSG:4326", "EPSG:32644", [q[1] for q in L], [q[0] for q in L]); P = []; k = 0
for x in B: n = len(x["p"]); P.append(list(zip(xs[k:k + n], ys[k:k + n]))); k += n
G = [{"type": "Polygon", "coordinates": [q + [q[0]]]} for q in P]; m = rasterize(G, (H, W), transform=T)
cy, cx = H // 2, W // 2; mm = m[cy - 1500:cy + 1500, cx - 1500:cx + 1500]; S = max((float((p[cy - 1500 - dy:cy + 1500 - dy, cx - 1500 - dx:cx + 1500 - dx] * mm).sum() / mm.sum()), dx, dy) for dy in range(-2, 11) for dx in range(-2, 13)); print("shift east, south (m)", S[1:], "match", round(float(S[0]), 3))
h, p = (np.roll(a, (S[2], S[1]), (0, 1)) for a in (h, p)); lab = rasterize([(g, i + 1) for i, g in enumerate(G)], (H, W), transform=T, dtype="int32", all_touched=True)
def pct(lab, n):
    i = np.flatnonzero(lab.ravel()); l = lab.ravel()[i]; o = np.argsort(l, kind="stable"); l, q = l[o], h.ravel()[i][o]; s = np.searchsorted(l, np.arange(1, n + 2))
    return [float(np.percentile(q[s[k]:s[k + 1]], 85)) if s[k + 1] > s[k] else 0.0 for k in range(n)]



v = pct(lab, len(B)); fl = [1 if q < 4.6 else 2 if q < 7.7 else 3 if q < 10.8 else 4 for q in v]
print("height percentiles", np.percentile(v, [10, 25, 50, 75, 90, 97, 99.5]).round(1), "floors", {f: fl.count(f) for f in (1, 2, 3, 4)})
with open(os.path.join(geo.DATA, "floors.csv"), "w", newline="") as f: csv.writer(f).writerows([["x", "y", "height", "floors"]] + [[round(x["p"][0][0], 2), round(x["p"][0][1], 2), round(q, 1), n] for x, q, n in zip(B, v, fl)])
near = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0      # mapped buildings plus 4 m
free = sieve(((p > .5) & ~near).astype(np.uint8), 45, connectivity=4); out = []; nodes, nt, WY, R = geo.osm()
RW = dict(trunk=8.5, primary=8, secondary=7.5, tertiary=6); RD = [(q[i], q[i + 1], RW.get(t["highway"], 4) / 2) for q, t in WY.values() if t.get("highway") for i in range(len(q) - 1)]; RA = np.array([[*a, *b_, w_] for a, b_, w_ in RD])
def road(x, y):
    d = RA[:, 2:4] - RA[:, :2]; t = np.clip(((x - RA[:, 0]) * d[:, 0] + (y - RA[:, 1]) * d[:, 1]) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1); return float((np.hypot(RA[:, 0] + t * d[:, 0] - x, RA[:, 1] + t * d[:, 1] - y) - RA[:, 4]).min())


cut = 0; GS = [g for g, q in shapes(free, mask=free > 0, transform=T)]; HB = pct(rasterize([(g, i + 1) for i, g in enumerate(GS)], (H, W), transform=T, dtype="int32"), len(GS)); print("spots", len(GS), flush=True)
for g, q85 in zip(GS, HB):
    c = np.array(g["coordinates"][0])[:-1]; area = abs(np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])) / 2; best = None
    for d in range(0, 90, 3):
        r = math.radians(d); R2 = np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]]); q2 = c @ R2.T; lo, hi = q2.min(0), q2.max(0); A = np.prod(hi - lo)
        if best is None or A < best[0]: best = (A, R2, lo, hi)
    A, R2, lo, hi = best; f = math.sqrt(min(1, max(.35, area / A))); mid = (lo + hi) / 2; hw = (hi - lo) / 2 * f
    box = np.array([mid + hw * k for k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) @ R2; lon, lat = transform("EPSG:32644", "EPSG:4326", box[:, 0], box[:, 1]); xyb = [geo.xy(a_, o_) for a_, o_ in zip(lat, lon)]
    cx, cy = np.mean(xyb, 0); rd = min(road(*q_) for q_ in xyb + [(cx, cy)])
    if rd < .8: cut += 1; continue
    out.append(dict(p=[[round(a_, 7), round(o_, 7)] for a_, o_ in zip(lat, lon)], h=round(q85, 1), f=1 if q85 < 4.6 else 2 if q85 < 7.7 else 3, a=round(area)))
json.dump(out, open(os.path.join(geo.DATA, "unmapped.json"), "w")); print("unmapped buildings added", len(out), "left out because a road runs there", cut, "largest", sorted((o["a"] for o in out), reverse=True)[:8])
