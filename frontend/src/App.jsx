import { useEffect, useState } from "react";
import { useApi } from "./api.js";
import Chat from "./pages/Chat.jsx";
import Users from "./pages/Users.jsx";
import History from "./pages/History.jsx";
import Browse from "./pages/Browse.jsx";

const PAGES = ["Chat", "Users", "History", "Browse"];

export default function App() {
  const [page, setPage] = useState("Chat");
  // selected user lives in React state only (lost on refresh)
  const [user, setUser] = useState(null);
  const usersApi = useApi("/users");
  const users = usersApi.data || [];

  // a single user is selected automatically
  useEffect(() => {
    if (!user && users.length === 1) setUser(users[0]);
  }, [user, users]);

  return (
    <>
      <header className="nav">
        <div className="nav-inner">
          <span className="brand">FTW vs FAOSTAT</span>
          <nav aria-label="Main">
            {PAGES.map((p) => (
              <button key={p} className={"nav-link" + (p === page ? " active" : "")}
                      aria-current={p === page ? "page" : undefined} onClick={() => setPage(p)}>
                {p}
              </button>
            ))}
          </nav>
          <select className="user-select" aria-label="Current user" disabled={users.length === 0}
                  value={user?.user_id ?? ""}
                  onChange={(e) => setUser(users.find((u) => u.user_id === Number(e.target.value)) || null)}>
            <option value="">{users.length ? "Select a user…" : "No users yet"}</option>
            {users.map((u) => <option key={u.user_id} value={u.user_id}>{u.name} · {u.role}</option>)}
          </select>
        </div>
      </header>
      <main className="page">
        {page === "Chat" && <Chat user={user} noUsers={!usersApi.loading && !usersApi.error && users.length === 0}
                                  goToUsers={() => setPage("Users")} />}
        {page === "Users" && <Users user={user} setUser={setUser} usersApi={usersApi} />}
        {page === "History" && <History user={user} goToUsers={() => setPage("Users")} />}
        {page === "Browse" && <Browse />}
      </main>
    </>
  );
}
