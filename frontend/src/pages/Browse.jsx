import { useState } from "react";
import { qs, useApi } from "../api.js";
import Chart from "../components/Chart.jsx";
import DataTable from "../components/DataTable.jsx";
import { Async } from "../components/States.jsx";

const TABS = ["Fields", "Regions", "FAOSTAT", "Disagreement"];
const PAGE_SIZE = 25;

export default function Browse() {
  const [tab, setTab] = useState("Fields");
  const countries = useApi("/countries");
  const names = countries.data?.map((c) => c.name) || [];

  return (
    <div className="stack">
      <h1>Browse data</h1>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t} role="tab" aria-selected={t === tab} className={"tab" + (t === tab ? " active" : "")}
                  onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "Fields" && <Fields names={names} />}
      {tab === "Regions" && <Regions names={names} />}
      {tab === "FAOSTAT" && <Faostat names={names} />}
      {tab === "Disagreement" && <Disagreement names={names} />}
    </div>
  );
}

function CountrySelect({ names, value, onChange }) {
  return (
    <label className="field">
      Country
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All countries</option>
        {names.map((n) => <option key={n}>{n}</option>)}
      </select>
    </label>
  );
}

function Fields({ names }) {
  const empty = { country: "", year: "", min_conf: "", max_conf: "" };
  const [draft, setDraft] = useState(empty);
  const [filters, setFilters] = useState(empty);
  const [page, setPage] = useState(0);
  const set = (k) => (e) => setDraft({ ...draft, [k]: e.target.value });

  const { data, loading, error, reload } = useApi(
    "/fields" + qs({ ...filters, limit: PAGE_SIZE, offset: page * PAGE_SIZE }));
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <section className="card stack">
      <form className="row filters" onSubmit={(e) => { e.preventDefault(); setPage(0); setFilters(draft); }}>
        <CountrySelect names={names} value={draft.country} onChange={(v) => setDraft({ ...draft, country: v })} />
        <label className="field narrow">Year
          <input type="number" value={draft.year} onChange={set("year")} placeholder="e.g. 2024" />
        </label>
        <label className="field narrow">Min confidence
          <input type="number" min="0" max="100" value={draft.min_conf} onChange={set("min_conf")} placeholder="0 to 100" />
        </label>
        <label className="field narrow">Max confidence
          <input type="number" min="0" max="100" value={draft.max_conf} onChange={set("max_conf")} placeholder="0 to 100" />
        </label>
        <button className="btn" type="submit">Apply</button>
        <button className="btn btn-quiet" type="button"
                onClick={() => { setDraft(empty); setFilters(empty); setPage(0); }}>Reset</button>
      </form>
      <Async loading={loading} error={error} onRetry={reload} empty={data?.rows.length === 0}
             emptyText="No fields match these filters.">
        {data && (
          <>
            <DataTable rows={data.rows} />
            <div className="pager">
              <span className="muted">{data.total.toLocaleString()} fields · page {page + 1} of {pages.toLocaleString()}</span>
              <span className="row">
                <button className="btn btn-quiet" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
                <button className="btn btn-quiet" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next</button>
              </span>
            </div>
          </>
        )}
      </Async>
    </section>
  );
}

function Regions({ names }) {
  const [country, setCountry] = useState("");
  const { data, loading, error, reload } = useApi("/regions" + qs({ country }));
  return (
    <section className="card stack">
      <div className="row filters"><CountrySelect names={names} value={country} onChange={setCountry} /></div>
      <Async loading={loading} error={error} onRetry={reload} empty={data?.length === 0} emptyText="No regions found.">
        {data && <DataTable rows={data} />}
      </Async>
    </section>
  );
}

function Faostat({ names }) {
  const [country, setCountry] = useState("");
  const [year, setYear] = useState("");
  const { data, loading, error, reload } = useApi("/faostat" + qs({ country, year }));
  return (
    <section className="card stack">
      <div className="row filters">
        <CountrySelect names={names} value={country} onChange={setCountry} />
        <label className="field narrow">Year
          <input type="number" value={year} onChange={(e) => setYear(e.target.value)} placeholder="e.g. 2024" />
        </label>
      </div>
      <Async loading={loading} error={error} onRetry={reload} empty={data?.length === 0} emptyText="No FAOSTAT records match.">
        {data && <DataTable rows={data} />}
      </Async>
    </section>
  );
}

function Disagreement({ names }) {
  const [level, setLevel] = useState("country");
  const [country, setCountry] = useState("");
  const [year, setYear] = useState("");
  const { data, loading, error, reload } = useApi("/disagreement" + qs({ country, year, level }));

  // country level: FTW vs FAOSTAT side by side (same unit).
  // region level: average confidence by region, lowest first (FAOSTAT has no regional figures).
  let spec = null;
  if (data?.length) {
    spec = level === "country"
      ? { kind: "bar", title: "FTW vs FAOSTAT cropland area (ha)", x: { key: "label", label: "country" },
          series: [{ key: "ftw_area_ha", label: "FTW" }, { key: "fao_area_ha", label: "FAOSTAT" }],
          data: data.map((r) => ({ ...r, label: `${r.country} ${r.year}` })) }
      : { kind: "bar", title: "Average FTW confidence by region", x: { key: "region", label: "region" },
          series: [{ key: "avg_confidence", label: "Avg confidence" }],
          groupKey: "country", groups: names,
          data: data.filter((r) => typeof r.avg_confidence === "number")
                    .sort((a, b) => a.avg_confidence - b.avg_confidence) };
  }

  return (
    <section className="card stack">
      <div className="row filters">
        <div className="toggle" role="group" aria-label="Level">
          {["country", "region"].map((l) => (
            <button key={l} className={level === l ? "active" : ""} aria-pressed={level === l}
                    onClick={() => setLevel(l)}>{l === "country" ? "Country level" : "Region level"}</button>
          ))}
        </div>
        <CountrySelect names={names} value={country} onChange={setCountry} />
        <label className="field narrow">Year
          <input type="number" value={year} onChange={(e) => setYear(e.target.value)} placeholder="e.g. 2024" />
        </label>
      </div>
      <Async loading={loading} error={error} onRetry={reload} empty={data?.length === 0}
             emptyText={level === "region"
               ? "No region-level results yet. Only country-level comparisons have been computed."
               : "No country-level results match."}>
        {data && (
          <>
            {spec.data.length > 0 && <Chart spec={spec} />}
            {level === "region" && (
              <p className="muted">FAOSTAT has no regional figures, so only FTW area and confidence are shown.</p>
            )}
            <DataTable rows={data} columns={["country", "region", "year", "ftw_area_ha", "fao_area_ha", "diff_percent", "avg_confidence"].filter((c) => level === "region" || c !== "region")} />
          </>
        )}
      </Async>
    </section>
  );
}
