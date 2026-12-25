"""Real outline of every building in the region, for the 3D view.  python fetch_shapes.py  ->  raw/shapes.parquet (large, only needed to build the app)"""
import os, duckdb, time
REL = "2026-12-16.0"; W, S, E, N = 81.3, 17.0, 83.9, 18.9; t = time.time()
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", "shapes.parquet").replace("\\", "/")
con = duckdb.connect(); con.sql("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='3GB'; SET threads=10; SET preserve_insertion_order=false;")
con.sql(f"COPY (SELECT geometry, height, num_floors, class FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme=buildings/type=building/*', hive_partitioning=1) WHERE bbox.xmin<{E} AND bbox.xmax>{W} AND bbox.ymin<{N} AND bbox.ymax>{S}) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
print(con.sql(f"select count(*), count(height), count(num_floors) from '{out}'").fetchall(), os.path.getsize(out) / 1e6, "MB", time.time() - t)
