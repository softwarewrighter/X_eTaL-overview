#!/usr/bin/env python3
"""Draw the family's dependency DAG, X_eTaL at the root, as an SVG.

    .venv/bin/python scripts/dag.py            # writes docs/dag.svg

Read from data/snapshot.json (the pin files) and data/decisions.toml:

- A repository sits one row below the deepest repository it pins.
- An edge implied by a longer path is left out (transitive reduction),
  so the rows show the structure rather than "everything pins X_eTaL".
- A pin an answered decision says to drop (`drop_pins`) is drawn red
  and dashed and is not used for the layering; any other cycle is
  broken the same way at a back edge and drawn red.
- A repository with no pin file is not placed by pins: it is drawn in a
  band of its own at the bottom.
- An ask of a repository not pinned (and not reached through a pin) is
  a gray dotted edge.

scripts/report.py calls draw() when it writes docs/repos.md.
"""
import collections
import json
import tomllib
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIER_FILL = {"core": "#fde2a8", "library": "#dcd0f5", "extension": "#cfe0fb", "domain": "#cdeccd",
             "app": "#eeeeec", "tool": "#f5d9d0"}
W, H, GX, GY, PAD = 176, 34, 18, 64, 24


def edges_of(snap, decs):
    names = set(snap["repos"])
    drop = set()
    for d in decs.get("decision", []):
        if d.get("state") == "answered":
            for e in d.get("drop_pins", []):
                a, b = (x.strip() for x in e.split(">"))
                drop.add((a, b, d["id"]))
    pins = collections.defaultdict(dict)
    for r, i in snap["repos"].items():
        for p in (i.get("pins") or {}).values():
            if p["target"] in names and p["target"] != r:
                pins[r][p["target"]] = p
    asks = collections.defaultdict(set)
    for a in snap["asks"]:
        if a["target"] in names and a["target"] != a["repo"]:
            asks[a["repo"]].add(a["target"])
    return names, pins, asks, {(a, b): did for a, b, did in drop}


def layers(names, deps):
    """Longest path from the root; back edges of a remaining cycle are returned."""
    depth, state, back = {}, {}, set()

    def visit(v):
        state[v] = 1
        best = 0
        for w in sorted(deps.get(v, ())):
            if state.get(w) == 1:
                back.add((v, w))
                continue
            if w not in depth:
                visit(w)
            best = max(best, depth[w] + 1)
        state[v] = 2
        depth[v] = best
    for v in sorted(names):
        if v not in depth:
            visit(v)
    return depth, back


def reduce(deps):
    """Keep v -> w only when no other path from v reaches w."""
    memo = {}

    def reach(v):
        if v not in memo:
            memo[v] = set()
            for w in deps.get(v, ()):
                memo[v] |= {w} | reach(w)
        return memo[v]
    out = {}
    for v, ws in deps.items():
        out[v] = {w for w in ws if not any(w in reach(u) for u in ws if u != w)}
    return out


def order_rows(rows, up):
    """Barycenter ordering, a few sweeps, so edges cross less."""
    pos = {n: i for row in rows for i, n in enumerate(row)}
    for _ in range(8):
        for k in range(1, len(rows)):
            rows[k].sort(key=lambda n: (sum(pos[t] for t in up.get(n, ())) / len(up[n]) if up.get(n) else len(rows[k]), n))
            pos.update({n: i for i, n in enumerate(rows[k])})
    return rows


def label(n, gh, x, y):
    """The name; a repository outside softwarewrighter also shows its owner."""
    owner = gh.split("/")[0] if "/" in gh else ""
    bold = 700 if n == "X_eTaL" else 500
    if owner and owner != "softwarewrighter":
        return (f'<text x="{x + W / 2:.0f}" y="{y + 13:.0f}" text-anchor="middle" font-size="10" fill="#555">{escape(owner)}/</text>'
                f'<text x="{x + W / 2:.0f}" y="{y + 27:.0f}" text-anchor="middle" font-weight="{bold}">{escape(n)}</text>')
    return f'<text x="{x + W / 2:.0f}" y="{y + 21:.0f}" text-anchor="middle" font-weight="{bold}">{escape(n)}</text>'


def draw(snap, decs):
    names, pins, asks, drop = edges_of(snap, decs)
    tiers = {n: snap["repos"][n]["tier"] for n in names}
    unpinned = sorted(n for n in names if n != "X_eTaL" and not pins.get(n))
    placed = names - set(unpinned)
    deps = {r: {t for t in ts if (r, t) not in drop} for r, ts in pins.items()}
    depth, back = layers(placed, deps)
    for v, w in back:
        deps[v].discard(w)
    red = dict(drop)
    red.update({e: "a cycle" for e in back})
    kept = reduce(deps)
    reach = {}

    def reachable(v):
        if v not in reach:
            reach[v] = set()
            for w in deps.get(v, ()):
                reach[v] |= {w} | reachable(w)
        return reach[v]
    ask_edges = {(a, t) for a, ts in asks.items() for t in ts
                 if a in placed and t in placed and t not in reachable(a) and (a, t) not in red}
    rows = [[] for _ in range(max(depth.values()) + 1)]
    for n in sorted(placed):
        rows[depth[n]].append(n)
    rows = order_rows(rows, kept)
    per = max(len(r) for r in rows)
    width = per * (W + GX) - GX + 2 * PAD
    xy = {}
    for k, row in enumerate(rows):
        off = (width - (len(row) * (W + GX) - GX)) / 2
        for i, n in enumerate(row):
            xy[n] = (off + i * (W + GX), PAD + 40 + k * (H + GY))
    band_y = PAD + 40 + len(rows) * (H + GY) + 10
    band = [unpinned[i:i + per] for i in range(0, len(unpinned), per)]
    for k, row in enumerate(band):
        off = (width - (len(row) * (W + GX) - GX)) / 2
        for i, n in enumerate(row):
            xy[n] = (off + i * (W + GX), band_y + 26 + k * (H + 14))
    height = band_y + 26 + len(band) * (H + 14) + 70
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height}" width="{width:.0f}" height="{height}" '
           f'font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="12">',
           '<defs><marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
           '<path d="M0,0 L8,4 L0,8 z" fill="#777"/></marker>'
           '<marker id="arrR" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
           '<path d="M0,0 L8,4 L0,8 z" fill="#c62828"/></marker></defs>',
           f'<rect width="100%" height="100%" fill="#ffffff"/>',
           f'<text x="{PAD}" y="{PAD + 6}" font-size="15" font-weight="600">The X_eTaL family: who pins whom</text>',
           f'<text x="{PAD}" y="{PAD + 24}" fill="#666">Read {escape(snap["mirrored_at"])}. An arrow points at what a repository pins; '
           f'an edge implied by a longer path is left out.</text>']

    def curve(a, b, style, title):
        (x1, y1), (x2, y2) = xy[a], xy[b]
        sx, sy, ex, ey = x1 + W / 2, y1, x2 + W / 2, y2 + H
        if sy <= ey:  # pointing down (a cycle or an ask of a repository below)
            sy, ey = y1 + H, y2
        my = (sy + ey) / 2
        svg.append(f'<path d="M{sx:.0f},{sy:.0f} C{sx:.0f},{my:.0f} {ex:.0f},{my:.0f} {ex:.0f},{ey:.0f}" fill="none" {style}>'
                   f'<title>{escape(title)}</title></path>')
    for a, b in sorted(ask_edges):
        curve(a, b, 'stroke="#aaa" stroke-width="1" stroke-dasharray="2 3"', f"{a} asks {b} (no pin)")
    if unpinned:
        svg.append(f'<line x1="{PAD}" y1="{band_y:.0f}" x2="{width - PAD:.0f}" y2="{band_y:.0f}" stroke="#ccc"/>'
                   f'<text x="{PAD}" y="{band_y + 16:.0f}" fill="#666">No pin file: repositories that hold X_eTaL code '
                   f'but pin no X_eTaL commit (not placed by pins)</text>')
    for a in sorted(kept):
        for b in sorted(kept[a]):
            p = pins[a][b]
            lag = p.get("lag") or {}
            beh = f', {lag["behind"]} commits behind' if lag.get("behind") is not None else ""
            curve(a, b, 'stroke="#777" stroke-width="1.3" marker-end="url(#arr)"', f'{a} pins {b} at {p["commit"][:8]}{beh}')
    for (a, b), why in sorted(red.items()):
        if a in xy and b in xy:
            curve(a, b, 'stroke="#c62828" stroke-width="1.6" stroke-dasharray="6 4" marker-end="url(#arrR)"',
                  f"{a} pins {b}: to drop ({why})" if why != "a cycle" else f"{a} pins {b}: closes a cycle")
    for n, (x, y) in xy.items():
        i = snap["repos"][n]
        gh = i.get("gh", "")
        head = escape(i.get("head", "") or "not mirrored")
        svg.append(f'<a href="https://github.com/{escape(gh)}" target="_blank"><title>{escape(n)}: {escape(i["about"])}\n{head}</title>'
                   f'<rect x="{x:.0f}" y="{y:.0f}" width="{W}" height="{H}" rx="6" fill="{TIER_FILL.get(i["tier"], "#eee")}" '
                   f'stroke="{"#c62828" if any(n in e for e in red) else "#888"}" stroke-width="1"/>'
                   + label(n, gh, x, y) + '</a>')
    ly = height - 44
    lx = PAD
    for t, c in TIER_FILL.items():
        svg.append(f'<rect x="{lx}" y="{ly}" width="14" height="14" rx="3" fill="{c}" stroke="#888"/>'
                   f'<text x="{lx + 19}" y="{ly + 11}">{t}</text>')
        lx += 95
    svg.append(f'<line x1="{lx + 10}" y1="{ly + 7}" x2="{lx + 40}" y2="{ly + 7}" stroke="#777" stroke-width="1.3"/>'
               f'<text x="{lx + 46}" y="{ly + 11}">pins</text>'
               f'<line x1="{lx + 95}" y1="{ly + 7}" x2="{lx + 125}" y2="{ly + 7}" stroke="#c62828" stroke-width="1.6" stroke-dasharray="6 4"/>'
               f'<text x="{lx + 131}" y="{ly + 11}">pin to drop (a decision) or closing a cycle</text>'
               f'<line x1="{lx + 400}" y1="{ly + 7}" x2="{lx + 430}" y2="{ly + 7}" stroke="#aaa" stroke-dasharray="2 3"/>'
               f'<text x="{lx + 436}" y="{ly + 11}">asks without a pin</text>')
    svg.append("</svg>")
    return "\n".join(svg) + "\n"


def main():
    snap = json.loads((ROOT / "data/snapshot.json").read_text())
    decs = tomllib.load(open(ROOT / "data/decisions.toml", "rb"))
    (ROOT / "docs/dag.svg").write_text(draw(snap, decs))
    print("wrote docs/dag.svg")


if __name__ == "__main__":
    main()
