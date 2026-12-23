"""Read asks tables out of a sibling's docs/*asks*.md, and normalize status.

An asks table is a markdown table whose header has an id column (`#`,
`Id`, `Ask id`) and a `Status` column. Every row is one ask. The section
heading above the table is kept as the ask's theme.

Buckets (the colors of docs/status.md):
    blocked      red     waits on something, or filed and not yet taken upstream
    progress     yellow  taken, planned, in progress, partly landed
    landed       green   done upstream (flag `repin` when the asker still waits on its pin)
    declined     blue    declined, dropped, withdrawn, redirected elsewhere
    offer        (none)  work this repository offers upstream, not an ask
    unknown      white   no status the rules read: the asker should state one
"""
import re

ID_COLS = {"#", "id", "ask", "ask id", "no", "no."}
ROLE_COLS = {
    "status": "status", "state": "status", "kind": "kind", "type": "kind",
    "ask": "ask", "what": "ask", "request": "ask", "workaround": "workaround",
    "workaround meanwhile": "workaround", "why": "why",
}


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # split on | not escaped and not inside backquotes
    out, cur, tick = [], "", False
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur += "|"
            i += 2
            continue
        if c == "`":
            tick = not tick
        if c == "|" and not tick:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    out.append(cur.strip())
    return out


def _is_sep(line):
    return bool(re.match(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$", line))


def _columns(header, target_names=()):
    """Map a table header to roles; None when it is not an asks table.

    An id column is optional: a table without one (X_eTaL-demos, -games)
    gets positional ids #1, #2, ..., the numbering X_eTaL's ledger uses
    for them. A table without a Status column may carry the status in a
    column named for the repository asked (try-3D-modelling-engines' `X_eTaL-graphics`).
    """
    names = [h.strip().strip("*").lower() for h in header]
    roles, id_col = {}, None
    for i, n in enumerate(names):
        if id_col is None and n in ID_COLS - {"ask"}:
            id_col = i
            continue
        r = ROLE_COLS.get(n)
        if r == "ask" and id_col is None and i == 0:
            id_col = i          # `| Ask | What | ...`: the first column is the id
            continue
        if r and r not in roles:
            roles[r] = i
        elif "status" not in roles and n.startswith("status"):
            roles["status"] = i
    if "status" not in roles:
        lowered = {t.lower() for t in target_names}
        for i, n in enumerate(names):
            if n in lowered and i != id_col:
                roles["status"] = i
                break
    if "status" not in roles or ("ask" not in roles and "what" not in names and id_col is None):
        return None
    if "ask" not in roles and "what" in names:
        roles["ask"] = names.index("what")
    for i, n in enumerate(names):
        if i != id_col and i not in roles.values() and "needed_by" not in roles:
            roles["needed_by"] = i
    roles["id"] = id_col
    return roles


def _clean_id(s):
    s = re.sub(r"[`*\[\]]", "", s).strip()
    s = re.sub(r"\(.*?\)", "", s).strip()
    return s


LEAD_ID = re.compile(r"^\**([A-Z]{1,4}-?\d+[a-z]?)[.:]\**\s")
BULLET = re.compile(r"^\s*[-*]\s+\*\*Ask ([A-Z]{1,4}-?\d+[a-z]?)\*\*\s*(?:\(([^)]*)\))?[:\s]*(.*)")


def _row(rid, status, kind, ask, needed, work, heading, **extra):
    b, flags = bucket_of(status)
    return {"id": rid, "status": status, "bucket": b, "flags": flags, "kind": kind.lower(),
            "ask": ask, "needed_by": needed, "workaround": work, "theme": heading, **extra}


def parse_tables(text, target_names=()):
    """Every ask in a file: table rows, then `- **Ask G1** (target): ...` bullets."""
    lines = text.splitlines()
    heading, rows, i, table_ids = "", [], 0, set()
    bullets = []
    while i < len(lines):
        line = lines[i]
        h = re.match(r"^(#{2,4})\s+(.*)", line)
        if h:
            heading = h.group(2).strip()
        bm = BULLET.match(line)
        if bm:
            body = [bm.group(3)]
            j = i + 1
            while j < len(lines) and lines[j].strip() and not lines[j].lstrip().startswith(("-", "#", "|")):
                body.append(lines[j].strip())
                j += 1
            bullets.append((bm.group(1), bm.group(2) or "", " ".join(body), heading))
        if line.lstrip().startswith("|") and i + 1 < len(lines) and _is_sep(lines[i + 1]):
            roles = _columns(_cells(line), target_names)
            if heading.lower().startswith("index"):
                # an index of asks detailed in this or other files
                # (reasoning-from-scratch): the detailed rows are the record
                roles = None
            i += 2
            n = 0
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if roles:
                    c = _cells(lines[i])
                    get = lambda r: c[roles[r]] if roles.get(r) is not None and roles[r] < len(c) else ""  # noqa: E731
                    n += 1
                    ask = get("ask")
                    if roles["id"] is None:
                        m = LEAD_ID.match(ask)
                        rid = m.group(1) if m else f"#{n}"
                    else:
                        rid = _clean_id(get("id"))
                    if rid and rid not in ("-", "--"):
                        rows.append(_row(rid, get("status"), get("kind"), ask, get("needed_by"),
                                         get("workaround"), heading,
                                         positional=roles["id"] is None))
                        table_ids.add(rid)
                i += 1
            continue
        i += 1
    for rid, paren, body, head in bullets:
        if rid in table_ids:
            continue
        rows.append(_row(rid, "", "", body, "", "", head, target_hint=paren, prose=True))
        table_ids.add(rid)
    return rows


# Order matters: the first rule whose pattern matches the start of the
# status (after markup is stripped) decides; flags may add to it.
RULES = [
    ("offer", r"(offer|offered)"),
    ("declined", r"(declined|dropped|withdrawn|won'?t|rejected|redirected|superseded|not planned|obsolete|moot|closed: declined|answered elsewhere|retracted|abandoned)"),
    ("landed", r"(landed|done|fixed|resolved|complete|completed|closed|shipped|merged|answered|met|satisfied|works|implemented|available)"),
    ("blocked", r"(blocked|waits|waiting|on hold|stalled|not yet taken|untaken|open|new|not filed|to file|unfiled|proposed|draft|asked|not started|filed|not taken|pending)"),
    ("progress", r"(taken|planned|in progress|in-progress|partly|partial|queued|scheduled|accepted|started|wip|reserved|under way|underway|triaged)"),
]


def bucket_of(status):
    s = re.sub(r"[*_`]", "", status or "").strip().lower()
    flags = []
    if re.search(r"re-?pin|not yet (pinned|vendored)|unpinned|after the next pin|awaiting (the )?pin|landed upstream", s):
        flags.append("repin")
    if re.search(r"\bwaits? (for|on)\b|blocked", s):
        flags.append("waits")
    for b, pat in RULES:
        if re.match(pat + r"\b", s):
            if b == "blocked" and re.match(r"(filed|asked|pending)\b", s):
                # filed or asked upstream, not yet answered: in flight
                return "progress", flags + ["filed"]
            return b, flags
    for b, pat in RULES:
        if re.search(r"\b" + pat + r"\b", s):
            return b, flags
    return "unknown", flags
