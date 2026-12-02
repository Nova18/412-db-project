import duckdb, sys, time
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2024
c = duckdb.connect()
c.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")

# country rectangles, taken from AdminRegion (ST_Extent)
boxes = {
    "SK": (16.833, 47.731, 22.566, 49.614),
    "HR": (13.490, 42.392, 19.447, 46.555),
    "SI": (13.401, 45.427, 16.597, 46.869),
}
inside = " OR ".join(
    f"(bbox.xmin >= {x0} AND bbox.ymin >= {y0} AND bbox.xmax <= {x1} AND bbox.ymax <= {y1})"
    for x0, y0, x1, y1 in boxes.values()
)
base = f"https://data.source.coop/ftw/global-data-2e/vector/{YEAR}"
src = " UNION ALL ".join(
    f"SELECT * FROM read_parquet('{base}/zone={z}/utm{z}.parquet') WHERE {inside}"
    for z in (33, 34)
)

t = time.time()
c.sql(f"""CREATE TABLE f AS
          SELECT id, zone, geometry, "metrics:area" AS area_m2,
                 "metrics:perimeter" AS perim_m, score
          FROM ({src})""")
print("downloaded", c.sql("SELECT COUNT(*) FROM f").fetchall()[0][0],
      "fields in", round(time.time() - t), "sec")
print(c.sql("SELECT ST_GeometryType(geometry) AS shape_type, COUNT(*) AS n FROM f GROUP BY 1"))

out = f"data/ftw/ftw_{YEAR}.csv"
c.sql(f"""COPY (SELECT id, zone, {YEAR} AS year, area_m2, perim_m, score,
                       ST_AsHEXWKB(geometry) AS wkb
                FROM f) TO '{out}' (HEADER, DELIMITER ',')""")
print("wrote", out)
