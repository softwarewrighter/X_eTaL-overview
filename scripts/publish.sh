#!/usr/bin/env bash
# Publish the dashboard: build pages/ (scripts/site.py) and make it the only
# commit of the gh-pages branch, which GitHub Pages serves at
# https://softwarewrighter.github.io/X_eTaL-overview/. pages/ is never
# tracked on main (built files stay out of its history); gh-pages is
# replaced on each publish, as the sibling repositories do.
#   scripts/publish.sh            # from a clean main that is pushed
#   scripts/publish.sh --dry-run  # build and commit, do not push
set -euo pipefail
cd "$(dirname "$0")/.."
dry=${1:-}
if [ -n "$(git status --porcelain -- . ':!pages')" ]; then
    echo "publish: the working tree has changes; commit and push them first" >&2; exit 1
fi
git fetch -q origin main
if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then
    echo "publish: HEAD is not origin/main; push main first, so the site names a commit others can see" >&2; exit 1
fi
rm -rf pages
.venv/bin/python scripts/site.py
tmp=$(mktemp -d)
index=$tmp/index   # a path git creates (an empty file is not an index)
trap 'rm -rf "$tmp"' EXIT
export GIT_INDEX_FILE=$index
git --work-tree=pages add -A -f .
tree=$(git write-tree)
unset GIT_INDEX_FILE
commit=$(git commit-tree "$tree" -m "gh-pages: the dashboard of main $(git rev-parse --short HEAD)")
echo "publish: gh-pages commit $commit (tree $tree)"
if [ "$dry" = "--dry-run" ]; then exit 0; fi
git push -q origin "+$commit:refs/heads/gh-pages"
echo "published: https://softwarewrighter.github.io/X_eTaL-overview/"
