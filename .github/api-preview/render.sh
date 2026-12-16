#!/usr/bin/env bash
# Compares every projection in DEFINITIONS between two revisions of REPOSITORY and writes, into
# OUTPUT, an image and an interactive page for each projection that changed, plus manifest.json.
#
# The revisions are untrusted: their files are read as data and never executed. Only the inputs
# each definition names are copied from them, with symbolic links written as plain files, and the
# definitions themselves always come from DEFINITIONS.
set -euo pipefail

: "${REPOSITORY:?}" "${BASE:?}" "${HEAD_SHA:?}" "${PROJECTIONS:?}" "${DEFINITIONS:?}" "${OUTPUT:?}"

workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT

list_input_paths() {
  local definition
  for definition in "$DEFINITIONS"/*/projection.json; do
    jq -r '
      if .extractor == "openapi-spec" then .inputs.document
      elif .extractor == "python-public-api" then (.inputs.root // ".") as $root | "\($root)/pyproject.toml", "\($root)/src"
      else error("\(.id): add the inputs of the \(.extractor) extractor to render.sh")
      end
    ' "$definition" || return
  done | sort -u
}

# Each list is captured before it is read, so that a failure to produce it stops the script.
input_list=$(list_input_paths)
input_paths=()
while IFS= read -r input_path; do input_paths+=("$input_path"); done <<< "$input_list"

source_repository="$workspace/source"
git init -q "$source_repository"
git -C "$source_repository" remote add origin "https://github.com/$REPOSITORY.git"
git -C "$source_repository" fetch -q --no-tags --depth=1 --filter=blob:none origin "$BASE" "$HEAD_SHA"

for revision in "$BASE" "$HEAD_SHA"; do
  mkdir -p "$workspace/data/$revision"
  present_list=$(git -C "$source_repository" ls-tree --name-only "$revision" -- "${input_paths[@]}")
  present_paths=()
  if [[ -n "$present_list" ]]; then
    while IFS= read -r present_path; do present_paths+=("$present_path"); done <<< "$present_list"
  fi
  if ((${#present_paths[@]})); then
    git -C "$source_repository" -c core.symlinks=false --work-tree="$workspace/data/$revision" \
      checkout -q "$revision" -- "${present_paths[@]}"
  fi
done

mkdir -p "$OUTPUT"
if diff -rq "$workspace/data/$BASE" "$workspace/data/$HEAD_SHA" > /dev/null; then
  exit 0
fi

comparison_repository="$workspace/comparison"
git init -q "$comparison_repository"
for revision in "$BASE" "$HEAD_SHA"; do
  find "$comparison_repository" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
  mkdir -p "$comparison_repository/.github"
  cp -R "$DEFINITIONS" "$comparison_repository/.github/projections"
  cp -R "$workspace/data/$revision/." "$comparison_repository/"
  git -C "$comparison_repository" add -A
  git -C "$comparison_repository" -c user.name=projections -c user.email=actions@github.com \
    commit -q --allow-empty -m "Inputs at $revision"
done

(cd "$comparison_repository" && "$PROJECTIONS" compare --all HEAD^..HEAD --output "$workspace/batch.json" > /dev/null)

changed_list=$(jq -r '.results[] | select(.status == "changed") | .id' "$workspace/batch.json")
changed_ids=()
if [[ -n "$changed_list" ]]; then
  while IFS= read -r changed_id; do changed_ids+=("$changed_id"); done <<< "$changed_list"
fi
manifest="[]"
for projection_id in "${changed_ids[@]+"${changed_ids[@]}"}"; do
  if [[ ! "$projection_id" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
    echo "Unexpected projection ID: $projection_id" >&2
    exit 1
  fi
  jq --arg id "$projection_id" '.results[] | select(.id == $id) | .comparison' "$workspace/batch.json" \
    > "$workspace/$projection_id.json"
  "$PROJECTIONS" show --from "$workspace/$projection_id.json" \
    --png "$OUTPUT/$projection_id.png" --html "$OUTPUT/$projection_id.html" > /dev/null
  title=$(jq -r --arg id "$projection_id" 'select(.id == $id) | .title' "$DEFINITIONS"/*/projection.json)
  manifest=$(jq --arg id "$projection_id" --arg title "$title" '. + [{id: $id, title: $title}]' <<< "$manifest")
done

if ((${#changed_ids[@]})); then
  printf '%s\n' "$manifest" > "$OUTPUT/manifest.json"
  if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    echo "changed=true" >> "$GITHUB_OUTPUT"
  fi
fi
