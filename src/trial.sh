#!/bin/bash
set -eu
PY=.venv/bin/python
trial() {
  alias_name="$1"
  key=$("$PY" -c "import json;print(json.load(open('config/pilot.json'))['models']['$alias_name'])")
  ctx=$("$PY" -c "import json;print(json.load(open('config/pilot.json'))['resources']['context'])")
  photos=${RECIPE_PHOTOS:-$("$PY" -c "import json;print(' '.join(json.load(open('config/pilot.json'))['trial']))")}
  if lms ps --json | "$PY" -c "import json,sys;sys.exit(not any(m['identifier']=='recipes-$alias_name' for m in json.load(sys.stdin)))"; then
    echo "Pilot instance already in use. Skipping $alias_name"; return 1
  fi
  lms load "$key" --identifier "recipes-$alias_name" -y --parallel 1 --context-length "$ctx" --ttl 1800 > "cache/load-$alias_name.log" 2>&1 || return 1
  status=0
  "$PY" src/local.py "$alias_name" && "$PY" src/benchmark.py "$alias_name" $photos || status=1
  lms unload "recipes-$alias_name"
  return "$status"
}
for model in "$@"; do
  trial "$model" || { echo "Failed $model"; exit 1; }
done
