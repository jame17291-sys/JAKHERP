# First-customer readiness — 5 November 2026

Owner scope: align USD 10 pricing, enforce commercial activation with an audited
exception, validate fresh isolated provisioning/recovery, and rehearse the sale
through implementation acceptance.

## Verified so far

- The owner signed into live OPS. Its Settings form shows price **10**, currency
  **USD**. No live setting or business record was changed. The source default is
  now 1000 cents; existing negotiated quotations/subscriptions retain their rates.
  Persisted settings remain explicit operator choices and are not overwritten on
  application startup. Historical $7 billing fixtures are retained as negotiated
  rates, rather than rewriting old financial documents.
- Normal activation requires an accepted quotation associated with the selected
  subscription/deal and full allocated payment of the first issued invoice in
  the subscription currency. An unrelated company invoice, partial payment or
  credit-only settlement does not qualify. A quote-linked invoice issued before
  subscription creation can qualify when its link matches the accepted order.
- Only Admin may approve an exception, with an explicit action and a reason of
  at least 15 characters. The actor, timestamp, order/invoice references, missing
  conditions and reason enter existing automatic system history. These records
  cannot be deleted through the activity API and use the existing backup/export
  path. No database schema migration is introduced for this audit trail.
- Subscription creation, generic status editing and marking implementation
  complete cannot bypass the activation action. Commercial activation does not
  provision an ERP or represent technical/customer acceptance.
- The clean feature runtime was used to initialize the previously empty marked
  native customer B: separate database, role and application files. Seven checked
  business transaction tables contain zero records. Real HTTP owner sign-in and
  ERP home passed; default admin and cross-customer HTTP/database access failed
  as required. No laptop demo was cloned or reset.
- A real native matched backup/restore rehearsal passed, comparing canonical
  public rows, sequences, ownership/access, posted ledger and attachment/file
  hashes. Source remained unchanged. A first attempt refused the client-tool
  location; byte-identical pinned PostgreSQL clients were copied under the
  permitted workspace root. A second attempt exposed relocated macOS library
  paths; explicitly selecting the verified library directory resolved it.
  Neither issue was bypassed by weakening permissions or recovery checks.

## Docker and complete journey

`scripts/check_fresh_customer_container.py` is a Linux/Docker acceptance runner.
It uses a unique private Compose project, immutable image, isolated internal
network and generated synthetic secrets. It initializes without demo data,
checks owner access and database isolation, rejects repeated initialization,
and restores a database/files copy with source reconciliation. It stops only
its own services and retains its own private volumes/backups. It has no cloud
credentials, gateway route, live OPS connection or production deployment action.

`crm/scripts/rehearse-onboarding.mjs` drives a throwaway CRM through a website
enquiry, accepted quotation, linked invoice, recorded/allocated synthetic bank
payment and guarded activation. It then calls the actual fresh-container runner,
records the operator handoff evidence and synthetic implementation acceptance.
This is an explicit managed-onboarding rehearsal; OPS does not execute remote
provisioning automatically. Real customer acceptance remains a customer decision.

The real Linux runs caught and corrected the following before acceptance:

- On restart root without CAP_FOWNER cannot chmod the app-owned data directory.
  Permission enforcement now runs after switching to UID 101; no capabilities
  were added.
- The internal-only test network must be accessed through its private bridge IP,
  with proxy use disabled. Owner sign-in, default-admin rejection and wrong-DB
  rejection then passed. No network isolation was relaxed.
- Stopped source containers must be selected with Compose `ps --all` for the
  matched backup. Missing/ambiguous container identities now stop the runner.
- The provisioning process must run asynchronously: blocking Node's event loop
  leaves the local CRM's HTTP connections stale after the long recovery drill.
  A real child-process/parent-HTTP regression now covers this.
- Private release extraction (umask 077) yields root-only source directories.
  Docker COPY preserves these modes. Both images normalize code read/traverse
  permissions before running as the application user; data/secrets stay private.
  CRM CI deliberately reproduces the prior EACCES without that fix, then proves
  the corrected image healthy from the same privately extracted source. ERP CI
  also builds from private extraction.

CRM private-archive acceptance passed at
https://github.com/JameelKhab/JAKH/actions/runs/41991311327 .
The combined ERP/journey job in that run is still pending at this checkpoint.
Do not mark full Docker or real-customer acceptance passed from component/native
results. The runner reconciles all public rows/sequences and checked database
permissions, restores the saved files, and authenticates the recovered owner
with the untouched enrollment marker. No raw database, application files,
credentials or private logs are uploaded.

Local checks: 584 Python tests with no skips; 118 CRM tests. The additional OPS
update gate passes 29 targeted release tests, including refusal before any live
stop when offline health, reconciliation or candidate identity fails.

## Live OPS update boundary

The first owner-operated update failed startup health and automatically restored
the previous healthy CRM. The offline VM probe reproduced EACCES against a
private backup copy; original backup and live health remained intact. The
private-source CI control above reproduced the packaging cause and verified the
fix. No schema migration was introduced.

`crm_release.py update` now builds, makes its checked off-VM backup, and must start
the candidate offline on a private copy of that exact backup with the desired
configuration before stopping live OPS. A failure leaves the live container and
environment alone. Successful preflight names the immutable image, reconciles
the source backup, checks live health, and records a private receipt. Existing
replacement health/gateway checks and rollback remain.

The corrected owner handoff is `deploy/release/update_ops_readiness.sh`. It pins
`3ef8ddcac3ae422d3a68e96523f55a4c99f77716`, creates a new release directory, runs
plan/update/status and then off-VM backup/restore verification. It uses two SSH
sessions instead of prompting separately for every stage. The new activation
controls are not live until that handoff succeeds and the browser is checked.

The website and hosted ERP demo remain unchanged. R17 and R18 predate the complete
packaging fixes and are superseded. `build_demo_candidate_r19.py` pins the new
source and a separate candidate tag/archive; building/exporting it is not an ERP
cutover or a customer deployment. Keep real customer/SOW acceptance unsigned
until its own configuration, routing, owner access and acceptance are completed.
