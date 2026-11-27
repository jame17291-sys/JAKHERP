# R42 — the R40 browser-check fixes and English day-first dates, on the live R41 — 17 November 2026

**LIVE since 17 November 2026, about 08:20 UTC — passed.** Owner run of `41b7ccd300143a0777cb1c79aceb266a9f39bcfd` passed (unit `jakh-ui-fixes-20261117T074913`, 07:49–about 08:20 UTC): release `jakh-demo-20261117-r42`, app `jakh-demo-r42-live`, image `sha256:4c56fc8bfeb0757c258b6caf6b486aaacb8c7313d72666fcc73cf81f8c56bcc9` (3 layers: R41 plus the two-layer build), receipt `public-r42-live-f378214334b9`, `passed: true`. Acceptance on the live data: 16 count phrases on 4 portal templates, card name direction, `<html lang>`, English `%d/%m/%Y` (example 17/11/2026; governed PDF `jakh_operations.cost_snapshot_document` period end 31/07/2026; purchase mail date 17/10/2026; readable-date bundles in web, frontend and public mail assets); task label filled on 13 of 13 projects (`{"en_US": "Tasks", "ar_001": "مهام"}`, other project columns compared strictly). 39 users' menus, demo phases, company names, portal grants preserved; native dashboard 205.75 ms vs R41 200.39 ms (limit 450.39); nightly golden `2026-11-17T081708Z` restore verified; daily backup verified; timers active. R41 kept stopped as rollback parent; R40 and R39 stopped; `jakh-pdf-r19` still on the R39 image. 12 GB free. Seen in the browser at about 08:22 UTC: `<html lang="en-US">` and English project dates "3 Mar"; portal counts, Arabic stage names, a date picker and a PDF not yet looked at by eye (browser pane hidden). [Live result](live-result-summary.json). **Do not rerun R42.**

_Prepared text follows (written before the run)._

R42 is the release that puts the fixes from `handover/r40-ui-findings-2026-11-16/README.md` live.

- Release commit: **`41b7ccd300143a0777cb1c79aceb266a9f39bcfd`**, branch `work/r42-ui-fixes-2026-11-17` (from
  `work/demo-readiness-2026-11-14` at `6407632`, with `work/r40-ui-findings-2026-11-16` at `eaad2db` merged).
- Parent: only the exact live R41 — app `jakh-demo-r41-live`, image
  `sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823` (1 image layer), receipt folder
  `public-r41-live-e072c5b93d87`, source `907f5b8721954d150a52fd616da1e6acc309a8be`, release `jakh-demo-20261116-r41`.
  Anything else is refused before anything changes.
- New app `jakh-demo-r42-live`, release `jakh-demo-20261117-r42`, receipt folder `public-r42-live-<id>`, service unit
  `jakh-ui-fixes-<UTC time>`. R41 stays stopped as the rollback parent.
- Owner command: `deploy/release/run_public_ui_fixes.sh` from Google Cloud Shell (step 2).

## What people will see after R42

| # | Before (live R40/R41) | After R42 |
|---|---|---|
| 1 | Portal counts "1 submittals", "1 NCRs", "1 days late"; Arabic "1 طلبات اعتماد" | "1 submittal", "1 NCR to verify", "1 day late"; Arabic "طلب اعتماد واحد", "طلبا استيضاح", "3 طلبات اعتماد", "متأخر يومين" |
| 2 | Arabic project cards show "3 Tasks" | "3 مهام" |
| 3 | Task stage columns in English on Arabic screens | جديد · قيد التنفيذ · منجز · تم الإلغاء (and the demo's "To plan" / "In progress"; people's personal to-do stages still named exactly "Done" or "Cancelled" get the same Arabic) |
| 4 | A long English project name on an Arabic card loses its start | it keeps its start and is shortened at its end |
| 5 | English dates 11/17/2026 and "Nov 13" | **17/11/2026** and **"13 Nov"** everywhere in English: screens, date pickers, portal pages, PDFs, emails (owner decisions, 16–17 November) |
| 6 | `<html lang>` empty | `en-US` / `ar-001` |

Versions: jakh_branding 20.0.1.20.1 → **20.0.1.20.2**, jakh_core 20.0.2.30.4 → **20.0.2.31.0** (new upgrade step),
jakh_portal 20.0.3.0.4 → **20.0.3.0.5**. 18 runtime files, 6 of them new. No access rule, menu or setting of anyone's
changes; no record is renamed except the default task label and stage wording described below.

## How R42 works

New files: `deploy/release/update_public_ui_fixes.py` (the controller), `deploy/release/run_public_ui_fixes.sh` (the
pinned Cloud Shell command), `tests/test_public_ui_fixes.py`, `tests/native_r42_rehearsal.py` (the native rehearsal
tool used for the evidence below).

1. **Chain on R41**, as R41's hand-over asked: `import update_public_flat_base as R41`; R41's recipe is R40's recipe
   (itself the R39…R31 controller) with every gate: exact parent, rehearsal on a cold private copy, original
   business values, Studio fields/views, users and menus preserved, every demo phase replayed and required to
   change nothing (R31 replay and customer probe, R39's company names, R40's warehouse names and portal grants),
   the inherited R31…R41 acceptance checks, a cloud-verified rollback checkpoint, the same steps on live data,
   startup facts that follow the demo company names, governed PDFs in English and Arabic, the speed guard, a new
   nightly golden with its restore rehearsed, and the daily backup verified.
2. **Two-layer build again**: `U.build_overlay = R41.COMPACT_BUILD` (R41 replaced the build only for its own run).
   R42 builds FROM the one-layer R41 image and must come out with exactly 3 layers.
3. **Inherited pins rewritten** (the lesson from R39's first hosted run): R39's `r39_expected` and R40's
   `r40_expected` now name R42's versions of jakh_core, jakh_portal and jakh_branding; R41's runtime check now looks
   under R42's overlay (`sourceOverlays[-2]` is R40's runtime) and expects the tools from R42's own commit. R39's
   guard refuses any other stale version literal before anything happens.
4. **One narrow exception to the strict business comparison.** The release compares every column of the protected
   tables before and after the module upgrade; `project_project` is one of them, and the new jakh_core upgrade step
   writes the task label of existing projects (`label_tasks`, plus that row's `write_uid`/`write_date`). Without an
   exception R42 would stop in its rehearsal (proved natively: the unchanged comparison reports `project_project`).
   R42 takes exactly those three columns out of the strict hash and checks them itself around the upgrade: a label
   may change only from default wording ("Tasks", "مهام", "المهام") to that wording plus
   `{"en_US": "Tasks", "ar_001": "مهام"}`, written by the upgrade superuser at a later time; every other project
   keeps its label, `write_uid` and `write_date`; no project may appear or disappear. Every other column of every
   protected table, including the rest of `project_project`, is still compared exactly. Task stages are not a
   protected table; their Arabic wording is checked by R42's acceptance (below).
5. **R42's own acceptance** (read-only on the rehearsal copy and again on the live database, then rolled back):
   - the three versions installed, and R42's overlay sitting on R40's runtime of the R41 image with exactly R42's
     18 files;
   - 16 portal count phrases in English and Arabic (one, two, few, many, zero) and the four portal templates using
     them (no fixed "submittals ·" or "days late" left), in both languages;
   - the Arabic task label "مهام" and stage words in the catalogue; every project label and every task stage that is
     still default wording carries both languages' wording (typed text is counted, never checked or changed);
   - the project card name has `dir="auto"`; `web.layout` sets `<html lang>`;
   - English dates day first: the English (and Arabic) date format `%d/%m/%Y`; 17 November 2026 formats as
     17/11/2026 in English and Arabic and through the report/portal date converter; the "13 Nov" locale mapping is in
     the staff, portal and public bundles; **a governed PDF** (the month-end cost history,
     `jakh_operations.cost_snapshot_document`, of an existing cost snapshot) prints its period end day first and not
     month first; **a mail date**: the purchase "order confirmed" email template, rendered in English for an existing
     confirmed order, prints the receipt date day first.
6. **Demo phase**: R40's (R41 added none) unchanged, then R42 requires its acceptance and the task-label check to have
   run, and records the task-label summary in the result.

Guards kept or added: exact R41 pins (app, image, receipt, source, release, 1 image layer); R40 (R41's rollback parent)
and R39 must be stopped with their own images if present; both demo companies named **Sandstone Fit-Out LLC** (1) and
**Sandstone Contracting LLC** (2) and company 1 matching R41's startup facts — otherwise it refuses before anything
stops; the reset lock, "target release already exists", active-job refusal; **refused between 21:00 and 22:40 UTC**;
at least 3 GiB recovery headroom; a systemd unit that survives a Cloud Shell disconnect.

The 68 tool files R41 sent are byte-identical; R42 adds its 18 addon files and its controller (87 files, each
SHA-256 checked on the VM before anything runs).

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on the Mac (not in
the Claude app's terminal either). Type `exit` first if still logged in to the VM. **Not between 21:00 and 22:40 UTC**
(01:00–02:40 Dubai). Best right after the nightly reset (from 22:45 UTC) or in the UTC morning: R42 replays R40's
portal demo check, which expects the consultant's two RFIs, one submittal and one NCR still waiting, as the nightly
reset leaves them. Close every demo.jakh.net tab during step 2. Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R41 image layers: {{len .RootFS.Layers}}" sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT code, date_format FROM res_lang WHERE active ORDER BY code"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT label_tasks::text, count(*) FROM project_project GROUP BY 1 ORDER BY 2 DESC"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good:
- `/jakh-demo-r41-live running sha256:60e93816…`, `/jakh-demo-r40-live exited sha256:0b0533b9…`,
  `/jakh-demo-r39-live exited sha256:49d26038…`, `/jakh-pdf-r19 running …`;
- `R41 image layers: 1`;
- `1|Sandstone Fit-Out LLC` and `2|Sandstone Contracting LLC`;
- `ar_001|%d/%m/%Y` and `en_US|%m/%d/%Y` (English is still month first before R42);
- task labels such as `{"en_US": "Tasks"}|<number>` (any typed label is fine: R42 leaves it as it is);
- no active JAKH job; at least **4G** available on `/`; the time is not between 21:00 and 22:40 UTC.

If anything differs (for example R40 running, or a company with another name), do not run step 2: paste it and ask first.

### Step 2 — R42 (about 30–45 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=41b7ccd300143a0777cb1c79aceb266a9f39bcfd
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r42-ui-fixes-2026-11-17
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_ui_fixes.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `sha256sum` `OK` lines for the 87 files, `UI fixes update service: jakh-ui-fixes-<UTC time>`, then progress
lines, in this order:

1. `form/navigation release journal …/public-r42-live-<id>`
2. `R42 parent: exact live R41 (1 image layer); jakh-demo-r39-live stopped, jakh-demo-r40-live stopped; demo company names {"main_company": "Sandstone Fit-Out LLC", "sales_demo": "Sandstone Contracting LLC"}`
3. `build verified reviewed form/sidebar overlay without downloading or changing services` (the two-layer build;
   nothing live changes up to here)
4. `briefly pause demo for a matched private rehearsal copy, then restart the accepted parent`
5. `upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms`
6. `existing menu actions preserved for … internal users`, then R40's demo lines (`prepare additive demo phase …`,
   `give the two demo companies their permanent fictional names …`, `portal demo grants and the consultant registers …`)
7. `rehearsal passed; take a fresh cloud-verified final rollback checkpoint`, the same steps on the live data, and
   `create matching updated nightly golden and rehearse its restore on the disposable copy`.

If Cloud Shell stops updating, the job continues; check read-only with `systemctl list-units --all "jakh-ui-fixes-*"` and
`sudo journalctl -u "jakh-ui-fixes-*" -n 20` over `gcloud compute ssh`. Do not start it again.

A **good result** ends with exit 0 and a JSON block with `"passed": true`, `"release": "jakh-demo-20261117-r42"`,
`"nightly_restore_verified": true`, `"daily_backup_restore_verified": true`, `"timers_active": true`; inside
`live_forms`:
- `"task_label_upgrade"` with `"labels_filled"` (the projects whose label was still "Tasks"), `"unchanged"` and
  `"other_project_columns_compared_strictly": true`;
- `"acceptance"` → `"ui_fixes"` with `"versions"` (the three above), `"english_dates"` → `"governed_pdf"` →
  `"period_end"` like `"31/10/2026"` and `"mail"` → `"date"` day first, `"html_lang": true`, `"card_name_direction": true`;
- `"acceptance"` → `"flat_base"` with `"runtime_release": "jakh-demo-20261115-r40"` (the runtime under R42's overlay);
- `"company_names_verification"` with `"left_unchanged": {"contacts": 0, "warehouses": 0}`;
- `"portal_grants_verification"` with `"consultant_court": {"ncr": 1, "rfi": 2, "submittal": 1}`.

If it stops it prints `UI FIXES UPDATE STOPPED: <reason>`. A stop up to line 3 changed nothing live; a stop during the
rehearsal (lines 4–6) only paused the demo briefly and restarted R41. A later stop puts R41 back automatically (the
inherited rollback). Paste the last lines; do not run it again before they are read.

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r42-live jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R42 image layers: {{len .RootFS.Layers}}" "$(sudo docker inspect -f "{{.Image}}" jakh-demo-r42-live)"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT code, date_format FROM res_lang WHERE active ORDER BY code"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT label_tasks::text, count(*) FROM project_project GROUP BY 1 ORDER BY 2 DESC"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r42-live running` with a new image, `jakh-demo-r41-live exited` (rollback parent),
`jakh-demo-r40-live exited`, `jakh-demo-r39-live exited`, `jakh-pdf-r19 running`; `R42 image layers: 3`; three
`active`; `ar_001|%d/%m/%Y` and **`en_US|%d/%m/%Y`**; the default labels now
`{"en_US": "Tasks", "ar_001": "مهام"}` (typed labels unchanged).

Then in the browser at demo.jakh.net (Claude can do this part): in English and Arabic, the consultant's **My court**
line and a consultant project page, an RFI with a late due date, the Projects board (task label, stage columns, the
long English Crescent Tower name on the Arabic board), a list and a form date, a date picker, a read-only form date
("13 Nov"), one English PDF (invoice or certificate) and `document.documentElement.lang`; no "Odoo" anywhere.

Nothing else is needed afterwards: R42 takes the new nightly golden itself, so the 22:00 UTC reset keeps the Arabic
wording and day-first dates. Do not change the English date format by hand on the live demo.

## Disk

R42 builds two small layers on R41 (a few MB) and exports the runtime image to the private receipt folder and the
bucket, as every release since R19 does. It needs the inherited 3 GiB headroom; R41 left about 13 GB free.

## Evidence (laptop; no Docker here)

See `verification.json`. In short:
- **Native upgrade rehearsal** on a new synthetic cluster installed with the live R41 addons (detached `6407632`),
  seeded like the live demo (English-only "Tasks" labels, a project created in Arabic, a typed "Activities" label,
  an archived project, default and typed stages, a month-end cost history, a confirmed purchase order), then the
  release's own checks around the same module upgrade the release runs (`-u` all 13 JAKH addons
  `--i18n-overwrite`, R42 addons): the jakh_core upgrade step ran (20.0.2.30.4 → 20.0.2.31.0); R42's task-label check
  passed (4 default labels filled, the typed one unchanged); every other protected business value, Studio fields and
  views, users, native audit stamps, every internal user's menus and the bilingual forms check passed; and the
  **unchanged strict comparison refused `project_project`** — the reason for the exception.
- **Full composed acceptance R31…R42 natively, as composed**, on that upgraded database (only the image paths and the
  `jakh_erp` package name mapped): passed. R42's part: 16 count phrases, 4 portal templates, 4 project labels and 23
  stages with both languages' wording (1 and 17 typed left alone), card name direction, `<html lang>`, English date
  format, the governed month-end PDF printing `31/10/2026`, the purchase mail printing `23/11/2026`, the "13 Nov"
  mapping in three bundles.
- **Native tests** on a second new synthetic cluster (full 160-module runtime, R42 code): **989 JAKH tests, 0 failed,
  0 errors**.
- **Portable**: 1,112 tests OK, 4 skipped (with the native source and RTL compiler set), including
  `tests/test_public_ui_fixes.py` (10 tests, mutation-checked: dropping the two-layer restore, the comparison
  wrappers, the label rule or the R40 pin rewrite each fails it). **Frontend**: 24 of 24 suites.
- Repository still private (both remotes answer 404); publication check `ok`.

## Only the hosted run can prove

- the first two-layer build FROM the one-layer R41 image on Docker 29.9.1 with the containerd image store, and the
  3-layer result;
- the module upgrade and the task-label check on the real demo data (how many labels and stages get Arabic), and
  every inherited preservation check there;
- the replays of every demo phase after the upgrade (R31 replay, customer probe, company names, portal grants), which
  the laptop cannot seed from scratch (known issue in the R40 hand-over);
- governed PDFs through the real PDF service (`jakh-pdf-r19`, R39 image), the speed guard, the golden restore, the
  daily backup, the live cut-over, and the browser recheck.
