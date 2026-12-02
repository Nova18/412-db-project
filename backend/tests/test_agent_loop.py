"""Agent loop test with a scripted fake LLM and stubbed tools. No database or API key needed."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import agent  # noqa: E402
from agent_routes import log_fields  # noqa: E402


class FakeLLM:
    def __init__(self, script):
        self.script, self.i, self.fed = script, 0, []

    def start(self, question):
        pass

    def step(self, with_tools=True):
        out = self.script[min(self.i, len(self.script) - 1)] if with_tools else ("forced answer", [])
        self.i += 1
        return out

    def add_results(self, results):
        self.fed.append(results)


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        self.orig = dict(agent.TOOLS)
        agent.TOOLS["execute_sql"] = lambda query: {
            "rows": [{"country": "Slovakia", "n": 3}, {"country": "Croatia", "n": 5}],
            "row_count": 2, "truncated": False, "sql": query}
        agent.TOOLS["compute_disagreement"] = lambda country, year=None: {
            "country": country, "year": 2024, "ftw_area_ha": 10.0, "fao_area_ha": 8.0,
            "diff_percent": 25.0, "avg_confidence": 70.0, "regions": [], "sql": "SELECT 1"}

    def tearDown(self):
        agent.TOOLS.update(self.orig)

    def test_sql_then_chart_then_answer(self):
        llm = FakeLLM([
            ("", [("execute_sql", {"query": "SELECT 1"})]),
            ("", [("visualize_result", {"kind": "bar"})]),
            ("Croatia has more.", []),
        ])
        out = agent.run_agent("q", provider=llm)
        self.assertEqual(out["answer"], "Croatia has more.")
        self.assertEqual([c["name"] for c in out["tool_calls"]], ["execute_sql", "visualize_result"])
        self.assertEqual(out["sql"], "SELECT 1")
        self.assertEqual(len(out["rows"]), 2)
        self.assertEqual(out["chart"]["kind"], "bar")

    def test_disagreement_rows_accumulate(self):
        llm = FakeLLM([("", [("compute_disagreement", {"country": "SK"}),
                             ("compute_disagreement", {"country": "HR"})]), ("done", [])])
        out = agent.run_agent("q", provider=llm)
        self.assertEqual([r["country"] for r in out["rows"]], ["SK", "HR"])
        self.assertIsNone(out["sql"])  # compute_disagreement's internal SQL is not logged

    def test_logged_sql_is_last_execute_sql_only(self):
        llm = FakeLLM([("", [("get_database_schema", {}), ("execute_sql", {"query": "SELECT 1"})]),
                       ("", [("compute_disagreement", {"country": "SK"}),
                             ("execute_sql", {"query": "SELECT 2"})]),
                       ("", [("compute_disagreement", {"country": "HR"})]),
                       ("done", [])])
        agent.TOOLS["get_database_schema"] = lambda: {"tables": {}}
        out = agent.run_agent("q", provider=llm)
        self.assertEqual(out["sql"], "SELECT 2")
        sql, tools = log_fields(out)
        self.assertEqual(sql, "SELECT 2")
        self.assertEqual(tools, "get_database_schema,execute_sql,compute_disagreement,"
                                "execute_sql,compute_disagreement")

    def test_no_execute_sql_logs_null_sql_but_lists_tools(self):
        llm = FakeLLM([("", [("get_database_schema", {}), ("compute_disagreement", {"country": "SK"})]),
                       ("done", [])])
        agent.TOOLS["get_database_schema"] = lambda: {"tables": {}}
        sql, tools = log_fields(agent.run_agent("q", provider=llm))
        self.assertIsNone(sql)
        self.assertEqual(tools, "get_database_schema,compute_disagreement")

    def test_rejected_sql_is_not_logged(self):
        agent.TOOLS["execute_sql"] = lambda query: {"error": "Rejected: only SELECT or WITH queries are allowed"}
        llm = FakeLLM([("", [("execute_sql", {"query": "DELETE FROM x"})]), ("no", [])])
        sql, tools = log_fields(agent.run_agent("q", provider=llm))
        self.assertIsNone(sql)
        self.assertEqual(tools, "execute_sql")

    def test_no_tools_logs_nulls(self):
        self.assertEqual(log_fields(agent.run_agent("q", provider=FakeLLM([("hi", [])]))), (None, None))

    def test_iteration_cap(self):
        llm = FakeLLM([("", [("execute_sql", {"query": "SELECT 1"})])])  # never stops
        out = agent.run_agent("q", provider=llm)
        self.assertEqual(len(out["tool_calls"]), agent.MAX_ITERATIONS)
        self.assertEqual(out["answer"], "forced answer")

    def test_tool_errors_do_not_crash(self):
        agent.TOOLS["execute_sql"] = lambda query: (_ for _ in ()).throw(RuntimeError("boom"))
        llm = FakeLLM([("", [("execute_sql", {"query": "x"}), ("nope", {})]), ("ok", [])])
        out = agent.run_agent("q", provider=llm)
        self.assertIn("boom", out["tool_calls"][0]["error"])
        self.assertIn("Unknown tool", out["tool_calls"][1]["error"])


if __name__ == "__main__":
    unittest.main()
