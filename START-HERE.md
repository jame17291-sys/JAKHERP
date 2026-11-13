# JAKH: start here on any laptop or with any AI

Current handover: **13 November 2026**. Canonical private repository:
[**jame17291-sys/JAKHERP**](https://github.com/jame17291-sys/JAKHERP).
The old `JameelKhab/JAKH` repository is a historical fallback. The public `jakh.net`
repository is not the place to publish private ERP code.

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

The last owner-observed live public ERP is **R25**, not the latest `main`:

- App `jakh-demo-r25-live`, source `907265e1b1f37f6ab0d7122ccca6fd403b498ffb`.
- Image `sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408`.
- Completed receipt: `public-r25-live-fa9dde4515a2`; tracked receipt at
  `handover/interior-r25-2026-11-11/hosted-r25-receipt.json`.
- Latest owner storage inventory: **2.5 GB free / 92% used** on a 29 GB disk.
  The 3 GiB recovery guard is not satisfied. Re-observe before any operation.

Read `deploy/CURRENT-RELEASE.md` newest dated entries first. Older headings are
historical, even when they say “current” or “awaiting publication.” Nothing in this
handover performs a cutover. Website/OPS/DB/PDF dependencies must be preserved.

Pending source already on `main`:

1. Table wrapping/visibility correction: `a1a76219e11dbf47fba43cb00698c4c3f9b772a8`.
2. Budget evidence, material approval, receipt quality and lot/serial installation:
   `439d1b0ec1b4b8b989d16e0428aba9c8524b9b4a`; read the material lifecycle and R27 handovers.
3. External supplier/consultant workflows and unified revocation:
   `3f99c82a64081d90304908400059f177742ccdd3`; read `handover/external-portals-2026-11-12/`.
   Existing external project/contact grants require explicit review; no automatic
   grant backfill was added.
4. Shared Implementation & Data Centre, Excel/MCP history and row corrections:
   `10a515a98e5e408d74353962cc66a6c82eeb7e51`; read `handover/data-centre-2026-11-13/`.
   The full-owner catalogue has 10 ready workbook entries, 4 specialist routes,
   74 guided datasets and 82 controlled/generated paths. These are not all complete
   Excel templates. The UI labels the distinction.

**Next release requires a new guarded exact-parent transport including all pending
files. Old R23–R27 commands cannot deploy the full current product.** Recover space
only after reference checks, archival and cloud readback; do not blindly prune
rollback images, PDF images, database volumes or release directories. Rehearse on
an isolated matched copy, preserve original data/users/customisations, check EN/AR
and role journeys, PDFs, performance, backup/reset restore and rollback, then obtain
fresh hosted browser evidence. A successful source test is not deployment evidence.
Direct agent SSH was rejected by automatic approval review in the prior session;
owner-run Cloud Shell execution was used. Do not bypass that restriction.

The new combined R28 transport is being verified in
[`handover/combined-product-r28-2026-11-13/`](handover/combined-product-r28-2026-11-13/).
It includes all four pending areas above and archives only the six proven unused
failed rehearsal copies before the unchanged capacity guard. The owner reconfirmed
R25 and 2.4 GB free on 13 November; no GCP capacity increase has been made.
This preparation is not a hosted deployment receipt.
The first owner attempt (`5fddb1c`) stopped during configuration before cleanup
because a verification script was missing from the bundle. Its transport is now
corrected and tested from an extracted archive. Use the corrected pinned R28
command; do not rerun the old one. Application code and guards are unchanged.
The second attempt (`c7da55e`, unit ending `20261113T112751`) completed the
cloud-verified retired-copy cleanup but stopped during isolated menu comparison,
before live cutover. A numeric-ID versus XML-ID defect in that check is corrected
and natively reproduced/tested. Review the saved host additions/removals before
retrying; neither earlier R28 command is an accepted live release. See the combined
handover's newest failure/correction section. Do not repeat cleanup manually.
The owner subsequently confirmed no removed menus for all 38 users. The extra
existing shortcut is Contract administration's section heading; R28 now permits
its appearance only with one of its two approved new supplier children, while
preserving every original business action. R25 remains running, with 3.5 GB free.
Use the next corrected pinned command after its validation, not either failed one.
The subsequent `e5e505b` attempt passed menu preservation but stopped in isolated
Data Centre acceptance. Core 20.0.2.29.0 now filters adapter entries by actual
native model-read rights. Root had 2,856,214,528 bytes free; only the older failed
R28 `ac386edac69f` disposable copies are added to verified archival recovery.
The newer `09a6c4d3c6d5` evidence and live R25 remain protected. R28 is still pending.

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
> The confirmed hosted parent is R25; current main also contains pending visibility,
> material lifecycle, external portal and Data Centre work. Do not run an old release
> command against main or reset an existing database. Rebuild tools from pinned sources;
> do not depend on original laptop paths or previous chat. Use isolated synthetic tests,
> preserve native permissions/financial facts, and record actual evidence. Keep all
> secrets, backups and keys outside Git/chat. Publish reviewed source to the private
> repository after the publication guard; update this handover whenever state changes.

This index, the reviewed source and dated evidence are the continuation context.
Chat histories and generated test caches are not required application dependencies.
