\timing on
DROP TABLE IF EXISTS stage_ftw;
CREATE TABLE stage_ftw (
    ftw_id TEXT, zone INTEGER, year INTEGER,
    area_m2 FLOAT, perim_m FLOAT, score SMALLINT,
    geom geometry
);
\copy stage_ftw FROM 'data/ftw/ftw_2024.csv' WITH (FORMAT csv, HEADER true)

DROP TABLE IF EXISTS region_pieces;
CREATE TABLE region_pieces AS
SELECT region_id, ST_Subdivide(shape, 256) AS piece FROM AdminRegion;
CREATE INDEX ON region_pieces USING GIST (piece);

INSERT INTO FTWFieldPolygon (region_id, fshape, conf_score, area, perimeter, prediction_year)
SELECT p.region_id,
       ST_Multi(ST_SetSRID(s.geom, 4326)),
       s.score,
       s.area_m2 / 10000.0,
       s.perim_m,
       s.year
FROM stage_ftw s
JOIN region_pieces p
  ON ST_Contains(p.piece, ST_SetSRID(ST_PointOnSurface(s.geom), 4326));
