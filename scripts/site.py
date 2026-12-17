#!/usr/bin/env python3
"""Build the live dashboard into pages/ (not tracked; scripts/publish.sh
makes it the gh-pages branch).

    .venv/bin/python scripts/site.py

Writes pages/index.html (a copy of site/index.html), pages/asks.json
(every ask joined with X_eTaL's ledger and data/asks.toml, as
docs/asks.md shows them) and pages/decisions.json. The page itself does
the sorting and filtering in the browser; nothing here is computed twice.
"""
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import report  # noqa: E402

OUT = ROOT / "pages"


def file_url(cfg, path):
    branch = cfg.get("branch") or "HEAD"
    return f'https://github.com/{cfg["gh"]}/blob/{branch}/{path}'


def rows(snap, seen, repos):
    out = []
    for a in snap["asks"]:
        if a["bucket"] == "offer":
            continue
        v = a.get("verdict") or {}
        led = a.get("ledger")
        cfg = repos.get(a["repo"], {})
        out.append({
            "stage": report.stage(a), "verdict": report.verdict_of(a) or "within",
            "asker": a["repo"], "target": a["target"], "id": a["id"],
            "kind": (a["kind"] or "").split(" ")[0] or "-",
            "ask": a["ask"], "status": a["status"], "bucket": a["bucket"],
            "upstream": f'{led["id"]}: {led["state"]}' if led else "",
            "disagree": report.verdict(a), "seen": seen.get(report.key(a), ""),
            "by": v.get("by", ""), "reason": v.get("reason", ""),
            "instead": v.get("instead", ""), "plan": v.get("plan", ""),
            "note": v.get("note", ""), "landed": v.get("landed", ""), "needed_by": a.get("needed_by", ""),
            "workaround": a.get("workaround", ""), "theme": a.get("theme", ""),
            "url": file_url(cfg, a["file"]) if cfg else "", "file": a["file"],
        })
    return out


def main():
    snap, hist, _feats, decs = report.load()
    report.match_ledger(snap)
    report.attach_pins(snap, hist)
    report.attach_verdicts(snap)
    seen = report.first_seen(hist)
    repos = {r["name"]: r for r in tomllib.load(open(ROOT / "repos.toml", "rb"))["repo"]}
    head = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%h %cs"],
                          capture_output=True, text=True).stdout.strip()
    OUT.mkdir(exist_ok=True)
    data = {"mirrored_at": snap["mirrored_at"], "built_from": head,
            "policies": snap["policies"], "asks": rows(snap, seen, repos)}
    (OUT / "asks.json").write_text(json.dumps(data, ensure_ascii=False))
    (OUT / "decisions.json").write_text(json.dumps(decs.get("decision", []), ensure_ascii=False))
    shutil.copy(ROOT / "site/index.html", OUT / "index.html")
    shutil.copy(ROOT / "docs/dag.svg", OUT / "dag.svg")
    (OUT / ".nojekyll").write_text("")
    print(f'wrote pages/ ({len(data["asks"])} asks, {len(decs.get("decision", []))} decisions)')


if __name__ == "__main__":
    main()
