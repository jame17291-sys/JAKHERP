# JAKH: start here on any laptop or with any AI

## Demo status

Check the latest dated entry in [the release record](deploy/CURRENT-RELEASE.md) for the deployed revision. The [HR rollout](docs/HR-ROLLOUT.md) maps the merged HR work to its verification steps.

## Old release scripts removed — 29 December 2026

The one-time scripts of the R19–R45 demo releases, their server clean-ups and the role-centre image
(`deploy/release/run_public_*`, `update_public_*`, `deploy/cleanup/*`, `deploy/role-centre/`, their tests and
copies) were removed on 29 December 2026 at the owner's request: each had already run or been replaced by
`deploy/release/run_demo_release.sh`. Older notes still name them; Git history keeps them. Never run them again.

## Historical demo snapshot at 17 December 2026

Owner's read-only check: the running demo app is `jakh-demo-main-amd64-20261217-c7d6f177-pf11-live`, and its module
versions are exactly those of `main` at `c7d6f177` (PR #14). The following changes were absent at that date: the
18 December fixes (#15), the Group by cleanup (#17), the JAKH Assistant (#18–#23), the 19 December release (#19,
never run) and all HR work (#24–#35). Details and the module versions: `deploy/CURRENT-RELEASE.md`. The
"role-centre fix" section below is the earlier state.

## Customers run a clean image built from main — 19 December 2026

Owner decision: customers run a clean image built from `main`, never the demo's. In source, not run: `deploy/release/customer_image.py`
builds and checks it (Cloud Shell) and writes its shipment; `customer_launcher.py` is its launcher (release `jakh-customer-20261219-c1`);
`host.py ship-export` is removed. Tested with Docker simulated only. Customer zero (`deploy/CUSTOMER-SERVER-RUNBOOK.md`) waits for the owner
decisions in `handover/customer-zero-readiness-2026-12-19/README.md`. Nothing was created in Google Cloud or run on a server.

## Observed 15 December 2026, 08:09 UTC: live ERP is an unrecorded "role-centre fix" release

Owner's read-only check on the VM: the running ERP app is **`jakh-demo-r47-role-centre-fix-live`** (release
`jakh-demo-20261210-role-centre-fix`, image `sha256:cf809bac2e1e…`); `golden.json` names its copy
`role-centre-fix-2026-12-10T175711Z`, and the nightly reset of 14 December used it normally. The **dashboard
follow-ups release had already gone live** before it (app `jakh-demo-r47-dashboard-followups-live`, stopped about
10 December, folder `/var/lib/jakh-dashboard-followups-20261209`); the dashboard-order app is stopped. Neither release
was recorded in Git, and **the role-centre fix's source is not in any branch**. So `main` is behind live again:
**do not build an ERP release from `main`** until that source is brought into Git (its release files are on the VM in
`/var/lib/jakh-role-centre-fix-20261210` and, if made like the others, `/opt/jakh-role-centre-fix-20261210`). Do not
run the dashboard follow-ups runbook again: its Step 1 refused on 15 December (`preflight`: the live app is not
dashboard-order), as it should.

**Source brought into Git (15 December 2026):** branch `work/live-role-centre-fix-2026-12-15`, merged into `main`.
The six shipped files were rebuilt from the VM payload and checked byte for byte against it (see
`handover/live-role-centre-fix-2026-12-15/README.md`), so `main` now matches the live ERP for every shipped file.
Not recovered: the fix's own tests (not shipped) and its `release.json`/`feature.py` (source commit `229cdaa…` was
never pushed). A native test for the Site engineering role centre was added on 15 December (it fails on the
pre-fix file; all 1,216 native tests pass); a frontend test for the dashboard fallback was added the same day (it fails on the pre-fix file). What the fix changed: `handover/live-role-centre-fix-2026-12-10/README.md`.

## Demo ERP box order on every dashboard LIVE — 9 December 2026, 18:05 UTC

The boxes on the home screen, the 13 area overviews, the Reports hub and the role centres can be dragged (or moved
with the keys) into each user's own order (`res.users.jakh_page_orders`; "Reset layout"); the Project overview keeps
its report order. Live release `jakh-demo-20261209-dashboard-order` (app `jakh-demo-r47-dashboard-order-live`),
`jakh_core` 20.0.2.36.0 and `jakh_operations` 20.0.6.29.5; report-order app kept for rollback. The pinned Training
Library list is now also in `/var/lib/jakh-dashboard-order-20261209/`. Weekly server clean-up timer installed
(Sundays 05:30 UTC; `handover/server-retention-2026-12-09/README.md`). Record:
`handover/dashboard-box-order-2026-12-09/README.md`.

## Demo ERP report order LIVE — 9 December 2026, 13:15 UTC

Project overview reports can be dragged into each user's own order (saved on the user; "Reset layout"). Live release
`jakh-demo-20261208-workspace-order` (app `jakh-demo-r47-workspace-order-live`), `jakh_operations` 20.0.6.29.4, built
from `main`; checked-fixes app kept for rollback. **The Training Library on the VM was rebuilt on 2–3 December (189
lessons, owner: intended); a release's media check must use the pinned list** in
`/var/lib/jakh-workspace-order-20261208/media-manifest-20261209.json`, not the 2 December 4,200-file manifest.
Python addon files in the runtime are rewritten `odoo` → `jakh_erp` by the build: build payloads with
`scripts/build_framework_fork.py` `transform_python`. Record: `handover/workspace-report-order-2026-12-08/README.md`.

## Website R22 LIVE — 3 December 2026, 16:39 UTC

jakh.net answers unknown addresses with its own "Page not found" page (404) instead of redirecting them to the demo;
ERP paths still go to demo.jakh.net; `/favicon.ico` is the JAKH icon. Live from `b70e33b3` (website R21 kept for
rollback). Record: `handover/website-r22-2026-12-03/README.md`. Google Search Console: set up by the owner on
3 December (owner's report; Bing not wanted).

## Demo ERP checked fixes LIVE — 2 December 2026, 11:34:59 UTC

Live ERP is `jakh-demo-20261202-checked-fixes` (app `jakh-demo-r47-checked-fixes-live`; rollback app
`jakh-demo-r47-native-pdf-live` and the pre-upgrade database copy kept). Its JAKH code is `main`'s build of `83954829`
(every non-test file; the image overlay writes exactly those bytes). Start any ERP change from `main`. Record and
owner run: `handover/erp-checked-fixes-2026-12-02/README.md`; how `main` caught up with live:
`handover/main-live-sync-2026-12-02/README.md`.

## Arabic Training Library live — 30 November 2026

Live ERP is `jakh-demo-20261130-learning-library` (Codex's R47 overlays, not a Git build). Read
`handover/training-library-live-2026-11-30/README.md` before any ERP release or rollback: it lists the live
identities, the deployed patches and what is still open, including that the live R47 source is not yet in Git.

## Demo releases must not fill the server — 28 November 2026

Before preparing or running any demo (ERP) release, read `handover/demo-retention-2026-11-28/README.md`.
Keep only the newest two golden copies and `/var/lib/jakh-<release>` folders (archive-first), fix the
name-sorted `prune()` in `deploy/release/demo_reset.py`, confirm which golden the 02:00 reset restores, refuse
to release below 5 GB free, and send website changes through Git and the website release tooling.

**Demo ERP PDFs live (2 December 2026, about 06:00 UTC):** quotations, pro formas, invoices and other standard
documents print as PDFs (release `jakh-demo-20261201-native-pdf`; owner confirmed in the browser). The live ERP is
built from `handover/2026-11-26-laptop-continuity` plus `work/native-pdf-live-2026-12-01`; both are now in `main`
(main/live sync above). Record: `deploy/CURRENT-RELEASE.md` (2 December).

**Website R16 live (18 November 2026, 14:33:56 UTC):** owner-run source `1e7078e` passed
68-page rehearsal and gateway checks; external crawl also passed all 68 pages. Navigation
links now exist in the initial HTML in both languages; content/pricing unchanged. R15 retained
for rollback. [R16 record](handover/website-seo-2026-11-18/README.md). **Do not rerun R16.**

**26 November 2026.** The [new-computer continuity guide](handover/continuity-2026-11-26/README.md) records the current live demo, backup handoff, and repeatable Chrome checks.

**23 November — company WPS candidate, production pending.**
Application source `1224e16f`, resources `20.0.1.35.0`; local branch
`work/r47-wps-company-20261123`. Both synthetic encrypted-code installations
passed the WPS checks; this is not provider approval or live deployment.
Read [company WPS setup and limits](docs/R47-WPS.md) and
[the sanitized verification receipt](docs/R47-WPS-VERIFICATION.json).
Other providers need their own reviewed adapter. Keep all production WPS pending
until that company’s provider accepts its test file.


Current handover: **14 November 2026**. Canonical private repository:
[**jame17291-sys/JAKHERP**](https://github.com/jame17291-sys/JAKHERP).
The old `JameelKhab/JAKH` repository is a historical fallback. The public `jakh.net`
repository is not the place to publish private ERP code.

Current accepted deployment is **R34** on branch `work/demo-readiness-2026-11-14`.
Read [the report coverage handover](handover/demo-report-coverage-2026-11-14/README.md).
The owner confirmed successful rollout and a running R31 container; all sixteen
previously empty report entries passed targeted live browser rechecks. Do not rerun
R30 or R31. Main remains R29 pending deliberate combined release promotion;
exhaustive business-state acceptance remains incomplete.

**R44 prepared, NOT deployed (18 November 2026):** every View-as position shows its data on its dashboard, on the live R43 —
owner steps in [the R44 handover](handover/view-as-dashboards-r44-2026-11-18/README.md) (release commit
`9c4813c0c93a5bfebc0662dd0597fd3fa81dafd5`, branch `work/r44-view-as-dashboards-2026-11-18`). R43 (live since 17 November, about
13:40 UTC) stays live until it runs.

**R43 prepared, NOT deployed (17 November 2026):** the demo walkthrough fixes on the live R42 — owner steps in
[the R43 handover](handover/walkthrough-fixes-r43-2026-11-17/README.md) (release commit `213a3960bb338705d7cac0815c340190ee105593`, branch
`work/r43-demo-fixes-2026-11-17`). R42 (live since 17 November, 08:20 UTC) stays live until it runs.

**OPS user packs live (15 November 2026, 15:09 UTC):** owner-run OPS update from `d870054` passed all
five stages (`jakh-crm:5796928e1428`, schema 12, same records, fresh backup restore-tested; previous
image kept stopped as `jakh-crm-previous`). ops.jakh.net quotes the four user packs. [OPS live result](handover/ops-review-2026-11-15/live-result-summary.json).

**Website R15 live (16 November 2026, 09:42 UTC):** owner-run cut-over of `b1074fe` (content `8926d3e`):
five-section homepage, 2x product screenshots EN/AR, AI review shown as released (checks only), multi-company
on Platform; 68 pages, 0 failures through the gateway and from outside; no "Odoo" on any page. Packs unchanged.
[Website R15 live result](handover/website-r15-2026-11-15/live-result-summary.json). Do not rerun it.

**Server cleanup done (16 November 2026, 10:35 UTC):** archive-first, every item read back from the bucket
before removal: 18 stopped old ERP/PDF containers, superseded release folders and checkpoints, old tools and logs;
old OPS ERP removed for good; VM 5.9 GB → 17 GB free, Cloud Shell 3.3 GB free. Live services unchanged.
[Cleanup record](handover/server-cleanup-2026-11-16/README.md). Do not rerun it.

**Website R14 (15 November 2026, 16:03 UTC, superseded by R15):** owner-run cut-over of `e108cfc` (content `4db34ff`):
68 EN/AR pages, user packs $12/$10/$8/$6, new Portals, Data migration, Plant & equipment, Quality and
What's new pages; 0 failures through the gateway and from outside. jakh.net and OPS quote the same packs.
[Website R14 live result](handover/website-r14-2026-11-15/live-result-summary.json). Do not rerun it.

**PDF service zombie leak (15 November 2026), fixed live at 14:34 UTC:** read
[the PDF service handover](handover/pdf-service-zombies-2026-11-15/README.md). The live
`jakh-pdf-r19` (no `--init`) leaked Chromium helpers as zombies until every governed PDF failed;
the owner's 11:37 UTC restart was a stopgap. Owner-run `run_pdf_service_init.sh` (helper `a9fcf59`;
the first plan from `478a8a6` refused on R19's log rotation, nothing changed) recreated it from
the R38 image with `--init` at 14:34 UTC: PID 1 docker-init, zero zombies after EN/AR check
renders, previous container kept stopped. After R39 the same helper recreated it again from the R39
image (16 November, 06:09 UTC, passed). Do not rerun it; a second run only checks. See
[the live result](handover/pdf-service-zombies-2026-11-15/live-result-summary.json).

**Demo walkthrough (17 November 2026, on R42):** signed-in EN/AR walk from tender to payment, reports and the
consultant portal; 18 findings ranked for R43 (raw HTML in tender clarifications, certificate status not following
paid invoices, empty CVR on open, ageing demo dates, six-decimal quantities, chatter times month first…).
[Walkthrough findings](handover/demo-walkthrough-2026-11-17/README.md).

**R42 is live (17 November 2026, about 08:20 UTC) — passed:** app `jakh-demo-r42-live`, image `sha256:4c56fc8b…`, receipt
`public-r42-live-f378214334b9`; R41 kept stopped as rollback parent. [R42 live result](handover/ui-fixes-r42-2026-11-17/live-result-summary.json).
Do not rerun it. As prepared: the R40 browser-check fixes and English day-first dates
(17/11/2026, "13 Nov") on the exact live R41. Read [the R42 handover](handover/ui-fixes-r42-2026-11-17/README.md)
(owner steps in Google Cloud Shell: read-only check, R42, read-only checks; not 21:00–22:40 UTC). Release commit
**`41b7ccd300143a0777cb1c79aceb266a9f39bcfd`**, branch `work/r42-ui-fixes-2026-11-17`, controller `update_public_ui_fixes.py`, command `run_public_ui_fixes.sh`
(app `jakh-demo-r42-live`, release `jakh-demo-20261117-r42`). Chains on R41 with the two-layer build restored,
rewrites the inherited R39/R40/R41 pins, and allows exactly one checked change to the protected business values:
the default task label of existing projects gets its Arabic wording. R41 stays the rollback parent.

**R41 is live (16 November 2026, 19:33 UTC) — passed:** the ERP runs from a one-layer image proved identical to R40
(`sha256:60e93816…`, app `jakh-demo-r41-live`, receipt `public-r41-live-e072c5b93d87`); R40 kept stopped as rollback
parent; nightly golden on R41. [R41 live result](handover/flat-base-r41-2026-11-16/live-result-summary.json). Do not
rerun it. As prepared: read
[the R41 handover](handover/flat-base-r41-2026-11-16/README.md) (owner steps in Google Cloud Shell: read-only
check, R41, read-only checks; not 21:00–22:40 UTC). Release commit **`907f5b8721954d150a52fd616da1e6acc309a8be`**, branch
`work/r41-flat-base-2026-11-16`; accepts only the exact live R40 (`f777eca`, image `0b0533b9…`, 465 layers).
It changes no product file, version or record: it replaces R40's image with a one-layer copy (docker save,
layers merged by the OCI rules with exact tar bytes, docker load with R40's configuration), proved identical
before anything stops (same configuration, every file listed identically from inside each image, R40's own
start guard passing on the copy), then runs R40's full recipe and gates. R40 stays the rollback parent. The
next release builds on R41 with two-layer builds again (`U.build_overlay = R41.COMPACT_BUILD`).

**R40 is live (16 November 2026, about 06:47 UTC) — passed:** see
[the R40 live result](handover/brand-grants-r40-2026-11-15/live-result-summary.json): app
`jakh-demo-r40-live` (image `0b0533b9…`, receipt `public-r40-live-0fbf4490dff7`), no "Odoo" on the
sign-in page (EN/AR), Home, Settings or portal home; warehouse 1 named Sandstone Fit-Out LLC; portal demo
grants in place; nightly golden on R40 with AI review switched on (checks only; on the demo it shows to
visitor accounts with valid demo access). R39 kept stopped as rollback parent. Do not rerun R40. **The
next ERP release must be the flattened base image. Extend the demo portal grants before 12 February 2027.**

**R40 browser-check fixes (16 November 2026) — source only, not deployed; prepared as R42 (above):** branch
`work/r40-ui-findings-2026-11-16`; read [the handover](handover/r40-ui-findings-2026-11-16/README.md).
Portal counts with singular/dual/plural in EN/AR, Arabic task label and default stages (new and existing
projects), English names no longer cut at their start on Arabic project cards, `<html lang>` set; English
dates now read day/month/year and "13 Nov" (owner decisions, 17 November). jakh_core 20.0.2.31.0, jakh_portal 20.0.3.0.5,
jakh_branding 20.0.1.20.2. Based on `2e9251a` (R41 live). **Ship in R42 or later, chained on R41**
(`update_public_flat_base`, image `sha256:60e93816…`, receipt `public-r41-live-e072c5b93d87`).

**R39 is live (16 November 2026, 04:23 UTC) — passed; superseded by R40 (above):** see
[the R39 live result](handover/speed-names-r39-2026-11-15/live-result-summary.json): app
`jakh-demo-r39-live` (image `49d26038…`, receipt `public-r39-live-700a17a1c1d6`), companies **Sandstone
Fit-Out LLC** and **Sandstone Contracting LLC**, nightly golden on R39, PDF service moved onto the R39
image at 06:09 UTC (zero zombies), R38 kept stopped as rollback parent. Do not rerun R39, its cleanup or
the PDF helper. Browser acceptance still open.

**R40 (prepared 15 November 2026; live 16 November, see above):** read
[the R40 handover](handover/brand-grants-r40-2026-11-15/README.md) (owner steps in Google Cloud Shell:
read-only check, R40, read-only checks). Release commit **`f777eca5cdcb3076399e9e612b22463ed102044c`** (re-chained on the R39 retry; first
prepared as `af071fa`), branch `work/r40-brand-grants-2026-11-15`; accepts only the R39 retry `a4aac1d`
(image and receipt adopted from the running app and compared exactly); R39's version table follows R40's
versions and stale inherited pins are refused. Owner decisions: **no "Odoo" in what people see** (every
translated web-client text in every bundle, field labels/help, error messages, native data, emails,
guest pages, kiosk, upsells; licence names and notices kept; the remaining few are listed), the
**warehouses named after the old companies** take the Sandstone names (names only, codes and document
numbers unchanged), and **portal demo grants** (Subcontractor grant for Vinod Pillai on Marina Gate,
client end date 12 Feb 2027, fictional RFIs/submittal/NCR on Crescent Tower). **Extend the demo grants
before 12 February 2027.** 465 of 470 image layers: **the next release must be a flattened base image.**

**R39 (prepared 15 November 2026; live 16 November, see above):**
read [the R39 handover](handover/speed-names-r39-2026-11-15/README.md) (owner steps in Google
Cloud Shell: read-only check, optional archive-first cleanup of stopped runs, R39, then the PDF helper
rerun, then read-only checks). Release commit **`a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0`** (retry: run 1 of `14d71b0`
stopped safely in its rehearsal on R38's inherited `jakh_ai` version pin; live R38 unchanged), branch
`work/r39-speed-names-2026-11-15`; accepts only
the exact R38 (`37d2e7b`, image `e928ad9f…`, receipt `public-r38-live-69bfccb5b8a1`). It ships the
speed review below, the AI review panel's Arabic labels (`jakh_ai 20.0.1.4.2`) and the PDF service's
process-group cleanup, and gives the demo companies their permanent names: "JAKH Contracting LLC" →
**Sandstone Contracting LLC**, "My Company" → **Sandstone Fit-Out LLC** (a recorded demo-phase step;
the new app's startup facts, nightly golden and nightly reset carry the new names). **Do not rename
the demo companies by hand:** the app's startup guard pins the retained company's name, so a hand
rename makes restarts and the nightly reset refuse until it is undone. 463 of 470 image layers.

**Speed, load and dead-code review (15 November 2026), ships in R39 (above):** read
[the performance review](handover/performance-review-2026-11-15/README.md). The Reports hub
dropped from ~160 to 25 SQL queries per load, the home dashboard, cash projection and
Designer shortcuts were batched, unused AI helpers and CSS were removed, and the gateway
cookie/CDN-cache and worker-capacity recommendations are listed.

**Previous R32 deployment:** image `sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`,
actual deployed source `e3eb49c41696c723445b196ea2a4fc66345f1498`, receipt
`public-r32-live-838deb5877cd`. Backup/restore gates passed, both timers are active,
and R31 rollback is retained. Later prepared icon/topbar changes must not be
assumed deployed. Read the [cleanup recovery observation](handover/server-cleanup-2026-11-14/r32-protected-recovery-observed.json).
Do not rerun the R32 deployment; exhaustive browser acceptance remains incomplete.

**Owner-confirmed R33 deployment completed successfully:** source
`efc050280f445bc0a6cac204b7aba50c58413d7f`, receipt folder
`public-r33-live-5b913aafe806`, service exit 0 at 01:18:49 Dubai on 15 November.
Backup/restore gates passed and R32 rollback is retained. The journal tail does
not supply the full image or fresh container inspection; exhaustive browser
acceptance remains incomplete. Read the [completion observation](handover/server-cleanup-2026-11-14/r33-completion-observed.json).
Do not rerun R33. The next cleanup must use the revised progress/R33-aware tool.

**R38 is live (15 November 2026, 12:09 UTC):** owner-run `37d2e7b` passed on its third run
(receipt folder `public-r38-live-69bfccb5b8a1`, `jakh-demo-r38-live` up, R37 retained for
rollback). AI review stays off until the owner switches it on in Settings. The PDF service
leak fix (helper `a9fcf59`) passed live at 14:34 UTC; see
[the R38 live result](handover/ai-review-checks-only-2026-11-15/live-result-summary.json).
Do not rerun R38.

**R37 is live (15 November 2026, 08:21 UTC):** owner-run `4a2cea0` passed (receipt folder
`public-r37-live-dd7625a20cf5`, `jakh-demo-r37-live` up, R36 retained for rollback; backups,
nightly reset and performance gates passed); see
[the R37 live result](handover/portals-review-2026-11-15/live-result-summary.json).
Do not rerun R37. R38 (AI review checks-only) is optional and next.

**R36 is live (15 November 2026, 07:23 UTC):** owner-run `283fb20` passed (receipt folder
`public-r36-live-10b2d5ed7835`, `jakh-demo-r36-live` up, R35 retained for rollback; backups,
nightly reset and performance gates passed); see
[the R36 live result](handover/apps-cleanup-r36-2026-11-15/live-result-summary.json).
Do not rerun R36; run R37 next.

**R35 is live (15 November 2026, 06:34 UTC):** owner-run `b3e8bd0` passed (receipt folder
`public-r35-live-c9a74c247ba7`, `jakh-demo-r35-live` up, R34 retained for rollback); see
[the R35 live result](handover/recording-settings-r35-2026-11-15/live-result-summary.json).
Do not rerun R35; run R36 next.

**Next owner releases, in this order, one at a time — R35, then R36, then R37
(re-cut 15 November 2026):** the owner's first R35 run (`3ec454b`) stopped at the image
build before anything live changed: live R34 has 453 image layers and a file-by-file build
passed the overlay mount limit. All three now build in two layers through
`deploy/release/compact_overlay.py` (expected layers R35 455, R36 457, R37 459; it refuses
results above 470, so a flattened base image is needed after about seven more releases).
Do **not** run `3ec454b`, `9de4148`, `cdb9e2e` or `7c41fd5`.

- **R35 recording settings** (`jakh_meeting 20.0.1.0.2`): clear readiness messages, explicit
  public-demo recording restriction, responsive layout, EN/AR. Release commit
  `b3e8bd03e3bfa35414591414588dafa4b0d7f56b`, branch `work/r35-compact-build-2026-11-15`;
  owner command in the [recording settings handover](handover/recording-settings-r35-2026-11-15/README.md).
- **R36 read-only Apps page** (`jakh_branding 20.0.1.20.0`): `/jakh/apps` no longer lists paid
  vendor placeholders or shows vendor pricing/store links, marketing descriptions or
  Activate/Upgrade/Uninstall buttons; Module Info and attribution stay. Release commit
  `283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`, branch `work/r36-r37-compact-2026-11-15`;
  accepts only R35 `b3e8bd0`. [R36 handover](handover/apps-cleanup-r36-2026-11-15/README.md).
- **R37 consultant and supplier portal corrections** (`jakh_portal 20.0.3.0.3`): a viewer-level
  subcontractor contact can no longer submit payment applications, portal tables no longer
  break words letter by letter on a phone, the subcontract upload states the real file rules,
  and View-as inspection decisions are marked. Release commit
  `4a2cea09d03ac756a34f158ae9caa7200692e77c`, same branch; accepts only R36 `283fb20`.
  [Portals review](handover/portals-review-2026-11-15/README.md), which also lists owner
  decisions on the View-as Subcontractor grant and empty Consultant registers.
- **R38 AI review checks-only mode** (`jakh_ai 20.0.1.4.1`), after R37: checks-only mode no
  longer shows leads the draft "sent to Anthropic" notice and no longer calls JAKH's fixed checks
  "AI-generated". Release commit `37d2e7b520b16fbd819258d19304c846a02e683b`, branch
  `work/r38-ai-checks-2026-11-15`; accepts only R37 `4a2cea0` (461 layers). It does **not** turn AI
  review on: afterwards the owner ticks Settings → General Settings → AI review, provider left at
  "Off (checks only)"; only leads with demo access see the button.
  [Checks-only handover](handover/ai-review-checks-only-2026-11-15/README.md), which also lists
  the owner decisions needed before the AI part itself. The performance review `3838e10` is
  **not** in R38; it needs its own R39 chained on R38.

Never run them concurrently with each other or with a cleanup. No agent deployment or live
acceptance is claimed.

**Owner-run R34 is live (15 November 2026):** every addon shows a JAKH icon instead of
Odoo's vendor app artwork in the Apps list, module pages, activity menu and Discuss
notifications (`jakh_branding 20.0.1.19.0`). Source `1f44955818ba21a70afeee5123b52171a2691c46`,
image `sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c`, receipt
`public-r34-live-b2878fd6fc45`, release `jakh-demo-20261115-r34`; backup/reset restores
verified, timers active, R33 rollback retained. Read-only live rechecks passed. Read
[the R34 handover](handover/app-icons-r34-2026-11-15/README.md). Do not rerun R34.
R33 live rechecks are in [its handover](handover/module-icons-r33-2026-11-15/README.md).
R35, R36 and R37 follow this exact R34 (see above). Never run a release
concurrently with cleanup.

The owner-confirmed R31 rehearsal cleanup removed ten unused local copies and
recovered 4.70 GB; its receipt measured 12.02 GB free. The ten temporary offsite
archives (1.07 GB) have also been removed from live storage, with bucket settings
and essential backups unchanged. Seven-day soft deletion still applies.
Read [the cleanup handover](handover/server-cleanup-2026-11-14/README.md).
Do not rerun either completed cleanup or use old cleanup commands.

The owner confirms all three scoped offsite cleanup phases completed. The latest
phase removed **49 superseded files / 8.26 GB**, checking 25 protected recovery
objects and leaving bucket settings unchanged. Do not rerun any completed cleanup.
[Exact final result](handover/server-cleanup-2026-11-14/superseded-export-live-result.json).

Live cloud storage is now **10.46 GB in 361 objects**, including **5.48 GB under
release-recovery**. Across the three phases, 18.83 GB was removed from live object
storage; seven-day soft deletion still applies. This excludes noncurrent and
soft-deleted versions. R33 recovery/backup additions explain why the final live
total exceeds the older 9.08 GB projection. Original/historical recovery,
operational retention and remaining VM artifacts still need dependency review;
overall storage minimization is not yet certified complete. The recording-settings
R35 fix is still pending after R34; run only `b3e8bd0` (see above).

Standing owner storage requirement: keep cloud storage minimal even with spare
capacity. Retired rehearsal archives are temporary safety copies, not permanent
assets. Follow the [priority and retention boundaries](handover/server-cleanup-2026-11-14/README.md#owner-storage-priority--standing-instruction);
verify live bucket rules and cleanup receipts before claiming this is enforced.

## Recover the source first

Sign in to GitHub using an account with access to this private repository, then:

```sh
git clone https://github.com/jame17291-sys/JAKHERP.git
cd JAKHERP
git switch main
git status --short
git log -1 --oneline
python3 -B scripts/verify_publish_tree.py --root . --json
```

The publication check needs only Python's standard library. It checks source, not
Git history, running services, backups or production acceptance. Do not put a token
in the clone URL. No original laptop path, Codex account, Claude memory, old virtual
environment or earlier chat is required to understand or continue the project.
GitHub and Google/Apple accounts still need their own access/recovery methods;
keep those outside this laptop and outside the repository.

| What you need | Where it is |
|---|---|
| Full maintained ERP (13 addons), schema, workflows, templates and tests | `addons/`, `scripts/`, `tests/`, `requirements/` on `main` |
| Marketing website, its build inputs and enquiry service | `website/`; read `website/AGENTS.md` |
| JAKH's own CRM / OPS sales application | `crm/`; read `deploy/CRM-RUNBOOK.md` |
| Public routing and generation | `gateway/` |
| Reproducible builds, pinned engine and dependencies, CI recipes | `vendor.lock.json`, `deploy/`, `.github/workflows/quality.yml`, `docs/CLEAN-RUNTIME.md` |
| Historical branches / old public-site source | `git fetch origin`; list `git branch -r`. The old website is on `archive/jakh-net-2026-09` |
| Earlier designs, critiques, notes, screenshots and acceptance history | `handover/`; see `handover/laptop-archive-2026-11-12/README.md` |
| Latest Data Centre browser evidence and continuity inventory | `handover/continuity-2026-11-13/` |
| Historical walkthrough videos, example CVR, captions and review pack | [Private demo media archive](https://github.com/jame17291-sys/JAKHERP/releases/tag/archive-demo-media-2026-11-13); checksum/readback receipt in the continuity folder |
| Exact official Odoo/PostgreSQL archives if upstream links disappear | [Private vendor rebuild inputs](https://github.com/jame17291-sys/JAKHERP/releases/tag/vendor-rebuild-inputs-2026-11-13); verify against `vendor.lock.json` before extraction |

Release assets require GitHub authentication and are separate from `git clone`.
Download them through the signed-in Release page, or an authenticated GitHub CLI.
Preserve original licenses and notices. Recreate Python, Node, PostgreSQL and native
compiler tools for the new OS; do not copy an old Mac environment to Linux/Windows.
The CI workflow is the detailed executable environment recipe. Follow
[RELOCATION](deploy/RELOCATION.md) for fresh customer installation and private state
transfer. Use a new, explicitly marked synthetic target for native tests.

## Current source and live state are different

The preceding owner-confirmed R30 release completed on 14 November at 12:14:43 UTC:

- Source `47a7c9edef7e3bbf359be5c18308b2a7182ad304`, image
  `sha256:948df81fd23f49178d44c747f6af4bdd5c24fa18007b76142d0569681e5b44fb`.
- Exact successful unit `jakh-demo-readiness-20261114T114632.service`, receipt
  `public-r30-live-0fc79938e308`, release `jakh-demo-20261114-r30`.
- Seven demo phases applied; replay verifies 141 record groups across 68 models.
  Fresh full-product customer initialization/restore passed without fictional
  business data. Preservation, PDFs, timing, backup/reset restores and timers passed.
- [Sanitized host evidence](handover/demo-readiness-2026-11-14/live-host-acceptance.json).
  The owner signed in and the live audit resumed; sixteen report-data gaps need
  the prepared R31 correction and live recheck. Do not claim all screens/buttons certified.

The preceding accepted parent was **R29**, completed on 13 November UTC / 14 November Dubai:

- Exact app `jakh-demo-r29-live`, source `9f571e7ec0cbecdcdff913309d14bc224881892e`,
  image `sha256:72220e724abf8d455a3386cf2f814a6d6cdb650256210c3fa6f55b09bc228362`.
  Owner confirmed running on 14 November; 12 GB free on the current disk.
- Owner journal: `jakh-browser-review-20261113T201618.service` deactivated
  successfully; receipt `public-r29-live-138663fff911`.
- The receipt reports 2,102 compiled bilingual views, 938 unique button bindings,
  valid Settings initial choices and timesheet WBS SQL reads. Preservation,
  PDF, performance and backup/restore guards passed. Browser acceptance and
  business-button execution remain incomplete; no demo enrichment was applied.
- The exact preceding accepted R28 remains the baseline recorded below:

- App `jakh-demo-r28-live`, source `36e156ac9feb4495b92d63942079be89209be8a5`.
- Image `sha256:a77ef04db8d2d213de18e7a511ec941d0f7265247b1e6f4dcb5ea0ad6583f9e5`.
- Completed receipt `public-r28-live-d58d8dc10816`; owner reported passed guards,
  preserved original data/menus for 38 internal users, PDFs, backup/reset restores
  and retained rollback. Browser acceptance was explicitly incomplete.
- R28 includes shared table visibility, budget/material lifecycle, supplier and
  consultant workflows, and Implementation & Data Centre. Older pending-release
  descriptions below other historical headings are superseded by this observation.
- At 19:42:09 UTC the owner observed a 38G filesystem with 13G free, active
  cloudflared and freshly restarted services after a transient Cloudflare 1033.
  The cause of that restart was not established. No R29 cleanup/resize is planned.

**R29 was superseded by the owner-confirmed R30 rollout above.** Its
[handover and audit](handover/browser-review-r29-2026-11-14/README.md) include 441
recorded live checks, two shared defects affecting 19 live entry points, and 19
passing browser rechecks in the corrected isolated customer. The fixes add the
missing WBS dimension to native timesheet analytics and make blank stored AI
choices safe to load in Settings without enabling AI or changing configuration.

R29 uses `deploy/release/run_public_browser_review.sh` from its full published
commit, targeting the exact accepted R28. It overlays only four application files,
keeps all recovery/preservation/RTL/PDF/performance/backup gates and preserves
R28's now-existing material, portal and import histories. No demo reseeding or
external grant backfill. Do not use earlier R23–R28 commands against current main.
The correction has 940 native tests, 826 portable tests (no skips), frontend
regressions, assembled acceptance on two synthetic targets and actual browser
rechecks. None of these is a live R29 deployment receipt or exhaustive all-state
transaction certification. Kiosk/onboarding and arbitrary consequential live
posting/payment controls were not executed.

Read `deploy/CURRENT-RELEASE.md` newest dated entries first. Direct agent SSH was
blocked by automatic approval review; use owner-run Cloud Shell rather than
bypassing that restriction. Preserve the 30 GB capacity objective as a separate
infrastructure task; do not purge live volumes, shared PDF images or rollback.

## Permanent product decisions

- Demo and customer subscriptions use the same accepted application code, full
  module inventory and reusable feature defaults. New customers start empty of
  fictitious business records (`--without-demo`), then implementation populates them.
  Never clone and scrub the public demo as a customer starting point.
- Native role/company/project restrictions, approvals, posting, payments and audit
  remain authoritative. External portal users see only explicitly granted scope.
- Keep English/Arabic, real RTL, readable full values, compact forms, clear navigation,
  direct linked-document shortcuts and prominent actionable warnings. Red indicates
  a defined adverse condition (for example negative remaining budget), not every
  negative accounting number. Check reusable layouts across modules, not one screenshot.
- Budget provenance must identify products, quantities, approved studies/revisions,
  rates and waste allowances. Material receipt, consumption, installation, rejection,
  replacement and scrap retain traceability and actual native stock/accounting controls.
- One Implementation & Data Centre reuses existing reviewed engines. Ordinary entry
  stays available. Preview, corrections, review, atomic imports and access checks are
  mandatory. Generated approvals/accounting results are not bulk data-entry templates.
- No claim of perfect MCP, all-browser/provider acceptance, all-screen Excel coverage,
  zero future bugs, tax/localisation compliance or production acceptance without evidence.

## Private recovery is separate from code

Current live records, attachments and secrets live on the hosted VM and its private
backup system, not in GitHub. Use `deploy/RELOCATION.md`, `deploy/CRM-RUNBOOK.md`,
`deploy/offsite/jakh_backup.py` and the latest accepted release receipt. Confirm a
fresh matched backup and offsite restore before recovery or cutover. Prior restore
receipts are dated evidence, not proof today's scheduled backup succeeded.

The old laptop's 8-file private recovery directory was sealed on 13 November into
an authenticated encrypted ZIP (2,185,535,669 bytes). Its checksum and status are in
`handover/continuity-2026-11-13/private-backup-status.json`. The owner elected to upload
it manually after discovering iCloud Drive is disabled by a management profile.
**Off-laptop upload is not verified.** It is a historical recovery set, not a fresh
backup of today's live ERP/CRM. Archive and key are never in GitHub.

Restore on another trusted computer after obtaining the encrypted archive and its
separately saved key, and installing the pinned environment's `cryptography` dependency:

```sh
python -B scripts/recovery_archive.py open \
  --source /private/path/JAKH-private-recovery-2026-11-13.zip.aes \
  --key-file /separate/private/path/recovery.key \
  --output /new/private/path/recovery.zip
```

Use new output paths. Authentication failure removes partial plaintext; existing files
are never overwritten. Review the ZIP's `RECOVERY-MANIFEST.json` and contents before
extracting privately. Restored old databases/binaries are not a live recovery command;
restore into an isolated compatible destination and reconcile before use. Losing both
the key and its separate secure copy makes the encrypted archive unrecoverable.

## Resume with another AI

Paste this after opening the new checkout:

> Continue JAKH from this checkout of private `jame17291-sys/JAKHERP`. Read
> `START-HERE.md`, `AGENTS.md`, `CLAUDE.md`, the newest entries in
> `deploy/CURRENT-RELEASE.md`, the pending source handovers and requirements registers.
> First inspect Git status and destination environment. Preserve unrelated work.
> Distinguish implemented source, tested source, deployed release and customer acceptance.
> The owner-confirmed hosted release is R29, receipt public-r29-live-138663fff911;
> current work concerns demo population, feature defaults and presentation coverage.
> Read the R29 Settings/timesheet correction and audit handover. Do not run an old release
> command against main or reset an existing database. Rebuild tools from pinned sources;
> do not depend on original laptop paths or previous chat. Use isolated synthetic tests,
> preserve native permissions/financial facts, and record actual evidence. Keep all
> secrets, backups and keys outside Git/chat. Publish reviewed source to the private
> repository after the publication guard; update this handover whenever state changes.

This index, the reviewed source and dated evidence are the continuation context.
Chat histories and generated test caches are not required application dependencies.
