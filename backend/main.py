"""FastAPI backend for the FTW vs FAOSTAT app: an endpoint for every table."""
import os
from typing import Literal, Optional

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATABASE_URL = os.environ.get("DATABASE_URL", "dbname=cse412_project")

app = FastAPI(title="FTW vs FAOSTAT API")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

from agent_routes import router as agent_router  # LLM agent: POST /chat
app.include_router(agent_router)

# matches a country by name, ISO2 or ISO3 (e.g. "Slovakia", "SK", "SVK")
COUNTRY = ("(LOWER(c.name) = LOWER(%(country)s) OR c.iso2 = UPPER(%(country)s)"
           " OR c.iso3 = UPPER(%(country)s))")


def run(sql, params=None, one=False):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        cur = conn.execute(sql, params or {})
        return cur.fetchone() if one else cur.fetchall()


def where(clauses):
    return ("WHERE " + " AND ".join(clauses)) if clauses else ""


@app.get("/health")
def health():
    run("SELECT 1")
    return {"status": "ok"}


@app.get("/countries")
def countries():
    return run("SELECT country_id, iso2, iso3, m49_code, fao_area_code, name "
               "FROM Country ORDER BY name")


@app.get("/regions")
def regions(country: Optional[str] = None, include_geometry: bool = False):
    geom = ", ST_AsGeoJSON(a.shape)::json AS geometry" if include_geometry else ""
    clauses = [COUNTRY] if country else []
    return run(f"""
        SELECT a.region_id, a.code, a.name, c.name AS country {geom}
        FROM AdminRegion a JOIN Country c ON c.country_id = a.country_id
        {where(clauses)} ORDER BY c.name, a.name""", {"country": country})


@app.get("/fields")
def fields(country: Optional[str] = None, region_id: Optional[int] = None,
           year: Optional[int] = None,
           min_conf: Optional[float] = Query(None, ge=0, le=100),
           max_conf: Optional[float] = Query(None, ge=0, le=100),
           include_geometry: bool = False,
           limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)):
    clauses = []
    if country:
        clauses.append(COUNTRY)
    if region_id is not None:
        clauses.append("f.region_id = %(region_id)s")
    if year is not None:
        clauses.append("f.prediction_year = %(year)s")
    if min_conf is not None:
        clauses.append("f.conf_score >= %(min_conf)s")
    if max_conf is not None:
        clauses.append("f.conf_score <= %(max_conf)s")
    params = dict(country=country, region_id=region_id, year=year,
                  min_conf=min_conf, max_conf=max_conf, limit=limit, offset=offset)
    base = """FROM FTWFieldPolygon f
              JOIN AdminRegion a ON a.region_id = f.region_id
              JOIN Country c ON c.country_id = a.country_id """ + where(clauses)
    geom = ", ST_AsGeoJSON(f.fshape)::json AS geometry" if include_geometry else ""
    total = run("SELECT COUNT(*) AS n " + base, params, one=True)["n"]
    rows = run(f"""
        SELECT f.field_id, f.region_id, a.name AS region, c.name AS country,
               f.conf_score, f.area AS area_ha, f.perimeter AS perimeter_m,
               f.prediction_year {geom}
        {base} ORDER BY f.field_id LIMIT %(limit)s OFFSET %(offset)s""", params)
    return {"total": total, "limit": limit, "offset": offset, "rows": rows}


@app.get("/faostat")
def faostat(country: Optional[str] = None, year: Optional[int] = None,
            year_from: Optional[int] = None, year_to: Optional[int] = None):
    clauses = []
    if country:
        clauses.append(COUNTRY)
    if year is not None:
        clauses.append("s.year = %(year)s")
    if year_from is not None:
        clauses.append("s.year >= %(year_from)s")
    if year_to is not None:
        clauses.append("s.year <= %(year_to)s")
    return run(f"""
        SELECT s.record_id, c.name AS country, s.item, s.element, s.year,
               s.area AS area_ha, s.flag
        FROM FAOStatRL s JOIN Country c ON c.country_id = s.country_id
        {where(clauses)} ORDER BY c.name, s.year""",
        dict(country=country, year=year, year_from=year_from, year_to=year_to))


@app.get("/disagreement")
def disagreement(country: Optional[str] = None, year: Optional[int] = None,
                 level: Literal["all", "country", "region"] = "all"):
    clauses = []
    if country:
        clauses.append(COUNTRY)
    if year is not None:
        clauses.append("d.year = %(year)s")
    if level == "country":
        clauses.append("d.region_id IS NULL")
    elif level == "region":
        clauses.append("d.region_id IS NOT NULL")
    return run(f"""
        SELECT d.result_id, c.name AS country, d.region_id, a.name AS region,
               d.year, d.predicted_area AS ftw_area_ha, d.crop_area AS fao_area_ha,
               d.diff_percent, d.avg_confidence
        FROM DisagreementResult d
        JOIN Country c ON c.country_id = d.country_id
        LEFT JOIN AdminRegion a ON a.region_id = d.region_id
        {where(clauses)} ORDER BY c.name, d.year, a.name NULLS FIRST""",
        dict(country=country, year=year))


class NewUser(BaseModel):
    name: str
    role: Literal["researcher", "student", "admin"]


@app.get("/users")
def users():
    return run('SELECT user_id, name, role FROM "User" ORDER BY user_id')


@app.post("/users", status_code=201)
def create_user(user: NewUser):
    return run('INSERT INTO "User" (name, role) VALUES (%(name)s, %(role)s) '
               "RETURNING user_id, name, role", user.model_dump(), one=True)


class NewLog(BaseModel):
    user_id: int
    question: str
    sql_query: Optional[str] = None
    tools_used: Optional[str] = None


@app.get("/querylog")
def querylog(user_id: Optional[int] = None, limit: int = Query(50, ge=1, le=500)):
    clauses = ["q.user_id = %(user_id)s"] if user_id is not None else []
    return run(f"""
        SELECT q.log_id, q.user_id, u.name AS user_name, q.question,
               q.sql_query, q.tools_used, q.timestamp
        FROM QueryLog q JOIN "User" u ON u.user_id = q.user_id
        {where(clauses)} ORDER BY q.timestamp DESC LIMIT %(limit)s""",
        dict(user_id=user_id, limit=limit))


@app.post("/querylog", status_code=201)
def create_log(log: NewLog):
    try:
        return run("""INSERT INTO QueryLog (user_id, question, sql_query, tools_used)
                      VALUES (%(user_id)s, %(question)s, %(sql_query)s, %(tools_used)s)
                      RETURNING log_id, user_id, question, sql_query, tools_used, timestamp""",
                   log.model_dump(), one=True)
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(400, f"user_id {log.user_id} does not exist")
