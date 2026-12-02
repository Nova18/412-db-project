import { useState } from "react";
import { fmt, qs, useApi } from "../api.js";
import { formatSql } from "../format.js";
import { Async } from "../components/States.jsx";

export default function History({ user, goToUsers }) {
  const path = user ? "/querylog" + qs({ user_id: user.user_id, limit: 100 }) : null;
  const { data, loading, error, reload } = useApi(path);
  const [open, setOpen] = useState(new Set());
  const toggle = (id) => setOpen((s) => {
    const next = new Set(s);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });

  if (!user) {
    return (
      <div className="stack">
        <h1>History</h1>
        <div className="notice">
          History is shown per user. <button className="link" onClick={goToUsers}>Select a user</button>
        </div>
      </div>
    );
  }

  return (
    <div className="stack">
      <h1>History</h1>
      <p className="muted lead">Questions asked by {user.name}, newest first.</p>
      <Async loading={loading} error={error} onRetry={reload} empty={data?.length === 0}
             emptyText="No questions yet. Ask something on the Chat page.">
        <ul className="history">
          {data?.map((q) => {
            const isOpen = open.has(q.log_id);
            return (
              <li key={q.log_id} className="card history-item">
                <time className="muted small" dateTime={q.timestamp}>{new Date(q.timestamp).toLocaleString()}</time>
                <p className="history-question">{q.question}</p>
                <div className="tag-row">
                  {q.tools_used
                    ? q.tools_used.split(",").map((t, i) => <span key={i} className="tag">{t}</span>)
                    : <span className="muted small">No tools used</span>}
                </div>
                {q.sql_query && (
                  <div>
                    <button className="link small" aria-expanded={isOpen} onClick={() => toggle(q.log_id)}>
                      {isOpen ? "Hide SQL" : "View SQL"}
                    </button>
                    {isOpen && <pre className="sql">{formatSql(q.sql_query)}</pre>}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        {data?.length > 0 && <p className="muted table-note">{fmt(data.length)} shown</p>}
      </Async>
    </div>
  );
}
