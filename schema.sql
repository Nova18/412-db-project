CREATE EXTENSION IF NOT EXISTS postgis;

DROP TABLE IF EXISTS QueryLog CASCADE;
DROP TABLE IF EXISTS DisagreementResult CASCADE;
DROP TABLE IF EXISTS FAOStatRL CASCADE;
DROP TABLE IF EXISTS FTWFieldPolygon CASCADE;
DROP TABLE IF EXISTS AdminRegion CASCADE;
DROP TABLE IF EXISTS "User" CASCADE;
DROP TABLE IF EXISTS Country CASCADE;

CREATE TABLE Country (
    country_id     SERIAL PRIMARY KEY,
    iso2           VARCHAR(2)  NOT NULL UNIQUE,
    iso3           VARCHAR(3)  NOT NULL UNIQUE,
    m49_code       INTEGER     NOT NULL UNIQUE,
    fao_area_code  INTEGER     NOT NULL UNIQUE,
    name           VARCHAR(50) NOT NULL UNIQUE
);

-- can't delete a country or region that still has data (only QueryLog cascades)
CREATE TABLE AdminRegion (
    region_id   SERIAL PRIMARY KEY,
    country_id  INTEGER     NOT NULL REFERENCES Country(country_id) ON DELETE RESTRICT,
    code        VARCHAR(20),
    name        VARCHAR(50) NOT NULL,
    shape       geometry(MultiPolygon, 4326) NOT NULL
);

CREATE TABLE FTWFieldPolygon (
    field_id         SERIAL PRIMARY KEY,
    region_id        INTEGER REFERENCES AdminRegion(region_id) ON DELETE RESTRICT,
    fshape           geometry(MultiPolygon, 4326) NOT NULL,
    conf_score       NUMERIC(5,2) CHECK (conf_score BETWEEN 0 AND 100),
    area             FLOAT CHECK (area >= 0),
    perimeter        FLOAT CHECK (perimeter >= 0),
    prediction_year  INTEGER NOT NULL
);

CREATE TABLE FAOStatRL (
    record_id   SERIAL PRIMARY KEY,
    country_id  INTEGER     NOT NULL REFERENCES Country(country_id) ON DELETE RESTRICT,
    item        VARCHAR(50) NOT NULL,
    element     VARCHAR(50) NOT NULL,
    year        INTEGER     NOT NULL,
    area        FLOAT       CHECK (area >= 0),
    flag        VARCHAR(10),
    UNIQUE (country_id, item, element, year)
);

CREATE TABLE DisagreementResult (
    result_id        SERIAL PRIMARY KEY,
    region_id        INTEGER REFERENCES AdminRegion(region_id) ON DELETE RESTRICT,
    country_id       INTEGER NOT NULL REFERENCES Country(country_id) ON DELETE RESTRICT,
    year             INTEGER NOT NULL,
    predicted_area   FLOAT,
    crop_area        FLOAT,
    diff_percent     FLOAT,
    avg_confidence   FLOAT
);
CREATE UNIQUE INDEX uq_disagreement
    ON DisagreementResult (country_id, COALESCE(region_id, -1), year);

CREATE TABLE "User" (
    user_id  SERIAL PRIMARY KEY,
    name     VARCHAR(50) NOT NULL,
    role     VARCHAR(20) NOT NULL CHECK (role IN ('researcher', 'student', 'admin'))
);

CREATE TABLE QueryLog (
    log_id      SERIAL PRIMARY KEY,
    user_id     INTEGER   NOT NULL REFERENCES "User"(user_id) ON DELETE CASCADE,
    question    TEXT      NOT NULL,
    sql_query   TEXT,
    tools_used  TEXT,
    timestamp   TIMESTAMP NOT NULL DEFAULT now()
);

-- units, checked against the real FTW and FAOSTAT files
COMMENT ON COLUMN FTWFieldPolygon.fshape IS 'some FTW fields are MultiPolygon, wrap with ST_Multi() when loading';
COMMENT ON COLUMN FTWFieldPolygon.conf_score IS 'FTW score column, 0-100';
COMMENT ON COLUMN FTWFieldPolygon.area IS 'ha';
COMMENT ON COLUMN FTWFieldPolygon.perimeter IS 'm';
COMMENT ON COLUMN FAOStatRL.area IS 'ha';

CREATE INDEX idx_adminregion_shape ON AdminRegion USING GIST (shape);
CREATE INDEX idx_ftw_fshape        ON FTWFieldPolygon USING GIST (fshape);
CREATE INDEX idx_ftw_region_year   ON FTWFieldPolygon (region_id, prediction_year);

INSERT INTO Country (iso2, iso3, m49_code, fao_area_code, name) VALUES
    ('SK', 'SVK', 703, 199, 'Slovakia'),
    ('HR', 'HRV', 191,  98, 'Croatia'),
    ('SI', 'SVN', 705, 198, 'Slovenia');

COMMENT ON COLUMN FAOStatRL.item IS 'FAOSTAT item text; Cropland = item code 6620';
COMMENT ON COLUMN FAOStatRL.element IS 'FAOSTAT element text; Area = element code 5110';
