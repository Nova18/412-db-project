-- CSE 412 midterm - SQL queries (Section 3)
-- a-c use a test field with no region so they don't touch real data

-- a. INSERT

-- add a test field (fshape is MultiPolygon so wrap it in ST_Multi)
INSERT INTO FTWFieldPolygon (fshape, conf_score, area, perimeter, prediction_year)
VALUES (ST_Multi(ST_GeomFromText('POLYGON((21.300 48.500, 21.303 48.500, 21.303 48.502, 21.300 48.502, 21.300 48.500))', 4326)),
        72, 49306, 888, 2021);

-- check it went in
SELECT field_id, conf_score, area, perimeter, prediction_year, ST_AsText(fshape) AS shape
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 49306;

-- b. UPDATE

-- bump the confidence score
UPDATE FTWFieldPolygon
SET conf_score = 85
WHERE region_id IS NULL AND area = 49306;

-- should show 85 now
SELECT field_id, conf_score, area, prediction_year
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 49306;

-- c. DELETE

-- remove the test field
DELETE FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 49306;

-- should be 0
SELECT COUNT(*) AS test_rows_left
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 49306;

-- d. SELECT

-- FTW vs FAOSTAT cropland for Slovakia 2021, both in ha (FTW m2 / 10000, FAO 1000 ha * 1000)
SELECT c.name AS country,
       COUNT(*) AS ftw_fields,
       ROUND(SUM(f.area)::numeric / 10000) AS ftw_cropland_ha,
       (SELECT s.area * 1000 FROM FAOStatRL s
        WHERE s.country_id = c.country_id AND s.year = 2021
          AND s.item = 'Cropland' AND s.element = 'Area') AS fao_cropland_ha
FROM FTWFieldPolygon f
JOIN AdminRegion a ON a.region_id = f.region_id
JOIN Country c ON c.country_id = a.country_id
WHERE c.iso3 = 'SVK' AND f.prediction_year = 2021
GROUP BY c.country_id, c.name;
