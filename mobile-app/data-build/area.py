"""Which part of the big map goes into the app: one or more districts plus some kilometres around them.
  python area.py            (run after changing DISTRICTS or AROUND; then build_region.py and node build.mjs --all)
The whole map (Rajahmundry to Srikakulam) stays in data-build/full, so a bigger area can be made again at any time."""
import os, json, math, shutil, subprocess, duckdb, shapely
from shapely import affinity
DISTRICTS = ["Alluri Sitharama Raju District"]; AROUND = 17; VIEW = 22   # km: around the district; more for hills seen from the border
HERE = os.path.dirname(os.path.abspath(__file__)); STATIC = os.path.join(os.path.dirname(HERE), "static"); FULL = os.path.join(HERE, "full"); BOX = shapely.box(81.3, 17.0, 83.9, 18.9)
KX, KY = 111.32 * math.cos(math.radians(18)), 110.68
flat = lambda g: affinity.scale(g, KX, KY, origin=(0, 0)); back = lambda g: affinity.scale(g, 1 / KX, 1 / KY, origin=(0, 0))
def make():
    c = duckdb.connect(); q = ",".join("?" * len(DISTRICTS)); r = c.execute(f"select wkt from '{HERE.replace(chr(92), '/')}/raw/districts.parquet' where name in ({q})", DISTRICTS).fetchall(); assert len(r) == len(DISTRICTS), r
    d = flat(shapely.union_all([shapely.from_wkt(x[0]) for x in r])); a, v = (back(d.buffer(k).simplify(.4)).intersection(BOX) for k in (AROUND, AROUND + VIEW)); return a, v
def tile(z, x, y):
    n = 2 ** z; lo = lambda i: i / n * 360 - 180; la = lambda j: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * j / n)))); return shapely.box(lo(x), la(y + 1), lo(x + 1), la(y))
def files(d): return [os.path.relpath(os.path.join(r, f), d) for r, _, fs in os.walk(d) for f in fs]
if __name__ == "__main__":
    area, view = make(); json.dump([[round(x, 4), round(y, 4)] for x, y in area.exterior.coords], open(os.path.join(os.path.dirname(HERE), "src", "area.json"), "w"), separators=(",", ":")); g = os.path.join(HERE, "raw", "area.geojson"); open(g, "w").write(shapely.to_geojson(area)); print("area", [round(v, 2) for v in area.bounds], round(flat(area).area), "km2", len(area.exterior.coords), "corners")
    os.makedirs(FULL, exist_ok=True)
    for n in ("world", "photo", "relief", "region.pmtiles"):
        if not os.path.exists(os.path.join(FULL, n)): shutil.move(os.path.join(STATIC, n), os.path.join(FULL, n))   # the first time: keep the whole map
    for n, near, at in (("world", area, lambda p: (12, *map(int, os.path.basename(p)[:-4].split("_")))), ("photo", view, lambda p: (12, int(os.path.dirname(p)), int(os.path.basename(p)[:-4]))), ("relief", view, lambda p: tuple(int(q) for q in p[:-4].split(os.sep)))):
        src, dst = os.path.join(FULL, n), os.path.join(STATIC, n); shutil.rmtree(dst, ignore_errors=True); k = s = 0; al = files(src)
        for p in al:
            if tile(*at(p)).intersects(near): os.makedirs(os.path.dirname(os.path.join(dst, p)), exist_ok=True); shutil.copy2(os.path.join(src, p), os.path.join(dst, p)); k += 1; s += os.path.getsize(os.path.join(src, p))
        print(n, k, "of", len(al), "files", round(s / 1e6, 1), "MB")
    out = os.path.join(STATIC, "region.pmtiles"); subprocess.run([os.path.join(os.path.dirname(HERE), "tools", "pmtiles", "pmtiles.exe"), "extract", os.path.join(FULL, "region.pmtiles"), out, "--region=" + g], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print("region.pmtiles", round(os.path.getsize(out) / 1e6, 1), "MB")
