#!/usr/bin/env bash
# GitHub Pages live demo: the same UI + in-browser simulation (mock.js) -> site/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/kanit/src/kanit/static"
OUT="$ROOT/site"
rm -rf "$OUT" && mkdir -p "$OUT/static"
cp -R "$SRC/img" "$OUT/static/img"
cp "$SRC/mock.js" "$OUT/mock.js"
awk '{ if ($0 == "<script>" && !done) { print "<script src=\"mock.js\"></script>"; done = 1 } print }' "$SRC/index.html" > "$OUT/index.html"
grep -q 'src="mock.js"' "$OUT/index.html" || { echo "could not inject mock.js" >&2; exit 1; }
touch "$OUT/.nojekyll"
echo "site/ ready"
