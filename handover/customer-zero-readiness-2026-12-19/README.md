# Customer zero: readiness check · 19 December 2026

The customer-zero rehearsal (`deploy/CUSTOMER-SERVER-RUNBOOK.md`) was reviewed against `main`
at `8053757d` before anything was created in Google Cloud. It cannot run as written. Nothing
was created, changed or run on any server, and no code changed.

## What stops step 1

1. **The server tools are bound to release r15.** `deploy/release/release.py` names
   `jakh-maintenance-20261030-r15` (app `jakh-maintenance-r15-live`), and
   `deploy/release/promoted_launcher.py` expects the same release. `host.py` and `tenant.py`
   load both. `host.py ship-export` refuses unless that release is the one running on the demo
   server, and `tenant.py` refuses unless the launcher belongs to the release the host runs.
   The demo server has run the R47 overlay releases since late November (live:
   `jakh-demo-20261210-role-centre-fix`, see `START-HERE.md`), deployed with the separate demo
   release controls. Step 1 would therefore stop with "The release
   jakh-maintenance-20261030-r15 is not the one running here".
2. **The demo image is not the customer image.** `deploy/role-centre/README.md` limits the
   rebuilt role-centre image to historical verification: it keeps superseded dependencies and
   must not be used for a rollout; new builds use the maintained `deploy/Dockerfile`.
   `AGENTS.md` ("One product, clean customers") requires new customer databases to start
   empty from the accepted verified image, never from the demo. Shipping the running demo
   image, which is what `ship-export` does, no longer meets either rule.
3. **The launch facts follow the October release model.** `tenant.IMAGE_FACTS` includes
   `overlay_sha256` and `base_receipt_sha256`, which `release.py` writes for an overlay
   release built over a base receipt. A clean image built from `main` does not produce these
   facts today, so `tenant.py` cannot take it as is.

## What already works

The CI job `customer-onboarding-container` (`.github/workflows/quality.yml`; pull requests,
the weekly schedule and manual runs) builds the ERP image from the checked-out source with
`deploy/Dockerfile`, checks the runtime inventory read-only as UID 101, and rehearses a sale,
payment, fresh enrolment, owner access and a restored backup
(`crm/scripts/rehearse-onboarding.mjs`). It passed on 19 December 2026 on the pull request
merged as `8053757d`. An image built that way from `main` is the one a customer should
receive.

## Recommended path

1. **A customer release from `main`.** Build the customer image from `main` with
   `deploy/Dockerfile` on a Linux Docker host (Cloud Shell or CI), keep its exact image ID,
   and record its launch facts when it is built.
2. **Server tools that take that image.** Change `release.py`, `promoted_launcher.py`,
   `host.py` and `tenant.py` so a customer server receives the built image and its facts from
   the build host (streamed as in runbook step 4), instead of exporting the demo's running
   image. Keep every existing guard: exact image identity, facts that belong to the image,
   refusal on any mismatch. Add tests beside the existing host and tenant tests. This needs a
   Linux Docker host to verify and has not been started.
3. **Then customer zero**, under the JAKH-run hosting model (route A) with runbook steps 2–8,
   in the region customers will use, so the rehearsal tests what they will get.

## Decisions for the owner

- Confirm that customers receive a clean image built from `main`, not the demo image.
- The region for customer zero: the runbook proposes `us-central1-a`.
- The owner mailbox in `deploy/tenants/zero.json`: the repository is public, so use a JAKH
  role address, not a person's.
- The JAKH operations account with two-step sign-in, needed before runbook step 2b.

## Also found

- Runbook steps 1 and 4 name the October r6 shipment file
  (`maintenance-20261023-r6.json`); they change with step 2 of the path above.
