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
All six jobs passed, including the combined ERP/journey. Its immutable image is
`sha256:0ff9a02c74f781117e38c91cd8d22413dd6bebaf747ba737768a980d6fc5521d`.
The source inputs to both product images are unchanged between that accepted
commit and pinned release `3ef8ddc`; the latter adds the separately tested offline
OPS preflight gate. Real-customer acceptance remains separate. The runner reconciles all public rows/sequences and checked database
permissions, restores the saved files, and authenticates the recovered owner
with the untouched enrollment marker. No raw database, application files,
credentials or full private logs are uploaded; failure diagnostics are bounded
and redacted.

Local checks: 584 Python tests with no skips; 119 CRM tests. The additional
noninteractive child-input regression was reproduced failing, then fixed. The
latest full recheck passed all six jobs at `e9b54f3`:
https://github.com/JameelKhab/JAKH/actions/runs/41993769501 .
Its exact image/dump/file hashes and stage results are in `verification.json`. The additional OPS
update gate passes 35 targeted release tests, including refusal before any live
stop when offline health, reconciliation or candidate identity fails.

## Live OPS update boundary

The first owner-operated update failed startup health and automatically restored
the previous healthy CRM. The offline VM probe reproduced EACCES against a
private backup copy; original backup and live health remained intact. The
private-source CI control above reproduced the packaging cause and verified the
fix. The activation code introduced no migration, but this rollout also carried
the previously pending schema 12 migration (five nullable subscription AI-state
columns). The actual live database advanced from 11 to 12.

`crm_release.py update` now builds, makes its checked off-VM backup, and must start
the candidate offline on a private copy of that exact backup with the desired
configuration before stopping live OPS. A failure leaves the live container and
environment alone. Successful preflight names the immutable image, reconciles
the source backup, checks live health, and records a private receipt. Replacement health/gateway checks remain. Current source now checks exact schema
compatibility through a read-only probe before automatic or manual code rollback.
Newer/unknown data and its current container are preserved for reviewed recovery;
an incompatible prior image is never swapped onto that data.

The corrected owner handoff is `deploy/release/update_ops_readiness.sh`. It pins
`3ef8ddcac3ae422d3a68e96523f55a4c99f77716`, creates a new release directory, runs
plan/update/status and then off-VM backup/restore verification. It uses two SSH
sessions instead of prompting separately for every stage. The owner completed that handoff successfully at 09:13 UTC. **OPS 3.1.0 is live**,
independently browser-verified at price 10 / USD. Off-VM SQL/JSON backup and restore
passed: integrity OK, zero foreign-key problems, matching files and records. The
five existing enquiries, one company and one contact were preserved; no synthetic
subscription was added to live OPS.

The website and hosted ERP demo remain unchanged. R17 and R18 predate the complete
packaging fixes and are superseded. `build_demo_candidate_r19.py` pins fully accepted source `e9b54f3` and a separate candidate tag/archive; building/exporting it is not an ERP
cutover or a customer deployment. Keep real customer/SOW acceptance unsigned
until its own configuration, routing, owner access and acceptance are completed.

## Resume from another device

The corrected OPS helper is immutable at commit
`f35cd91d073245f38c34c0e4f947229b98de5ff1`, SHA-256
`1bcb38f68ed38c594a34d034e7004f0684797cdf5025f15e5d314ff209d22383`.
Its pinned source is `3ef8ddc`; the expected CRM content tag is
`jakh-crm:7a651a90cca8`. The owner completed it. Live image:
`sha256:3b95c144cefdc832db1ef112745b6e476658df81b47f864a7daaf1b66eeb3dd7`.
Browser observation: OPS **3.1.0**, price **10**, currency **USD**. The data schema
is **12**; the retained old image supports 11 and cannot directly use it.

If the new release folder already exists, inspect status before repeating any
shipment. From the owner's Cloud Shell:

```sh
gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'sudo python3 -B .jakh-releases/customer-readiness-20261105-3ef8ddc/source/deploy/release/crm_release.py status'
```

Those checks passed. Keep their private VM receipts. Do not rerun the shipment
just to reproduce the completed update. For future maintenance use current source;
the archived `3ef8ddc` helper predates the schema-safe rollback check. Code-only
rollback to the retained 3.0.0 image is unsafe with schema 12: reviewed recovery
needs the matching pre-upgrade backup and protection of any later writes. Do not seed fake business records in live OPS to prove the guard;
the isolated accepted journey and API regressions provide that evidence.
