"""Unit tests for the execute_sql validator and chart builder. No database needed."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tools import SQLRejected, validate_select, visualize_result  # noqa: E402

ALLOWED = [
    "SELECT * FROM Country",
    "select name from country where iso2 = 'SK'",
    "SELECT 1;",
    "  SELECT 1  ;  ",
    "WITH t AS (SELECT 1 AS x) SELECT * FROM t",
    "SELECT c.name, AVG(f.conf_score) FROM FTWFieldPolygon f JOIN AdminRegion a ON a.region_id = f.region_id "
    "JOIN Country c ON c.country_id = a.country_id WHERE f.prediction_year = 2024 GROUP BY c.name",
    "SELECT 'Update; Delete' AS note",                  # keywords inside a string literal
    'SELECT user_id, name FROM "User"',                   # quoted identifier
    'SELECT "set" FROM x',                                # quoted identifier named like a keyword
    "SELECT * FROM QueryLog WHERE question LIKE '%drop table%'",
    "SELECT created_at, updated_at FROM x",               # words containing keywords
    "SELECT * FROM Country LIMIT 5",
    "SELECT ST_AsGeoJSON(shape) FROM AdminRegion LIMIT 1",
]

BLOCKED = [
    "",
    "   ",
    "INSERT INTO Country VALUES (1)",
    "UPDATE Country SET name = 'x'",
    "DELETE FROM Country",
    "DROP TABLE Country",
    "TRUNCATE Country",
    "ALTER TABLE Country ADD COLUMN x int",
    "CREATE TABLE t (x int)",
    "GRANT ALL ON Country TO public",
    "COPY Country TO '/tmp/x'",
    "SELECT 1; DROP TABLE Country",
    "SELECT 1; SELECT 2",
    "SELECT 1;; DELETE FROM Country",
    "WITH d AS (DELETE FROM Country RETURNING *) SELECT * FROM d",
    "WITH d AS (INSERT INTO Country VALUES (1) RETURNING *) SELECT * FROM d",
    "SELECT * INTO newtable FROM Country",
    "SELECT pg_sleep(100)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT 1 -- hide",
    "SELECT 1 /* hide */",
    "SET statement_timeout = 0",
    "EXPLAIN ANALYZE DELETE FROM Country",
    "CALL some_proc()",
    "DO $$ BEGIN DELETE FROM Country; END $$",
    "SELECT $$x$$",
    "VACUUM",
    "BEGIN; SELECT 1",
    "COMMIT",
    "SHOW ALL",
    "SELECT lo_import('/etc/passwd')",
    "'; DROP TABLE Country; --",
    None,
]


class ValidatorTests(unittest.TestCase):
    def test_allowed(self):
        for q in ALLOWED:
            with self.subTest(q=q):
                self.assertTrue(validate_select(q))

    def test_blocked(self):
        for q in BLOCKED:
            with self.subTest(q=q):
                with self.assertRaises(SQLRejected):
                    validate_select(q)

    def test_trailing_semicolon_removed(self):
        self.assertEqual(validate_select("SELECT 1;"), "SELECT 1")


class ChartTests(unittest.TestCase):
    rows = [{"country": "Slovakia", "ftw_area_ha": 1.5e6, "avg_confidence": 80.0},
            {"country": "Croatia", "ftw_area_ha": 9e5, "avg_confidence": 70.0}]

    def test_bar_defaults(self):
        c = visualize_result({"rows": self.rows}, "bar")
        self.assertEqual(c["x"]["key"], "country")
        self.assertEqual(c["series"][0]["key"], "ftw_area_ha")
        self.assertEqual(len(c["data"]), 2)

    def test_scatter(self):
        c = visualize_result({"rows": self.rows}, "scatter", x="avg_confidence", y=["ftw_area_ha"])
        self.assertEqual(c["kind"], "scatter")

    def test_errors(self):
        self.assertIn("error", visualize_result({"rows": []}, "bar"))
        self.assertIn("error", visualize_result({"rows": self.rows}, "pie"))
        self.assertIn("error", visualize_result({"rows": self.rows}, "bar", y=["nope"]))
        self.assertIn("error", visualize_result({"rows": self.rows}, "bar", y=["country"]))
        self.assertIn("error", visualize_result({"rows": self.rows}, "scatter", x="country", y=["ftw_area_ha"]))


if __name__ == "__main__":
    unittest.main()
