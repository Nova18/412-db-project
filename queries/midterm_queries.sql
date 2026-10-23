-- CSE 412 midterm - SQL queries (Section 3)
-- a-c use a test field with no region so they don't touch real data

-- a. INSERT

-- add a test field (fshape is MultiPolygon so wrap it in ST_Multi)
INSERT INTO FTWFieldPolygon (fshape, conf_score, area, perimeter, prediction_year)
VALUES (ST_Multi(ST_GeomFromText('POLYGON((21.300 48.500, 21.303 48.500, 21.303 48.502, 21.300 48.502, 21.300 48.500))', 4326)),
        72, 4.9306, 888, 2021);

-- check it went in
SELECT field_id, conf_score, area, perimeter, prediction_year, ST_AsText(fshape) AS shape
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 4.9306;

-- b. UPDATE

-- bump the confidence score
UPDATE FTWFieldPolygon
SET conf_score = 85
WHERE region_id IS NULL AND area = 4.9306;

-- should show 85 now
SELECT field_id, conf_score, area, prediction_year
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 4.9306;

-- c. DELETE

-- remove the test field
DELETE FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 4.9306;

-- should be 0
SELECT COUNT(*) AS test_rows_left
FROM FTWFieldPolygon
WHERE region_id IS NULL AND area = 4.9306;

-- d. SELECT

-- FTW vs FAOSTAT cropland for Slovakia 2024, both in ha (both columns already stored in ha)
SELECT c.name AS country,
       COUNT(*) AS ftw_fields,
       ROUND(SUM(f.area)::numeric) AS ftw_cropland_ha,
       (SELECT s.area FROM FAOStatRL s
        WHERE s.country_id = c.country_id AND s.year = 2024
          AND s.item = 'Cropland' AND s.element = 'Area') AS fao_cropland_ha
FROM FTWFieldPolygon f
JOIN AdminRegion a ON a.region_id = f.region_id
JOIN Country c ON c.country_id = a.country_id
WHERE c.iso3 = 'SVK' AND f.prediction_year = 2024
GROUP BY c.country_id, c.name;

-- e. DisagreementResult: INSERT (computed) + 2nd SELECT

-- compute disagreement values for all three pilot countries and load into DisagreementResult
INSERT INTO DisagreementResult (country_id, region_id, year, predicted_area, crop_area, diff_percent, avg_confidence)
SELECT
    ADMINREGION.country_id AS CountryId,
    NULL AS RegionId,
    FTWFIELDPOLYGON.prediction_year AS Year,
    SUM(FTWFIELDPOLYGON.area) AS ModelArea,
    FAOSTATRL.area AS CropArea,
    ROUND( CAST( ((SUM(FTWFIELDPOLYGON.area) - FAOSTATRL.area) / FAOSTATRL.area) * 100 AS NUMERIC ), 2) AS DiffPercent,
    AVG(FTWFIELDPOLYGON.conf_score) AS AvgConfidence
FROM FTWFIELDPOLYGON, ADMINREGION, FAOSTATRL
WHERE FTWFIELDPOLYGON.region_id = ADMINREGION.region_id
  AND ADMINREGION.country_id = FAOSTATRL.country_id
  AND FTWFIELDPOLYGON.prediction_year = FAOSTATRL.year
  AND FAOSTATRL.item = 'Cropland'
  AND FAOSTATRL.element = 'Area'
GROUP BY ADMINREGION.country_id, FTWFIELDPOLYGON.prediction_year, FAOSTATRL.area;

-- check it went in
SELECT * FROM DisagreementResult;

-- rank the three pilot countries by size of disagreement between FTW and FAOSTAT 
SELECT COUNTRY.name AS CountryName, DISAGREEMENTRESULT.year AS Year, DISAGREEMENTRESULT.diff_percent AS DiffPercent, DISAGREEMENTRESULT.avg_confidence AS AvgConfidence
FROM DISAGREEMENTRESULT, COUNTRY
WHERE DISAGREEMENTRESULT.country_id = COUNTRY.country_id
ORDER BY DISAGREEMENTRESULT.diff_percent DESC;
