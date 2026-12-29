## Old release scripts removed — 29 December 2026

The one-time scripts of the R19–R45 demo releases, their server clean-ups and the role-centre image
(`deploy/release/run_public_*`, `update_public_*`, `deploy/cleanup/*`, `deploy/role-centre/`, their tests and
copies) were removed on 29 December 2026 at the owner's request: each had already run or been replaced by
`deploy/release/run_demo_release.sh`. Older notes still name them; Git history keeps them. Never run them again.

## Current cross-device handover — 13 November 2026

Read `START-HERE.md` first, then the instructions below. It is the current navigation
index for any developer or AI; historical handovers retain their original dates.

## Combined R28 preparation — 13 November 2026

All pending visibility, material, external portal and Data Centre source is covered
by `run_public_combined_product.sh` and its exact-R25 controller. Read
`handover/combined-product-r28-2026-11-13/README.md` and `verification.json`.
The latest catalogue correction is shared core 20.0.2.29.0. All 937 native tests
passed, plus 11 final Data Centre role tests in EN/AR and 817 portable tests.
The latest broad acceptance failure and exact retired-copy recovery are documented
in the combined handover; R25 remains the last owner-confirmed live release.
Hosted build/rehearsal/rollout and browser acceptance remain pending. Only exact
superseded failed rehearsal copies may be archived/cloud-readback verified before
deletion; latest diagnostic evidence and rollback remain. The 30 GB boot disk stays
unchanged. No external grant backfill or demo reseed.
Older R26/R27 commands do not include all pending product work.

## Implementation & Data Centre source candidate — 13 November 2026

Shared core/migration/MCP library and reviewed import history are implemented.
Read `handover/data-centre-2026-11-13/README.md`. Not deployed; R25 remains the last
owner-confirmed live release. New exact-parent transport and capacity recovery are required.

## External portals source candidate — 12 November 2026

Portal 20.0.3.0.0 implements supplier responses/availability, reviewed draft bills and payment advice,
explicit supplier/subcontractor project grants, unified native document/token/file revocation,
consultant receipt/installation inspections and actionable conditional approvals/resubmissions.
Read `handover/external-portals-2026-11-12/README.md` and `verification.json`.
It is NOT deployed. Existing subcontract grant backfill was rejected by automatic approval review
and was not added. Review/grant each existing external contact explicitly before a new guarded
rollout; never deploy these files using an older R23–R27 transport. No live identities changed.

## Combined R27 deployment prepared — 12 November 2026

The owner confirms the pending R26 command was not run and authorizes a combined
R26 visibility + material lifecycle rollout from exact accepted R25. Use only the
new pinned `deploy/release/run_public_material_lifecycle.sh` command; do not run
R26 separately first. See `handover/material-release-r27-2026-11-12/README.md`.
The source/transport are prepared; no hosted R27 execution/receipt exists yet.

## Material lifecycle source candidate — 12 November 2026

Operations 20.0.6.24.0 adds opt-in budget provenance, approved quantity/location
plans, receipt quality release, lot/serial installation and immutable inspection /
replacement history. See `handover/material-lifecycle-2026-11-12/README.md` and
`requirements/material-lifecycle.json`. It is **not deployed**. Local native,
portable and scoped bilingual browser evidence is recorded with that handover.
A new guarded transport and fresh hosted identity/rehearsal are required; the
historical R24/R25/R26 commands do not deploy these new models and menus.
The confirmed live R25 and pending R26 facts below remain unchanged.

## Live R25 confirmed; R26 text visibility correction pending — 11 November 2026

Owner-run R25 passed from `907265e1b1f37f6ab0d7122ccca6fd403b498ffb`,
image `sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408`,
app `jakh-demo-r25-live`, receipt `public-r25-live-fa9dde4515a2`.
See `handover/interior-r25-2026-11-11/hosted-r25-receipt.json`.
406 visible window actions compiled in EN/AR, 38-user scope preserved, PDF,
performance and backup/nightly-restore gates passed. Browser acceptance remains
partial. **Do not rerun R25.**

The owner subsequently found mobilisation task text painting over the next column.
R26 corrects the shared descriptive-cell wrapping and action-header sizing; only
the branding manifest and interior stylesheet change at runtime. Its new guarded
entry point is `deploy/release/run_public_table_visibility.sh`, exact R25 only.
Read `handover/table-visibility-r26-2026-11-11/README.md`. It is not deployed until
its owner-run receipt and fresh browser checks arrive. Direct SSH is owner-run.
Older candidate/status entries below retain their original dates and are superseded.

# JAKH ERP — continuation instructions

## R25 interior candidate — 11 November 2026

Read `handover/interior-r25-2026-11-11/README.md` and verification.json. The
reviewed interior changes passed local portable/frontend/native and scoped
browser checks. Only the new `run_public_interior.sh` targets exact accepted R24.
R25 is not live until its owner-run receipt and fresh browser checks arrive.
Earlier completed helpers must not be rerun. Direct VM SSH remains owner-run.

## Live R24 — 11 November 2026

The owner supplied the successful R24 receipt: see deploy/CURRENT-RELEASE.md and
handover/whole-erp-review-2026-11-11/hosted-r24-receipt.json. Do not rerun R24.
Targeted live browser checks pass 16 Workflow clicks and red budget rows in
EN/AR. Initial navigation timeout recovered; broader coverage/speed remain open.

## Earlier systemic correction — 11 November 2026

Read `handover/whole-erp-review-2026-11-11/README.md` and its 33-row
verification register first. Exact R23 parent is confirmed running, with 3.5 GB
free at the owner check. R24 source includes shared navigation and broader report
corrections; owner-run rehearsal/deployment and browser acceptance remain pending.
Use only the new `run_public_erp_review.sh` helper for this candidate.

## Earlier audit — 11 November 2026

Read `deploy/CURRENT-RELEASE.md` and
`handover/release-audit-2026-11-11/verification.json` first. R23 completed from
`1d912265709ee59a0d929fc47908c7db32bf660e`; the entries below saying R19 is the
latest are historical. Browser acceptance is partial, with material report/demo
and managed-service gaps. Fresh host inspection failed before producing data.
Do not rerun the completed R23 update or claim all requirements accepted.
This audit's catalog/test corrections are source-only, not another deployment.

## Combined R22 report scrolling follow-up — source core 2.27.0

The live report hub action-873 loaded all 78 report cards but native action CSS
clipped content and disabled scrolling. Scoped home/area root rules now own
vertical scrolling. Actual signed-in DOM was tested with a temporary CSS patch:
desktop and 390 px RTL-direction layout reach the last report without horizontal
overflow. Temporary browser modifications were removed. See
handover/report-scroll-2026-11-10/README.md and verification.json. Seven scroll,
six actual compiler RTL and 54 portable release tests pass. This is source/test
acceptance, not hosted R22 success. Latest controller targets R22 and can adopt
verified R19, exact completed R20 or exact completed R21 f7e0dbf, with all original
access/business/backup/PDF/timing gates. No concurrent/unknown parent is allowed.
Do not run superseded R21 commands. Wait for the owner-run R22 receipt.

## Corrected R21 retry prepared: core 2.26.0

See handover/navigation-groups-2026-11-10/menu-index-repair-verification.json.
Core validates/rebuilds only inconsistent derived menu subtree paths after moves;
14 native tests (including damaged-index regression), 27-user phased comparison
and eight bilingual forms pass locally. Hosted layout showed valid new headings
but lost child actions (38 users, 36 affected). Exact hosted trigger and fix remain
unaccepted until the new rehearsal passes. Keep exact menu/action preservation,
original business/Studio/credential checks and backup/restore gates. Wrapper now
streams journal progress. Use latest combined publication helper; do not claim
live R21 before its final owner receipt. Earlier failed R21 remains private evidence.

## R21 hosted rehearsal stopped: inspect before retry

The owner returned the R21 journal: source 9b381d5, service
jakh-form-navigation-20261110T103602, private folder public-r21-live-0d480002286d.
The isolated menu/action visibility comparison failed; original business/custom
and audit checks passed before it. Public R21 upgrade was not reached. Do not
weaken the guard or rerun publication yet. Run the new read-only-copy menu review
helper and inspect its aggregate source-XMLID differences. See the grouping
handover and hosted-preflight-stop.json. Last confirmed public release remains R19.

## Pending combined R21 navigation/form update — 10 November 2026

Functional left navigation now groups Sales & tenders, Projects, People & HR and
Productivity. See `handover/navigation-groups-2026-11-10/README.md` and its evidence.
Core 2.25.0 / resources 1.19.0 / estimate 2.7.0 join the earlier operations 6.21.0 /
workflow 2.11.0 form fixes and CRM shortcuts. Native role actions, ACLs and custom
HR training workspaces are preserved. Eleven native tests and 27-user hierarchy
comparison passed on a new synthetic copy. The combined R21 owner-run helper
accepts verified R19 or exact completed R20; it refuses incomplete/unknown parents.
Do not run the separate old R20 command or claim R21 live before its final receipt.
Last accepted hosted release is R19 below. Direct SSH remains owner-operated.


## Public R19 is live — verified 10 November 2026

The final owner-run publication receipt reports `passed: true`, release
`jakh-demo-20261110-r19`, app `jakh-demo-r19-live`, accepted image
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`.
Public login and notification websocket passed; Studio and original business
preservation checks passed. Governed PDFs: English 70,941 bytes, Arabic 99,603.
Native warm dashboard median is 173.32 ms versus R14 172.34 ms; this is not a
browser speed or SLA claim. Daily backup restore and the matching nightly golden
restore passed. All three backup/reset/verification timers are active. Website
and OPS remain unchanged; the matched rollback checkpoint is retained.

Archive-first cleanup passed: 20 obsolete folders and 22 stopped historical
containers retired; old private preview retired. Named customer volumes were not
removed. Final owner `df` reports 6.5 GB available, 77% used on the 29 GB root.
The new public review location is https://demo.jakh.net/; retired private preview
URLs are no longer the acceptance target. No passwords were reset or printed.

Full signed-in browser acceptance remains pending; the final receipt explicitly
says `browser_acceptance_completed: false`. This technical demo cutover does not
establish customer/statutory or capacity/SLA acceptance. Private host recovery
controls and state are retained under `.jakh-releases/public-r19-live-1ecde7de5a73`.
Read the sanitized `public-cutover-20261110.json` in the rollout handover.


## Previous review checkpoint — 9 November 2026 readability patch

The owner requested fixes to the authenticated review findings and clear red
attention alerts. Operations 20.0.6.20.0 / branding 20.0.1.15.0 now implement
responsive readable cards, scoped red review queues, clearer shared forms,
truthful pending-approval values and sample-label/task refinement. See
`handover/readability-2026-11-09/README.md`.
All 16 frontend suites, compiled/native restored-fixture checks and five private
update guard/rollback/manifest tests pass. Actual local browser confirmed English/Arabic
presentation. The HOSTED private copy now independently shows the applied UI correction.
The owner interrupted the terminal and the retry correctly refuses the original
image guard; do not rerun or bypass it. The owner has now returned the saved
passed receipt and running status. Derived image:
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`.
All 13 patch source hashes match Git. Added 17 tasks, cleaned 16 labels; 431
accounting documents, 1,016 lines and 1,068 cost entries preserved. Users/groups,
existing tasks and credentials unchanged. Matched checkpoint and stopped old app
are retained; see `handover/readability-2026-11-09/hosted-update-receipt.json`.
Full browser/PDF acceptance and public replacement remain pending.
Do not ship the original R19 image as though these new product changes are in it.
At that earlier review checkpoint, no public cutover had occurred; the completed R19 cutover above supersedes that status. Direct agent SSH remains
blocked; VM execution is owner-operated. Preserve the signed-in private tab.


GitHub (`jame17291-sys/JAKHERP`) is the owner-selected canonical repository
from 10 November 2026; by the owner's decision of 19 December 2026 it is
**public** (see "Working with GitHub" below). It has been restored from its archived state
with all 20 published branches and history verified, without forced pushes. The former
`JameelKhab/JAKH` remains a fallback; its Actions jobs now fail to start because
of account billing/spending restrictions. See
`handover/repository-return-2026-11-10/README.md` for verified migration status.
Do not use the separate public `jakh.net` repository for private ERP code. The owner
works from several devices: commit and push finished, verified work as part of
each task so the next device starts from it. Read this file, `AGENTS.md`,
`handover/docs/HANDOVER.md` and `deploy/CURRENT-RELEASE.md` before editing.

## Latest hosted-demo checkpoint — 9 November 2026, 10:35 UTC

**R19 private preview is running and retained; public ERP remains r14.** The
owner returned a complete successful receipt from transport
`f8286cabbb9321487d574b220f4cfe18fff26f05` at 10:35:58 UTC (14:35 UAE).
App source `e9b54f34f2ae71900acfcbcee1db288a4c756327`; immutable image
`sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140`.
Do not rebuild/retransfer ERP or rerun the preview-start transport: a second
start deliberately refuses an existing preview, and review work must be retained.

Passed on the VM: 160 installed modules, 20 protected tables reconciled (19
unchanged; exactly two tour flags backfilled true to false), no added/removed
users, credentials/original marker/source archives unchanged, retained owner
groups and five native forms, app/private gateway login HTTP 200. Notification
listener passed after 3 probes/5.57s. Unauthenticated PDF requests returned 403.
Real governed PDFs rendered in English (70,974 bytes) and Arabic (99,640 bytes).
These are rendering checks, not owner sign-in or visual report acceptance.

Active preview identity: token `11930ae619fb4154ae0a75420ac10bcd`, internal subnet
`<private-subnet>`, private gateway `<private-ip>:8080`; no published ports. PostgreSQL
uses the copy's Unix socket and an unprivileged normalized role. Preview data is
under operator-home `.jakh-releases/demo-20261109-r19-preparation/r19-rehearsal-lpm4wzn0`.
Tools are `.jakh-releases/r19-rehearsal-tools-08H8XH/deploy/release/`.
The root-only private-preview receipt carries the exact stop action; do not stop
or remove this copy during review. Review edits are disposable and are not
merged into live ERP. Public ERP, website and OPS were unchanged by this run.

**Browser connection is now open.** The owner created the Cloud Shell SSH
forward on 8819 to `<private-ip>:8080`. The in-app browser independently reached
JAKH ERP login. The owner subsequently ran the pinned access driver from
`8e3ef446637a424aa674125e38e48cb168e00e9e`: review account created, owner
permissions/password verified, existing accounts unchanged, no mail or live
changes. The owner signed in; tab 15 independently showed authenticated home,
six connected sample projects after session company selection, project form/
overview, a project-filtered application list and submitted application form.
The review password remains private; original-owner password is still untested.
151 local demo-tool tests and the isolated native account fixture passed earlier.

Browser acceptance is incomplete: narrow-view currency card wrapping, legacy
Demo labels, empty actual task board/native example placeholders, zero-valued
submitted sample application and an inherited reset banner need review. See
R19-BROWSER-01 through 05 in the sanitized receipt and README-r19's latest
section. No business-record edits, approvals, posting or email were performed.
Next: scoped presentation/sample-data fixes and remaining browser/RTL/visual PDF
checks; original SQL ACL recovery, fresh final backup/reset baseline remain gates.
Do not rerun account creation, preview creation or the existing local forward.

The agent-created IAB tabs had been closing at turn cleanup because retention
was missing. This was an assistant UI handling error, not an ERP failure. New
preview tab 15 is explicitly marked for handoff; re-mark a retained agent tab in
any later turn where it must remain open. Do not repeatedly create temporary
login tabs and end the turn without retention. The ephemeral Cloud Shell proxy URL is not
a permanent public release URL. Agent SSH remains blocked; VM/tunnel actions
are owner-operated.

Remaining before public replacement: existing-owner password sign-in, browser
workflows and visual English/Arabic PDF review, original SQL owner/ACL recovery
(the current sandbox deliberately normalizes these), a fresh matched final
backup, and review/update of the legacy r14 nightly demo-reset baseline. Source
rollback does not roll back the database. The 06:22 UTC matched backup is the
preview's fixed snapshot, not a final cutover checkpoint. Do not run the old r15
controller as though it targets R19.

144 local demo-tool tests and focused Linux run `42600087190` passed real native
canonical/delayed workers plus classic/containerd exhausted-pool gateway checks
(39 release guards per backend). Earlier failures and fixes, build/backup
hashes and exact sanitized receipts remain in `deploy/release/README-r19.md` and
`handover/customer-readiness-2026-11-05/r19-build-receipt.json`. Do not infer
independent host inspection from owner-pasted evidence.

The owner's one computer plus one mobile/tablet session policy, monitored
24-hour recovery-point protection, mandatory fleet updates and Studio
preservation gates are requirements in `deploy/MANAGED-SERVICE-POLICY.md`, not
newly deployed controls in this preview.

## First-customer readiness checkpoint (5 November 2026)

The [first-customer readiness work](handover/customer-readiness-2026-11-05/README.md)
implements USD 10 defaults and accepted-order/full-first-invoice-payment activation,
with a deliberate Admin exception recorded in automatic history. Live OPS price
USD 10 was owner-authenticated and unchanged. **All six Linux CI jobs passed** at
`e9b54f3`, including private-source CRM/ERP builds, native/RTL/PDF checks and the
complete synthetic enquiry-to-implementation-acceptance journey with fresh
customer enrollment, isolation, matched backup/restore and recovered owner login.
119 CRM tests pass; the offline OPS update gate has 35 targeted passing tests.

The first owner-operated OPS update failed startup health and rolled back to the
healthy prior CRM. Its offline backup-copy probe reproduced EACCES. Private archive
extraction had left source code root-only; both Dockerfiles now normalize code
read/traverse permissions while data/secrets stay private. CI reproduces that old
failure, then proves the corrected CRM healthy. The updater now must pass an
offline check against a COPY of its checked off-VM backup before stopping live OPS.

**OPS 3.1.0 is live and browser-verified at USD 10.** The owner ran corrected
helper `f35cd91` / source `3ef8ddc`: offline candidate health passed, preflight
backup stayed unchanged, update/gateway checks passed, the prior image was kept,
and new off-VM SQL/JSON backup and restore checks passed (integrity OK, zero FK
problems, same records). Update receipt: 2026-11-05 09:13:26 UTC. Live image is
`sha256:3b95c144cefdc832db1ef112745b6e476658df81b47f864a7daaf1b66eeb3dd7`,
tag `jakh-crm:7a651a90cca8`. No live demo/company records were reseeded.

The rollout also applied previously pending migration **11 → 12**, adding nullable
subscription AI-state columns. Activation itself added no migration, but the
release was not schema-neutral. The old CRM 3.0.0 image cannot directly read the
schema 12 DB. Matching pre-upgrade backup is retained; current schema 12 SQL/JSON
restoration passed. Current source now refuses incompatible/unknown code-only
rollback before removal; archived `3ef8ddc` maintenance code predates that guard.
Use current source for future maintenance, never the old image directly against
newer data. Direct agent SSH remains blocked by automatic approval review; VM
commands remain owner-run. Existing records/prices and local ERP preview were
preserved. See the readiness handover for the accepted evidence.


The owner approved the NetSuite-inspired improvements and selected **prepare draft
WIP adjustments after Finance configuration**. See
[implementation and acceptance](handover/project-decisions-2026-11-05/README.md).
The source has a project overview, native billing guidance, source-scoped AI
context, Finance-configured draft-only WIP preparation, and page-referenced PDF
intake evidence. No automatic OCR/contract generation or autonomous posting was
added. Documentation now has 42 bilingual articles. Cloud ERP remains r14 at the
last operator observation; a new candidate build and guarded rehearsal are required.
The r16c baseline from `1b03eda` built/exported successfully (445M, checksum
recorded in the preparation receipt); it does not contain these later changes.

For the hosted ERP demo, use the [R19 candidate build](deploy/release/README-r19.md)
from accepted source `e9b54f3`. R17/R18 predate the complete packaging fixes and are
superseded. The build helper verifies the immutable image and exports a checked
archive; it does not deploy. Cloud Shell export, VM import and fresh backup/restore now passed; the actual
populated R19 upgrade rehearsal and cutover remain pending. The hosted ERP remains r14 at the last observation;
website R13 is live. Do not confuse CI acceptance with a VM cutover.

### Earlier 4 November preparation details

The [website R13 is live](handover/website-r13-live-2026-11-04/README.md), published
by the owner at 13:16 UAE on 4 November from `41e96a2`: 58 EN/AR pages, USD 10 per
user/month, current ERP preview evidence, prominent forms and preserved sign-ins.
Public EN/AR pricing and calculator were independently verified in the browser.

**The ERP demo replacement remains authorized but pending.** The owner confirms
there are **no real ERP users**, only setup/demo accounts, and permits backup-first
replacement and reclaiming obsolete material. [Current preparation](handover/demo-r16-preparation-2026-11-04/README.md)
records the observed r14 image, 142 installed modules (all in the 160-module clean
runtime), 77 MB app data, 225 MB PG volume; after journal/package-cache cleanup the VM has 6.6 GB free disk. The initial
backup validator failed because the ERP image lacks pg_restore; the corrected
helper validated the existing archive pair at 10:15 UTC. **The full isolated
parent-backup restore passed at 10:32 UTC**: 330 data files, all 732 database
attachment references/checksums and recorded parent counts matched; the sandbox
was removed. No live ERP change or upgrade occurred. Do not repeat the backup.
The owner reclaimed 1.9 GB of archived journals and cleared package caches; no
ERP release, Docker image/volume or backup was deleted. Candidate source `36777ff` has now built successfully in Cloud Shell: 160-module
byte-manifest verification and unprivileged engine import passed. Build folder
`/home/jame17291/jakh-demo-build-hP9Ftb`, tag `jakh-demo-candidate:20261104-r16`;
exact index/platform/config digests are in the preparation receipt. The subsequent pip check rejected this first image: the engine metadata requires
pypdf, whereas its Python 3.12 requirements installed only PyPDF2. Export was not
reached. The source fix adds checksum-pinned pypdf 6.21.4 while retaining the
existing PyPDF2 backend; the final Docker stage now gates on pip check. Local PDF
round trips and 23 deployment/SDK configuration tests pass. The r16b rebuild from `27cd863` then failed during runtime assembly with Errno 28
on Cloud Shell's filesystem; the final dependency gate/export were not reached.
The Dockerfile now releases the dependency-only full source before clean assembly
re-extracts the archive, avoiding a duplicate 1.34 GB tree (13 deployment tests
pass). Cloud Shell cleanup has now succeeded: rejected r16 image removed, 5.744 GB
unused build cache reclaimed, 11G free root/build filesystem and 2.4G free /home.
The r16c retry from `1b03edaee80aa7db52b863d3e6d37b417333cec5` subsequently
passed build, dependency/runtime checks and gzip export (445M). Its exact digest
is in the preparation receipt. It predates the new project-decision features;
retain it as a baseline, then build a new pinned candidate. Transfer and upgraded
candidate rehearsal remain pending. Build success is
not registry/schema, PDF, RTL, browser or restored-data acceptance. Keep the verified matching backup and working rollback
image until replacement passes; preserve owner access and all portal/OPS URLs.
The backup is retained on the same VM; separate off-host recovery is not proven.
No ERP data/release deletion or new ERP publication has occurred.
Direct agent SSH remains forbidden by role policy; the owner is executing supplied
commands in Cloud Shell. Do not bypass that restriction through a browser terminal.
Do not repeat the successful website cutover or use an old R15 ERP cutover.

The Guides area is now a [bilingual Documentation library](docs/DOCUMENTATION.md),
with 42 knowledge articles and a live permission-filtered screen/tab/field reference.
Read `handover/documentation-2026-11-04/README.md` and its verification receipt.
The retained local preview uses core 20.0.2.24.0; no production deployment was made.

The retained walkthrough now has [expanded operational samples and clean labels](docs/SAMPLE-COVERAGE.md).
Read `handover/sample-coverage-2026-11-04/README.md` before maintaining its data.
`scripts/expand_sales_demo.py` appends to the existing marked company; never reset
the database or rerun the original sales setup to repair an empty screen.


The current source also includes the [native capability integration](handover/ecosystem-2026-11-03/README.md)
and [dependency-aware source cleanup](docs/CLEAN-RUNTIME.md). Use
`scripts/build_clean_runtime.py` to assemble the complete supported runtime from
the pinned archive. `deploy/runtime-modules.json` is the operational inventory
and optional-app exclusion policy. Keep native test samples and inert initialization
metadata; neither is an installed business app. Do not edit generated copies as
the maintained source or treat source publication as a live deployment.

Laptop independence (12 November 2026): everything that existed only on the old laptop is in
`handover/laptop-archive-2026-11-12/README.md`, which also lists what is deliberately kept out of Git.

Read `handover/continuation-2026-11-03/README.md` and `verification.json` for the resumed S16/S17 source work
(`5fda543`), tests and upgrade rehearsal. The original design and critique were recovered in full under
`handover/recovered-design-2026-11-03/`. This work is source-only; use CURRENT-RELEASE for recorded live facts,
and never treat a main-branch merge as deployment.

## Working with GitHub

- Start every session with `git pull --ff-only`. Never reset, force-push or
  rewrite pushed history.
- The repository is **public** (owner decision, 19 December 2026): anyone can
  read every commit, branch, pull request, issue and commit message. Never put
  secrets, tokens, passwords, IP addresses, host identities, customer or real
  personal data, or private commercial analysis in any of them. This replaces
  the earlier rule to confirm before each push that the repository was still
  private. The `JameelKhab/JAKH` fallback answered as private (`404`) on
  19 December 2026.
- Before committing, stage and run
  `python -B scripts/verify_publish_tree.py --root . --json`; it must be `ok`.
- Commit as `jame17291-sys <jame17291-sys@users.noreply.github.com>`.
- Never commit secrets, databases, filestores, `.env` files, `work/`, virtual
  environments, caches or the laptop's `private-recovery/` folder.

## Repository layout

| Path | Contents |
|---|---|
| repo root | Maintained ERP: thirteen addons, tests, scripts, deploy notes, CI |
| `website/` | Published R6 English/Arabic website (React/Vite/SSR, Node enquiry server); read `website/AGENTS.md` |
| `gateway/` | Nginx config, preserved production route map, candidate-map generator |
| `crm/` | JAKH CRM 3 for JAKH's own sales at ops.jakh.net (Node 24, no npm packages); deploy with `deploy/CRM-RUNBOOK.md` |
| `handover/docs/` | Current handover, development/framework setup, cleanup notes |
| `handover/operations/` | Pending-review provenance and frozen 20 Oct login release helpers (reference only, never rerun) |
| `handover/WORKSPACE-*.md`, `START-PROMPT.md` | The original laptop workspace instructions and start prompt |

The handover docs were written for the laptop workspace, where this repo was the
`erp/` subfolder beside `website/`, `gateway/`, `docs/`, `.venv/` and
`.local-tools/`. Read a path such as `erp/addons/...` as `addons/...` here, and
`docs/HANDOVER.md` as `handover/docs/HANDOVER.md`. `framework/`, `evidence/`,
`.venv`, `.local-tools`, `.cache` and `private-recovery/` exist only on that
laptop and are not in Git; regenerate tools as below.

## Setting up a new device

The CI workflow (`.github/workflows/quality.yml`) is the exact, tested recipe:

1. Python 3.12+ virtual environment. Fetch the Odoo source from the URL pinned in
   `vendor.lock.json`, verify it, and unpack it with `scripts/prepare_source.py`.
   Install its `requirements.txt` plus `deploy/requirements-jakh.lock.txt`
   (`--no-deps --require-hashes`).
2. Install the reviewed RTL compiler: `python -B scripts/install_rtlcss.py --destination work/rtlcss`.
3. Export `JAKH_NATIVE_SOURCE` (unpacked source) and `JAKH_RTLCSS` (compiler), then
   run `python -B -m unittest discover -s tests -p 'test_*.py'` and each
   `node tests/test_*_frontend.mjs`.
4. Native business tests need PostgreSQL 16 and a **new** synthetic cluster via
   `scripts/native_staging.py prepare/install/test` (see CI). Never use live or
   retained practice data.
5. Website: `cd website && npm ci && npm run build && node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs`;
   then `cd ../gateway && node build-routes.mjs && node --test build-routes.test.mjs check-release-map.test.mjs && node check-release-map.mjs`
   (the generated map must equal the newest `deploy/release/website-rN.json` map; `marketing-routes.conf` is a preserved R13 copy).
6. Release-controller tests read historical commits: use a full clone, never `--depth`
   (CI checks out with `fetch-depth: 0`).

## Product and safety rules (summary of the handover)

- English/Arabic contracting ERP on a maintained Odoo Community 20 foundation with
  canonical `jakh_erp` imports and intentional legacy compatibility. Keep original
  licences, attribution, security, transactions, dynamic registrations and
  compatibility code; branding is not clean-room authorship.
- Business flow: tender → BOQ/estimate → award/handover → contract/project/WBS
  budget → procurement/material/subcontract → measurements/certificates →
  invoices/posting/payments → final account. Certificate approval, invoicing,
  posting and payment stay distinct. Keep document links, approvals, company/project
  scoping and least privilege.
- Software price (owner decision, 15 November 2026): user packs, all apps in every pack — up to
  10 users US$12/user/month; Team 25 users $250, Company 100 users $800, Group 250 users $1,500
  per month; extra users at the pack's rate, the cheaper pack total is billed; more than 250
  users on request. Google Cloud hosting is separate. `website/scripts/commercial-offer.mjs`
  and OPS `crm/public/pricing.js` must stay identical (parity test). OPS (`jakh-crm:5796928e1428`)
  and jakh.net (website R15 since 16 November 2026) both quote the packs since 15 November 2026.
  **Owner, 27 November 2026: pricing back on the website** (website R18, live 27 November 2026 from
  `work/website-r18-pricing-2026-11-27`, see `handover/website-r18-2026-11-27/README.md`); this reverses
  the 22 November decision. Superseded: **Owner, 22 November 2026: no pricing anywhere on the website** (website R17, live 23 November 2026, prepared on
  `work/website-r17-no-pricing-2026-11-22`; see
  `handover/website-r17-2026-11-22/README.md`). OPS keeps the packs; see `website/AGENTS.md`.
  No invented customers, testimonials, addresses, phone numbers or compliance
  claims. Never display the private enquiry recipient or SMTP credentials.
- Production (re-observe before any remote change): GCP project
  `<project>`, VM `<vm>` (`<zone>`), reached through Google Cloud Shell. Since the
  repository went public, records use placeholders (`<project>`, `<vm>`, `<zone>`,
  `<bucket>`, `<public-ip>`, `<private-ip>`, `<user>`); the owner keeps the real values
  privately, and older commits still contain them; the owner enters passphrases privately,
  never in chat. Container/volume names and image pins are in
  `deploy/CURRENT-RELEASE.md` and `handover/docs/HANDOVER.md`. Never start a stopped
  old ERP against the live data, rerun historical controllers, or treat
  `deploy/compose.yaml` / `gateway/compose.reference.yaml` as the live deployment.
- Do not claim tax/e-invoicing/WPS, bank/payroll transport, MFA, monitoring,
  backups/RPO/RTO, load or independent security acceptance without evidence.
  Report only checks that actually ran.
