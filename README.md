# X_eTaL-overview

Planning and coordination across the
[X_eTaL](https://github.com/softwarewrighter/X_eTaL) family: the
language and the 30-odd repositories that build on it (libraries,
extensions, domain libraries, and the programs that dogfood them all).
This repository holds no X_eTaL code. It tracks what each repository
*asks* of the ones upstream of it, whether each ask is blocked, in
progress, completed or declined, and what every repository should do
next. It also queues the decisions only the user can make.

## Where to look

**Live dashboard:** <https://softwarewrighter.github.io/X_eTaL-overview/>,
every ask as a spreadsheet with colored cells: sort by any column, filter
by stage, verdict, asker, repository asked, kind, X_eTaL's ledger or
disagreement, search the text, click a count in the totals to filter by
it, and share a view by its address. It also shows the open and answered
decisions and the policy.

![The X_eTaL family: who pins whom, X_eTaL at the root](docs/dag.svg)

The family as a graph, X_eTaL at the root: an arrow from A to B means A
pins a commit of B (a dotted gray arrow: A asks B for something but pins
no commit of it; a dashed red one: a pin being dropped to break a cycle).
Rows are drawn by the longest chain of pins from X_eTaL; repositories with
no pin file sit in the band at the bottom. Repositories outside
softwarewrighter show their owner (hardwarewrighter, sw-ml-study). Each box
links to its repository and each arrow's tooltip gives the pinned commit
and how far behind it is. `scripts/dag.py` draws it (from `report.py`);
the dashboard's Graph tab shows the same picture.

| Page | What it shows |
| ---- | ------------- |
| [docs/asks.md](docs/asks.md) | The asks ledger: every ask's stage (asked, planned, implemented, closed, declined) and your verdict (approved, declined, declined by your policy, your call), with the policy that keeps the language small |
| [docs/stale.md](docs/stale.md) | Repositories with no commit for a week that still have open asks, and the asks to address in order: who re-pins, then what X_eTaL changes, then what the other siblings change |
| [docs/model-lab-design.md](docs/model-lab-design.md) | A proposed browser app that assembles, fine-tunes, repairs and tests small models from the ML repositories' parts, runs batches of variants and compares them; where it lives is D-MODEL-LAB-HOME |
| [docs/status.md](docs/status.md) | Every open ask, 🔴 blocked · 🟡 in progress · 🟢 completed · 🔵 declined, by the repository asked; who asks whom; where an asker's file and X_eTaL's ledger disagree |
| [docs/features.md](docs/features.md) | The asks grouped into features, each planned, in progress or finished |
| [docs/decisions.md](docs/decisions.md) | Questions for the user, with context, options and a recommendation |
| [docs/actions/](docs/actions/README.md) | One page per repository: re-pins, asks files to fix, asks to take |
| [docs/history.md](docs/history.md) | Asks opened and closed per week, re-pins, X_eTaL's ledger over time |
| [docs/finished.md](docs/finished.md) | Completed and declined asks |
| [docs/repos.md](docs/repos.md) | The dependency graph (drawn in [docs/dag.svg](docs/dag.svg)), pins and how far behind they are, sagas |
| [docs/process.md](docs/process.md) | The asks process: file format, the extension ladder, declining, the loop |

## Refreshing

```bash
uv venv
.venv/bin/python scripts/discover.py  # repositories missing from repos.toml
scripts/mirror.sh      # bare mirrors of every repo, from GitHub (SSH)
MIRROR_URL=https://github.com/ scripts/mirror.sh   # the same over HTTPS
.venv/bin/python scripts/collect.py   # data/snapshot.json, data/history.json
.venv/bin/python scripts/report.py    # docs/
.venv/bin/python scripts/site.py      # the dashboard into pages/ (not tracked)
scripts/publish.sh     # pages/ as the gh-pages branch, from a clean, pushed main
```

The pages are generated. To change them, edit `repos.toml` (the
repositories), `data/features.toml` (feature groups),
`data/decisions.toml` (questions for the user), `data/asks.toml` (the
user's verdict on asks, the policy, where each is coordinated), or the
siblings' own
asks files.

## License

MIT; see [LICENSE](LICENSE) and [COPYRIGHT](COPYRIGHT).
