"""LLM agent loop: question -> LLM with tools -> run tools -> feed back -> answer."""
import json
import os

from tools import TOOL_SCHEMAS, TOOLS, visualize_result

MAX_ITERATIONS = 6
LLM_ROWS = 40  # rows shown to the LLM per tool result; the frontend gets all of them

SYSTEM_PROMPT = """You are a data analyst for a PostgreSQL database that compares satellite-derived \
field polygons (Fields of The World, FTW) with official FAOSTAT cropland statistics, for Slovakia, \
Croatia and Slovenia.

Rules:
- Only state facts that appear in the tool results of this turn. Do not add regions, countries, counts \
or numbers that are not in the returned rows. When you list items, list exactly the ones returned. \
Do not say confidence "correlates with" disagreement unless you also say it is based on only 3 countries. \
FAOSTAT has no regional figures, so say region-level disagreement cannot be computed.
- Use the tools; never invent numbers. Call get_database_schema if unsure of a table or column.
- For "FTW vs FAOSTAT" comparisons use compute_disagreement (once per country). Use execute_sql for \
everything else.
- Describe values in plain words, never raw column names: say "a difference of -39.04%", not \
"diff_percent = -39.04%". Confidence is a 0 to 100 score, not a percent: say "a confidence score of 46.93".
- Areas are hectares, perimeter is metres, conf_score is 0-100. FTW is loaded for 2024 only.
- FTWFieldPolygon has millions of rows: aggregate, filter or LIMIT. Never select geometry.
- Region-level rows have FTW area and confidence but no FAOSTAT figure.
- If a query errors, fix it and retry. If the data does not exist, say so.
- Call visualize_result when a chart would help (comparing countries or regions).
- Finish with a short plain-English answer that states the key numbers with units."""


class LLMError(RuntimeError):
    pass


class GeminiProvider:
    def __init__(self):
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise LLMError("GEMINI_API_KEY is not set. Export it before starting the backend.")
        from google import genai
        from google.genai import types
        self.types = types
        self.client = genai.Client(api_key=key)
        self.model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.contents = []

    def _config(self, with_tools):
        t = self.types
        decls = [t.FunctionDeclaration(name=s["name"], description=s["description"],
                                       parameters_json_schema=s["parameters"])
                 for s in TOOL_SCHEMAS]
        return t.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[t.Tool(function_declarations=decls)] if with_tools else None,
            automatic_function_calling=t.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.2)

    def start(self, question):
        t = self.types
        self.contents = [t.Content(role="user", parts=[t.Part(text=question)])]

    def step(self, with_tools=True):
        """One LLM turn. Returns (text, [(name, args), ...])."""
        try:
            resp = self.client.models.generate_content(
                model=self.model, contents=self.contents, config=self._config(with_tools))
        except Exception as e:
            raise LLMError(f"Gemini request failed: {e}") from e
        if not resp.candidates or not resp.candidates[0].content:
            raise LLMError("Gemini returned no content (possibly blocked).")
        self.contents.append(resp.candidates[0].content)
        calls = [(c.name, dict(c.args or {})) for c in (resp.function_calls or [])]
        return (resp.text or "").strip(), calls

    def add_results(self, results):
        t = self.types
        parts = [t.Part.from_function_response(name=n, response={"result": r}) for n, r in results]
        self.contents.append(t.Content(role="user", parts=parts))


class CreateAIProvider:
    def __init__(self):
        raise LLMError("LLM_PROVIDER=createai is not implemented yet: add the ASU CreateAI "
                       "client here (start/step/add_results, same as GeminiProvider).")


PROVIDERS = {"gemini": GeminiProvider, "createai": CreateAIProvider}


def make_provider():
    name = os.environ.get("LLM_PROVIDER", "gemini").lower()
    if name not in PROVIDERS:
        raise LLMError(f"Unknown LLM_PROVIDER '{name}'. Use one of: {', '.join(PROVIDERS)}.")
    return PROVIDERS[name]()


def shrink(result):
    """Trim a tool result before sending it back to the LLM."""
    if not isinstance(result, dict):
        return result
    out = dict(result)
    if isinstance(out.get("rows"), list) and len(out["rows"]) > LLM_ROWS:
        out["rows"] = out["rows"][:LLM_ROWS]
        out["rows_note"] = f"showing first {LLM_ROWS} of {result.get('row_count')} rows"
    if isinstance(out.get("data"), list):
        out = {"chart": "created", "kind": out.get("kind"), "title": out.get("title")}
    out.pop("sql", None)
    return out


def run_agent(question, provider=None):
    llm = provider or make_provider()
    llm.start(question)
    state = {"rows": [], "rows_from": None, "sql": None, "chart": None}
    calls_log = []

    def run_tool(name, args):
        fn = TOOLS.get(name)
        if not fn:
            return {"error": f"Unknown tool '{name}'."}
        try:
            if name == "visualize_result":
                chart = visualize_result({"rows": state["rows"]}, **{
                    k: v for k, v in args.items() if k in ("kind", "x", "y", "title")})
                if "error" not in chart:
                    state["chart"] = chart
                return chart
            result = fn(**args)
        except TypeError as e:
            return {"error": f"Bad arguments for {name}: {e}"}
        except Exception as e:
            return {"error": f"{name} failed: {e}"}
        if name == "execute_sql" and "error" not in result:
            state.update(rows=result["rows"], rows_from="sql", sql=result["sql"])
        elif name == "compute_disagreement" and "error" not in result:
            row = {"country": result["country"], "year": result["year"],
                   "ftw_area_ha": result["ftw_area_ha"], "fao_area_ha": result["fao_area_ha"],
                   "diff_percent": result["diff_percent"], "avg_confidence": result["avg_confidence"]}
            if state["rows_from"] != "disagreement":
                state["rows"] = []
            state["rows_from"] = "disagreement"  # sql stays as the last execute_sql query only
            state["rows"].append(row)
        return result

    answer = ""
    for _ in range(MAX_ITERATIONS):
        text, calls = llm.step()
        if not calls:
            answer = text
            break
        results = []
        for name, args in calls:
            result = run_tool(name, args)
            calls_log.append({"name": name, "args": args,
                              "error": result.get("error") if isinstance(result, dict) else None})
            results.append((name, shrink(result)))
        llm.add_results(results)
    else:
        # hit the iteration cap: ask for a final answer without tools
        text, _ = llm.step(with_tools=False)
        answer = text or "I ran out of steps before finishing. Try a more specific question."

    return {"answer": answer or "No answer was produced.", "tool_calls": calls_log,
            "rows": state["rows"], "chart": state["chart"], "sql": state["sql"]}
