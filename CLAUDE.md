# JAKH ERP — continuation instructions

GitHub (`JameelKhab/JAKH`, **private**) is the source of truth. It moved there on 26 October
2026 with its full history from `jame17291-sys/JAKHERP`, which is kept only as an archive;
`jame17291-sys` pushes as a collaborator. The owner
works from several devices: commit and push finished, verified work as part of
each task so the next device starts from it. Read this file, `AGENTS.md`,
`handover/docs/HANDOVER.md` and `deploy/CURRENT-RELEASE.md` before editing.

## Latest hosted-demo checkpoint (9 November 2026)

R19 source is accepted `e9b54f3`. The owner completed Cloud Shell build/export,
VM transfer SHA-256 verification and exact image import/inspect. Image is
`sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140`.
It was exported by image ID, so do not assume the Cloud Shell tag survived import.
The owner created a new matched r14 backup at 06:22 UTC on 9 November; r14
restarted after 113.6 seconds. Its isolated restore passed at 06:29 UTC: all 823
public-table row counts and 732 attachment references match; 327 archive files,
source unchanged and sandbox removed. Database ACLs and actual owner-password
sign-in were not tested by that restore. Website and OPS were unchanged.

The next owner step is the guarded `deploy/release/demo_r19_rehearsal.py` with its
hash-pinned `demo_restore_check.py` companion: a network-less, unprivileged,
populated copy-upgrade and native form/login-page checks. 108 demo-tool tests and
an actual isolated PostgreSQL fingerprint SQL probe pass. The first owner VM execution restored the copy but failed in the upgrade
operation after about 100 seconds (token `a79164cd8076411ba7bfcc1f978c3184`).
The owner then supplied its filtered diagnostic: ParseError in native stock
view validation and KeyError in `ir_access.groups_satisfying`; all four live
services were running and SSH worked. Native restore fixtures reproduced the
error on `jakh_material_request_id` with broad `-u all` (exit 255), while targeted
JAKH updates passed on a separate restore (exit 0). The rehearsal command was
too broad. The corrected runner updates existing JAKH addons only and installs
missing approved modules, refusing native version changes and refusing a retry
unless the old VM log matches that exact failure signature. 118 demo-tool tests
and the candidate version-normalization probe pass. This is a tooling fix; R19
image remains unchanged. The owner ran corrected source `98e2b7e`: the old failure signature matched,
but the candidate module-inventory probe failed (`docker run --rm`) before the
upgrade phase. Its token is `3e0e3d13869e4907b32290a72e5d5e98`; next is the
read-only diagnostic with `--kind rehearsal-error`. The filtered diagnostic confirms FileNotFoundError in Python tempfile: the
read-only metadata probe had no writable temp directory. It now has a 64 MiB
tmpfs and runs before database sandbox creation. 123 local demo-tool tests pass.
The Linux container regression at `729b273` passed: the control reproduced
FileNotFoundError and the corrected UID101/read-only/network-none probe returned
all 160 versions and 13 JAKH addons. Run: `42579628459`; the broader run was still
in progress at this checkpoint. A separate local native restore also passed
targeted upgrade and the retained-owner group/five-form check (not actual owner
password login). Next owner command is the immutable `729b273` transport.
The owner ran `729b273`: runtime preflight and restored-copy validation passed,
then the module-update command returned zero but the protected-data/credential
fingerprint guard stopped the run for review. Native forms/login were not reached.
Next read only `data-review-*.private.json` in the fixed R19 preparation directory:
the tool writes changed table names and a credentials-changed boolean only.
The owner returned token `8b132ef2a78149ac8f6e13bc46947974`: only res_users
changed, password fingerprint unchanged. Exact fields are not yet known. Source
has a reviewed tour_enabled true-to-false UI migration at branding 20.0.1.12.0.
The next runner accepts only its exact whole-row expected fingerprint when that
version boundary is crossed; every other original user field/row and passwords
remain protected. Unknown changes now produce field-name/count diagnostics only.
127 local demo-tool tests and an actual isolated PostgreSQL positive/negative
comparison passed. This rule has not yet been confirmed on the VM dataset.
The six-job CI run for 729b273 completed successfully; the new guard refinement
is separate from that run. No cutover occurred and R19 remains unaccepted. Live ERP is still r14. See
`deploy/release/README-r19.md` and sanitized
`handover/customer-readiness-2026-11-05/r19-build-receipt.json` for precise state.
Do not run the historical r15 controller as if it targets R19. Agent SSH remains
blocked; the owner operates VM commands in Cloud Shell.

The owner's confirmed policy is one computer plus one mobile/tablet session per
named user. This, stricter monitored 24-hour recovery-point protection, mandatory
fleet updates and Studio preservation gates are requirements in
`deploy/MANAGED-SERVICE-POLICY.md`, not newly deployed controls.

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

Read `handover/continuation-2026-11-03/README.md` and `verification.json` for the resumed S16/S17 source work
(`5fda543`), tests and upgrade rehearsal. The original design and critique were recovered in full under
`handover/recovered-design-2026-11-03/`. This work is source-only; use CURRENT-RELEASE for recorded live facts,
and never treat a main-branch merge as deployment.

## Working with GitHub

- Start every session with `git pull --ff-only`. Never reset, force-push or
  rewrite pushed history.
- Before every push, confirm the repo is still private: an unauthenticated
  `curl -s -o /dev/null -w '%{http_code}' https://api.github.com/repos/JameelKhab/JAKH`
  must print `404`. Handover docs contain the origin server IP and host
  identities; if it prints `200`, stop and tell the owner.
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
   then `cd ../gateway && node build-routes.mjs && node --test build-routes.test.mjs`.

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
- Website offer: $10 USD/user/month, all apps; Google Cloud hosting is separate.
  No invented customers, testimonials, addresses, phone numbers or compliance
  claims. Never display the private enquiry recipient or SMTP credentials.
- Production (re-observe before any remote change): GCP project
  `project-ac4b53c4-ae4e-44ca-a52`, VM `instance-20261015-185136` (us-central1-a),
  reached through Google Cloud Shell; the owner enters passphrases privately,
  never in chat. Container/volume names and image pins are in
  `deploy/CURRENT-RELEASE.md` and `handover/docs/HANDOVER.md`. Never start a stopped
  old ERP against the live data, rerun historical controllers, or treat
  `deploy/compose.yaml` / `gateway/compose.reference.yaml` as the live deployment.
- Do not claim tax/e-invoicing/WPS, bank/payroll transport, MFA, monitoring,
  backups/RPO/RTO, load or independent security acceptance without evidence.
  Report only checks that actually ran.
