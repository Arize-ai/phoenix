#!/usr/bin/env bash
# Print the Foreman schema as a Projections extraction: migrate a throwaway Postgres with the
# examined revision's migrations, read it with tbls, and convert the result with extract.jq.
set -euo pipefail
projection_dir="$(cd "$(dirname "$0")" && pwd)"
request="$(cat)"
root="$(jq -r '.repository.root' <<<"$request")"
checkout="$(jq -r '.repository.checkout' <<<"$request")"
export PATH="$checkout/factory/foreman/node_modules/.bin:$PATH"
"$root/factory/foreman/scripts/with-temp-db.sh" sh -c 'tbls out --dsn "$DATABASE_URL" -t json' \
  | jq -f "$projection_dir/extract.jq"
