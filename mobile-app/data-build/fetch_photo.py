"""Satellite colours of the ground (Sentinel-2, free Copernicus data) for the 3D view: about 38 m a dot, cut in map squares at zoom 12.  ->  static/photo/{x}/{y}.jpg"""
import os, math, sys, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES", GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="3", GDAL_NUM_THREADS="2")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "photo"); W, S, E, N = 81.3, 17.0, 83.9, 18.9; Z = 12; n = 2 ** Z; R = 20037508.342789244
SC = "ND/2026/11/S2C_44QND_20261110 NE/2026/11/S2C_44QNE_20261110 NF/2026/11/S2C_44QNF_20261110 PD/2026/11/S2C_44QPD_20261110 PE/2026/12/S2C_44QPE_20261210 PF/2026/11/S2C_44QPF_20261110 PG/2026/12/S2B_44QPG_20261205 QD/2026/11/S2C_44QQD_20261110 QE/2026/11/S2B_44QQE_20261122 QF/2026/12/S2B_44QQF_20261212 QG/2026/12/S2C_44QQG_20261210 RE/2026/12/S2B_44QRE_20261212 RF/2026/12/S2A_44QRF_20261209 RG/2026/12/S2A_44QRG_20261209 QF/2026/12/S2C_44QQF_20261210".split()
fx = lambda lo: int((lo + 180) / 360 * n); fy = lambda la: int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n); x0, x1, y0, y1 = fx(W), fx(E), fy(N), fy(S); w, h = (x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256
tr = from_bounds(x0 / n * 2 * R - R, R - (y1 + 1) / n * 2 * R, (x1 + 1) / n * 2 * R - R, R - y0 / n * 2 * R, w, h); print("size", w, h)
URL = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/Q/%s_0_L2A/TCI.tif"   # 40 m picture
def one(s):
    out = np.zeros((3, h, w), np.float32); f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", "sat_" + s.split("/")[-1] + ".npz")
    for go in range(5):                                             # every picture is kept, so a broken connection costs little
        if os.path.exists(f): break
        try:
            with rasterio.open(URL % s, overview_level=1) as r: np.savez(f, d=r.read(), t=np.array(r.transform[:6]), c=r.crs.to_epsg())
        except rasterio.errors.RasterioIOError as e: print(s, "again", flush=True)
    q = np.load(f); reproject(q["d"].astype(np.float32), out, src_transform=rasterio.Affine(*q["t"]), src_crs=f"EPSG:{q['c']}", dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.bilinear, src_nodata=0, dst_nodata=0); return out
sumc = np.zeros((3, h, w), np.float32); wt = np.zeros((h, w), np.float32)
with ThreadPoolExecutor(5) as ex:
    for s, o in zip(SC, ex.map(one, SC)):
        ok = o.min(0) > 0; cloud = np.clip((o.min(0) - 150) / 60, 0, 1); k = ok * (1.02 - cloud); sumc += o * k; wt += k; print(s, round(ok.mean() * 100), "%", flush=True)
a = sumc / np.maximum(wt, 1e-3); a[:, wt < 1e-3] = 0; empty = (wt < 1e-3).mean(); print("empty %", empty * 100)
a = np.clip(a / 255, 0, 1) ** .74 * 1.12; l = a.mean(0, keepdims=True); a = np.clip((l + (a - l) * .92) * 255, 0, 255).astype(np.uint8); a[:, wt < 1e-3] = np.array([70, 110, 130], np.uint8)[:, None]
size = 0
for x in range(x0, x1 + 1):
    os.makedirs(os.path.join(OUT, str(x)), exist_ok=True)
    for y in range(y0, y1 + 1):
        f = os.path.join(OUT, str(x), f"{y}.jpg"); i, j = (x - x0) * 256, (y - y0) * 256; Image.fromarray(np.moveaxis(a[:, j:j + 256, i:i + 256], 0, 2)).save(f, quality=82, subsampling=0); size += os.path.getsize(f)
print((x1 - x0 + 1) * (y1 - y0 + 1), "squares", round(size / 1e6, 1), "MB"); Image.fromarray(np.moveaxis(a, 0, 2)).resize((1400, 1400 * h // w)).save(sys.argv[1])
