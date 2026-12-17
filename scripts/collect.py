#!/usr/bin/env python3
"""Collect the state of the X_eTaL family from the mirrors (scripts/mirror.sh).

Writes data/snapshot.json: every repository's pins, saga, CHANGES.md date,
and every ask in its docs/*asks*.md tables (who asks whom, the status
normalized to a bucket), plus X_eTaL's inbound ledger (docs/asks.toml).
Writes data/history.json: for every ask, each change of its status seen in
git history (from the first commit that listed it), and each pin move.

    .venv/bin/python scripts/collect.py            # snapshot and history
    .venv/bin/python scripts/collect.py --no-history
"""
import fnmatch
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIRRORS = ROOT / ".cache/mirrors"
sys.path.insert(0, str(ROOT / "scripts"))
from asks_parse import bucket_of, parse_tables  # noqa: E402


def git(repo, *args, check=True):
    p = subprocess.run(["git", "-C", str(MIRRORS / f"{repo}.git"), *args],
                       capture_output=True, text=True)
    if check and p.returncode:
        return None
    return p.stdout


def show(repo, rev, path):
    return git(repo, "show", f"{rev}:{path}")


def load_repos():
    return tomllib.load(open(ROOT / "repos.toml", "rb"))["repo"]


def resolve_target(name, path, repos):
    """The repository an asks file is addressed to."""
    by_lower = {r["name"].lower(): r["name"] for r in repos}
    base = Path(path).name.lower()
    stem = base[:-len("-asks.md")] if base.endswith("-asks.md") else base
    if base == "xetal-asks.md":
        return "X_eTaL"
    for cand in (stem.replace("xetal-", "x_etal-", 1), "x_etal-" + stem, stem,
                 stem + "-rs"):
        if cand in by_lower:
            return by_lower[cand]
    return stem


def pin_target(pin, repos):
    by_lower = {r["name"].lower(): r["name"] for r in repos}
    s = pin[:-len("_COMMIT")].lower().replace("_", "-")
    if s == "xetal":
        return "X_eTaL"
    s = s.replace("xetal-", "", 1)
    for cand in ("x_etal-" + s, s):
        if cand in by_lower:
            return by_lower[cand]
    return s


def asks_files(repo_cfg, files):
    skip = repo_cfg.get("skip_asks_files", [])
    out = []
    for f in files:
        if not re.match(r"^docs/[^/]*asks[^/]*\.md$", f, re.I):
            continue
        if any(fnmatch.fnmatch(f, g) for g in skip):
            continue
        out.append(f)
    return out


def targets_for(cfg, path, repos):
    t = cfg.get("asks_targets", {}).get(path)
    return t or resolve_target(cfg["name"], path, repos)


def rows_of(cfg, path, text, repos):
    """Asks rows of one file version, each with its resolved target."""
    target = targets_for(cfg, path, repos)
    rows = []
    names = [r["name"] for r in repos]
    for row in parse_tables(text, names):
        t = target
        hint = row.pop("target_hint", "")
        if hint:
            t = next((n for n in sorted(names, key=len, reverse=True) if n.lower() in hint.lower()), t)
        if target == "@prefix":
            m = re.match(r"[A-Za-z]+", row["id"])
            t = cfg.get("id_prefixes", {}).get(m.group(0) if m else "", "?")
        row["target"] = t
        row["file"] = path
        rows.append(row)
    return rows


def saga_state(repo):
    s = show(repo, "HEAD", ".agentrail/saga.toml")
    if not s:
        return None
    try:
        saga = tomllib.loads(s)
    except tomllib.TOMLDecodeError:
        return None
    steps = (git(repo, "ls-tree", "--name-only", "HEAD:.agentrail/steps") or "").split()
    cur = saga.get("current_step")
    cur_slug = next((x for x in steps if x.startswith(f"{cur:03d}-")), None) if isinstance(cur, int) else None
    return {"name": saga.get("name"), "status": saga.get("status"),
            "current_step": cur, "current_slug": cur_slug, "steps": len(steps)}


def changes_date(repo):
    s = show(repo, "HEAD", "CHANGES.md")
    if s is None:
        return None
    m = re.search(r"^## (\d{4}-\d{2}-\d{2})", s, re.M)
    return m.group(1) if m else "undated"


def pins_of(repo, files, repos):
    out = {}
    for f in files:
        if "/" in f or not f.endswith("_COMMIT"):
            continue
        val = (show(repo, "HEAD", f) or "").strip().split()
        out[f] = {"target": pin_target(f, repos), "commit": val[0] if val else ""}
    return out


def pin_lag(target, commit):
    """Commits on the target's default branch since the pinned commit."""
    if not (MIRRORS / f"{target}.git").exists() or not commit:
        return None
    full = (git(target, "rev-parse", "--verify", "-q", commit + "^{commit}") or "").strip()
    if not full:
        return {"known": False}
    n = git(target, "rev-list", "--count", f"{full}..HEAD")
    d = git(target, "log", "-1", "--format=%cs", full)
    return {"known": True, "behind": int(n) if n else None, "date": (d or "").strip()}


def ledger(repo="X_eTaL"):
    s = show(repo, "HEAD", "docs/asks.toml")
    if not s:
        return []
    return [{"repo": a.get("repo"), "id": a.get("id"), "state": a.get("state"),
             "ask": a.get("ask"), "here": a.get("here", "")}
            for a in tomllib.loads(s).get("ask", [])]


def notices(repo="X_eTaL"):
    """X_eTaL's notices to the siblings: breaking changes and news, dated."""
    s = show(repo, "HEAD", "docs/asks.toml")
    if not s:
        return []
    out = []
    for n in tomllib.loads(s).get("notice", []):
        m = re.search(r"\d{4}-\d{2}-\d{2}", n.get("since", ""))
        out.append({"title": n.get("title", ""), "breaking": bool(n.get("breaking")),
                    "since": n.get("since", ""), "date": m.group(0) if m else "",
                    "fix": n.get("fix", "")})
    return out


def snapshot(repos):
    out = {"mirrored_at": (ROOT / ".cache/mirrored-at").read_text().strip(), "repos": {}, "asks": []}
    for cfg in repos:
        name = cfg["name"]
        if not (MIRRORS / f"{name}.git").exists():
            out["repos"][name] = {"tier": cfg["tier"], "about": cfg["about"], "gh": cfg["gh"], "mirrored": False}
            continue
        files = (git(name, "ls-tree", "-r", "--name-only", "HEAD") or "").splitlines()
        head = git(name, "log", "-1", "--format=%h %cs %s", "HEAD").strip()
        pins = pins_of(name, files, repos)
        for p in pins.values():
            p["lag"] = pin_lag(p["target"], p["commit"])
        afiles = asks_files(cfg, files)
        info = {"tier": cfg["tier"], "about": cfg["about"], "gh": cfg["gh"], "mirrored": True,
                "head": head, "pins": pins, "asks_files": afiles, "saga": saga_state(name),
                "changes": changes_date(name),
                "xtl_files": sum(f.endswith((".xtl", ".xtlm")) for f in files)}
        out["repos"][name] = info
        for f in afiles:
            for row in rows_of(cfg, f, show(name, "HEAD", f) or "", repos):
                row["repo"] = name
                out["asks"].append(row)
    out["ledger"] = ledger()
    out["notices"] = notices()
    return out


def history(repos):
    """Status changes of every ask, and pin moves, from git history."""
    events, pins = [], []
    for cfg in repos:
        name = cfg["name"]
        if not (MIRRORS / f"{name}.git").exists():
            continue
        files = (git(name, "ls-tree", "-r", "--name-only", "HEAD") or "").splitlines()
        # every asks file ever present (a removed file closes its asks)
        ever = set((git(name, "log", "--format=", "--name-only", "HEAD", "--", "docs/") or "").split())
        for f in sorted(asks_files(cfg, ever)):
            last = {}
            log = git(name, "log", "--reverse", "--format=%H %cI", "HEAD", "--", f) or ""
            for line in log.splitlines():
                sha, when = line.split()
                text = show(name, sha, f)
                seen = {}
                for r in rows_of(cfg, f, text or "", repos):
                    seen[(r["target"], r["id"])] = r
                for key, r in seen.items():
                    prev = last.get(key)
                    if prev is None or prev["bucket"] != r["bucket"]:
                        events.append({"repo": name, "target": key[0], "id": key[1], "date": when,
                                       "commit": sha[:8], "bucket": r["bucket"],
                                       "status": r["status"][:120], "ask": r["ask"][:160],
                                       "first": prev is None})
                for key in set(last) - set(seen):
                    events.append({"repo": name, "target": key[0], "id": key[1], "date": when,
                                   "commit": sha[:8], "bucket": "removed", "status": "removed from the asks file",
                                   "ask": last[key]["ask"][:160], "first": False})
                last = seen
        for f in files:
            if "/" in f or not f.endswith("_COMMIT"):
                continue
            log = git(name, "log", "--reverse", "--format=%H %cI", "HEAD", "--", f) or ""
            for line in log.splitlines():
                sha, when = line.split()
                val = (show(name, sha, f) or "").strip().split()
                pins.append({"repo": name, "pin": f, "target": pin_target(f, repos),
                             "date": when, "commit": val[0] if val else ""})
    return {"events": events, "pins": pins, "ledger": ledger_history()}


def ledger_history():
    """State changes in X_eTaL's ledger, ask by ask."""
    out, last = [], {}
    log = git("X_eTaL", "log", "--reverse", "--format=%H %cI", "HEAD", "--", "docs/asks.toml") or ""
    for line in log.splitlines():
        sha, when = line.split()
        try:
            data = tomllib.loads(show("X_eTaL", sha, "docs/asks.toml") or "")
        except tomllib.TOMLDecodeError:
            continue
        for a in data.get("ask", []):
            key = (a.get("repo"), a.get("id"))
            if last.get(key) != a.get("state"):
                out.append({"repo": key[0], "id": key[1], "date": when, "state": a.get("state"),
                            "first": key not in last})
                last[key] = a.get("state")
    return out


def main():
    repos = load_repos()
    (ROOT / "data").mkdir(exist_ok=True)
    snap = snapshot(repos)
    (ROOT / "data/snapshot.json").write_text(json.dumps(snap, indent=1) + "\n")
    print(f"snapshot: {len(snap['asks'])} asks in {len(snap['repos'])} repos, "
          f"{len(snap['ledger'])} in X_eTaL's ledger")
    if "--no-history" not in sys.argv:
        hist = history(repos)
        (ROOT / "data/history.json").write_text(json.dumps(hist, indent=1) + "\n")
        print(f"history: {len(hist['events'])} ask events, {len(hist['pins'])} pin moves, "
              f"{len(hist['ledger'])} ledger events")
    _ = bucket_of  # re-exported for scripts that import collect


if __name__ == "__main__":
    main()
