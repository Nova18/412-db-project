#!/usr/bin/env bash
# One-command setup: ./setup.sh
# Needs PostgreSQL 17+ with PostGIS. Download team_data.sql.gz (link in README) into db/ first.
set -euo pipefail
DB_NAME="${DB_NAME:-cse412_project}"
DUMP="${1:-db/team_data.sql.gz}"
BIN="${PG_BIN:+$PG_BIN/}"

if [ ! -f "$DUMP" ]; then
  echo "Dump not found at $DUMP. Download it from the link in README.md into db/."
  exit 1
fi

echo "Creating database $DB_NAME..."
"${BIN}createdb" "$DB_NAME"
echo "Loading dump (a few minutes)..."
gunzip -c "$DUMP" | "${BIN}psql" -q -v ON_ERROR_STOP=1 -d "$DB_NAME"
echo "Done. Row counts:"
"${BIN}psql" -d "$DB_NAME" -c "
SELECT 'country' AS tbl, COUNT(*) FROM country
UNION ALL SELECT 'adminregion', COUNT(*) FROM adminregion
UNION ALL SELECT 'faostatrl', COUNT(*) FROM faostatrl
UNION ALL SELECT 'ftwfieldpolygon', COUNT(*) FROM ftwfieldpolygon
UNION ALL SELECT 'disagreementresult', COUNT(*) FROM disagreementresult;"
