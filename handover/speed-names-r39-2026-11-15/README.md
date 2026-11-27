# R39 — speed review, Arabic AI labels, PDF service code, permanent demo company names — 15 November 2026

**LIVE since 16 November 2026, 04:23 UTC — passed.** The owner's run of `a4aac1d` committed and wrote
`passed: true` (app `jakh-demo-r39-live`, image `sha256:49d260382a4f…`, receipt folder
`public-r39-live-700a17a1c1d6`, nightly golden `2026-11-16T042140Z` pointing at R39). Companies are now
**Sandstone Fit-Out LLC** (1) and **Sandstone Contracting LLC** (2); dashboard 214 ms vs R38 220 ms; EN/AR
governed PDFs printed; backup/restore verified, timers active, R38 kept stopped as rollback parent. Step 1b
(cleanup) ran first; step 3 moved `jakh-pdf-r19` onto the R39 image at 06:09 UTC (passed, zero zombies).
A second owner run at 06:00 UTC refused at once ("Target release already exists"); nothing changed.
**Do not rerun steps 1b, 2 or 3.** See `live-result-summary.json` and `cleanup-result.json`. Still open:
signed-in browser check (company switcher, PDF headers, Arabic AI panel) and tonight's reset. Next: R40.

Original preparation notes follow. R39 was the guarded owner-run release of demo.jakh.net chained on the
exact live R38, run from Google Cloud Shell.

- Release commit **`a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0`** (retry; first prepared as `14d71b0`), branch
  `work/r39-speed-names-2026-11-15`, merged into `work/demo-readiness-2026-11-14`. See "Run 1 stopped"
  below.
- Parent (live since 12:09 UTC): R38 `37d2e7b`, app `jakh-demo-r38-live`, release
  `jakh-demo-20261115-r38`, image `sha256:e928ad9f2857c8296ddbf58215a64288055632b61823e4f47b726646675b1591`,
  receipt folder `public-r38-live-69bfccb5b8a1`. R39 refuses anything else. R38 stays the rollback parent.
- New app `jakh-demo-r39-live`, release `jakh-demo-20261115-r39`, receipt folder `public-r39-live-<id>`,
  service unit `jakh-speed-names-<UTC time>`.

## Run 1 stopped (15 November, 18:19–18:35 UTC): use release commit `a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0` now

The first owner run (unit `jakh-speed-names-20261115T181902`, folder `public-r39-live-a77275e9ff5b`)
stopped **in the rehearsal on the private copy**: `public_stop_started` false, `rolled_back` true,
`database_changed` false, `original_stopped` false. Live R38 was never stopped or changed; afterwards
`jakh-demo-r38-live` was up, no JAKH job active, 3.2G free (4.3G before the run).

- **Cause:** after R31's replay, the inherited R32–R37 acceptance passed, then R38's inherited check
  stopped with `AssertionError: jakh_ai 20.0.1.4.1 not installed`. R38 pinned the `jakh_ai` version it
  installed; R39 installs `20.0.1.4.2`. R39's local evidence had run only R39's own check natively, not
  the chained R38 check against R39's versions. R39's names step and everything after it did not run.
- **Fix (`a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0`, same branch `work/r39-speed-names-2026-11-15`, parent `14d71b0`):** R39 rewrites
  the inherited pin to its own `jakh_ai` version, and `configure()` now refuses any addon version written
  in the composed acceptance that is not one R39 installs. This was the only stale pin: every other
  version written in the R31–R38 chain was checked. No addon, view, data, migration or other gate changed;
  the 17 runtime files are byte-identical to `14d71b0`.
- **New evidence:** a test runs every module-version statement of the full composed acceptance against
  R39's versions, and reproduces the hosted failure on the unfixed composition. Natively, on a new
  synthetic database with this tree, **R38's inherited AI check followed by R39's own check ran as
  composed and passed** (`jakh_ai 20.0.1.4.2`, checks-only mode, Arabic text; Reports hub 78 entries
  in 25 queries, 88 Arabic AI labels, PDF reaper present).
- **Disk:** R39 needs 3 GiB free to start (it had 3.2G). New optional **step 1b** retires the copies
  left by the three stopped runs (the two R38 failures and R39 run 1), archive-first, before step 2.
  Step 2 below now uses `a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0`; steps 3 and 4 are unchanged.

### Step 1b — retire the copies of the three stopped runs (about 10 minutes, optional)

**Done (16 November, observed 02:55 UTC) with commit `94a834a484e89be2a631a2e75376aa22584666df`.** The first try with
`a4aac1d` refused before any upload: R38 run 2 (`public-r38-live-1c1f1c183299`) had in fact reached the
cutover and been rolled back (its state says so), not stopped in the rehearsal. `94a834a` treats it as a
cutover run and adds a free-disk guard. All 8 copies were archived, read back from the cloud and removed;
free space went from 3.1G to 6.9G; R38 running, R37 rollback and its checkpoint kept. See
`cleanup-result.json`. Do not run step 1b again: there is nothing left for it to retire.

Run it when step 1 shows less than **3.5G** free. It removes only the large copies inside
`public-r38-live-4baba456fd38`, `public-r38-live-1c1f1c183299` and `public-r39-live-a77275e9ff5b`
(the rehearsal copy `sandbox`, the matched pre-rehearsal copy `preflight-before` and, for the R38 run
that had reached the cutover and was rolled back, its superseded checkpoint `before`). Before removing
anything it checks:

- each folder's recorded identity: commit, release, parent, not committed, rolled back;
- live R38 is running on `e928ad9f…`;
- the stopped R37 rollback container matches R38's recorded parent image;
- R38's passed folder `public-r38-live-69bfccb5b8a1` still has its R37 rollback checkpoint;
- no container uses any copy.

Then it archives every copy to the backup bucket (`release-recovery/<folder>/retired-attempt/`) and
reads each one back. It checks everything again and only then removes the copies.

It never touches:

- the running R38;
- the R37 rollback, R38's passed folder, golden copies and backups;
- volumes, images, or any other folder.

State, receipts and logs stay in each folder. It holds the nightly-reset lock, so it cannot run beside
the reset or a release.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=94a834a484e89be2a631a2e75376aa22584666df
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r39-speed-names-2026-11-15
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_failed_attempt_cleanup.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Free space before:` (a `df` line), `Failed-attempt cleanup service: jakh-attempt-cleanup-<UTC
time>` and one `archive and read back <folder>/<copy>` line per copy. A **good result** ends with exit 0, a
JSON block with `"all_cloud_readbacks_verified": true`, the `removed_copies` list (up to 8) and `free_after`,
then `Free space after:`. If it stops, it prints `FAILED ATTEMPT CLEANUP STOPPED: <reason>`. When it
stops before the removal starts (any check or upload), nothing has been removed. Paste the last lines.

## What R39 changes

| Change | Source | Addon versions |
|---|---|---|
| Speed, load and dead-code review: Reports hub reads its actions per model (about 160 queries per load before, 25 now), batched home dashboard, cash projection, role centre and Designer shortcuts, unused helpers and CSS removed ([review](../performance-review-2026-11-15/README.md)) | `3838e10` | `jakh_core 20.0.2.30.3`, `jakh_designer 20.0.1.2.1`, `jakh_operations 20.0.6.25.1` (the bumps `3838e10` lacked) |
| AI review panel in Arabic: measured values, codes and "At a glance" read in Arabic ([labels](../ai-arabic-labels-2026-11-15/README.md)) | `05de186` (first merged here) | `jakh_ai 20.0.1.4.2` |
| PDF service: each render stops its browser's whole process group; the service reaps orphans ([PDF handover](../pdf-service-zombies-2026-11-15/README.md)) | `478a8a6` | in `jakh_operations` (`pdf_service.py`, `pdf_browser.py`) |
| **Permanent demo company names** (owner decision, 15 November): "JAKH Contracting LLC" → **Sandstone Contracting LLC**, "My Company" → **Sandstone Fit-Out LLC** | new `scripts/demo_company_names.py` | demo data only |

17 runtime files, no view, access rule, data file or migration. The image is built in two layers
(R38 461 → R39 463 of the 470 budget: about three more two-layer releases before a flattened base is
needed). All R38 gates run unchanged: isolated rehearsal on a copy, preservation of users, menus,
Studio and financial facts, governed PDFs, speed guard, backup and nightly-reset restores, timers,
rollback to R38 on any failure.

### The company names, exactly

- **Demo phase, after the existing idempotent demo replay.** `scripts/demo_company_names.py` runs first
  on the isolated copy, then on the stopped live database, as the normal platform owner (never as
  superuser), only on the marked demonstration database, with no other database client connected.
- **Either name is accepted, anything else is refused.** Each of the two companies must carry its old or
  its new name; another name, or another company already carrying a new name, stops the release before
  any change. The sales demo company is the one the demo manifest names; the other is the database's
  first company (`base.main_company`).
- **Only those two companies change.** Their names (the company contacts follow, so do their child
  contacts' displayed names and invoice display names), the old name inside their own printed header
  texts (company details, tagline, report footer, English and Arabic stored separately) and the sales
  demo manifest's company label. Before commit, every row of `res_company`, `res_partner`,
  `account_move`, `account_move_line` and `jakh_project_control_entry` is compared: anything beyond the
  renamed display texts, or any queued mail, refuses the step.
- **Not changed, reported:** warehouse names and codes (Odoo named each company's warehouse after it;
  the synthetic run counted one "My Company" warehouse), sequences, document numbers, other contacts
  that happen to carry an old name. Renaming the warehouses would change operation and route display
  names ("My Company: Receipts"); that is a separate owner decision.
- **Recorded:** `ir.config_parameter` `jakh.sales_demo.company_names` (before/after per company) and
  the release receipt (`live_forms.company_names`, `company_names_verification`). A replay changes
  nothing.
- **Startup guard and nightly reset.** The app's private startup facts pin the retained company's name
  (`public_r19_launcher.py`: "Retained legal entity differs"). R39 writes the renamed name into the new
  app's facts, so the guard, the nightly golden R39 takes and the nightly reset (which runs the same
  guard first) all agree, and the reset keeps the new names every night.
- **Before anything stops, R39 checks** that the running R38 could start again with its own facts and
  that both companies carry an old or new name. A company renamed by hand in Settings makes R38 unable
  to restart, so R39 stops with: *"Company N is named 'Sandstone Fit-Out LLC', but the running R38 can
  only start while it is named 'My Company'. In Settings > Companies rename it back to exactly 'My
  Company', then run R39 again"*. Nothing is changed in that case.
- **Do not rename the demo companies by hand, before or after R39.** The same guard pins R39's names; a
  hand rename makes the next restart and the nightly reset refuse until it is undone.

Seeds and scripts: new synthetic sales demos are seeded as "Sandstone Contracting LLC"
(`scripts/seed_sales_demo.py`); the plant examples accept all three names the company has had.
`scripts/expand_sales_demo.py` takes the label from the company itself, so it needed no change. The
demo reset's `PARAMETERS` (settings kept across the reset) needed no change: company names are not
settings, they come from the golden copy. Historical entries in `deploy/CURRENT-RELEASE.md`, the
tenant record comment (`deploy/tenants/demo.json`) and the gateway comment generated from it are left
as they are (the gateway belongs to the website releases). `website/` was not touched.

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on
the Mac. If you are still logged in to the VM from an earlier step, type `exit` first. Paste the last
lines of each step back in the chat.

**Before step 2:** not between 21:50 and 22:40 UTC (nightly reset). Close every demo.jakh.net tab and
make sure nobody is using the demo: R38's first run stopped at the speed guard because open browser
tabs were using the CPU.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}} init={{.HostConfig.Init}}" jakh-demo-r38-live jakh-pdf-r19
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r38-live running sha256:e928ad9f…`, `jakh-pdf-r19 running sha256:e928ad9f… init=true`;
the company list shows **"My Company"** and **"JAKH Contracting LLC"** (or already "Sandstone
Contracting LLC"); no active JAKH job; at least **3.5G** in the "Avail" column.

- If the list shows "Sandstone Fit-Out LLC", rename that company back to exactly **My Company** in
  Settings → Companies (signed in as administrator at demo.jakh.net) before step 2. R39 then renames it
  properly.
- R39 itself requires 3 GiB free when it starts (inherited guard). Recorded per-release sizes (cloud copy
  of R3x releases: image export about 0.47 GB, database about 0.25 GB, files about 0.15 GB) suggest
  about 2–2.5 GB used during the run and about 1 GB kept afterwards; these are estimates, not a VM
  measurement. 4.4 GB was free at 16:01 UTC, 3.2G after run 1. If less than 3.5G is free, run
  **step 1b** (in "Run 1 stopped" above) first.

### Step 2 — R39 (about 30 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r39-speed-names-2026-11-15
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_speed_names.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Speed and names update service: jakh-speed-names-<UTC time>`, then progress lines, including
`demo company names before R39: {...}` and `give the two demo companies their permanent fictional
names`. If Cloud Shell stops updating, the job continues on the VM; check it read-only with
`systemctl list-units --all "jakh-speed-names-*"` and `sudo journalctl -u "jakh-speed-names-*" -n 20`
over `gcloud compute ssh`.

A **good result** ends with exit 0 and a JSON block with `"passed": true`,
`"release": "jakh-demo-20261115-r39"`, `"nightly_restore_verified": true`,
`"daily_backup_restore_verified": true`, and inside `live_forms`: `"company_names_verification":
{"names": {"main_company": "Sandstone Fit-Out LLC", "sales_demo": "Sandstone Contracting LLC"}, …}` and
`"speed_review": {"reports_hub_queries": <fewer than the entries>, …}`.

If it stops, it prints `SPEED AND NAMES UPDATE STOPPED: <reason>` and puts R38 back (database as it
was, old names included). Paste the last lines; do not run it again before they are read.

### Step 3 — move the PDF service onto the R39 image (about 1 minute)

Only after step 2 passed. `jakh-pdf-r19` runs with `--init` on the R38 image; R39's process-group
cleanup reaches it only when it is recreated from the R39 image. The helper is the same one that passed
live at 14:34 UTC (`a9fcf59`). After R39, the app image differs from the PDF container's, so the helper
replaces it again (tested); the current container is kept stopped as
`jakh-pdf-r19-before-init-960430233c3a`.

First the plan (changes nothing but a stopped probe it removes again):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=a9fcf597e55e4aea500d97e4d56c0eaca4378aaf
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_pdf_service_init.sh" | bash -s -- "$JAKH_FIX_REF" --plan
)
```

Good plan: exit 0, `PDF_INIT_JSON:{"app":"jakh-demo-r39-live","app_release":39,…,"passed":true,"plan":true,"previous":{…"image":"sha256:e928ad9f…","init":true,…},"probe":"identical settings except --init",…,"would_keep":"jakh-pdf-r19-before-init-960430233c3a"}`.

Then the change, the same block without `--plan`:

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=a9fcf597e55e4aea500d97e4d56c0eaca4378aaf
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_pdf_service_init.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

Good: exit 0, `"changed":true`, `"current":{"image":"<R39 image>","init":true,…}`,
`"service_files_in_app_image":{…"reaps_as_pid1":true}`, `"checks":{"after_renders":{"zombies":0,…},"pid1":"/sbin/docker-init",…}`,
`"passed":true`. On any failure it puts the previous container back by itself.

### Step 4 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}} init={{.HostConfig.Init}}" jakh-demo-r39-live jakh-demo-r38-live jakh-pdf-r19
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    df -h / | tail -1
  '
```

Good: `jakh-demo-r39-live running <R39 image>`, `jakh-demo-r38-live exited` (kept for rollback),
`jakh-pdf-r19 running <the same R39 image> init=true`; companies **Sandstone Fit-Out LLC** and
**Sandstone Contracting LLC**; three `active`.

Then in the browser (signed in at demo.jakh.net): the company switcher and printed PDF headers show the
new names; Reports opens quickly; a lead's AI review panel in Arabic shows Arabic labels. Tomorrow
morning the names are still the new ones (the 22:00 UTC reset used R39's golden copy).

## Evidence (local synthetic targets only)

New synthetic cluster in the temporary worktree `JAKH-ERP/wt-r39` (PostgreSQL port 18761), full
160-module runtime installed from this tree, English and Arabic loaded. Not `nm1`, not live data.
Details and hashes: `verification.json`.

- **Native tests**, `native_staging.py test --modules jakh_core,jakh_designer,jakh_operations,jakh_ai` on a
  fresh database: all 13 JAKH test packages ran, **962 tests, 0 failures, 0 errors**.
- **Company names tool, natively** (same cluster, after the tests): the marks of a sales demo, a second
  company named "JAKH Contracting LLC", English and Arabic footers and company details naming the old
  companies, a child contact and a draft invoice on the first company, another company and a contact
  named "My Company". Dry run rolls back; the real run renamed both companies and their contacts,
  updated each language's footer separately, the invoice display name followed ("My Company, Site Office"
  → "Sandstone Fit-Out LLC, Site Office"), the other company and the look-alike contact stayed, the
  manifest label changed, the record was written; `verify` passed; the replay changed nothing; a hand
  rename without a record is accepted and recorded; "Sandstone Interiors LLC" and "JAKH Demo
  Contracting LLC" are refused; superuser is refused; the nightly reset's account export/apply keeps the
  new names. The first native run caught a real problem: an ORM write in one language also replaced
  the other language's footer text, and the tool's own comparison refused the step. Header texts are
  now updated in the stored translations together (as `expand_sales_demo.py` does for labels).
- **R39 acceptance check, natively** (the `SPEED_CHECK` code of the committed updater, run in an Odoo
  shell on the R39 database): versions installed; Reports hub **78 reports in 25 queries** on a second
  load (identical list); 88 AI review labels and values have Arabic text; PDF cleanup code present.
- **Portable:** release tree `14d71b0` **1,015 OK, 2 skipped** (Linux-only reaper test; website build
  test). All **21 frontend suites** pass. After the commit, every release test (149) passes against the
  committed bytes, including the new `test_public_speed_names.py` (exact parent, file delta, 461 → 463
  layers, parent and company prechecks, facts rewrite, names step, transport hashes) and
  `test_demo_company_names.py`. `test_pdf_service_init.py` gains the R38 → R39 image-change case.
- **Transport** `run_public_speed_names.sh`: 184 files pinned by SHA-256, R38's 170 (bytes unchanged
  except the seven R39 changes: `jakh_ai` manifest and Arabic catalogue, `jakh_core` manifest and
  `home.scss`, `jakh_operations` manifest, `release.py` (PDF `--init` recipe from `478a8a6`, not used by
  the overlay path) and `seed_sales_demo_plant.py`) plus the new runtime files, the names tool and the
  updater.
- The synthetic cluster and both temporary worktrees were removed afterwards.

- **Retry `a4aac1d`:** portable **1,025 OK, 2 skipped** (adds the composed-acceptance version test and nine
  cleanup tests); the speed/names and cleanup release tests pass against the committed bytes. Native, on a
  new synthetic cluster (`JAKH-ERP/wt-r39b`, port 18781, full runtime): R38's inherited AI check and R39's
  check run in sequence exactly as composed (only the image path `/opt/jakh-runtime/addons` and the
  canonical package name are mapped to the local engine and tree), with every top-level import of the
  R31–R37 part: passed. The R31–R37 parts themselves passed on the hosted copy in run 1.
- **Native suite on the retry tree `a4aac1d`** (new synthetic cluster `JAKH-ERP/wt-r39n`, port 18791, full
  runtime): `native_staging.py test --modules jakh_core,jakh_designer,jakh_operations,jakh_ai`, all 13 JAKH
  test packages ran, **962 tests, 0 failures, 0 errors, 0 skip notices** (`check_native_test_log`).

## Not claimed

No passed hosted rehearsal (run 1 stopped at the inherited pin, before R39's names step), no live run, no
browser check of R39. The cleanup command has not run on the VM; its time estimate is a guess. The speed figures are local query counts,
not page-load or capacity measurements. The VM disk need is an estimate. The live retained company id
and name pinned in R38's facts were not observed by this session (the step 1 check and R39's own
precheck show it).
