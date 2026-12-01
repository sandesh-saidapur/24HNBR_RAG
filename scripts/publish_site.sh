#!/usr/bin/env bash
# Build the static dashboard and publish it to the gh-pages branch (GitHub Pages).
# Run on your own computer from the project folder:  bash scripts/publish_site.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)/site"
REMOTE="$(git -C "$ROOT" remote get-url origin)"

cd "$ROOT/frontend"
npm ci
npx tsc --noEmit
VITE_BASE_PATH=/24HNBR_RAG/ VITE_STATIC_DEMO=true npx vite build --outDir "$OUT" --emptyOutDir
touch "$OUT/.nojekyll"

cd "$OUT"
git init -q -b gh-pages
git add -A
git commit -q -m "Publish the static dashboard"
git remote add origin "$REMOTE"
git push -f origin gh-pages
echo "Published. Site: https://sandesh-saidapur.github.io/24HNBR_RAG/"
