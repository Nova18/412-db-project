-- Rebuilds DisagreementResult.
-- Country rows: FTW total vs FAOSTAT cropland.
-- Region rows: FTW area + avg confidence only (FAOSTAT has no regional figures).
BEGIN;
DELETE FROM DisagreementResult;

INSERT INTO DisagreementResult
    (country_id, region_id, year, predicted_area, crop_area, diff_percent, avg_confidence)
SELECT a.country_id, NULL, f.prediction_year,
       SUM(f.area), s.area,
       (SUM(f.area) - s.area) / s.area * 100,
       AVG(f.conf_score)
FROM FTWFieldPolygon f
JOIN AdminRegion a ON a.region_id = f.region_id
JOIN FAOStatRL s   ON s.country_id = a.country_id
                  AND s.year = f.prediction_year
                  AND s.item = 'Cropland' AND s.element = 'Area'
GROUP BY a.country_id, f.prediction_year, s.area;

INSERT INTO DisagreementResult
    (country_id, region_id, year, predicted_area, crop_area, diff_percent, avg_confidence)
SELECT a.country_id, a.region_id, f.prediction_year,
       SUM(f.area), NULL, NULL, AVG(f.conf_score)
FROM FTWFieldPolygon f
JOIN AdminRegion a ON a.region_id = f.region_id
GROUP BY a.country_id, a.region_id, f.prediction_year;
COMMIT;

SELECT COUNT(*) FILTER (WHERE region_id IS NULL)     AS country_rows,
       COUNT(*) FILTER (WHERE region_id IS NOT NULL) AS region_rows
FROM DisagreementResult;
