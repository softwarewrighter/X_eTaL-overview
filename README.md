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

| Page | What it shows |
| ---- | ------------- |
| [docs/asks.md](docs/asks.md) | The asks ledger: every ask's stage (asked, planned, implemented, closed, declined) and your verdict (approved, declined, declined by your policy, your call), with the policy that keeps the language small |
| [docs/status.md](docs/status.md) | Every open ask, 🔴 blocked · 🟡 in progress · 🟢 completed · 🔵 declined, by the repository asked; who asks whom; where an asker's file and X_eTaL's ledger disagree |
| [docs/features.md](docs/features.md) | The asks grouped into features, each planned, in progress or finished |
| [docs/decisions.md](docs/decisions.md) | Questions for the user, with context, options and a recommendation |
| [docs/actions/](docs/actions/README.md) | One page per repository: re-pins, asks files to fix, asks to take |
| [docs/history.md](docs/history.md) | Asks opened and closed per week, re-pins, X_eTaL's ledger over time |
| [docs/finished.md](docs/finished.md) | Completed and declined asks |
| [docs/repos.md](docs/repos.md) | The dependency graph, pins and how far behind they are, sagas |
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
