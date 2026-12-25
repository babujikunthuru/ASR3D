"""Real building heights: Google Open Buildings 2.5D Temporal, 2023 (CC BY 4.0). Run: TOWN=chinthapalli python fetch_heights.py MANIFEST.json  -> DATA/heights.npz"""
import json, os, sys, numpy as np, rasterio, rasterio.warp, geo
from rasterio.windows import from_bounds
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="2")
(s, w), (n, e) = geo.TOWNS[geo.TOWN]["sw"], geo.TOWNS[geo.TOWN]["ne"]; b = rasterio.warp.transform_bounds("EPSG:4326", "EPSG:32644", w - .001, s - .001, e + .001, n + .001)
print("utm", [round(v) for v in b]); hits = []
for f in sys.argv[1:]:
    J = json.load(open(f)); seen = set()
    for t in J["tilesets"]:
        for q in t["sources"]:
            a, d, u = q["affineTransform"], q["dimensions"], q["uris"][0]; x, y = a["translateX"], a["translateY"]
            if u not in seen and x < b[2] and x + d["width"] * .5 > b[0] and y > b[1] and y - d["height"] * .5 < b[3]: seen.add(u); hits.append(J["uriPrefix"].replace("gs://", "https://storage.googleapis.com/") + u)
print(hits); RES = 1.0; W, H = int((b[2] - b[0]) / RES), int((b[3] - b[1]) / RES); out = np.zeros((2, H, W), np.float32)
for u in hits:
    with rasterio.open("/vsicurl/" + u) as r:
        print(u.split("/")[-1], r.count, r.descriptions, r.dtypes, r.res, r.overviews(1))
        l, bo, ri, t = max(b[0], r.bounds.left), max(b[1], r.bounds.bottom), min(b[2], r.bounds.right), min(b[3], r.bounds.top)
        D = [x or "" for x in r.descriptions]; hb = next((i + 1 for i, x in enumerate(D) if "height" in x), 2); pb = next((i + 1 for i, x in enumerate(D) if "presence" in x), 3)
        sh = (2, int((t - bo) / RES), int((ri - l) / RES)); d = r.read([hb, pb], window=from_bounds(l, bo, ri, t, r.transform), out_shape=sh).astype(np.float32); d = np.nan_to_num(d, nan=0, neginf=0, posinf=0)
        j, i = int((b[3] - t) / RES), int((l - b[0]) / RES); q = out[:, j:j + sh[1], i:i + sh[2]]; np.maximum(q, d[:, :q.shape[1], :q.shape[2]], out=q)
np.savez_compressed(os.path.join(geo.DATA, "heights.npz"), h=out[0].astype(np.float16), p=out[1].astype(np.float16), b=np.array(b), res=RES)
print("max height", out[0].max(), "presence max", out[1].max(), "share built", (out[1] > .5).mean())
