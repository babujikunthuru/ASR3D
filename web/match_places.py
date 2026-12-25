"""python match_places.py  -> each spreadsheet row with the closest places already on the map."""
import sys, os, json, math, zipfile, re
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import geo
N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
z = zipfile.ZipFile(os.path.join(ROOT, "Paderu places directory with coordinates.xlsx"))
ss = ["".join(t.text or "" for t in si.iter(N + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in z.namelist() else []
S = json.load(open(os.path.join(ROOT, "data", "web_scene.json"), encoding="utf8"))["shops"]
for r in list(ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(N + "row"))[1:]:
    d = {}
    for c in r.iter(N + "c"):
        v = c.find(N + "v")
        t = "".join(x.text or "" for x in c.iter(N + "t")) if c.get("t") == "inlineStr" else "" if v is None else ss[int(v.text)] if c.get("t") == "s" else v.text
        d[re.sub(r"\d", "", c.get("r"))] = t
    if not d.get("C") or not d.get("B"):
        continue
    x, y = geo.xy(float(d["C"]), float(d["D"]))
    q = sorted((math.dist((x, y), s["c"]), s["n"], s["k"]) for s in S)[:2]
    print(d["B"][:44].ljust(44), f"{x:7.0f},{y:6.0f}", " | ".join(f"{a:4.0f}m {n[:34]} ({k})" for a, n, k in q))
