#!/usr/bin/env python3
"""Find repositories that belong in repos.toml and are not there.

Reads GitHub (through gh): every repository of the account and its orgs
pushed since --since, on every branch, not only the default one
(reasoning-from-scratch keeps its X_eTaL work on feat/xetal). A branch is
reported when it holds .xtl/.xtlm files, an X_eTaL asks file or an XETAL
pin; a repository also when its name says X_eTaL. For a registered
repository, a branch is reported when it has asks files the branch read
(repos.toml `branch`, else the default) lacks.

    .venv/bin/python scripts/discover.py [--since 2026-09-26]

Exit code 1 when a repository is missing from repos.toml or could not be
read. A reported repository is a candidate: look before adding it.
"""
import json
import re
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = "softwarewrighter/X_eTaL-overview"
ASKS = re.compile(r"^docs/(x_?etal[^/]*-)?asks\.md$", re.I)
PIN = re.compile(r"^XETAL\w*_COMMIT$")


def gh(*args):
    p = subprocess.run(["gh", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "gh failed")
    return p.stdout


def branches(repo):
    out = gh("api", "--paginate", f"repos/{repo}/branches?per_page=100",
             "-q", '.[] | "\\(.name)\\t\\(.commit.sha)"')
    return [line.split("\t") for line in out.splitlines()]


def scan(repo, sha):
    t = json.loads(gh("api", f"repos/{repo}/git/trees/{sha}?recursive=1"))
    paths = [e["path"] for e in t["tree"]]
    return {"xtl": sum(p.endswith((".xtl", ".xtlm")) for p in paths),
            "asks": {p for p in paths if ASKS.match(p)},
            "pins": {p for p in paths if PIN.match(p)}, "truncated": t.get("truncated", False)}


def look(job):
    repo, default, cfg, fork = job
    lines, missing, trouble = [], False, False
    try:
        bs = branches(repo)
        if fork and len(bs) > 40 and not cfg:
            lines.append(f"? {repo}: a fork with {len(bs)} branches, only {default} read")
            bs = [b for b in bs if b[0] == default]
        found, seen = {}, set()
        for name, sha in bs:
            if sha in seen and name != (cfg or {}).get("branch", default):
                continue
            seen.add(sha)
            found[name] = scan(repo, sha)
            if found[name]["truncated"]:
                lines.append(f"? {repo} {name}: tree too large, read in part")
        read = found.get((cfg or {}).get("branch", default), {"asks": set()})
        for name, f in found.items():
            has = f["xtl"] or f["asks"] or f["pins"]
            if cfg is None and has:
                missing = True
                lines.append(f"+ {repo} {name}: {f['xtl']} .xtl, asks {sorted(f['asks'])}, pins {sorted(f['pins'])}")
            elif cfg is not None and f["asks"] - read["asks"]:
                lines.append(f"~ {repo} {name}: asks files not on the branch read: {sorted(f['asks'] - read['asks'])}")
        if cfg is None and not missing and re.search(r"x_?etal", repo, re.I):
            missing = True
            lines.append(f"+ {repo}: named for X_eTaL, no X_eTaL files yet")
    except (RuntimeError, ValueError) as e:
        trouble = True
        lines.append(f"! {repo}: not read: {e}")
    return lines, missing or trouble


def main():
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else "2026-09-26"
    cfgs = {r["gh"].lower(): r for r in tomllib.load(open(ROOT / "repos.toml", "rb"))["repo"]}
    jobs = []
    for owner in [gh("api", "user", "-q", ".login").strip(), *gh("api", "--paginate", "user/orgs", "-q", ".[].login").split()]:
        for r in json.loads(gh("repo", "list", owner, "--limit", "1000", "--json",
                               "nameWithOwner,pushedAt,defaultBranchRef,isFork")):
            name = r["nameWithOwner"]
            default = (r["defaultBranchRef"] or {}).get("name")
            if name != SELF and default and r["pushedAt"] >= since:
                jobs.append((name, default, cfgs.get(name.lower()), r["isFork"]))
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(look, jobs))
    for lines, _ in results:
        for line in lines:
            print(line)
    print(f"{len(jobs)} repositories pushed since {since}; "
          "+ missing from repos.toml, ~ asks on another branch, ? read in part, ! not read")
    sys.exit(any(bad for _, bad in results))


if __name__ == "__main__":
    main()
