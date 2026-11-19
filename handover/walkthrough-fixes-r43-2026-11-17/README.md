# R43 — the demo walkthrough fixes of 17 November 2026, on the live R42

**LIVE since 17 November 2026, about 13:40 UTC — passed.** Owner run of `213a3960bb338705d7cac0815c340190ee105593` (unit `jakh-walkthrough-fixes-20261117T130624`, from 13:06:24 UTC): release `jakh-demo-20261117-r43`, app `jakh-demo-r43-live`, image `sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c`, receipt `public-r43-live-5f788cf5b093`, `passed: true`, nightly golden `2026-11-17T133621Z` restored and daily backup verified, timers active. R42 is stopped as the rollback parent. The first nightly reset on R43 passed at 22:03 UTC. Browser checks on 18 November confirmed the fixes in English and Arabic; P00057 (already billed) keeps no VAT and its '[SHOW-W01]' line text. [Live result](live-result-summary.json).

_Prepared text follows (written before the run)._

**Prepared and tested; at the time, R42 was live.** R43 puts right what the signed-in walkthrough of
`handover/demo-walkthrough-2026-11-17/README.md` found (findings by number below).

- Release commit: **`213a3960bb338705d7cac0815c340190ee105593`**, branch `work/r43-demo-fixes-2026-11-17` (from `work/demo-readiness-2026-11-14`
  at `90fb26c`, which carries the live R42).
- Parent: only the exact live R42 — app `jakh-demo-r42-live`, image
  `sha256:4c56fc8bfeb0757c258b6caf6b486aaacb8c7313d72666fcc73cf81f8c56bcc9` (3 image layers), receipt folder
  `public-r42-live-f378214334b9`, source `41b7ccd300143a0777cb1c79aceb266a9f39bcfd`, release `jakh-demo-20261117-r42`.
  Anything else is refused before anything changes.
- New app `jakh-demo-r43-live`, release `jakh-demo-20261117-r43`, receipt folder `public-r43-live-<id>`, service unit
  `jakh-walkthrough-fixes-<UTC time>`. R42 stays stopped as the rollback parent.
- Owner command: `deploy/release/run_public_walkthrough_fixes.sh` from Google Cloud Shell (step 2).

## What people will see after R43

| # | Before (live R42) | After R43 |
|---|---|---|
| 1 | Tender clarification "Question" shows `<p>Confirm the air/water-test standard…</p>` | the text only; markup typed or imported later is kept as text too |
| 2 | 39 of 41 certificates "Draft invoice created" although their invoices are posted and paid | status follows the invoice: Draft invoice, Invoice posted, Partly paid, **Paid**, Credited (Arabic: مدفوعة …); the stored state reads "Invoiced" (مفوترة) |
| 3 | Reports → C01 CVR opens as an empty form, CPI/SPI "Undefined", title "Project cost & forecast ·" | opens on the project with the latest cost facts with its figures; "Not enough data" (البيانات غير كافية) instead of "Undefined" (also on the dashboard and in XLSX) |
| 4 | Marina Gate task deadlines 12–18 Nov already past; nothing moves; "14 Nov 4:00 AM" | open dates brought up to date (one week on 17–23 Nov) and moved forward every week by the nightly reset; expected arrivals at 08:00 Dubai |
| 5 | 0.213600, 1.000000, 0.000000; lump-sum lines with a direct unit cost of 0.000000 | 0.2136, 1.00, 0.00; summary and share-of-parent BOQ lines show no direct unit cost |
| 6 | "Demo · Project Manager" as project manager, task assignee, estimate PM | named fictional colleagues (Omar Farouk, Yousef Hamdan, …) |
| 7 | Switching tab while an invoice opens: "Something went wrong"; English body on Arabic screens | no crash (the form waits until it has a record); the box's text is JAKH's own, with Arabic |
| 8 | Message times "Nov 14, 4:07 PM" | "14 Nov, 4:07 PM" |
| 9 | "1 Tasks" / "1 مهام" | "1 Task" / "مهمة واحدة" (two: "مهمتان", three: "3 مهام", eleven: "11 مهمة") |
| 10 | P00057 without VAT (8,400 = untaxed); "Gulf Readymix Concrete" supplies windows; "[SHOW-W01]" | 5% VAT on every order line not yet billed (P00057: 8,400 + 420 = 8,820); the supplier is "Gulf Building Supplies Trading"; no SHOW- codes on products or WBS lines |
| 11 | "Acknowledge native credit", "native accounting permissions", "Native employee claims…" | "Acknowledge credit note", "the usual accounting permissions and checks", "Employee expense claims…" (24 texts, with their Arabic) |
| 12 | "Customers" and "Products" twice under Sales & Quotations | each page once; a second page of the same name shows where it sits ("Products · Reporting") |
| 14 | Tender form: pipeline stage "New" next to status "Estimating" | a tender shows its tender status at the top; the pipeline stage is in the Tender tab |

Versions: jakh_branding 20.0.1.21.0, jakh_core 20.0.2.32.0, jakh_designer 20.0.1.2.2, jakh_estimate **20.0.2.9.0**
(upgrade step: clarifications to plain text), jakh_operations 20.0.6.26.0, jakh_portal 20.0.3.0.6,
jakh_resources 20.0.1.21.2. 68 runtime files, 3 new. No access rule, menu or setting changes.

### Left out, and why

- **13** (a Subcontracts menu entry for the agreements): a new menu changes every permitted user's menu set, and the
  inherited release check compares each internal user's menus exactly (`compare_menu_scopes`); it would need its
  own reviewed exception. Not small and safe; a follow-up.
- **15** (negative "Days to Order" KPI), **16** ("(Demo)" in some partner names), **18** (tender register width at
  1,000 px): not in R43's brief.
- **17** (report numbering gaps): K04, F04 and P03 exist; the hub hides reports a person cannot open, so the gaps are
  per person. Renumbering would break references in guides and tests. Left as it is.
- Billed purchase orders keep the taxes their posted bills have (accounting is never rewritten); only lines not yet
  billed get VAT. Planned activities assigned to View-as accounts stay theirs (the persona's own to-dos).
- The View-as accounts keep their designation names ("Demo · Project Manager"); they are no longer named in
  business records, so "My tasks" of a View-as persona is empty for the seeded projects.

## How R43 works

New files: `deploy/release/update_public_walkthrough_fixes.py` (controller), `deploy/release/run_public_walkthrough_fixes.sh`
(pinned Cloud Shell command), `scripts/demo_walkthrough_fixes.py` (the demo phase), `tests/test_public_walkthrough_fixes.py`,
`tests/test_demo_walkthrough_fixes.py`, `tests/native_r43_rehearsal.py` (native rehearsal tool), native tests in
jakh_branding, jakh_core, jakh_estimate and jakh_operations.

1. **Chain on R42** (`import update_public_ui_fixes as R42`): R42's recipe is R41's, R40's and the R39…R31 controller with
   every gate (exact parent, rehearsal on a cold private copy, original business values, Studio fields/views, users and
   every internal user's menus preserved, every demo phase replayed and required to change nothing, inherited
   acceptance, cloud-verified rollback checkpoint, same steps on the live data, startup facts following the company
   names, governed PDFs EN/AR, speed guard, new nightly golden with its restore rehearsed, daily backup verified).
2. **Two image layers** on R42's three (`U.build_overlay = R41.COMPACT_BUILD`): R43 must come out with 5 layers.
3. **Inherited pins rewritten**: R39's `r39_expected`, R40's `r40_expected` and R42's `r42_expected` name R43's
   versions; R42's runtime check reads `sourceOverlays[-2]` (R43's overlay on top) and R41's `[-3]` (R40's runtime).
   R39's guard (`require_current_pins`) refuses any stale version literal before anything happens.
4. **No new exception to the strict business comparison.** R42's task-label comparison stays installed and now
   requires that no label changes. R43's only upgrade step writes `jakh_tender_clarification` (not a protected table).
5. **R43's own acceptance** (read-only, on the rehearsal copy and again on the live data, rolled back): versions and
   overlay; no clarification with markup; every invoiced certificate's status equal to its invoice's; "Invoiced" /
   "مفوترة"; the CVR opens on a project with cost facts and previews lines, no "Undefined"; display digits; the guard,
   error box, chatter dates and area links in the staff bundle and the error box's Arabic; task count phrases and the
   card; no "native" on the certificate's buttons and alerts or in report texts; the tender status at the top; an
   expected arrival at 08:00 where the owner works; every kind of open date found by the demonstration calendar.
6. **Demo phase** (after R40's phase and every replay, R41–R42 added none): R43's
   `scripts/demo_walkthrough_fixes.py` as the platform owner, never superuser, offline, no mail — named colleagues
   (`staff.<designation>`, through Users & Access, no email, no password, no invitation) take the View-as accounts'
   assignments (project manager, task assignees, estimate PM/estimator, tender owner and estimator, salesperson,
   buyer, RFI/submittal responsible, inspection responsible, document reviewer; never who approved, decided or
   posted anything); VAT on unbilled order lines; the supplier renamed; SHOW- codes cleared; midnight-UTC expected
   arrivals moved to 08:00 Dubai; the demonstration calendar anchored on **10 November 2026** (the day the open items
   were planned for) and brought up to date in whole weeks. Accounting and project-control rows are compared
   before and after: only the stored partner display name on that supplier's bills may change, to its new name. Then
   the read-only verification with a replay that must change nothing.
7. **Nightly reset**: unchanged on the VM. It already calls the ERP's `jakh.demo.reset._apply_state` after restoring
   the golden copy; from R43 that also moves the open dates by the whole weeks since the golden copy's anchor
   (`jakh.demo.calendar`, demonstration databases only, SQL so no chatter message or write date; a failure is
   reported and never stops the reset). The golden copy R43 takes carries the anchor.

Guards kept or added: exact R42 pins (app, image, receipt, source, release, 3 image layers); R41 (R42's rollback
parent), R40 and R39 stopped with their own images if present; both demo companies named **Sandstone Fit-Out LLC** (1)
and **Sandstone Contracting LLC** (2), company 1 matching R42's startup facts — otherwise it refuses before anything
stops; the reset lock, "target release already exists", active-job refusal; **refused between 21:00 and 22:40 UTC**;
at least 3 GiB recovery headroom; a systemd unit that survives a Cloud Shell disconnect. The command sends 148 files
(R42's 87, byte-identical where R43 does not change them, plus R43's), each SHA-256 checked on the VM.

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on the Mac (not in
the Claude app's terminal either). Type `exit` first if still logged in to the VM. **Not between 21:00 and 22:40 UTC**
(01:00–02:40 Dubai). Best right after the nightly reset (from 22:45 UTC) or in the UTC morning: R43 replays R40's
portal demo check, which expects the consultant's two RFIs, one submittal and one NCR still waiting, as the nightly
reset leaves them. Close every demo.jakh.net tab during step 2. Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r42-live jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R42 image layers: {{len .RootFS.Layers}}" sha256:4c56fc8bfeb0757c258b6caf6b486aaacb8c7313d72666fcc73cf81f8c56bcc9
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT latest_version FROM ir_module_module WHERE name = '"'"'jakh_core'"'"'"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT state, count(*) FROM jakh_payment_certificate GROUP BY 1 ORDER BY 1"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good:
- `/jakh-demo-r42-live running sha256:4c56fc8b…`, `/jakh-demo-r41-live exited sha256:60e93816…`,
  `/jakh-demo-r40-live exited sha256:0b0533b9…`, `/jakh-demo-r39-live exited sha256:49d26038…` (or "No such object"
  for an R39/R40 already retired), `/jakh-pdf-r19 running …`;
- `R42 image layers: 3`;
- `1|Sandstone Fit-Out LLC` and `2|Sandstone Contracting LLC`;
- `20.0.2.31.0`;
- certificate states such as `invoiced|39` (the count R43 will show as Paid / Invoice posted);
- no active JAKH job; at least **4G** available on `/`; the time is not between 21:00 and 22:40 UTC.

If anything differs (for example R41 running, or a company with another name), do not run step 2: paste it and ask first.

### Step 2 — R43 (about 30–45 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=213a3960bb338705d7cac0815c340190ee105593
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r43-demo-fixes-2026-11-17
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_walkthrough_fixes.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `sha256sum` `OK` lines for the 148 files, `Walkthrough fixes update service: jakh-walkthrough-fixes-<UTC time>`,
then progress lines, in this order:

1. `form/navigation release journal …/public-r43-live-<id>`
2. `R43 parent: exact live R42 (3 image layers); jakh-demo-r39-live stopped, jakh-demo-r40-live stopped, jakh-demo-r41-live stopped; demo company names {"main_company": "Sandstone Fit-Out LLC", "sales_demo": "Sandstone Contracting LLC"}`
3. `build verified reviewed form/sidebar overlay without downloading or changing services` (nothing live changes up to here)
4. `briefly pause demo for a matched private rehearsal copy, then restart the accepted parent`
5. `upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms`
6. `existing menu actions preserved for … internal users`, R40's demo lines (`prepare additive demo phase …`,
   `give the two demo companies their permanent fictional names …`, `portal demo grants and the consultant registers …`),
   then `demo walkthrough fixes: named colleagues, purchase VAT, supplier name, codes, times and the demonstration calendar`
7. `rehearsal passed; take a fresh cloud-verified final rollback checkpoint`, the same steps on the live data, and
   `create matching updated nightly golden and rehearse its restore on the disposable copy`.

If Cloud Shell stops updating, the job continues; check read-only with `systemctl list-units --all "jakh-walkthrough-fixes-*"`
and `sudo journalctl -u "jakh-walkthrough-fixes-*" -n 20` over `gcloud compute ssh`. Do not start it again.

A **good result** ends with exit 0 and a JSON block with `"passed": true`, `"release": "jakh-demo-20261117-r43"`,
`"nightly_restore_verified": true`, `"daily_backup_restore_verified": true`, `"timers_active": true`; inside `live_forms`:
- `"acceptance"` → `"walkthrough_fixes"` with the seven `"versions"` above, `"certificate_status"` (for example
  `{"paid": …, "invoice_posted": …}`), `"cvr"` with `"lines"` above 0, `"expected_arrival": "08:00"`,
  `"native_wording": false`;
- `"walkthrough_demo"` with `"accounting_and_project_facts_unchanged": true`, `"staff"` (the named colleagues),
  `"assignments_moved"`, `"purchase_vat"` → `"lines"`, `"vendor"` → `"renamed": true`, `"calendar"` → `"anchor"`;
- `"walkthrough_demo_verification"` with `"view_as_assignments_left": 0`, `"show_codes_left": 0`,
  `"unbilled_lines_without_vat": 0`, `"new_rows_created": 0`;
- `"task_label_check"` with `"labels_filled": 0`.

If it stops it prints `WALKTHROUGH FIXES UPDATE STOPPED: <reason>`. A stop up to line 3 changed nothing live; a stop
during the rehearsal (lines 4–6) only paused the demo briefly and restarted R42. A later stop puts R42 back
automatically (the inherited rollback). Paste the last lines; do not run it again before they are read.

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r43-live jakh-demo-r42-live jakh-demo-r41-live jakh-pdf-r19
    sudo docker image inspect -f "R43 image layers: {{len .RootFS.Layers}}" "$(sudo docker inspect -f "{{.Image}}" jakh-demo-r43-live)"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT value FROM ir_config_parameter WHERE key = '"'"'jakh_branding.demo_calendar'"'"'"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM project_project p JOIN res_users u ON u.id = p.user_id WHERE u.jakh_view_as_demo"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r43-live running` with a new image, `jakh-demo-r42-live exited` (rollback parent),
`jakh-demo-r41-live exited`, `jakh-pdf-r19 running`; `R43 image layers: 5`; three `active`; the calendar like
`{"anchor": "2026-11-17", "rolled_days": 7, …}`; `0` projects managed by a View-as account.

Then in the browser at demo.jakh.net (Claude can do this part): in English and Arabic, Commercial → Payment
certificates (status column), a certificate form, Reports → C01 Project cost & forecast, Projects (task counts),
Marina Gate tasks (assignee, deadline), purchase order P00057 (VAT, supplier, arrival time), the podium tender (status
at the top, clarification text), Sales & tenders area page, a message time in any chatter, and switching tab while an
invoice opens; no "Odoo" anywhere.

Nothing else is needed afterwards: the nightly reset keeps the dates current from R43's golden copy on.

## Evidence (laptop; no Docker here)

See `verification.json`. In short:
- **Native rehearsal** (`tests/native_r43_rehearsal.py`) on a **new synthetic cluster installed with the live R42 addons**
  (detached `41b7ccd`): seeded like the live demo (R42's seed plus a clarification saved with markup, a paid
  certificate, a View-as project manager on a project and task, an unbilled order without VAT from "Gulf Readymix
  Concrete" for SHOW-W01 at midnight, a SHOW-WIN WBS line, R42's label fill), then R43's recipe around the module
  upgrade (`-u` every release addon `--i18n-overwrite`): strict business values unchanged, R42's label comparison
  (0 filled), Studio/users/audit unchanged, every internal user's menus preserved, bilingual forms compiled; the
  clarification cleaned. Then the **full composed acceptance R31…R43 as composed** (image paths and package name
  mapped): passed. Then **R43's demo phase as the controller runs it** and its verification with replay: passed.
- **Native tests**: 1,007 JAKH tests on a second new synthetic cluster (full 160-module runtime, R43 code), 0 failed,
  0 errors (run twice), plus the demo-phase helper tests rerun alone after the last script change (9, 0 failed:
  renaming a supplier with a posted bill changes only that bill's stored display name).
- **Portable**: 1,122 tests OK, 4 skipped; **frontend**: 25 of 25 suites. Including the R43 controller tests
  (8 tests: parent pins, two layers, window/stopped apps/company names, composed version pins with the unrewritten
  composition refused, runtime checks one overlay down, read-only acceptance, demo-phase gating, transport hashes).
- **Browser** (local preview of the rehearsal database in a throwaway headless Chrome, EN and AR): certificate list
  "Paid"/"مدفوعة"; certificate "Invoiced"/"مفوترة", quantities "4.00"; "Acknowledge credit note"; CVR with project
  and "Not enough data"/"البيانات غير كافية"; tender status at the top, clarification as text; "1 Task"/"مهمة واحدة";
  order 8,400 + 420 = 8,820, "21 Nov, 8:00 AM", "Gulf Building Supplies Trading", no "[SHOW-W01]"; task assignee
  "Omar Farouk"; chatter time "14 Nov, 4:07 PM"; Arabic error box; area page with no repeated name.

## Only the hosted run can prove

- the two-layer build FROM the three-layer R42 image and the 5-layer result;
- the upgrade and every inherited preservation check on the real demo data, and the replays of every demo phase;
- R43's demo phase on the real data: how many colleagues, assignments, order lines and supplier bills (display name)
  it touches — the laptop cannot seed the full sales demo (known since R40);
- governed PDFs through the real PDF service, the speed guard, the golden restore, the daily backup, the cut-over,
  the first nightly reset with the calendar, and the browser recheck.
