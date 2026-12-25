"""Keep only what the app needs from a Geofabrik file.  python extract_osm.py in.osm.pbf out.pickle"""
import sys, pickle, time, osmium
W, S, E, N = 81.3, 17.0, 83.9, 18.9
src, dst = sys.argv[1:3]; t0 = time.time()
WAY = ("highway", "railway", "waterway"); POI = ("amenity", "shop", "tourism", "office", "healthcare", "leisure", "historic", "place", "natural", "man_made", "public_transport", "aeroway", "landuse")
NODE = ("traffic_calming", "crossing", "barrier", "ford", "mountain_pass")
nodes, ways, rels = {}, {}, []
fp = osmium.FileProcessor(src).with_locations().with_filter(osmium.filter.KeyFilter(*WAY, *POI, *NODE, "restriction"))
for o in fp:
    if o.is_node():
        lo, la = o.location.lon, o.location.lat
        if W <= lo <= E and S <= la <= N: nodes[o.id] = (la, lo, {t.k: t.v for t in o.tags})
    elif o.is_way():
        T = o.tags; line = any(k in T for k in WAY)
        if not line and "name" not in T: continue
        P = [(n.ref, n.lat, n.lon) for n in o.nodes if n.location.valid()]
        if len(P) > 1 and any(W <= p[2] <= E and S <= p[1] <= N for p in P): ways[o.id] = (P, {t.k: t.v for t in T})
    elif "restriction" in o.tags: rels.append(([(m.type, m.ref, m.role) for m in o.members], o.tags["restriction"]))
wid = set(ways); rels = [r for r in rels if any(t == "w" and i in wid for t, i, _ in r[0])]
pickle.dump((nodes, ways, rels), open(dst, "wb"), 5)
print(dst, "nodes", len(nodes), "ways", len(ways), "restrictions", len(rels), f"{time.time()-t0:.0f}s")
