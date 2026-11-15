# JAKH: start here on any laptop or with any AI

Current handover: **14 November 2026**. Canonical private repository:
[**jame17291-sys/JAKHERP**](https://github.com/jame17291-sys/JAKHERP).
The old `JameelKhab/JAKH` repository is a historical fallback. The public `jakh.net`
repository is not the place to publish private ERP code.

Current accepted deployment is **R34** on branch `work/demo-readiness-2026-11-14`.
Read [the report coverage handover](handover/demo-report-coverage-2026-11-14/README.md).
The owner confirmed successful rollout and a running R31 container; all sixteen
previously empty report entries passed targeted live browser rechecks. Do not rerun
R30 or R31. Main remains R29 pending deliberate combined release promotion;
exhaustive business-state acceptance remains incomplete.

**Speed, load and dead-code review (15 November 2026), source only, not deployed:** read
[the performance review](handover/performance-review-2026-11-15/README.md). The Reports hub
dropped from ~160 to 25 SQL queries per load, the home dashboard, cash projection and
Designer shortcuts were batched, unused AI helpers and CSS were removed, and the gateway
cookie/CDN-cache and worker-capacity recommendations are listed. It ships only with a future
owner-run guarded release.

**Previous R32 deployment:** image `sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`,
actual deployed source `e3eb49c41696c723445b196ea2a4fc66345f1498`, receipt
`public-r32-live-838deb5877cd`. Backup/restore gates passed, both timers are active,
and R31 rollback is retained. Later prepared icon/topbar changes must not be
assumed deployed. Read the [cleanup recovery observation](handover/server-cleanup-2026-11-14/r32-protected-recovery-observed.json).
Do not rerun the R32 deployment; exhaustive browser acceptance remains incomplete.

**Owner-confirmed R33 deployment completed successfully:** source
`efc050280f445bc0a6cac204b7aba50c58413d7f`, receipt folder
`public-r33-live-5b913aafe806`, service exit 0 at 01:18:49 Dubai on 15 November.
Backup/restore gates passed and R32 rollback is retained. The journal tail does
not supply the full image or fresh container inspection; exhaustive browser
acceptance remains incomplete. Read the [completion observation](handover/server-cleanup-2026-11-14/r33-completion-observed.json).
Do not rerun R33. The next cleanup must use the revised progress/R33-aware tool.

**R35 recording-settings correction is prepared on exact R34, not deployed:** clear
actual readiness messages, an explicit public-demo recording restriction, readable full
width/responsive layout, attached checkbox labels and expandable hosting details, in
English and Arabic (`jakh_meeting 20.0.1.0.2`). Consent/readiness/demo gates are
unchanged. Release commit `3ec454ba934d1cb8889095a22eba11ec0f92fbf4` (the R33-based
`9de4148` is superseded and must not run). Read the
[recording settings handover](handover/recording-settings-r35-2026-11-15/README.md) for
the owner command and its re-target verification (native jakh_meeting tests and the
R32-R35 acceptance chain on a synthetic database; Arabic Python strings now load).
Do not run it concurrently with cleanup. No agent deployment or live acceptance is claimed.

**R36 read-only Apps page is prepared on R35, not deployed — run R35 first:** the
hidden `/jakh/apps` page no longer lists paid vendor placeholders or shows vendor
pricing/store links, marketing descriptions or Activate/Upgrade/Uninstall buttons; Module
Info and author attribution stay (`jakh_branding 20.0.1.20.0`). Release commit
`cdb9e2e5981384c7accadc0d1da4eb9523b168c4`; read [the R36 handover](handover/apps-cleanup-r36-2026-11-15/README.md).
It accepts only exact R35 (source `3ec454b`) and refuses to run on R34.

**R37 consultant and supplier portal corrections are prepared on R36, not deployed — ON HOLD:
R35 was re-cut (`b3e8bd0`, branch `work/r35-compact-build-2026-11-15`); re-target R36, then
regenerate R37, before running anything after R35:** a viewer-level subcontractor contact can no longer submit payment
applications, portal tables no longer break words letter by letter on a phone (seen on live in
Arabic), the subcontract upload states the real file rules with its own error, and inspection
decisions made in View as are marked (`jakh_portal 20.0.3.0.3`). Release commit
`7c41fd50a8546c07fe34e63bdf21e661b549c5dc`; read [the portals review](handover/portals-review-2026-11-15/README.md),
which also lists two owner decisions: the live View-as Subcontractor persona has no project
grant (empty page) and the live demo has no RFIs, submittals or shared NCRs for the Consultant.

**Owner-run R34 is live (15 November 2026):** every addon shows a JAKH icon instead of
Odoo's vendor app artwork in the Apps list, module pages, activity menu and Discuss
notifications (`jakh_branding 20.0.1.19.0`). Source `1f44955818ba21a70afeee5123b52171a2691c46`,
image `sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c`, receipt
`public-r34-live-b2878fd6fc45`, release `jakh-demo-20261115-r34`; backup/reset restores
verified, timers active, R33 rollback retained. Read-only live rechecks passed. Read
[the R34 handover](handover/app-icons-r34-2026-11-15/README.md). Do not rerun R34.
R33 live rechecks are in [its handover](handover/module-icons-r33-2026-11-15/README.md).
R35 is now re-targeted to this exact R34 (see above). Never run a release
concurrently with cleanup.

The owner-confirmed R31 rehearsal cleanup removed ten unused local copies and
recovered 4.70 GB; its receipt measured 12.02 GB free. The ten temporary offsite
archives (1.07 GB) have also been removed from live storage, with bucket settings
and essential backups unchanged. Seven-day soft deletion still applies.
Read [the cleanup handover](handover/server-cleanup-2026-11-14/README.md).
Do not rerun either completed cleanup or use old cleanup commands.

The owner confirms all three scoped offsite cleanup phases completed. The latest
phase removed **49 superseded files / 8.26 GB**, checking 25 protected recovery
objects and leaving bucket settings unchanged. Do not rerun any completed cleanup.
[Exact final result](handover/server-cleanup-2026-11-14/superseded-export-live-result.json).

Live cloud storage is now **10.46 GB in 361 objects**, including **5.48 GB under
release-recovery**. Across the three phases, 18.83 GB was removed from live object
storage; seven-day soft deletion still applies. This excludes noncurrent and
soft-deleted versions. R33 recovery/backup additions explain why the final live
total exceeds the older 9.08 GB projection. Original/historical recovery,
operational retention and remaining VM artifacts still need dependency review;
overall storage minimization is not yet certified complete. The recording-settings
R35 fix is still pending after R34; do not run its old R33-based command.

Standing owner storage requirement: keep cloud storage minimal even with spare
capacity. Retired rehearsal archives are temporary safety copies, not permanent
assets. Follow the [priority and retention boundaries](handover/server-cleanup-2026-11-14/README.md#owner-storage-priority--standing-instruction);
verify live bucket rules and cleanup receipts before claiming this is enforced.

## Recover the source first

Sign in to GitHub using an account with access to this private repository, then:

```sh
git clone https://github.com/jame17291-sys/JAKHERP.git
cd JAKHERP
git switch main
git status --short
git log -1 --oneline
python3 -B scripts/verify_publish_tree.py --root . --json
```

The publication check needs only Python's standard library. It checks source, not
Git history, running services, backups or production acceptance. Do not put a token
in the clone URL. No original laptop path, Codex account, Claude memory, old virtual
environment or earlier chat is required to understand or continue the project.
GitHub and Google/Apple accounts still need their own access/recovery methods;
keep those outside this laptop and outside the repository.

| What you need | Where it is |
|---|---|
| Full maintained ERP (13 addons), schema, workflows, templates and tests | `addons/`, `scripts/`, `tests/`, `requirements/` on `main` |
| Marketing website, its build inputs and enquiry service | `website/`; read `website/AGENTS.md` |
| JAKH's own CRM / OPS sales application | `crm/`; read `deploy/CRM-RUNBOOK.md` |
| Public routing and generation | `gateway/` |
| Reproducible builds, pinned engine and dependencies, CI recipes | `vendor.lock.json`, `deploy/`, `.github/workflows/quality.yml`, `docs/CLEAN-RUNTIME.md` |
| Historical branches / old public-site source | `git fetch origin`; list `git branch -r`. The old website is on `archive/jakh-net-2026-09` |
| Earlier designs, critiques, notes, screenshots and acceptance history | `handover/`; see `handover/laptop-archive-2026-11-12/README.md` |
| Latest Data Centre browser evidence and continuity inventory | `handover/continuity-2026-11-13/` |
| Historical walkthrough videos, example CVR, captions and review pack | [Private demo media archive](https://github.com/jame17291-sys/JAKHERP/releases/tag/archive-demo-media-2026-11-13); checksum/readback receipt in the continuity folder |
| Exact official Odoo/PostgreSQL archives if upstream links disappear | [Private vendor rebuild inputs](https://github.com/jame17291-sys/JAKHERP/releases/tag/vendor-rebuild-inputs-2026-11-13); verify against `vendor.lock.json` before extraction |

Release assets require GitHub authentication and are separate from `git clone`.
Download them through the signed-in Release page, or an authenticated GitHub CLI.
Preserve original licenses and notices. Recreate Python, Node, PostgreSQL and native
compiler tools for the new OS; do not copy an old Mac environment to Linux/Windows.
The CI workflow is the detailed executable environment recipe. Follow
[RELOCATION](deploy/RELOCATION.md) for fresh customer installation and private state
transfer. Use a new, explicitly marked synthetic target for native tests.

## Current source and live state are different

The preceding owner-confirmed R30 release completed on 14 November at 12:14:43 UTC:

- Source `47a7c9edef7e3bbf359be5c18308b2a7182ad304`, image
  `sha256:948df81fd23f49178d44c747f6af4bdd5c24fa18007b76142d0569681e5b44fb`.
- Exact successful unit `jakh-demo-readiness-20261114T114632.service`, receipt
  `public-r30-live-0fc79938e308`, release `jakh-demo-20261114-r30`.
- Seven demo phases applied; replay verifies 141 record groups across 68 models.
  Fresh full-product customer initialization/restore passed without fictional
  business data. Preservation, PDFs, timing, backup/reset restores and timers passed.
- [Sanitized host evidence](handover/demo-readiness-2026-11-14/live-host-acceptance.json).
  The owner signed in and the live audit resumed; sixteen report-data gaps need
  the prepared R31 correction and live recheck. Do not claim all screens/buttons certified.

The preceding accepted parent was **R29**, completed on 13 November UTC / 14 November Dubai:

- Exact app `jakh-demo-r29-live`, source `9f571e7ec0cbecdcdff913309d14bc224881892e`,
  image `sha256:72220e724abf8d455a3386cf2f814a6d6cdb650256210c3fa6f55b09bc228362`.
  Owner confirmed running on 14 November; 12 GB free on the current disk.
- Owner journal: `jakh-browser-review-20261113T201618.service` deactivated
  successfully; receipt `public-r29-live-138663fff911`.
- The receipt reports 2,102 compiled bilingual views, 938 unique button bindings,
  valid Settings initial choices and timesheet WBS SQL reads. Preservation,
  PDF, performance and backup/restore guards passed. Browser acceptance and
  business-button execution remain incomplete; no demo enrichment was applied.
- The exact preceding accepted R28 remains the baseline recorded below:

- App `jakh-demo-r28-live`, source `36e156ac9feb4495b92d63942079be89209be8a5`.
- Image `sha256:a77ef04db8d2d213de18e7a511ec941d0f7265247b1e6f4dcb5ea0ad6583f9e5`.
- Completed receipt `public-r28-live-d58d8dc10816`; owner reported passed guards,
  preserved original data/menus for 38 internal users, PDFs, backup/reset restores
  and retained rollback. Browser acceptance was explicitly incomplete.
- R28 includes shared table visibility, budget/material lifecycle, supplier and
  consultant workflows, and Implementation & Data Centre. Older pending-release
  descriptions below other historical headings are superseded by this observation.
- At 19:42:09 UTC the owner observed a 38G filesystem with 13G free, active
  cloudflared and freshly restarted services after a transient Cloudflare 1033.
  The cause of that restart was not established. No R29 cleanup/resize is planned.

**R29 was superseded by the owner-confirmed R30 rollout above.** Its
[handover and audit](handover/browser-review-r29-2026-11-14/README.md) include 441
recorded live checks, two shared defects affecting 19 live entry points, and 19
passing browser rechecks in the corrected isolated customer. The fixes add the
missing WBS dimension to native timesheet analytics and make blank stored AI
choices safe to load in Settings without enabling AI or changing configuration.

R29 uses `deploy/release/run_public_browser_review.sh` from its full published
commit, targeting the exact accepted R28. It overlays only four application files,
keeps all recovery/preservation/RTL/PDF/performance/backup gates and preserves
R28's now-existing material, portal and import histories. No demo reseeding or
external grant backfill. Do not use earlier R23–R28 commands against current main.
The correction has 940 native tests, 826 portable tests (no skips), frontend
regressions, assembled acceptance on two synthetic targets and actual browser
rechecks. None of these is a live R29 deployment receipt or exhaustive all-state
transaction certification. Kiosk/onboarding and arbitrary consequential live
posting/payment controls were not executed.

Read `deploy/CURRENT-RELEASE.md` newest dated entries first. Direct agent SSH was
blocked by automatic approval review; use owner-run Cloud Shell rather than
bypassing that restriction. Preserve the 30 GB capacity objective as a separate
infrastructure task; do not purge live volumes, shared PDF images or rollback.

## Permanent product decisions

- Demo and customer subscriptions use the same accepted application code, full
  module inventory and reusable feature defaults. New customers start empty of
  fictitious business records (`--without-demo`), then implementation populates them.
  Never clone and scrub the public demo as a customer starting point.
- Native role/company/project restrictions, approvals, posting, payments and audit
  remain authoritative. External portal users see only explicitly granted scope.
- Keep English/Arabic, real RTL, readable full values, compact forms, clear navigation,
  direct linked-document shortcuts and prominent actionable warnings. Red indicates
  a defined adverse condition (for example negative remaining budget), not every
  negative accounting number. Check reusable layouts across modules, not one screenshot.
- Budget provenance must identify products, quantities, approved studies/revisions,
  rates and waste allowances. Material receipt, consumption, installation, rejection,
  replacement and scrap retain traceability and actual native stock/accounting controls.
- One Implementation & Data Centre reuses existing reviewed engines. Ordinary entry
  stays available. Preview, corrections, review, atomic imports and access checks are
  mandatory. Generated approvals/accounting results are not bulk data-entry templates.
- No claim of perfect MCP, all-browser/provider acceptance, all-screen Excel coverage,
  zero future bugs, tax/localisation compliance or production acceptance without evidence.

## Private recovery is separate from code

Current live records, attachments and secrets live on the hosted VM and its private
backup system, not in GitHub. Use `deploy/RELOCATION.md`, `deploy/CRM-RUNBOOK.md`,
`deploy/offsite/jakh_backup.py` and the latest accepted release receipt. Confirm a
fresh matched backup and offsite restore before recovery or cutover. Prior restore
receipts are dated evidence, not proof today's scheduled backup succeeded.

The old laptop's 8-file private recovery directory was sealed on 13 November into
an authenticated encrypted ZIP (2,185,535,669 bytes). Its checksum and status are in
`handover/continuity-2026-11-13/private-backup-status.json`. The owner elected to upload
it manually after discovering iCloud Drive is disabled by a management profile.
**Off-laptop upload is not verified.** It is a historical recovery set, not a fresh
backup of today's live ERP/CRM. Archive and key are never in GitHub.

Restore on another trusted computer after obtaining the encrypted archive and its
separately saved key, and installing the pinned environment's `cryptography` dependency:

```sh
python -B scripts/recovery_archive.py open \
  --source /private/path/JAKH-private-recovery-2026-11-13.zip.aes \
  --key-file /separate/private/path/recovery.key \
  --output /new/private/path/recovery.zip
```

Use new output paths. Authentication failure removes partial plaintext; existing files
are never overwritten. Review the ZIP's `RECOVERY-MANIFEST.json` and contents before
extracting privately. Restored old databases/binaries are not a live recovery command;
restore into an isolated compatible destination and reconcile before use. Losing both
the key and its separate secure copy makes the encrypted archive unrecoverable.

## Resume with another AI

Paste this after opening the new checkout:

> Continue JAKH from this checkout of private `jame17291-sys/JAKHERP`. Read
> `START-HERE.md`, `AGENTS.md`, `CLAUDE.md`, the newest entries in
> `deploy/CURRENT-RELEASE.md`, the pending source handovers and requirements registers.
> First inspect Git status and destination environment. Preserve unrelated work.
> Distinguish implemented source, tested source, deployed release and customer acceptance.
> The owner-confirmed hosted release is R29, receipt public-r29-live-138663fff911;
> current work concerns demo population, feature defaults and presentation coverage.
> Read the R29 Settings/timesheet correction and audit handover. Do not run an old release
> command against main or reset an existing database. Rebuild tools from pinned sources;
> do not depend on original laptop paths or previous chat. Use isolated synthetic tests,
> preserve native permissions/financial facts, and record actual evidence. Keep all
> secrets, backups and keys outside Git/chat. Publish reviewed source to the private
> repository after the publication guard; update this handover whenever state changes.

This index, the reviewed source and dated evidence are the continuation context.
Chat histories and generated test caches are not required application dependencies.
