# Saga: coordination (X_eTaL-overview)

Goal: every ask across the X_eTaL family is satisfied or declined with a
documented reason, and the user can see the whole state at a glance.

1. bootstrap: registry (repos.toml), mirrors, collector, report pages,
   process doc, decisions queue. First analysis of all 33 repositories.
2. triage-xetal-disagreements: walk docs/status.md "Disagreements" (asker
   vs X_eTaL's ledger); for each, the action (re-pin, mark landed, mark
   declined, take upstream) into the asker's actions page; improve the
   ledger matching (positional ids for X_eTaL-demos and -games).
3. triage-inbound: for every upstream without an inbound ledger
   (libraries, extensions, ML, gpu, graphics, tensors, FBP, ...), each
   open ask's rung on the extension ladder and a recommendation:
   take, redirect, decline. Questions go to data/decisions.toml.
4. features-curation: empty the Unsorted group; one feature per real
   capability, with its phase and gating asks.
5. decisions-round: walk docs/decisions.md with the user; record answers
   here and where they govern.
6. outreach: each sibling's agent gets its docs/actions page as a step
   (asks files normalized: ids, status words; prose asks into tables).
7. history-changes: add CHANGES.md timelines (feat/fix per week, per
   repository) and ask lifetimes (open to landed) to docs/history.md.
8. refresh-automation: a scheduled mirror/collect/report run that
   commits the pages, and a check that fails on a new unparsed asks file.
