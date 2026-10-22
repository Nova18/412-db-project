# CSE 412 Midterm: Fields of The World vs. FAOSTAT

PostgreSQL + PostGIS database for an LLM-agent app that compares satellite-derived field polygons (Fields of The World, FTW) against official cropland statistics (FAOSTAT) and administrative boundaries (geoBoundaries).

Pilot countries: Slovakia, Croatia, Slovenia.

## Repository contents

| File | Purpose |
|---|---|
| `schema.sql` | DDL for all 7 tables, indexes, and the 3-country seed rows |
| `README.md` | This file |

Data files are not stored in this repo. Download them from the sources below and keep them out of git.

## Requirements

- PostgreSQL 16 (other recent versions should work)
- PostGIS extension

## Run the schema

```bash
createdb cse412
psql -d cse412 -f schema.sql
psql -d cse412 -c "\dt"
```

The script drops and recreates the tables, so it is safe to re-run on a clean database.

## Tables

| Table | Holds |
|---|---|
| `Country` | One row per pilot country, with ISO2, ISO3, M49, and FAO area codes |
| `AdminRegion` | ADM1 regions from geoBoundaries |
| `FTWFieldPolygon` | Field polygons from FTW |
| `FAOStatRL` | FAOSTAT cropland (RL domain) statistics |
| `DisagreementResult` | Computed comparisons between FTW and FAOSTAT by country, region, and year |
| `"User"` | App users |
| `QueryLog` | Natural-language questions and the SQL the agent generated |

## Design decisions

- **Delete rules.** The reference chain (Country, AdminRegion, FTWFieldPolygon, FAOStatRL, DisagreementResult) uses the default RESTRICT rule. Deleting a country fails until its child rows are removed, so research data can't be lost by accident. QueryLog uses `ON DELETE CASCADE` from `"User"`, because a user's logs belong to that user.
- **Unique keys.** DisagreementResult is unique on (country, region or -1, year). Planned: FAOStatRL unique on (country, item, element, year). Not yet in `schema.sql`.
- **Geometry.** Planned: FTW and AdminRegion geometry as `MultiPolygon` in 4326, so loads accept either Polygon or MultiPolygon input. Not yet in `schema.sql`, which still has `Polygon` for FTW.

## Data sources

- FTW vector data: https://source.coop/ftw/global-data-2e
- FTW benchmark paper: https://arxiv.org/pdf/2409.16252
- FTW reference paper (Scientific Data): https://www.nature.com/articles/s41597-024-03306-z
- FAOSTAT cropland (RL): https://www.fao.org/faostat/en/#data/RL
- FAOSTAT area harvested (QCL): https://www.fao.org/faostat/en/#data/QCL
- FAOSTAT census (WCAD, "All Data Normalized"): https://www.fao.org/faostat/en/#data/WCAD
- geoBoundaries downloads: https://www.geoboundaries.org/globalDownloads.html

## Open items

These need to be checked against the downloaded files before the data is loaded:

- Field area units (the FTW paper says hectares; confirm in the files)
- Whether FTW has a confidence/score column, and its name and range
- Whether field geometries are Polygon or MultiPolygon
- Croatia and Slovenia FAO area codes (currently not confirmed)
- FAOSTAT area units (thousands of hectares)

## Team

- Schema: Sanjita
- Data acquisition and loading: Karan
- SQL queries: Bernice
- DisagreementResult computation and report assembly: Angelina
