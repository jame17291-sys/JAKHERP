# Customer zero: readiness · 19 December 2026

## Owner decision, 19 December 2026

Customers run a clean image built from `main` with `deploy/Dockerfile`, never the demo's image.

## What changed (source only)

- `deploy/release/customer_image.py` (new) runs on a Linux Docker host such as Cloud Shell,
  from a clean checkout of the commit to ship:
  - `build` builds the tracked source at HEAD for linux/amd64, labelled with the commit and the
    release.
  - It runs the in-image checks of CI's `customer-onboarding-container` job
    (`scripts/check_fresh_customer_container.py verify_candidate`).
  - Inside the image (UID 101, no network, read-only) it reads what the launcher will check:
    - a clean runtime manifest, without source overlays, with its build receipt;
    - the reviewed start script;
    - the `jakh_erp`/`odoo` alias;
    - the addon paths.
  - It writes `~/jakh-ship/customer-20261219-c1.json`: the image identity and the image-level
    facts. Nothing secret, no registry push.
  - `ship --image ID` reruns the checks for an image built earlier.
- `deploy/release/customer_launcher.py` (new) is derived from `promoted_launcher.py` (r15). It
  makes the same database, owner, role, module and serving checks.
  - Its provenance check is the clean image itself: the runtime manifest the facts pin, the
    clean build receipt, and every JAKH addon manifest as the runtime manifest lists it, with
    the versions in the facts.
  - Release identity: `jakh-customer-20261219-c1`, the 14 JAKH addons now in `addons/`, and the
    seven standard modules from r4 onwards.
  - Facts schema 3.
- `deploy/release/host.py`:
  - `ship-export`, which exported the demo's running image from jakh.net, is removed.
  - `ship-import` reads the new shipment and pulls the nginx gateway image by digest. The
    digest is the one already reviewed in `demo_r19_preview.py`.
- `deploy/release/tenant.py` uses the customer release and its launcher.
  - `plan` needs the image on the host, on any server.
  - A new release keeps only the facts the launcher takes.
- Required modules: every module of the demo's reviewed inventory
  (`deploy/runtime-modules.json`) except localisations; each system adds its own country's.
  This matches "same product as the demo", initialised empty with `--without-demo`.
- `crm/server/lifecycle.mjs` changes two onboarding steps:
  - The project is in JAKH's organization, linked to the customer's billing account.
  - The release is built from `main`.
- The runbook (steps 1, 4, 5), `CUSTOMER-ONBOARDING.md` and `CUSTOMER-SETUP-PLAN.md` follow.
  The runbook no longer reads jakh.net or names its server.

`promoted_launcher.py` and `release.py` are unchanged: they are r15's historical controller.

## Verification

- With Docker and Git simulated: 76 tests of the four tools pass.
  - New: `tests/test_customer_launcher.py` and `tests/test_customer_image.py`.
  - Changed: `tests/test_host_tool.py` and `tests/test_tenant_tool.py`.
  - One test passes the tool's shipment through `host.read_shipment` and the launcher's
    `validate_facts`.
- The CRM's `npm test`: 147 pass.
- Whole portable suite on this Mac's Python 3.9: 1,463 ran, 1,390 passed, 58 skipped, 15 errors.
  The 15 errors are environmental: missing `markupsafe`, `reportlab` and `dateutil`, and 3.9
  standard-library limits. None is in a changed file. CI uses Python 3.12 and runs only on
  pull requests for branches.
- **Not verified:**
  - No image has been built with `customer_image.py`. The in-image probe has not run against
    a real image.
  - The launcher has not guarded a real database.
  - Nothing has run on a server.
  - The first `build` in Cloud Shell is the first real check. It refuses rather than writing
    a shipment if anything differs.

## Before customer zero

1. **Build commit.** Choose the commit of `main` to build. Building `main` today includes
   `jakh_assistant` and `jakh_meeting` changes the live demo does not run (R47). "One product"
   (`AGENTS.md`) then means updating the demo to the same build, or accepting that customers
   are ahead of the demo for now.
2. **Region for customer zero.** The runbook proposes `us-central1-a`. A rehearsal in the
   region customers will use (Doha, `me-central1`) tests what they will get.
3. **Owner mailbox.** The repository is public, so `deploy/tenants/zero.json` names a JAKH
   role address, not a person's.
4. **Operations account.** The JAKH Enterprises organization and an operations account with
   two-step sign-in are needed before runbook step 2b.
5. **Then the runbook:** steps 1–8. Steps 1 and 4 run in Cloud Shell, the rest on the new
   server, all owner-run.

## Earlier finding, same day (now addressed in source)

Step 1 would have refused. The tools were bound to release r15 while the demo runs R47, and
`deploy/role-centre/README.md` limits the rebuilt R47 demo image to historical verification.
