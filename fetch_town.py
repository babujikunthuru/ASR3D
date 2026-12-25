"""Download all map data for a second town into data/<town>/ .  Run: python fetch_town.py chinthapalli osm|buildings|places|terrain|sat"""
import sys, os, io, math, urllib.request
import numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
TOWNS = {"chinthapalli": dict(near=(82.322, 17.8455, 82.382, 17.9000), far=(82.220, 17.760, 82.480, 17.985), mgrs="PE")}
name, what = sys.argv[1:3]; C = TOWNS[name]; W, S, E, N = C["near"]; D = os.path.join(HERE, "data", name); os.makedirs(D, exist_ok=True)
REL = "2026-12-16.0"


def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "map-builder/1.0"}), timeout=60).read()
def tiles(z, bb):
    from PIL import Image
    n = 2 ** z; fx = lambda lo: (lo + 180) / 360 * n; fy = lambda la: (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n
    x0, x1, y0, y1 = int(fx(bb[0])), int(fx(bb[2])), int(fy(bb[3])), int(fy(bb[1])); H = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256))
    def one(t):
        a = np.asarray(Image.open(io.BytesIO(get(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{t[0]}/{t[1]}.png"))).convert("RGB")).astype(float)
        return t, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    with ThreadPoolExecutor(8) as ex:
        for (x, y), h in ex.map(one, [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]): H[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = h
    return H, x0, y0


if what == "osm":
    d = get(f"https://api.openstreetmap.org/api/0.6/map?bbox={W-.005:.4f},{S-.005:.4f},{E+.005:.4f},{N+.005:.4f}"); open(os.path.join(D, "town.osm"), "wb").write(d); print("osm bytes", len(d))
elif what in ("buildings", "places"):
    import duckdb
    con = duckdb.connect(); con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
    cols = dict(buildings="id, ST_AsText(geometry) wkt, height, num_floors, class, subtype, names.primary AS name",
                places="id, ST_X(geometry) lon, ST_Y(geometry) lat, names.primary AS name, taxonomy.primary AS cat, basic_category AS bcat, operating_status AS status, confidence, addresses[1].freeform AS addr")[what]
    p = os.path.join(D, what + ".csv").replace("\\", "/")
    con.sql(f"COPY (SELECT {cols} FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme={what}/type={what[:-1]}/*', hive_partitioning=1) WHERE bbox.xmin<{E} AND bbox.xmax>{W} AND bbox.ymin<{N} AND bbox.ymax>{S}) TO '{p}' (HEADER)")
    print(what, con.sql(f"select count(*) from '{p}'").fetchall())
elif what == "terrain":
    H, x0, y0 = tiles(14, (W - .01, S - .01, E + .01, N + .01)); np.savez_compressed(os.path.join(D, "terrain.npz"), H=H, x0=x0, y0=y0, z=14); print("terrain", H.shape, H.min(), H.max())
elif what == "sat":
    import rasterio, rasterio.warp
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    from rasterio.windows import from_bounds
    from PIL import Image
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES", GDAL_HTTP_TIMEOUT="25", GDAL_HTTP_MAX_RETRY="2")
    U = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/Q/%s/2026/12/S2C_44Q%s_20261210_0_L2A/%s.tif"
    def grab(a):
        band, bb, res = a; w, s, e, n = bb; Wd, Ht = int((e - w) / res[0]), int((n - s) / res[1]); dt = from_origin(w, n, *res)
        with rasterio.open(U % (C["mgrs"], C["mgrs"], band)) as r:
            out = np.zeros((r.count, Ht, Wd), np.float32); l, b, ri, t = rasterio.warp.transform_bounds("EPSG:4326", r.crs, *bb)
            l, b, ri, t = max(l, r.bounds.left), max(b, r.bounds.bottom), min(ri, r.bounds.right), min(t, r.bounds.top); win = from_bounds(l, b, ri, t, r.transform)
            f = max(1, int(res[0] * 105800 / r.res[0] + .01)); sh = (r.count, max(1, int(win.height / f)), max(1, int(win.width / f)))
            d = r.read(window=win, out_shape=sh, resampling=Resampling.average).astype(np.float32); tr = rasterio.windows.transform(win, r.transform) * rasterio.Affine.scale(win.width / sh[2], win.height / sh[1])
            reproject(d, out, src_transform=tr, src_crs=r.crs, dst_transform=dt, dst_crs="EPSG:4326", resampling=Resampling.cubic if f == 1 else Resampling.bilinear, src_nodata=0, dst_nodata=0)
        return out
    near, far = C["near"], C["far"]; rn = (5 / 105930, 5 / 110680); rf = (40 / 105930, 40 / 110680)
    with ThreadPoolExecutor(5) as ex:
        fh = ex.submit(tiles, 11, far); rgb, red, nir, fr = ex.map(grab, [("TCI", near, rn), ("B04", near, rn), ("B08", near, rn), ("TCI", far, rf)]); H, x0, y0 = fh.result()
    ndvi = (nir - red) / np.maximum(nir + red, 1)
    np.savez_compressed(os.path.join(D, "sat.npz"), rgb=rgb.clip(0, 255).astype(np.uint8), ndvi=ndvi[0].astype(np.float32), far=fr.clip(0, 255).astype(np.uint8), near_bb=near, far_bb=far, farH=H, fz=np.array([x0, y0, 11]))
    print("sat near", rgb.shape, "mean", rgb.mean((1, 2)).round(), "empty%", (rgb.sum(0) == 0).mean() * 100, "ndvi", np.percentile(ndvi, [5, 25, 50, 75, 95]).round(2), "far", fr.shape, "empty%", (fr.sum(0) == 0).mean() * 100, "farH", H.shape, H.min(), H.max())
    Image.fromarray(np.clip(np.moveaxis(rgb, 0, 2) * 1.3, 0, 255).astype(np.uint8)).save(os.path.join(D, "sat_preview.png"))
