#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
output="${1:-data/hosted-notes-snapshot.json}"
mkdir -p "$(dirname "$output")"

npx --yes wrangler d1 execute fairmont-family-feedback --remote --json \
    --command "SELECT id, recipe, contributor, context, revision, created_at, updated_at FROM family_notes ORDER BY updated_at DESC" \
    > "$output"

echo "Saved hosted family notes snapshot to $output"
