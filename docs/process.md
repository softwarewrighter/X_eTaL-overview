# The asks process across the X_eTaL family

How a repository asks another for something, how the ask is answered,
and how this repository keeps the whole picture. Normative for every
sibling; X_eTaL's own inbound ledger (`docs/asks.toml`) is the model.

## 1. Where asks live

- An asker files its asks in `docs/<target>-asks.md`, one file per
  repository asked: `xetal-asks.md` for X_eTaL, `xetal-libraries-asks.md`
  for X_eTaL-libraries, and so on. A mixed file (`docs/asks.md`) gives
  each id a prefix naming the target and says which prefix is which.
- The asker never changes the upstream repository. It uses the
  workaround it names, and removes the workaround when the ask lands at
  its pin (`*_COMMIT` files).
- Each asks file is one table:

  | # | Status | Kind | Ask | Needed by | Workaround |
  | - | ------ | ---- | --- | --------- | ---------- |
  | X1 | not yet taken | feature | what, with a minimal repro | which code | what is used meanwhile |

  Ids are stable and never reused. Kinds: feature, bug, speed, docs,
  question, refactor. Prose sections below the table may explain an
  ask, but the table row is the record (prose-only asks and tables
  without ids are read, but flagged for normalizing).
- Status words, and their colors here:

  | Color | Bucket | Status words |
  | ----- | ------ | ------------ |
  | 🔴 | blocked | not yet taken, open, blocked, waits for X |
  | 🟡 | in progress | filed, taken, planned (name the saga or step), in progress, partly landed |
  | 🟢 | completed | landed (name the commit and the pin it arrived in) |
  | 🔵 | declined | declined (with the reason), dropped, redirected to Y |
  | ⚪ | no status | anything else: fix it |

## 2. Policy P-SMALL: keep the language small

The user, 2026-12-16: "I want to keep X_eTaL, the language,
small/simple, and fix things in libraries and/or macros and/or dynamic
C-ABI extensions (in Rust). (e.g., I do not want to add more data
types, or more advanced typing features yet)"

So: no new data types and no more advanced typing in X_eTaL for now. A
new built-in, syntax or notation in X_eTaL needs the user's approval.
Bugs, speed (a runtime change with no new syntax or type), diagnostics,
docs and tooling are within the policy and need no decision. The
overview records the policy and applies it in `data/asks.toml`: an ask
it declines is marked `policy-declined`, with the library, macro or
extension that meets the need; the user may overturn any entry.

## 2a. Before asking for a language change: the extension ladder

The base language stays small: few data types, few built-ins. An agent
climbs this ladder and asks at the lowest rung that works, saying in
the ask why each lower rung does not:

1. An existing built-in or idiom (X_eTaL's reference, docs/idioms.md).
2. A general library (X_eTaL-libraries, -data-structures, -algorithms,
   -tensors).
3. A domain library (X_eTaL-ML, -FBP, ...).
4. A macro library (`.xtlm`): macros can add notation a library cannot.
5. A Rust extension (X_eTaL-extensions, -gpu, -graphics, -fpga) or a
   host binding.
6. A runtime change with no new syntax or type (speed, tail calls).
7. A language change: new syntax, type, or built-in. Needs a
   justification of 1-6 and is decided with the user
   (docs/decisions.md, then X_eTaL's docs/lang-choices.md).

Bugs (wrong results, crashes, misleading errors) skip the ladder.

## 3. Declining and redirecting

An upstream declines an ask with a reason the asker can act on:
"belongs in library L", "a macro does it: ...", "not now: revisit when
...". A redirect names the new target; the asker moves the row to that
file under a new id and marks the old one `redirected to <repo> <id>`.
The overview flags asks an upstream declined that the asker still
calls open (docs/status.md, Disagreements).

## 4. Stages and verdicts in the overview

The overview keeps the overall status of every ask (decision D-HUB):
[asks.md](asks.md), generated from the askers' files, X_eTaL's
`docs/asks.toml` and this repository's `data/asks.toml`.

| Stage | When |
| ----- | ---- |
| asked | filed, not yet planned upstream |
| planned | taken: a saga step or queued saga names it, or it is in progress |
| implemented | landed upstream, not yet verified by the asker at its pin |
| closed | the asker re-pinned, re-ran its gates and marked it landed (for X_eTaL: at a pin dated on or after the ledger's landing; an earlier pin leaves it implemented) |
| declined | declined by the user, a policy of the user's, or the upstream |

The stage is never written by hand: it follows the asker's file and
the upstream's ledger. The verdict is the user's and is written in
`data/asks.toml`: approved, declined, policy-declined, your call (a
decision in `data/decisions.toml` waits), or nothing (within policy:
the upstream's agent plans it). An agent never records an approval or a
decline the user did not give.

## 5. The loop

1. **Ask**: the asker adds a row (🔴 not yet taken).
2. **Take**: the upstream plans it (a saga step, or a queued saga under
   `.agentrail-queue/`) and the asker marks it taken or planned (🟡).
   X_eTaL records it in `docs/asks.toml`; others have no inbound
   ledger yet (decision D-HUB).
3. **Land**: the upstream lands it and says so in its CHANGES.md and
   ledger (🟢 upstream).
4. **Re-pin**: the asker moves its pin, re-runs its gates, drops the
   workaround, and marks the row landed with the commit. Until then the
   overview shows "landed upstream: re-pin".
5. **Prune**: completed and declined rows may move to a history section
   of the asks file after a release; the overview's history is rebuilt
   from git either way.

## 6. Decisions for the user

A question only the user can answer (a language choice, a scope or
policy call) goes into this repository's `data/decisions.toml` with
context, options and a recommendation, and the ask or step that waits
names its id. The user answers there (or in a session); the agent
records the answer where it governs.
An answered decision may carry `[decision_actions.<id>]`: what each
repository does about it, shown on that repository's action page.

## 7. What this repository does

- `scripts/discover.py` finds repositories that belong in `repos.toml`
  and are missing, looking at every branch on GitHub.
- `scripts/mirror.sh` mirrors every repository in `repos.toml` from
  GitHub (local clones on any one machine may be stale).
- `scripts/collect.py` reads every asks file, pin, saga and CHANGES.md,
  now and through git history, into `data/snapshot.json` and
  `data/history.json`.
- `scripts/report.py` writes the pages: the asks ledger, status,
  finished, history, repositories, features, decisions, and one action
  page per repository.
- `docs/repos.md` and the action pages report any cycle in the pin
  graph (repositories that pin each other, directly or around a loop):
  the pins must form a DAG so that each repository can re-pin from the
  bottom up.
- For an upstream that keeps no ledger, `data/asks.toml` records the
  commit that implements an ask (`landed`); the ask reads implemented
  until the asker re-pins and marks it landed.
- Each sibling's action page lists X_eTaL's breaking changes (its
  `docs/asks.toml` notices) dated on or after the sibling's X_eTaL pin,
  with the fix to apply when it re-pins; X_eTaL's page lists ledger
  entries out of step with the user's verdicts.
- `scripts/site.py` builds the live dashboard (`site/index.html` and the
  joined data as JSON) into `pages/`, and `scripts/publish.sh` makes it
  the only commit of the `gh-pages` branch. `pages/` is never tracked
  on main. Publish after each refresh that changes the pages.
- `scripts/stale.py` (called by `report.py`) writes `docs/stale.md`:
  repositories with no commit for seven days that still have open asks,
  and one queue of the asks to address. The stale repositories re-pin
  first (upstream ones first by the pin graph), since that verifies work
  already done; then X_eTaL's asks (approved, bugs, speed, docs,
  features); then the other siblings'; then the asks waiting for the
  user. A stale repository's actions page links to it.
- `scripts/dag.py` (called by `report.py`) draws `docs/dag.svg`, the
  family as a graph with X_eTaL at the root: layered by the longest chain
  of pins, edges implied by a longer path left out, pins a decision drops
  dashed red, asks without a pin dotted, repositories with no pin file in
  a band of their own. The README, `docs/repos.md` and the dashboard's
  Graph tab show it.
- An agent starting work in a sibling reads `docs/actions/<repo>.md`
  here first.
