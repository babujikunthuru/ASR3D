import duckdb, sys
REL="2026-12-16.0"
B=dict(xmin=82.640,xmax=82.700,ymin=18.060,ymax=18.110)
con=duckdb.connect()
con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
w=f"bbox.xmin<{B['xmax']} AND bbox.xmax>{B['xmin']} AND bbox.ymin<{B['ymax']} AND bbox.ymax>{B['ymin']}"
import os
if not os.path.exists("buildings.csv"): con.sql(f"""COPY (SELECT id, ST_AsText(geometry) wkt, height, num_floors, class, subtype, names.primary AS name
 FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme=buildings/type=building/*', hive_partitioning=1) WHERE {w})
 TO 'buildings.csv' (HEADER)""")
print("buildings", con.sql("select count(*) from 'buildings.csv'").fetchall())
con.sql(f"""COPY (SELECT id, ST_X(geometry) lon, ST_Y(geometry) lat, names.primary AS name, taxonomy.primary AS cat, basic_category AS bcat, operating_status AS status,
 confidence, addresses[1].freeform AS addr
 FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme=places/type=place/*', hive_partitioning=1) WHERE {w})
 TO 'places.csv' (HEADER)""")
print("places", con.sql("select count(*) from 'places.csv'").fetchall())
