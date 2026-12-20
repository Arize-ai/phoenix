#!/usr/bin/env bash
# Compares every projection that CHECKOUT defines between two revisions of REPOSITORY and writes,
# into OUTPUT, an image and an interactive page for each projection that changed, plus
# manifest.json.
#
# CHECKOUT is a trusted checkout, with any toolchain its projections need already installed. The
# revisions are untrusted: their files are read as data and never executed. Only the inputs each
# definition names are copied from them into CHECKOUT, with symbolic links written as plain files,
# and the definitions and toolchains always come from CHECKOUT itself.
set -euo pipefail

: "${REPOSITORY:?}" "${BASE:?}" "${HEAD_SHA:?}" "${PROJECTIONS:?}" "${CHECKOUT:?}" "${OUTPUT:?}"
DEFINITIONS="$CHECKOUT/.github/projections"

workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT

list_input_paths() {
  local definition
  for definition in "$DEFINITIONS"/*/projection.json; do
    jq -r '
      if .extractor == "openapi-spec" then .inputs.document
      elif .extractor == "python-public-api" then (.inputs.root // ".") as $root | "\($root)/pyproject.toml", "\($root)/src"
      elif .extractor == "typescript-public-api" then (.inputs.tsconfig | sub("/[^/]+$"; "")) as $package | .inputs.tsconfig, "\($package)/package.json", "\($package)/src"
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

# Extracting a revision in place lets its sources resolve against the toolchain in CHECKOUT.
for revision in "$BASE" "$HEAD_SHA"; do
  for input_path in "${input_paths[@]}"; do
    rm -rf "${CHECKOUT:?}/$input_path"
  done
  cp -R "$workspace/data/$revision/." "$CHECKOUT/"
  (cd "$CHECKOUT" && "$PROJECTIONS" show --all --output "$workspace/$revision.json" > /dev/null)
done

projection_list=$(jq -r '.results[].id' "$workspace/$HEAD_SHA.json")
projection_ids=()
while IFS= read -r projection_id; do projection_ids+=("$projection_id"); done <<< "$projection_list"
manifest="[]"
for projection_id in "${projection_ids[@]}"; do
  if [[ ! "$projection_id" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
    echo "Unexpected projection ID: $projection_id" >&2
    exit 1
  fi
  for revision in "$BASE" "$HEAD_SHA"; do
    jq --arg id "$projection_id" '.results[] | select(.id == $id and .status == "extracted") | .extraction' \
      "$workspace/$revision.json" > "$workspace/$projection_id-$revision.json"
  done
  if [[ ! -s "$workspace/$projection_id-$BASE.json" || ! -s "$workspace/$projection_id-$HEAD_SHA.json" ]]; then
    echo "::warning::The $projection_id projection could not be extracted from both revisions."
    continue
  fi
  if [[ $(jq -r .digest "$workspace/$projection_id-$BASE.json") == $(jq -r .digest "$workspace/$projection_id-$HEAD_SHA.json") ]]; then
    continue
  fi
  (cd "$CHECKOUT" && "$PROJECTIONS" compare -p "$projection_id" \
    --before-extraction "$workspace/$projection_id-$BASE.json" \
    --after-extraction "$workspace/$projection_id-$HEAD_SHA.json" \
    --output "$workspace/$projection_id.json" > /dev/null)
  (cd "$CHECKOUT" && "$PROJECTIONS" show --from "$workspace/$projection_id.json" \
    --png "$OUTPUT/$projection_id.png" --html "$OUTPUT/$projection_id.html" > /dev/null)
  title=$(jq -r --arg id "$projection_id" 'select(.id == $id) | .title' "$DEFINITIONS"/*/projection.json)
  manifest=$(jq --arg id "$projection_id" --arg title "$title" '. + [{id: $id, title: $title}]' <<< "$manifest")
done

if [[ "$manifest" != "[]" ]]; then
  printf '%s\n' "$manifest" > "$OUTPUT/manifest.json"
  if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    echo "changed=true" >> "$GITHUB_OUTPUT"
  fi
fi
