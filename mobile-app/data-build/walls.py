"""Real compound walls and fences for the 3D view, from OpenStreetMap.  python walls.py [--fetch]  ->  static/data/walls.json
Only walls that somebody mapped. The height is the mapped one, else a usual 1.8 m (wall), 1.5 m (fence)."""
import os, sys, json, re, urllib.request, urllib.parse, shapely
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "raw", "walls_osm.json"); g = shapely.union_all(shapely.get_parts(shapely.from_geojson(open(os.path.join(HERE, "raw", "area.geojson")).read()))); K = {"wall": "wall", "yes": "wall", "city_wall": "wall", "fence": "fence", "retaining_wall": "retaining"}
if "--fetch" in sys.argv or not os.path.exists(RAW):
    w, s, e, n = g.bounds; q = f'[out:json][timeout:80][bbox:{s},{w},{n},{e}];way["barrier"];out tags geom;'; open(RAW, "wb").write(urllib.request.urlopen(urllib.request.Request("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "map-build/1.0"}), timeout=100).read())
out = []
for e in json.load(open(RAW, encoding="utf8"))["elements"]:
    t = e.get("tags", {}); k = K.get(t.get("barrier")); p = [[round(q["lon"], 7), round(q["lat"], 7)] for q in e.get("geometry", []) if q]
    if not k or len(p) < 2 or not any(g.contains(shapely.Point(q)) for q in p): continue
    m = re.match(r"\d+(\.\d+)?", t.get("height", "")); out.append({"k": k, "h": min(6, max(.5, float(m[0]))) if m else {"wall": 1.8, "fence": 1.5}.get(k, 1), "p": p, **({"n": t["name"]} if "name" in t else {})})
json.dump(out, open(os.path.join(HERE, "..", "static", "data", "walls.json"), "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":")); print(len(out), "walls and fences")
for w in out:
    if 17.8 < w["p"][0][1] < 18.12 and 82.3 < w["p"][0][0] < 82.7: print(w["k"], w.get("n"), w["p"][0], len(w["p"]))
