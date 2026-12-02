-- One-time migration: only for databases built from the old schema (m_49_code as VARCHAR).
-- Fresh setups don't need this; schema.sql is already correct.
BEGIN;
ALTER TABLE Country RENAME COLUMN m_49_code TO m49_code;
ALTER TABLE Country ALTER COLUMN m49_code TYPE INTEGER USING m49_code::INTEGER;
ALTER TABLE AdminRegion DROP CONSTRAINT adminregion_country_id_fkey,
  ADD CONSTRAINT adminregion_country_id_fkey FOREIGN KEY (country_id)
      REFERENCES Country(country_id) ON DELETE RESTRICT;
ALTER TABLE FTWFieldPolygon DROP CONSTRAINT ftwfieldpolygon_region_id_fkey,
  ADD CONSTRAINT ftwfieldpolygon_region_id_fkey FOREIGN KEY (region_id)
      REFERENCES AdminRegion(region_id) ON DELETE RESTRICT;
ALTER TABLE FAOStatRL DROP CONSTRAINT faostatrl_country_id_fkey,
  ADD CONSTRAINT faostatrl_country_id_fkey FOREIGN KEY (country_id)
      REFERENCES Country(country_id) ON DELETE RESTRICT,
  ADD CONSTRAINT faostatrl_country_id_item_element_year_key
      UNIQUE (country_id, item, element, year);
ALTER TABLE DisagreementResult DROP CONSTRAINT disagreementresult_region_id_fkey,
  DROP CONSTRAINT disagreementresult_country_id_fkey,
  ADD CONSTRAINT disagreementresult_region_id_fkey FOREIGN KEY (region_id)
      REFERENCES AdminRegion(region_id) ON DELETE RESTRICT,
  ADD CONSTRAINT disagreementresult_country_id_fkey FOREIGN KEY (country_id)
      REFERENCES Country(country_id) ON DELETE RESTRICT;
ALTER TABLE "User" ADD CONSTRAINT user_role_check
  CHECK (role IN ('researcher', 'student', 'admin'));
COMMENT ON COLUMN FTWFieldPolygon.fshape IS 'some FTW fields are MultiPolygon, wrap with ST_Multi() when loading';
COMMENT ON COLUMN FTWFieldPolygon.conf_score IS 'FTW score column, 0-100';
COMMENT ON COLUMN FTWFieldPolygon.area IS 'ha';
COMMENT ON COLUMN FTWFieldPolygon.perimeter IS 'm';
COMMENT ON COLUMN FAOStatRL.area IS 'ha';
COMMIT;
SELECT * FROM Country;
