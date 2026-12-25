"""python -I read_xlsx.py FILE  -> prints every sheet and row (standard library only)."""
import sys, zipfile, re
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf8")
z = zipfile.ZipFile(sys.argv[1])
N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ss = []
if "xl/sharedStrings.xml" in z.namelist():
    ss = ["".join(t.text or "" for t in si.iter(N + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
print([s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(N + "sheet")])
for f in sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet")):
    print("==", f)
    for r in ET.fromstring(z.read(f)).iter(N + "row"):
        o = []
        for c in r.iter(N + "c"):
            v = c.find(N + "v")
            t = "".join(x.text or "" for x in c.iter(N + "t")) if c.get("t") == "inlineStr" else "" if v is None else ss[int(v.text)] if c.get("t") == "s" else v.text
            o.append(re.sub(r"\d", "", c.get("r")) + "=" + str(t))
        print(r.get("r"), " | ".join(o))
for f in z.namelist():
    if f.startswith("xl/worksheets/_rels"):
        for r in ET.fromstring(z.read(f)):
            print(r.get("Id"), r.get("Target"))
