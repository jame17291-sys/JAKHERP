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

The owner completed the populated-copy rehearsal at 08:04:41 UTC on 9 November,
using transport source `92ab7e283933c600ee1798e4390f49e348ee92ee`. It passed:
160 installed modules, 20 protected tables reconciled (19 unchanged; only the
reviewed true-to-false tour flag migration for two users), no added/removed
users, unchanged credentials and original enrollment marker, retained-owner
groups and five native forms, HTTP 200 login page. Source archives stayed
unchanged and the sandbox was removed. Live services were not changed.

Remaining gates: actual existing-owner password sign-in, browser workflows and
visual English/Arabic PDF review, original SQL owner/ACL recovery (the rehearsal
normalizes these), and a new matched checkpoint immediately before any cutover.
The prepared private-preview transport recreates/upgrades a copy, connects only
its app/PDF/gateway to a new internal network, publishes no ports, keeps cron off
and retains the copy for owner review through a Cloud Shell SSH tunnel. It does
not update live ERP, OPS, website, customer settings or the owner password.
Its VM execution is pending; do not infer browser acceptance from source tests.
The first preview CI caught an incorrect NGINX hash copied from a synthetic test
fixture. The corrected helper verifies the official Linux/amd64 manifest and
pulls that small private-preview image only if absent; it never replaces the
live gateway. The full run on f23aec3 passed native/source/CRM/website/PDF and
its fresh customer journey step; only the new gateway image assertion failed.
137 local demo-tool tests pass. The focused Linux run `42589049505` on
`25e5dc6400dfad99cf9cf9942c2e191598efcd52` passed 32 release-guard tests and real
NGINX private login/database-block/websocket checks (200/403/101). Use that full
source for the next owner transport `run_demo_r19_preview.sh`. This does not
prove VM owner-password login, browser/PDF visual acceptance or original SQL ACL
recovery; those remain pending.
The owner ran that preview transport: all four hashes passed, then a pre-sandbox
`docker image inspect` failed. Owner diagnostics now confirm R19 and PostgreSQL
present on linux/amd64, all existing live services running, 3.6G free and the
445M ERP archive retained. Only the gateway config-ID lookup (`1390db6...`)
is missing. Its repository reference/VM Docker store has not been queried.
The old helper incorrectly used a config ID for both lookup/run, which is not
portable to containerd's manifest IDs. The correction uses the pinned official
repository manifest reference throughout, verifies repo digest/platform and
accepts only the verified config-or-manifest identity. 138 local demo tests
pass. Linux matrix run `42591791455` on
`dbab48db33b4714b75ea38e4d0d0179103927b8d` passed both classic and containerd:
33 release guards each, old config lookup failure reproduced only on containerd,
and pinned-reference gateway 200/403/101 plus no published ports on both.
Storage selection/restarts occurred ONLY on disposable CI runners; never change
the VM's Docker storage backend. Next owner retry uses that full source and
`run_demo_r19_preview.sh`. Do not rebuild or retransfer ERP.
No private preview or cutover has been established yet.
The owner retried dbab48d: gateway lookup, runtime preflight, parent restore,
copy upgrade and retained-owner native form checks passed. It then failed at
`docker network create` before starting the preview HTTP server. Token:
`fb8747bd63a34bcd8515b50c884568dc`; the root-only `rehearsal-error-<token>.private.log`
contains ONLY stderr from that failed Docker network command (the exception
handler writes CommandFailure.diagnostic, not the separate upgrade/forms logs).
Next owner step reads that exact network error and network/subnet inventory.
Do not guess pool exhaustion, prune networks, alter the VM Docker daemon or
repeat the copy upgrade before receiving the actual error. No cutover occurred.
The owner returned the network diagnostic: Docker's automatic address pools
are fully subnetted. Existing networks cover its default pools; this is not a
disk-space error. The preview now reserves `10.81.19.0/28`, absent from the
reported Docker inventory, and verifies ALL Docker subnets and non-default IPv4
host routes before restoring/upgrading a copy and again before network creation.
It passes an explicit subnet and still requires internal-only/empty/new network
identity. Overlaps stop safely; no automatic network pruning, VM daemon settings
or Docker restarts. 141 local demo-tool tests passed. The classic/containerd
CI matrix now intentionally exhausts its disposable automatic pool, then checks
that the explicit preview network/gateway work. Linux run `42597430882` on
`769a82fbe5a6dba347357a963e5640718db606ac` passed both stores: each reproduced
exhausted automatic pools and then passed explicit-subnet private gateway
200/403/101 with no published ports, plus 36 release guards each. Next owner
transport uses that full source and `run_demo_r19_preview.sh`. Host route safety
on the actual VM remains a checked preflight gate, not an assumption. No preview
or cutover is established until the owner returns its successful result.
The owner ran 769a82f: payload/runtime/route-overlap preflight, copy upgrade,
owner forms and explicit network creation passed. It then stopped at a direct
`docker exec jakh-r19-rehearsal-app-c206d0f87378` technical check, token
`c206d0f8737849a5acf70ef45964582f`. Source path narrows this to the evented-port
socket check OR unauthenticated PDF-service request in start_gateway, after both
app/private-gateway HTTP login guards; governed PDF rendering was not reached.
The exact error is still pending. That root-only rehearsal-error log contains
stderr of this Python socket/urllib probe, not native application/business logs.
Next owner step reads ONLY that file; do not guess a fix or repeat the upgrade.
Actual owner-password/browser acceptance remains untested; no cutover occurred.
The owner returned the direct probe trace: ConnectionRefusedError errno 111 from
the 8072 socket check. This proves refusal at that instant, not a permanent worker
crash. A new local native no-database fixture reproduced distinct readiness:
HTTP at 1.37s, evented at 2.51s; no exceptions and all owned processes stopped.
The preview now waits up to 90s for the separate listener, without accepting a
missing listener. It captures only token-owned worker startup logs privately
and emits allowlisted diagnostics before cleanup on failure. The transport adds
a hash-pinned diagnostic companion; no raw worker logs/record values go to chat.
144 local demo-tool tests passed. A new Linux CI job builds unchanged ERP image
inputs and tests actual native canonical/delayed-child workers with no database,
UID101/read-only/network-none. Linux run `42600087190` on
`f8286cabbb9321487d574b220f4cfe18fff26f05` passed all three jobs: real native
canonical and delayed-child worker startup, plus both Docker gateway backends.
Both real-worker cases reproduced old one-shot refusal; bounded waits passed at
2.52s and 10.49s respectively. Each gateway backend passed 39 release guards.
A separate new restored synthetic DB fixture also passed upgrade/owner forms,
HTTP login 200, old refusal and a 2.41s successful wait; source backup unchanged,
servers stopped and PostgreSQL directory removed. No existing owner password
was tested. Next owner transport uses that full source and run_demo_r19_preview.sh
(now five hash-pinned payload checks including the diagnostic companion).
This is a serving-readiness tooling fix, not an ERP rebuild/upload requirement.
No VM retry or live cutover is yet established.
R19 remains pending final acceptance; live ERP remains r14. The old demo-reset
schedule must be reviewed before a future switch so it cannot restore an r14
baseline over R19. See `deploy/release/README-r19.md` and the sanitized receipt
`handover/customer-readiness-2026-11-05/r19-build-receipt.json`.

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
