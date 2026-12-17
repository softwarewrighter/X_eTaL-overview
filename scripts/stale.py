#!/usr/bin/env python3
"""The stale repositories page: repositories with no commit for a week
that still have open asks, and the asks to address, in order.

Called by report.py (docs/stale.md); not run on its own.

Stale: the repository's head commit is more than STALE_DAYS older than
the mirrors were read. An ask is involved when its asker or the
repository asked is stale and it is neither closed nor declined.

The order, which says which repository changes first:
  1. the stale repositories re-pin, upstream ones first (by the pin
     graph), since that is where work already done upstream is verified;
  2. the asks of X_eTaL: approved by the user, then bugs, then speed,
     then documentation, then features;
  3. the asks of the other siblings, by the repository asked;
  4. the asks waiting for the user.
"""
import collections
import datetime

import report

STALE_DAYS = 7
KIND_RANK = [("bug", 1), ("speed", 2), ("perform", 2), ("regress", 2), ("doc", 3), ("diagnos", 1)]


def head_date(info):
    parts = (info.get("head") or "").split(" ")
    return parts[1] if len(parts) > 1 else ""


def cutoff(snap):
    read = datetime.date.fromisoformat(snap["mirrored_at"][:10])
    return (read - datetime.timedelta(days=STALE_DAYS)).isoformat()


def stale_repos(snap):
    """Repositories whose head is older than the cutoff, oldest first."""
    cut = cutoff(snap)
    out = [(head_date(i), n) for n, i in snap["repos"].items() if i.get("mirrored") and head_date(i)]
    return [n for d, n in sorted(out) if d < cut]


def open_asks(snap, stale):
    return [a for a in snap["asks"]
            if report.stage(a) not in ("closed", "declined") and (a["repo"] in stale or a["target"] in stale)]


def depth(snap):
    """Longest chain of pins from a repository down to X_eTaL (0 for X_eTaL)."""
    memo = {}

    def d(n, seen=()):
        if n in memo:
            return memo[n]
        if n in seen:
            return 0
        pins = (snap["repos"].get(n) or {}).get("pins") or {}
        v = 1 + max((d(p["target"], seen + (n,)) for p in pins.values()), default=-1)
        memo[n] = max(v, 0)
        return memo[n]
    return {n: d(n) for n in snap["repos"]}


def rank(a):
    vd = report.verdict_of(a)
    k = (a.get("kind") or "").lower()
    kr = next((r for w, r in KIND_RANK if w in k), 4)
    return (0 if vd == "approved" else 1, kr, 0 if report.stage(a) == "planned" else 1, a["repo"], a["id"])


def line(a, n):
    vd = report.verdict_of(a)
    tags = [report.stage(a)]
    if vd:
        tags.append(report.VERDICT_WORD[vd])
    if a["target"] == "X_eTaL":
        led = a.get("ledger")
        tags.append(f'ledger `{led["id"]}` {led["state"]}' if led else "**not in X_eTaL's ledger**")
    kind = f' ({report.esc(a["kind"])})' if a.get("kind") and a["kind"] != "-" else ""
    return (f'{n}. {a["repo"]} `{a["id"]}`{kind}: {report.esc(a["ask"], 140)} '
            f'[{"; ".join(tags)}]')


def repin_lines(snap, stale, asks, start):
    deep = depth(snap)
    out, n = [], start
    for r in sorted(stale, key=lambda r: (deep.get(r, 0), head_date(snap["repos"][r]), r)):
        i = snap["repos"][r]
        behind = [(p["target"], (p.get("lag") or {}).get("behind")) for p in (i.get("pins") or {}).values()
                  if (p.get("lag") or {}).get("behind")]
        verifies = [a["id"] for a in asks if a["repo"] == r and report.stage(a) == "implemented"]
        if not behind and not verifies:
            continue
        what = ", ".join(f"{t} ({b} behind)" for t, b in behind) or "nothing behind"
        tail = f"; verifies {', '.join(verifies)}" if verifies else ""
        out.append(f"{n}. **{r}** (last commit {head_date(i)}) re-pins {what}{tail}. "
                   f"Its [actions page](actions/{r}.md) lists the breaking changes to fix.")
        n += 1
    return out, n


def page(snap):
    stale = stale_repos(snap)
    asks = open_asks(snap, stale)
    stale_set = set(stale)
    body = ["# Stale repositories and the asks to address\n", report.GEN,
            f"Stale: no commit since {cutoff(snap)} ({STALE_DAYS} days before the mirrors were read, "
            f"{report.esc(snap['mirrored_at'])}). The queue below says which repository changes, in order "
            "(the rules are in `scripts/stale.py`).\n"]
    per = collections.Counter()
    for a in asks:
        for r in {a["repo"], a["target"]} & stale_set:
            per[r] += 1
    rows = [[r, head_date(snap["repos"][r]), str(per[r]),
             str(((snap["repos"][r].get("pins") or {}).get("XETAL_COMMIT") or {}).get("lag", {}).get("behind", "-"))]
            for r in stale]
    body.append(report.table(rows, ["Repository", "Last commit", "Open asks (as asker or asked)", "X_eTaL pin behind"]))
    quiet = [r for r in stale if not per[r]]
    if quiet:
        body.append("No open asks (nothing to do here): " + ", ".join(quiet) + ".\n")
    body.append("## 1. The stale repositories re-pin (work already done upstream)\n")
    lines, n = repin_lines(snap, [r for r in stale if per[r]], asks, 1)
    body.append("\n".join(lines) + "\n" if lines else "None.\n")
    waits = [a for a in asks if report.verdict_of(a) == "your-call"]
    # an implemented ask is the asker's re-pin (section 1), not upstream work
    rest = [a for a in asks if a not in waits and report.stage(a) != "implemented"]
    body.append("## 2. X_eTaL changes\n")
    xs = sorted((a for a in rest if a["target"] == "X_eTaL"), key=rank)
    out = []
    for a in xs:
        out.append(line(a, n))
        n += 1
    body.append("\n".join(out) + "\n" if out else "None.\n")
    body.append("## 3. Other repositories change\n")
    others = collections.defaultdict(list)
    for a in rest:
        if a["target"] != "X_eTaL":
            others[a["target"]].append(a)
    for t in sorted(others, key=lambda t: (t not in stale_set, t)):
        mark = " (stale itself)" if t in stale_set else ""
        body.append(f"### {t}{mark}\n")
        out = []
        for a in sorted(others[t], key=rank):
            out.append(line(a, n))
            n += 1
        body.append("\n".join(out) + "\n")
    if not others:
        body.append("None.\n")
    body.append("## 4. Waiting for the user\n")
    out = []
    for a in waits:
        out.append(line(a, n) + f' {report.esc(a["verdict"].get("by", ""))}')
        n += 1
    body.append("\n".join(out) + "\n" if out else "None.\n")
    return "\n".join(body), stale
