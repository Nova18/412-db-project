"""The 5 agent tools as plain functions, plus the JSON schemas the LLM sees."""
import datetime
import decimal
import os
import re
from functools import lru_cache

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.environ.get("DATABASE_URL", "dbname=cse412_project")
MAX_ROWS = 500

# same country matcher as main.py: name, ISO2 or ISO3
COUNTRY = ("(LOWER(c.name) = LOWER(%(country)s) OR c.iso2 = UPPER(%(country)s)"
           " OR c.iso3 = UPPER(%(country)s))")

TABLES = {
    "country": ("Country", "One row per pilot country (Slovakia, Croatia, Slovenia) with ISO2, ISO3, M49 and FAO codes."),
    "adminregion": ("AdminRegion", "ADM1 regions from geoBoundaries. shape is the boundary geometry."),
    "ftwfieldpolygon": ("FTWFieldPolygon", "Millions of satellite-detected field polygons from FTW. Always filter or LIMIT. Only prediction_year 2024 is loaded."),
    "faostatrl": ("FAOStatRL", "Official FAOSTAT cropland statistics per country and year. Use item = 'Cropland' AND element = 'Area'."),
    "disagreementresult": ("DisagreementResult", "Precomputed FTW vs FAOSTAT comparison. region_id NULL = country-level row; region rows have no FAOSTAT figure."),
    "User": ('"User"', 'App users. Must be written "User" with quotes in SQL.'),
    "querylog": ("QueryLog", "Questions asked through the app and the SQL the agent used."),
}

SCHEMA_NOTES = [
    "All area columns are hectares. perimeter is metres. conf_score is 0-100.",
    'The User table must be quoted: "User".',
    "FTWFieldPolygon has millions of rows: always aggregate, filter or LIMIT.",
    "Never select fshape or shape directly; use ST_AsGeoJSON(...) only if the user asks for geometry.",
    "Match a country by name, iso2 or iso3 (e.g. 'Slovakia', 'SK', 'SVK').",
]


def db(sql, params=None, one=False, timeout="10s"):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        conn.read_only = True
        conn.execute(f"SET statement_timeout = '{timeout}'")
        cur = conn.execute(sql, params or {})
        return cur.fetchone() if one else cur.fetchall()


def jsonable(value):
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, (bytes, memoryview)):
        return "<binary omitted>"
    return value


# ---- 1. get_database_schema ----

@lru_cache(maxsize=1)
def get_database_schema():
    cols = db("""
        SELECT c.table_name, c.column_name,
               CASE WHEN c.data_type = 'USER-DEFINED' THEN c.udt_name ELSE c.data_type END AS type,
               c.is_nullable = 'YES' AS nullable,
               col_description(format('%%I.%%I', c.table_schema, c.table_name)::regclass,
                               c.ordinal_position) AS comment
        FROM information_schema.columns c
        WHERE c.table_schema = 'public' AND c.table_name = ANY(%(tables)s)
        ORDER BY c.table_name, c.ordinal_position""", {"tables": list(TABLES)})
    keys = db("""
        SELECT rel.relname AS table_name, att.attname AS column_name, con.contype,
               ref.relname AS ref_table
        FROM pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        JOIN pg_attribute att ON att.attrelid = con.conrelid AND att.attnum = ANY(con.conkey)
        LEFT JOIN pg_class ref ON ref.oid = con.confrelid
        WHERE con.contype IN ('p', 'f') AND rel.relname = ANY(%(tables)s)""",
        {"tables": list(TABLES)})
    key_info = {}
    for k in keys:
        key_info[(k["table_name"], k["column_name"])] = (
            "primary key" if k["contype"] == "p" else f"foreign key -> {TABLES[k['ref_table']][0]}")

    tables = {}
    for c in cols:
        name, desc = TABLES[c["table_name"]]
        t = tables.setdefault(name, {"description": desc, "columns": []})
        col = {"name": c["column_name"], "type": c["type"], "nullable": c["nullable"]}
        if (c["table_name"], c["column_name"]) in key_info:
            col["key"] = key_info[(c["table_name"], c["column_name"])]
        if c["comment"]:
            col["description"] = c["comment"]
        t["columns"].append(col)
    return {"tables": tables, "notes": SCHEMA_NOTES}


# ---- 2. find_dataset ----

DATASET_KEYWORDS = [
    ("DisagreementResult", ["disagree", "compare", "comparison", "gap", "difference", "differ",
                            "vs", "versus", "mismatch", "larger", "accuracy"],
     ["country_id", "region_id", "year", "diff_percent", "avg_confidence"],
     "Precomputed FTW vs FAOSTAT comparison. Prefer the compute_disagreement tool."),
    ("FTWFieldPolygon", ["field", "polygon", "ftw", "parcel", "confidence", "score", "perimeter",
                         "model", "satellite", "predicted", "detected"],
     ["region_id", "prediction_year", "conf_score", "area"],
     "Field polygons. Join AdminRegion and Country to filter by country. Always aggregate or LIMIT."),
    ("FAOStatRL", ["faostat", "fao", "official", "statistic", "reported", "government", "arable",
                   "national", "census"],
     ["country_id", "year", "item", "element", "area"],
     "Official cropland area in ha. Filter item = 'Cropland' AND element = 'Area'."),
    ("AdminRegion", ["region", "province", "county", "district", "admin", "boundary", "boundaries",
                     "subdivision"],
     ["country_id", "code", "name"],
     "ADM1 regions. Join FTWFieldPolygon.region_id for per-region figures."),
    ("Country", ["country", "countries", "slovakia", "croatia", "slovenia", "iso"],
     ["name", "iso2", "iso3", "fao_area_code"],
     "Country lookup. Join on country_id."),
    ('"User"', ["user", "researcher", "student", "admin", "role"],
     ["user_id", "role"], 'App users. Quote the table name: "User".'),
    ("QueryLog", ["history", "log", "asked", "past question", "previous"],
     ["user_id", "timestamp", "tools_used"], "Past questions and the SQL used."),
]

COUNTRY_ALIASES = {"slovakia": "Slovakia", "svk": "Slovakia", "croatia": "Croatia",
                   "hrv": "Croatia", "slovenia": "Slovenia", "svn": "Slovenia"}
# words that also hit "admin" or "score" inside unrelated words are rare enough to ignore


def find_dataset(description):
    text = (description or "").lower()
    words = set(re.findall(r"[a-z]+", text))
    matches = []
    for table, keywords, columns, why in DATASET_KEYWORDS:
        hits = [k for k in keywords if (k in words if " " not in k else k in text)
                or (len(k) > 4 and k in text)]
        if hits:
            matches.append({"table": table, "matched": hits, "filter_columns": columns, "why": why})
    if not matches:
        matches = [{"table": t, "matched": [], "filter_columns": c, "why": w}
                   for t, _, c, w in DATASET_KEYWORDS[:3]]
    matches.sort(key=lambda m: -len(m["matched"]))

    filters = {}
    countries = sorted({v for k, v in COUNTRY_ALIASES.items() if k in words})
    if countries:
        filters["country"] = countries
    years = sorted({int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", text)})
    if years:
        filters["year"] = years
    conf = re.search(r"(?:confidence|score)[^0-9]{0,20}(\d{1,3})", text)
    if conf:
        filters["conf_score_threshold"] = int(conf.group(1))
    return {"tables": matches, "suggested_filters": filters,
            "note": "FTW data is loaded for 2024 only."}


# ---- 3. execute_sql ----

BLOCKED = re.compile(
    r"\b(insert|update|delete|merge|upsert|drop|alter|create|truncate|grant|revoke|copy|"
    r"call|do|execute|prepare|deallocate|vacuum|reindex|cluster|lock|comment|security|"
    r"set|reset|listen|notify|refresh|import|into|"
    r"pg_sleep|pg_read_file|pg_read_binary_file|pg_ls_dir|pg_terminate_backend|"
    r"pg_cancel_backend|set_config|lo_import|lo_export|dblink)\b", re.I)


class SQLRejected(ValueError):
    pass


def validate_select(query):
    """Return the cleaned query, or raise SQLRejected. Read-only SELECT/WITH only."""
    if not isinstance(query, str) or not query.strip():
        raise SQLRejected("query is empty")
    q = query.strip()
    while q.endswith(";"):
        q = q[:-1].rstrip()
    if "--" in q or "/*" in q:
        raise SQLRejected("comments are not allowed")
    if "$$" in q:
        raise SQLRejected("dollar-quoted strings are not allowed")
    # blank out string literals and quoted identifiers so 'Update' or "User" can't trip the checks
    stripped = re.sub(r"'(?:[^']|'')*'", "''", q)
    stripped = re.sub(r'"(?:[^"]|"")*"', '""', stripped)
    if ";" in stripped:
        raise SQLRejected("only one statement is allowed")
    if not re.match(r"(select|with)\b", stripped, re.I):
        raise SQLRejected("only SELECT or WITH queries are allowed")
    bad = BLOCKED.search(stripped)
    if bad:
        raise SQLRejected(f"'{bad.group(1).upper()}' is not allowed in a read-only query")
    return q


@lru_cache(maxsize=1)
def geometry_oids():
    return {r["oid"] for r in db("SELECT oid FROM pg_type WHERE typname IN ('geometry', 'geography')")}


def execute_sql(query):
    try:
        q = validate_select(query)
    except SQLRejected as e:
        return {"error": f"Rejected: {e}"}
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            conn.read_only = True
            conn.execute("SET statement_timeout = '10s'")
            # wrap so every query is capped; fetch one extra row to detect truncation
            cur = conn.execute(f"SELECT * FROM ({q}) AS agent_query LIMIT {MAX_ROWS + 1}")
            geo = {d.name for d in cur.description if d.type_code in geometry_oids()}
            rows = cur.fetchall()
    except psycopg.Error as e:
        return {"error": str(e).strip().splitlines()[0]}
    truncated = len(rows) > MAX_ROWS
    rows = [{k: ("<geometry omitted, use ST_AsGeoJSON>" if k in geo else jsonable(v))
             for k, v in r.items()} for r in rows[:MAX_ROWS]]
    return {"rows": rows, "row_count": len(rows), "truncated": truncated, "sql": q}


# ---- 4. compute_disagreement ----

def _round(x, n=2):
    return None if x is None else round(float(x), n)


def compute_disagreement(country, year=None):
    c = db(f"SELECT c.country_id, c.name FROM Country c WHERE {COUNTRY}",
           {"country": country}, one=True)
    if not c:
        names = [r["name"] for r in db("SELECT name FROM Country ORDER BY name")]
        return {"error": f"Unknown country '{country}'. Available: {', '.join(names)}."}
    params = {"cid": c["country_id"], "year": year}

    if year is None:
        latest = db("""SELECT MAX(year) AS y FROM DisagreementResult WHERE country_id = %(cid)s""",
                    params, one=True)["y"]
        params["year"] = year = latest or 2024

    sql = """SELECT d.region_id, a.name AS region, d.predicted_area, d.crop_area,
                    d.diff_percent, d.avg_confidence
             FROM DisagreementResult d LEFT JOIN AdminRegion a ON a.region_id = d.region_id
             WHERE d.country_id = %(cid)s AND d.year = %(year)s
             ORDER BY a.name NULLS FIRST"""
    stored = db(sql, params)
    top = next((r for r in stored if r["region_id"] is None), None)
    if top:
        source = "DisagreementResult"
        regions = [r for r in stored if r["region_id"] is not None]
        ftw, fao, conf = top["predicted_area"], top["crop_area"], top["avg_confidence"]
        diff = top["diff_percent"]
    else:
        # not precomputed: compute from the raw tables (one scan, grouped by region)
        source = "computed on demand"
        sql = """SELECT a.region_id, a.name AS region, SUM(f.area) AS predicted_area,
                        NULL::float AS crop_area, NULL::float AS diff_percent,
                        AVG(f.conf_score) AS avg_confidence, COUNT(*) AS fields
                 FROM FTWFieldPolygon f JOIN AdminRegion a ON a.region_id = f.region_id
                 WHERE a.country_id = %(cid)s AND f.prediction_year = %(year)s
                 GROUP BY a.region_id, a.name ORDER BY a.name"""
        regions = db(sql, params, timeout="30s")
        if not regions:
            years = [r["y"] for r in db("SELECT DISTINCT prediction_year AS y FROM FTWFieldPolygon "
                                        "ORDER BY 1", timeout="30s")]
            return {"error": f"No FTW fields for {c['name']} in {year}. "
                             f"FTW years loaded: {years or 'none'}."}
        n = sum(r["fields"] for r in regions)
        ftw = sum(r["predicted_area"] or 0 for r in regions)
        conf = sum(float(r["avg_confidence"] or 0) * r["fields"] for r in regions) / n
        fao_row = db("""SELECT area FROM FAOStatRL WHERE country_id = %(cid)s AND year = %(year)s
                        AND item = 'Cropland' AND element = 'Area'""", params, one=True)
        fao = fao_row["area"] if fao_row else None
        diff = (ftw - fao) / fao * 100 if fao else None

    result = {
        "country": c["name"], "year": year, "source": source,
        "ftw_area_ha": _round(ftw), "fao_area_ha": _round(fao),
        "diff_percent": _round(diff), "avg_confidence": _round(conf),
        "regions": [{"region": r["region"], "ftw_area_ha": _round(r["predicted_area"]),
                     "avg_confidence": _round(r["avg_confidence"])} for r in regions],
        "sql": sql,
    }
    if fao is None:
        result["note"] = f"FAOSTAT has no cropland figure for {c['name']} in {year}."
    if not regions:
        result["note_regions"] = "No region-level results for this country and year."
    return result


# ---- 5. visualize_result ----

def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def visualize_result(result, kind="bar", x=None, y=None, title=None):
    rows = result.get("rows") if isinstance(result, dict) else result
    if not rows:
        return {"error": "Nothing to chart: run execute_sql or compute_disagreement first."}
    if kind not in ("bar", "scatter"):
        return {"error": "kind must be 'bar' or 'scatter'."}
    columns = list(rows[0])
    numeric = [c for c in columns if any(_is_num(r.get(c)) for r in rows)
               and all(r.get(c) is None or _is_num(r.get(c)) for r in rows)]
    ys = [y] if isinstance(y, str) else list(y or [])
    if x is None:
        x = next((c for c in columns if c not in numeric), columns[0]) if kind == "bar" \
            else (numeric[0] if numeric else None)
    if not ys:
        ys = [c for c in numeric if c != x and not c.endswith("_id")][:1]
    missing = [c for c in [x, *ys] if c not in columns]
    if missing:
        return {"error": f"Unknown column(s) {missing}. Available: {columns}."}
    bad = [c for c in ys if c not in numeric] + ([x] if kind == "scatter" and x not in numeric else [])
    if bad or not ys:
        return {"error": f"Column(s) {bad or 'y'} must be numeric. Numeric columns: {numeric}."}
    if len(ys) > 3:
        return {"error": "At most 3 y columns, and they must share a unit."}
    limit = 50 if kind == "bar" else MAX_ROWS
    label = lambda c: c.replace("_", " ")
    return {
        "kind": kind,
        "title": title or f"{', '.join(map(label, ys))} by {label(x)}",
        "x": {"key": x, "label": label(x)},
        "series": [{"key": c, "label": label(c)} for c in ys],
        "data": [{k: r.get(k) for k in [x, *ys]} for r in rows[:limit]],
        "truncated": len(rows) > limit,
    }


# ---- schemas for the LLM ----

TOOL_SCHEMAS = [
    {"name": "get_database_schema",
     "description": "List every table and column with types, keys, units and usage notes. "
                    "Call this before writing SQL if you are unsure of a name.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "find_dataset",
     "description": "Map a plain-English description to the relevant tables, filter columns, "
                    "and any countries, years or confidence thresholds it mentions.",
     "parameters": {"type": "object", "properties": {
         "description": {"type": "string", "description": "What the user wants to know."}},
         "required": ["description"]}},
    {"name": "execute_sql",
     "description": "Run one read-only PostgreSQL SELECT (or WITH) query and return rows as JSON. "
                    f"Results are capped at {MAX_ROWS} rows, 10 s timeout. No comments, no semicolons "
                    "between statements, no writes. Aggregate FTWFieldPolygon rather than listing it.",
     "parameters": {"type": "object", "properties": {
         "query": {"type": "string", "description": "A single SELECT statement."}},
         "required": ["query"]}},
    {"name": "compute_disagreement",
     "description": "FTW-estimated cropland vs FAOSTAT cropland for one country and year: "
                    "both areas in ha, percent difference ((FTW - FAO) / FAO * 100), average FTW "
                    "confidence, and per-region FTW area. Call once per country to compare countries.",
     "parameters": {"type": "object", "properties": {
         "country": {"type": "string", "description": "Country name, ISO2 or ISO3, e.g. 'Slovakia', 'SK'."},
         "year": {"type": "integer", "description": "Year. FTW is loaded for 2024 only; defaults to the latest."}},
         "required": ["country"]}},
    {"name": "visualize_result",
     "description": "Chart the rows from the most recent execute_sql call (or the countries from "
                    "compute_disagreement calls in this conversation). Use 'bar' to compare "
                    "categories and 'scatter' for two numeric columns. y columns must share a unit.",
     "parameters": {"type": "object", "properties": {
         "kind": {"type": "string", "enum": ["bar", "scatter"]},
         "x": {"type": "string", "description": "Column for the x-axis."},
         "y": {"type": "array", "items": {"type": "string"},
               "description": "1-3 numeric columns for the y-axis, same unit."},
         "title": {"type": "string", "description": "Short chart title."}},
         "required": ["kind"]}},
]

TOOLS = {
    "get_database_schema": get_database_schema,
    "find_dataset": find_dataset,
    "execute_sql": execute_sql,
    "compute_disagreement": compute_disagreement,
    "visualize_result": visualize_result,
}
