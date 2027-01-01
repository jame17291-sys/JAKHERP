**Repository navigation — 21 November 2026:** start from `main` in the
[`jame17291-sys/JAKHERP`](https://github.com/jame17291-sys/JAKHERP) repository (public since
the owner's decision of 19 December 2026) and
read [START-HERE](../START-HERE.md). Former feature branches, including
`plant-reports`, have been deleted after their history was retained. Branch names
in the dated release records below identify historical work; they are not
checkout instructions. This navigation correction does not approve a deployment
or change any recorded release/test result.

**Host identities — 21 December 2026:** the GCP project, VM, zone, backup bucket, project
number, public and private addresses and SSH logins in these records are now placeholders
(`<project>`, `<vm>`, `<zone>`, `<bucket>`, `<project-number>`, `<public-ip>`,
`<private-ip>`, `<private-subnet>`, `<user>`). The owner keeps the real values privately;
substitute them before running a command. Earlier commits still contain the old values.
Release scripts, tests and two hash-checked evidence files keep them unchanged.

**Server configuration — 22 December 2026:** the current release tooling no longer names the
server. The owner keeps it in one private file in Cloud Shell, `~/.jakh-demo-release/server.env`
(`chmod 600`, never committed; the tracked example is `deploy/release/server.env.example.sh`):

```
JAKH_DEMO_VM=<account>@<instance>
JAKH_DEMO_ZONE=<zone>
JAKH_DEMO_PROJECT=<project>
```

- `deploy/release/run_demo_release.sh` already read it (PRs #40 and #41).
- Every `RUNBOOK.md` that `scripts/make_release_package.py` writes now reads it first and stops
  with a message if it is missing, empty or malformed. It passes the instance name to the
  controller as `JAKH_DEMO_INSTANCE` (`systemd-run --setenv`). The generated `erp-rollout.py`
  (from `scripts/release_templates/erp-rollout.py.txt`) runs only as root on a machine of that
  name, so no generated or committed release file names the server.
- `deploy/tenants/demo.json` names its host by the label `jakh-demo-server`. The tenant tools only
  compare that label between records.
- Tests use synthetic names. Tests of historical scripts read the name from the script under
  test (`tests/pinned_server.py`).

Intentionally retained with the real values, because their SHA-256 is pinned in READMEs, manifests or
other scripts: the earlier website release scripts (`deploy/release/run_website_*.sh`),
`handover/**/release-controls/*` and other handover scripts, and the evidence files
`handover/server-cleanup-2026-11-14/release-recovery-inventory.json` and `live-result.json`.
Rewriting Git history is not allowed, so earlier commits keep the values too.

The one-time scripts of the R19–R45 demo releases, their server clean-ups and the role-centre image
(`deploy/release/run_public_*`, `update_public_*`, `deploy/cleanup/*`, `deploy/role-centre/`, their tests and
copies) were removed on 29 December 2026 at the owner's request: each had already run or been replaced by
`deploy/release/run_demo_release.sh`. Older notes still name them; Git history keeps them. Never run them again.

# 1 January 2027 — Demo ERP from `main` at `213bae50`: LIVE

Owner-run from Cloud Shell with `deploy/release/run_demo_release.sh` (owner-pasted output); `COMMITTED` at about
14:55 UTC. Run `261230-213bae5-r1`, app `jakh-demo-261230-213bae5-r1-live`, golden copy for the nightly reset
`2027-01-01T143153Z`.

- New on the demo: the Documentation app with its step-by-step guides, and the fabrication, quality and contract work
  merged up to that commit. The examples for people records were left out: they did not fit the demo's own data
  (corrected afterwards in PR #90, for the next release).
- Public check by the agent after the switch (signed out): sign-in page 200, `/web/health` 200.
- Not checked: opening the Documentation app as a signed-in person on the public address.
- The earlier release stays on the server as the way back until the clean-up (`leftovers`, then `clean <code>`).

# 30 December 2026 — JAKH CRM (ops.jakh.net): Documents page LIVE

Owner-run CRM update from `59dbd37ccf8d27dcbd7583ad275afaa759390abe` (PR #82), live between 10:57 and 11:00 UTC.
The image built from that source is `jakh-crm:e8e1c754aad2`; the one before it was `jakh-crm:dde58d4b71ba`. The
database went from schema 12 to 13, so an image-only rollback is refused; going back means restoring the
backup the update made first. The owner reported that all five stages finished, with the closing backup and
restore test; their output was not returned. The live page files were checked against the commit, and a file
was added and downloaded back unchanged. The ERP demo and the website were not part of this update.
Details: [Documents page](../handover/ops-documents-2026-12-30/README.md).

# 22 December 2026 — Demo ERP from `main`: two release-tool attempts ROLLED BACK by the tool (live demo unchanged)

The first run of the new release tool (`deploy/release/run_demo_release.sh`, PRs #40 and #41), owner-run
from Cloud Shell with the owner's go-ahead. The live demo is still `main` at `c7d6f177` (17 December).

- Restore check `jakh-backup-verify` passed at 08:02 UTC (first since the 17 December release).
- Image built from `6d3fb631`, ID `sha256:45d8e914bef3fc8c6d1452fe8a3677b817d366a8268e14ad5ab690a05cfa2bd4`,
  shipped through the backup bucket's `release-images/` folder (454 MB; the bucket object was removed).
  Streaming it over SSH earlier ran at about 160 KB/s and was stopped.
- `check 1`: READY. `rehearse 1` (run `261222-6d3fb63-r1`) passed on a networkless copy of the
  18 December golden copy: 12 JAKH apps upgraded, the Assistant and recruitment installed (5 modules with
  their dependencies), accounts and attachments unchanged.
- `start` at about 09:05 UTC: fresh copy of the live database and filestore taken and checksummed, restored
  and checked; the offline upgrade then could not open the copy's database socket (`Permission denied`).
  The tool rolled back by itself (original ERP, database, filestore and reset pointer live again by 09:08 UTC);
  the public sign-in page answered 200 afterwards.
- Cause: the switch-over sets a 077 file-creation mask, the rehearsal did not, so the socket folder was created
  root-only and the upgrade (UID 101) was refused. Fixed by setting those folders' modes explicitly and running
  check and rehearse under the same mask. The attempt's stopped containers and folder stay on the server.
- Second attempt from `94bbc440` (PR #42), image `sha256:f438dddfc70e8007ac0a43c1bdcb55e0a0d608bfc7b4a8a67c288b201665e7a5`:
  check READY, `rehearse 1` passed under the release mask, `start` at about 10:25 UTC. The live copy upgraded
  (12 upgraded, 5 installed, accounts and attachments unchanged); restoring the upgraded dump into the live
  PostgreSQL then failed and the tool rolled back by itself at 10:30 UTC (sign-in page 200 afterwards).
  A restore of that dump into a throwaway networkless PostgreSQL with default settings reproduced it:
  `out of shared memory`, hint `max_locks_per_transaction`. The restore ran in one transaction, which holds
  a lock per table and index; the new apps took the upgraded database past the default lock table.
  The rehearsal never did that restore. Fixed by restoring without one transaction (as the nightly reset
  and backup check already do) and by restoring the upgraded dump in the rehearsal too, on default limits.
  An empty `jakh_next_261222_94bbc44_r1` database is left on the live PostgreSQL by this attempt, beside
  `jakh_next_c7_*` and `jakh_before_c7_pf11` from the 17 December attempts; none is in use.

# 17 December 2026 — Demo ERP from `main` at `c7d6f177` LIVE (recorded 21 December 2026)

**Owner's read-only check, 21 December 2026** (Cloud Shell; `docker ps` and a read-only database session that
ended in a rollback; owner-pasted output): the running demo ERP app is
**`jakh-demo-main-amd64-20261217-c7d6f177-pf11-live`** (image `850b714cea50`, up 11 hours at the check). It
replaced `jakh-demo-clean-amd64-20261217-live` (image `bcb5a2b81405`, the 10 December role-centre fix rebuilt from
pinned source, see `handover/clean-image-2026-12-16/`), which was live from 17 December 06:58 UTC; no other ERP app
was running. The installed JAKH modules are
exactly the versions of `main` at `c7d6f177fdbea60238a6680f6853fc2988bde8c5` (17 December, PR #14), and no module
is waiting to install, upgrade or be removed:

| Module | Version | Module | Version |
|---|---|---|---|
| jakh_ai | 20.0.1.4.3 | jakh_mcp | 20.0.1.2.0 |
| jakh_assurance | 20.0.2.5.1 | jakh_meeting | 20.0.1.1.0 |
| jakh_branding | 20.0.1.22.4 | jakh_migration | 20.0.1.2.2 |
| jakh_core | 20.0.2.36.3 | jakh_operations | 20.0.6.29.7 |
| jakh_designer | 20.0.1.3.2 | jakh_portal | 20.0.3.3.6 |
| jakh_estimate | 20.0.2.9.1 | jakh_resources | 20.0.1.36.5 |
| | | jakh_workflow | 20.0.2.12.0 |

So the demo runs everything merged up to PR #14: the 17 December release review (#12: company scoping, demo
privacy, VAT reporting and purchasing examples) and the security and dependency patches (#13, #14).

**Not on the demo** (all merged into `main` after `c7d6f177`; none of their records exist in the demo database):
the 18 December demo test fixes (#15), the Group by and wording cleanup (#17), the JAKH Assistant phases 1–4
(#18, #20, #22, #23; `jakh_assistant` is not installed), the 19 December demo release version raise (#19, never
run), and all HR work: HR-01 to HR-07 (#24) and the synthetic year (#27), HR-08 (#26), HR-10 (#28), HR-12 (#29),
HR-13 (#30), HR-14 (#31, #32), HR-22 (#33), HR-20 (#34) and HR-23 (#35). The next demo release must be built from
a `main` that includes them and upgrade these modules from the versions above.

**Outside check by the agent, 21 December 2026** (browser, signed out): `/web/health` reports `pass`; the English
and Arabic sign-in pages return 200 (Arabic right-to-left with its RTL stylesheet); the server reports Odoo
`20.0-20261012`, the pinned build. Signed-in screens, PDFs, backups and the nightly reset were not checked here.

**How it was cut over (owner's read-only checks of 21 December 2026, owner-pasted output):** a one-off launcher
generated in the owner's Cloud Shell, pinned to `c7d6f177`, ran from 17 December 16:28 UTC. Ten attempts
(`c7-261217-1628` to `c7-261217-preview-v10`) stopped and rolled back by themselves; the eleventh
(`c7-261217-preview-v11`) took a fresh copy of the live demo at 18:13 UTC on 18 December, upgraded the copy offline,
opened a private preview, recorded the owner's decision at 18:43 and committed at 18:44 UTC. That launcher is not in
Git: it names the server, project and backup bucket, which the public repository must not carry. Each attempt
folder under `/var/lib/jakh-erp-cutover/` holds its own `rollback.json`.

**Rollback point to the state before it:** the stopped app `jakh-demo-clean-amd64-20261217-live` (kept) and the
fresh pre-upgrade copy in `/var/lib/jakh-erp-cutover/c7-261217-preview-v11/fresh-day-of/` (database dump 19.6 MB,
filestore 109 MB, with its manifest). That copy is on the server only; the newest off-server rollback copies are
from 23 November. `rollback.json` records the previous app and its module versions (`jakh_resources` 20.0.1.36.4).

**Backups and nightly reset (same checks):** the nightly reset restores golden copy `2026-12-18T181731Z`, taken for
this release (`golden.json` names the c7d6f177 app); its last run on 20 December succeeded. Daily off-server backups
ran on 19, 20 and 21 December. The monthly backup-restore check last ran on 3 December and is next due on
3 January 2027, so **no restore of a backup has been tested since this release went live**; run it before the next
demo release. 16 GB of the server's disk was free.

**Left on the server:** seven stopped attempt containers (`…-c7d6f177-live-private`, `-pf-`, `-pf8-` to
`-pf11-live-private`) and the earlier stopped apps. They share one image, so they hold little disk. Removing them is a
separate clean-up for the owner to approve; keep `jakh-demo-clean-amd64-20261217-live` while it is the rollback point.

Do not build from `main` on the assumption that the 19 December release is live: it is not.

# 17 December 2026 — Website R32 LIVE: hosting follows the JAKH-run server model

**Live (owner ran `run_website_r32.sh 1e3ed7a1…` from Cloud Shell, cutover 2026-12-17 10:12:27Z, pasted output):**
release `jakh-website-20261217-r32`, image `sha256:9a1131e0…35e3c`, parent R31 `sha256:dedb74fd…de2429`. Build and
cutover reported no failures: 76 pages OK, R31 main JS `index-D6Y9Cscl.js` retained, new main JS `index-5Yr-7MJm.js`,
ERP login 302, 1 route added. jakh.net not independently re-checked by the agent (blocked from this session).
Rollback: the R31 image. Retain R32's main JS before the next release.

Prepared earlier the same day:

Owner, 17 December 2026: website hosting wording to the onboarding guide's recommendation (client pays Google from its
own billing account; JAKH creates and runs the server; server access stays with JAKH; client owns its data); then
"Merge and prepare now". Release `jakh-website-20261217-r32`, manifest `deploy/release/website-r32.json` (76 pages,
160 redirects, 273 files), parent only the live R31 image `sha256:dedb74fd…de2429`, R31 main JS retained. Owner command
`deploy/release/run_website_r32.sh <merged main SHA>`. Terms hosting wording not yet reviewed by a lawyer. Website only.
[R32 handover](../handover/website-r32-2026-12-17/README.md).

# 16 December 2026 — Website R31 LIVE: JAKH Enterprises, customer hosting, search titles

**Live (owner ran `run_website_r31.sh f84a7d31…` from Cloud Shell, cutover 2026-12-16 08:26:18Z):** release
`jakh-website-20261215-r31`, folder `website-20261215-r31`, image `sha256:dedb74fd…de2429`, parent R30
`sha256:8ba4bbd8…c4492`. Facts, build rehearsal and cutover all reported no failures: 76 pages OK, R30 main
JS/CSS retained, ERP login 302, 2 routes added; ship sha256 `668f33b0…d158`. jakh.net checked afterwards: new
pricing title, hosting reference requirements, "© 2026 JAKH Enterprises." footer (EN/AR), partner page kept.
Rollback: the R30 image above. Merged into `main` on 16 December 2026 with the owner's yes, together with the
partner branch, so `main` now holds the live website source; R31 replaced the R23 prepared on `main` (below).

## Prepared 15 December 2026

**Live website (observed 15 December 2026):** R30 from this partner branch (`website-20261203-r30`, image
`sha256:8ba4bbd8…c4492`); website R23–R30 went live from `work/website-partners-2026-12-03` without being recorded
here or merged into `main`. The R23 prepared on `main` that day stopped at its parent gate on the VM (nothing built).
R31 (`work/website-r31-search-hosting-2026-12-15`, from `bfa2acff`): the owner's 15 December changes and the website
part of the fix list on the live R30 source, partner programme and Ask JAKH kept; parent only the live R30 image;
76 pages, 160 redirects, R30 main JS/CSS retained. Owner command `deploy/release/run_website_r31.sh <sha>`.
[R31 handover](../handover/website-r31-2026-12-15/README.md).

# 15 December 2026 — Website R23 PREPARED (not live): JAKH Enterprises, customer hosting, search titles

Owner, 15 December: company name "JAKH enterprises"; hosting is the customer's, with reference requirements on the
site; "Being found is a disaster, fix it" (JAKH is not the search word). Branch
`work/website-r23-search-hosting-2026-12-15`, release `jakh-website-20261215-r23`, manifest
`deploy/release/website-r23.json` (72 pages, 152 redirects), parent only the live R22 image `c67dc887`. Owner command
`deploy/release/run_website_search_hosting.sh` (VM stages through systemd-run). R21 main JS/CSS retained. Website
only; nothing deployed. [R23 handover](../handover/website-r23-2026-12-15/README.md).
**Superseded:** this R23 stopped at its parent gate on the VM (the live site was R30, not R22) and was rebuilt as
R31 above. Since the 16 December merge, `website_release_r23.py` and `website-r23.json` on `main` are the
3 December partner R23 (the live lineage); do not run `run_website_search_hosting.sh`.

# 10 December 2026 — Demo ERP: dashboard follow-ups, then a role-centre fix, went live (NOT recorded at the time)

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

# 9 December 2026 — Demo ERP: drag the boxes on every dashboard LIVE (18:05 UTC)

**Live:** release `jakh-demo-20261209-dashboard-order`, app `jakh-demo-r47-dashboard-order-live`, on top of the
report-order release below. Rollback: app `jakh-demo-r47-workspace-order-live` (kept, stopped) and the checked
pre-upgrade database copy in `/var/lib/jakh-dashboard-order-20261209/rollback` (the `rollback` step restores both).
The home app tiles, the section cards of the 13 area overviews, the Reports hub topics and the role-centre sections can
be dragged (or moved with the arrow, Home and End keys) into each user's own order, saved on the user
(`res.users.jakh_page_orders`); "Reset layout" restores the standard order. The Project overview uses the same shared
helper and keeps each user's saved report order. Two modules upgraded: `jakh_core` 20.0.2.36.0 and `jakh_operations`
20.0.6.29.5. Source `main` `00950100`; release files `866c43ad` (14 files: 12 replaced, 2 added).

Owner run (Cloud Shell → VM, folder `/opt/jakh-dashboard-order-20261209`): Step 1 17:51 UTC (all files and the copied
Training Library list `: OK`; 14/14 parent files; 20.0.2.35.2 and 20.0.6.29.4; PDF service healthy; 10.8 GB free,
minimum 5.4 GB); Step 2 17:53 UTC off-VM backup `2026-12-09T175209Z` restore-verified (78 users, 2 companies, 166
modules, 2,095 attachments, 1,779 filestore entries); Step 3 17:54–17:59 UTC rehearsal passed (new field, Arabic, compiled
backend styles left to right and right to left and scripts carry the drag helper), unchanged before/after: 78 users,
429 group links, 202 preset groups, 1 extra group, 195 group inheritances, 2,625 access rules, 729 menus, 189 server
and 68 scheduled actions, 138 parameters, 270 table counts, 166 modules; Step 4 18:01–18:05 UTC: rollback copy, live
upgrade, the same checks on the live database (one user's saved Project overview order kept), app switched, PDF
service healthy.

Browser check (Claude, signed in as the owner, about 18:06–18:20 UTC): home screen 16 tiles with grips, arrow-key move
announced and kept after a reload, "Reset layout" restores the standard order; Projects overview 11 cards, arrow-key
move and a real mouse drag; Reports hub 13 topics, Home key; Arabic (right to left): the saved hub order carried over,
Arabic grip labels, hint, announcement and reset button, the left arrow moves forward; Project overview 13 reports with
Arabic grips. No browser errors. Everything left in the standard order and the interface back in English. Not checked
in the browser: role-centre sections (the owner's account has no designation; covered by the frontend tests and the
compiled-bundle check). The side-menu app list keeps the standard order (by design: only the page boxes move).

# 9 December 2026 — Demo ERP: drag the Project overview reports LIVE (13:15 UTC)

**Live:** release `jakh-demo-20261208-workspace-order`, app `jakh-demo-r47-workspace-order-live`, on top of the
checked-fixes release below. Rollback: app `jakh-demo-r47-checked-fixes-live` (kept, stopped) and the checked
pre-upgrade database copy in `/var/lib/jakh-workspace-order-20261208/rollback` (the `rollback` step restores both).
Every report on a project's Project overview can be dragged (or moved with the arrow keys) into each user's own order,
saved on the user (`res.users.jakh_workspace_order`); "Reset layout" restores the standard order. One module upgraded:
operations 20.0.6.29.4. Source `main` `8b7c9ad6` + `a6520dd6`.

Owner run (Cloud Shell → VM, release files `29d6f08e`, folder `/opt/jakh-workspace-order-20261209b`): two earlier
packages stopped safely at their checks (the build's `odoo` → `jakh_erp` Python rewrite; the Training Library rebuilt
on 2–3 December, which the owner confirmed as intended and which is now pinned: 189 lessons, 756 files, list
`aa84c515…`). Step 1 12:36 UTC (6/6 parent files, 20.0.6.29.3, PDF service healthy, 13 GB free); Step 2 12:24 UTC
off-VM backup `2026-12-09T122359Z` restore-verified (78 users, 2 companies, 166 modules); Step 3 rehearsal passed,
unchanged before/after: 78 users, 429 group links, 202 preset groups, 1 extra group, 195 group inheritances, 2,625
access rules, 729 menus, 189 server and 68 scheduled actions, 138 parameters, 270 table counts, 166 modules; new
nightly golden saved (10.8 GB free after). Step 4 13:12–13:15 UTC: rollback copy, live upgrade, the same checks on the
live database, app switched, PDF service healthy.

Browser check (Claude, signed in as the owner, 13:18–13:25 UTC): Marina Gate Residences overview shows 13 reports with
grips in the standard order; arrow-key move and a mouse drag both move a report; the order survives a reload (saved
on the user); "Reset layout" restores the standard order (left at standard). Arabic was checked by the release on the
server, not in the browser. Record: `handover/workspace-report-order-2026-12-08/README.md`.

# 3 December 2026 — Prepared, not live: referral partner programme and website assistant (website R23, OPS update, new inbox)

Owner: partner landing page with 20% commission, a referral portal and a short agreement; the new JAKH mailbox for all
website and OPS notifications. Branch `work/website-partners-2026-12-03`: website R23 (`jakh-website-20261203-r23`,
76 pages / 160 redirects, parent only the live R22 image `c67dc887…`), OPS gains "Partner application" and "Partner
referral" and keeps the live Training Library link, and `website_inbox.py` sets the inbox on the same website image.
R23 also adds Ask JAKH: a free bilingual FAQ menu with typed suggestions, plus optional Cloudflare Workers Free AI
only after an explicit visitor action and verified free-plan configuration with `run_website_chat_key.sh`; and it now copies `server/enquiries.mjs` into
the image (earlier releases copied only `server/index.mjs`). One owner command,
`deploy/release/run_website_partners.sh <commit> <inbox>`, then optionally the key step. Nothing deployed.
[Handover](../handover/website-partners-2026-12-03/README.md).

# 3 December 2026 — Website R22 LIVE (16:39 UTC): jakh.net answers unknown addresses itself

Owner: "check SEO for jakh.net and fix anything required". All 72 pages were in order; unknown addresses on jakh.net
were redirected to the demo ERP. Now only the ERP's own paths (61 route prefixes and `/<module>/static/`) keep that 302;
every other address gets a bilingual "Page not found" page with a real 404 and `noindex`, `/favicon.ico` is the JAKH
icon, and the website serves only public files. Commit `b70e33b3`, image `sha256:c67dc887…13f7697`, parent R21 image
`0c8338e8…` kept for rollback. Rehearsal and cut-over checks passed; the outside check of all 72 pages found them
unchanged. Record: `handover/website-r22-2026-12-03/README.md`. Google Search Console: Domain property and sitemap
set up by the owner the same day (owner's report, not independently checked); Bing not wanted.

# 2 December 2026 — Demo ERP checked fixes LIVE (11:34:59 UTC)

**Live:** release `jakh-demo-20261202-checked-fixes`, app `jakh-demo-r47-checked-fixes-live`, on top of the native-PDF
release below. Rollback: app `jakh-demo-r47-native-pdf-live` (kept, stopped) and the checked pre-upgrade database copy
in `/var/lib/jakh-checked-fixes-20261202/rollback` (the `rollback` step restores both). It ships the fixes of
`handover/main-live-sync-2026-12-02/README.md`: Arabic for project correspondence, the mail icon, role-centre and H03
names, payroll history, Excel decisions. Six modules upgraded: assurance 20.0.2.5.1, core 20.0.2.35.2, migration
20.0.1.2.2, operations 20.0.6.29.3, portal 20.0.3.3.6, resources 20.0.1.36.4.

Owner run (Cloud Shell → VM, release files `7741c7e8`): Step 1 11:23 UTC (six `OK`, 32/32 parent files, 7.0 GB free);
Step 2 11:25 UTC off-VM backup `2026-12-02T112421Z` restore-verified (78 users, 2 companies, 166 modules); Step 3
11:30 UTC rehearsal on the nightly baseline passed, unchanged before/after: 78 users, 429 group links, 202 preset
groups, 2,625 access rules, 729 menus, 189 server and 68 scheduled actions, 138 parameters, 270 table counts; new
nightly golden saved. Step 4 11:31–11:35 UTC: rollback copy, live upgrade, the same unchanged check and fix checks on
the live database, app switched, PDF service healthy. Browser check by the owner: pending.
Record: `handover/erp-checked-fixes-2026-12-02/README.md`.

Server clean-up afterwards (owner-run, archive-first, 15:44–16:29 UTC): free disk 6.7 GB → 16 GB of 38 GB; retired
release apps, folders, volumes, twelve golden copies and the build cache removed; live, rollback, CRM, website, gateway,
PDF services and every image kept. Record: `handover/server-cleanup-2026-12-02/README.md`.

# 2 December 2026 — Demo ERP: quotation, pro forma and invoice PDFs LIVE

**Live since 2 December 2026, about 06:00 UTC:** release `jakh-demo-20261201-native-pdf`, app
`jakh-demo-r47-native-pdf-live` (rollback app `jakh-demo-r47-learning-library-live` kept; no database change). Every
standard document (quotation, pro forma, sales order, invoice, purchase order, delivery slip) now prints through the
sandboxed PDF service when wkhtmltopdf is absent; before, Download showed HTML, "Send PRO FORMA Invoice" failed and the
customer portal answered 422. One file changes in the image: `addons/jakh_operations/models/pdf_renderer.py`.
**Owner browser check, 2 December 2026: "it's working".**

Source and record: branch `work/native-pdf-live-2026-12-01` (release files `50161de`, rehearsal check `9309c83`,
record `d415635`), hand-over `handover/native-pdf-live-2026-12-01/README.md` on that branch. The fix was first
prepared against `main` (`work/native-pdf-2026-12-01`); its image build was refused on the VM because the live runtime
is built from `handover/2026-11-26-laptop-continuity` (`jakh_operations` 20.0.6.29.2), not `main` (20.0.6.25.1).
Owner run: off-VM backup restore-verified 05:40 UTC (78 users, 2 companies, 166 modules); rehearsal S00011 passed
05:58 UTC after correcting a check that assumed a `.o_main_table` stylesheet rule; promotion 06:00 UTC with the PDF
service healthy; 7.49 GB free before the switch. The failed rehearsal's private copy is kept (moved, not deleted)
under `/var/lib/jakh-native-pdf-20261201b/failed-20261202T0543/`.

**`main` now contains the live ERP source** (main/live sync, 2 December 2026,
`handover/main-live-sync-2026-12-02/README.md`): commit `cf1ea42e` rebuilds byte-identical to the live image; the
fixes committed after it are in `main` but not live until the next ERP release. Retention (28 November brief): the
rehearsal added a golden copy; keep the newest two, archive-first; the first attempt's `/opt/jakh-native-pdf-20261201`
and `/var/lib/jakh-native-pdf-20261201` folders can go then.

# 1 December 2026 — Website R21 LIVE: search and sharing fixes

**Website R21 LIVE since 1 December 2026, 12:22 UTC: commit `5836e9d0`, image `sha256:0c8338e834958288ac5e3b1e592e6c7e2725b7b78e27b58d2bd497a87bb19869`, parent R20 `c6901667`. Main JS `index-D_ucrk4_.js`, CSS `index-D-gwW7X9.css`, vendor `vendor-vf9zdaai.js`. Owner run in Cloud Shell: build matched the manifest; facts (VM disk 7.5 GB free, ERP login 302), isolated rehearsal 72 pages and cutover 72 pages with no failures, 15 routes added, R20 assets still served. The first attempt stopped before any upload because Cloud Shell had no active gcloud account; `gcloud auth login` fixed it. Outside check (12:23–12:30 UTC, through Cloudflare): all 72 sitemap pages 200 and byte-identical to the reviewed build (the English homepage first came from Cloudflare's 5-minute cache, then matched), sitemap identical, site icon on every page, icon and all 10 guide share images 200, R20 main JS/CSS still 200, redirects 308, ERP sign-in 302; the SEO audit found no heading, canonical, language-pair, duplicate or metadata issue.**

Prepared: From the owner's SEO check of jakh.net ("Check JAKH ERP SEO is set up perfectly", then "Yes"): site icon on every page, each guide shares its own 1200 x 630 image, breadcrumb data uses Home/Resources/Solutions, all six commercial guides linked from their solution page, no skipped heading levels, Pricing breadcrumb contrast, eight shorter titles (owner-approved). Branch `work/website-r21-seo-2026-12-01`, release `jakh-website-20261201-r21`, folder `website-20261201-r21`, manifest `deploy/release/website-r21.json` (72 pages, 152 redirects), parent only the live R20 image `c6901667`. Owner command `deploy/release/run_website_search_fixes.sh`. R20 main JS/CSS retained. Website only; nothing deployed. [R21 handover](../handover/website-r21-2026-12-01/README.md).

# 30 November 2026 — Arabic Training Library LIVE (Codex release; recorded, not redeployed)

ERP release `jakh-demo-20261130-learning-library`, container `jakh-demo-r47-learning-library-live`, `jakh_branding` 20.0.1.22.2, built by Codex as two overlays on the R47 document-control release (`e91d4725ef6a` → `jakh-demo-20261130-arabic-training`, image `2ee26286e389` → learning library). ERP → Help & Product Information → Training Library: 10 learning paths, 102 courses, 1,050 catalogue entries, 871 unique Arabic lessons (12:02:10), Dashboards last. Media on the attached 20 GiB disk `jakh-arabic-training-media`. OPS has an "ERP Training Library" link (`jakh-crm-live`, image `e6779999afed…`, previous `67e23293d0d1…` kept stopped). Scheduled rule 2 ("Plan the handover before a project ends") fixed in live data: delegated server action 1034 given `base.group_system`, captured in the nightly golden. ERP backups `daily/2026-11-30T090925Z`, `T112346Z`, `T114419Z` and OPS `crm/daily/2026-11-30T100051Z` passed isolated restores before each change.

Recorded by Claude from Codex's handover: deployed patches, scripts, media manifest and evidence in [handover/training-library-live-2026-11-30](../handover/training-library-live-2026-11-30/README.md). Checked at recording (30 Nov about 12:30 UTC): sign-in 200, `/jakh/help/training` 303 to sign-in, OPS 200, archive hashes match. **Open:** post-reset check after the 1 Dec 02:00 Dubai reset (rule 2 running on its own, signed-in library and OPS link); the live R47 source since 23 Nov exists only as overlays on the laptop, not in Git; other scheduled Designer rules can hit the same permission error; no rehearsed media-disk restore. Do not redeploy or rerun these overlays.

# 28 November 2026 — Demo-data clean-up done: 2.3 GB → 8.8 GB free (77%)

Second run (unit `jakh-clean-demo2-20261128`, success, 11 min 23 s). Archived to `gs://<bucket>/release-recovery/server-cleanup-20261128/` with read-back hash, then removed: old golden copies back to 26 October (the newest two kept; 17 Nov 13:36 and 30 Oct 15:04 kept because reset files name them) and 15 replaced R47 release folders. Kept because containers still mount them: `jakh-r47-existing-demo-20261123`, `jakh-r47-live-20261123`. Active timers seen: `jakh-demo-reset.timer` (02:00 UAE) and `jakh-sandstone-onboarding-20261127.timer` (runs from the kept post-reset folder). Demo sign-in, jakh.net, portal and OPS answered afterwards. Archives expire with the bucket lifecycle (about 35 days). The first run stopped safely on a check that mistook the always-active reset timer for a running reset.

Owner asked why the disk filled again after the 16 November clean-up. Measured: ERP images share almost all layers (each adds KB to 10 MB); the growth is demo data the R47 release process never prunes: `/var/lib/jakh-demo-reset` 5.5 GB (golden copies, one per demo release) and /var/lib folders of replaced R47 releases about 4.3 GB. `deploy/cleanup/server_cleanup_demo_data_20261128.sh` (SHA-256 `50d11b4b73a2519648c8c2a42a6f77a99d24d9af3328c96490a9fc236badf77b`; first attempt stopped: the reset check also matched the always-active reset timer, now services only) archives to `gs://<bucket>/release-recovery/server-cleanup-20261128/` with read-back hash before removal: all but the two newest golden copies (keeping any a unit, timer, cron, link or reset file names) and 17 replaced release folders (keeping any a container mounts). Keeps document-control, onboarding, post-reset, doc-baseline, crm and caches. Refuses unless the live demo is document-control on e91d4725ef6a, or while a reset runs. **Recurring fix for the R47 release tooling:** keep only the last two golden copies and rollback folders.

# 27 November 2026 — Older R47 rollback point retired: freed nothing (2.3 GB free)

Run by the owner (unit `jakh-retire-20261127`, success). The project-company container and image tags were removed, but the image's unique size was only 25.9 kB: its layers are shared with the onboarding rollback and the live image. The earlier estimate of up to about 1 GB was wrong. Only the onboarding rollback remains. Demo sign-in and jakh.net answered afterwards. Lasting fix recommended to the owner: resize the boot disk.

Owner chose "option 2". `deploy/cleanup/retire_r47_project_company_20261127.sh` (SHA-256 `affcecba…5bde06`) removes the stopped `jakh-demo-r47-project-company-live` container and image `7082bb4d5702` tags, only if the live demo is document-control on `e91d4725ef6a`, the onboarding rollback is stopped on `285686f952ef`, and no service or timer names it. Stated once to the owner: the live demo had run about 8 hours, and afterwards only one rollback point remains.

# 27 November 2026 — ERP image clean-up done: 1.7 GB → 2.3 GB free

Run by the owner (unit `jakh-clean-erp-20261127`, success, 15 s): 22 stopped containers and 15 image IDs removed; gateway image kept (in use). Only 0.6 GB freed: the removed R47 images share most layers with the kept live document-control image and its two rollbacks, so those layers stay. Demo sign-in, jakh.net, portal and OPS answered afterwards. Further space would need a disk resize or retiring a rollback point; not done.

Owner: "Yes, prepare it". `deploy/cleanup/server_cleanup_erp_20261127.sh` (SHA-256 `e7a78b3cf31b6617e235d89db0f8750290724be54e65aa6ae2286e0539b74281`): removes 22 STOPPED superseded ERP containers (R47 attempts of 23–26 Nov, failed R47 first-install attempts, R40–R42 demos), each only if still stopped and on the image observed on 27 Nov and not named by a service or timer, then the images no remaining container uses. Refuses unless the live demo is `jakh-demo-r47-document-control-live` on image `e91d4725ef6a`. Keeps the live demo, its rollbacks onboarding (`285686f952ef`) and project-company (`7082bb4d5702`), the stopped R43 demo and image, the fresh-* test runs, PDF/CRM/access-presets services, all volumes and all release folders. Images are not archived (rebuildable from Git).

# 27 November 2026 — Server clean-up done (website-owned part): 934 MB → 1.7 GB free

Run by the owner at about 19:50 UTC (systemd unit `jakh-clean-20261127`, success): website release folders R14–R18 archived to the bucket, read back and removed; eight unused website image tags removed; journal vacuum freed 0 B (the 1.1 GB in /var/log is not archived journal files). jakh.net and the demo sign-in answered afterwards. The ERP images (about 10 GB, R47 chain) remain the main use of space and need the R47 release owner's agreement.

VM disk 934 MB free (38 GB, 98%). Owner: "Yes, clean the server". `deploy/cleanup/server_cleanup_20261127.sh` (SHA-256 `ec5104f9…093b45`, run through systemd-run): streams website release folders R14–R18 to `gs://<bucket>/release-recovery/server-cleanup-20261127/`, reads each back and hash-matches before removal (bucket lifecycle about 35 days); removes website image tags R15–R18 that no container uses; trims the journal to 200 MB. Refuses unless the live website is R20; keeps any folder a container, service or timer uses. Not touched: ERP images (about 10 GB in all, mostly R47 work), stopped ERP containers, volumes, ERP release folders (public-r39…r43, maintenance-20261030-r14 named by the reset tool), website R19, the DMS release (R20's rollback) and R20.

# 27 November 2026 — Website R20 LIVE: review fixes on the live document-management build

Website R20 LIVE since 27 November 2026, 19:22 UTC: commit `0441b3e3`, image `sha256:c6901667e9a154b50e1dced37a646bbdca24369eb7f5999606a528b64cab5fc6`, parent `sha256:386735e676bf481997cf766a12b36d42c51bb94234131fadb1e0bfe0f9cea913` (the off-tooling document-management release, Compose folder `website-20261127-dms`, serving the accepted live-build files). Main JS `index-oKxDbi29.js`, CSS `index-DYNbQW_8.css`, vendor `vendor-vf9zdaai.js`. Cutover: 72 pages OK, earlier assets still served, no failures, ERP login 302. **VM disk only 1.0 GB free at facts** (5.0 GB at R19 the same morning). Outside check (through Cloudflare): new tiles, AI reason, About wording, Arabic link label, Document Management section, pricing teaser; /en|ar/whats-new 308 to Platform; R19 and live-build main JS still 200. Two extra owner reruns stopped safely (SSH closed; existing release folder refused a second copy).

The live site was changed outside the release tooling (Cloudflare build, document-management section). R20 carries those edits and accepts only R19 or that exact build as parent. Branch `work/website-r20-review-2026-11-27`, manifest `deploy/release/website-r20.json` (72 pages, 152 redirects). [R20 handover](../handover/website-r20-2026-11-27/README.md).

# 27 November 2026 — Cloud Shell tidied: 373 MB → 2.1 GB free

Owner request "help me tidy the cloud shell disk". Ten items from earlier ERP work (21 Nov build folder `jakh-quarterly-q261121a`, two evidence bundles, `jakh-r47-live-copy-261121`, 20 Nov test folders and packages) were streamed to `gs://<bucket>/release-recovery/cloud-shell-20261127/<name>.tgz`, read back and SHA-256-matched before removal (`sudo tar`; one socket in the live-copy folder skipped by tar). `~/.cache` and `~/gopath` removed (rebuildable caches). Kept: `jakh-publish-dcwaWA`, `odoo_20.0.20261012.tar.gz`, `jakh-demo-r19-c95dc714`, `jakherp-r6`, R47 hardware/protection/serving folders and the three R47 final packages, `.gemini`. Cloud Shell's active gcloud configuration had a blank account; fixed with `gcloud config set account` (the owner's account).

# 27 November 2026 — Website R19 LIVE: clearer menu, plain headings, Why JAKH

Website R19 LIVE since 27 November 2026, 06:46 UTC: commit `f8cad7a7`, image `sha256:ef43b8796eb35ffd6b2a30819fbeb6f97d43a9e2d1534e57fb8c1616dcc56902` (parent R18 `4a2c09dd`), main JS `index-CdrJC-2m.js`, CSS `index-CkP2PsRe.css`, vendor `vendor-DQqx05sg.js`. Cutover: 74 pages OK, R18 assets still served, no failures, ERP login 302; VM disk 5.0 GB free at facts. Outside check: Why JAKH block EN/AR, Product/Countries menu headings EN/AR, plain Solutions and Product tour headings, pricing teaser and pages, all pages 200.

Branch `work/website-r19-clarity-2026-11-27`, release `jakh-website-20261127-r19`, manifest `deploy/release/website-r19.json` (74 pages, 150 redirects), parent R18 `4a2c09dd`. [R19 handover](../handover/website-r19-2026-11-27/README.md). Website only.

# 27 November 2026 — Website R18 LIVE: pricing back

Website R18 LIVE since 27 November 2026, 06:13 UTC: commit `2daba446`, image `sha256:4a2c09ddcd4a96a6fc128cf507539e9ec61087cc2c10002385502d55059582fc` (parent R17 `759db83c`), main JS `index-kcTEqmeS.js`, CSS `index-CF7UjLxU.css`, vendor `vendor-DQqx05sg.js`. Cutover: 74 pages OK, R17 assets still served, no failures, ERP login 302; VM disk 5.7 GB free at facts. Outside check: EN/AR pricing pages 200, old pricing short addresses 308 to the pricing pages, homepage pack teaser and Pricing menu, terms quote US$12, offer metadata on the pricing page, all R17 pages 200. Two later reruns by the owner stopped safely (SSH closed; the existing release folder refused a second copy).

Owner: "i changed my mind, return the pricing to the website". Branch `work/website-r18-pricing-2026-11-27`, release `jakh-website-20261127-r18`, manifest `deploy/release/website-r18.json` (74 pages, 150 redirects), parent image R17 `759db83c`. [R18 handover](../handover/website-r18-2026-11-27/README.md). Website only.

# 23 November 2026 — Website R17 LIVE: no pricing; people, payroll, WPS and Saudi Arabia

Website R17 LIVE since 23 November 2026, 06:01 UTC: commit `7fbedfe2`, image `sha256:759db83c9cce4eb682bdcd9327085fb9ffa8590bffe5072300baae75a58e83aa` (parent R16 `5ffab24e`), main JS `index-Bp5ugR_a.js`, CSS `index-DmVIa5xQ.css`, vendor `vendor-DQqx05sg.js`. Cutover: 72 pages OK, R16 assets still served, no failures, ERP login 302. Outside check from the Mac: EN/AR home, Saudi Arabia, AI, People & payroll, Platform, terms, demo and sitemap 200; old pricing addresses 308 to the demo page; hero names Saudi Arabia in EN and AR; no price or pricing link (only the estimate's "pricing basis").

Was prepared on branch `work/website-r17-no-pricing-2026-11-22` (from the live
R16 source `e16a8794`), release `jakh-website-20261122-r17`, folder `website-20261122-r17`, manifest
`deploy/release/website-r17.json` (72 pages, 152 redirects). Owner (22 November): no pricing anywhere; R44 to R47
features placed where they belong with no "new" label; WPS listed although not live; new Saudi Arabia, People & payroll and AI pages; Platform page as a hub; other
ERP features the site never mentioned added to their pages. `/en/pricing*` and `/ar/pricing*` forward to the demo
request page (no gateway route removed). Accepts only the live R16 image `sha256:5ffab24e…2fe5`. Owner command
`deploy/release/run_website_no_pricing.sh`; steps, evidence and the plain caveat (the demo is still R43) in the
[R17 handover](../handover/website-r17-2026-11-22/README.md). Website only; no ERP/OPS/data change.

# 18 November 2026 — Website R16 live (14:33:56 UTC): crawlable EN/AR navigation

Owner-run source `1e7078ea193296b0d894451f81d9fc650807d001` on
`work/website-seo-2026-11-18` passed build and cutover: image
`sha256:5ffab24e7fa957622fef57d1c82545a1b45b45ad12d25154425cab8e80d22fe5`, release
`jakh-website-20261118-r16`, folder `website-20261118-r16`. R15 parent image
`sha256:cd41c6fa588bb2b169032146bb4d4cc047df94e04f2c3976119dd927dee6b714` retained.
68 pages checked in rehearsal and through the gateway; zero failures; retained R15 JS/CSS/vendor
served; new JS `index-B0GVp4EO.js`, CSS/vendor unchanged. One gateway asset route added, none removed.
ERP sign-in remained 302. Initial incomplete transfer was refused before cutover; completed
transfer matched the reviewed build before the owner resumed. No ERP/OPS/data release.
[R16 handover](../handover/website-seo-2026-11-18/README.md). **Do not rerun R16.**

# 18 November 2026 — R44 prepared, NOT deployed: every View-as position shows its data on its dashboard, on the live R43

R43 is the live release (17 November 2026, about 13:40 UTC, passed: app `jakh-demo-r43-live`, image `sha256:28b6ac06…`, 5 layers,
receipt `public-r43-live-5f788cf5b093`, release `jakh-demo-20261117-r43`; recorded by the release session on
`work/demo-readiness-2026-11-14`) until the owner runs R44. Release commit `9c4813c0c93a5bfebc0662dd0597fd3fa81dafd5`, branch
`work/r44-view-as-dashboards-2026-11-18`: `update_public_view_as_dashboards.py` and the owner command
`run_public_view_as_dashboards.sh` (app `jakh-demo-r44-live`, release `jakh-demo-20261118-r44`, receipt folder `public-r44-live-<id>`,
unit `jakh-view-as-dashboards-<UTC>`). Accepts only the exact live R43 (source `213a396`); R42, R41, R40 and R39 must be stopped;
refused 21:00–22:40 UTC; 7 layers expected. Commercial dashboards load; View as opens the designation's named colleague on its own
company; dashboards get "12 months" and the demo opens on it; portal cards per persona; Arabic CVR tab; default task stages in
both languages (upgrade step jakh_core 20.0.2.33.0). Owner steps: `handover/view-as-dashboards-r44-2026-11-18/README.md`.

# 17 November 2026 — R43 prepared, NOT deployed: the demo walkthrough fixes, on the live R42

R42 stays the live release until the owner runs R43. Release commit `213a3960bb338705d7cac0815c340190ee105593`, branch
`work/r43-demo-fixes-2026-11-17`: `update_public_walkthrough_fixes.py` and the owner command
`run_public_walkthrough_fixes.sh` (app `jakh-demo-r43-live`, release `jakh-demo-20261117-r43`, receipt folder
`public-r43-live-<id>`, unit `jakh-walkthrough-fixes-<UTC>`). Accepts only the exact live R42 (image `sha256:4c56fc8b…`,
3 layers, receipt `public-r42-live-f378214334b9`, source `41b7ccd`); R41, R40 and R39 must be stopped; refused 21:00–22:40
UTC. Fixes findings 1–12 and 14 of `handover/demo-walkthrough-2026-11-17` in source and in a demo phase (named
colleagues instead of View-as accounts, purchase VAT, supplier name, no SHOW- codes, a demonstration calendar the
nightly reset keeps current). Owner steps: `handover/walkthrough-fixes-r43-2026-11-17/README.md`.

# 17 November 2026 — R42 live (about 08:20 UTC): browser-check fixes and English day-first dates

Owner run of `41b7ccd300143a0777cb1c79aceb266a9f39bcfd` passed (unit `jakh-ui-fixes-20261117T074913`, 07:49–about 08:20
UTC): release `jakh-demo-20261117-r42`, app `jakh-demo-r42-live`, image
`sha256:4c56fc8bfeb0757c258b6caf6b486aaacb8c7313d72666fcc73cf81f8c56bcc9` (3 layers: R41 plus the two-layer build),
receipt `public-r42-live-f378214334b9`, `passed: true`. Acceptance on the live data: 16 count phrases on 4 portal
templates, card name direction, `<html lang>`, English `%d/%m/%Y` (example 17/11/2026; governed PDF
`jakh_operations.cost_snapshot_document` period end 31/07/2026; purchase mail date 17/10/2026; readable-date
bundles in web, frontend and public mail assets); task label filled on 13 of 13 projects
(`{"en_US": "Tasks", "ar_001": "مهام"}`, other project columns compared strictly). 39 users' menus, demo phases,
company names, portal grants preserved; native dashboard 205.75 ms vs R41 200.39 ms (limit 450.39); nightly golden
`2026-11-17T081708Z` restore verified; daily backup verified; timers active. R41 kept stopped as rollback parent; R40
and R39 stopped; `jakh-pdf-r19` still on the R39 image. 12 GB free. Seen in the browser at about 08:22 UTC: `<html
lang="en-US">` and English project dates "3 Mar"; portal counts, Arabic stage names, a date picker and a PDF not yet
looked at by eye (browser pane hidden).
**Do not rerun R42.** The next release chains on R42.

As prepared: release commit `41b7ccd300143a0777cb1c79aceb266a9f39bcfd`, branch `work/r42-ui-fixes-2026-11-17`: `update_public_ui_fixes.py` and the
owner command `run_public_ui_fixes.sh` (app `jakh-demo-r42-live`, release `jakh-demo-20261117-r42`, receipt folder
`public-r42-live-<id>`, unit `jakh-ui-fixes-<UTC>`). Accepts only the exact live R41 (image `sha256:60e93816…`, 1 layer,
receipt `public-r41-live-e072c5b93d87`, source `907f5b8`); R40 and R39 must be stopped; refused 21:00–22:40 UTC.
Ships jakh_core 20.0.2.31.0, jakh_portal 20.0.3.0.5, jakh_branding 20.0.1.20.2 (18 files): portal count plurals EN/AR,
Arabic task label and default stages, card name direction, `<html lang>`, English dates 17/11/2026 and "13 Nov".
R41's recipe and gates unchanged; two-layer build restored (3 layers); inherited R39/R40/R41 pins rewritten; one
checked exception to the strict business comparison (`project_project.label_tasks` default wording only). Native
rehearsal of the upgrade and the full composed acceptance passed on a new synthetic cluster.
[R42 handover](../handover/ui-fixes-r42-2026-11-17/README.md).

# 16 November 2026 — R41 live (19:33 UTC): the ERP runs from a one-layer image identical to R40

Owner run of `907f5b8721954d150a52fd616da1e6acc309a8be` passed (unit `jakh-flat-base-20261116T185908`, 18:59–19:33 UTC,
runtime 33.5 min): release `jakh-demo-20261116-r41`, app `jakh-demo-r41-live`, one-layer image
`sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823` (tag `jakh-flat-base:907f5b872195`), receipt
`public-r41-live-e072c5b93d87`, `passed: true`. Proof before anything stopped: 465 layers merged to 1 (49,325 entries,
3,547 shadowed, 12 whiteouts), configuration identical, 49,322 paths identical (41,618 files, 1.61 GB; 4 modification
times differ, not compared), R40's own start guard passed on the copy (check mode, read-only). Then R40's recipe: 39
users' menus preserved, demo phases unchanged, company names, portal grants (court 2 RFIs, 1 submittal, 1 NCR),
Studio and financial facts preserved, PDFs EN 70,674 / AR 99,300 bytes, native dashboard 214.2 ms vs R40 212.1 ms
(limit 462.1), nightly golden `2026-11-16T192905Z` on R41 with restore verified, daily backup verified, timers
active, website/OPS unchanged. R40 kept stopped as rollback parent; R39 stopped and untouched; `jakh-pdf-r19` still on
the R39 image. 13 GB free (was 17). Outside checks 19:34 UTC: demo sign-in, jakh.net, OPS, portal 200; sign-in EN/AR,
Home and portal home EN/AR with no visible "Odoo"; Settings not re-rendered (browser pane hidden).
**Do not rerun R41.** The next release (R42) chains on R41 and restores the two-layer build
(`U.build_overlay = R41.COMPACT_BUILD`). First nightly reset on R41 passed at 22:02:58 UTC (golden `2026-11-16T192905Z`, 44 accounts kept, nothing refused);
the system log grew about 4 MB overnight (log noise fix holds).

As prepared: Release commit `907f5b8721954d150a52fd616da1e6acc309a8be` (branch `work/r41-flat-base-2026-11-16`, from `work/demo-readiness-2026-11-14`
at `fbc7b08`): R40's runtime, file for file, in one image layer, so further ERP releases can be built again
(R40 has 465 layers; compact builds refuse above 470, hosted builds fail near 485). Accepts only the exact live
R40 (app `jakh-demo-r40-live`, image `sha256:0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd`,
receipt `public-r40-live-0fbf4490dff7`, source `f777eca`). No addon file, version, setting or record of its own
changes. New `deploy/release/flatten_image.py` (save, digest-checked top-down OCI merge copying exact tar bytes,
one-layer docker load with R40's configuration; proof by identical configuration, identical in-container file
lists of both images and R40's own start guard on the copy, all before anything stops) and
`update_public_flat_base.py` (R40's recipe and gates unchanged; refused 21:00–22:40 UTC; disk guards). Owner
command `run_public_flat_base.sh` (unit `jakh-flat-base-<UTC>`, app `jakh-demo-r41-live`). Local only: flatten
tests incl. 250 randomized layer stacks, controller tests with Docker stubbed, portable suite; real-Docker CI
job under the classic and containerd image stores. [R41 handover](../handover/flat-base-r41-2026-11-16/README.md).

# 16 November 2026 — Server cleanup done (10:35 UTC): 17 GB free, old OPS ERP removed

Owner-approved archive-first cleanup after website R15. Old OPS ERP (stopped since 23 October) removed for good at
10:28 UTC with its runbook step (`tenant.py --tenant ops retire-remove`, final backup
`gs://…/ops/daily/2026-10-23T163059Z/` checked first; it expires about 27 November). Cloud Shell: 71 old items
removed (491 MB → 3.3 GB free). Server tool `deploy/cleanup/server_cleanup_20261116.py` (`8aced5f`, plan
`e7b58999…`): 37 archives streamed to the bucket and read back before anything was removed; then 18 stopped
containers (R19, R23–R38 ERPs, old R14 runtime and PDF, older stopped PDF), 208 paths (superseded release folders
and checkpoints, stopped runs, old tools, archived journal files, `syslog.1` emptied) and 14 unused trial images.
VM free 5.9 GB → 17 GB. Kept: R40 and its R39 checkpoint, stopped R39, the live database and volume, website R15
and R14, gateway, CRM and its previous version, both PDF services and `jakh-pdf-r19-before-init-960430233c3a`,
golden copy, reset runs, backups, `maintenance-20261030-r14` (named in the reset tool). All public sites 200 at
10:56 UTC. Log noise fixed at 11:32 UTC (owner: "Grant the permission"): the Ops Agent could not write to Cloud
Logging because the VM account `<project-number>-compute@developer.gserviceaccount.com` had no project roles; every
refusal was logged with a stack trace (81% of syslog, about 150 MB a day, plus 0.6 GB of agent logs). Granted
`roles/logging.logWriter` and `roles/monitoring.metricWriter` (project only; undo with `remove-iam-policy-binding`).
At 11:43 UTC server logs reached Cloud Logging and the collector had 0 export failures.
[Cleanup record](../handover/server-cleanup-2026-11-16/README.md).

# 16 November 2026 — Website R15 live (09:42 UTC): five-section homepage, sharp screenshots, AI review released, multi-company

Owner-run website R15 cut-over (`jakh-website-20261115-r15`, shipped `b1074fe28fa1c07d3f982d40cadd4534c2008d83`,
content `8926d3e`) passed at 09:42:14 UTC: website image `sha256:cd41c6fa588bb2b169032146bb4d4cc047df94e04f2c3976119dd927dee6b714`
built FROM the R14 image `sha256:271d592d…`, route map with 55 added routes (none removed), 68 pages, three
retained R14 assets and three new ones (`index-DMIeF8x9.js`, `index-BbpcCcL_.css`, `vendor-CMOCQTWn.js`), headers
and ERP sign-in (302) through the gateway: 0 failures. The first Cloud Shell run (07:58 UTC) built and packed but
never reached the VM; a resume (08:12) sent the package but stopped before facts; at 09:39 every file's path and
size on the VM matched the package (4,688 files) before facts and build. Outside checks (68 pages, 39 expected
and 14 removed texts, assets, no "Odoo") and EN/AR desktop and 375 px views passed. ERP R40, OPS and pricing
unchanged. Rollback: `website_release_r15.py rollback` (R14 Compose folder and saved route map); not used.
[Website R15 live result](../handover/website-r15-2026-11-15/live-result-summary.json). **Do not rerun R15.**

# 16 November 2026 — R40 live (about 06:47 UTC): no "Odoo" in what people see, Sandstone warehouse, portal grants

Owner run of `f777eca5cdcb3076399e9e612b22463ed102044c` passed: release `jakh-demo-20261115-r40`, app
`jakh-demo-r40-live`, image `sha256:0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd`,
receipt `public-r40-live-0fbf4490dff7`, `passed: true`, nightly golden `2026-11-16T064509Z` (pointer names
R40; includes AI review switched on, provider off), nightly and daily-backup restores verified, timers
active, website/OPS unchanged, R39 kept stopped as rollback parent. Companies unchanged (Sandstone);
warehouse 1 renamed "Sandstone Fit-Out LLC" (codes unchanged; no contact or warehouse left with an old
name). Portal grants: consultant court 2 RFIs, 1 submittal, 1 NCR; 1 subcontract order listed. Native
dashboard 232.86 ms vs R39 210.69 ms (limit 460.69; not browser/SLA evidence). PDF service stays on the R39
image (R40 does not change it). Outside and signed-in checks: sign-in EN/AR, Home, Settings and `/my` show
no "Odoo" (footer "Copyright © Sandstone Fit-Out LLC … JAKH ERP"). 5.8G free. Browser acceptance not
completed. [R40 live result](../handover/brand-grants-r40-2026-11-15/live-result-summary.json).
**Do not rerun R40. The next ERP release must be the flattened base image** (465 of 470 layers).
**Extend the demo portal grants before 12 February 2027.**

# 16 November 2026 — R39 live (04:23 UTC), PDF service on R39, stopped-run copies retired

Owner run of `a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0` passed: release `jakh-demo-20261115-r39`, app
`jakh-demo-r39-live`, image `sha256:49d260382a4f26428264d8341dadd8009bf05b883a57d4ba5093bf4ab1710034`,
receipt `public-r39-live-700a17a1c1d6`, `passed: true`, nightly golden `2026-11-16T042140Z` (pointer names
R39), nightly and daily-backup restores verified, timers active, website/OPS unchanged, R38 kept stopped as
rollback parent (checkpoint in the R39 folder). Companies: 1 **Sandstone Fit-Out LLC**, 2 **Sandstone
Contracting LLC**. Native dashboard median 214.14 ms vs 220.12 ms (not browser/SLA evidence). Governed PDFs
EN 70,668 / AR 99,298 bytes. A duplicate run at 06:00 UTC refused before starting; nothing changed.
PDF helper `a9fcf59` then recreated `jakh-pdf-r19` from the R39 image with `--init` at 06:09 UTC (id
`31391448a8f8`; PID 1 docker-init, zero zombies after 3 EN/AR render rounds, token refusal and sign-in
200; `jakh-pdf-r19-before-init-960430233c3a` kept stopped). Before R39, cleanup `94a834a` archived to the
bucket, read back and removed 8 copies of the stopped R38/R39 runs (3.1G → 6.9G free; 6.3G after R39).
Browser acceptance not completed. [R39 live result](../handover/speed-names-r39-2026-11-15/live-result-summary.json).
**Do not rerun R39, the cleanup or the PDF helper.** Next: R40 (`f777eca`).
AI review switched on at ~06:12 UTC (owner decision; provider "Off (checks only)"): on the demo it shows
only for visitor accounts with valid demo access (none at 06:14 UTC). It survives the 22:00 UTC reset only once
R40 (or a new golden copy) captures it.

# 15 November 2026 — R40 re-chained on the R39 retry (not deployed)

Release commit `f777eca5cdcb3076399e9e612b22463ed102044c` (branch `work/r40-brand-grants-2026-11-15`; first prepared as
`af071fa`): accepts only R39 `a4aac1d`; R39's inherited version table (`jakh_core 20.0.2.30.3`) follows
R40's versions and stale inherited pins are refused. Runtime files unchanged. Known issue logged: the
report-coverage seed tool fails on a fresh synthetic seed (duplicate serial `GN-024`); live replays find
their record and change nothing. [R40 handover](../handover/brand-grants-r40-2026-11-15/README.md).

# 15 November 2026 — R39 run 1 stopped safely; retry `a4aac1d` prepared (not deployed)

Owner run of `14d71b0` (unit `jakh-speed-names-20261115T181902`, folder `public-r39-live-a77275e9ff5b`)
stopped in the rehearsal on the private copy: R38's inherited acceptance pinned `jakh_ai 20.0.1.4.1`, R39
installs `20.0.1.4.2`. `rolled_back` true, `database_changed` and `original_stopped` false; live R38
unchanged; 3.2G free afterwards. Retry commit `a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0` (same branch): the inherited pin follows
R39's version and `configure()` refuses any stale addon version in the composed acceptance; runtime files
unchanged. New optional owner step `run_failed_attempt_cleanup.sh` (unit `jakh-attempt-cleanup-<UTC>`):
archive-first retirement of the copies of the two failed R38 runs and R39 run 1. R40 is re-chained on it
(`f777eca`, entry above).
[R39 handover](../handover/speed-names-r39-2026-11-15/README.md).

# 15 November 2026 — R40 prepared (not deployed)

Release commit `af071fa7c3c1ce9efe5b80fb658f437bed8aafc9` (branch `work/r40-brand-grants-2026-11-15`, merged
into `work/demo-readiness-2026-11-14`), chained on R39 `14d71b0` (image and receipt adopted from the
running `jakh-demo-r39-live`, compared exactly). 22 runtime files: `jakh_branding 20.0.1.20.1`,
`jakh_resources 20.0.1.21.1`, `jakh_core 20.0.2.30.4`, `jakh_meeting 20.0.1.0.3`, `jakh_portal 20.0.3.0.4`
(no vendor name in what people see), plus the demo phase: warehouse names in R39's names step and
`scripts/demo_portal_grants.py`. Owner command `run_public_brand_grants.sh` (unit
`jakh-brand-grants-<UTC>`, app `jakh-demo-r40-live`). 465 of 470 layers: next is a flattened base image.
Local synthetic only: native 973 tests 0 failures/errors, portable 1,023 OK (2 skipped), 22 frontend
suites, headless EN/AR page check. [R40 handover](../handover/brand-grants-r40-2026-11-15/README.md).
Not live until the owner's receipt.

# 15 November 2026 — R39 prepared (not deployed)

Release commit `14d71b0bb8989cf263cb27b2e0ad02b02517c32a` (branch `work/r39-speed-names-2026-11-15`,
merged into `work/demo-readiness-2026-11-14`), chained on the exact live R38 (`37d2e7b`, app
`jakh-demo-r38-live`, image `sha256:e928ad9f2857c8296ddbf58215a64288055632b61823e4f47b726646675b1591`,
receipt `public-r38-live-69bfccb5b8a1`). Overlays 17 runtime files: speed review `3838e10`
(`jakh_core 20.0.2.30.3`, `jakh_designer 20.0.1.2.1`, `jakh_operations 20.0.6.25.1`), AI review Arabic
labels `05de186` (`jakh_ai 20.0.1.4.2`) and the PDF service code from `478a8a6`. Demo phase: the
permanent demo company names (Sandstone Contracting LLC, Sandstone Fit-Out LLC) through
`scripts/demo_company_names.py`, and the new app's facts name the renamed legal entity. Owner command
`run_public_speed_names.sh` (unit `jakh-speed-names-<UTC>`, app `jakh-demo-r39-live`), then
`run_pdf_service_init.sh` (`a9fcf59`) to move `jakh-pdf-r19` onto the R39 image. Local synthetic only:
native 962 tests 0 failures/errors, portable 1,015 OK (2 skipped), 21 frontend suites.
[R39 handover](../handover/speed-names-r39-2026-11-15/README.md). Not live until the owner's receipt.

# 15 November 2026 — Website R14 live

Owner-run website R14 cut-over (`jakh-website-20261115-r14`, shipped `e108cfcb704cefa946ad31ed10b1a6dbd38750b8`,
content `4db34ff`) passed at 16:03:53 UTC: website image `sha256:271d592d2a969c1a97e2d208fa556eca5bcc83c1b8c3644f77ebd3dcc2e7e92b`
built FROM the R13 image `sha256:d4469b71…`, route map with 50 added routes (none removed), 68 pages, three
retained R13 assets and three new ones, headers and ERP sign-in (302) through the gateway: 0 failures.
The first build (15:42 UTC, `4db34ff`) stopped in its isolated rehearsal on a release-tool KeyError and
changed nothing; fixed in `e108cfc`. Public checks (87 paths, headers) and EN/AR browser views passed.
jakh.net and OPS now quote the same user packs. Rollback: `website_release_r14.py rollback` (R13 Compose
folder and saved route map). [Website R14 live result](../handover/website-r14-2026-11-15/live-result-summary.json).

# 15 November 2026 — OPS user packs live; PDF service on --init

Owner-run OPS update from `d8700541b06225de03e9e3928daaf9e5f0732f72` passed at 15:09 UTC: plan, update
(backup `gs://<bucket>/crm/daily/2026-11-15T150849Z/` first, offline candidate on a copy
of it healthy, then `jakh-crm:5796928e1428` / `sha256:67e23293…` in place of `jakh-crm:7a651a90cca8` on the same
volume; previous kept stopped as `jakh-crm-previous`), status healthy (schema 12, integrity ok, same records),
backup `2026-11-15T150925Z` and its restore test (integrity ok, 0 foreign-key problems, JSON same records).
ops.jakh.net serves `app.js?v=nUOekDNmER` with `no-store, no-transform`; Settings shows the four user packs.
The 14:38 UTC first attempt stopped before any stage (SSH closed) and changed nothing.
[OPS live result](../handover/ops-review-2026-11-15/live-result-summary.json). Website R14 is next.
Earlier at 14:34 UTC `jakh-pdf-r19` moved to `--init` (see the R38 entry below).

# 15 November 2026 — R38 live (AI review checks-only mode, switched off)

Owner-run R38 completed from `37d2e7b520b16fbd819258d19304c846a02e683b` on its third run:
unit `jakh-ai-checks-20261115T114006` ran 11:40:06–12:09:03 UTC and deactivated
successfully; receipt folder `public-r38-live-69bfccb5b8a1` reports committed and
`passed: true` (dashboard 211.88/204.89/222.93 ms vs 218.52/219.24/209.83 ms baseline),
Studio/financial facts preserved, nightly golden `2026-11-15T120539Z` and daily backup
restores verified, timers active, website/OPS unchanged; R37 retained for rollback.
Earlier runs rolled back cleanly: the first at the speed guard (CPU contention), the second
in rehearsal when the shared PDF service refused renders (161 zombie Chromium processes at
its 256-task limit). The owner restarted `jakh-pdf-r19` at 11:37 UTC as a stopgap; the lasting
fix (helper `a9fcf59`, [PDF handover](../handover/pdf-service-zombies-2026-11-15/README.md))
passed live at 14:34 UTC: `jakh-pdf-r19` now runs the R38 image with `--init` (container
`960430233c3a`), the previous one is kept stopped as `jakh-pdf-r19-before-init-742517b423f2`. AI review stays off until the owner switches it on in Settings.
[R38 live result](../handover/ai-review-checks-only-2026-11-15/live-result-summary.json).
**Do not rerun R38.** Image layers about 461 of the 470 budget.

## Earlier the same day — R37 live (portal corrections)

Owner-run R37 completed from `4a2cea09d03ac756a34f158ae9caa7200692e77c`: unit
`jakh-portals-20261115T075243` ran 07:52:43–08:21:07 UTC and deactivated successfully;
receipt folder `public-r37-live-dd7625a20cf5` reports release `jakh-demo-20261115-r37`,
committed, `passed: true`, parent `jakh-demo-r36-live` (stopped, retained for rollback).
Performance guard passed (median 203.23 ms vs 214.2 ms, limit 464.2 ms; not SLA evidence),
Studio/financial facts preserved, nightly golden `2026-11-15T081815Z` and daily backup
restores verified, timers active, website/OPS unchanged; browser acceptance not completed.
Live read-only check: `jakh_portal 20.0.3.0.3`. [R37 live result](../handover/portals-review-2026-11-15/live-result-summary.json).
**Do not rerun R37.** Next (optional): R38 `37d2e7b` (AI review checks-only, branch
`work/r38-ai-checks-2026-11-15`). Image layers now about 459 of the 470 budget.

## Earlier the same day — R36 live (read-only Apps page)

Owner-run R36 completed from `283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`: unit
`jakh-apps-page-20261115T065508` ran 06:55:08–07:23:43 UTC and deactivated successfully;
receipt folder `public-r36-live-10b2d5ed7835` reports release `jakh-demo-20261115-r36`,
committed, `passed: true`, parent `jakh-demo-r35-live` (stopped, retained for rollback).
Performance guard passed (median 215.48 ms vs 208.54 ms, limit 458.54 ms; not SLA evidence),
Studio/financial facts preserved, nightly golden `2026-11-15T072046Z` and daily backup
restores verified, timers active, website/OPS unchanged; browser acceptance not completed.
Live read-only checks: `jakh_branding 20.0.1.20.0`, 20 paid placeholders hidden, no module
Upgrade/Uninstall or vendor links. [R36 live result](../handover/apps-cleanup-r36-2026-11-15/live-result-summary.json).
**Do not rerun R36.** Next: R37 `4a2cea0`, then (optional) R38 `37d2e7b`.

## Earlier the same day — R35 live (recording settings)

Owner-run R35 completed from `b3e8bd03e3bfa35414591414588dafa4b0d7f56b` (two-layer build):
unit `jakh-recording-settings-20261115T060539` started 06:05:39 UTC and deactivated
successfully at 06:34:09 UTC; receipt folder `public-r35-live-c9a74c247ba7` state reports
release `jakh-demo-20261115-r35`, committed, `passed: true`, parent `jakh-demo-r34-live`
(stopped, retained for rollback). `jakh-demo-r35-live` is up; public login answers 200.
A later repeat run (06:49 UTC) was refused at once by the existing-release guard with
nothing changed. Image digest, backup/restore lines and a signed-in Settings check were not
observed. [R35 live result](../handover/recording-settings-r35-2026-11-15/live-result-summary.json).
**Do not rerun R35.** Next: R36 `283fb20`, then R37 `4a2cea0`, then (optional) R38 `37d2e7b`.

## Earlier the same day — R34 live; R35, R36, R37, R38 prepared (two-layer builds)

Owner-run R34 completed from `1f44955818ba21a70afeee5123b52171a2691c46` (JAKH icons
replace vendor app artwork for every addon): unit `jakh-app-icons-20261114T214902.service`
deactivated successfully, receipt `public-r34-live-b2878fd6fc45` reports `passed: true`,
image `sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c`, release
`jakh-demo-20261115-r34`; nightly and daily backup restores verified, timers active, R33
rollback retained. Read-only live rechecks passed (Apps list 38/38 JAKH icons, activity
menu JAKH tiles, live bundle carries the Discuss swap).
[R34 handover](../handover/app-icons-r34-2026-11-15/README.md). Do not rerun R34.
Next, in this order and one at a time (never with a cleanup): the first R35 run (`3ec454b`)
stopped at the image build with nothing live changed, because R34 has 453 image layers and a
file-by-file build passed the overlay mount limit. All three now build in two layers
(`deploy/release/compact_overlay.py`; R35 455, R36 457, R37 459 layers; refused above 470).
- R35 recording settings (`jakh_meeting 20.0.1.0.2`): release commit
  `b3e8bd03e3bfa35414591414588dafa4b0d7f56b`, branch `work/r35-compact-build-2026-11-15`.
  [Owner command and evidence](../handover/recording-settings-r35-2026-11-15/README.md).
- R36 read-only Apps page (`jakh_branding 20.0.1.20.0`): release commit
  `283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`, branch `work/r36-r37-compact-2026-11-15`, exact R35
  `b3e8bd0` only. [R36 handover](../handover/apps-cleanup-r36-2026-11-15/README.md).
- R37 portal corrections (`jakh_portal 20.0.3.0.3`): release commit
  `4a2cea09d03ac756a34f158ae9caa7200692e77c`, same branch, exact R36 `283fb20` only.
  [Portals review](../handover/portals-review-2026-11-15/README.md).
- R38 AI review checks-only mode (`jakh_ai 20.0.1.4.1`): release commit
  `37d2e7b520b16fbd819258d19304c846a02e683b`, branch `work/r38-ai-checks-2026-11-15`, exact R37
  `4a2cea0` only (461 layers); merged as `4f2fa36`. It does not switch AI review on; the owner
  does that in Settings afterwards. The performance review `3838e10` is not in R38 (needs R39).
  [Checks-only handover](../handover/ai-review-checks-only-2026-11-15/README.md).
Superseded, never run: `9de4148`, `3ec454b` (R35), `cdb9e2e` (R36), `7c41fd5` (R37).

## 15 November 2026 — R33 live (module icons and top-bar fit)

Owner-run R33 completed from `efc050280f445bc0a6cac204b7aba50c58413d7f`: unit
`jakh-module-icons-20261114T204907.service` success in 29 min 41 s, receipt
`public-r33-live-5b913aafe806`; backup/reset restores, timers, PDFs, timing and
preservation passed; R32 rollback retained. The full image ID was not in the pasted
tail. [R33 handover](../handover/module-icons-r33-2026-11-15/README.md). Do not rerun R33.

## 15 November 2026 — R32 live (menu search icons)

Owner-confirmed R32 is live from `e3eb49c41696c723445b196ea2a4fc66345f1498`: image
`sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`, receipt
`public-r32-live-838deb5877cd`; backup/restore gates passed, timers active, R31 rollback
retained. [R32 handover](../handover/search-icons-r32-2026-11-14/README.md). Do not
rerun R32. The never-run candidate `bf5b729` is superseded.

## 14 November 2026 — R31 live; sixteen report rechecks passed

Owner journal confirms successful `jakh-demo-coverage-20261114T135119.service`
and running `jakh-demo-r31-live`; receipt `public-r31-live-ac172f816a9a`.
All sixteen corrected report entries now show data in the live browser without
observed error dialogs. Consultant Arabic pending/responded labels also passed.
[Host evidence and live rechecks](../handover/demo-report-coverage-2026-11-14/README.md).
Do not rerun the rollout. Full image ID was not included in the supplied tail.
Main remains R29 pending deliberate promotion; exhaustive transaction acceptance
remains incomplete. Earlier release observations below retain their dated context.

## R30 host rollout passed — 14 November 2026, live browser acceptance pending

Owner-provided final receipt reports `passed: true` for
`jakh-demo-20261114-r30`, source `47a7c9edef7e3bbf359be5c18308b2a7182ad304`,
image `sha256:948df81fd23f49178d44c747f6af4bdd5c24fa18007b76142d0569681e5b44fb`.
Unit `jakh-demo-readiness-20261114T114632.service` completed at 12:14:43 UTC
with success/status 0. Receipt: `public-r30-live-0fc79938e308`. Do not redeploy.

Seven enrichment phases and read-only replay passed (141 record groups across
68 models). Fresh isolated customer initialization/restoration verified the full
160-module shared product, feature defaults and bilingual owner forms without
fictional business records or generated sample placeholders. Original financial
facts/Studio, PDFs, timing, nightly/daily restore, timers, website/OPS and rollback
guards passed. Browser acceptance and arbitrary business-button execution remain
explicitly incomplete. Live browser sign-in expired; owner sign-in is requested.
Main promotion awaits the remaining live checks. See the
[R30 handover](../handover/demo-readiness-2026-11-14/README.md) and sanitized receipt.

## R29 browser audit — 14 November 2026 Dubai / 13 November UTC, source tested; rollout pending

The owner supplied the successful exact R28 receipt (source `36e156ac`, image
`sha256:a77ef04db8d2d213de18e7a511ec941d0f7265247b1e6f4dcb5ea0ad6583f9e5`,
receipt `public-r28-live-d58d8dc10816`). R28 is live; earlier “not deployed” entries
below describe superseded attempts. A broad live sweep recorded 441 checks,
including 78 report-entry buttons, 33 accounting leaf screens, ten workbook
preparation routes and Arabic/RTL. Nineteen entries failed from two shared causes:
missing WBS on the native timesheet SQL analysis model and blank AI selections
blocking Settings initial loading. Both are corrected in shared addons, with
19 actual isolated-browser rechecks passing. R29 is **not yet deployed**.

940 native tests pass after a full rerun of one transient HTTP connection reset;
826 portable tests pass with native source, actual RTL compiler and zero skips.
Frontend regressions and the assembled R29 acceptance pass on populated and
empty enrolled synthetic targets. The new guard checks inherited search fields,
object/action bindings, Settings defaults and a real WBS SQL read. The enrolled
customer retains its owner and zero sample records across 30 business models;
this is not a newly built customer-container provisioning certificate.

At 19:42:09 UTC the owner observed the tunnel active, services freshly restarted,
a 38G filesystem and 13G available. The transient Cloudflare 1033 then cleared and
accounting testing resumed. No R29 cleanup/resize is included; the 3 GiB guard
remains. Use the checksum-pinned `run_public_browser_review.sh` from its reviewed
full commit. It retains exact-parent recovery, no menu scope exceptions or grant
changes, no enrichment, original data/Designer and added R28 material/portal/import
history preservation, PDFs, performance and verified backup/reset restore gates.
Hosted rechecks follow the owner-run cutover. Do not claim all transaction states
or zero future failures. [Evidence and continuation](../handover/browser-review-r29-2026-11-14/README.md).

## R28 catalogue permission correction — 13 November 2026, not deployed

The `e5e505b` owner-run attempt passed original data/menu preservation for 38
users and primary forms, then failed isolated acceptance because an adapter's
catalogue entry referenced a model outside the actor's native read rights.
Sanitized diagnostic confirms R25 running, no live cutover, and 2,856,214,528 root
bytes free. Core 20.0.2.29.0 now filters additional adapter entries with the same
native model-read checks as ordinary entries; acceptance is not relaxed and
roles are not expanded. The superseded `ac386edac69f` rehearsal's two disposable
copies are separately allowlisted for archive/readback-before-delete, preserving
the newer `09a6c4d3c6d5` evidence. The unchanged 3 GiB guard must pass before any
new rehearsal. Local validation now passes 937 native tests, 11 final bilingual Data Centre role
tests, 817 portable tests, 14 final release checks and the full assembled acceptance
on a fresh empty bilingual customer database with every empty-record guard intact.
Read the combined R28 handover for evidence and the next command.

## R28 saved comparison reviewed — 13 November 2026, not deployed

Owner evidence confirms the failed `public-r28-live-ac386edac69f` attempt never
changed the live database and rolled back; no original menus were removed for
38 users. Besides the five new actions, Contract administration's existing area
heading became visible to seven users with a new supplier child. Its exact XML
identity was independently read from native metadata. R28 now admits that one
heading only alongside an exact approved supplier child for the same user who
lacked the heading before. Existing headings/removals and every business shortcut
remain subject to exact comparison. Native acceptance verifies the section tag,
parameters and child parentage. R25 is running, 3.5 GB root free; no disk expansion.
Read the combined R28 handover before retrying with the newly pinned transport.

## R28 isolated menu comparison correction — 13 November 2026, not deployed

Owner-reported unit `jakh-combined-product-20261113T112751.service` archived and
cloud-readback verified the six retired copies, leaving 4,841,537,536 free bytes
at that point, then failed the isolated existing-user menu comparison before
live cutover. Its five exact addition exceptions used XML IDs but the shared
snapshot emitted numeric IDs. R28 now normalises actual menu/action metadata
on both sides to XML IDs, retaining stable native-ID fallbacks for unowned records.
Existing scope equality, rollback probe and five role-checked additions remain
mandatory. Native synthetic reproduction passes and the canonical probe rolls
back exactly; 812 portable tests pass. Saved host additions/removals are requested
for review before retrying. No application/role/grant changes are part of this fix.

## R28 transport startup correction — 13 November 2026, not deployed

The owner's `5fddb1c` attempt exited during Python configuration in 500 ms,
before cleanup/deployment, because the archive omitted the material verification
script. The corrected transport includes its checksum-pinned file. A regression
extracting the actual archive and starting the controller reproduced the error
before the fix and passes afterward. All 11 targeted release/cleanup tests pass.
Application files and recovery gates did not change; R25 remains live. Do not
rerun the old `5fddb1c` command. See the combined R28 handover for details.

## Combined R28 preparation — 13 November 2026, not deployed

The owner reconfirmed exact R25 running, no active deployment, a 30 GB boot disk
and 2.4 GB free. The new `run_public_combined_product.sh` includes every pending
visibility/material/portal/Data Centre change (53 operational files; six module
versions). Its exact-parent controller retains all original rehearsal, recovery,
preservation, PDF, performance and backup/reset gates. New additive menus have
five exact exceptions and their role policies are checked individually.

Owner-run inventory proved six unreferenced disposable copies from the exact
failed R21/R22/R23 attempts. The new cleanup archives and cloud-readback verifies
all six before removing only those directories. No disk expansion, paid account
upgrade or image/volume pruning is requested; the unchanged 3 GiB guard must pass.
No automatic external-contact grants or demo reseeding are included. Read
`../handover/combined-product-r28-2026-11-13/README.md`. R25 remains live until a
new owner-run receipt and hosted acceptance are recorded.

## Implementation & Data Centre source candidate — 13 November 2026

Shared core/migration/MCP library and reviewed import history are implemented.
Read `../handover/data-centre-2026-11-13/README.md`. Not deployed; R25 remains the last
owner-confirmed live release. New exact-parent transport and capacity recovery are required.

## 12 November 2026: external portal source candidate, not a deployment

See `../handover/external-portals-2026-11-12/README.md`. Portal 20.0.3.0.0 adds
supplier/inspection workflows and intentionally tightens external native document access.
No hosted cutover or fresh receipt exists for it. Review existing external project grants and
prepare a new exact-parent transport; do not use an older R23–R27 helper at this source revision.
Automatic backfill of external grants was not added. Recorded deployed checkpoints below remain
historical authority until a later owner-run receipt is accepted.

## Combined R27 deployment prepared — 12 November 2026

The owner confirms the pending R26 command was not run and authorizes a combined
R26 visibility + material lifecycle rollout from exact accepted R25. Use only the
new pinned `deploy/release/run_public_material_lifecycle.sh` command; do not run
R26 separately first. See `handover/material-release-r27-2026-11-12/README.md`.
The source/transport are prepared; no hosted R27 execution/receipt exists yet.

## Material lifecycle source candidate — 12 November 2026

Operations 20.0.6.24.0 adds opt-in budget provenance, approved quantity/location
plans, receipt quality release, lot/serial installation and immutable inspection /
replacement history. See `handover/material-lifecycle-2026-11-12/README.md` and
`requirements/material-lifecycle.json`. It is **not deployed**. Local native,
portable and scoped bilingual browser evidence is recorded with that handover.
A new guarded transport and fresh hosted identity/rehearsal are required; the
historical R24/R25/R26 commands do not deploy these new models and menus.
The confirmed live R25 and pending R26 facts below remain unchanged.

## Live R25 confirmed; R26 text visibility correction pending — 11 November 2026

Owner-run R25 passed from `907265e1b1f37f6ab0d7122ccca6fd403b498ffb`,
image `sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408`,
app `jakh-demo-r25-live`, receipt `public-r25-live-fa9dde4515a2`.
See `handover/interior-r25-2026-11-11/hosted-r25-receipt.json`.
406 visible window actions compiled in EN/AR, 38-user scope preserved, PDF,
performance and backup/nightly-restore gates passed. Browser acceptance remains
partial. **Do not rerun R25.**

The owner subsequently found mobilisation task text painting over the next column.
R26 corrects the shared descriptive-cell wrapping and action-header sizing; only
the branding manifest and interior stylesheet change at runtime. Its new guarded
entry point is `deploy/release/run_public_table_visibility.sh`, exact R25 only.
Read `handover/table-visibility-r26-2026-11-11/README.md`. It is not deployed until
its owner-run receipt and fresh browser checks arrive. Direct SSH is owner-run.
Older candidate/status entries below retain their original dates and are superseded.

## R25 interior candidate — awaiting owner-run publication

R24 below remains the confirmed live release. R25 implements the reviewed native
form/table, stage-aware action and employee-directory refinements. See
`handover/interior-r25-2026-11-11/README.md` and verification.json for source,
local native/browser coverage and explicit limits. Its only entry point is
`run_public_interior.sh` from the pinned reviewed commit. It accepts exact R24,
retains every recovery/preservation gate, and performs no demo enrichment.
Do not claim R25 deployed or rerun an earlier completed helper.

## Live R24 — owner receipt confirmed 11 November 2026

R24 completed from source `a3ca92a997a5081d2c1efdc8ae36a3bb8e0fbea8`, image
`sha256:6fc3254a438a3de78b067faeb1cd025f26a18a873756ef8039298cd1d68f5c3d`.
Receipt: `public-r24-live-a14dde2933bd`; systemd unit
`jakh-erp-review-20261111T082939.service` deactivated successfully.
See `handover/whole-erp-review-2026-11-11/hosted-r24-receipt.json`.
183 JAKH models compiled in EN/AR, 66 project Workflow actions checked, 38-user
menu scope preserved, governed PDFs and nightly/daily restores verified, timers
active, website/OPS and Studio/financial facts preserved. Demo enrichment was
not rerun. Targeted live browser checks subsequently passed all eight Marina Gate Workflow
boxes in both languages and the exact red budget overrun rows. Initial navigation
timeout recovered; broader browser coverage and speed remain unaccepted. Native
response medians are not external browser/SLA evidence.
**Do not rerun the completed R24 helper.** Older candidate notes below are
historical; demo/service gaps in the 33-row register are still open.

## Current checkpoint — 11 November 2026 audit

**R24 systemic correction candidate:** the owner subsequently confirmed the full
R23 image `sha256:7e30bbb9a47a537d83b628abb234951ca27d2d3b302c161b3c519d0e9d6c9907`
and its successful receipt, with 3.5 GB free. Read
`handover/whole-erp-review-2026-11-11/README.md` for the combined nine-addon
candidate and all 33 tracked requests. It is not live yet. Use its new
`run_public_erp_review.sh` entry point; the completed R23 entry point is not a
corrective deployment. Demo-data/service requirements still marked open must
not be inferred complete from the R24 source or preflight.

**Workflow navigation defect:** a later owner report and fresh browser check
confirmed six of eight Project → Workflow cards fail with an incomplete-action
client error. The shared widget correction is tested in source only; see
`handover/workflow-navigation-2026-11-11/README.md`. Do not treat the earlier
working direct shortcuts as acceptance of these cards, or rerun the R23 helper
to ship the fix: it omits the changed journey asset and its release already exists.

The owner returned a successful R23 run from source
`1d912265709ee59a0d929fc47908c7db32bf660e`, unit
`jakh-form-navigation-20261110T130704.service`, receipt directory
`public-r23-live-350f59b9a7f5`. The supplied tail reports success after 17m35s,
20 snapshots, 18 completed activities, five filled dates, preserved 38-user
action scope, EN/AR PDFs, nightly/daily restore verification and active timers.
The complete receipt/image identity was not included in that tail. Do not infer
the R23 image from the older R19 image below.

Fresh signed-in browser review on 11 November confirms the grouped navigation,
report-hub scrolling, working Executive Portfolio, direct CRM/contract/project
links, secondary project map/workflow and populated month-end/activity reports.
This is **partial acceptance**: remaining demo/report/service gaps are recorded
in `handover/release-audit-2026-11-11/verification.json`. In particular, device
slots and central fleet orchestration are not implemented, the 24-hour backup
target is not proven, and report/demo presentation still has material defects.

The owner-run fresh host inspection failed with SSH exit 255 before returning
data. Today's disk space, overnight reset, latest recoverable cloud-backup age
and current container image remain unverified. Yesterday's successful receipt
does not establish today's host state. No new deployment was performed in this
audit. Do not rerun the completed R23 helper; any corrective release needs a new
identity, current parent inspection and the existing recovery/access gates.

The older entries below are historical and are superseded by this checkpoint.

Latest R23 correction: the saved demo-preparation traceback identified an
access-audit context error: checking other users inherited the owner's selected
company. The audit now checks each identity using its own allowed companies;
no permissions or record rules are relaxed. Native separate-company regression
and exact release demo payload passed, including continued wrong-company denial,
financial preservation, no queued mail and idempotence. Ready for owner-run
combined retry; the last confirmed public release remains R19.

R23 hosted preflight update — owner run at source `c141f95`:
all transport checks passed; original business/audit checks and canonical menu
preservation passed for all 38 internal users. The bilingual form check also
returned before the isolated demo-completion CLI failed. Public upgrade/cutover
were not reached. Private evidence is in `public-r23-live-085b6f24fe7d`, operation
`3431b1ab156d43868e601c08cf8640ea`. Hold another deployment until the bounded
saved-log reader identifies this separate demo-preparation failure.

# Current source and hosted-release handover

Last confirmed public release is R19, as recorded below. The owner-supplied R22
run failed its isolated menu/action check before public upgrade or cutover. Its
saved comparison contains 75 added shortcut types, none removed, across 27/38
users; the original parent was confirmed running. The original R23 attempt
stopped before job creation because of a checksum-wrapper defect, now fixed.

The latest combined R23 source includes all form, navigation, scrolling,
report-readability, sample-data and reviewed demo-feature changes. Its corrected
preflight records original visible actions and compares the candidate against
the original image on a canonical derived menu index inside a rolled-back probe.
It requires unchanged menu policy, exact rollback, retention of every originally
visible shortcut, and exact canonical role/action equality. Local native damaged-
index reproduction passed. The hosted 38-user explanation is still unverified;
preflight must prove it before public database upgrade. Unverified R22 is refused
as a parent/rollback destination. Use only the newest pinned combined command.

See [the combined R23 handover](../handover/demo-review-2026-11-10/README.md)
for the full worklist, 59 publication tests, native evidence and limits. Full
signed-in desktop/mobile/Arabic visual acceptance remains pending. Do not run
older update commands concurrently or equate source publication with deployment.

## Public R19 is live — verified 10 November 2026

The final owner-run publication receipt reports `passed: true`, release
`jakh-demo-20261110-r19`, app `jakh-demo-r19-live`, accepted image
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`.
Public login and notification websocket passed; Studio and original business
preservation checks passed. Governed PDFs: English 70,941 bytes, Arabic 99,603.
Native warm dashboard median is 173.32 ms versus R14 172.34 ms; this is not a
browser speed or SLA claim. Daily backup restore and the matching nightly golden
restore passed. All three backup/reset/verification timers are active. Website
and OPS remain unchanged; the matched rollback checkpoint is retained.

Archive-first cleanup passed: 20 obsolete folders and 22 stopped historical
containers retired; old private preview retired. Named customer volumes were not
removed. Final owner `df` reports 6.5 GB available, 77% used on the 29 GB root.
The new public review location is https://demo.jakh.net/; retired private preview
URLs are no longer the acceptance target. No passwords were reset or printed.

Full signed-in browser acceptance remains pending; the final receipt explicitly
says `browser_acceptance_completed: false`. This technical demo cutover does not
establish customer/statutory or capacity/SLA acceptance. Private host recovery
controls and state are retained under `.jakh-releases/public-r19-live-1ecde7de5a73`.
Read the sanitized `public-cutover-20261110.json` in the rollout handover.


## Repository destination — 10 November 2026

The owner selected private `jame17291-sys/JAKHERP` as the source destination after
GitHub refused new Actions jobs under `JameelKhab/JAKH` for account billing or
spending restrictions. See [the migration record](../handover/repository-return-2026-11-10/README.md)
for verified status. Historical links/receipts below keep their original provenance.
This repository change does not restart, cancel or prove completion of the hosted
R19 publication job `jakh-public-r19-20261110T081955.service`, last confirmed
active by the owner. Public cutover success still requires its final receipt.

## Previous review checkpoint — 9 November 2026 readability patch

The owner requested fixes to the authenticated review findings and clear red
attention alerts. Operations 20.0.6.20.0 / branding 20.0.1.15.0 now implement
responsive readable cards, scoped red review queues, clearer shared forms,
truthful pending-approval values and sample-label/task refinement. See
[verification and owner update](../handover/readability-2026-11-09/README.md).
All 16 frontend suites, compiled/native restored-fixture checks and five private
update guard/rollback/manifest tests pass. Actual local browser confirmed English/Arabic
presentation. The HOSTED private copy now independently shows the applied UI correction.
The owner interrupted the terminal and the retry correctly refuses the original
image guard; do not rerun or bypass it. The owner has now returned the saved
passed receipt and running status. Derived image:
`sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`.
All 13 patch source hashes match Git. Added 17 tasks, cleaned 16 labels; 431
accounting documents, 1,016 lines and 1,068 cost entries preserved. Users/groups,
existing tasks and credentials unchanged. Matched checkpoint and stopped old app
are retained; see `handover/readability-2026-11-09/hosted-update-receipt.json`.
Full browser/PDF acceptance and public replacement remain pending.
Do not ship the original R19 image as though these new product changes are in it.
At that earlier review checkpoint, no public cutover had occurred; the completed R19 cutover above supersedes that status. Direct agent SSH remains
blocked; VM execution is owner-operated. Preserve the signed-in private tab.


## R19 private preview running — 9 November 2026, 10:35 UTC

The owner returned a successful retained-copy preview receipt: all 160 modules,
20 protected tables reconciled, unchanged credentials/marker/archive, retained
owner permissions/five forms, login HTTP 200, notification listener ready and
real governed English/Arabic PDF bytes. Unauthenticated PDF access returned 403.
Private gateway is `<private-ip>:8080` on an internal Docker network with no published
ports. The review copy remains running. Connect using an owner-operated Cloud
Shell SSH forward/Web Preview port 8819; do not rerun preview creation.

Owner review access setup passed and the owner signed in. Authenticated home,
project overview and project-filtered application/form navigation now pass.
Responsive number wrapping and sample-data gaps remain open (R19-BROWSER-01–05
in the sanitized receipt); this is not complete browser acceptance.

**Public ERP remains r14; no cutover occurred.** Existing-owner password sign-in,
browser workflows/visual reports, original SQL ACL recovery, final fresh backup
and the old r14 reset baseline remain release gates. See the current
[R19 continuation](release/README-r19.md) and sanitized receipt. Older dated
build checkpoints below are historical; no new ERP build/upload is needed.

## Local feature checkpoint — 5 November 2026

[Project decision workflows](../handover/project-decisions-2026-11-05/README.md)
are implemented and locally verified. The owner chose Finance-configured
WIP adjustment drafts; posting remains a separate native Finance action. The
local preview is updated without resetting retained practice records.

The owner successfully exported the r16c baseline from `1b03eda` after dependency
and runtime checks. This baseline predates the new features. No ERP cloud
replacement is established: build a new pinned candidate and perform the guarded
restored-data/PDF/RTL/browser/reset rehearsal before any ERP cutover. The old R15
controller is not a deployment controller for this release.

The [R17 build-only procedure](release/README-r17.md) is prepared and tested.
It pins the accepted feature source `10fc3c2`; the actual Cloud Shell candidate
build/export is still pending. It does not execute any hosted ERP cutover.

## Live website R13 — 4 November 2026, 13:16 UAE time

The operator's guarded cutover receipt reports **58 pages OK, no failures**, with
retained R12 assets, new JS/CSS and ERP sign-in checks passing. Independent public
browser verification confirmed the new EN/AR site, USD 10/user/month and pricing
calculator. Source: `41e96a257fb95b528823f9cdced06a939fdd2195`.
Website image: `sha256:d4469b711650fc5dfd5a76b04364b91a18a97f8b6bbe7d70e5f4e34fa443eb35`.
See [the live receipt and remaining ERP work](../handover/website-r13-live-2026-11-04/README.md).

**Website only: the latest ERP demo source/data has not been deployed.** The parent inventory and matched backup are now verified; a full isolated
parent-backup restore passed at 10:32 UTC (all 732 attachment references/checksums
and recorded counts matched, sandbox removed). See the [preparation receipt](../handover/demo-r16-preparation-2026-11-04/README.md).
Targeted storage cleanup and the r16c baseline build/export have since passed.
A new feature candidate and upgraded/replacement-data rehearsal are still pending. Website R13 rollback is retained under its own release folder.

### Historical source/release records below


**Source checkpoint, 3 November 2026:** the interrupted plant/report branch was continued at `5fda543`, including S16 fixes, S17 dashboards/distribution and the new-demo examples. See [the continuation and verification record](../handover/continuation-2026-11-03/README.md). This is not a deployment: r15 remains pinned to the release commit below, and no live service was changed by this continuation.

Updated 31 October 2026. Each section is dated and says whether it is live or only
prepared; its facts were recorded at that time and are not a fresh server observation.

## Prepared, not live: ERP r15 for demo.jakh.net (`jakh-maintenance-20261030-r15`), release commit `5dff807`

Prepared 31 October 2026 from `5ce5971` (addons); release commit `5dff807` (`b534c7e` plus the reset tool's
bundle warm-up below). Nothing has run on the VM.

What it ships (details in `docs/PRODUCT-REVIEW.md` under "Delivered", and in
`deploy/release/README-r4.md`):

- **Find everything:** a home screen of app icons by area, a visible search box (menus, and
  documents by number), filters and side panels on the lists, Studio in every cog menu, guided
  journeys.
- **Approvals:** one engine for 19 document types, with amount bands, steps, delegation and a
  "My approvals" inbox. Documents approve as before until an administrator loads approval rules.
- **Budgets and cost control:** budget lines per WBS line by cost type, from the estimate; cost
  type on every purchase line; a budget check at the order.
- **Change control:** change events, claims with their time bars, variations that move the budget.
- **Tender journey and reports:** a tender register, journey bars on tenders and projects,
  month-end cost snapshots and movement, commitments by supplier.
- **Stores and cost distribution:** a store per project, multi-item material requests, material
  budget against issues, landed costs, overhead allocation, timesheet labour costing, plant hourly
  rates.
- **Integrations:** P6 (XER and XML) and MS Project schedule import, a WBS export, CSV (CANDY) BOQ
  intake, and four more Excel sheets.

Parent: the live r14 (`jakh-maintenance-r14-live`, image `sha256:c27f8cbb…1452`, source manifest
`06a60a55…ce60`, runtime manifest `5b0a8eed…cd0f`, all from r14's build receipt). Upgrades
`jakh_core` (20.0.2.3.0), `jakh_estimate` (20.0.2.2.0), `jakh_operations` (20.0.6.0.0),
`jakh_assurance`, `jakh_workflow` (20.0.2.2.0), `jakh_branding` (20.0.1.12.0), `jakh_designer`,
`jakh_resources` (20.0.1.4.0) and `jakh_portal`: 147 addon files (88 changed, 59 new) since r14's
`2af6c4a`. 28 new tables. No new modules, no upstream apps, gateway unchanged. The live data stays.

What changes for people on the demo at the cut-over:

- Everyone lands on the new home screen. Odoo's own onboarding tours are switched off for every
  user, because they pointed at screens JAKH replaces.
- Each budgeted WBS line gets its budget lines: the approved estimate's build-up by cost type
  where it still adds up to the line's budget, otherwise one line for the whole budget. Existing
  cost facts get their cost type.
- Approval rules start empty, so documents approve exactly as before until rules are loaded.
- The month-end cost snapshot job first runs on 1 November. After each nightly reset it drafts
  last month's snapshots once.
- Designations, View as users and the demo-access key are unchanged.

Checked locally (30–31 October 2026), along the live demo's own history:

- **Rehearsal:** a new synthetic database with r13's addons and r13's demo seed, upgraded to r14
  as r14's cut-over did, then `-u` `release.MODULES` from `5ce5971`.
  - Exit 0, no ERROR lines, and no warning r14's own upgrade did not have.
  - 823 tables before, 851 after.
  - The 27 other new business tables are empty. `jakh_wbs_budget_line` has 68 rows: 17 WBS lines by
    material, labour, equipment and subcontract, each adding up to its budget. This is the
    reviewed `INSTALL_MAY_CHANGE`.
  - Every cost fact is typed, no user has tours on, and the versions are as guarded.
- **What the rehearsal found:**
  - The first attempt stopped on a data-file load-order error. Older test databases had hidden it;
    it is fixed in `427a8cc` and a portable test now catches it.
  - An independent review found that every demo budget would have been typed "Material"; this is
    fixed in `5ce5971`.
- **Tests:**
  - A fresh install of `5ce5971` passes 480 native tests: 0 failures, errors or skips.
  - 501 portable tests and 9 frontend suites pass.
- **Browser:** checked on the seeded demo database in English, in Arabic and at phone width.
- **CI:** not checked from the laptop. Look at `5ce5971`, `b534c7e` and `5dff807` on GitHub before step 1.

**The golden copy is retaken**, as after every release; its step C must show 28 of 28
designations.

**The reset tool changes: it now compiles both languages' bundles first.** Switching to Arabic on the
demo was slow. The Arabic sign-in page's right-to-left styles took 10.4 s on their first request
(1.3 s once compiled). The golden copy had none of the Arabic bundles, so every nightly reset threw
them away. `golden` now asks the ERP for both languages' pages and bundles before taking the copy,
and every nightly reset does the same after restoring. Neither ever stops because of it.

Owner steps:

- Nothing runs until you run it, in Cloud Shell, on the VM or on the Mac where a step says so,
  never in the Claude app's terminal.
- Paste each output as text.
- Stop at any output that starts with `STOPPED`, or that prints nothing where a line is expected.
- Every VM line starts with a check that it is on the VM, so pasted into Cloud Shell it does
  nothing.
- ERP downtime: about a minute at `backup`, a few minutes at `cutover` (r15's upgrade is larger
  than r14's), and a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 5dff807 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r15-ship
   ```
   Then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261030-r15 && tar -C ~/.jakh-releases/maintenance-20261030-r15 -xzf - && ls ~/.jakh-releases/maintenance-20261030-r15' < /home/jame17291/jakh-r15-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived. This must
   print `5dff807 Release r15: the demo reset compiles both languages' bundles first`. Then pause the nightly reset; this must print
   `inactive`:
   ```bash
   [ "$(hostname)" = <vm> ] && R=~/.jakh-releases/maintenance-20261030-r15/source/deploy/release/release.py && D=~/.jakh-releases/maintenance-20261030-r15/source/deploy/release/demo_reset.py && T=~/.jakh-releases/maintenance-20261030-r15/source/deploy/release/tenant.py && test -f "$R" && test -f "$D" && test -f "$T" && git -C ~/.jakh-releases/maintenance-20261030-r15/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo systemctl stop jakh-demo-reset.timer && systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** run `facts` (it must show `jakh-maintenance-r14-live` running r14's image
   `sha256:c27f8cbb…1452`), then `build` (no downtime), `backup`, and `rehearse` (on a copy):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo facts
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo build > ~/r15-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r15-build.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo backup
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo rehearse > ~/r15-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r15-rehearse.out; }
   ```
   - `build` must show `"changed": 88, "new": 59, "ok": true`.
   - The rehearsal's top lines must show `"blocking": []`,
     `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover`. The waiter prints a summary of the receipt: every check, the number of new
   empty tables, and any other count change. Then `restart-check`:
   ```bash
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo cutover > ~/r15-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; grep STOPPED ~/r15-cutover.out; sudo python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));r=d["results"];c=r.pop("business_counts_changed",{});print(json.dumps({k:d.get(k) for k in ("at","old_app_kept_stopped","parent_pdf_kept_stopped")},sort_keys=True));print(json.dumps(r,indent=1,sort_keys=True));print("new and empty tables:",sum(v==[None,0] for v in c.values()));print(json.dumps({t:v for t,v in c.items() if v!=[None,0]},indent=1,sort_keys=True))' ~/.jakh-releases/maintenance-20261030-r15/cutover.receipt.json; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo restart-check
   ```
   Expected:
   - Every check is true except `intake_rejects_without_key`, which is false through the
     gateway, as it has been since r1.
   - About 27 new and empty tables.
   - Only one other count change: `jakh_wbs_budget_line` from `null` to the number of budget lines.
   
   Anything else listed: stop and ask before step 6.
6. **Before the golden copy, check the signed-in ERP.** The nightly reset is still paused.
   - **Mac:** check that the new screens' code is served. The first line must show a new hash; the
     second must print all three names; both stylesheets must show `200` and a final `0`:
     ```bash
     U=$(curl -s -o /dev/null -w '%{redirect_url}' https://demo.jakh.net/web/assets/0/web.assets_web.min.js); echo "$U"
     curl -s "$U" | grep -o -e '@jakh_core/home' -e 'jakh_core.Home' -e '@jakh_designer/studio_entry' | sort -u
     for f in web.assets_web.min.css web.assets_web.rtl.min.css; do curl -sL -o /tmp/c.css -w "$f %{http_code} %{size_download} " "https://demo.jakh.net/web/assets/0/$f"; grep -c 'A css error occurred' /tmp/c.css; done
     ```
   - **Signed in on demo.jakh.net:**
     - The home screen opens by default.
     - Projects & Budgets opens its area page.
     - Search (Ctrl+K, then "/") finds a document by number.
     - View as one designation, then return.
     - In Arabic: the layout is right-to-left and there is no red "css error" bar.
7. **VM:** retake the golden copy and start the nightly reset again:
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $D plan
   [ "$(hostname)" = <vm> ] && sudo python3 $D golden --confirm demo
   [ "$(hostname)" = <vm> ] && sudo python3 $D install && systemctl is-active jakh-demo-reset.timer
   ```
   - `plan` must name `jakh-maintenance-r15-live`.
   - `golden` must show 28 of 28 designations, and `"assets"` with about 9 bundles and
     `"errors": []`. Its first run compiles the Arabic bundles, so it takes a little longer.
   - `install` must show `"golden_matches_running_erp": true` and end with `active`.

That is the whole release. If `golden` stops with "Prepare every designation for View as first",
run r14's step 6 (the new demo-access key) and then step 7 again; nothing was changed. If step 5
or 6 shows a problem, ask before doing anything. The release tool's rollback stage restores the
final backup and starts r14 again, before any new live writes. The golden copy would then have
to be retaken with this `$D`.

## Current website release: R12 (`jakh-website-20261030-r12`), live 30 October 2026, 15:59 UTC: roles and plant section follow ERP r14

The owner ran every step from `ae66074` on 30 October; no stage stopped. A first attempt ran the
Cloud Shell lines on the VM (they failed and changed nothing), and two sends were refused at the
SSH key's passphrase before the third went through; the VM's SSH set-up was checked and is fine.

| Item | State |
|---|---|
| Ship (Cloud Shell) | built in `node:24.22.0-bookworm-slim`; matches `website-r12.json` (129 files); ship `64fc0203…6ea`; the VM printed `source` and `ae66074 Website R12 prepared: …` |
| Facts (15:58 UTC) | live website R11's image `sha256:330d09b2…f39b` from `website-20261024-r11/web`; route map `cef2ed23…5d79` (R11's); live assets `index-CbCjLe-N.js`, `index-i5DtSepX.css`; ERP sign-in 302 to the demo; 5.4 GB free |
| Build (15:58 UTC) | image `sha256:e74bd5a2f4f2139368ef26e0d2b4adbbcf8fe4cb310197436d4595833d65f98c` FROM R11's; rehearsal 58 pages and the old assets ok, no failures; 2 routes added |
| Cut-over (15:59 UTC) | no failures: 58 pages, old assets and new `index-DF0QcrTV.js`, `index-se5vPspt.css` served, headers once each, ERP sign-in 302 |
| Website container | `jakh-public-website-1`, from `~/.jakh-releases/website-20261030-r12/web/`; R11's `website-20261024-r11/web/` is the rollback |
| Outside checks (15:59–16:01 UTC, through Cloudflare) | roles pages EN/AR: 29, the three plant titles, no Financial Controller; procurement page EN/AR: "Asset value" and depreciation; new and retained JS/CSS (R8, R9) 200; R11's content security policy; in a browser on `jakh.net`, Cloudflare's beacon runs, Arabic is RTL and the console is empty; demo login, ops.jakh.net and my.jakh.net 200 |

The text below is how R12 was prepared.

Prepared 30 October 2026, after ERP r14 went live.

What changes on jakh.net (English and Arabic):

- **Roles page:** 29 designations; "Procurement, stores and plant" lists Workshop Supervisor,
  Maintenance Technician and Fleet Coordinator, with a workshop task; leadership lists the CFO
  (with a lock-dates task) and no longer the Financial Controller.
- **Plant section** on the Procurement & site page: bookings refused for a broken-down or
  scrapped machine, hour meters and servicing by hours, repair parts issued by stores, and a new
  "Asset value" card (fixed asset register, straight-line depreciation, disposal). The "not in
  the standard set-up" line now names only off-hire dates for hired-in plant.

The build (`website-r12.json`) has 129 files and the same 58 pages and 118 redirects as R11;
`server/index.mjs` is unchanged, so the security headers are R11's. New main JS/CSS
`index-DF0QcrTV.js` and `index-se5vPspt.css`. R9's main JS/CSS, which R9 to R11 served, are kept
as retained assets (rebuilt from `528229d`, byte-identical to what jakh.net serves), so the
route map keeps every live route and adds only the two new files. The new image is built FROM
the live one, so every file it serves stays. ERP, CRM, gateway `nginx.conf` untouched.

Checked locally: website 60, gateway 15 and Python 500 tests (7 skipped) pass; in a browser, the
roles page (29, the plant titles, no Financial Controller) and the plant section in English and
Arabic, desktop and phone width (no sideways scroll), console empty.

Owner steps (website down for a few seconds at `cutover`; paste each output as text; stop at
anything starting with `STOPPED`). Cloud Shell lines refuse on the VM and VM lines refuse in Cloud Shell; if
the prompt shows the VM, type `exit` first. A first attempt on 30 October ran the Cloud Shell lines
on the VM: they failed, nothing changed, and the VM's gcloud left an unused SSH key there:

1. **Cloud Shell (`<user>@cloudshell`):** check out the release commit and ship it (Docker
   builds the site with the pinned Node image and compares it with the manifest; it must print
   `"build_matches_manifest": true` and 129 files):
   ```bash
   [ "$(hostname)" != <vm> ] && git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q ae66074 && python3 ~/jakherp-r6/deploy/release/website_release.py ship --checkout ~/jakherp-r6 --work ~/jakh-website-r12
   ```
   then, still in Cloud Shell, send it (it creates `~/.jakh-releases/website-20261030-r12/` on the VM
   and must print `source`):
   ```bash
   [ "$(hostname)" != <vm> ] && gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/website-20261030-r12 && tar -C ~/.jakh-releases/website-20261030-r12 -xzf - && ls ~/.jakh-releases/website-20261030-r12' < /home/jame17291/jakh-website-r12/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   [ "$(hostname)" != <vm> ] && gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** `facts`, `build` (no downtime; it must show
   `"routes_added": 2` and no failures), then `cutover`:
   ```bash
   [ "$(hostname)" = <vm> ] && W=~/.jakh-releases/website-20261030-r12/source/deploy/release/website_release.py && test -f "$W" && git -C ~/.jakh-releases/website-20261030-r12/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo python3 $W facts
   [ "$(hostname)" = <vm> ] && sudo python3 $W build
   [ "$(hostname)" = <vm> ] && sudo python3 $W cutover
   ```

Only if `cutover` stops, ask before doing anything: the tool's `rollback` stage puts back R11's
container (`website-20261024-r11/web/`) and the previous route map. Cloudflare keeps pages for up
to five minutes (`s-maxage=300`); the new pages show from outside within that time.

## Current hosted release: ERP r14 at demo.jakh.net (`jakh-maintenance-20261030-r14`), live 30 October 2026, 14:58 UTC: access review, plant slices 1 to 4, Studio slice 4

The owner ran every Cloud Shell and VM step from `f671a4e` on 30 October; no stage stopped. Every
VM line started with the hostname check. The exact times are in the private receipts under
`~/.jakh-releases/maintenance-20261030-r14/`.

| Item | State |
|---|---|
| Pack | `fetch_upstream.py` at `f671a4e`, no new vendor files; ship `da69e8bf…fb57`; the VM printed `source` and `f671a4e Release r14 …` |
| Facts | `jakh-maintenance-r13-live` running r13's image `sha256:f5043a67…1356`; the live gateway file is this checkout's (`826012a2…`); PDF AppArmor ready; 6.2 GB free |
| Build (14:49 UTC) | candidate image `sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452`; overlay 45 changed, 14 new, 0 removed, ok; manifest `06a60a55…ce60`, runtime manifest `5b0a8eed…d0f` |
| Backup (14:52 UTC) | ERP paused 32 s; database dump 14.8 MB, data 77.8 MB; versions before: `jakh_core` 20.0.2.1.0, `jakh_resources` 20.0.1.2.0, `jakh_designer` 20.0.1.0.0 |
| Rehearse (14:55 UTC) | passed, nothing blocking, nothing changed after review; raw counts `jakh_access_preset` 27 to 29 and the reviewed group and audit tables, as expected |
| Cut-over (receipt 14:58 UTC) | `jakh_access_preset` 27 to 29, `jakh_access_preset_group_rel` 85 to 92, `jakh_audit_event` 4017 to 4018 (one retired Financial Controller holder, the archived View as user); the new meter, fixed asset and lock-date tables appear as new and empty; every check true except `intake_rejects_without_key`, false through the gateway as since r1 (login, Arabic RTL, Brevo option, enquiries behind login, sign-up by invitation only, PDFs through the service, `module_versions`, `restarts_cleanly`, `websocket_evented_port` and `websocket_through_gateway`); r13 and `jakh-pdf-r13` kept stopped |
| ERP container | `jakh-maintenance-r14-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r14` |
| Demo-access key (15:03 UTC) | new key set in the ERP and JAKH CRM (both `ebfdcb63…`); 28 designations prepared for View as; outgoing email off; 2 portal personas; accounts with a contact email unchanged since r7 (Administrator and the seven `DEMO ONLY [JD2]` users) |
| Golden copy (15:04 UTC) | retaken from r14: `2026-10-30T150418Z` (database 14.9 MB, files 77.7 MB), in `gs://…/demo-golden/2026-10-30T150418Z/`; step C 0 enquiries, 0 deleted, 28 of 28 designations; `install`: `golden_matches_running_erp` true, tool `b9612704…1d80` (unchanged), timer active (22:00 UTC, 02:00 UAE) |
| Outside checks (15:07 UTC, from the Mac through Cloudflare) | login 200 and Arabic `dir="rtl"`; `/jsonrpc` and the database manager 404; `/jakh/demo-access` POST without a key 401 (GET redirects to login, the route is POST only); `/jakh/mcp` 401; OAuth metadata 200 with `jakh.read jakh.drafts`; jakh.net, ops.jakh.net and my.jakh.net 200 |
| CI | not checked from the laptop (no `gh`); look at `2af6c4a` and `f671a4e` on `JameelKhab/JAKH` |
| Not yet | signed in on the live demo: the CFO's Lock dates screen, the plant designations' menus, a meter reading, a parts issue and a depreciation run (covered by the local upgrade rehearsal and 426 native tests); the website follow-up below |

The text below is how r14 was prepared.

Prepared 30 October 2026 from `2af6c4a`.

What it ships (details in `ROADMAP.md`, `docs/PLANT.md` and `deploy/release/README-r4.md`):

- **Access review:** three plant designations (Workshop Supervisor, Maintenance Technician,
  Fleet Coordinator); the Plant & Equipment Manager keeps the plant register and sees plant
  bookings; every designation's workspace lists only menus it can open; planners and commercial
  reviewers gain read access where their job needs it.
- **Financial Controller retired; the CFO remains**, with a Lock dates screen (Accounting →
  Configuration) for the company lock dates.
- **Plant slices 1 to 4:** equipment behind plant bookings, hour meters and servicing by hours,
  spare parts on repairs issued by stores, and a fixed asset register with straight-line
  depreciation and disposal.
- **Studio slice 4** from the other session: custom screens in reports and automations.

Parent: the live r13 (`jakh-maintenance-r13-live`, image `sha256:f5043a67…1356`, source manifest
`ddcaff38…138d`, runtime manifest `13d4fe4f…241a`, from r13's build receipt). Upgrades
`jakh_core` (20.0.2.2.0), `jakh_operations`, `jakh_resources` (20.0.1.3.0), `jakh_branding`,
`jakh_designer` (20.0.1.1.0) and `jakh_mcp`: 59 addon files (45 changed, 14 new) since r13's
`2180c94`. Six new tables, empty until used. No new modules, no upstream apps, gateway
unchanged; the live data stays as it is.

What changes for people on the demo at the cut-over:

- Anyone holding the Financial Controller moves to the CFO with exactly the rights they had,
  until an administrator re-applies the CFO in Manage Employee Access. The demo's Financial
  Controller "View as" user is archived instead. Each move is in the audit log.
- Existing Plant & Equipment Managers keep their applied access until it is re-applied (the
  View as user is refreshed by step 6).
- Step 6 gives JAKH CRM and the ERP a new demo-access key in one command; leads' existing demo
  accounts keep working.

Checked locally (26 and 30 October 2026): a new synthetic database installed with r13's addons
and loaded with r13's demo seed, then `-u jakh_core,jakh_operations,jakh_resources,jakh_branding,jakh_designer,jakh_mcp`
from `2af6c4a`, as the cut-over does: exit 0, no ERROR lines, 817 tables before and 823 after,
business changes only `jakh_access_preset` (27 to 29), `jakh_access_preset_group_rel` (85 to 92)
and `jakh_audit_event` (+1), the reviewed `INSTALL_MAY_CHANGE`; versions as guarded. View as users
then prepared for all 28 designations, as step 6 does. Native tests on `2af6c4a`: 426, 0 failures,
errors or skips, on a fresh install and on an upgrade. Portable 500 tests and 9 frontend suites
green on `f671a4e`. CI not checked from the laptop: look at `2af6c4a` and `f671a4e` on GitHub
before step 1.

**The golden copy is retaken**, as after every release; its step C must show 28 of 28
designations. The reset tool is unchanged.

Owner steps (nothing runs until you run it; in Cloud Shell or on the VM, never in the Claude
app's terminal; paste each output as text; stop at any output that starts with `STOPPED` or
prints nothing where a line is expected). Every VM line starts with a check that it is on the
VM, so pasted into Cloud Shell it does nothing. ERP downtime: about a minute at `backup`, a few
minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q f671a4e && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r14-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261030-r14 && tar -C ~/.jakh-releases/maintenance-20261030-r14 -xzf - && ls ~/.jakh-releases/maintenance-20261030-r14' < /home/jame17291/jakh-r14-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `f671a4e Release r14 for demo.jakh.net: …`), then pause the nightly reset (must print
   `inactive`):
   ```bash
   [ "$(hostname)" = <vm> ] && R=~/.jakh-releases/maintenance-20261030-r14/source/deploy/release/release.py && D=~/.jakh-releases/maintenance-20261030-r14/source/deploy/release/demo_reset.py && T=~/.jakh-releases/maintenance-20261030-r14/source/deploy/release/tenant.py && test -f "$R" && test -f "$D" && test -f "$T" && git -C ~/.jakh-releases/maintenance-20261030-r14/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo systemctl stop jakh-demo-reset.timer && systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r13-live` running r13's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo facts
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo build > ~/r14-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r14-build.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo backup
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo rehearse > ~/r14-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r14-rehearse.out; }
   ```
   `build` must show `"changed": 45, "new": 14, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`. Its raw
   count list naming `jakh_access_preset`, `jakh_access_preset_group_rel` and `jakh_audit_event`
   is expected.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo cutover > ~/r14-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; head -40 ~/r14-cutover.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo restart-check
   ```
6. **VM, right after:** a new demo-access key for the ERP and JAKH CRM together, which also
   prepares View as users for every designation (no downtime; the key is never shown). Its
   receipt must show `"designations_prepared": 28`, then the CRM confirms the key:
   ```bash
   [ "$(hostname)" = <vm> ] && { K=$(openssl rand -hex 32); printf %s "$K" | sudo python3 $T --tenant demo demo-access-key && printf %s "$K" | sudo docker exec -i jakh-crm-live node bin/crm.mjs set-demo-key; unset K; }
   ```
7. **VM:** retake the golden copy and start the nightly reset again (`plan` names
   `jakh-maintenance-r14-live`; `golden` shows 28 of 28 designations; `install` shows
   `"golden_matches_running_erp": true` and ends with `active`):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $D plan
   [ "$(hostname)" = <vm> ] && sudo python3 $D golden --confirm demo
   [ "$(hostname)" = <vm> ] && sudo python3 $D install && systemctl is-active jakh-demo-reset.timer
   ```

That is the whole release. If `golden` stops with "Prepare every designation for View as
first", step 6 did not finish: nothing was changed, run step 6 again and then step 7. Only if a
stage fails after the cut-over and before new live writes, ask before doing anything: the release
tool's rollback stage restores the final backup and starts r13 again, and the golden copy then
has to be retaken with this `$D`.

Now that r14 is live, the website can follow: the designation count becomes 29, the roles page gains
the three plant titles and loses "Financial Controller" (`website/AGENTS.md`).

## Previous hosted release: ERP r13 at demo.jakh.net (`jakh-maintenance-20261026-r13`), live 26 October 2026, 11:59 UTC to 30 October, 14:58 UTC: custom screens made in Screen Builder

The owner ran every VM stage from `2180c94` on 26 October; no stage stopped. Every VM line
started with the hostname check. A first attempt the same hour pasted the VM lines into Cloud
Shell: each stopped at the hostname check and nothing ran (Cloud Shell's gcloud then asked for a
fresh sign-in). The exact times are in the private receipts under
`~/.jakh-releases/maintenance-20261026-r13/`.

| Item | State |
|---|---|
| Facts | `jakh-maintenance-r12-live` running r12's image; the live gateway file is this checkout's (`826012a2…`); 8.1 GB free |
| Build (11:52 UTC) | candidate image `sha256:f5043a675715549b079ebee8de6c85f6cf889e227bec8bcd08237a161f2e1356`; overlay 14 changed, 4 new, ok; source manifest `ddcaff386f121a89b730aa03c43db33ea5384260126dc3ed35671b2fdd98138d`, runtime manifest `13d4fe4fa95bec05f690b368ab17052b232e7dfb9dc2f053e151bb86af58241a` |
| Backup (11:54 UTC) | ERP paused 26 s; database dump 10.6 MB, data 36.1 MB |
| Rehearse (11:57 UTC) | passed, nothing blocking, nothing changed after review (the new `jakh_designer_screen` tables appear as new, empty), disposable stack removed |
| Cut-over (receipt 11:59 UTC) | every check true except `intake_rejects_without_key`, false through the gateway as since r1; existing business tables unchanged; versions as guarded; `websocket_through_gateway` true; r12 and `jakh-pdf-r12` kept stopped |
| ERP container | `jakh-maintenance-r13-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r13` |
| Golden copy (12:21 UTC) | retaken from r13: `2026-10-26T122041Z` (database 10.6 MB, files 35.9 MB), in `gs://…/demo-golden/2026-10-26T122041Z/`; step C 0 enquiries, 26 of 26 designations; `install`: identity recorded by golden, `golden_matches_running_erp` true, tool `b9612704…1d80`, timer active (22:00 UTC, 02:00 UAE) |
| Outside checks (12:23 UTC, from the Mac through Cloudflare) | the backend bundle served signed out (`/web/assets/…/web.assets_backend.min.js`, 8.4 MB) carries Screen Builder and Form Designer's link to it; OAuth metadata 200 with `jakh.read jakh.drafts`; `/jakh/mcp` in a browser and from apps 401 as before; login 200 and Arabic RTL, authorize signed out 303, `/jsonrpc` and the database manager 404, `/jakh/demo-access` 401; jakh.net (to `/en/`), ops.jakh.net and my.jakh.net (to `/portal/`) 200 |
| CI | `23c9cc3` and the release commit `2180c94`: all five jobs green on `JameelKhab/JAKH` |
| Not yet | signed in on the live demo: a Settings administrator publishing a custom screen (covered by the local upgrade rehearsal, the native tests and a browser run on a synthetic database) |

The text below is how r13 was prepared.

Step 5 of the AI/Excel/Studio plan in `ROADMAP.md`, slice 3; how it works in
`addons/jakh_designer/README.md`, "Custom screens". A Settings administrator makes a new kind of
record in Administration, Screen Builder: its own list, form and menu (under Custom screens,
Quality/HSE, Tender & BOQ or Reports), which JAKH roles can open it and which can add and change
records, and up to 8 list columns. Its fields come from Form Designer. Records belong to one
company and are archived, never deleted; the chatter keeps notes and attachments. AI Designer
drafts list a screen's form. Merged into `main` as `23c9cc3` (branch `studio-screens`). Release
commit `2180c94`.

Parent: the live r12 (`jakh-maintenance-r12-live`, image `sha256:5162a00f…ab0e`, source manifest
`9b33ce53…1c55`, runtime manifest `374cf626…f616`, from r12's build receipt). Upgrades
`jakh_designer` and `jakh_mcp`; 18 addon files (14 changed, 4 new) since r12's `66ff89c`, one of
them `jakh_core/excel_registry.py` (two entries its tests read; `jakh_core` is not upgraded). Two
new tables (`jakh_designer_screen` and its history); custom record types appear only when an
administrator publishes a screen. No version changes, no new modules, no upstream apps, gateway
unchanged; the live data stays as it is.

Checked locally (26 October 2026): a new synthetic database installed with r12's addons
(`66ff89c`), a Designer form published with r12's code, then `-u jakh_designer,jakh_mcp` with
r13's, as the cut-over does: exit 0, no ERROR lines, 815 tables before and 817 after, no
business table changed, versions unchanged; the r12 form keeps its fields; a screen published
there takes a record, lists in Form Designer and sits under Custom screens; the compiled backend
bundle carries Screen Builder (that check rolled back). Portable 500 tests green; native 407
tests (11 addons) green on a new synthetic database (`23c9cc3`), and the whole Screen Builder
flow was run in a browser on it; CI on `23c9cc3` and the release commit `2180c94`: all five
jobs green.

**The golden copy is retaken**, as after every release (a new image; the reset refuses a copy
from another one). The reset tool is unchanged (`install` shows the same `b9612704…1d80`).

Owner steps (nothing runs until you run it; in Cloud Shell or on the VM, never in the Claude
app's terminal; paste each output as text; stop at any output that starts with `STOPPED` or
prints nothing where a line is expected). Every VM line starts with a check that it is on the
VM, so pasted into Cloud Shell it does nothing. ERP downtime: about a minute at `backup`, a few
minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 2180c94 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r13-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261026-r13 && tar -C ~/.jakh-releases/maintenance-20261026-r13 -xzf - && ls ~/.jakh-releases/maintenance-20261026-r13' < /home/jame17291/jakh-r13-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `2180c94 Release r13 for demo.jakh.net: …`), then pause the nightly reset (must print
   `inactive`):
   ```bash
   [ "$(hostname)" = <vm> ] && R=~/.jakh-releases/maintenance-20261026-r13/source/deploy/release/release.py && D=~/.jakh-releases/maintenance-20261026-r13/source/deploy/release/demo_reset.py && test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261026-r13/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo systemctl stop jakh-demo-reset.timer && systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r12-live` running r12's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo facts
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo build > ~/r13-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r13-build.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo backup
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo rehearse > ~/r13-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r13-rehearse.out; }
   ```
   `build` must show `"changed": 14, "new": 4, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo cutover > ~/r13-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; head -40 ~/r13-cutover.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo restart-check
   ```
6. **VM, right after:** retake the golden copy and start the nightly reset again (`plan` names
   `jakh-maintenance-r13-live`; `install` shows `"golden_matches_running_erp": true` and ends
   with `active`):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $D plan
   [ "$(hostname)" = <vm> ] && sudo python3 $D golden --confirm demo
   [ "$(hostname)" = <vm> ] && sudo python3 $D install && systemctl is-active jakh-demo-reset.timer
   ```

That is the whole release. Only if a stage fails after the cut-over and before new live writes,
ask before doing anything: the release tool's rollback stage restores the final backup and
starts r12 again, and the golden copy then has to be retaken with this `$D`.

## Previous hosted release: ERP r12 at demo.jakh.net (`jakh-maintenance-20261026-r12`), live 26 October 2026, 10:35 to 11:59 UTC: Studio fields and conditions in the Form Designer

The owner ran every VM stage from `66ff89c` on 26 October; no stage stopped. Every VM line
started with the hostname check. The exact times are in the private receipts under
`~/.jakh-releases/maintenance-20261026-r12/`.

| Item | State |
|---|---|
| Facts | `jakh-maintenance-r11-live` running r11's image; the live gateway file is this checkout's (`826012a2…`); 8.3 GB free |
| Build (10:27 UTC) | candidate image `sha256:5162a00f6eee20bccc23ea99808f2769be4f57825de043457964f37980dfab0e`; overlay 8 changed, 0 new, ok; source manifest `9b33ce539afa701c537f25e5d65732b99a12df6a86cb74009b51fed11dca1c55`, runtime manifest `374cf626d104586968133c7ed33cf971d912489f52f026f65f4749f2a4b1f616` |
| Backup (10:28 UTC) | ERP paused 45 s; database dump 10.6 MB, data 27.6 MB (r11's backup: 38.6 MB; no business table changed at the rehearsal or the cut-over) |
| Rehearse (10:31 UTC) | passed, nothing blocking, no business table changed, disposable stack removed |
| Cut-over (receipt 10:35 UTC) | every check true except `intake_rejects_without_key`, false through the gateway as since r1; no business table changed; versions as guarded; `websocket_through_gateway` true; r11 and `jakh-pdf-r11` kept stopped |
| ERP container | `jakh-maintenance-r12-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r12` |
| Golden copy (10:37 UTC) | retaken from r12: `2026-10-26T103645Z` (database 10.6 MB, files 27.5 MB), in `gs://…/demo-golden/2026-10-26T103645Z/`; step C 0 enquiries, 26 of 26 designations; `install`: identity recorded by golden, `golden_matches_running_erp` true, tool `b9612704…1d80`, timer active (22:00 UTC, 02:00 UAE) |
| Outside checks (10:40 UTC, from the Mac through Cloudflare) | the backend bundle served signed out (`/web/assets/…/web.assets_backend.min.js`, 8.4 MB) carries the new editor (choices, links, Show/Required conditions); OAuth metadata 200 with `jakh.read jakh.drafts`; `/jakh/mcp` in a browser shows the page, apps get the JSON 401; login 200 and Arabic RTL, authorize signed out 303, `/jsonrpc` and the database manager 404, `/jakh/demo-access` 401; jakh.net (to `/en/`), ops.jakh.net and my.jakh.net (to `/portal/`) 200 |
| CI | `10b6ec4`, `34ef76e` and the release commit `66ff89c`: all five jobs green on `JameelKhab/JAKH` |
| Not yet | signed in on the live demo: a Settings administrator adding a dropdown, link or amount field and a condition (covered by the local upgrade rehearsal and the native tests on synthetic databases) |

The text below is how r12 was prepared.

Step 5 of the AI/Excel/Studio plan in `ROADMAP.md`, slices 1 and 2; how they work in
`addons/jakh_designer/README.md`, "Forms". A Settings administrator can add dropdown (1 to 30
choices), link (one record of a reviewed type, no quick-create) and amount fields (in the form's
own currency), and show any added field only when a condition holds and require it always or
only when a condition holds, from another added field or the form's status. Conditions become
the native view's `invisible`/`required` expressions; no free-form expression is accepted. AI
Designer drafts get the same rules and each form's status steps. Merged into `main` as `10b6ec4`
(branch `studio-fields`) and `34ef76e` (branch `studio-conditions`). Release commit `66ff89c`.

Parent: the live r11 (`jakh-maintenance-r11-live`, image `sha256:ba7aa9e6…936fc`, source manifest
`8ef04e88…8dce4`, runtime manifest `e738bcb0…c4ba`, from r11's build receipt). Upgrades
`jakh_designer` and `jakh_mcp`; 8 addon files changed (7 `jakh_designer`, 1 `jakh_mcp`), none
new, since r11's `cd9fd63`; no new tables or columns, no version changes, no new modules, no
upstream apps, gateway unchanged; the live data stays as it is, published designs included.

Checked locally (26 October 2026): a new synthetic database installed with r11's addons
(`cd9fd63`), a Designer form published with r11's code, then `-u jakh_designer,jakh_mcp` with
r12's, as the cut-over does: exit 0, no ERROR lines, 815 tables before and after, no business
table changed, versions unchanged; the published form keeps its fields, the catalog offers 7
link targets and the tender study's 5 status steps, the compiled backend bundle carries the
condition editor. Portable 498 tests green; native `jakh_designer` 14 and `jakh_mcp` 15 tests
green on a new synthetic database (`34ef76e`); CI on `10b6ec4`, `34ef76e` and the release commit
`66ff89c`: all five jobs green.

**The golden copy is retaken**, as after every release (a new image; the reset refuses a copy
from another one). The reset tool is unchanged (`install` shows the same `b9612704…1d80`).

Owner steps (nothing runs until you run it; in Cloud Shell or on the VM, never in the Claude
app's terminal; paste each output as text; stop at any output that starts with `STOPPED` or
prints nothing where a line is expected). Every VM line starts with a check that it is on the
VM, so pasted into Cloud Shell it does nothing. ERP downtime: about a minute at `backup`, a few
minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 66ff89c && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r12-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261026-r12 && tar -C ~/.jakh-releases/maintenance-20261026-r12 -xzf - && ls ~/.jakh-releases/maintenance-20261026-r12' < /home/jame17291/jakh-r12-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `66ff89c Release r12 for demo.jakh.net: …`), then pause the nightly reset (must print
   `inactive`):
   ```bash
   [ "$(hostname)" = <vm> ] && R=~/.jakh-releases/maintenance-20261026-r12/source/deploy/release/release.py && D=~/.jakh-releases/maintenance-20261026-r12/source/deploy/release/demo_reset.py && test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261026-r12/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo systemctl stop jakh-demo-reset.timer && systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r11-live` running r11's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo facts
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo build > ~/r12-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r12-build.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo backup
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo rehearse > ~/r12-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r12-rehearse.out; }
   ```
   `build` must show `"changed": 8, "new": 0, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo cutover > ~/r12-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; head -40 ~/r12-cutover.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo restart-check
   ```
6. **VM, right after:** retake the golden copy and start the nightly reset again (`plan` names
   `jakh-maintenance-r12-live`; `install` shows `"golden_matches_running_erp": true` and ends
   with `active`):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $D plan
   [ "$(hostname)" = <vm> ] && sudo python3 $D golden --confirm demo
   [ "$(hostname)" = <vm> ] && sudo python3 $D install && systemctl is-active jakh-demo-reset.timer
   ```

That is the whole release. Only if a stage fails after the cut-over and before new live writes,
ask before doing anything: the release tool's rollback stage restores the final backup and
starts r11 again, and the golden copy then has to be retaken with this `$D`.

## Previous hosted release: ERP r11 at demo.jakh.net (`jakh-maintenance-20261026-r11`), live 26 October 2026, 08:54 to 10:35 UTC: AI apps prepare drafts (Excel import and Designer)

The owner ran every VM stage from `cd9fd63` on 26 October; no stage stopped. Every VM line
started with the hostname check. The exact times are in the private receipts under
`~/.jakh-releases/maintenance-20261026-r11/`.

| Item | State |
|---|---|
| Facts | `jakh-maintenance-r10-live` running r10's image; the live gateway file is this checkout's (`826012a2…`); 8.4 GB free |
| Build (08:48 UTC) | candidate image `sha256:ba7aa9e6c2c9e48e2c374d833f9b2a01b5d69b09c02553e539e63b35294936fc`; overlay 12 changed + 1 new, ok; source manifest `8ef04e88…8dce4`, runtime manifest `e738bcb0…c4ba` |
| Backup (08:50 UTC) | ERP paused 34 s; database dump 10.6 MB, filestore 38.6 MB |
| Rehearse (08:52 UTC) | passed, nothing blocking, no business table changed, disposable stack removed |
| Cut-over (receipt 08:54 UTC) | every check true except `intake_rejects_without_key`, false through the gateway as since r1; no business table changed; versions as guarded; 3 workers; `websocket_through_gateway` true; r10 and `jakh-pdf-r10` kept stopped |
| ERP container | `jakh-maintenance-r11-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r11` |
| Golden copy (08:55 UTC) | retaken from r11: `2026-10-26T085510Z` (database 10.6 MB, files 38.5 MB), in `gs://…/demo-golden/2026-10-26T085510Z/`; step C 0 enquiries, 26 of 26 designations; `install`: identity recorded by golden, `golden_matches_running_erp` true, tool `b9612704…1d80`, timer active (22:00 UTC, 02:00 UAE) |
| Outside checks (08:58 UTC, from the Mac through Cloudflare) | OAuth metadata and registration offer `jakh.read jakh.drafts`; `/jakh/mcp` in a browser shows the page, apps get the JSON 401; login 200 and Arabic RTL, authorize signed out 303, `/jsonrpc` and the database manager 404, `/jakh/demo-access` 401; jakh.net, ops.jakh.net and my.jakh.net 200 |
| CI | `cd9fd63` and `e3d3242`: all five jobs green on `JameelKhab/JAKH` |
| Not yet | a real AI app connected with drafts allowed (a lead's demo account for Excel drafts; Designer drafts need a Settings administrator, which demo leads are not) |

The text below is how r11 was prepared.

Step 4 of the AI/Excel/Studio plan in `ROADMAP.md`, both slices; how it works in `docs/MCP.md`,
"Drafts through the Excel import" and "Designer drafts". A connection may prepare drafts when the app asks for the
scope `jakh.drafts`, Settings allows AI drafts (new switch, on by default) and the person leaves
"Also let it prepare drafts" ticked on the consent page; it then gets `list_import_screens`,
`preview_import` and `import_drafts` over jakh_core's Excel engine: preview always rolled back,
then exactly the previewed rows, all or none, drafts only, the person's own rights, recorded in
Business Audit. A Settings administrator's drafts connection also gets the Designer tools:
`list_designer_items`, `describe_report_fields`, `save_form_draft` (a form layout draft, version-
checked; no field or view exists until a person publishes it in Form Designer, and there is no
publish tool) and `save_report` (a report definition private to the person, with a preview of
its first 20 records). Existing connections and API keys stay read-only. Merged into `main` as
`f97d839` (branch `mcp-drafts`) and `e3d3242` (branch `designer-drafts`). Release commit
`cd9fd63` (the first one, `c20698f`, never ran on the VM).

Parent: the live r10 (`jakh-maintenance-r10-live`, image `sha256:b39bad8f…db70`, source manifest
`ba9e512c…1d77`, runtime manifest `b37d27d9…bef3`, from r10's build receipt). Upgrades
`jakh_mcp`; 13 addon files (12 changed, 1 new) since r10's `29ca986`; a new column
`jakh_mcp_grant.access` (existing connections `read`); no version changes, no new modules, no
upstream apps, gateway unchanged; the live data stays as it is.

Checked locally (26 October 2026), for `f97d839` and again for `e3d3242`: a new synthetic database
installed with r10's addons (`29ca986`) and then `-u jakh_mcp` with r11's, as the cut-over does:
exit 0, no ERROR lines, 815 tables before and after, no business table changed, versions
unchanged, the column and the consent page present. Native `jakh_designer` and `jakh_mcp` 23
tests green on `e3d3242`; CI on `e3d3242` all five jobs green. Portable 486 tests green; native 400 tests (11 addons) green on a new
synthetic database (`f97d839`). CI: four jobs green on `f97d839`; its native job again could
not download the Odoo source from nightly.odoo.com. On `c20698f` and later GitHub started no job:
"recent account payments have failed or your spending limit needs to be increased" (the private
repository's Actions minutes; several native runs had hung 45 minutes on that download). The
owner settles it under GitHub Settings, Billing & plans; CI runs again on the next push. The
repository then moved to `JameelKhab/JAKH` (26 October) and CI's download became cached with
timeouts (`b76c548`): its first runs there, on `b76c548` (which contains `c20698f` and the drafts
code), passed all five jobs, the native suite included.

**The golden copy is retaken**, as after every release (a new image; the reset refuses a copy
from another one).

Owner steps (nothing runs until you run it; paste each output as text; stop at any output that
starts with `STOPPED` or prints nothing where a line is expected). Every VM line starts with a
check that it is on the VM, so pasted into Cloud Shell it does nothing. ERP downtime: about a
minute at `backup`, a few minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q cd9fd63 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r11-ship
   ```
   then send it to the VM (it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261026-r11 && tar -C ~/.jakh-releases/maintenance-20261026-r11 -xzf - && ls ~/.jakh-releases/maintenance-20261026-r11' < /home/jame17291/jakh-r11-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `cd9fd63 Release r11 ships Designer drafts too …`), then pause the nightly reset (must
   print `inactive`):
   ```bash
   [ "$(hostname)" = <vm> ] && R=~/.jakh-releases/maintenance-20261026-r11/source/deploy/release/release.py && D=~/.jakh-releases/maintenance-20261026-r11/source/deploy/release/demo_reset.py && test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261026-r11/source log --oneline -1
   [ "$(hostname)" = <vm> ] && sudo systemctl stop jakh-demo-reset.timer && systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r10-live` running r10's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo facts
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo build > ~/r11-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r11-build.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo backup
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo rehearse > ~/r11-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r11-rehearse.out; }
   ```
   `build` must show `"changed": 12, "new": 1, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   [ "$(hostname)" = <vm> ] && { sudo nohup setsid python3 $R --tenant demo cutover > ~/r11-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; head -40 ~/r11-cutover.out; }
   [ "$(hostname)" = <vm> ] && sudo python3 $R --tenant demo restart-check
   ```
6. **VM, right after:** retake the golden copy and start the nightly reset again (`plan` names
   `jakh-maintenance-r11-live`; `install` shows `"golden_matches_running_erp": true` and ends
   with `active`):
   ```bash
   [ "$(hostname)" = <vm> ] && sudo python3 $D plan
   [ "$(hostname)" = <vm> ] && sudo python3 $D golden --confirm demo
   [ "$(hostname)" = <vm> ] && sudo python3 $D install && systemctl is-active jakh-demo-reset.timer
   ```

That is the whole release. Only if a stage fails after the cut-over and before new live writes,
ask before doing anything: the release tool's rollback stage restores the final backup and
starts r10 again, and the golden copy then has to be retaken with this `$D`.

## Previous hosted release: ERP r10 at demo.jakh.net (`jakh-maintenance-20261026-r10`), live 25 October 2026, 22:54 UTC to 26 October, 08:54 UTC: the AI connection address explains itself in a browser

The owner ran every VM stage from `29ca986` on 25 October (26 October in the UAE). The first
cut-over passed and was then rolled back by running the rollback line as a step (below); the
second cut-over, after clearing its two leftovers, is the live one. The exact times are in the
private receipts under `~/.jakh-releases/maintenance-20261026-r10/`.

| Item | State |
|---|---|
| Facts, build, backup, rehearse | as in the first attempt below: image `sha256:b39bad8f…db70`, overlay 3 changed, 0 new, ok; rehearsal passed, no business table changed |
| Leftovers cleared | the stopped `jakh-maintenance-r10-live` removed (`docker rm`), the first cut-over's `final-backup` moved to `final-backup-first-cutover`; r9 and `jakh-pdf-r9` were running |
| Cut-over (receipt 22:54 UTC) | fresh final backup, then `-u jakh_mcp`; every check true except `intake_rejects_without_key`, false through the gateway as since r1; no business table changed; versions as guarded; 3 workers; `websocket_through_gateway` true; r9 and `jakh-pdf-r9` kept stopped |
| ERP container | `jakh-maintenance-r10-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r10` |
| Golden copy and nightly reset | golden copy `2026-10-25T224445Z`, taken in the first attempt from r10's image; `status`: `"match": true` with the new `jakh-maintenance-r10-live` (same image); reset tool `b9612704…1d80`, `jakh-demo-reset.timer` active (22:00 UTC, 02:00 UAE) |
| Outside checks (22:55 UTC, from the Mac through Cloudflare) | `/jakh/mcp` in a browser: 401 with the `WWW-Authenticate` challenge and the page, English (`lang="en" dir="ltr"`, the address, the demo line) and Arabic (`dir="rtl"`), seen rendered in a browser too; apps (event-stream GET, POST `initialize`) still get the JSON challenge 401. Unchanged: login 200 and Arabic RTL, OAuth discovery 200, authorize signed out 303, `/jsonrpc` and the database manager 404, `/jakh/demo-access` 401; jakh.net, ops.jakh.net and my.jakh.net 200 |
| CI | release commit `29ca986` and `17b9f4c`: four jobs green; the native job could not download the Odoo source from nightly.odoo.com (refusing connections, 25 October evening), so it has not run on these commits yet. Locally: portable 485, native `jakh_mcp` 9, upgrade rehearsal from r9 |
| AI connection test (26 October, about 23:10 UTC) | Live demo, as an AI app up to the sign-in: the 401 challenge, protected-resource and authorization-server metadata, registration with Claude's callback (201), authorize signed out 303 to the JAKH sign-in page (200). Signed in, on a local copy of r10 (synthetic database, demo accounts on, real HTTP server on localhost): a synthetic lead with valid demo access signed in, saw the consent page, allowed; back to `https://claude.ai/api/mcp/auth_callback` with state and `iss`; token exchange without browser cookies (Bearer, 3600 s, `jakh.read`, refresh token); `initialize` (protocol 2025-06-18, server `jakh-erp` 20.0.1.0.0), 7 tools listed, `get_context`, `list_models`, `describe_model` and `search_records` answered as the lead, a model outside the list refused; refresh rotated the token (old one 401); revoke ended it (401); Business Audit has `mcp.connected`, each tool call and `mcp.disconnected`. The synthetic administrator was refused on the consent page ("On the demo, AI connections are for leads with valid demo access"), no connection made |
| Not yet | a real AI app (Claude) connected to demo.jakh.net with a lead's demo account: the sign-in needs a person with a demo account |

Rollback, only before new live writes: `release.py --tenant demo rollback` (it needs the final
backup of the live cut-over, `final-backup`); then retake the golden copy and `install` with
r10's `demo_reset.py`.

The text below is how r10 was prepared and its first attempt. What it changes: the section
"Live with r10: the AI connection address explains itself in a browser" below (`17b9f4c`).
Release commit `29ca986`.

Parent: the live r9 (`jakh-maintenance-r9-live`, image `sha256:11a5b804…a31ea`, source manifest
`7d891074…5f20`, runtime manifest `1a5fb6a4…5e48`, from r9's build receipt; r9 was built from
`0e4252c`). Upgrades `jakh_mcp` only; 3 addon files changed since r9's addons, none new; no
version changes, no new modules, no upstream apps, gateway unchanged (the checkout's
`gateway/nginx.conf` is the live `826012a2…`); the live data stays as it is.

Checked locally (26 October 2026): a new synthetic database installed with r9's addons
(`0e4252c`) and then `-u jakh_mcp` with r10's, as the cut-over does: exit 0, no ERROR lines,
815 tables before and after, no business table changed, versions unchanged. Portable 485 tests
green; native `jakh_mcp` 9 tests green on a new synthetic database (`17b9f4c`).

**First attempt (25 October, 22:3x–22:47 UTC), rolled back after it had passed.** `facts` (r9
running r9's image, the live gateway the checkout's, 8.8 GB free), `build` (image
`sha256:b39bad8f483d6280031b79427b547ca36ece7bf413087189f7f2b8dea825db70`, overlay 3 changed,
0 new, ok; source manifest `ba9e512c…1d77`, runtime manifest `b37d27d9…bef3`), `backup` (ERP
paused 33 s, dump 10.6 MB), `rehearse` (passed, nothing blocking, no business table changed,
stack removed), `cutover` (receipt 22:42 UTC: every check true except
`intake_rejects_without_key`, no business table changed, r9 and `jakh-pdf-r9` kept stopped),
`restart-check` (`jakh-maintenance-r10-live` restarts cleanly), `plan`, `golden` (copy
`2026-10-25T224445Z` from r10's image, step C 0 enquiries, 26 of 26 designations) and
`install` (`golden_matches_running_erp` true, timer active) all passed. Then the rollback line
below was run as if it were a step: it stopped `jakh-maintenance-r10-live` (kept, restart policy
`no`), removed `jakh-pdf-r10`, restored the final backup (22:42) and started r9 and
`jakh-pdf-r9` (22:47, `old_app_running` true). demo.jakh.net served r9 again (login 200, the
address still the JSON challenge in a browser, 22:49 UTC). The golden copy and the installed
reset stayed r10's.

Cutting over again with `29ca986`'s tools needs two leftovers cleared first: the stopped
`jakh-maintenance-r10-live` (the cut-over refuses while it exists, before anything stops) and
`final-backup` (the cut-over stops r9 before it creates that folder, and would then fail on the
existing one, leaving the ERP down). Main after `29ca986` checks `final-backup` before anything
stops. The golden copy `2026-10-25T224445Z` was taken from r10's image, so a second cut-over from
the same image needs no new golden copy: `status` shows `"match": true` again.

**The golden copy is retaken again.** Every release builds a new image, and since `298fbce` the
nightly reset refuses a golden copy taken from another image (it restores nothing and emails).
The steps pause the reset, release r10, retake the golden copy from r10 and start the reset
again; the reset tool `install` puts in is the same as now (`b9612704…1d80`).

Owner steps (nothing runs until you run it; in Cloud Shell or on the VM, never in the Claude
app's terminal; paste each output as text; stop at any output that starts with `STOPPED` or
prints nothing where a line is expected). ERP downtime: about a minute at `backup`, a few
minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the release commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 29ca986 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r10-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261026-r10 && tar -C ~/.jakh-releases/maintenance-20261026-r10 -xzf - && ls ~/.jakh-releases/maintenance-20261026-r10' < /home/jame17291/jakh-r10-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `29ca986 Release r10 …`), then pause the nightly reset (must print `inactive`):
   ```bash
   R=~/.jakh-releases/maintenance-20261026-r10/source/deploy/release/release.py; D=~/.jakh-releases/maintenance-20261026-r10/source/deploy/release/demo_reset.py; test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261026-r10/source log --oneline -1
   sudo systemctl stop jakh-demo-reset.timer; systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r9-live` running r9's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   sudo python3 $R --tenant demo facts
   sudo nohup setsid python3 $R --tenant demo build > ~/r10-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r10-build.out
   sudo python3 $R --tenant demo backup
   sudo nohup setsid python3 $R --tenant demo rehearse > ~/r10-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r10-rehearse.out
   ```
   `build` must show `"changed": 3, "new": 0, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   sudo nohup setsid python3 $R --tenant demo cutover > ~/r10-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; head -40 ~/r10-cutover.out
   sudo python3 $R --tenant demo restart-check
   ```
6. **VM, right after:** retake the golden copy and start the nightly reset again (`plan` names
   `jakh-maintenance-r10-live`; `install` shows `"golden_matches_running_erp": true` and ends
   with `active`):
   ```bash
   sudo python3 $D plan
   sudo python3 $D golden --confirm demo
   sudo python3 $D install; systemctl is-active jakh-demo-reset.timer
   ```

Rollback, only before new live writes: `sudo python3 $R --tenant demo rollback` restores the
final backup and starts r9 and `jakh-pdf-r9` again; then retake the golden copy and `install`
with the same `$D` (the reset tool works under any release: `golden` records whichever ERP is
running). Do not use r9's own folder's `demo_reset.py`: it is the version from before the
24 October fix.

## Previous hosted release: ERP r9 at demo.jakh.net (`jakh-maintenance-20261025-r9`), live 25 October 2026: Excel templates and imports

The owner ran every VM stage on 25 October. The first attempt from `0e4252c` stopped at the
rehearsal's review and changed nothing live (below); the owner resumed from `535c8b7`, which
accepted the recorded rehearsal, and no later stage stopped. The exact times are in the private
receipts under `~/.jakh-releases/maintenance-20261025-r9/`.

| Item | State |
|---|---|
| Facts, build, backup (first attempt) | r8 running r8's image, the live gateway the checkout's; candidate image `sha256:11a5b804…a31ea`, overlay 11 changed + 9 new, ok; ERP paused 43 s, dump 10.6 MB |
| Resume (from `535c8b7`) | packed in Cloud Shell (ship `9fb3ad68…a92c`), sent to `~/.jakh-releases/r9-fix`; the r9 checkout moved to `535c8b7` with a clean tree; nightly reset paused (`inactive`) |
| Rehearsal | accepted from the recorded results: passed, nothing blocking, nothing left after review (`jakh_excel_transfer` `[null, 0]`, added and empty); login, Arabic RTL, module versions, PDF through the service (healthy, token required), `restarts_cleanly`, websocket on the evented port, invitation-only sign-up all true. Its receipt still read `"disposable_stack_removed": false`, copied from the failed rehearsal's receipt although the stage removes the stack; `b11b84e` measures it instead |
| Cut-over (receipt 20:48 UTC) | every check true except `intake_rejects_without_key`, false through the gateway as since r1; no business table changed (`business_counts_changed` only `jakh_excel_transfer` `[null, 0]`); versions as guarded (`jakh_core` and `jakh_estimate` 20.0.2.1.0, `jakh_operations` 20.0.5.1.0, `jakh_mcp` 20.0.1.0.0, all unchanged); 3 workers; `websocket_through_gateway` true; `old_app_kept_stopped` and `parent_pdf_kept_stopped` true |
| ERP container | `jakh-maintenance-r9-live` (`restart-check`: restarts cleanly); PDF service `jakh-pdf-r9`; r8's `jakh-maintenance-r8-live` and `jakh-pdf-r8` stopped by the cut-over with restart policy `no` |
| Golden copy (20:49 UTC) | retaken from r9 (`"app": "jakh-maintenance-r9-live"`): `2026-10-25T204943Z` (database 10.6 MB, files 27.5 MB), in `gs://…/demo-golden/2026-10-25T204943Z/`; step C: 0 enquiries, 0 deleted, demo accounts kept, 26 of 26 designations prepared. It replaces `2026-10-25T194703Z` (taken from r8) as the copy the reset restores |
| Nightly reset | `plan` named `jakh-maintenance-r9-live`; `install` from r9's tools: `/opt/jakh-demo-reset/demo_reset.py` (`09dc23e3…c813`, the same tool as r8's), `jakh-demo-reset.timer` active (22:00 UTC, 02:00 UAE). Then the golden-copy identity check (`298fbce`) installed from `d1b5718`, and the account hand-over fix from `7bcfced`: the first reset that completed, 21:49 UTC, 38 accounts kept (below) |
| Outside checks (20:53 UTC, from the Mac through Cloudflare) | login 200 (JAKH, the demo-accounts line), Arabic login `dir="rtl"`; `/.well-known/oauth-protected-resource/jakh/mcp` and `/.well-known/oauth-authorization-server` 200 with `https://demo.jakh.net` addresses; `POST /jakh/mcp` without a token 401 with `WWW-Authenticate: Bearer resource_metadata=…`; the preflight 204; `/jakh/oauth/token` without a client 401; `/jakh/subscription` without the key 401; `/jakh/oauth/authorize` signed out 303; `/jsonrpc`, `/xmlrpc/2/common`, `/json/2/…`, `/doc`, the database manager and `/web/signup` 404; `/jakh/demo-access` 401; `/websocket` 101 over HTTP/1.1; jakh.net, ops.jakh.net and my.jakh.net 200 |
| Not yet | the Excel button and a workbook download seen signed in on demo.jakh.net (nothing of it is visible signed out) |

Rollback: `release.py --tenant demo rollback` restores the final backup and starts r8 and
`jakh-pdf-r8` again; it is only for before new live writes, and the golden copy then has to be
retaken from r8's tools.

The text below is how r9 was prepared and the first attempt.

Step 3 of the AI/Excel/Studio plan in `ROADMAP.md`, first slice; how it works in
`docs/EXCEL.md`. An **Excel** button on the lists of tender studies, contracts, WBS, cost
codes, locations, disciplines and purchase requests: download a bilingual workbook (blank or
with the current records and their JAKH IDs), upload it, preview (always rolled back), import
(all or nothing). New records are drafts; only drafts change; workflow fields are never
columns; everything runs with the person's own rights; downloads and imports are recorded in
Business Audit. Tender BOQ lines keep using the reviewed BOQ intake. `excel_registry.py`
classifies every `jakh.*` model and ten native screens, and `TestExcelCoverage` fails for a
model in no list. Merged into `main` from branch `excel-import` (`4d9b31e`; CI all five jobs
green, the native job on its second attempt after a download timeout). Release commit `0e4252c` (CI all
five jobs green, native regression included).

Parent: the live r8 (`jakh-maintenance-r8-live`, image `sha256:287af14d…1e57`, source manifest
`7249f394…6413`, runtime manifest `e021047d…16e9`, from r8's build receipt). Upgrades
`jakh_core`, `jakh_estimate` and `jakh_operations`; 20 addon files (11 changed, 9 new) since
r8's `47953e9`; no version changes, no new modules, no upstream apps, gateway unchanged (the
checkout's `gateway/nginx.conf` is the live `826012a2…`); the live data stays as it is.

Checked locally (25 October 2026): a new synthetic database installed with r8's addons
(`47953e9`) and then `-u jakh_core,jakh_estimate,jakh_operations` with r9's, as the cut-over
does: exit 0, no ERROR lines, every module version as guarded and unchanged, no business table
changed rows, one table added (`jakh_excel_transfer`, the Excel dialog's own records). Portable
471 tests and the frontend suites green; native 396 tests (11 addons) green on a new synthetic
database.

**The golden copy is retaken again.** r9 adds a table and screens that the 24 October golden
copy lacks. The guard would not notice (no version changes), but each nightly reset would
quietly remove the Excel screen. The steps pause the reset, release r9, retake the golden copy
from r9 and start the reset again.

**First attempt (25 October, 19:41–19:48 UTC), from `0e4252c`:** `facts` (r8 running, gateway
the checkout's), `build` (image `sha256:11a5b804f8909116426388e4e9f2c3ceb8a8b2e8786c5713a54c8ecbc21a31ea`,
overlay 11 changed + 9 new, ok; source manifest `7d891074…5f20`, runtime manifest
`1a5fb6a4…5e48`) and `backup` (ERP paused 43 s; dump 10.6 MB) passed. `rehearse` stopped with
`"blocking": []` and one change for review, `jakh_excel_transfer` `[null, 0]`: the review excused
tables a release creates only when it installs new modules (fixed in `535c8b7`, below). Its
disposable stack was kept for inspection. `cutover` then refused (`Rehearsal did not pass`), so
r8 stayed live and unchanged. `golden` and `install` ran on r8: golden copy
`2026-10-25T194703Z` (taken from r8, so the nightly reset stays safe on r8), timer active.

**To resume** from that attempt: put `535c8b7`'s tools into the r9 folder, accept the recorded
rehearsal (no new measurements; it also removes the kept stack), then cut over and retake the
golden copy from r9. Stop at any output that starts with `STOPPED` or prints nothing where a
line is expected, and paste it.

1. **Cloud Shell (`<user>@cloudshell`):** pack `535c8b7`:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 535c8b7 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r9-fix-ship
   ```
   then send it to a new folder beside the release (not the line it prints, which would make
   the existing r9 folder again; this one must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/r9-fix && tar -C ~/.jakh-releases/r9-fix -xzf - && ls ~/.jakh-releases/r9-fix' < /home/jame17291/jakh-r9-fix-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** move the r9 checkout to `535c8b7` (must print
   `535c8b7 Release review: …`) and name the tools:
   ```bash
   S=~/.jakh-releases/maintenance-20261025-r9/source; git -C $S fetch -q ~/.jakh-releases/r9-fix/source HEAD && git -C $S checkout -q FETCH_HEAD && test -z "$(git -C $S status --porcelain)" && git -C $S log --oneline -1
   R=$S/deploy/release/release.py; D=$S/deploy/release/demo_reset.py
   ```
4. **VM:** pause the nightly reset (must print `inactive`), then accept the recorded rehearsal
   (must show `"passed": true` and `"accepted_from_recorded_results": true`):
   ```bash
   sudo systemctl stop jakh-demo-reset.timer; systemctl is-active jakh-demo-reset.timer
   sudo python3 $R --tenant demo accept-rehearsal
   ```
5. **VM:** steps 5 and 6 of the original steps below (cut-over, restart check, golden copy, the
   reset installed again).

The original owner steps (steps 1 to 4 ran in the first attempt; nothing runs until you run
it; in Cloud Shell or on the VM, never in the Claude app's terminal; paste each output as
text). ERP downtime: about a minute at `backup`, a few minutes at `cutover`, a minute or two at
`golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the reviewed commit:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 0e4252c && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r9-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261025-r9 && tar -C ~/.jakh-releases/maintenance-20261025-r9 -xzf - && ls ~/.jakh-releases/maintenance-20261025-r9' < /home/jame17291/jakh-r9-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tools and check they arrived (must
   print `0e4252c Release r9 …`), then pause the nightly reset (must print `inactive`):
   ```bash
   R=~/.jakh-releases/maintenance-20261025-r9/source/deploy/release/release.py; D=~/.jakh-releases/maintenance-20261025-r9/source/deploy/release/demo_reset.py; test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261025-r9/source log --oneline -1
   sudo systemctl stop jakh-demo-reset.timer; systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** `facts` (`jakh-maintenance-r8-live` running r8's image), `build` (no downtime),
   `backup`, `rehearse` (on a copy):
   ```bash
   sudo python3 $R --tenant demo facts
   sudo nohup setsid python3 $R --tenant demo build > ~/r9-build.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r9-build.out
   sudo python3 $R --tenant demo backup
   sudo nohup setsid python3 $R --tenant demo rehearse > ~/r9-rehearse.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; head -16 ~/r9-rehearse.out
   ```
   `build` must show `"changed": 11, "new": 9, "ok": true`; the rehearsal's top lines
   `"blocking": []`, `"business_counts_changed_after_review": {}` and `"passed": true`.
5. **VM:** `cutover` (every check true except `intake_rejects_without_key`, false through the
   gateway as since r1), then `restart-check`:
   ```bash
   sudo nohup setsid python3 $R --tenant demo cutover > ~/r9-cutover.out 2>&1 & sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; tail -60 ~/r9-cutover.out
   sudo python3 $R --tenant demo restart-check
   ```
6. **VM, the same day:** retake the golden copy and start the nightly reset again (`plan`
   names `jakh-maintenance-r9-live`; `install` ends with `active`):
   ```bash
   sudo python3 $D plan
   sudo python3 $D golden --confirm demo
   sudo python3 $D install; systemctl is-active jakh-demo-reset.timer
   ```

Rollback, only before new live writes: `sudo python3 $R --tenant demo rollback` restores the
final backup and starts r8 and `jakh-pdf-r8` again; if step 6 already ran, retake the golden
copy from r8's tools (`~/.jakh-releases/maintenance-20261024-r8/source/deploy/release/demo_reset.py
golden --confirm demo`) and check the timer is active.

## Live with r10 (25 October 2026, 22:54 UTC): the AI connection address explains itself in a browser

The owner opened `https://demo.jakh.net/jakh/mcp` in a browser and saw only
`{"error": "unauthorized"}`, which is correct for an address meant for AI apps but reads as
broken. `jakh_mcp` (`controllers/mcp.py`) now answers a browser (GET, no token, `Accept` with
`text/html`) with the same 401 and `WWW-Authenticate` challenge and a short English or Arabic
page: what the address is for, the steps to add it in Claude, other MCP apps, read-only, and
who may sign in on that system (demo: leads with valid demo access; switched off; otherwise
your own account). AI apps get exactly the JSON challenge as before. Code and Arabic catalog
only: no data file, view or version change, so a release ships the file and needs no module
upgrade for it. Details in `docs/MCP.md`, "Connecting".

Live with ERP r10 (above, release commit `29ca986`).

## Live (25 October 2026, 21:49 UTC): the nightly demo reset gives the accounts to the ERP on the shell's input; first completed reset

The owner ran the steps below from `7bcfced` (ship `3a77b83b…35e4`, sent to
`~/.jakh-releases/demo-reset-fix`). `install`: `/opt/jakh-demo-reset/demo_reset.py`
`b9612704…1d80`, golden copy `2026-10-25T204943Z` (identity recorded, from
`jakh-maintenance-r9-live`), `golden_matches_running_erp` true, timer active again. The reset
started by hand ran 21:47:19–21:49:46 UTC (run `2026-10-25T214719Z`) and completed, the first
nightly reset that ever did: golden `2026-10-25T204943Z`, 38 accounts, 0 created, 38 updated
(all put back and compared equal), `erp.match` true, no refusal; the 24 October failure is
still the last one. Outside checks afterwards (21:50 UTC, from the Mac): login 200 with the
demo-accounts line, Arabic `dir="rtl"`, MCP discovery 200 and `POST /jakh/mcp` 401,
`/jakh/demo-access` 401, `/jsonrpc` and the database manager 404, `/websocket` 101. The timer's
own run the same night (22:00 UTC, 02:00 UAE) completed too: `jakh-demo-reset.service`
`inactive`, `reset` receipt 22:02:26 UTC, the 24 October failure still the last, no refusal;
login 200 and `POST /jakh/mcp` 401 from outside at 22:03 UTC.

`7bcfced` fixes why the first nightly reset failed (next section): the account export now goes
to the ERP inside the apply script on the ERP shell's input, as every other script does, instead
of a file `docker cp` puts into the read-only container. No account file is written on the VM
any more, and any failure once the golden copy is back puts the day's data back (before, only
the reset's own errors did). How it works: `docs/DEMO-ACCESS.md`.

Checked locally (25 October): portable 485 tests green (no Docker command of the reset's own
around the apply, any account text arrives unchanged, the script goes on the input). Native, on
a new synthetic database with the eleven addons (`work/nr-reset`): the real `reset` stage, its
real export and apply scripts through the ERP shell on its input, a real `pg_dump`/`pg_restore`
golden copy; only Docker, stopping/starting the ERP and the filestore stood in. A demo lead
created after the golden copy and the owner's changed password came back, both signed in before
and after, the accounts compared equal, no account file left, no alert. Not tested here: a
read-only container (no Docker on the Mac); on the VM, the 24 October run already used the same
`docker exec -i` input path in the read-only r8 container before it failed at `docker cp`.

**Owner steps (25 October),** from `7bcfced`. `install` turns the paused timer back on; step 4
runs one reset at once so you can see it work (demo.jakh.net down for a minute or two). Paste
each output as text; stop at any line starting with `STOPPED`.

1. **Cloud Shell (`<user>@cloudshell`):** pack `7bcfced`:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 7bcfced && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-reset-fix-ship
   ```
   then send it to a new folder (not the line it prints; this one must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/demo-reset-fix && tar -C ~/.jakh-releases/demo-reset-fix -xzf - && ls ~/.jakh-releases/demo-reset-fix' < /home/jame17291/jakh-reset-fix-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tool and check it arrived (must print
   `7bcfced Demo reset: give the accounts …`), then install it (must show `"sha256":
   "b9612704…1d80"` and `"golden_matches_running_erp": true`, then `active`):
   ```bash
   D=~/.jakh-releases/demo-reset-fix/source/deploy/release/demo_reset.py; test -f "$D" && git -C ~/.jakh-releases/demo-reset-fix/source log --oneline -1
   sudo python3 $D install; systemctl is-active jakh-demo-reset.timer
   ```
4. **VM:** run one reset now as the timer would (it waits until the reset is done, a few minutes;
   then must print `inactive`, which for this one-off service means it succeeded; `failed`
   means it did not), then show its result:
   ```bash
   sudo systemctl start jakh-demo-reset.service; systemctl is-active jakh-demo-reset.service
   sudo python3 $D status | python3 -c 'import json,sys; s=json.load(sys.stdin); r=s["reset"] or {}; print(json.dumps({"reset": {k: r.get(k) for k in ("at", "golden", "users", "created", "updated")}, "last_failure_at": (s["reset-failed"] or {}).get("at"), "refused": s["reset-refused"], "erp_match": s["erp"]["match"]}, indent=1))'
   ```
   It must show a `reset` from now with golden `2026-10-25T204943Z` and `created` + `updated`
   equal to `users`, `last_failure_at` still `2026-10-24T22:03…`, `refused` null and
   `erp_match` true. If it failed, paste `sudo journalctl -u jakh-demo-reset.service --no-pager -n 20`
   too: the reset then put the day's data back, as on 24 October.

## Live (installed 25 October 2026, after r9): the nightly demo reset refuses a golden copy from another release

The owner ran the steps below on 25 October from `d1b5718` (ship `0bbab9d7…653d`, sent to
`~/.jakh-releases/demo-reset-check`). `install`: `/opt/jakh-demo-reset/demo_reset.py`
`d683985a…dcd66`; golden copy `2026-10-25T204943Z` identity "recorded by install (the golden
copy was taken from this container)": `jakh-maintenance-r9-live`, release
`jakh-maintenance-20261025-r9`, image `sha256:11a5b804…a31ea`;
`golden_matches_running_erp` true; timer active (then paused, below, and on again with
`7bcfced`'s install). `status`: `"match": true`, the same ERP on both sides.

**Found before the install: the nightly reset has never completed.** `systemctl is-active
jakh-demo-reset.service` read `failed`. The `reset-failed` receipt (24 October 22:03 UTC, run
`2026-10-24T220006Z`, the only scheduled run so far, with r8): `docker cp …/accounts.private.json
jakh-maintenance-r8-live:/tmp/jakh-reset-accounts.json` failed with "container rootfs is marked
read-only"; "the database as it was before the reset is back". The ERP containers run
`--read-only` (with a `/tmp` tmpfs) since r6, and `docker cp` refuses to write into such a
container; the portable tests simulate Docker, so they never met it. The golden copy had been
put back and the ERP started when it failed, so the safety copy was restored: the demo kept
24 October's data and accounts, with about three minutes of downtime. The owner paused the
timer on 25 October (21:3x UTC, `inactive`) until the reset hands the accounts to the ERP on
the shell's input instead of `docker cp` (`7bcfced`, previous section).

What follows is how it was prepared.

`deploy/release/demo_reset.py` on `main` after r9's tools (not in `0e4252c` or `535c8b7`;
r9's steps above are unchanged and use r9's own tools). `golden` now records the
ERP it copied (the app container's image ID and its release name), and the nightly reset
restores nothing when the running ERP is another image or the golden copy has no recorded
image: it records `reset-refused` ("retake the golden copy (demo_reset.py golden --confirm
demo)") and emails the backups' alert address instead of quietly removing a release's new
tables and screens. `status` shows the comparison. How it works: `docs/DEMO-ACCESS.md`, "The
golden copy must come from the running release".

Not on the VM yet: it arrives the next time the owner runs `demo_reset.py install` from a
checkout at or after this commit, normally in the next release's golden-copy step. Run there
after r9's step 6, `install` records r9's identity for the golden copy r9 took (taken from
`jakh-maintenance-r9-live` itself), so the first reset after it restores as usual; `status`
then shows `"match": true`. Running r9's or older tools' `install` later puts back the
tool without the check until the next newer `install`. (r9's step 6 ran on 25 October with
r9's own tools, so the VM has the reset without the check, golden copy `2026-10-25T204943Z`.)

Checked locally: portable tests with Docker simulated (match, another image, no recorded
image, `install` recording or refusing to record an older copy's identity, `status`). Nothing
ran on the VM. CI on `d1b5718` (which has it): all five jobs green.

**Owner steps to install it now (25 October, after r9),** from `d1b5718`. No downtime: only the
reset tool and its timer are replaced; the golden copy stays. Not between 22:00 UTC and the
end of that night's reset (02:00 UAE). Paste each output as text; stop at any line starting
with `STOPPED`.

1. **Cloud Shell (`<user>@cloudshell`):** pack `d1b5718`:
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q d1b5718 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-reset-check-ship
   ```
   then send it to a new folder (not the line it prints, which names r9's folder; this one must
   print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/demo-reset-check && tar -C ~/.jakh-releases/demo-reset-check -xzf - && ls ~/.jakh-releases/demo-reset-check' < /home/jame17291/jakh-reset-check-ship/ship.tar.gz
   ```
2. **Cloud Shell:** connect to the VM:
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project>
   ```
3. **VM (`<user>@<vm>`):** name the tool and check it arrived (must print
   `d1b5718 CURRENT-RELEASE: ERP r9 live …`), and that no reset is running (must print
   `inactive`, or `failed` after a failed night; `activating` means one is running, so wait):
   ```bash
   D=~/.jakh-releases/demo-reset-check/source/deploy/release/demo_reset.py; test -f "$D" && git -C ~/.jakh-releases/demo-reset-check/source log --oneline -1
   systemctl is-active jakh-demo-reset.service
   ```
4. **VM:** install it, then show the comparison the nightly reset makes first:
   ```bash
   sudo python3 $D install; systemctl is-active jakh-demo-reset.timer
   sudo python3 $D status | python3 -c 'import json,sys; print(json.dumps(json.load(sys.stdin)["erp"], indent=1))'
   ```
   `install` must show `"sha256": "d683985a…dcd66"`, `"golden_matches_running_erp": true` and
   `"identity": "recorded by install (the golden copy was taken from this container)"`, and the
   timer `active`; `status` `"match": true` with `jakh-maintenance-r9-live` and release
   `jakh-maintenance-20261025-r9` on both sides.

If `install` ends with `STOPPED: Installed, but the nightly reset will refuse`, paste it: the
new tool is installed and would refuse tonight's reset (and email) rather than restore a wrong
copy. The fix is `sudo python3 $D golden --confirm demo` and then `install` again from the same
tool (a minute or two of downtime).

## Previous hosted release: ERP r8 at demo.jakh.net (`jakh-maintenance-20261024-r8`), live 24–25 October 2026: AI connections (MCP)

The owner ran every VM stage on 24 October from the reviewed commit `47953e9` (a first attempt
skipped sending the release, so nothing ran but the reset timer pause). No stage stopped. The
exact times are in the private receipts under `~/.jakh-releases/maintenance-20261024-r8/`.

| Item | State |
|---|---|
| Facts | `jakh-maintenance-r7-live` running r7's image; the live gateway file is this checkout's (`826012a2…`); 9.4 GB free |
| Build (06:51 UTC) | candidate image `sha256:287af14d7443f62f7b41afda6de8da166c8783c8c93275a228ad75e5668d1e57`; overlay 1 changed + 20 new, ok; source manifest `7249f394…6413`, runtime manifest `e021047d…16e9`, launcher `c46a2324…bfb6` (facts `507bd559…1336`) |
| Backup (06:52 UTC) | ERP paused 25 s; database dump 10.5 MB (`376348c8…87fa`), filestore 28.1 MB |
| Rehearse (06:56 UTC) | passed, nothing blocking, no business table changed (`jakh_mcp_grant` added); `new_modules_installed`, PDF through the service, `restarts_cleanly`, websocket on the evented port all true; disposable stack removed |
| Cut-over | every check true except `intake_rejects_without_key`, false through the gateway as since r1; `jakh_mcp` 20.0.1.0.0 installed, other versions as guarded; 3 workers; `websocket_through_gateway` true |
| ERP container | `jakh-maintenance-r8-live` (`restart-check`: restarts cleanly); r7's `jakh-maintenance-r7-live` and `jakh-pdf-r7` kept stopped; PDF service `jakh-pdf-r8` |
| Golden copy (07:02 UTC) | retaken from r8: `2026-10-24T070200Z` (database 10.5 MB, files 27.5 MB), on the VM and in `gs://…/demo-golden/2026-10-24T070200Z/`; step C found 0 enquiries; 26 of 26 designations prepared. The 04:48 copy is kept as the previous one |
| Nightly reset | paused for the release, then `install` from r8: tool `/opt/jakh-demo-reset/demo_reset.py` (`09dc23e3…c813`), `jakh-demo-reset.timer` active (22:00 UTC, 02:00 UAE) |
| Outside checks (about 07:04 UTC, from the Mac through Cloudflare) | `/.well-known/oauth-protected-resource/jakh/mcp` and `/.well-known/oauth-authorization-server` 200 with `https://demo.jakh.net` addresses; `POST /jakh/mcp` without a token 401 with `WWW-Authenticate: Bearer resource_metadata=…`; the preflight 204; `/jakh/oauth/register` 201 (a check client; this created the registration secret) and 400 for an http redirect; `/jakh/oauth/token` without a client 401; `/jakh/subscription` without the key 401; `/jakh/oauth/authorize` signed out 303 to the sign-in page. Unchanged: login 200 (JAKH, the demo-accounts line, Arabic RTL), `/jsonrpc`, `/xmlrpc/2/common`, `/json/2/…`, `/doc`, database manager 404, `/jakh/demo-access` 401, `/websocket` 101 over HTTP/1.1; jakh.net, ops.jakh.net and my.jakh.net 200 |
| Not yet | a real AI app connected with a lead's demo account (the owner's test below) |

Rollback: `release.py --tenant demo rollback` restores the final backup and starts r7 again; it is
only for before new live writes, and the golden copy then has to be retaken from r7's tools.

The text below is how r8 was prepared.


Step 2 of the AI/Excel/Studio plan in `ROADMAP.md`; what it does, client set-up and JAKH
CRM's subscription report in `docs/MCP.md`. Owner decisions of 23–24 October: any
MCP-capable AI platform, read-only, on customer systems while the subscription is active,
on the demo for leads while their demo access is valid. Merged into `main` as `f28ac6a`
(pull request #2; CI on `74fc689` all five jobs green). Release commit `47953e9` (CI all five
jobs green, native regression included). JAKH CRM's half (`a687eeb`) ships
with the next `crm_release.py` update; the demo needs no report.

Parent: the live r7 (`jakh-maintenance-r7-live`, image `sha256:898397928bd4…aef63`, source
manifest `c28c1062…7072`, runtime manifest `211f0972…ef3e`, from r7's build receipt).
Installs the new addon `jakh_mcp` (`-i`, 20.0.1.0.0) and upgrades `jakh_branding` (the demo
reset keeps AI connections); 21 addon files (1 changed, 20 new) since r7's `368b98e`; no
version changes of existing addons, no upstream apps, gateway unchanged (the checkout's
`gateway/nginx.conf` is the live `826012a2…`); the live data stays as it is.

Checked locally (24 October 2026): a new synthetic database installed with r7's addons
(`368b98e`) and then `-i jakh_mcp -u jakh_branding` with r8's, as the cut-over does: exit 0,
no ERROR lines, `jakh_mcp` 20.0.1.0.0 installed, other versions as guarded, no business
table changed rows, one table added (`jakh_mcp_grant`). Portable 471 tests and the frontend
suites green; native 379 tests (11 addons) green on a new synthetic database.

**Why the golden copy must be retaken:** the nightly reset restores the demo's golden copy,
taken on 24 October before `jakh_mcp` existed. r8's guard requires `jakh_mcp`, so restoring
that copy would make every night's reset fail and put its safety copy back. The steps below
pause the nightly reset, release r8, retake the golden copy from r8 and start the reset again.

Owner steps (nothing runs until you run it; these run in Cloud Shell or on the VM, never in
the Claude app's terminal; paste each output as text). ERP downtime: about a minute at
`backup`, a few minutes at `cutover`, a minute or two at `golden`.

1. **Cloud Shell (`<user>@cloudshell`):** pack the reviewed commit (source only, nothing
   downloaded):
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 47953e9 && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r8-ship
   ```
   then send it to the VM (still in Cloud Shell; it must print `source`):
   ```bash
   gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'umask 077 && mkdir ~/.jakh-releases/maintenance-20261024-r8 && tar -C ~/.jakh-releases/maintenance-20261024-r8 -xzf - && ls ~/.jakh-releases/maintenance-20261024-r8' < /home/jame17291/jakh-r8-ship/ship.tar.gz
   ```
   It creates `~/.jakh-releases/maintenance-20261024-r8/` on the VM. (24 October: a first attempt
   skipped this send, so every VM command answered "No such file"; nothing changed but the
   paused timer.)
2. **VM (`<user>@<vm>`),** after
   `gcloud compute ssh <user>@<vm> --zone <zone> --project <project>`
   from Cloud Shell. Name the tools and check they arrived (must print `47953e9 Release r8…`;
   anything else: stop), then pause the nightly reset (must print `inactive`):
   ```bash
   R=~/.jakh-releases/maintenance-20261024-r8/source/deploy/release/release.py; D=~/.jakh-releases/maintenance-20261024-r8/source/deploy/release/demo_reset.py; test -f "$R" && test -f "$D" && git -C ~/.jakh-releases/maintenance-20261024-r8/source log --oneline -1
   sudo systemctl stop jakh-demo-reset.timer; systemctl is-active jakh-demo-reset.timer
   ```
3. **VM:** `facts` (read-only; `jakh-maintenance-r7-live` running, `source_head` the reviewed
   commit), then `build` (no downtime; `"overlay"` with `"changed": 1, "new": 20, "ok": true`):
   ```bash
   sudo python3 $R --tenant demo facts
   sudo nohup setsid python3 $R --tenant demo build > ~/r8-build.out 2>&1 &
   sleep 5; while pgrep -f "release.py --tenant demo build" > /dev/null; do sleep 20; done; tail -40 ~/r8-build.out
   ```
4. **VM:** `backup` (about a minute of downtime), then `rehearse` on a copy (every check true,
   including `new_modules_installed`; `business_counts_changed_after_review` empty):
   ```bash
   sudo python3 $R --tenant demo backup
   sudo nohup setsid python3 $R --tenant demo rehearse > ~/r8-rehearse.out 2>&1 &
   sleep 5; while pgrep -f "release.py --tenant demo rehearse" > /dev/null; do sleep 20; done; tail -60 ~/r8-rehearse.out
   ```
5. **VM:** `cutover` (a few minutes of downtime; every check true except
   `intake_rejects_without_key`, false through the gateway as since r1), then `restart-check`:
   ```bash
   sudo nohup setsid python3 $R --tenant demo cutover > ~/r8-cutover.out 2>&1 &
   sleep 5; while pgrep -f "release.py --tenant demo cutover" > /dev/null; do sleep 20; done; tail -60 ~/r8-cutover.out
   sudo python3 $R --tenant demo restart-check
   ```
6. **VM, the same day:** retake the golden copy from r8 and start the nightly reset again.
   `plan` must name `jakh-maintenance-r8-live`; `golden` stops the ERP for a minute or two
   (step C should find no enquiries; one the CRM does not hold stops it before anything is
   deleted); `install` puts r8's copy of the tool in place and must end with `active`:
   ```bash
   sudo python3 $D plan
   sudo python3 $D golden --confirm demo
   sudo python3 $D install; systemctl is-active jakh-demo-reset.timer
   ```

Then the agent checks from outside: the discovery addresses answer, `/jakh/mcp` asks for
sign-in, sign-in and the external-API block unchanged. The first real connection: in the
CRM, give demo access to a test address that has no demo.jakh.net account yet; in Claude,
Settings, Connectors, Add custom connector, `https://demo.jakh.net/jakh/mcp`; sign in with
that demo account, allow, and ask who you are in JAKH ERP.

Rollback, only before new live writes: `sudo python3 $R --tenant demo rollback` restores the
final backup and starts r7 and `jakh-pdf-r7` again. If step 6 already ran, retake the golden
copy from r7's tools (`~/.jakh-releases/maintenance-20261023-r7/source/deploy/release/demo_reset.py
golden --confirm demo`) and check the timer is active.

## Previous hosted release: ERP r7 at demo.jakh.net (`jakh-maintenance-20261023-r7`), live 24 October 2026

The owner ran every VM stage. `backup` ran on 23 October. `rehearse`, `cutover`, `restart-check`,
then the demo key and the nightly reset ran on 24 October, finishing by about 04:50 UTC. The
exact times are in the private receipts. No stage stopped.

| Item | State |
|---|---|
| Rehearse | On a copy of the live database: every check true; no business table changed rows; module versions as guarded (`jakh_branding` 20.0.1.11.0, `jakh_operations` 20.0.5.1.0, `jakh_designer` 20.0.1.0.0) |
| Cut-over | Fresh final backup first (`final-backup/`), then the upgrade. Every check true except `intake_rejects_without_key`, which is false through the gateway as since r1. Websocket on the evented port and through the gateway; 3 workers |
| ERP container | `jakh-maintenance-r7-live` (`restart-check`: restarts cleanly); r6's `jakh-maintenance-r6-live` kept stopped |
| ERP image | `sha256:898397928bd4…`, the `build` receipt's candidate; full ID in the private receipts under `~/.jakh-releases/maintenance-20261023-r7/` |
| PDF service | `jakh-pdf-r7` (PDF through the service: true) |
| Gateway | untouched: live `nginx.conf` still `ebe35bca…`, which the cut-over required |
| Demo accounts (04:47 UTC) | `tenant.py --tenant demo demo-access-key` from r7's checkout, with the key piped to JAKH CRM in the same line. Demo accounts on, outgoing email off, 26 designations and 2 portal personas prepared. The CRM's check answered `200 {"ok": true, "users": []}` |
| Accounts a lead could read | The receipt lists the real accounts whose contact has an email: Administrator (id 2) and the seven "DEMO ONLY [JD2]" designation users (ids 12–18). The owner should check that none of those addresses is private |
| Nightly reset (04:48 UTC) | `demo_reset.py golden --confirm demo`: step C deleted the 2 website enquiries still in the demo database (JAKH CRM held both; 0 not in the CRM). Golden copy `2026-10-24T044802Z` (database 10.5 MB, files 27.5 MB), kept on the VM and in the backup bucket under `demo-golden/2026-10-24T044802Z/`. `install`: `jakh-demo-reset.timer` active, daily at 22:00 UTC (02:00 UAE) |
| Outside checks (about 05:00 UTC, from the Mac) | `demo.jakh.net/web/login` 200 with the JAKH login and "Demo accounts are given after a qualification meeting." with Request a demo; `jakh.net/web/login` 302 to it; `jakh.net/en/`, `ops.jakh.net` and `my.jakh.net/portal/` 200 |

Rollback: `release.py --tenant demo rollback` restores the final backup and starts r6 again. It
is only for before new live writes. The demo key, step C and the golden copy are such writes, so
going back now means rerunning those steps afterwards.

The text below is how r7 was prepared.


Parent: the live r6 (`jakh-maintenance-r6-live`, image `sha256:90d92f9e…1b9f87`). Carries the
two sections below (demo accounts for leads with the nightly reset's account handling; Excel
export for every user), JAKH CRM's `/jakh/usage` endpoint (`c790372`) and a PDF render that
logs why it failed and tries a transient failure once more (`6cdf7af`). Upgrades `jakh_core`,
`jakh_branding`, `jakh_designer`, `jakh_migration` and `jakh_operations` (44 addon files changed
since r6's `8fed592`; no version changes, no new modules, no upstream apps); the live data stays
as it is. Release tooling: the ERP is checked at `demo.jakh.net` (jakh.net is website-only), the
gateway is not touched (`GATEWAY_CHANGES = False`: the cut-over requires the live file to be the
checkout's reviewed one), `jakh_designer`'s version is guarded too.

Checked locally (23 October 2026): a new synthetic database installed with r6's addons
(`8fed592`) and upgraded with r7's exactly as the cut-over does (`-u` the five addons): exit 0,
no ERROR lines, every JAKH module installed at the guarded versions, no business table changed
rows and no tables added, the demo-account models and their job present, the Excel export
default applied once. Portable 462 tests and the frontend suites green; CI on `368b98e` all
five jobs green (native regression included). The VM's own `rehearse` on a copy of the live
database passed on 24 October (above).

Owner steps (nothing runs until the owner runs it; ERP downtime: about a minute at `backup`,
a few minutes at `cutover`):

1. **Cloud Shell (`<user>@cloudshell`):** in the clean clone, check out the reviewed
   commit and pack it (source only, nothing downloaded):
   ```bash
   git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q 368b98e && python3 ~/jakherp-r6/deploy/release/fetch_upstream.py fetch --checkout ~/jakherp-r6 --work ~/jakh-r7-ship
   ```
   then run the `gcloud compute ssh … < ~/jakh-r7-ship/ship.tar.gz` line it prints. It
   creates `~/.jakh-releases/maintenance-20261023-r7/` on the VM.
2. **VM (`<user>@<vm>`):** each stage in turn, pasting each output;
   `R=~/.jakh-releases/maintenance-20261023-r7/source/deploy/release/release.py`, then
   `sudo python3 $R --tenant demo` with `facts`, `build`, `backup`, `rehearse`, `cutover`,
   `restart-check` (the long ones with `sudo nohup setsid … &` and a `pgrep` waiter).
3. **Then** demo accounts: from `~/.jakh-releases/maintenance-20261023-r7/source`, the key
   line in `docs/DEMO-ACCESS.md` (JAKH CRM chat gives it), then `demo_reset.py plan`,
   `golden --confirm demo` and `install`.

Rollback before new live writes: `release.py --tenant demo rollback` restores the final backup
and starts `jakh-pdf-r6` and r6 again.

## Live: the ERP's external API hidden at demo.jakh.net (24 October 2026, 05:01 UTC); website security headers (R10, then R11)

**Gateway, live.** At 05:01:06 UTC the owner ran `tenant.py --tenant demo route` from tools
`~/jakh-tools/370df5d/`, through `gcloud compute ssh --command`.
- All eight checks were true: login, Secure SameSite cookie, HSTS, database manager hidden,
  `external_api_hidden`, `web_client_rpc`, websocket, and jakh.net still answering.
- Live `nginx.conf` is now `826012a2…`. The earlier file is kept as
  `~/.jakh-tenants/demo/previous-nginx.conf`, which `route-rollback` puts back.
- Outside checks (about 05:10 UTC, through Cloudflare): anonymous POSTs to `/xmlrpc/2/common`,
  `/jsonrpc`, `/json/2/…`, `/web/session/authenticate`, `/doc` and `/web/version` all answer 404.
  `/web/webclient/version_info` answers 200, `/web/login` 200 and `/odoo` 303 to sign-in;
  `jakh.net/xmlrpc/2/common` answers 302 to demo.jakh.net.

**Website:** R10 went live at 05:05 UTC (below). It blocked Cloudflare Web Analytics until R11
went live at 05:19:40 UTC.

From the inspection of 24 October 2026. `demo.jakh.net` answered anonymous calls to the ERP's
external API (`/xmlrpc`, `/jsonrpc`) with full Python error traces, and they took password
attempts outside the sign-in page. The website sent no content security policy, framing
protection or permissions policy, and sent nosniff and the referrer policy twice (once from
the website, once from the gateway).

**Gateway** (`gateway_config.EXTERNAL_API_HIDDEN`, in every system address the gateway
generates, `demo.jakh.net` and later customer systems): `/xmlrpc/*`, `/jsonrpc`, `/json/*`
(JSON-2 included), `/doc`, `/doc-bearer/*`, `/web/session/authenticate` and `/web/version`
answer 404. The web client uses none of them. Its own calls (`/web/dataset/*`,
`/web/webclient/version_info`), `/jakh/*` (JAKH CRM's demo-access and usage calls included),
`/websocket`, sign-in, password reset and passkeys are not affected. jakh.net's own server is
unchanged: it already sends every ERP path to `demo.jakh.net`.

`tenant.py --tenant demo route` installs the change. On a system that is already routed it
replaces the entry generated before (`gateway_config.before_api_hidden`), keeps that file as the
previous one, runs `nginx -t`, reloads and checks. The checks add `external_api_hidden`
(anonymous POSTs with no password or key get 404) and `web_client_rpc` (the web client's own
call still reaches the ERP). Any failure puts the previous file back. The live `nginx.conf`
goes from `ebe35bca…67936ec` to
`826012a2244cbf09179bd7a21ed976a3e7fc95a98220655fe4c2ff7577b59cba`.

**Website** (`website/server/index.mjs`, prepared as website release R10, below):
- Pages, assets and the 404 send a content security policy for the site's own files only
  (`frame-ancestors 'none'`).
- The four printable HTML downloads get their own policy: inline styles, no script, no network.
- Every answer also sends `X-Frame-Options: DENY`, a `Permissions-Policy` (camera, microphone,
  location, payment, USB off) and `Cross-Origin-Opener-Policy: same-origin`.
- nosniff and the referrer policy are left to the gateway. `tests/test_gateway_config.py`
  checks that jakh.net's server sends them on every answer.
- `website/tests/security-headers.test.mjs` checks that every built page needs nothing the
  policy refuses. A page with an inline style, script or event handler, or a file from
  elsewhere, fails CI.
- The client build is unchanged: the main JS is R9's `index-CbCjLe-N.js`, byte for byte.

Checked locally:
- The portable Python tests (466, 34 skipped as before), the website tests (59), the gateway
  map tests (15, the Docker nginx syntax test skipped) and the frontend suites all pass.
- The built site was served with the new headers and used in a browser: English and Arabic
  pages, the menu, the product tour, a printable download and the contact form. Styles, fonts,
  images and scripts loaded with no policy violation. No enquiry was sent.

Not checked here: `nginx -t` on the new file (no nginx or Docker on the Mac). The `route` stage
runs it and puts the previous file back if it fails.

Owner steps (no downtime; nothing runs until the owner runs it):

1. **Order:** only after r7's `cutover` and `restart-check` have passed. r7's cut-over requires
   the live gateway to be its checkout's file (`ebe35bca…`), so this goes after it.
2. **Cloud Shell (`<user>@cloudshell`):** ship this commit's tools as in
   `deploy/CRM-RUNBOOK.md` step 1 (the `~/jakh-tools/<commit>` folder).
3. **VM (`<user>@<vm>`):** from `~/jakh-tools/<commit>/jakherp-r6`, run
   `sudo python3 deploy/release/tenant.py --tenant demo route` and paste the output.
4. **Undo:** `sudo python3 deploy/release/tenant.py --tenant demo route-rollback` puts back
   exactly the previous file. `demo.jakh.net` stays served, with the API reachable again.
5. **Later CRM routes:** after this, JAKH CRM's `crm_release.py route` must come from a
   checkout at or after this commit.

The website headers go live with website release R10 (section below), independently of the
gateway step.

## Live with r7 (24 October 2026): demo accounts for leads, ERP side (prepared 23 October)

JAKH CRM gives a lead a time-limited account on the demo ERP after the qualification meeting
(the owner's decision of 23 October; contract and details in `docs/DEMO-ACCESS.md`; CRM side
`31ef683`). In `jakh_branding`, no version change, so it ships with the next ERP release:
`POST /jakh/demo-access` (bearer key, SHA-256 only; grant, extend, revoke, status), the lead
signing in with their email though only its SHA-256 is stored (login `demo.xxxxxxxxxx`, first
name only, no contact email), the Construction Director role, access ending at expiry (sign-in,
every request including View as, a 15-minute job; name and hash removed 30 days later), View as
for prepared designations only, the sample-data notice on every page and a line on the sign-in
page (English and Arabic), and outgoing email off. `tenant.py --tenant demo demo-access-key`
sets the key and turns it on. Checked on branch `demo-access`: portable 450 tests, frontend
suites, and the native regression on a new synthetic database (CI run on `b653e17`, all five
jobs green). Also prepared: the nightly 02:00 UAE reset (`deploy/release/demo_reset.py`:
`golden --confirm demo` does step C, which the owner approved on 23 October, deleting the
demo database's enquiries only when JAKH CRM's import holds every one, then takes the golden
copy; `install` adds the 22:00 UTC timer; each night every account is exported, the golden
copy restored, the accounts applied and compared, and any failure puts the safety copy back
and emails the alert address; the account handling is tested natively and the tool with Docker simulated,
CI on `70015a5` all five jobs green; not run against a copy of the demo database yet). Owner steps in
`docs/DEMO-ACCESS.md`, after the ERP release
with demo accounts and the `demo-access-key` stage. Live since 24 October: see r7 above
(key set, golden copy taken, nightly timer active; the first nightly reset runs at 22:00 UTC).

## Live with r7 (24 October 2026): Excel export for every user (prepared 23 October)

Step 1 of the AI/Excel/Studio plan in `ROADMAP.md`. Upgrades `jakh_core`, `jakh_branding`,
`jakh_designer` and `jakh_migration` (no version changes, no new modules). Settings →
"Excel export for every user" is switched on once per database at upgrade (marker
`jakh_core.export_for_everyone_applied`), so every internal user gets native list export
within their existing record and field access; turning it off is kept through later
upgrades. Export is declared a light permission (as native multi-currency is), so light
users stay light. `/web/export/xlsx` and `/web/export/csv` now refuse users without the export
permission on the server (the native routes only hid the button), and list, CSV, pivot,
Designer report and implementation-workbook exports each append a Business Audit event
(`export.xlsx` / `export.csv`: user, model, record count, columns; no values). Designer
reports gain "Export Excel". Checked locally only (portable, frontend and native tests);
needs the usual backup-then-upgrade release.

## Live: jakh.net serves the website only (23 October 2026, 17:29 UTC)

The owner asked that jakh.net be the website only and that its Sign in go to the demo ERP's
sign-in page at `demo.jakh.net`. jakh.net's server now sends every path the website does not
serve to the same path and query at `https://demo.jakh.net` (302): the website's Sign in link
`/web/login?login_version=20261016-csrf2`, `/odoo`, `/websocket` and the rest. The website
pages, `/api/enquiries`, `/robots.txt` and `/sitemap.xml` stay; `/web/database/*` and the
public `/jakh-intake/*` still answer 404; the internal enquiry listener (JAKH CRM) and the
other addresses are untouched. Nothing else in the file changed (`gateway_config.WEBSITE_ONLY`
in place of `R6_ERP_PATHS`).

| Item | State |
|---|---|
| Shipped | GitHub `2f9d10a`, to `~/jakh-tools/2f9d10acc4380dc8fcc2cadc7dbe48aef57c3016/jakherp-r6` on the VM |
| Install (17:29 UTC) | `sudo python3 deploy/release/tenant.py --tenant demo website-only`, run by the owner: live gateway `nginx.conf` `72cfff7e…` → `ebe35bca907a4eefffcd617e36e2f207a3ba4862a760a4c613934f25d67936ec` (equal to the committed file); all 11 checks true (redirects with HSTS, website `/en/`, `/ar/`, `/robots.txt`, database manager and intake hidden, sign-in at `demo.jakh.net`, jakh.net still answering, website enquiries still answered by JAKH CRM); receipt private under `~/.jakh-tenants/demo/` |
| Outside checks (about 17:35 UTC, from the Mac through Cloudflare) | `jakh.net/web/login?login_version=20261016-csrf2` 302 to the same path at `demo.jakh.net`, HSTS present; `/odoo` 302 to `demo.jakh.net/odoo`; `/en/` and `/ar/` 200; `/` 308 to `/en/` (the website); database manager and public intake 404; `demo.jakh.net/web/login` 200 with the JAKH login; `ops.jakh.net` 200 |
| Undo | `sudo python3 deploy/release/tenant.py --tenant demo website-only-rollback` (the exact swap back) |
| Uptime check | The owner confirmed that `jakh-erp-login` now checks `demo.jakh.net/web/login` (same expected text and alert policy) |
| Not yet adapted | `release.py` (jakh.net's ERP releases) still checks the ERP through the gateway as jakh.net; the next jakh.net ERP release must check `demo.jakh.net`. `tenant.py`, `crm_release.py` and `website_release.py` accept the redirect as jakh.net still answering. CRM updates must now come from a checkout at or after `2f9d10a` |

## Live: JAKH CRM at `ops.jakh.net` in place of the ops ERP (23 October 2026)

The owner decided not to use a JAKH ERP system for JAKH's own business: `ops.jakh.net`
shows JAKH CRM 3 (`crm/`), fed by the website's forms. Run by the owner on the VM from
`deploy/CRM-RUNBOOK.md` steps 1–4, receipts private in `/var/lib/jakh-crm/` and
`~/.jakh-tenants/ops/`.

| Item | State |
|---|---|
| Shipped | GitHub `c7e52df` (plan, install, owner, route); `0d36dd1` (import, backup-install: `c7e52df`'s import stopped on a path bug before reading anything) |
| CRM (16:27 UTC) | `jakh-crm-live`, image `sha256:829491842aa8…` (`jakh-crm:8b187be57077`), `jakh-crm-net` `<private-ip>`, volume `jakh-crm-data`, schema 10, integrity ok; its PDF renderer `jakh-pdf-crm` runs jakh.net's reviewed renderer image `sha256:90d92f9e…`; intake key hash copied (prefix `a3784dc6`); Brevo with the website's key and sender (not printed) |
| Owner (16:28 UTC) | one account, signing in with the website's private enquiry address; display name set to the owner's name afterwards |
| ops ERP retired (16:31 UTC) | `tenant.py --tenant ops retire-export`: final backup `gs://<bucket>/ops/daily/2026-10-23T163059Z/` restored as a test (4 users, 1 company, 170 attachments, 595 filestore entries, 141 modules), app and PDF stopped, daily backups off, database container kept. The owner decides by about 6 November whether to remove it (the bucket keeps the backup until about 27 November) |
| Route (16:32 UTC) | live gateway `nginx.conf` `72cfff7e37f919c0a5602ec9affa4483695a07b675365f1860d7eda5c2882d9c` (the reviewed file without ops plus `gateway/crm.nginx.conf`; reproduced from the checkout); all 14 checks true, including the portal at my.jakh.net, the website's enquiry listener answered by the CRM, jakh.net and demo.jakh.net |
| Import (16:40 UTC) | ops ERP: 2 exported, 2 created; demo ERP: 2 exported (the kept copies), already here, 0 left out; none missing |
| Backups (16:41 UTC) | `jakh-crm-backup.timer` (daily 03:10 UTC) and `jakh-crm-restore-test.timer` (Sundays 04:20 UTC); first backup `gs://…/crm/daily/2026-10-23T164044Z/` restored as a test (integrity ok, no foreign-key problems, JSON restore with the same records) |
| Outside checks (about 16:45 UTC, through Cloudflare) | `ops.jakh.net` 200 "JAKH CRM", HSTS, CSP, `X-Frame-Options: DENY`, public `/jakh-intake/enquiry` 404, `/portal/` 404; jakh.net 200; demo.jakh.net login 200. `my.jakh.net` has no DNS record yet (Cloudflare step 3b) |
| Cloudflare `my.jakh.net` (16:49 UTC) | route 4 on the tunnel `jakh-erp`: `my.jakh.net` → `http://localhost:8810` (the same service and defaults as the other three routes), added by the agent in the owner's signed-in dashboard at the owner's request. From outside: the portal's sign-in page loads with its security headers, the bare address forwards to `/portal/`, the staff API is refused there |
| Test customer (17:00 UTC) | "Jameel Test Customer" (marked as not a real customer) with the owner's own test address as contact; portal invitation accepted by Brevo (the CRM shows "Portal invited, not signed in yet"). The owner confirmed after R9 went live (23 October) that the email arrived and the sign-in at `my.jakh.net` worked |
| Update (18:27 UTC) | `crm_release.py update` from GitHub `31ef683` (tools `~/jakh-tools/31ef683…`), run by the owner: backup `gs://<bucket>/crm/daily/2026-10-23T182715Z/` first, then image `sha256:25f1537e749f…` (`jakh-crm:e6ca82ed6a9f`) in place of `sha256:829491842aa8…` on the same volume; the stage's health and gateway checks passed (it puts the previous CRM back otherwise); previous container kept stopped as `jakh-crm-previous`; PDF renderer unchanged (`sha256:90d92f9e…`). Adds the contact-role fix (`8ef1bb2`) and the CRM side of demo accounts (schema 11, off until the demo key is set). `update-rollback` is only for an unchanged schema, so going back from this one means restoring the backup above |
| Outside checks (about 18:35 UTC) | `ops.jakh.net` 200 serving the new app (`app.js?v=CQAn3bmjhU`, with the demo-account card), `/api/session` "Please sign in."; `my.jakh.net/portal/` 200 |
| Owner's checks (step 5) | signed in at `ops.jakh.net` (16:57 UTC); a labelled test from the website's contact form (R9) appeared under Enquiries, received 18:49:55 UTC, and the owner found it there; marked Spam at the owner's request (18:55 UTC) |
| Demo key (24 Oct, 04:47 UTC) | runbook 4f, run by the owner from r7's checkout after ERP r7 went live at demo.jakh.net: the CRM printed `demo_access_key set` and its check from inside `jakh-crm-live` answered `200 {"ok": true, "users": []}` (details in the r7 section above). "Give demo access" on a deal is now connected; no lead has been given an account yet |
| Outside checks (24 Oct, about 05:00 UTC, from the Mac) | `POST demo.jakh.net/jakh/demo-access` without a key and with a wrong key: both `401 {"ok": false}` (before r7: 400; with demo accounts off: 404); `demo.jakh.net/web/login` 200 with "Demo accounts are given after a qualification meeting." |
| Not yet | step 5: the test's notification email and the phone home screen (not yet confirmed); a first "Give demo access" from the CRM (the owner's choice of deal and address). `retire-remove` (and `retire-undo`) run from a checkout that still has `deploy/tenants/ops.json` (for example `~/jakh-tools/0d36dd1…/jakherp-r6`) |
| Committed after the route | `gateway/nginx.conf` = the live file `72cfff7e…`; `deploy/tenants/ops.json` removed; `ops` reserved (no customer system can take `ops.jakh.net`); demo.json says the enquiries go to JAKH CRM; the r6 base pin leaves out the generated and CRM regions (still `66abeb24…`). `tenant.py route` for another system works again |

Since then (same day, also local only): quotations with English/Arabic order forms
(`6275d31`); phase 1 `1970f2a` (standard terms, a draft JAKH Subscription Agreement for
legal review, proforma/invoice/UAE tax invoice once a TRN is set, credit notes, payments,
receipts, statements, email through Brevo with PDFs from the CRM's own sandboxed renderer);
phase 2 `ae386a6` (customer portal at `my.jakh.net`: emailed sign-in links, online
acceptance with an audit record, invoices, receipts, support tickets, subscription
requests); phase 3 `cbb68ed` (activation, renewals, pro rata user changes, user counts,
onboarding/offboarding checklists with each customer's commands and tenant record).
Then (same day, local only, CRM schema 10): `9d2e2c1` daily round (subscription invoices,
payment reminders, notice before suspension), implementation scope annex, VAT report;
`cbd6bd8` two-step sign-in, ticket attachments, weekly restore test of the newest bucket
copy (`crm_release.py restore-test` + timer), uptime-check steps; `909f100` replies by email
(Brevo inbound), demo calendar invitations, business reports, and gateway body limits
raised only for attachment uploads and inbound mail; `f10829c` team roles and invitations,
deal owners and ticket assignees, customer-managed portal teams, announcements, Stripe card
payments (off until keys, `crm_release.py stripe`); `c790372` CSV import, personal data
requests and spam retention, automatic user counts. `c790372` also adds the ERP endpoint
`/jakh/usage` (jakh_branding) and `tenant.py usage-key`: an ERP change that reaches jakh.net,
`ops` and customer systems only with the next ERP release; its native test runs in CI.
Owner decisions still open: the courts' emirate in the agreement (placeholder), the
agreement's legal review and publication, TRN (VAT off until entered), bank details and the
public email for documents; the Cloudflare hostname `my.jakh.net` is added at deployment.
Optional owner set-up after deployment (runbook 4b–4e): uptime checks, the reply subdomain's
MX records and Brevo inbound webhook, Stripe keys (test mode first), team invitations.

Prepared on main after the 31ef683 update (24 October, not live; CRM schema 12): the
subscription report for AI connections (MCP). With the same per-system key as the user counts,
the CRM tells each connected customer system (`POST /jakh/subscription`) whether its AI
connections may work: `active` only while the subscription is Active, `valid_until` the last day
the agreement still owes the service without a newer payment (the earliest unpaid invoice's due
date plus the overdue days before suspension plus 10 days' notice; with none unpaid, the next
period as if due its payment terms after it starts; at most the term end once notice is given,
and 399 days ahead). It is sent within ten minutes of a change (activation, renewal, pause, end,
an invoice issued or paid) and in the daily round, which lists failures and an active
subscription whose system has closed. A system without the ERP side answers 404, shown as "not
in their system yet". The ERP side is `jakh_mcp` (`docs/MCP.md`; merged as `f28ac6a`, not
released). No customer system is connected yet, so nothing is sent until one is. It ships with
the next `crm_release.py update`; schema 12 means going back is restoring that update's backup,
not `update-rollback`.

## Demo split done: JAKH's own system `ops` (23 October 2026)

`deploy/DEMO-SPLIT-RUNBOOK.md`, run by the owner on the jakh.net VM with tools from
GitHub `6b42ba5` (`discard` to `serve`) and `1fdaea3` (`route` onwards); receipts
private under `~/.jakh-tenants/ops/`. The r6 ERP, its database and the website are
unchanged; only the gateway file changed (below).

| Item | State |
|---|---|
| System | `ops` = `deploy/tenants/ops.json`: JAKH Enterprises, AE / AED, UAE chart `ae`, English and Arabic; owner signs in with the website's private enquiry address (read on the VM, never in Git) |
| Containers | `jakh-ops-db` (PostgreSQL, pinned image as jakh.net), `jakh-ops-live` (r6 image `sha256:90d92f9e…`, 3 workers, this checkout's launcher), `jakh-pdf-ops` |
| Set-up | first `init` (from `1f571a8`) stopped on its own final module check (it read only JAKH modules); `discard` and a clean `plan` → `serve` followed (10:27–10:28 UTC): 18 required modules + `l10n_ae`, owner uid 2, login and restart checks true |
| Gateway `nginx.conf` | `e3ef705b65e1f777164f9f810d218a33d0214e29f811a876645d19710d393870` = committed file: r6's `66abeb24…` plus the generated `ops` block and enquiry-listener copy (previous saved as `~/.jakh-tenants/ops/previous-nginx.conf`) |
| `route` (10:41:52 UTC) | `ops.jakh.net` through the gateway: login, Secure SameSite cookies, HSTS, database manager hidden, websocket, enquiry listener answered by `ops`, jakh.net still answers: all true. A first attempt stopped on a wrong check (gateway address on the ERP network) and put the previous file back |
| Enquiries | key check copied (hash only); 2 exported from the demo database, 2 created in `ops`, `missing` 0; the demo database keeps its copy; new website enquiries go to `ops` |
| Backups | `jakh-backup@ops` daily (~02:56 UTC) and monthly restore test to `gs://<bucket>/ops/`; first backup `2026-10-23T104333Z` restored as a test (4 users, 1 company, 141 modules, 159 attachments); jakh.net's backups still listed |
| Cloudflare | route 2 on the dashboard-managed tunnel `jakh-erp` (`dff91275-…`): `ops.jakh.net` → `http://localhost:8810` (the same service as jakh.net's route 1, defaults), DNS CNAME created by Cloudflare; added by the agent in the owner's signed-in dashboard at the owner's request |
| Outside checks (10:53 UTC, through Cloudflare) | `ops.jakh.net`: login 200 (EN/AR RTL, no sign-up link), HSTS `max-age=31536000`, session cookie `HttpOnly; Path=/; Secure; SameSite=Lax`, `/web/database/manager` and `/selector` 404, public `/jakh-intake/enquiry` 404, `/websocket` 101. jakh.net unchanged: the same results |
| Mail (11:11 UTC) | `tenant.py --tenant ops mail` (GitHub `b847bad`): Brevo server "Brevo (jakh.net)" with the website's own key, read on the VM (never printed or stored elsewhere), sender `notifications@jakh.net`, key accepted, test email to the owner `sent`, no other active mail server |
| Owner (about 11:30 UTC) | signed in at `https://ops.jakh.net` and changed the initial password (it had been shown in the owner's chat); `/enquiries` lists the 2 moved enquiries |
| Not yet done | one real enquiry through the website's contact form to see it arrive in `ops` end to end (route already showed the listener answered by `ops`); `demo.jakh.net` for the demo and resetting the demo database are later steps |

Rollback: `tenant.py --tenant ops route-rollback` (enquiries go to the demo database
again). Nothing here removed data.

### `demo.jakh.net` for the demo ERP (23 October 2026, additive)

`deploy/tenants/demo.json` lists the alias `demo.jakh.net` (GitHub `499bbe3`). The owner ran
`tenant.py --tenant demo route` on the VM and reported it passed (receipt private under
`~/.jakh-tenants/demo/`); it installs only the reviewed file, so the gateway `nginx.conf` is
now `b391ed1885c1c021bd9abb06a5aa112c036ea0266cb8f6dea3bf14e24e0f2a7d` (r6's base
`66abeb24…` unchanged, plus the generated `demo.jakh.net` and `ops` entries). The agent then
added Cloudflare route 3 on the `jakh-erp` tunnel, `demo.jakh.net` → `http://localhost:8810`
(DNS CNAME created by Cloudflare). Outside checks at 11:50 UTC, through Cloudflare, for
`demo.jakh.net`, `ops.jakh.net` and jakh.net alike: login 200 (EN/AR RTL, no sign-up link),
HSTS, `HttpOnly; Secure; SameSite=Lax` session cookie, database manager and selector 404,
public intake 404, websocket 101. jakh.net still serves the website and the same demo ERP.
The owner then signed in at `demo.jakh.net` and sees the demo companies.
Undo: `tenant.py --tenant demo route-rollback` and Cloudflare route 3. Later, with the
website: jakh.net's own sign-in link and ERP pages move to `demo.jakh.net`. Not to
`ops.jakh.net`: once JAKH CRM is deployed it serves that address and has no `/web/login`
(the owner signs in to it at `https://ops.jakh.net/`).

## Previous hosted release: 22 October 2026 (`jakh-maintenance-20261023-r6`)

Faster dashboards, several Odoo processes instead of one, and gateway hardening.
Parent: r5. Upgrades `jakh_core` and `jakh_operations` (6 changed files, no
version changes, no new modules); the live data stays as it is (no demo reload).
Cut over at 23:38:22 UTC on 22 October (03:38 on 23 October in the UAE) from GitHub
`116efa5` (addons from `8fed592`). Receipts are private on the VM under
`~/.jakh-releases/maintenance-20261023-r6/` (earlier attempts set aside in
`superseded-add6e10/` and `superseded-61821b5/`).

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r6-live`, 3 HTTP workers + 1 cron worker + evented port 8072 (r5 and older kept stopped) |
| ERP image | `sha256:90d92f9e8ce28d31668d080cfb0f38b3bf84332a0492d51e85c3a4755f1b9f87` |
| Source/runtime manifests | `d3abb6cb3e4895e85a71d70df375e96310aa2366738fca2f2b0858a42431e569` / `e93aba9e9e4fbcbc7f740d298016deeed9fe783b0cb3ba625a8ef90c86e1b6c2` |
| Launcher | `abe5610602a094b1eb84bbea4e5a64f756b36d6b1e69351445bd609607d5d1ae` (facts `f2b5b691…dba0`) |
| PDF service | `jakh-pdf-r6` on `jakh-pdf-net` under the `jakh-pdf` AppArmor profile (`jakh-pdf-r5` kept stopped) |
| Gateway `nginx.conf` | `66abeb248c9a012678dcd44558aa79d5bce4dda30732dd5a60fededb47508c53` (previous `3e3d31fa…` saved as `previous-nginx.conf`) |
| Database, data volume, website, route map | unchanged by r6 (website R8 went live separately at 23:43 UTC) |

Checks: rehearsal (23:34 UTC) all true incl. `websocket_evented_port`,
`restarts_cleanly` and the PDF service; no business-count change. Cut-over: login
EN/AR, enquiries, invite-only sign-up, Brevo, module versions, a governed PDF
through the service, `websocket_evented_port`, `websocket_through_gateway`,
`restarts_cleanly` all true; `intake_rejects_without_key` false through the gateway
as since r1. Verified from outside afterwards: login 200 (EN/AR), `/enquiries` and
the portal 303, `/web/database/manager` and `/selector` 404, session cookie
`HttpOnly; Path=/; Secure; SameSite=Lax`, HSTS `max-age=31536000` on the ERP and
the website, `/websocket` through Cloudflare 101 (12 of 12 between 23:45:33 and
23:47:25 UTC; one 500 at 23:45:06 fell in a planned restart before the evented
process was up). Then, with the owner: owner added back to company 2
(`owner now|1|{1,2}`), `restart-check` true, and two real restarts of
`jakh-maintenance-r6-live` came back (`Up`, gateway 200). The owner then signed in, switched to
"JAKH Demo Contracting LLC" and printed a governed PDF: all working.

- **Dashboards** (`8fed592`): switching month/quarter/year reloads only the
  role centre; the project portfolio is calculated for all its projects together.
- **Workers:** the ERP runs 3 HTTP worker processes and 1 cron worker
  (`WORKERS = 3`), with Odoo's evented port 8072 for `/websocket`, 600 s CPU /
  1200 s real time per request and Odoo's default memory caps. The launcher
  starts it through the runtime's verified `vendor/jakh-erp` script: Odoo re-runs
  that file for its evented process, which crash-loops if started with
  `-m jakh_erp` (found in a local multi-process run, 23 October 2026).
- **Gateway** (`gateway/nginx.conf`, SHA-256 `66abeb24…7508c53`, replacing
  r1's `3e3d31fa…54b59cb`): `Secure; SameSite=Lax` on cookies, HSTS
  `max-age=31536000` (no subdomains, no preload), `/web/database/*` returns 404,
  and `/websocket` goes to port 8072 with 8069 as backup, so the gateway works
  with r5 and r6 alike.
- **Tooling:** a `gateway` stage (no downtime; nginx -t, reload, checks, and
  the previous file put back on any failure; `gateway-rollback`); the cut-over
  requires it, stops r5's PDF service (`jakh-pdf-r5`) after the old ERP and
  checks websockets on the evented port and through the gateway; rollback starts
  `jakh-pdf-r5` again; a passed rehearsal removes its disposable stack and
  earlier releases' empty rehearsal networks on the fixed subnets are removed;
  `fetch_upstream.py fetch` ships source-only releases.

Stage order used: `fetch` (Cloud Shell) → `facts` → `build` → `backup` →
`rehearse` → `gateway` → `cutover`; then the owner membership and `restart-check`.

Rollback before new live writes: `release.py rollback` restores the final backup,
removes `jakh-pdf-r6`, starts `jakh-pdf-r5` and r5. The gateway can stay: its
8069 backup serves r5's websockets; `gateway-rollback` restores r1's file. The
owner is now in companies 1 and 2, which r5's launcher refuses: after a rollback
remove that one row first (as in the incident) or r5 will not start.

**Incident, 22 October 2026 22:49–23:11 UTC (about 22 minutes, ERP only).** r6's
`backup` stopped r5 and r5 then refused to start: its guard requires the owner
(`admin`, uid 2) to belong to exactly the retained company, but r5's `demo` stage
had added the owner to "JAKH Demo Contracting LLC" (company 2). From 21:54 UTC any
restart (VM reboot, crash) would have done the same. Restored with the owner's
approval by removing that one membership row (`res_company_users_rel` 2↔2); the
owner's working company stayed 1 and no business data changed. Fixes in r6: the
launcher accepts an owner who keeps the retained company and also belongs to other
companies of the same database; every stage that stops a live ERP first runs its
own launcher in `check` mode in a throwaway copy and refuses to stop it if that
fails; the demo stage re-checks after seeding; the rehearsal and cut-over record
`restarts_cleanly`. **After r6 is live, add the owner back to company 2**, run
`release.py restart-check` (read-only) and only then restart; if the check
refuses, remove the row again (no outage). The incident's backup has no receipt
(moved aside); r6 takes a fresh one.

**First r6 rehearsal (23:25 UTC):** everything passed except `websocket_evented_port`.
Checked by hand in the kept rehearsal container: 8072 answers 101 and 8069 500 as
intended, but Odoo's evented process started 27 s after the HTTP workers, after the
check had run. The evented-port and through-gateway checks now wait up to 90 s.

## Previous website release: R11 (`jakh-website-20261024-r11`), live 24 October 2026, 05:19 UTC to 30 October, 15:59 UTC

The owner ran `ship` in Cloud Shell from `528229d`:
- The build equalled the list: 127 files; `ship.tar.gz` `e912df9be90148912c2490c9ccb4803bc85232bcae8e5b44d9185b8f22428acf`.
- On the VM, through `gcloud compute ssh --command`, `facts`, `build` and `cutover` ran with no
  failures.
- **`build`:** image `sha256:330d09b2690e7694a25721cb5836728b08ac8b39cdfea3fd7f10cff049baf39b`,
  FROM R10's `sha256:936bbdcf…7b2d`. The test run passed on 58 pages and the main JS/CSS; 0 routes
  added.
- **`cutover`:** at 05:19:40 UTC, no failures, headers once each through the gateway.
- **Website container:** `jakh-public-website-1`, from `~/.jakh-releases/website-20261024-r11/web/`.
  R10's `website-20261024-r10/web/` is the rollback.

Verified from outside (05:20–05:25 UTC):
- Through Cloudflare, `/en/`, `/ar/` and a download send R11's policies.
- In a fresh browser tab on `jakh.net/ar/` and an Arabic download, Cloudflare's beacon loads and
  runs (`window.__cfBeacon` set) and the console is empty. Styles, fonts, images and the page
  script work.
- Visitor statistics were not recorded from 05:05 to about 05:20 UTC on 24 October (R10).

How R11 was prepared:


R10's content security policy blocked Cloudflare Web Analytics, so the visitor statistics
stopped when R10 went live at 05:05 UTC.
- **What happened:** Cloudflare adds its analytics script to every HTML answer on its way to a
  browser. The script comes from `static.cloudflareinsights.com`; this page version reports to
  `/cdn-cgi/rum` on jakh.net, otherwise to `cloudflareinsights.com`.
- **Why the checks missed it:** the script is not in the build or the origin's answers, and
  Cloudflare adds it only for browsers, not for `curl`. A browser on the live site showed it.
  Chrome reported "Loading the script 'https://static.cloudflareinsights.com/beacon.min.js/…'
  violates … script-src 'self'".
- **The fix:** R11 adds exactly those two origins: the script to `script-src` and the report
  address to `connect-src`, on pages and printable downloads. Downloads still run no script of
  their own.
- **Unchanged:** the build is R10's (and R9's) byte for byte: `website-r11.json` has the same
  127 files, 58 pages and route map `cef2ed23…`. Only `website/server/index.mjs` and the expected
  policies differ.

Checked locally:
- In a browser, against the R11 server, Cloudflare's beacon script added as Cloudflare adds it
  (with a test token): it loaded and ran on a page and on a download, and its report to
  `/cdn-cgi/rum` was allowed. An inline script was still refused on the download.
- Python 470 (34 skipped), website 60 and gateway 15 (1 Docker test skipped) pass.

Owner steps: the same as R10's below, with `r11` in place of `r10`:
- Ship from the commit that added `deploy/release/website-r11.json`, with `--work ~/jakh-website-r11`.
- On the VM, `R=~/.jakh-releases/website-20261024-r11/source/deploy/release/website_release.py`.
- `rollback` puts back R10's container (`website-20261024-r10/web/`).

## Previous website release: R10 (`jakh-website-20261024-r10`), live 24 October 2026, 05:05–05:19 UTC

The owner ran `ship` in Cloud Shell from `ff2c25c`:
- The build equalled the list: 127 files; `ship.tar.gz` `80df7fdb0486f7ff2bbed1e458090731df0b26020703d7ec625965ca0eb13794`.
- On the VM, through `gcloud compute ssh --command`, `facts`, `build` and `cutover` ran with no
  failures.
- **`build`:** image `sha256:936bbdcf56de57d638a929d8203f68fbf661d3ab0f2c62f49a21a5a86fdc7b2d`,
  FROM R9's `sha256:cfa0cd87…3eb8c`. The no-network test run passed on 58 pages and R9's main
  JS/CSS, with the headers; 0 routes added.
- **`cutover`:** at 05:05:00 UTC, no failures, headers once each through the gateway.
- **Website container:** `jakh-public-website-1`, from `~/.jakh-releases/website-20261024-r10/web/`.
  R9's `website-20261023-r9/web/` is the rollback.
- Outside checks (about 05:10 UTC, through Cloudflare):
  - `/en/`, `/ar/contact/`, a download and a missing page each carry their policy,
    `X-Frame-Options`, `Permissions-Policy` and `Cross-Origin-Opener-Policy`, and HSTS, nosniff
    and the referrer policy once each.
  - The Arabic home page renders in a browser: styles, fonts, images and its script.
  - It also showed the Cloudflare Web Analytics problem that R11 fixes.

How R10 was prepared:


R10 is the website's security headers (see "the ERP's external API hidden; website security
headers" above). Only `website/server/index.mjs` changes. The build is R9's, byte for byte:
- Build list `deploy/release/website-r10.json`: the same 127 files, 58 pages and 118 redirects as
  `website-r9.json`.
- Route map `cef2ed23…`, equal to the live one, so no routes are added and none removed.
- Main JS/CSS still `index-CbCjLe-N.js` and `index-i5DtSepX.css`, so nothing new needs retaining.

`website_release.py` is R10 and checks the headers twice:
- **`build`:** the test run of the new image, on no network, gets `/en/`, `/ar/contact/`, a
  printable download and a missing page. Each must carry its content security policy,
  `X-Frame-Options: DENY`, the permissions policy and `Cross-Origin-Opener-Policy`.
- **`cutover`:** the same answers through the gateway, plus HSTS, nosniff and the referrer
  policy exactly once each. A repeat fails the cut-over; then run `rollback`.

`tests/test_website_release.py` checks that the expected values are the ones `index.mjs` sends.

Checked locally:
- The build and `manifest` produced the list above. The test-run checks passed against the
  built site served by the new server: 58 pages, R9's and R8's main assets, aliases, text and
  headers.
- Python 470 (34 skipped as before), website 59 and gateway 15 (1 Docker test skipped) pass.

Not yet done: `ship` in Cloud Shell (the Docker build there must equal the list) and the VM
stages.

Owner steps (website down for a few seconds at `cutover`; the ERP, CRM and `nginx.conf` are not
touched). Do not run them while an r7 stage is running.

1. **Cloud Shell (`<user>@cloudshell`):** check out the commit that added
   `deploy/release/website-r10.json`, then run
   `python3 ~/jakherp-r6/deploy/release/website_release.py ship --checkout ~/jakherp-r6 --work ~/jakh-website-r10`
   and the `gcloud compute ssh … < ~/jakh-website-r10/ship.tar.gz` line it prints. That line
   creates `~/.jakh-releases/website-20261024-r10/` on the VM.
2. **VM (`<user>@<vm>`):**
   `R=~/.jakh-releases/website-20261024-r10/source/deploy/release/website_release.py; sudo python3 $R facts && sudo python3 $R build && sudo python3 $R cutover`
3. **Rollback:** `sudo python3 $R rollback` puts back R9's container (`website-20261023-r9/web/`)
   and the previous route map.

Cloudflare keeps pages for up to five minutes (`s-maxage=300`). The new headers show from outside
within that time, or at once after purging `/en/` and `/ar/`.

## Previous website release: R9 (`jakh-website-20261023-r9`), 23 October 2026

Sign in (header, mobile menu, contact page) goes to the customer portal `https://my.jakh.net/portal/`;
the footer gets small "OPS sign in" (`https://ops.jakh.net/`, JAKH CRM) and "DEMO sign in"
(`https://demo.jakh.net/web/login`) links, in English and Arabic. Request a demo is unchanged.
R8's main JS is now retained. Build list `deploy/release/website-r9.json` (127 files, 58 pages,
route map `cef2ed23…`, which only adds R9's main JS/CSS). `website_release.py` now accepts
jakh.net's sign-in page or, after `tenant.py --tenant demo website-only`, its 302 to
`https://demo.jakh.net/web/login`, so R9 can go live before or after that switch. Built and
checked locally (website, gateway and release tests; English/Arabic and phone width in a
browser). `ship` ran in Cloud Shell from `31ef683` on 23 October: build equal to the manifest
(127 files, 58 pages, 118 redirects), `ship.tar.gz` SHA-256 `785e22710d1a6d1777437eecf0bb08d126c73723a1f4c07d7e289c7da5c5d5f6`.
On the VM the owner ran `facts` → `build` → `cutover` without a stop; cut over at 18:38 UTC
(22:38 in the UAE). The build rehearsal and the cut-over receipt reported 58 pages, the R8
and new main JS/CSS, the ERP sign-in (302 to the demo, after `website-only`) and no failures.
Verified from outside afterwards (about 18:45 UTC): `/en/` and `/ar/` 200 with HSTS, loading
`index-CbCjLe-N.js` and `index-i5DtSepX.css`; header/contact Sign in → `https://my.jakh.net/portal/`,
footer "OPS sign in" → `https://ops.jakh.net/` and "DEMO sign in" → `https://demo.jakh.net/web/login`
(Arabic labels on `/ar/`); the old `login_version` link is gone; R8's `index-DqmqCCtB.js` and
`index-CR7SANfd.css` 200; `/web/login` 302 to the demo; demo.jakh.net login, `ops.jakh.net` and
`my.jakh.net/portal/` 200.

| Component | Identity |
|---|---|
| Website container | `jakh-public-website-1`, started from `~/.jakh-releases/website-20261023-r9/web/` (the R8 folder `website-20261023-r8/web/` is the rollback) |
| Website image | `sha256:cfa0cd8714195509715a9c23632ae98388481d7a77747a680f903d89b133eb8c` (FROM the R8 image `sha256:80894110…77e6`) |
| Gateway route map | same mounted file, now the reviewed map from the shipped build (equal to the manifest, which pins `gateway/marketing-routes.conf` `cef2ed23…`; 2 routes added; was `5ebf2a3b…0d270d`, saved as `previous-marketing-routes.conf` in the R9 folder) |
| ERP, database, gateway container and `nginx.conf` | untouched by this release |

Before the next website release, retain R9's main JS/CSS (`index-CbCjLe-N.js`, `index-i5DtSepX.css`
and their sidecars) as R8's were.

## Previous website release: R8 (`jakh-website-20261023-r8`), 23 October 2026

ERP r5 is live, so the roles page drops its "Next release" badges
(`NEXT_RELEASE_LIVE = true` in `website/src/release-status.js`). The R7 main
JS/CSS are retained assets; the route map added only R8's main JS (one line).
Shipped from `aa91952` with `deploy/release/website-r8.json`; `facts` → `build`
→ `cutover` ran without a stop. Cut over at 23:43 UTC on 22 October (03:43 on
23 October in the UAE). The cut-over receipt reported 58 pages, the R7 and new
main JS/CSS and the ERP login all 200, no failures. Verified from outside
afterwards: both roles pages 200 without a badge and loading `index-DqmqCCtB.js`,
`/en/roles` 308, older main JS/CSS 200, `/web/login` 200.

| Component | Identity |
|---|---|
| Website container | `jakh-public-website-1`, started from `~/.jakh-releases/website-20261023-r8/web/` (the R7 folder `website-20261023-r7/web/` is the rollback) |
| Website image | `sha256:808941102fc39cb53f47b9a1ed48501262de969976e6ccf93499af58de9a77e6` (FROM the R7 image `sha256:2c9d7c65…ae1f`) |
| Gateway route map | same mounted file, now SHA-256 `5ebf2a3b4ae7450e43cb3daec053a2933ef13000c279abbfe6e4cc79bd0f270d` (was `e0534abf…0a88`, saved as `previous-marketing-routes.conf` in the R8 folder) |
| ERP, database, gateway container and `nginx.conf` | untouched by this release |

Rollback: `sudo python3 ~/.jakh-releases/website-20261023-r8/source/deploy/release/website_release.py rollback`.

## Previous website release: R7 (`jakh-website-20261023-r7`), 23 October 2026

Live since the early hours of 23 October (UAE). Verified from outside afterwards:
`/en/`, `/ar/`, `/en/roles/`, `/ar/roles/`, `/en/about/` 200 with the new text
(trust strip, roles heading, founder note, no owner-input placeholders), `/en/roles`
308, the new and the previous main JS/CSS 200, `/web/login` 200, no console
errors. Cloudflare reports the two roles pages as `DYNAMIC` (not in its HTML
cache rule), so they are served from the origin on every request.

| Component | Identity |
|---|---|
| Website container | `jakh-public-website-1`, started from the copied Compose folder `~/.jakh-releases/website-20261023-r7/web/` (the r2 folder is the rollback) |
| Website image | `sha256:2c9d7c65c08f305a5bf254fb1491381af43a029eb35db9b34e8e98a4e9b0ae1f` (FROM the r2 image `sha256:b99bccee…95aa2`) |
| Gateway route map | `~/.jakh-releases/maintenance-20261021-r1/web/marketing-routes.conf`, written in place: SHA-256 `e0534abf…0a88` (was `046e4d53…eec7`; saved as `previous-marketing-routes.conf` in the release folder) |
| Source | shipped from `dbcafd9`; the cut-over used `website_release.py` from `7c7b583` (SHA-256 `4d6496f8…54eb`), copied over the shipped file after the first cut-over attempt stopped safely on the Compose `build` context check before any change |
| ERP, database, gateway `nginx.conf` | untouched by this release |

Trust strip, the EN/AR "For every role" page and the founder-led About page
(58 pages, 118 redirects). Website-only: the ERP, database and the gateway's
`nginx.conf` are untouched. Controller: `deploy/release/website_release.py`
(reviewed build list `deploy/release/website-r7.json`). The new image is built
FROM the observed live website image, so every currently served file stays; the
gateway route map may only add routes (8 lines: the two pages with aliases and
the new main JS/CSS). Steps: `ship` in Cloud Shell from a clean clone, then on
the VM `facts` → `build` (no-network rehearsal of every page) → `cutover`;
`rollback` restores the old website from its own Compose folder and the saved
route map. After cut-over, add the new main JS/CSS to the retained assets before
the next website release.

## Previous hosted release: 22 October 2026 (`jakh-maintenance-20261022-r5`)

Sandboxed PDF service (governed reports print in production for the first
time), role workspaces, implementation workbook, guided project set-up, phone
site entry, drawing register, client and subcontractor portals (`jakh_portal`),
new tenders and breakdowns counted by business date, the review fixes of 23
October (portal input/photo hardening, translated helper errors), and the
demonstration data reloaded with the r5 records. Released with
`deploy/release/release.py` from GitHub `09f69e8` (addons from `0ac6060`); cut
over at 21:41 UTC on 22 October (01:41 on 23 October in the UAE). Receipts are
private on the VM under `~/.jakh-releases/maintenance-20261022-r5/`.

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r5-live` (r4 and older ERP containers kept stopped) |
| PDF service | `jakh-pdf-r5` on the internal network `jakh-pdf-net` (`<private-subnet>`), shared only with the ERP; token `pdf-token` in the release folder, never printed |
| ERP image | `sha256:3ca0d65146b203e8ee190a0d918735044c3db9b9082a9c6a5ade018252660532` |
| Source/runtime manifests | `83b9ea21850895655b40c71dd795bf0795004da305e17d9293df75500d90bf77` / `87e73944157b43b9fd2d3a5f19046efdcaab0da20804a560265bb572abf95576` |
| Overlay | 58 changed + 36 new JAKH files, none removed; no upstream changes |
| AppArmor | `/etc/apparmor.d/jakh-pdf` (SHA-256 `0d87c02ef87f861b5912d10449ca31ab08f334d6450e5d65688f92a0aeeb2157`), enforce mode; the host keeps `kernel.apparmor_restrict_unprivileged_userns=1` |
| Database, data volume, website, gateway | unchanged identities |

Upgraded: `jakh_core`, `jakh_estimate`, `jakh_operations`, `jakh_assurance`,
`jakh_workflow`, `jakh_migration`, `jakh_branding`, `jakh_resources`.
Installed: `jakh_portal` (20.0.1.0.0).

**How it went.** A first attempt on 22 October from `f2c5282` completed
`build` (19:26 UTC), `restore-demo-base` (the ERP was unavailable from about
19:46 to 19:51 UTC) and `backup`; its `rehearse` stopped creating the rehearsal
network because the finished r4 rehearsal's networks still held `<private-subnet>`
and `<private-subnet>`. Facts also showed the VM is Ubuntu 24.04 with
`apparmor_restrict_unprivileged_userns=1`, which the PDF service could not run
under. The owner chose to remove the two empty r4 rehearsal networks, to set that
build aside (`superseded-f2c5282/` in the release folder) and to rebuild from
the commit with the review fixes and a narrow AppArmor profile for the PDF
container only (`deploy/pdf/README.md`). Then: `build` from `09f69e8` (overlay
verified against the real r4 runtime: 58/36/0) → `pdf-apparmor` → `rehearse`
passed (21:24 UTC) → rehearsal containers removed → `cutover` (21:41:10 UTC)
→ `demo`.

Rehearsal and cut-over checks: login EN/AR (RTL), enquiries behind login,
enquiry form and table, Brevo option, invite-only sign-up, module versions,
`jakh_portal` installed, PDF service healthy, a request without the token
refused, a governed PDF rendered through the service under the AppArmor
profile. Record-count changes in both: 16 new tables created empty by the
install and `portal_entry` 14 → 16 (the portal's two reviewed home entries);
no existing business data changed. `intake_rejects_without_key` reads false
through the gateway, as since r1 (the public path returns 404). The rehearsal
also ran the demo seed and rolled it back. The ERP was unavailable from about
21:38 to 21:41:11 UTC (observed from outside). Verified from outside
afterwards: login 200 in English and Arabic (RTL), `/enquiries` 303 to login,
`/my/jakh/projects` 303 to login (the portal route exists), `/web/signup` 404,
website `/en/` and `/ar/` 200. The owner printed a governed PDF in production
after the cut-over.

**Demonstration data reloaded (owner's plan for r5, 22 October 2026).** The
`demo` stage took its backup `demo-backup-20261022T214745Z` (ERP paused briefly),
then loaded "JAKH Demo Contracting LLC" again with the r5 records: 135 records,
26 designation people (`view-as.*`, no passwords) plus the portal client and
subcontractor (`view-as.portal-client`, `view-as.portal-subcontractor`), seeded
on 2026-10-22 (the VM's UTC date), no error. It finished at 21:54:50 UTC;
afterwards login answered in under a second again in both languages.

**Before r5's cut-over the live database had been reset** to r4's pre-seed
backup by `restore-demo-base`; anything entered on jakh.net between the r4 demo
load and 19:46 UTC on 22 October exists only in `pre-restore-backup/`.

**Known limitations:** production runs one Odoo process (`workers=0`), so a
long job such as the demo load slows every page while it runs (login took
4-13 s during it). Finance dashboards compute each project's summary per page
load (about 60 ms per project with the demo data).

Rollback before new live writes: `release.py rollback` restores the final
pre-cut-over backup (which has no demo data), removes `jakh-pdf-r5` and starts
r4 again. The AppArmor profile stays installed; unused, it changes nothing.
Removing only the demo means restoring this release's `demo-backup-*`.

## Previous hosted release: 22 October 2026 (`jakh-maintenance-20261022-r4`)

Dashboard figures that fit their cards, activity counts by business date,
employee self-service, and the demonstration data reloaded on the UAE calendar.
Released with `deploy/release/release.py` from GitHub `bae6e24` (addons from
`dcd48e3`): facts → build → restore-demo-base → backup → rehearse (twice; the
first found that self-service reached only fresh installations, fixed by the
`jakh_resources` 20.0.1.1.0 migration) → rebuild → rehearse → cutover → demo.
Receipts are private on the VM under `~/.jakh-releases/maintenance-20261022-r4/`.

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r4-live` (r3/r2/r1 containers kept stopped) |
| ERP image | `sha256:a3210ca06d3931cdcb878ad1195591d271f2bda245fc7beda27692d896d5d15a` (read from the VM screen) |
| Source/runtime manifests | `245bf779c4b22d486abc35a11170f81a57ee4f8a8450bddeb29397c77dda20fb` / `9c1745f010a41a3cbc191f59f99d050736465ac11f0c69cfd737605b0c7b6728` |
| Overlay | 16 changed + 1 new JAKH files; no upstream changes |
| Database, data volume, website, gateway | unchanged identities |

Upgraded: `jakh_core`, `jakh_operations`, `jakh_branding`, `jakh_resources`
(20.0.1.1.0: its migration gives existing designations time-off and attendance
self-service once; read-only designations excluded). Cut-over checks passed
(login EN/AR, enquiries behind login, Brevo option, enquiry screens, invite-only
sign-up, module versions); intake reads false through the gateway as in r3.
Verified from outside afterwards: login 200 with the JAKH login, Arabic RTL,
`/enquiries` 303, website home 200.

**Demonstration data reloaded (owner's choice, 22 October 2026).** Posted
records cannot be redated, so `restore-demo-base` first kept everything in a
safety backup (`pre-restore-backup/`) and returned the database and filestore
to r3's pre-seed backup (`maintenance-20261022-r3/demo-backup-20261022T084942Z`,
hashes verified; ERP paused 110 s). Anything entered on jakh.net between the r3
demo and this restore exists only in that safety backup. The r4 `demo` stage then
loaded "JAKH Demo Contracting LLC" again on the UAE calendar (AED, 126 records,
26 people, 5 projects, no error): documents on UAE working days only, the 14
official MoHRE public holidays in HR, leave within its calendar year, demo
people on Dubai time.

**Disk clean-up (22 October 2026, owner-approved):** `deploy/cleanup/cleanup.py`
(plan → archive → remove) removed the 16-20 October test stacks: 87 containers
(five still running old databases, including `deploy-db-1`,
`jakh-control-fixes-r2-a5-working-db` and the connected-designer working DB),
68 volumes and 48 images, plus the build cache. Every removed volume was first
archived as `.tar.gz` (68 files, 1.22 GB) to
`gs://<bucket>/historical-20261022/`; the bucket's
lifecycle deletes them after 35 days. Disk went from 3.8 GB to 14.1 GB free (53%
used). Kept: the live ERP, database, website and gateway, the stopped r1-r3 ERP
containers for rollback, 2 volumes (live database and data) and 10 images.
Receipts: `~/.jakh-releases/cleanup-20261022/` on the VM. Docker networks were
left unchanged.

**Known limitations:** governed PDF reports still need the sandboxed PDF
service. "Breakdowns reported" and "New tender opportunities" still count by
entry time (Odoo keeps no other date for them), so on the demo they show the
whole seeded history in October.

Rollback before new live writes: `release.py rollback` restores the
pre-cut-over backup (taken after the restore, so without demo data) and starts
r3. Removing only the demo means restoring this release's `demo-backup-*`.

## Previous hosted release: 22 October 2026 (`jakh-maintenance-20261022-r3`)

Role centres for every designation, guarantees register, daily site diary,
new HR/leave/attendance/timesheets/maintenance/fleet/purchase-agreement apps,
and the UAE sales demonstration data. One combined release on top of r2,
released with `deploy/release/release.py` from GitHub `d9e9139` (addons from
`8e6205e`): fetch (pinned upstream archive verified) → facts → build →
backup → rehearse (twice; second added `l10n_ae` and the reviewed install
rows) → accept-rehearsal → cutover → demo. Receipts are private on the VM
under `~/.jakh-releases/maintenance-20261022-r3/`.

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r3-live` (r2 container `jakh-maintenance-r2-live` kept stopped for rollback) |
| ERP image | `sha256:9237ea37659c5a751ee1d4ceb770dc3401535ca9c474134848c41e987222d598` |
| Source/runtime manifests | `991d05822b8f0cbf0b8163a3a2d3c63165857cca2bb87afcf842acf61da5de4e` / `ccddc957f40ba2455fd1199b5cf7e32b54eddedc03d66b2862169e7ba4596e2b` |
| Overlay | 21 changed + 29 new JAKH files; 26 upstream apps (1,347 files) with reviewed digests |
| Database, data volume, website, gateway | unchanged |

Upgraded: `jakh_core`, `jakh_operations`, `jakh_branding`. Installed: `hr`,
`hr_holidays`, `hr_attendance`, `hr_timesheet`, `maintenance`, `fleet`,
`purchase_requisition`, `jakh_resources` (with their dependencies) and
`l10n_ae` (already in the runtime). Rehearsal and cut-over checks passed:
login EN/AR, enquiries, Brevo option, invite-only sign-up, module versions,
new modules installed; record-count changes limited to the reviewed native
setup rows (`INSTALL_MAY_CHANGE`). The demo seed was rehearsed on the copy
and then committed live after its own backup (`demo-backup-*`).

**Demonstration data (live):** company "JAKH Demo Contracting LLC" (Dubai,
AED, UAE chart and VAT), 26 named demonstration people (`view-as.*`, no
passwords), 5 projects with a year of history, 60 employees, plant and fleet;
Settings → Demonstration database is on, so **View as** works for
administrators. See `deploy/SALES-DEMO.md`. Removing it means restoring
`demo-backup-*` (reviewed procedure).

**Known limitations:** governed PDF reports still need the sandboxed PDF
service. The intake check reads false through the gateway because the public
path returns 404 (as in r2).

Rollback before new live writes: `release.py rollback` restores the
pre-cut-over backup and starts r2. After the demo stage, restore
`demo-backup-*` first if only the demo should go.

## Previous hosted release: 21 October 2026 (`jakh-maintenance-20261021-r2`)

Brevo mail delivery and the compact enquiry screen, on top of r1. Released with
`deploy/release/release.py` (build → backup → rehearse → cutover → mail) from
GitHub `dcd3250`. Receipts: `~/.jakh-releases/maintenance-20261021-r2/` on the VM.

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r2-live` (r1 container `jakh-maintenance-r1-live` kept stopped for rollback) |
| ERP image | `sha256:4d43d9ba0f572a16a5ee5568f364743335c067a30fc99e7009a7f0574aa40154` |
| Source/runtime manifests | `c0df58ae64ea52b72571c6dbf1a3eb4394bc213d082c4fe41b9262ae2c3a2eac` / `8a15d666ff25e84803be79e8219ea796b7b3276e9fac2db2cca8c2f9f6c13ca0` |
| Website image | `sha256:b99bccee81f3529fd8f535eb846a8a8682f6cccbc2c0747f0d87a72e63c95aa2` (Compose folder `maintenance-20261021-r2/web/`, with `brevo.env`) |
| Database, data volume, gateway | unchanged |

Changed: `jakh_branding` only (9 files; version unchanged 20.0.1.10.0, data
reloaded by the upgrade). Rehearsal and cut-over: login EN/AR, enquiries behind
login, invite-only sign-up, Brevo option and enquiry views present, business
counts unchanged. (`intake_rejects_without_key` reads false through the gateway
because the public path returns 404 since r1; verified from outside.)

**Email (Phase 0, done):** jakh.net is authenticated in Brevo (DKIM CNAMEs and
`brevo-code` in Cloudflare; existing SPF/DMARC untouched). ERP outgoing server
"Brevo (jakh.net)" uses the Brevo HTTPS API with a key restricted to
Transactional email; the `jakh.net` alias domain sends as
`notifications@jakh.net`. A test email to the owner was delivered on 21 Oct.
The website's email fallback uses the same key (`BREVO_API_KEY`). A monthly
ERP job keeps the key from expiring. Replies to ERP emails go to
`catchall@jakh.net`, which needs a mailbox/alias in Google Workspace if replies
should be received. Mail rollback: `release.py mail-rollback`.

## Backups and monitoring (Phase 0, 21 October 2026)

- **Daily off-VM backups**: `deploy/offsite/jakh_backup.py`, installed on the VM
  at `/opt/jakh-backup/` with systemd timers `jakh-backup.timer` (daily ~02:30
  UTC) and `jakh-backup-verify.timer` (3rd of each month). Online `pg_dump`
  then filestore archive, uploaded to a new dated folder in the private bucket
  `gs://<bucket>` (us-east1, uniform access, public access
  prevented, objects deleted after 35 days by lifecycle). The VM's service
  account has object create/view on the bucket; its scopes now include
  `storage-rw`. Two newest copies are also kept in `/var/backups/jakh/`.
  Failures and the monthly restore result are emailed to the ERP admin's
  address through Brevo. First backup `2026-10-21T165748Z`; its restore test
  passed (12 users, 1 company, 110 modules, 146 attachments, 365 filestore
  entries). Restoring production from a backup is still a manual, reviewed
  procedure; RPO is about one day.
- **Uptime monitoring**: Cloud Monitoring check `jakh-erp-login` loads
  `https://jakh.net/web/login` every 5 minutes and expects the JAKH login;
  alert policy "jakh.net is down" emails the owner. Since 23 October 2026 (jakh.net
  website-only) it loads `https://demo.jakh.net/web/login` instead.
- **VM**: external address `<public-ip>` is now reserved (`jakh-erp-ip`,
  it was ephemeral); the VM was restarted once to change its scopes. All live
  containers restart automatically (`unless-stopped`).
- **Disk**: build cache cleared (2.2 GB); 5.1 GB free (83%). Historical
  checkpoint containers from 17-20 October still run; review before removing.

## Previous hosted release: 21 October 2026 (`jakh-maintenance-20261021-r1`)

Released with `deploy/release/release.py` (build → backup → rehearsal →
cut-over → web). Source: GitHub `main` (addons from `f0206f8`, tooling up to
`bac9dc0`). Receipts are private on the VM under
`~/.jakh-releases/maintenance-20261021-r1/`.

| Component | Identity |
|---|---|
| ERP container | `jakh-maintenance-r1-live` (guarded launcher `deploy/release/promoted_launcher.py`) |
| ERP image | `sha256:01d2c8ce3170707d165f4d6f53a72571d6dc1252838932220a2eaf529f5e9a7d` |
| Source/runtime manifests | `a7093dedce63a6100ec1cc97fbc824e3a54108af25d8f7f82be74d4c4947ca09` / `14d8fa6426ee14cb02a480fa5a37ca90e3caea50e7c88b49a00aebe9e2c6797d` |
| Database / data volume | unchanged: `jakh-access-presets-r1-a4-working-db` (`jakh_prod`) / `jakh-access-presets-r1-a4-working-data` |
| Website image | `sha256:dc574c8b35ce5161e846324852246c08530f82475bbde600cddaee5261528c24` |
| Gateway `nginx.conf` | `3e3d31facf4172290a2f00bd6ba37407831587e28eaacf24f69edf9f054b59cb` (internal intake listener 8081) |
| Website/gateway Compose | copied folder `maintenance-20261021-r1/web/`; the original folder is the web rollback |

Upgraded modules: `jakh_core`, `jakh_assurance`, `jakh_estimate` 20.0.2.0.2,
`jakh_operations` 20.0.5.0.3, `jakh_workflow` 20.0.2.0.1, `jakh_branding`
20.0.1.10.0. Rehearsal on a restored copy passed login, Arabic RTL, enquiries,
intake key, invite-only sign-up, module state and unchanged business counts.
Verified live from outside: new login (EN/AR), `/enquiries` requires login, no
public sign-up link, a labelled test enquiry accepted end to end.

**Known limitation (pre-existing):** governed PDF reports cannot start Chrome's
sandbox inside the hardened ERP container (no-new-privileges, no capabilities);
they did not work before this release either. Planned fix: a separate,
sandboxed PDF service without database credentials.

Rollback: the previous ERP container `jakh-login-option1-r4-live` is stopped
(restart policy off) and its image retained; the matched pre-upgrade backup is
`final-backup/`. Restoring after new live writes requires reconciliation.

## Previous hosted ERP: 20 October 2026

The public ERP login is <https://jakh.net/web/login>; the app entry point is
<https://jakh.net/jakh>. The selected Project Command Centre login design is live.
Use the existing administrator login and password; no credentials are stored in
this source tree. The agent did not know or use the administrator password, so
the final redesign checks did not include a new successful administrator sign-in.

| Component | Recorded active identity |
|---|---|
| GCP project | `<project>` |
| VM / zone | `<vm>` / `<zone>` |
| ERP container | `jakh-login-option1-r4-live` |
| ERP image | `sha256:fbbbd25b2c0680ece15224af83a5c52d76db000da557c47c5d3e340ecda19b88` |
| Active database container | `jakh-access-presets-r1-a4-working-db` |
| Active database volume | `jakh-access-presets-r1-a4-working-pg` |
| Active application-data volume | `jakh-access-presets-r1-a4-working-data` |
| Public gateway | `jakh-public-gateway-1` |
| Public marketing site | `jakh-public-website-1` |

The access-presets release from 19 October is the parent of this login release.
It adds designation presets and a guided access setup, with company/project
scope, preview and explicit application of the selected rights. The maintained
source includes `jakh_core/models/access_setup.py`,
`jakh_core/data/access_presets.xml` and the operational access policy. A preset
does not prove that every requested designation has an implemented specialist
module: the catalog descriptions and acceptance tests define the actual rights.

The login release reused the same active database and application-data volume;
it did not promote a rehearsal dataset or replay module defaults. The migration
changed the single `jakh_branding.login_brand` view, its English/Arabic content
and native template signaling. Validation preserved the other 704 public tables,
12 catalog sections and 486 sequences. Fresh matched database/application-data
backups were taken before the change, and a bounded login-view rollback was
tested on a disposable copy. A future rollback must account for subsequent live
writes; do not restore an old full database to undo this presentation change.

Completed checks covered desktop and 390 px mobile layout, canonical public
HTTP 200 in Chrome, native password-reset/passkey controls, non-cacheable login
responses, rejection of missing CSRF tokens, normal rejection of an invalid
account with a valid CSRF token, native stylesheet compilation and Arabic RTL
using a fresh session with `Accept-Language: ar-001,ar;q=0.9,en;q=0.5`.
A Python HTTP probe from the VM received Cloudflare 403 after cutover; the
subsequent normal Chrome check confirmed public HTTP 200. These outcomes should
not be confused when reading retained operator logs.

The source overlay is `jakh-login-option1-20261020-r4`. Its source-manifest SHA-256
is `5be24ed484271bd6a94b5a1846201295d2d825033d56be814a8eff97fe24831a`;
runtime-manifest SHA-256 is
`675feca53194a64326c826bc86cbb85a39d8bc36a36e0a136f7db85cdb1f6750`.
The final serving guard is
`b787d0463543dfed726276b3a5387a6b41b0fb5f94968165b537488fbc3cd056`.
Private configuration, recovery receipts, database dumps and SMTP settings remain
outside the source tree on the VM.

The active release directory is
`/home/jame17291/.jakh-releases/login-option1-20261020-r4-final-runtime`.
The previous ERP container `jakh-access-presets-r1-erp-a4-live` is stopped and
retained. Do not start it alongside the current ERP against the shared database
and filestore. The current ERP runs one cron thread and retains the established
`app` gateway alias on `deploy_private`. The marketing site was unchanged by the
login release. Source-only local consolidation did not alter these cloud resources.

## Local source authority

This `erp/` folder preserves the latest maintained custom-addon working tree,
including previously uncommitted Designer, connected-process, financial-control,
access-presets and login changes. The old GitHub baseline alone does not contain
these changes. Check `git status` before making a new commit; local cleanup did
not publish or deploy the consolidated tree.

The four current login assets match the recorded release hashes: template
`b6ad6cbb5f89469bdc1d7c356a2db6001a234d783819f14d3d909044e6c4d6dc`,
stylesheet `711f98f24269344b1c386e9204d52f8741cd33f8517d21a804e4c7caad81eeb7`,
Arabic catalog `2ae1967cdb8e7f14eae64a45a83fc223573026699ab1b780d2402aac66d311f7`
and WebP `17e2a7ae2d8ba9b46cdcea8b875f60868e34c92de134b5133638007dcefb4668`.
The superseded PNG is omitted because no active source references it.

Production uses the canonical `jakh_erp` framework package and retained `odoo`
compatibility alias. The maintained addon inputs still use legacy imports;
`scripts/build_framework_fork.py` mechanically rewrites the reviewed imports
when building the canonical runtime. Keep this build contract and upstream
licenses intact. The eight-addon tree is the maintained input, not an export of
the entire immutable production image. Consult the root handover for retained
framework provenance, release helpers and private recovery material.

## Recorded hosted checkpoint

The 17 October connected release used exact child image
`sha256:882ecb27f5e32c79c6b4b3cefd2f92a40857c8f5d512035aeb865cb9fc0a273e`.
It retained the original image/database/filestore, matched backup and recovery
receipts, then promoted a separately restored working database/filestore. The
existing My Company/USD and earlier records were preserved. Its fictional
scenario had 132 linked references, 30 posted moves and eight actual-cost facts;
the rehearsal covered rollback, one committed seed and an idempotent retry.

The operator's connected live handover records native owner login/CSRF,
authenticated old-to-candidate-to-old through the same isolated gateway,
dashboard/sales-order navigation, Arabic RTL dashboard, Designer draft editing
and a saved private report with HTML printing. Designer PDF was disabled at that
checkpoint; other native PDF paths have separate acceptance. Private receipts
and state do not accompany a Git clone. Earlier staging counts and original-host
prose remain historical evidence for their stated targets, not new test results.

## Source and deployment authority

There are eight maintained addons: `jakh_core`, `jakh_estimate`, `jakh_operations`,
`jakh_assurance`, `jakh_migration`, `jakh_workflow`, `jakh_branding`, `jakh_designer`.
The runtime profile is packaging input, not proof of current live installation,
country configuration or statutory acceptance. Refresh the installed inventory.

Local edits, including current financial-policy/reporting fixes, are not deployed
merely because they exist or pass a local test. Freeze the reviewed source commit
and payload hashes; reconcile them with the observed immutable image and its
preserved overlays. Preserve upstream notices and the canonical/legacy import
contract. Future vendor updates require fork compatibility review/regression;
a pinned nightly version is provenance, not current vulnerability acceptance.

The original Compose app configuration is recovery/reference material. The
recorded hosted ERP uses a promoted working database/filestore and a guarded
launcher with private configuration. Blindly running old Compose could resume an
older app/dataset. Never initialize, seed or run installation tests on active or
retained demonstration/customer data. Future backups must target the active
working pair, not an older database that happens to retain its original name.

## Safe release sequence

1. Collect fresh app/DB/gateway IDs, immutable images, selected database/company,
   mount/network bindings, installed modules and private launcher/configuration
   hashes. Confirm deployment authority and free disk/RAM. Do not print secrets,
   configuration bodies, session files, dumps or attachment contents.
2. Build a source-only child from the observed immutable live image, preserving
   startup metadata, branding/framework overlays and enrollment. Verify source
   hashes before touching the app/DB. Review exactly which modules need updating.
3. Coordinate an exact-source HTTP/cron stop and matched database-plus-filestore
   snapshot. Restore independent new baseline, migration and disposable HTTP
   targets. On copies, rehearse approved updates and native regressions; reconcile
   earlier records, attachments, finance and permissions. An ordinary control fix
   must not seed demo data or upgrade branding merely to refresh a guide.
4. Prove login, CSRF, selected-company behavior and recovery through the same
   gateway/DNS path. Disposable HTTP users must never enter promotable data.
5. Promote only the verified working pair through the current guarded launcher,
   record intent/recovery evidence before routing, then verify the public ERP.
   Preserve both datasets and receipts. After new live writes, reconcile new data
   rather than blindly resuming an old dataset. Image rollback is not DB rollback.

A one-time restore does not establish recurring backups, offsite retention,
RPO/RTO or availability. These require their own operational evidence.

## Verification and release gates

CI separates source/frontend checks from native database regression. The native
job obtains checksum-verified vendor source, installs the reviewed offline RTL
compiler, creates a new runner-local synthetic PostgreSQL cluster and runs the
`jakh` tag for all ten addons. The log checker requires zero failures/errors,
all ten addons loaded and each addon's native test package started (including
`jakh_workflow`, `jakh_resources` and `jakh_portal`, from 23 October 2026). Private logs/configurations/DBs are not
uploaded as artifacts. CI changes themselves need an actual workflow run.

Locally, use `scripts/native_staging.py prepare` with a new absent child under
this checkout's `work/`, verified source/Python/PostgreSQL paths and unused
PG/HTTP/test ports. Choose a short target name to fit the platform's Unix socket
path limit; CI checks a socket path shorter than 100 bytes. `install` is
fresh-target only. `test` requires the synthetic
HTTP service stopped, disables cron and uses a separate test HTTP port. Inspect
the summary with `scripts/check_native_test_log.py`; process exit alone is not
acceptance. Existing retained preview roots must not be reused. No original-
laptop path is a portable prerequisite; see `RELOCATION.md` for tooling.

Keep customer/SOW sign-off unsigned until the required finance/access UAT,
migration reconciliation, independent security assessment, representative load,
recovery/monitoring, identity/MFA, residency and localization evidence exists.
P6/Jisr intake is not live vendor transport, payroll/WPS or bank integration.
Country modules or currency selection do not prove UAE/KSA statutory acceptance.
## R29 owner-confirmed completion — 14 November 2026 Dubai

The owner supplied the completed journal for
`jakh-browser-review-20261113T201618.service`: deactivated successfully, receipt
`public-r29-live-138663fff911`, nightly golden `2026-11-13T202951Z`.
The receipt reports 2,102 compiled bilingual views, 938 unique button bindings,
410 visible menu window actions, valid Settings initial choices and timesheet
WBS SQL reads. Original financial/Designer facts and action scopes for 38 internal
users were preserved. Governed English/Arabic PDFs, performance and daily/nightly
backup restores passed; timers were active and website/OPS unchanged.

This supersedes the pending rollout status below. The output explicitly leaves
browser acceptance and business-button execution incomplete. No demo enrichment
was applied. The next demo-readiness work uses a separate new synthetic rehearsal
and must preserve existing owner practice and financial history. Do not rerun R29.

## 23 December 2026 — Guided Assistant reliability

Demo release `cfd351fd` (PR #50) upgraded `jakh_assistant` to `20.0.4.0.3`. The public login responded successfully. Both live provider checks returned the expected retention and payable amounts. Failed attempts left counted usage unchanged in the private preview. See the [Assistant checklist](../.github/pull_request_template.md).

## 24 December 2026 — English and Arabic demo release

The demo went live on main commit `e837c890` from [PR #53](https://github.com/jame17291-sys/JAKHERP/pull/53). [All eight CI jobs passed](https://github.com/jame17291-sys/JAKHERP/actions/runs/51532476598). The later Health Check merge is outside this release.

The release upgraded Assistant, Branding, Core, Operations and Resources with no new modules. A fresh restore check passed. The first cutover attempt stopped at the memory check before maintenance. After memory recovered the same checks passed. The controller verified the fresh data copy against rehearsal and committed after the private preview. The previous database, filestore and container remain available for rollback.

[Verification](https://github.com/jame17291-sys/JAKHERP/pull/53#issuecomment-8026616682) covered English app tiles, Arabic right-to-left layout, the uncached compressed script and a clear error console. The live revision, installed versions, gateway and reset pointer matched. Public health and both sign-in languages passed. The five approved exclusions remain outside the 950 positive outcomes. Claude remains disabled and a real Claude call was excluded for this demo only.

## 24 December 2026 — HR Phase 1 verification and Health Check installation

The demo controller committed main revision `ffc3d6a0`. [All eight CI jobs](https://github.com/jame17291-sys/JAKHERP/actions/runs/51546774840) passed, including 1,339 native tests. HR Phase 1 was already in the previous release. The rehearsal installed only [Health Check](https://github.com/jame17291-sys/JAKHERP/pull/46) with no existing module upgrades. HC-03 and HC-04 cover access and approvals. Reporting screens are outside these tickets.

[Isolated bilingual tests](https://github.com/jame17291-sys/JAKHERP/pull/46#issuecomment-8027379891) covered HR and Health Check, including the six-month payroll scenario. [Boundary checks](https://github.com/jame17291-sys/JAKHERP/pull/46#issuecomment-8026887220) verified the configurable defaults of three administrators and 90 days. The five disabled controls remain excluded. Claude stays disabled.

The release passed the backup and restore checks, the fresh-copy checks and offsite registration. The signed-in preview showed English app tiles, Arabic right-to-left layout after reload and People & HR in both languages. The uncached gzip script matched the controller and the console showed zero red errors. Public health and both desktop and mobile sign-in pages passed in English and Arabic.

## 24 December 2026 · HC-05 and HC-06

The demo controller committed [PR #56](https://github.com/jame17291-sys/JAKHERP/pull/56) at `12d96abd147843462a8d98f7d509bbfbf89e02c3`. [All eight CI jobs](https://github.com/jame17291-sys/JAKHERP/actions/runs/51563652769) passed, including 1,347 native tests. Only jakh_health upgraded to 20.0.1.2.0. [English and Arabic tests](https://github.com/jame17291-sys/JAKHERP/pull/56#issuecomment-8028923922) covered the ten new accounting, master data and project checks.

[Deployment verification](https://github.com/jame17291-sys/JAKHERP/pull/56#issuecomment-8030481776) confirmed the signed-in Projects preview in both languages and public health and bilingual sign-in pages. Installed versions matched rehearsal. The reset pointer matched the receipt and the nightly timer was active. The prior database, app and filestore were retained and fresh backup hashes verified. Claude remained off and the five unavailable controls stayed excluded.

## 24 December 2026 · HC-07 and HC-08

The demo controller committed [PR #58](https://github.com/jame17291-sys/JAKHERP/pull/58) at `260ce9c76daf6dc3fd1db6af24ecae469ae1fc79`. [All eight final CI jobs](https://github.com/jame17291-sys/JAKHERP/actions/runs/51580878558) passed. Only jakh_health upgraded to 20.0.1.3.0. [Isolated tests](https://github.com/jame17291-sys/JAKHERP/pull/58#issuecomment-8031676090) covered comparisons, risk decisions, the Start check action and PDF and Excel in English and Arabic.

The first attempt rolled back on preview timeout before public exposure. The second rehearsal passed and the signed-in preview showed English tiles, Arabic RTL, the expected uncached gzip script and no red console errors. The installed versions, bilingual Z10 catalogue, public health, desktop and mobile sign-in, nightly timer, reset pointer and rollback copies were verified. Claude remained off and five unavailable controls stayed excluded.

[Deployment verification](https://github.com/jame17291-sys/JAKHERP/pull/58#issuecomment-8034472627)

## 26 December 2026 · HC-09 and HC-10

[PR #60](https://github.com/jame17291-sys/JAKHERP/pull/60) deployed at 5a21097dc45d312f3011fcec9b584d65e20aea24 after [8/8 final CI](https://github.com/jame17291-sys/JAKHERP/actions/runs/51845725951), backup restore verification and rehearsal. Only jakh_health (20.0.1.4.0) and jakh_ai (20.0.1.4.5) upgraded.

Signed-in preview passed English and Arabic RTL dashboard checks. The uncached gzip script returned 200 with matching upstream bytes and digest. Zero console errors. Chrome listed two separate Issues notices. Public health and English and Arabic login pages passed at 1440 and 390 px with no overflow or browser errors.

The committed receipt, reset pointer, installed versions, both Review guide translations, active nightly timer, retained app/database/filestore and fresh backup hashes verified. Claude remains off. Real Claude calls and five unavailable controls remain excluded. Feature and role coverage used [isolated data](https://github.com/jame17291-sys/JAKHERP/pull/60#issuecomment-8075767845).

[Deployment verification](https://github.com/jame17291-sys/JAKHERP/pull/60#issuecomment-8089159022)

## 26 December 2026 · ERP workflow audit

[PR #64](https://github.com/jame17291-sys/JAKHERP/pull/64) deployed at abbebd3e94a331a13a635a3a8b32ad672cc839c4 after [8/8 final CI](https://github.com/jame17291-sys/JAKHERP/actions/runs/51944242370). Native regression passed 1,258 cases in each language. Attempt one rolled back before exposure. The restored app and database identities matched. A fresh readiness check and rehearsal passed before run 261226-abbebd3-r2 upgraded Designer, Estimate and Resources.

Signed-in English and Arabic RTL dashboards passed. The uncached script returned HTTP 200 with gzip, 8,980,542 upstream bytes and digest prefix acc5c1a88ae5. Chrome reported zero console errors and two separate Issues notices. Public health and both login languages passed at 390 and 1440 pixels.

The committed receipt, 15 installed JAKH versions, reset pointer, active timer, retained app, database and filestore and fresh backup hashes matched. HR-11 remains on hold and five unavailable controls remain excluded.

[Deployment verification](https://github.com/jame17291-sys/JAKHERP/pull/64#issuecomment-8100291513)
