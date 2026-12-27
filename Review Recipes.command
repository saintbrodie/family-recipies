#!/bin/zsh
cd -- "${0:A:h}" || exit 1
url=http://127.0.0.1:8765/
if curl -fsS --max-time 2 "$url" 2>/dev/null | grep -q 'Family recipes · Pilot review'; then
  open "$url"
  exit 0
fi
if [[ ! -x .venv/bin/python ]]; then
  echo 'Set up Python using the instructions in README.md before reopening the review.'
  exit 1
fi
(sleep 1; open "$url") &
exec .venv/bin/python src/server.py
