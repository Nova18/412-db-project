DROP TABLE IF EXISTS stage_faostat;
CREATE TABLE stage_faostat (
    area_code TEXT, area_code_m49 TEXT, area TEXT,
    item_code TEXT, item TEXT,
    element_code TEXT, element TEXT,
    year_code TEXT, year TEXT, unit TEXT,
    value TEXT, flag TEXT, note TEXT
);

\copy stage_faostat FROM 'data/faostat/landuse.csv' WITH (FORMAT csv, HEADER true, ENCODING 'LATIN1')

INSERT INTO FAOStatRL (country_id, item, element, year, area, flag)
SELECT c.country_id, s.item, s.element, s.year::INTEGER,
       NULLIF(s.value, '')::FLOAT * 1000, s.flag
FROM stage_faostat s
JOIN Country c ON c.fao_area_code = s.area_code::INTEGER
WHERE s.item_code = '6620'
  AND s.element_code = '5110';
