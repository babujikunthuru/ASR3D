"""District borders around Chinthapalli, from Overture Maps (OpenStreetMap).  python fetch_district.py"""
import duckdb, os
REL = "2026-12-16.0"; c = duckdb.connect(); c.sql("install spatial;load spatial;install httpfs;load httpfs;set s3_region='us-west-2'")
c.sql(f"""copy (select id, names.primary as name, names.common as common, subtype, class, region, ST_AsText(geometry) as wkt, ST_Area(geometry) as area from read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme=divisions/type=division_area/*', hive_partitioning=1)
  where country='IN' and bbox.xmax>80.5 and bbox.xmin<83.5 and bbox.ymax>16.9 and bbox.ymin<18.6) to 'raw/districts.parquet' (format parquet)""")
for r in c.sql("select subtype,class,name,region,round(area,3) from 'raw/districts.parquet' where subtype in ('county','region','macrocounty') order by 1,3").fetchall(): print(r)
print(c.sql("select subtype,count(*) from 'raw/districts.parquet' group by 1").fetchall())
