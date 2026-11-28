#!/usr/bin/env bash
# GitHub Pages live demo: the same UI + in-browser simulation (mock.js) -> site/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/kanit/src/kanit/static"
OUT="$ROOT/site"
rm -rf "$OUT" && mkdir -p "$OUT/static"
cp -R "$SRC/img" "$OUT/static/img"
cp "$SRC/mock.js" "$OUT/mock.js"
cp "$SRC/style.css" "$SRC/common.js" "$SRC/graph.js" "$OUT/static/"
cp "$SRC/film.html" "$OUT/film.html"
# mock.js must load before common.js, which picks window.KANIT_MOCK as the API
for page in index.html app.html; do
  awk '{ if ($0 == "<script src=\"static/common.js\"></script>" && !done) { print "<script src=\"mock.js\"></script>"; done = 1 } print }' "$SRC/$page" > "$OUT/$page"
  grep -q 'src="mock.js"' "$OUT/$page" || { echo "could not inject mock.js into $page" >&2; exit 1; }
done
touch "$OUT/.nojekyll"
echo "site/ ready"
