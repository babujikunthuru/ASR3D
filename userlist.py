"""Reads the user's own spreadsheet of places (one per town, see TOWN in geo.py). Edit the Excel file and rebuild to update the 3D town."""
import glob, os, re, zipfile
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
TOWN = os.environ.get("TOWN", "paderu")
FILE = os.path.join(HERE, "Paderu places directory with coordinates.xlsx")
if TOWN == "chinthapalli":  # the user saves each update as a new file: the newest one counts
    FILE = max((f for f in glob.glob(os.path.join(HERE, "Chin*places*.xlsx"))), key=os.path.getmtime)
N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
KIND = {"clothing": "clothing", "tailor": "tailor", "salon": "salon", "pharmacy": "pharmacy", "hospital / clinic": "hospital", "hotel / lodge": "lodge",
        "hotel / stay": "lodge", "restaurant": "restaurant", "cafe": "cafe", "cafe / tea": "cafe", "kirana / general": "kirana", "supermarket": "supermarket",
        "gift / fancy": "fancy", "stationery / xerox": "xerox", "jewellery": "jewellery", "mobile shop": "mobiles", "mobile / telecom": "mobiles", "bank": "bank",
        "atm": "atm", "petrol pump": "fuel", "temple": "hindu_place_of_worship", "cinema": "cinema", "bus station": "bus_station",
        "gas agency": "natural_gas_utility_provider", "bike / car service": "motorcycle_repair", "showroom": "showroom", "government office": "gov_office",
        "college": "college", "school": "school", "coaching": "coaching", "sports / fancy": "fancy", "liquor": "wines", "hardware": "hardware_store",
        "non-veg (chicken)": "chicken", "juice": "juice", "juice / ice cream": "juice", "home needs / furniture": "furniture", "coffee products": "coffee_shop",
        "footwear": "footwear", "used bikes": "showroom", "travel agency": "travel", "post office": "post_office",
        "fancy / jewellery": "fancy", "medical shop": "pharmacy", "hospital": "hospital", "health centre": "hospital", "petrol bunk": "fuel", "mechanic": "motorcycle_repair",
        "government school": "school", "private school": "school", "government college": "college", "hotel": "hotel_lodge", "tiffin / eatery": "tiffin_restaurant",
        "tiffin / lodge": "tiffin_restaurant", "bus stop": "bus_stop", "bus stand": "bus_station", "wine shop": "wines", "grocery / supermarket": "supermarket",
        "grocery / general": "kirana", "foods & crafts": "shop", "cafe / food": "cafe", "college / research": "research_office", "training centre": "coaching_training"}
CLEAN = {"State-run: Union Bank of India (Main Road)": "Union Bank of India (Main Road)",
         "Andhra Bank (listing, now part of Union Bank)": "Andhra Bank (now Union Bank)", "Bike mechanic (old bus stand)": "Bike mechanic",
         "Community Health Center (listing)": "Community Health Center", "Mali Dnesh Kumar (listed as pharmacy)": "Mali Dnesh Kumar", "ZPHS (listed as Zphs chettupalli)": "ZPHS",
         "Chintapalli (listing near bus stand)": "Tiffin near bus stand", "CHINTAPALLI (coffee shop listing)": "Coffee shop", "YTC (Youth Training Centre), ITDA": "APSSDC - YTC Chintapalli (Youth Training Centre)", "HP Petrol Bunk": "HP Petrol Bunk (Hindustan Petroleum)"}
# rows that are the same place as another row: the phone number moves over, the second pin is left out
JOIN = {"Hindustan Petroleum": "HP Petrol Bunk (Hindustan Petroleum)", "Community Health Center": "Government Area Hospital"} if TOWN == "chinthapalli" else {}
# rows without a location that the user's links showed to be a place already in the list: found by either name
ALSO = {"TWAHS (Girls) Chintapalle": "GTW Ashram School (Girls)", "St. Ann's Primary School, Antharla": "St. Ann's School"}
# places already on the map that are the same place as a row in the list
SAME = {"Apollo Pharmacy": "Apollo Pharmacy", "Government General Hospital, Paderu": "Government General Hospital", "New Amma medical centre paderu": "New Amma medical centre",
        "HDFC Bank ATM": "HDFC Bank ATM", "Tara Sitara": "Ge Max Multiplex", "APSRTC Bus Depot, Paderu": "APSRTC Bus Depot / RTC Complex",
        "Indane - Itda Gas Agency Paderu": "Indane - ITDA Gas Agency", "Hero": "Hero - Rasheed Motors", "ITDA Paderu": "ITDA",
        "Government Medical College, Paderu": "Government Medical College", "Mother Vocational Junior College": "Mother Vocational Jr College",
        "Sri Modamamba High School": "Sri Modamamba High School", "Vasavi Enterprises": "Vasavi Electricals and Hardware", "GTW Ashram School": "GTW Ashram School (Girls)"}
CAMPUS = ("Government General Hospital", "APSRTC Bus Depot / RTC Complex", "Government Medical College", "District Collector office", "APR Girls High School & Junior College") if TOWN == "paderu" else ("APSRTC Bus Stand", "Government Degree College", "Government Area Hospital", "EMR School", "RARS Chintapalle (Agricultural Research Station)")


# locations the user sent in chat (Google Maps links or coordinates), used while the Excel row has no location of its own
LINK = {"APSSDC - YTC Chintapalli (Youth Training Centre)": (17.8684738, 82.3586855),
        "APTWR Junior College (Boys)": (17.867284714951104, 82.35997743751082),
        "Government Junior College": (17.87387606, 82.35094978, "gov"),
        "KGBV (Kasturba Gandhi Balika Vidyalaya)": (17.85256, 82.49511, "gov", "The government list has it in Tajangi as Kasturiba High School")}
NOPIN = []  # names in the list that have no location


def rows():
    """List of dicts: cat, n, lat, lon, ph, note (rows without a location are left out)."""
    z = zipfile.ZipFile(FILE)
    ss = ["".join(t.text or "" for t in si.iter(N + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in z.namelist() else []
    out = []; NOPIN.clear()
    for r in list(ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(N + "row"))[1:]:
        d = {}
        for c in r.iter(N + "c"):
            v = c.find(N + "v")
            t = "".join(x.text or "" for x in c.iter(N + "t")) if c.get("t") == "inlineStr" else "" if v is None else ss[int(v.text)] if c.get("t") == "s" else v.text
            d[re.sub(r"\d", "", c.get("r"))] = (t or "").strip()
        try:
            la, lo = float(d["C"]), float(d["D"])
        except (KeyError, ValueError):
            n = CLEAN.get(d.get("B"), d.get("B"))
            if n in LINK: out.append(dict(cat=d.get("A", ""), n=n, lat=LINK[n][0], lon=LINK[n][1], ph=d.get("E", ""), note=(LINK[n] + ("", ""))[3] if len(LINK[n]) > 3 else "", src=LINK[n][2] if len(LINK[n]) > 2 else "link"))
            elif n: NOPIN.append(n)
            continue
        out.append(dict(cat=d.get("A", ""), n=CLEAN.get(d["B"], d["B"]), lat=la, lon=lo, ph=d.get("E", ""), note=d.get("F", "")))
    for a, b in ALSO.items():
        y = next((r for r in out if r["n"] == b), None)
        if y and a in NOPIN: y["alt"] = a; NOPIN.remove(a)
    for a, b in JOIN.items():
        x, y = (next((r for r in out if r["n"] == n), None) for n in (a, b))
        if x and y: y["ph"] = y["ph"] or x["ph"]; y["note"] = ""; out.remove(x); y["alt"] = "" if a in b or a.split()[0] in b else a
    return out


def merge(old, missing, xy):
    """User's rows win over earlier places that are the same spot; returns (places, names still without a location)."""
    import math
    new, lost = [], []
    for r in rows():
        if "looks wrong" in r["note"].lower():
            lost.append(r["n"]); continue
        k = KIND.get(r["cat"].lower(), "shop")
        if k == "bus_stop" and "stand" in r["n"].lower(): k = "bus_station"
        if k == "hospital" and "hospital" not in r["n"].lower(): k = "clinic"
        new.append(dict(n=r["n"], k=k, c=xy(r["lat"], r["lon"]), area=r["n"] in CAMPUS or k == "fuel", src=r.get("src", "list"), ph=r["ph"], alt=r.get("alt", ""), note=r["note"], cat=r["cat"]))
    names = {o["n"] for o in new}; keep = []; gone = []
    for o in old:
        d, q = min((math.dist(o["c"], u["c"]), u["n"]) for u in new if (u["k"] == "fuel") == (o["k"] in ("fuel", "gas_station")))
        same = SAME.get(o["n"]) in names or o["k"] in ("fuel", "gas_station") and d < 40 or o["n"] == "India1 ATM" and any(u["n"] == "India1 ATM" and math.dist(u["c"], o["c"]) < 8 for u in new)
        (gone if same else keep).append(o)
    low = {n.lower() for n in names}
    return new + keep, [m for m in missing if m.lower() not in low] + lost + (NOPIN if TOWN != "paderu" else [])


if __name__ == "__main__":
    R = rows(); print(len(R), "rows with a location;", sorted({r["cat"] for r in R if r["cat"].lower() not in KIND}), "unknown categories")
