"""POST /chat: run the LLM agent for a user and log the question."""
import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agent import LLMError, run_agent
from tools import DATABASE_URL

router = APIRouter()


class ChatRequest(BaseModel):
    user_id: int
    question: str = Field(min_length=1, max_length=1000)


def log_fields(out):
    """(sql_query, tools_used) for QueryLog: last execute_sql query only, every tool name."""
    return out["sql"], ",".join(c["name"] for c in out["tool_calls"]) or None


@router.post("/chat")
def chat(req: ChatRequest):
    with psycopg.connect(DATABASE_URL) as conn:
        if not conn.execute('SELECT 1 FROM "User" WHERE user_id = %s', (req.user_id,)).fetchone():
            raise HTTPException(404, f"user_id {req.user_id} does not exist")
    try:
        out = run_agent(req.question)
    except LLMError as e:
        raise HTTPException(503, str(e))

    sql_query, tools_used = log_fields(out)
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("""INSERT INTO QueryLog (user_id, question, sql_query, tools_used)
                        VALUES (%s, %s, %s, %s)""",
                     (req.user_id, req.question, sql_query, tools_used))
    return {"answer": out["answer"], "tool_calls": out["tool_calls"],
            "rows": out["rows"], "chart": out["chart"]}
