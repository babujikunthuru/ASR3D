"""Fetch the strip north of 18.110 (to 18.1245): roads, buildings, places, elevation. Existing rows stay first and unchanged."""
import csv, io, math, os, sys, threading, urllib.request
import duckdb
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "data")
REL = "2026-12-16.0"
B = dict(xmin=82.640, xmax=82.700, ymin=18.1095, ymax=18.1245)


def osm():
    u = "https://api.openstreetmap.org/api/0.6/map?bbox=82.635,18.108,82.705,18.128"
    q = urllib.request.Request(u, headers={"User-Agent": "map-builder/1.0"})
    d = urllib.request.urlopen(q, timeout=60).read()
    open(os.path.join(D, "osm_new", "north.osm"), "wb").write(d)
    print("osm bytes", len(d))


def overture(theme, typ, cols, out):
    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
    w = f"bbox.xmin<{B['xmax']} AND bbox.xmax>{B['xmin']} AND bbox.ymin<{B['ymax']} AND bbox.ymax>{B['ymin']}"
    p = os.path.join(D, out).replace("\\", "/")
    con.sql(f"COPY (SELECT {cols} FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme={theme}/type={typ}/*', hive_partitioning=1) WHERE {w}) TO '{p}' (HEADER)")
    print(out, sum(1 for _ in csv.reader(open(p, encoding="utf8"))) - 1)


T = [threading.Thread(target=osm),
     threading.Thread(target=overture, args=("buildings", "building", "id, ST_AsText(geometry) wkt, height, num_floors, class, subtype, names.primary AS name", "buildings_north.csv")),
     threading.Thread(target=overture, args=("places", "place", "id, ST_X(geometry) lon, ST_Y(geometry) lat, names.primary AS name, taxonomy.primary AS cat, basic_category AS bcat, operating_status AS status, confidence, addresses[1].freeform AS addr", "places_north.csv"))]
for t in T: t.start()
for t in T: t.join()
