INSERT INTO AdminRegion (country_id, code, name, shape)
SELECT c.country_id, s.shapeiso, s.shapename, ST_Multi(s.geom)
FROM stage_regions s
JOIN Country c ON c.iso3 = s.shapegroup;
