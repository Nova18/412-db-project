import { columnLabel, fmt, isIdColumn, isPlainInt } from "../api.js";

const cell = (key, v) => {
  if (v === null || v === undefined) return <span className="muted">n/a</span>;
  if (typeof v === "number") return isPlainInt(key) ? String(v) : fmt(v);
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
};

export default function DataTable({ rows, columns, maxRows = 200 }) {
  const all = columns || Object.keys(rows[0] || {}).filter((c) => c !== "geometry");
  // id columns go last
  const cols = [...all.filter((c) => !isIdColumn(c)), ...all.filter(isIdColumn)];
  const shown = rows.slice(0, maxRows);
  const isNum = (c) => rows.some((r) => typeof r[c] === "number");
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c} className={isNum(c) ? "num" : ""}>{columnLabel(c)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className={isNum(c) ? "num" : ""}>{cell(c, r[c])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > maxRows && (
        <p className="muted table-note">
          Showing {maxRows} of {rows.length} rows.
        </p>
      )}
    </div>
  );
}
