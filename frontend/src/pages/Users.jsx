import { useState } from "react";
import { api } from "../api.js";
import { Async } from "../components/States.jsx";

const ROLES = ["researcher", "student", "admin"];

export default function Users({ user, setUser, usersApi }) {
  const { data, loading, error, reload } = usersApi;
  const [name, setName] = useState("");
  const [role, setRole] = useState("researcher");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);

  async function create(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    setFormError(null);
    try {
      const created = await api("/users", { method: "POST", body: JSON.stringify({ name: name.trim(), role }) });
      setUser(created);
      setName("");
      reload();
    } catch (err) {
      setFormError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="stack">
      <h1>Users</h1>
      <p className="muted lead">
        The selected user is used for chat and for filtering history. The selection resets when you
        refresh the page.
      </p>

      <section className="card">
        <h2>Choose a user</h2>
        <Async loading={loading} error={error} onRetry={reload} empty={data?.length === 0}
               emptyText="No users yet. Create one below.">
          <ul className="user-list">
            {data?.map((u) => {
              const active = user?.user_id === u.user_id;
              return (
                <li key={u.user_id}>
                  <button className={"user-row" + (active ? " active" : "")} onClick={() => setUser(u)}
                          aria-pressed={active}>
                    <span className="user-name">{u.name}</span>
                    <span className="tag">{u.role}</span>
                    <span className="muted">{active ? "Selected" : "Select"}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </Async>
      </section>

      <section className="card">
        <h2>Create a user</h2>
        <form className="row" onSubmit={create}>
          <label className="field grow">
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={50} placeholder="Your name" />
          </label>
          <label className="field">
            Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
          <button className="btn" type="submit" disabled={saving || !name.trim()}>
            {saving ? "Creating…" : "Create and select"}
          </button>
        </form>
        {formError && <p className="form-error" role="alert">{formError}</p>}
      </section>
    </div>
  );
}
