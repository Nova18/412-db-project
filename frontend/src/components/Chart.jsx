import {
  Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis,
} from "recharts";
import { columnLabel, fmt } from "../api.js";

// categorical slots 1-3 from the validated palette (blue, orange, aqua), in fixed order
const SERIES_COLORS = ["#2a78d6", "#eb6834", "#1baf7a"];
const AXIS = { fontSize: 12, fill: "#52514e" };

const UNITS = { diff_percent: "%" }; // appended to axis ticks and tooltip values
const MANY = 8; // with this many categories, tilt the x labels so they don't collide
const seriesLabel = (s) => (columnLabel(s.key) !== s.key ? columnLabel(s.key) : s.label);

const compact = (n) =>
  typeof n === "number" ? n.toLocaleString(undefined, { notation: "compact", maximumFractionDigits: 1 }) : n;

// renders the spec from visualize_result: { kind, title, x:{key,label}, series:[{key,label}], data }
// optional spec.groupKey + spec.groups: colour each bar by its group (e.g. country). Groups keep a fixed
// colour by their position in spec.groups, so filtering never repaints the others.
export default function Chart({ spec, height = 320 }) {
  const { kind, title, x, groupKey, groups } = spec;
  let { series, data } = spec;
  let colors = SERIES_COLORS;
  if (groupKey && groups) {
    const present = groups.filter((g) => spec.data.some((r) => r[groupKey] === g));
    colors = present.map((g) => SERIES_COLORS[groups.indexOf(g) % SERIES_COLORS.length]);
    series = present.map((g) => ({ key: `__${g}`, label: g, group: g }));
    data = spec.data.map((r) => Object.fromEntries([...Object.entries(r),
      ...present.map((g) => [`__${g}`, r[groupKey] === g ? r[spec.series[0].key] : null])]));
  }
  const unitOf = (key) => UNITS[key] || "";
  const unit = series.length && series.every((s) => unitOf(s.key) === unitOf(series[0].key)) ? unitOf(series[0].key) : "";
  const multi = series.length > 1;
  const crowded = kind === "bar" && data.length > MANY;
  const common = { margin: { top: 8, right: 24, bottom: crowded ? 24 : 8, left: crowded ? 32 : 8 } };
  const axes = (
    <>
      <CartesianGrid stroke="#e8e7e3" vertical={false} />
      <YAxis tick={AXIS} tickFormatter={(v) => compact(v) + unit} axisLine={false} tickLine={false} width={56 + unit.length * 8} />
      <Tooltip formatter={(v, _name, item) => fmt(v) + unitOf(item?.dataKey)} cursor={{ fill: "rgba(0,0,0,0.04)" }} />
      {multi && <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />}
    </>
  );

  return (
    <figure className="chart">
      <figcaption>{title}</figcaption>
      <ResponsiveContainer width="100%" height={crowded ? height + 100 : height}>
        {kind === "scatter" ? (
          <ScatterChart {...common}>
            {axes}
            <XAxis dataKey={x.key} name={x.label} type="number" tick={AXIS} tickFormatter={compact}
                   domain={["auto", "auto"]} label={{ value: x.label, position: "insideBottom", offset: -4, fontSize: 12, fill: "#52514e" }}
                   height={44} />
            {series.map((s, i) => (
              <Scatter key={s.key} name={seriesLabel(s)} data={data} dataKey={s.key}
                       fill={colors[i]} stroke="#fcfcfb" strokeWidth={2} />
            ))}
          </ScatterChart>
        ) : (
          <BarChart {...common} data={data} barGap={2}>
            {axes}
            <XAxis dataKey={x.key} interval={0} axisLine={{ stroke: "#c9c8c2" }} tickLine={false}
                   tick={crowded ? { ...AXIS, angle: -55, textAnchor: "end" } : AXIS} height={crowded ? 130 : 30} />
            {series.map((s, i) => (
              <Bar key={s.key} name={s.group || seriesLabel(s)} dataKey={s.key} fill={colors[i]}
                   stackId={s.group ? "group" : undefined} radius={[4, 4, 0, 0]} maxBarSize={48} />
            ))}
          </BarChart>
        )}
      </ResponsiveContainer>
    </figure>
  );
}
