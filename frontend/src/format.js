// display-only SQL layout: a line break before each major clause; quoted text is left untouched
const BREAKS = /\s+((?:(?:LEFT|RIGHT|INNER|FULL|CROSS)\s+)?JOIN|FROM|WHERE|GROUP\s+BY|ORDER\s+BY|LIMIT)\b/gi;

export function formatSql(sql) {
  return sql
    .split(/('(?:[^']|'')*'|"(?:[^"]|"")*")/) // odd indexes are quoted strings and identifiers
    .map((part, i) => (i % 2 ? part : part.replace(/\s+/g, " ").replace(BREAKS, "\n$1")))
    .join("")
    .trim();
}
