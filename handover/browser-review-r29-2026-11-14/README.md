# R29 browser audit correction — 14 November 2026 Dubai

R28 is the owner-confirmed live parent. R29 is tested source, **not yet deployed**.
Read [the audit report](report.html), [verification](verification.json),
[live ledger](live-checks.json) and [19 isolated browser rechecks](isolated-browser-rechecks.json).

## Exact parent and change

- App `jakh-demo-r28-live`, release `jakh-demo-20261113-r28`.
- Source `36e156ac9feb4495b92d63942079be89209be8a5`.
- Image `sha256:a77ef04db8d2d213de18e7a511ec941d0f7265247b1e6f4dcb5ea0ad6583f9e5`.
- Owner's passed receipt `public-r28-live-d58d8dc10816`.
- Overlay exactly four application files: AI/resources manifests and their Settings/timesheet models.
- Versions: AI 20.0.1.4.0; Resources 20.0.1.21.0. Other eleven addon versions unchanged.
- Shared product code; no fake data, automatic grants or demo enrichment.

## Evidence and limits

940 native tests pass. The first full run had one HTTP connection reset; its
focused two-test rerun and a complete 940-test rerun pass. 826 portable tests pass
with actual native source/RTLCSS and no skips; the frontend suites pass. The exact
assembled controller acceptance passes on populated synthetic A and enrolled
empty synthetic B, including 2,064 EN/AR views and 919 unique button bindings.
The final additional rehearsal upgraded all thirteen addons using the exact
controller list, verified every installed version, then passed the full assembled
acceptance and enrolled-customer empty-data audit again. Native binding validation
is not arbitrary business-button execution.

The fresh-provisioning helper correctly refused already-enrolled B because its
owner is no longer the uninitialised `admin`; its guard was not changed. A separate
read-only data audit confirmed zero sample business records across 30 models,
preserving the existing owner. Original R28 material/combined new-table-empty
checks also pass unchanged on B. This does not certify a newly built R29 customer
container image or production onboarding.

All 19 live failing entry routes pass after the corrections in B's actual browser.
New release acceptance also checks inherited search-field/model compatibility,
object/action button bindings, initial AI choices and a real WBS SQL read.
The live R28 defects remain until owner-run R29 cutover and hosted rechecks.

## Rollout

Use `deploy/release/run_public_browser_review.sh` from its full published commit.
The transport is checksum-pinned, tested from an extracted support bundle and
with a stubbed shell invocation proving archive bytes reach SSH stdin. It runs
under systemd and survives a Cloud Shell disconnect. Do not rerun an active job.

The exact R28 receipt/image/source/facts are required; a different release is
rejected. Existing matched cold-copy rehearsal, original menu/action preservation
for internal users, data/Designer checks, bilingual forms, RTL, PDFs, timing,
backup/nightly restore, protected website/OPS and retained R28 rollback gates remain.
R28 material, external response/grant and import-history tables are fingerprinted.
No R28 first-introduction empty-table gate is applied to now-existing live business
records; preservation against the actual current parent is required instead.

At 19:42:09 UTC the owner observed a 38G filesystem / 13G free, active cloudflared,
and freshly restarted containers. **No cleanup or disk resize is included in R29**.
The unchanged 3 GiB capacity guard remains. Returning infrastructure to 30 GB is a
separate recovery/capacity task; do not delete live volumes or retained rollback
images. Direct agent SSH remains blocked by earlier automatic approval review;
owner-run Cloud Shell is required. Recheck hosted failures after cutover.

## Continuity and historical recipes

Raw logs, credentials, private configuration and test login files stay outside
GitHub. This folder contains sanitized technical evidence and sample UI screenshots.
Superseded transport checksum tests use the frozen R28 resources manifest fixture;
they do not silently repin old deployment scripts to new addon versions. The R29
transport checks every byte against current source and verifies its exact R28 delta.
