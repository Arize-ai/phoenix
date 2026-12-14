#!/usr/bin/env bash
# Run a command against a freshly migrated, throwaway Postgres.
# Exports DATABASE_URL, SAFEQL_DATABASE_URL and TBLS_DSN for the command.
# If DATABASE_URL is already set (as in CI, with a service container), it is migrated and used instead.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -z "${DATABASE_URL:-}" ]]; then
  dir="$(mktemp -d)"
  port="$(bun -e 'const s=require("net").createServer().listen(0,()=>{console.log(s.address().port);s.close()})')"
  initdb -D "$dir" -A trust -U postgres --encoding=UTF8 --no-locale >/dev/null
  pg_ctl -D "$dir" -l "$dir/server.log" -o "-p $port -k $dir -c listen_addresses=127.0.0.1" -w start >/dev/null
  trap 'pg_ctl -D "$dir" -m immediate stop >/dev/null; rm -rf "$dir"' EXIT
  export DATABASE_URL="postgres://postgres@127.0.0.1:$port/postgres?sslmode=disable"
fi

export SAFEQL_DATABASE_URL="$DATABASE_URL" TBLS_DSN="$DATABASE_URL"
bun x dbmate --migrations-dir db/migrations --no-dump-schema --wait up >/dev/null
"$@"
