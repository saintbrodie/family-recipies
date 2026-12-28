#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
output="${1:-data/hosted-notes-snapshot.json}"
mkdir -p "$(dirname "$output")"
temporary=$(mktemp "$output.tmp.XXXXXX")
trap 'rm -f "$temporary"' 0
trap 'exit 1' HUP INT TERM

npx --yes wrangler d1 execute fairmont-family-feedback --remote --json \
    --command "SELECT id, recipe, contributor, writer, credit, context, revision, created_at, updated_at FROM family_notes ORDER BY updated_at DESC" \
    > "$temporary" || {
        wrangler_status=$?
        printf '%s\n' 'Could not export family notes. Check your Wrangler sign-in and try again.' >&2
        exit "$wrangler_status"
    }

node -e '
  let result;
  try { result = JSON.parse(require("node:fs").readFileSync(process.argv[1], "utf8")); }
  catch { /* Fall through to the incomplete-result check. */ }
  if (!Array.isArray(result) || result.length !== 1 || result[0]?.success !== true ||
      !Array.isArray(result[0].results)) {
    process.stderr.write("The family notes export did not return a complete result.\n");
    process.exitCode = 1;
  }
' "$temporary"
mv -f "$temporary" "$output"

echo "Saved hosted family notes snapshot to $output"
