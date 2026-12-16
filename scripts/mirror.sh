#!/usr/bin/env bash
# Keep a bare mirror of every repository in repos.toml under .cache/mirrors/.
# Reads from GitHub, never from a sibling's working tree (which may be stale,
# on a feature branch, or busy with another agent). Blobs over 1 MiB (videos,
# weights) are left out; every markdown and pin file is small enough to come.
#   scripts/mirror.sh            # clone missing, fetch the rest
#   scripts/mirror.sh NAME...    # only these
#   MIRROR_URL=https://github.com/ scripts/mirror.sh   # over HTTPS (a cloud
#                                # session has no SSH key; public repositories only)
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .cache/mirrors
want=("$@")
url=${MIRROR_URL:-git@github.com:}
.venv/bin/python - <<'PY' > .cache/repos.tsv
import tomllib
for r in tomllib.load(open("repos.toml", "rb"))["repo"]:
    if r.get("fetch", True):
        print(f'{r["name"]}\t{r["gh"]}\t{r.get("branch", "")}')
PY
fetch_one() {
    local name=$1 gh=$2 branch=$3 dir=.cache/mirrors/$1.git
    if [ -d "$dir" ]; then
        git -C "$dir" fetch -q --prune origin '+refs/heads/*:refs/heads/*' || echo "WARN fetch failed: $name" >&2
    else
        git clone -q --bare --filter=blob:limit=1m "$url$gh.git" "$dir" || echo "WARN clone failed: $name" >&2
    fi
    # the collector reads HEAD: point it at the branch repos.toml names
    if [ -n "$branch" ] && [ -d "$dir" ]; then git -C "$dir" symbolic-ref HEAD "refs/heads/$branch"; fi
}
while IFS=$'\t' read -r name gh branch; do
    if [ ${#want[@]} -gt 0 ] && [[ ! " ${want[*]} " =~ " $name " ]]; then continue; fi
    fetch_one "$name" "$gh" "$branch" &
    while [ "$(jobs -r | wc -l)" -ge 6 ]; do sleep 0.2; done
done < .cache/repos.tsv
wait
date -u +%Y-%m-%dT%H:%M:%SZ > .cache/mirrored-at
echo "mirrors current as of $(cat .cache/mirrored-at)"
