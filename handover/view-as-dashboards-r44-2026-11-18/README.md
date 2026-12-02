# R44 — every View-as position shows its data on its dashboard (18 November 2026), on the live R43

**Prepared and tested, NOT deployed. R43 is live.** The owner: "make sure each 'view as' position has data to
display in their dashboard, I see many designations with no data to be displayed, showing 0 or nothing, fix that
in the next release".

- Release commit: **`9c4813c0c93a5bfebc0662dd0597fd3fa81dafd5`**, branch `work/r44-view-as-dashboards-2026-11-18` (from the R43 branch tip
  `cb6cf0d`, which carries the live R43).
- Parent: only the exact live R43 — app `jakh-demo-r43-live`, image
  `sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c` (5 image layers), receipt folder
  `public-r43-live-5f788cf5b093`, source `213a3960bb338705d7cac0815c340190ee105593`, release `jakh-demo-20261117-r43`.
  Anything else is refused before anything changes.
- New app `jakh-demo-r44-live`, release `jakh-demo-20261118-r44`, receipt folder `public-r44-live-<id>`, service unit
  `jakh-view-as-dashboards-<UTC time>`. R43 stays stopped as the rollback parent.
- Owner command: `deploy/release/run_public_view_as_dashboards.sh` from Google Cloud Shell (step 2).

## What was wrong (read-only survey of the live R43, 18 November 2026)

Every designation was opened through View as on demo.jakh.net (in-app browser, a new tab; English and Arabic read
through the page's own data calls, the persona's language never changed; "Return to admin" after each; no business
record changed). Five causes:

1. **Commercial Manager, Quantity Surveyor, Subcontract Manager: the dashboard did not load** — "You are not allowed
   to access 'Journal Entry'". The contract's retention and advance balances read the invoices' states as the reader,
   and these roles may not read journal entries. The same error hit the contract's *Cash and closeout* tab.
2. **Tendering Manager: everything 0** (open pipeline 0, new tenders 0, contracts won 0, win rate "Not enough data",
   pipeline chart empty); Estimator "Open opportunities 0". R43 gave the 11 tenders to the named colleague Yousef
   Hamdan, and the tendering roles see only their own tenders.
3. **Project Manager, Plant & Equipment Manager, Fleet Coordinator, Maintenance Technician, Workshop Supervisor
   opened in Sandstone Fit-Out LLC**, where the demonstration data is not: plant figures all 0 and gauges "Not enough
   data", the project manager's costs and certified revenue 0 on 2 projects. View as had refreshed these five while
   the administrator worked in that company, and the browser keeps the administrator's company selection.
4. **"This month" reads 0 on most dashboards** (1–18 November against 1–18 October): invoiced revenue, collections,
   certified and billed revenue, contracts won, estimates approved, earned and planned value, new joiners,
   maintenance completed, hours lost. The demo's invoices, certificates and progress are dated at month ends and its
   history never moves with the nightly reset.
5. **Portal home cards carried over from the previous account**: the client did not see its own "Construction
   projects" card, and later saw the consultant's and subcontractor's cards (Odoo caches the card counts in the
   browser session, which View as keeps).

## What R44 changes (owner decisions of 18 November 2026: View as opens the named colleague; the demo opens on 12 months)

- **Commercial dashboards load**: a contract's advance and retention balances are the contract's figures, computed
  from all its documents (jakh_operations 20.0.6.27.0). Also fixes the contract's *Cash and closeout* tab for them.
- **View as opens the designation's named colleague** (jakh_branding 20.0.1.22.0): Tendering Manager → Yousef Hamdan
  with his tenders, Project Manager → Omar Farouk with his projects and tasks, and so on for every designation.
  The banner still says "Viewing as Tendering Manager"; the name at the top right is the colleague's. Business
  records still never show "Demo · …" (walkthrough finding 6 stays fixed). A colleague is opened only if it is still
  the plain account R43 made: internal, active, that designation, login `staff.<designation>`, no email, no password,
  never a View-as, lead or administrator account. When a designation changes, View as refreshes the colleague's
  access through Users & Access and keeps its name.
- **View as opens on the account's own company** (where its data is) and **goes back to the administrator's company
  selection** on "Return to admin"; the portal home's cached cards of the previous account are dropped. A View-as
  account refreshed from another company keeps its default company.
- **A "12 months" period** on every dashboard (the last twelve months to today, compared with the twelve before). A
  demonstration database **opens on it** (jakh_core 20.0.2.33.0); Month, Quarter and Year stay one click away. Other
  databases still open on the month.
- **Arabic CVR**: the "Calculation basis" tab reads "أساس الاحتساب".
- **Task stages in both languages** (found by R44's own rehearsal): when R43's demo phase gave tasks to the named
  colleagues, the engine made each of them personal stages in English only ("Done", "Cancelled"), and R42's inherited
  acceptance refuses a default stage without its Arabic — so R44 would have stopped on the live copy. Stages with a default
  name now get both languages when they are created, and R44's upgrade step (jakh_core 20.0.2.33.0) fills the existing
  ones. Stages only: no project's task label is written.
- **Demo data** (R44's demo phase, `scripts/demo_view_as_dashboards.py`): the named colleagues recorded for View as;
  the View-as accounts' default company set back to Sandstone Contracting LLC (only the default, never their
  companies); "[SHOW-W01]" removed from the description of purchase order P00057's line (the order line only — the
  posted bill's lines are never touched).

## Before and after, position by position

"Before" is the live R43 as surveyed on 18 November (company 2 unless noted; the five positions marked open in
Sandstone Fit-Out LLC whenever the administrator's company is that one, which it is after signing in). "After" is R44 on
the rehearsal copy: a synthetic demo built the way the live one was (see Evidence), so the numbers differ from the live
ones; the live run's own verification reads every live dashboard the same way and refuses one without figures.
"Figures" counts headline figures that are not 0; each position's figures were also read in Arabic (same counts).

| Position | Before — live R43, 18 Nov (month to date) | After R44 — rehearsal copy (12 months), English and Arabic |
|---|---|---|
| Accountant | figures; invoiced revenue and collections 0 this month | Vikram Shah (Sandstone Contracting LLC): 6 figures, 2 gauges, 13 chart points, 2 reminders due |
| Accounts Payable Clerk | figures (supplier costs, payables, ageing) | Ravi Kumar (Sandstone Contracting LLC): 3 figures, 1 gauge, 1 chart point, 1 reminder due |
| Accounts Receivable Clerk | invoiced revenue and collections 0 this month; receivables shown | Aisha Rahman (Sandstone Contracting LLC): 3 figures, 1 gauge, 3 chart points, 1 reminder due |
| Chief Financial Officer (CFO) | figures; invoiced revenue and "certified to clients" 0 this month | Sara Haddad (Sandstone Contracting LLC): 9 figures, 3 gauges, 13 chart points, 6 reminders due |
| Commercial Manager | **error** "not allowed to access Journal Entry": no dashboard | David Morgan (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Construction Director | certified revenue and contracts won 0 this month; other figures shown | Khalid Al Mansoori (Sandstone Contracting LLC): 7 figures, 3 gauges, 24 chart points, 5 reminders due |
| Document Controller | figures | Maryam Siddiqui (Sandstone Contracting LLC): 3 figures, 1 gauge, 16 chart points, 1 reminder due; still 0: Reviews past due |
| Estimator | "Open opportunities" 0; estimates approved 0 this month | Anil Varghese (Sandstone Contracting LLC): 4 figures, 1 gauge, 3 chart points, 3 reminders due |
| Fleet Coordinator | **opens in Sandstone Fit-Out LLC**: every plant figure 0 (company 2: figures) | Rashid Al Nuaimi (Sandstone Contracting LLC): 6 figures, 2 gauges, 23 chart points, 5 reminders due |
| HR Manager | new joiners 0, time off 0 this month; headcount shown | Layla Hassan (Sandstone Contracting LLC): 5 figures, 2 gauges, 8 chart points, 4 reminders due; still 0: New joiners |
| Inventory Manager | figures | Hassan Ali (Sandstone Contracting LLC): 5 figures, 1 gauge, 24 chart points, 5 reminders due |
| Maintenance Technician | **opens in Sandstone Fit-Out LLC**: every plant figure 0 | Suresh Menon (Sandstone Contracting LLC): 4 figures, 2 gauges, 23 chart points, 4 reminders due |
| Planning Engineer | earned and planned value 0 this month; gauges shown | Lina Kassem (Sandstone Contracting LLC): 3 figures, 3 gauges, 36 chart points, 2 reminders due |
| Plant & Equipment Manager | **opens in Sandstone Fit-Out LLC**: every plant figure 0, gauges "Not enough data" | Samir Khoury (Sandstone Contracting LLC): 6 figures, 3 gauges, 23 chart points, 5 reminders due; still 0: Units on hire, Hire-ins past their last day, Requests waiting for sourcing |
| Procurement Officer | figures | Fatima Zahra (Sandstone Contracting LLC): 4 figures, 2 gauges, 12 chart points, 3 reminders due |
| Project Accountant | certified and billed revenue 0 this month | Huda Nasser (Sandstone Contracting LLC): 4 figures, no gauge, 24 chart points, 3 reminders due |
| Project Manager | **opens in Sandstone Fit-Out LLC**: costs, commitments, certified revenue 0, 2 projects | Omar Farouk (Sandstone Contracting LLC): 5 figures, 3 gauges, 36 chart points, 4 reminders due |
| Purchasing Manager | figures | Mohammed Saleh (Sandstone Contracting LLC): 4 figures, 2 gauges, 12 chart points, 3 reminders due |
| Quality & HSE Officer | figures | Grace Thomas (Sandstone Contracting LLC): 4 figures, 2 gauges, 4 chart points, 4 reminders due; still 0: Overdue actions |
| Quantity Surveyor | **error** "not allowed to access Journal Entry": no dashboard | Priya Nair (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Read-only Auditor | figures; "View as switches" 0 | Peter Collins (Sandstone Contracting LLC): 3 figures, no gauge, 1 chart point, 1 reminder due; still 0: View as switches |
| Site Engineer | figures; hours lost 0 this month | Ahmed Raza (Sandstone Contracting LLC): 4 figures, 1 gauge, 16 chart points, 4 reminders due |
| Storekeeper | figures | Joseph Mathew (Sandstone Contracting LLC): 4 figures, 1 gauge, 24 chart points, 5 reminders due |
| Subcontract Manager | **error** "not allowed to access Journal Entry": no dashboard | Tariq Aziz (Sandstone Contracting LLC): 6 figures, 2 gauges, 24 chart points, 6 reminders due |
| Technical Engineer | figures; hours lost 0 this month | Nadia Karim (Sandstone Contracting LLC): 4 figures, 1 gauge, 16 chart points, 4 reminders due |
| Tendering Manager | **everything 0**: pipeline, new tenders, contracts won, win rate "Not enough data", empty chart; "Open opportunities" 0 | Yousef Hamdan (Sandstone Contracting LLC): 4 figures, 2 gauges, 3 chart points, 4 reminders due |
| Timekeeper | two figures (attended and timesheet hours this month) | Imran Qureshi (Sandstone Contracting LLC): 2 figures, 2 gauges, 8 chart points, 2 reminders due |
| Workshop Supervisor | **opens in Sandstone Fit-Out LLC**: every plant figure 0 | Karthik Raman (Sandstone Contracting LLC): 4 figures, 2 gauges, 23 chart points, 4 reminders due |
| Owner (client) portal | portal home missed its own "Construction projects" card (cards cached from the previous account); 1 project | card counts are the client's own; 1 project |
| Consultant portal | court: 2 RFIs, 1 submittal, 1 NCR, 1 inspection (cards could show from another account) | own cards; 2 consultant memberships, court as before |
| Subcontractor portal | 1 subcontract (cards could show from another account) | own cards; 1 subcontract |
| Supplier portal | RFQ P00058, order P00057 ("[SHOW-W01]" on its line) | own cards; 2 orders; no "[SHOW-" on order lines |

### Left out, and why

- **HR Manager "New joiners" stays 0** for the last twelve months: the demo's last fictional hire is October 2025.
  Adding fictional employees with contracts touches HR history; not small and safe enough here. The HR dashboard has
  headcount, time off, attendance and timesheets.
- **Read-only Auditor "View as switches" reads 0 in Sandstone Contracting LLC**: a switch is recorded in the
  administrator's default company (Sandstone Fit-Out LLC). Changing where audit events are recorded was not in the brief.
- **Estimator: "Open opportunities" 0** in the overview: tenders belong to the Tendering Manager and the estimating
  roles see only their own; the estimator's role centre shows the estimates.
- **"Month", "Quarter" and "Year" still show what happened in that period**: on the demo the month to date stays 0
  until new business is posted; the dashboard simply opens on "12 months" there.
- **The demo's history ages**: its figures run from about December 2025 to November 2026. From late 2027 the twelve-month
  window holds little, and R44's verification (which later releases replay) would refuse a dashboard without figures.
  Refresh the demo history before then (like the portal grants, which end on 12 February 2027).
- **Employees still point to the View-as accounts** (each fictional employee's user is the View-as account, not the
  colleague), so the colleague's own "My time off / My expenses" are empty, and team approvals sit with the View-as
  accounts. Managers and HR seeing their team's data (contracts, time off, expenses, history, devices, assets) is the
  owner's separate question, followed in the main session; R44 does not change it.
- **On an Arabic page the View-as banner still names the designation in English** ("العرض بصفة Commercial Manager"; the
  dashboard's own title is Arabic). Pre-existing, outside the dashboards; a small follow-up.
- Only the personal stages "Done" and "Cancelled" get Arabic (the default stage words R42 covers); "Inbox", "Today",
  "This Week", "This Month" and "Later" still read in the person's language.

## How R44 works

New files: `deploy/release/update_public_view_as_dashboards.py` (controller), `deploy/release/run_public_view_as_dashboards.sh`
(pinned Cloud Shell command), `scripts/demo_view_as_dashboards.py` (the demo phase), `tests/test_public_view_as_dashboards.py`,
`tests/test_demo_view_as_dashboards.py`, `tests/native_r44_rehearsal.py` (native rehearsal tool), native tests in jakh_branding
(`test_view_as_dashboards.py`) and jakh_operations (`test_closeout_workflow.py`, `test_role_centre.py`).

1. **Chain on R43** (`import update_public_walkthrough_fixes as R43`): R43's recipe is R42's, R41's, R40's and the R39…R31
   controller with every gate (exact parent, rehearsal on a cold private copy, original business values, Studio
   fields/views, users and every internal user's menus preserved, every demo phase replayed and required to change
   nothing, inherited acceptance, cloud-verified rollback checkpoint, same steps on the live data, startup facts following
   the company names, governed PDFs EN/AR, speed guard, new nightly golden with its restore rehearsed, daily backup verified).
2. **Two image layers** on R43's five (`U.build_overlay = R41.COMPACT_BUILD`): R44 must come out with 7 layers.
3. **Inherited pins rewritten**: R39's `r39_expected`, R40's `r40_expected`, R42's `r42_expected` and R43's `r43_expected`
   name R44's versions; R43's runtime check reads `sourceOverlays[-2]`, R42's `[-3]` and R41's `[-4]` (R40's runtime).
   R39's guard (`require_current_pins`) refuses any stale version literal before anything happens.
4. **No new exception to the strict business comparison.** R44's only upgrade step (jakh_core 20.0.2.33.0) writes the
   names of task stages that still carry a default word (`project_task_type`, not a protected table); it never writes a
   project's task label. No data file, no access or menu change. R42's task-label comparison stays installed and
   requires that no label changes.
5. **R44's own acceptance** (read-only, on the rehearsal copy and again on the live data, rolled back): versions and overlay;
   the "12 months" period, its Arabic, and the demonstration database opening on it; View as able to open a named colleague,
   the switch setting the account's own company and dropping the portal card counts; the CVR tab in Arabic; **every user
   with a commercial designation reading its dashboard with the retention figure** (it refused before); **every designation's
   current View-as account reading its dashboard in English and Arabic** on its own company. Each account computes its own
   figures (nothing another account computed is reused).
6. **Demo phase** (after R40's phase and every replay; R43's phase replayed and required to find itself and change nothing):
   `scripts/demo_view_as_dashboards.py` as the platform owner, never superuser, offline, no mail — records the named
   colleagues (checked one by one), opens each through View as's own path, sets the View-as accounts' default company to the
   sales demo's, clears "[SHOW-…]" from order line descriptions; accounting and project-control rows compared before and
   after (no change allowed). Then the **read-only verification**: every available designation opens its colleague (or its
   View-as account) and that account's dashboard, on its own default company and the demonstration database's default
   period, **has figures in English and in Arabic** (at least one figure that is not 0, and a chart point or a gauge); every
   portal persona has its records (client and consultant projects, subcontracts, supplier orders); no order line opens with
   "[SHOW-"; a replay changes nothing. Any position without figures stops the release (on the copy, nothing live changed).
7. **Nightly reset**: unchanged. The golden copy R44 takes carries the recorded colleagues; the reset keeps every account as
   it is (names, companies, groups), and the demonstration calendar keeps rolling the open dates.

Guards kept or added: exact R43 pins (app, image, receipt, source, release, 5 image layers); R42 (R43's rollback parent),
R41, R40 and R39 stopped with their own images if present; both demo companies named **Sandstone Fit-Out LLC** (1) and
**Sandstone Contracting LLC** (2), company 1 matching R43's startup facts — otherwise it refuses before anything stops; the
reset lock, "target release already exists", active-job refusal; **refused between 21:00 and 22:40 UTC**; at least 3 GiB
recovery headroom; a systemd unit that survives a Cloud Shell disconnect. The command sends 154 files (R43's 148,
byte-identical where R44 does not change them, plus R44's controller and demo phase and four runtime files R43 did not
send), each SHA-256 checked on the VM.

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on the Mac (not in
the Claude app's terminal either). Type `exit` first if still logged in to the VM. **Not between 21:00 and 22:40 UTC**
(01:00–02:40 Dubai). Best right after the nightly reset (from 22:45 UTC) or in the UTC morning: R44 replays R40's portal
demo check, which expects the consultant's two RFIs, one submittal and one NCR still waiting, as the nightly reset leaves
them. Close every demo.jakh.net tab during step 2. Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r43-live jakh-demo-r42-live jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R43 image layers: {{len .RootFS.Layers}}" sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT latest_version FROM ir_module_module WHERE name = '"'"'jakh_core'"'"'"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM res_users WHERE login LIKE '"'"'staff.%'"'"' AND active"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good:
- `/jakh-demo-r43-live running sha256:28b6ac06…`, `/jakh-demo-r42-live exited sha256:4c56fc8b…`,
  `/jakh-demo-r41-live exited sha256:60e93816…`, `/jakh-demo-r40-live exited …`, `/jakh-demo-r39-live exited …` (or
  "No such object" for one already retired), `/jakh-pdf-r19 running …`;
- `R43 image layers: 5`;
- `1|Sandstone Fit-Out LLC` and `2|Sandstone Contracting LLC`;
- `20.0.2.32.0`;
- `28` (the named colleagues R43 made);
- no active JAKH job; at least **4G** available on `/`; the time is not between 21:00 and 22:40 UTC.

If anything differs (for example R42 running, or a company with another name), do not run step 2: paste it and ask first.

### Step 2 — R44 (about 30–45 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=9c4813c0c93a5bfebc0662dd0597fd3fa81dafd5
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r44-view-as-dashboards-2026-11-18
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_view_as_dashboards.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `sha256sum` `OK` lines for the 154 files, `View-as dashboards update service: jakh-view-as-dashboards-<UTC time>`,
then progress lines, in this order:

1. `form/navigation release journal …/public-r44-live-<id>`
2. `R44 parent: exact live R43 (5 image layers); jakh-demo-r39-live stopped, jakh-demo-r40-live stopped, jakh-demo-r41-live stopped, jakh-demo-r42-live stopped; demo company names {"main_company": "Sandstone Fit-Out LLC", "sales_demo": "Sandstone Contracting LLC"}`
3. `build verified reviewed form/sidebar overlay without downloading or changing services` (nothing live changes up to here)
4. `briefly pause demo for a matched private rehearsal copy, then restart the accepted parent`
5. `upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms`
6. `existing menu actions preserved for … internal users`, R40's demo lines (`prepare additive demo phase …`,
   `give the two demo companies their permanent fictional names …`, `portal demo grants and the consultant registers …`),
   `demo walkthrough fixes (R43) replayed: they must find themselves and change nothing`, then
   `View-as dashboards: named colleagues, their companies, order line codes; every dashboard read in English and Arabic`
7. `rehearsal passed; take a fresh cloud-verified final rollback checkpoint`, the same steps on the live data, and
   `create matching updated nightly golden and rehearse its restore on the disposable copy`.

If Cloud Shell stops updating, the job continues; check read-only with `systemctl list-units --all "jakh-view-as-dashboards-*"`
and `sudo journalctl -u "jakh-view-as-dashboards-*" -n 20` over `gcloud compute ssh`. Do not start it again.

A **good result** ends with exit 0 and a JSON block with `"passed": true`, `"release": "jakh-demo-20261118-r44"`,
`"nightly_restore_verified": true`, `"daily_backup_restore_verified": true`, `"timers_active": true`; inside `live_forms`:
- `"acceptance"` → `"view_as_dashboards"` with the three `"versions"` above, `"default_period": "twelve_months"`,
  `"commercial_readers"` (each with one retention figure), `"dashboards_loaded"` (one account per designation),
  `"cvr_tab_arabic": true`;
- `"walkthrough_demo_replay"` with `"already_present": true`;
- `"view_as_demo"` with `"accounting_and_project_facts_unchanged": true`, `"colleagues"` (28 expected), `"opens"`,
  `"persona_default_company"`, `"order_lines_cleared"`;
- `"view_as_demo_verification"` with `"dashboards_without_figures": 0`, a `"dashboards"` row for every designation
  (`kpis`, `chart_points`, `gauges` above 0 in `en_US` and `ar_001`), `"portals"` all above 0, `"show_order_lines_left": 0`,
  `"new_rows_created": 0`;
- `"task_label_check"` with `"labels_filled": 0`.

If it stops it prints `VIEW-AS DASHBOARDS UPDATE STOPPED: <reason>`. A stop up to line 3 changed nothing live; a stop
during the rehearsal (lines 4–6) only paused the demo briefly and restarted R43. A later stop puts R43 back
automatically (the inherited rollback). Paste the last lines; do not run it again before they are read.

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r44-live jakh-demo-r43-live jakh-demo-r42-live jakh-pdf-r19
    sudo docker image inspect -f "R44 image layers: {{len .RootFS.Layers}}" "$(sudo docker inspect -f "{{.Image}}" jakh-demo-r44-live)"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM json_object_keys((SELECT value FROM ir_config_parameter WHERE key = '"'"'jakh_branding.view_as_colleagues'"'"')::json)"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT count(*) FROM res_users WHERE jakh_view_as_demo AND NOT share AND company_id <> 2"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT latest_version FROM ir_module_module WHERE name = '"'"'jakh_core'"'"'"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r44-live running` with a new image, `jakh-demo-r43-live exited` (rollback parent),
`jakh-demo-r42-live exited`, `jakh-pdf-r19 running`; `R44 image layers: 7`; three `active`; `28` colleagues recorded;
`0` View-as accounts outside Sandstone Contracting LLC; `20.0.2.33.0`.

Then in the browser at demo.jakh.net (Claude can do this part): View as every designation, English and Arabic: the dashboard
opens on "12 months" with figures (Tendering Manager: open pipeline, new tenders, contracts won; Commercial Manager, Quantity
Surveyor, Subcontract Manager: no error, retention held; Plant & Equipment Manager and Project Manager on Sandstone
Contracting LLC); the client portal home shows "Construction projects"; "Return to admin" brings back the administrator's
company; the Arabic CVR tab; P00057's line without "[SHOW-W01]"; no "Odoo" anywhere.

Nothing else is needed afterwards: the nightly reset keeps everything from R44's golden copy on.

## Evidence (laptop; no Docker here)

See `verification.json`. In short:
- **Live survey (read-only, 18 November 2026)** of every designation and the four portal personas through View as on
  demo.jakh.net, English and Arabic: the five causes above. No business record changed; "Return to admin" after each.
- **Native rehearsal** (`tests/native_r44_rehearsal.py`) on a **new synthetic cluster installed with the live R43 addons**
  (detached `213a396`), seeded the way the live demo was built: the sales demo seed, its expansion, showcase and seven
  readiness phases, R39/R40's company names and portal grants (R31's report coverage fails on a fresh seed, known since
  R40), then what the live data has: the five View-as accounts made or refreshed from Sandstone Fit-Out LLC, a
  "[SHOW-W01]" order line, R42's label fill and R43's demo phase (28 named colleagues). **Before** R44 the rehearsal copy
  showed exactly the live failures: the three commercial dashboards refused, Tendering Manager all 0, five positions in
  Sandstone Fit-Out LLC with every figure 0. Then R44's recipe around the module upgrade (`-u` every release addon
  `--i18n-overwrite`): strict business values unchanged (36 tables), R42's label comparison (11 projects, 0 filled),
  Studio/users/audit unchanged, every internal user's menus preserved (58), bilingual forms compiled, 0 log errors. Then the
  **full composed acceptance R31…R44**: passed (default period "twelve_months", six commercial readers each with the
  retention figure, 28 dashboards loaded in both languages, CVR tab in Arabic). Then **R43's demo phase replayed** (found
  itself, changed nothing) and **R44's demo phase** as the controller runs it: 28 colleagues recorded, five default
  companies moved, two "[SHOW-" order lines cleared, accounting and project-control rows unchanged, no mail; its
  verification: **0 dashboards without figures** (all 28 in English and Arabic), portals client 1, consultant 2,
  subcontractor 1, supplier 2, replay unchanged. The first rehearsal runs also found, and R44 now fixes, the English-only
  personal stages (R42's inherited acceptance would have stopped R44 on the live copy).
- **Browser** (the upgraded rehearsal database served locally, a throwaway headless Chrome, a temporary synthetic
  administrator working in Sandstone Fit-Out LLC, removed afterwards): View as each of the 28 designations opened its named
  colleague in Sandstone Contracting LLC, the dashboard on "12 months" / "12 شهرًا" with figures and a chart in English and
  Arabic, no error, no "Odoo", back to the administrator; the portal homes showed each persona's own cards (client:
  "Construction projects", no "Subcontracts"); the administrator's company cookie was the same before and after.
- **Native tests**: 1,017 JAKH tests on a new synthetic cluster (full 160-module runtime, R44 code), 0 failed, 0 errors;
  run on a brand-new cluster at the release commit. New: jakh_branding `test_view_as_dashboards` (6: the colleague opened on its own company and back, the
  portal card cache dropped, only a plain colleague opened, a changed designation refreshes it keeping its name, a
  refreshed View-as account keeps its company, the demonstration default period, the demo-phase helpers), jakh_operations
  `test_closeout_workflow` (commercial readers see the cash balances and the retention figure without journal-entry
  access) and `test_role_centre` (twelve months against the twelve before, month stays the default elsewhere, every
  designation's role centre on twelve months), jakh_core `test_project_language` (personal stages in both languages, the
  20.0.2.33.0 step fills stages and never a project label).
- **Portable**: 1,132 tests OK, 4 skipped; **frontend**: 25 of 25 suites (the dashboard's first load takes the server's
  default period). Including the R44 controller tests (8: exact R43 parent, two layers, window/stopped apps/company names,
  composed version pins with the unrewritten composition refused, runtime checks one overlay down, read-only acceptance,
  demo-phase gating with R43's replay, transport hashes) and the demo phase's static checks (2).

## Only the hosted run can prove

- the two-layer build FROM the five-layer R43 image and the 7-layer result;
- the upgrade and every inherited preservation check on the real demo data (including the stage fill: how many
  personal stages it fills), and the replays of every demo phase;
- R44's acceptance and demo phase on the real data: the 28 colleagues recorded and opened, the default companies
  moved, P00057's line cleared, and **every position's dashboard with figures in English and Arabic** on the real
  history (the laptop's demo is a fresh seed, so its numbers differ from the live ones);
- governed PDFs through the real PDF service, the speed guard, the golden restore, the daily backup, the cut-over,
  the first nightly reset after R44, and the browser recheck of every position at demo.jakh.net.
