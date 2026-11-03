# Claude continuation — 3 November 2026

The paused work was resumed from plant-reports at `5f277a1`. S16 review fixes and S17 are implemented in source.
The full original design and critique were recovered from recorded file reads, without missing lines, in
`handover/recovered-design-2026-11-03/`. The earlier 63 workflow results remain in the 3 November continuity archive.

## What changed

- S16: received/settled advances drive recovery allocation and alerts; context-default and transition bypasses are blocked; guarantee links are audited and not copied; cancelled links remain visible; combined cover is labelled; unreadable guarantees stay out of Z09; K05 no longer hides unlinked guarantees. Thresholds retain the agreed contract-specific formula without a standard-contract claim.
- Preliminaries exports respect the search filter; demobilisation includes completed material returns and site-store stock sent out, without duplicating plant transfers.
- S17: six company-scoped native spreadsheet dashboards with Arabic, timestamps and appropriate financial/quantity access; a company-context RPC avoids the native HTTP download's default-company currency; the loading-state race has a frontend regression test.
- Schedules add project packs, plant utilisation, preliminaries and portfolio, with separate in-app snapshots calculated under each recipient's rights. Existing CVR/cash exports are preserved. Z07 usage remains deferred.
- Six new-demo plant examples use real roles and ordinary workflow actions; validated and rolled back on two fictional projects. Existing demo manifests are not reseeded. The seed now blocks external IO and suppresses automatic company enrichment.

## Verification

`verification.json` records the scope and source hashes. The full native run passed 845 tests across all 13 addons,
with zero failures/errors/skips. The closing 39 affected native tests passed after the final recovery and display fixes.
522 portable tests and 12 frontend suites passed. Browser review covered English, Arabic and phone width.

The upgrade from the seeded `746df31` baseline preserved all 1,018 pre-existing ledger rows exactly. The 41 new tables,
seeded equipment/product categories and report/security metadata are expected additions; existing transactional table
counts stayed unchanged. `upgrade-rehearsal.json` lists the changes. Private logs, credentials, raw ledger snapshots,
databases and filestores are not published.

## Continue safely

Read CLAUDE.md, AGENTS.md, deploy/RELOCATION.md and deploy/CURRENT-RELEASE.md, then docs/PLANT.md for exact measures
and limitations. Rebuild tools using the repository's CI recipe. Generated environments and test databases are laptop-local.

Nothing here was deployed to the live ERP. r15 stays pinned to its recorded release commit. The newer maintained
source requires a separately identified release, fresh host observations, matched backups, upgrade/restore evidence
and approval of any live cutover. Do not run historical release commands against this newer checkout by assumption.


## Latest local review demo (3 November, after the owner's review request)

The running local demo uses the maintained `erp/addons` checkout. All 13 installed addon versions and all six stored
dashboard templates were checked against implementation commit `d8cb4b8` and match. The six plant workflow examples
were then appended to the existing fictional demonstration company through their ordinary role-controlled actions.
No full reseed, reset or overwrite of practice records was performed. All 1,018 original ledger rows were preserved;
the confirmed example hire added one expected commitment fact. An immediate repeat check found the six examples
already present and made no duplicate entries. See `local-demo-verification.json`.

The local-only feature marker is `jakh.local_demo.plant_examples.20261103`. Keep it with the local database; do not
blindly rerun the bare plant-example helper against an existing demo. New sales demo installations receive these
examples from the maintained seed automatically. Existing demo manifests remain unchanged.

The review entry point is `http://127.0.0.1:10330/jakh/home`; the server is local, with cron disabled. The local
database and private configuration remain outside Git. The explicitly deferred plan items remain deferred; this
update makes the implemented S16/S17 work and sample records available for review, without a live deployment.
