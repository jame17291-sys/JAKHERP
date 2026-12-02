# Reviewed R47 laptop drafts

The two patches apply to the published `work/customer-protection-audit-20261123` baseline at `5bc0aa5b1a`. They preserve the working edits as review material. Applying them or deploying a build is a separate decision.

- [Protected customer view changes](protected-customer-views.patch) preserves the assurance and material lifecycle view edits. The historical live-demo note is recorded below and is kept out of `START-HERE.md` so that it cannot be mistaken for current deployment guidance.
- [R47 hardware rehearsal changes](r47-hardware-rehearsal.patch) preserves the PostgreSQL 18 Dockerfile and native console input changes, stricter validation of launch refusal evidence, snapshot verification, and associated tests. It uses the standard `gcloud` executable. Build inputs, signing material, deployment credentials, and local wrapper settings are separate from this patch.

To inspect the draft in a disposable checkout, run `git apply --check /path/to/patch` on the pinned baseline before applying it. Run the isolated tests in `deploy/protected/tests/` before considering deployment. Cloud rehearsal steps require separately authorized test infrastructure.

## Historical checkpoint, 23 November 2026

The existing demo deployed the ordinary R47 image at 22:43 Dubai time with source `ea6c41f4`, Resources `20.0.1.36.1`, and 166 installed modules. It retained the original database, accounts, and documents. The matched rollback and a separate restore of the nightly baseline were available. HTTPS and English and Arabic Payroll navigation passed. The two experimental C3 VMs and their copy containers were stopped. Production WPS remained subject to each company's provider acceptance, and source protection from a customer hosting administrator remained a separate open workstream. Use the current continuity guide for the release running today.
