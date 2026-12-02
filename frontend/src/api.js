import { useCallback, useEffect, useState } from "react";

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// fetch JSON from the backend; throws Error with the backend's message on failure
export async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(API_URL + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is it running?`);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export function qs(params) {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== "" && v !== null && v !== undefined) p.set(k, v);
  });
  const s = p.toString();
  return s ? `?${s}` : "";
}

// GET a path and track loading / error; pass null to skip. Returns { data, loading, error, reload }
export function useApi(path) {
  const [state, setState] = useState({ data: null, loading: !!path, error: null });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) {
      setState({ data: null, loading: false, error: null });
      return;
    }
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path)
      .then((data) => !cancelled && setState({ data, loading: false, error: null }))
      .catch((e) => !cancelled && setState({ data: null, loading: false, error: e.message }));
    return () => {
      cancelled = true;
    };
  }, [path, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

export const fmt = (n, digits = 2) =>
  typeof n === "number" ? n.toLocaleString(undefined, { maximumFractionDigits: digits }) : n;

export const label = (key) => key.replace(/_/g, " ");

// explicit column headers; anything not listed falls back to the raw column name
const COLUMN_LABELS = {
  area_ha: "Area (ha)", perimeter_m: "Perimeter (m)", conf_score: "Confidence",
  ftw_area_ha: "FTW area (ha)", predicted_area: "FTW area (ha)",
  fao_area_ha: "FAOSTAT area (ha)", crop_area: "FAOSTAT area (ha)",
  diff_percent: "Diff (%)", avg_confidence: "Avg confidence",
  year: "Year", prediction_year: "Year",
  country: "Country", region: "Region", item: "Item", element: "Element", flag: "Flag",
};
export const columnLabel = (key) => COLUMN_LABELS[key] || key;

// years and ids show as plain integers (no thousands separator)
export const isPlainInt = (key) => /(^|_)(year|id)$/.test(key);
export const isIdColumn = (key) => /(^|_)id$/.test(key);
