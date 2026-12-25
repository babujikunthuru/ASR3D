"""Buildings (positions only) and named places for the whole region.  python fetch_overture.py buildings|places"""
import sys, os, duckdb
REL = "2026-12-16.0"; W, S, E, N = 81.3, 17.0, 83.9, 18.9
what = sys.argv[1]; out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", what + ".parquet").replace("\\", "/")
con = duckdb.connect(); con.sql("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='2GB'; SET threads=8;")
cols = dict(buildings="((bbox.xmin+bbox.xmax)/2)::DOUBLE AS lon, ((bbox.ymin+bbox.ymax)/2)::DOUBLE AS lat",
            places="bbox.xmin::DOUBLE AS lon, bbox.ymin::DOUBLE AS lat, names.primary AS name, names.common AS alt, basic_category AS cat, taxonomy.primary AS cat2, operating_status AS status, confidence AS conf, phones[1] AS phone")[what]
con.sql(f"COPY (SELECT {cols} FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme={what}/type={what[:-1]}/*', hive_partitioning=1) WHERE bbox.xmin<{E} AND bbox.xmax>{W} AND bbox.ymin<{N} AND bbox.ymax>{S}) TO '{out}' (FORMAT parquet)")
print(what, con.sql(f"select count(*) from '{out}'").fetchall()[0][0])
