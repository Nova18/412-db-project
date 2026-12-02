# CSE 412 Midterm: Fields of The World vs. FAOSTAT

PostgreSQL + PostGIS database for an LLM-agent app that compares satellite-derived field polygons (Fields of The World, FTW) against official cropland statistics (FAOSTAT) and administrative boundaries (geoBoundaries).

Pilot countries: Slovakia, Croatia, Slovenia.

## Repository contents

| File | Purpose |
|---|---|
| `schema.sql` | DDL for all 7 tables, indexes, and the 3-country seed rows |
| `queries/midterm_queries.sql` | INSERT, UPDATE, DELETE, and SELECT examples for the demo (planned, see Team) |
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
| `"User"` | App users. The name must be quoted in every query because `user` is a reserved word |
| `QueryLog` | Natural-language questions and the SQL the agent generated |

## Data facts to know before loading or querying

These come from checking the sources and the downloaded files. Re-verify any item marked as a file check before relying on it.

**FTW (Fields of The World)**
- The vector data is GeoParquet, split by year and UTM zone (`vector/{year}/zone=NN/utm{NN}.parquet`). It is not split by country. Slovakia, Croatia, and Slovenia fall in zones 33 and 34 (file check), so each country needs a bounding-box read and a clip to its boundary.
- Area is in square metres (`metrics:area`), not hectares. Divide by 10,000 to get hectares. Note that the FTW benchmark paper (arXiv 2409.16252) says hectares. The files, not the paper, are the authority here.
- Perimeter is in metres (`metrics:perimeter`).
- The confidence field is named `score`. It holds whole numbers from 0 to 100 and is not calibrated. The paper does not list a confidence field at all, so this comes from the file and the dataset page, and it is a file check.
- Geometry is stored as Polygon in the sampled files. The schema should accept MultiPolygon too, using `ST_Multi`.
- The FTW labels cover annual crops only. Permanent crops, pasture, and fallow land are excluded. Keep this in mind when comparing to FAOSTAT's total cropland.

**FAOSTAT (RL domain, Item 6620, Element 5110)**
- Area is in thousands of hectares. Multiply by 1000 to get hectares.
- Slovakia 2021 is 1344 (thousand hectares) in the Land Use bulk download. This is a file check.

**Country codes**
- Slovakia: ISO2 SK, ISO3 SVK, M49 703, FAO 199
- Croatia: ISO2 HR, ISO3 HRV, M49 191, FAO 98
- Slovenia: ISO2 SI, ISO3 SVN, M49 705, FAO 198

The Croatia (98) and Slovenia (198) FAO codes match the FAOSTAT area-code file.

## Design decisions

- **Delete rules.** The reference chain (Country, AdminRegion, FTWFieldPolygon, FAOStatRL, DisagreementResult) uses `ON DELETE RESTRICT`. Deleting a country fails until its child rows are removed, so research data can't be lost by accident. QueryLog uses `ON DELETE CASCADE` from `"User"`, because a user's logs belong to that user.
- **Unique keys.** DisagreementResult is unique on (country, region or -1, year). FAOStatRL is unique on (country, item, element, year).
- **Geometry.** FTW and AdminRegion geometry are `MultiPolygon` in 4326. Wrap loads with `ST_Multi()` so Polygon input is accepted.

## Data sources

- FTW vector data: https://source.coop/ftw/global-data-2e
- FTW benchmark paper: https://arxiv.org/pdf/2409.16252
- FTW reference paper (Scientific Data): https://www.nature.com/articles/s41597-024-03306-z
- FAOSTAT cropland (RL): https://www.fao.org/faostat/en/#data/RL
- FAOSTAT area harvested (QCL): https://www.fao.org/faostat/en/#data/QCL
- FAOSTAT census (WCAD, "All Data Normalized"): https://www.fao.org/faostat/en/#data/WCAD
- geoBoundaries downloads: https://www.geoboundaries.org/globalDownloads.html

## Open items

These still need a decision or a check before the data is loaded:

- Whether FAOSTAT `item` and `element` are stored as text (`'Cropland'`, `'Area'`) or codes (`'6620'`, `'5110'`). The demo SELECT assumes text. Confirm with the loader.
- The DisagreementResult unit: FTW area is in m² and FAOSTAT is in 1000 ha. Convert both to hectares before computing `diff_percent`.

## Team

- Schema: Sanjita
- Data acquisition and loading: Karan
- SQL queries: Bernice
- DisagreementResult computation and report assembly: Angelina

## Database setup

1. Install PostgreSQL 17+ with PostGIS.
2. Download the database dump (635 MB) into `db/`:
   https://drive.google.com/file/d/1QjGwAf_bLAAl2FWOuWDOkXnKm-A16axh/view?usp=sharing
3. Run `./setup.sh` from the repo root. It creates a `cse412_project` database and loads everything.
   - Different database name: `DB_NAME=mydb ./setup.sh`
   - Postgres not on your PATH: `PG_BIN=/opt/homebrew/opt/postgresql@17/bin ./setup.sh`

## Running the app

Run these after the database is set up (see Database setup above). Use three terminals, or run them one after another.

**Backend and agent** (FastAPI, serves the table endpoints and `POST /chat`)

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"          # get one at https://aistudio.google.com/apikey
uvicorn main:app --reload                 # http://localhost:8000 (docs at /docs)
```

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | none (required for `/chat`) | Gemini API key. Set it in the shell, never commit it. |
| `LLM_PROVIDER` | `gemini` | `gemini` or `createai` (`createai` is a stub until the ASU client is added in `backend/agent.py`) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `DATABASE_URL` | `dbname=cse412_project` | Postgres connection string |

The agent code is in `backend/agent.py` (loop), `backend/tools.py` (the 5 tools) and `backend/agent_routes.py` (`/chat`). The tests need no database or API key. They use Python's built-in `unittest`, so `pytest` is not required (and is not installed). Run them from the `backend` folder, with the venv active:

```bash
cd backend
python -m unittest discover -s tests
```

Use the full command: plain `python -m unittest` finds no tests.

**Frontend** (React + Vite, needs Node 20+)

```bash
cd frontend
npm install
npm run dev                               # http://localhost:5173
```

The frontend calls `http://localhost:8000` by default. To point it elsewhere, set `VITE_API_URL` (for example `VITE_API_URL=http://localhost:9000 npm run dev`). Create or pick a user on the Users page before using Chat.
