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

The new GitHub Actions `customer-onboarding-container` job builds the real image
and runs this journey. At this preparation checkpoint that job has not yet
completed; do not mark Docker/customer-production acceptance passed from native
results. No raw database, application files, secrets or private logs are uploaded.

## Deployment boundary

The live OPS price is verified. The new activation enforcement is source/local
work until the updated CRM image is deployed and checked. The existing website,
OPS records, portal and hosted demo have not been changed by these rehearsals.
The owner-operated R17 ERP build remains separate. Container evidence must name
its actual immutable image; a CI result is not a cutover of the owner's VM.
