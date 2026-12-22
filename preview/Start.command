#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
url=http://127.0.0.1:8734
if curl -fsS --max-time 2 "$url/apps/dice/" 2>/dev/null | grep -q 'FlopaStore'; then
  exec open -a 'Google Chrome' "$url/apps/dice/"
fi
python3 -B build.py
if [[ ! -s dist/site/lite/root.json ]]; then
  if [[ -s dist/lite/out.img && -d ../FlopaLab/dist ]]; then
    python3 -B preview/pack.py
  else
    git fetch origin gh-pages
    git archive FETCH_HEAD lite | tar -xf - -C dist/site
  fi
fi
echo "FlopaStore on $url — Ctrl+C to stop"
( for i in {1..30}; do
    if curl -fsS "$url/apps/dice/" 2>/dev/null | grep -q 'FlopaStore'; then
      open -a 'Google Chrome' "$url/apps/dice/"
      break
    fi
    sleep .2
  done ) &
exec python3 -B preview/serve.py
