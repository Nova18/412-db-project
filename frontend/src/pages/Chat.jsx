import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { api } from "../api.js";
import Chart from "../components/Chart.jsx";
import DataTable from "../components/DataTable.jsx";
import { ErrorBox, Loading } from "../components/States.jsx";

// the Phase 1 proposal examples (FTW is loaded for 2024 only, so question 1 uses 2024)
const EXAMPLES = [
  "Show me all FTW field polygons within Slovakia for 2024.",
  "How does the FTW-estimated cropland area for Slovenia compare to FAOSTAT's reported arable land?",
  "Is the disagreement between FTW and FAOSTAT larger in Slovenia than in Slovakia?",
  "For regions where the FTW model's confidence score is below 60, is the disagreement with FAOSTAT larger on average?",
  "Which of our three pilot countries has the largest gap between AI-estimated and government-reported cropland area?",
  "What is the average FTW confidence score in Croatia compared to Slovakia?",
];

export default function Chat({ user, noUsers, goToUsers }) {
  const [question, setQuestion] = useState("");
  const [state, setState] = useState({ status: "idle", result: null, error: null, asked: "" });

  async function ask(q) {
    const text = q.trim();
    if (!text || !user || state.status === "loading") return;
    setQuestion(text);
    setState({ status: "loading", result: null, error: null, asked: text });
    try {
      const result = await api("/chat", {
        method: "POST",
        body: JSON.stringify({ user_id: user.user_id, question: text }),
      });
      setState({ status: "done", result, error: null, asked: text });
    } catch (e) {
      setState({ status: "error", result: null, error: e.message, asked: text });
    }
  }

  const { status, result, error } = state;
  const answerRef = useRef(null);
  useEffect(() => {
    if (status === "done") answerRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [status]);
  return (
    <div className="stack">
      <h1>Ask the data</h1>
      <p className="muted lead">
        Ask in plain English about FTW field polygons (2024) and FAOSTAT cropland for Slovakia,
        Croatia and Slovenia.
      </p>

      {noUsers && (
        <div className="notice">
          There are no users yet.{" "}
          <button className="link" onClick={goToUsers}>Create a user</button>
        </div>
      )}

      <form className="ask" onSubmit={(e) => { e.preventDefault(); ask(question); }}>
        <textarea value={question} onChange={(e) => setQuestion(e.target.value)} rows={2}
                  placeholder={user ? "e.g. Which country has the largest gap between FTW and FAOSTAT?" : "Choose a user in the top bar to start"}
                  aria-label="Your question" maxLength={1000}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(question); } }} />
        <button className="btn" type="submit" aria-busy={status === "loading"}
                disabled={!user || !question.trim() || status === "loading"}>
          {status === "loading" ? <><span className="spinner spinner-light" aria-hidden="true" />Asking…</> : "Ask"}
        </button>
      </form>

      <div className="chips" aria-label="Example questions">
        {EXAMPLES.map((q) => (
          <button key={q} className="chip" disabled={!user || status === "loading"} onClick={() => ask(q)}>
            {q}
          </button>
        ))}
      </div>

      {status === "loading" && <Loading text="The agent is working on it. This can take a few seconds." />}
      {status === "error" && <ErrorBox message={error} onRetry={() => ask(state.asked)} />}
      {status === "done" && <div ref={answerRef} className="scroll-target"><Answer result={result} /></div>}
    </div>
  );
}

function Answer({ result }) {
  const { answer, tool_calls, rows, chart } = result;
  return (
    <div className="stack">
      <section className="card">
        <h2>Answer</h2>
        <div className="answer"><ReactMarkdown>{answer}</ReactMarkdown></div>
      </section>

      {chart && (
        <section className="card">
          <Chart spec={chart} />
          {chart.truncated && <p className="muted">Chart shows the first rows only.</p>}
        </section>
      )}

      <section className="card">
        <h2>Results {rows.length > 0 && <span className="muted count">{rows.length} rows</span>}</h2>
        {rows.length ? <DataTable rows={rows} /> : <p className="muted">The agent did not return a table for this question.</p>}
      </section>

      <details className="card tools">
        <summary>
          Tools called <span className="muted count">{tool_calls.length}</span>
        </summary>
        {tool_calls.length === 0 && <p className="muted">No tools were used.</p>}
        <ol>
          {tool_calls.map((c, i) => (
            <li key={i}>
              <span className="tool-name">{c.name}</span>
              {c.error && <span className="tag tag-error">failed: {c.error}</span>}
              {Object.keys(c.args).length > 0 && <pre>{JSON.stringify(c.args, null, 2)}</pre>}
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
