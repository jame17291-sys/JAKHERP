# R40 — no "Odoo" in what people see, demo warehouse names, portal demo grants — 15 November 2026

**LIVE since 16 November 2026, about 06:47 UTC — passed.** Owner run of `f777eca`: app
`jakh-demo-r40-live`, image `sha256:0b0533b9f3a5…`, receipt folder `public-r40-live-0fbf4490dff7`,
`passed: true`, nightly golden `2026-11-16T064509Z` on R40 (it also carries AI review switched on, checks
only). Names unchanged elsewhere (contacts 0, warehouses 0 left), warehouse 1 now "Sandstone Fit-Out LLC";
consultant court 2 RFIs, 1 submittal, 1 NCR; 1 subcontract order listed; dashboard 233 ms (R39 211 ms,
limit 461). Sign-in EN/AR, Home, Settings and portal home show no "Odoo". R39 kept stopped as rollback
parent. **Do not rerun R40. The next release must be the flattened base image.** See
`live-result-summary.json`. Browser checks 16 November (11:45–11:57 UTC): View as Subcontractor and Consultant portals in English and
Arabic match the grants; Arabic staff screens (Home, Projects, a project, Reports) are Arabic and right-to-left;
no visible "Odoo", no sideways scrolling. Six small wording/layout findings for a later release are listed in
`live-result-summary.json` (`browser_checks_20261116`). Still open: the AI review panel (needs a demo visitor
account).

Original preparation notes follow. R40 was the guarded owner-run release after R39 on demo.jakh.net,
run from Google Cloud Shell after R39 had passed.

- Release commit **`f777eca5cdcb3076399e9e612b22463ed102044c`** (re-chained on the R39 retry; first prepared as `af071fa`), branch
  `work/r40-brand-grants-2026-11-15`, merged into
  `work/demo-readiness-2026-11-14`.
- Parent: R39 retry `a4aac1d` (see the R39 hand-over, "Run 1 stopped"), app `jakh-demo-r39-live`, release `jakh-demo-20261115-r39`. R39 has not run
  yet, so its image and receipt folder are read from the running `jakh-demo-r39-live` and then compared
  exactly with R39's committed state and passed receipt (source `a4aac1d`, release name, image), the
  same way R38 adopted R37. Anything else is refused. R39 stays the rollback parent.
- New app `jakh-demo-r40-live`, release `jakh-demo-20261115-r40`, receipt folder `public-r40-live-<id>`,
  service unit `jakh-brand-grants-<UTC time>`.
- Image layers: R39 463 → R40 **465 of the 470 budget. The next release must be the flattened base
  image** (one more two-layer overlay would leave too little headroom).

## Re-chained on the R39 retry (15 November, evening)

R39's first hosted run stopped on an inherited version pin (R38's `jakh_ai 20.0.1.4.1`; see the R39
hand-over). R40 inherits the same chain and also bumps `jakh_core`, which R39's own acceptance pins
(`r39_expected` names `jakh_core 20.0.2.30.3`; R40 installs `20.0.2.30.4`). R40 as first prepared
(`af071fa`) would have stopped the same way, and it named R39 `14d71b0`, which will never be live.

- R40 now accepts only R39 `a4aac1d` (same adoption and exact comparison as before).
- R39's version table follows R40's versions for the same four addons. R40 also applies R39's guard:
  any addon version written in the composed acceptance that R40 does not install stops the release
  before anything happens. The composed acceptance now holds exactly three version checks: R38's
  `jakh_ai`, R39's table and R40's table, all R40's versions.
- A test runs every module-version statement of the full composed acceptance against R40's versions;
  the unrewritten composition fails with "R39 addon versions not installed".
- Transport: only the R40 and R39 updaters' hashes changed; runtime files are byte-identical to `af071fa`.
- Evidence on the re-chained tree `f777eca` (new synthetic cluster `JAKH-ERP/wt-r40c`, port 18801, full
  runtime): the composed acceptance from R38's inherited check onwards ran natively, as composed (R38's
  `jakh_ai` check, R39's speed check now expecting `jakh_core 20.0.2.30.4`, R40's brand check): passed,
  every native data field the cleanup covers names the vendor 0 times. Native suite with all 13 JAKH
  addons: **973 tests, 0 failures, 0 errors, 0 skip notices**. Portable: **1,034 OK, 2 skipped**. The demo
  tools (names, warehouses, portal grants) are byte-identical to `af071fa`, so the seeded-history
  evidence below stands.

## Known issues

- **Seed tool, not a release step:** `scripts/complete_demo_report_coverage.py` (R31's report-coverage
  phase) fails on a **freshly seeded** synthetic sales demo with a duplicate equipment serial `GN-024`.
  The live demo received that phase in R31. R39 and R40 replay it, and the tool finds its R31 record
  (`jakh.sales_demo.report_coverage.v1`) and changes nothing (`already_present`), so the releases are not
  affected (R38's passed run replayed it). A new synthetic demo built from scratch stops
  at that step until the seed tool is fixed.
- **Demo portal grants end on 12 February 2027:** extend them before that date (see "C").

## A. No "Odoo" in what people see (owner: "I do not want Odoo anywhere")

How each channel is handled (all in JAKH addons, nothing in the engine source):

| Channel | Mechanism | Covers |
|---|---|---|
| Every translated text in the web client: `_t()` strings and OWL template texts (titles, labels, alt/title/placeholder), in every language | `jakh_branding/static/src/vendor_name.js` patches `LazyTranslatedString.translate`; loaded in `web._assets_core` (back office, guest meeting pages `/chat` `/meet`, attendance kiosk, API doc) and `web.assets_frontend` (portal `/my`, sign-in) | error and warning dialog titles everywhere (were only fixed in the back office), notifications, spreadsheet messages ("Contact odoo.com/help" → "Contact JAKH support"), "OdooBot" → "JAKH Assistant", the dialog's untranslated default title |
| Field labels, help, placeholders and option labels of every model | `vendor_name.py` `fields_get` post-step (copies, never mutates cached descriptions) | alias-domain help on six models, invoice quick-edit help, payment capture help and the rest; **licence names excluded** |
| User-facing error messages (UserError and its kinds, RedirectWarning) | `ir.http._dispatch` override: same exception, type and arguments, message reworded | "…contact Odoo support…", "Odoo had a look at your expense…", "Odoo cannot automatically adjust…", "Odoo is currently processing…", the multi-company note |
| Native data people read (any language) | `jakh.vendor.name._jakh_remove` on every jakh_branding update; exact replacement, only where the native words are still there | 19 window-action empty-list helps (fleet, CRM, replenishment…), digest name and tips (odoo.com links → JAKH Help), the notification-preference group name, portal/public group descriptions, the Arabic invitation and 2FA subjects, the report name, the lead-mining notice; the weekly vendor update job switched off |
| Server-rendered templates and views | `jakh_branding/views/vendor_name_templates.xml`, `jakh_resources/views/vendor_name_views.xml` | guest page tab title and icon; sign-in link-preview title/description/image; security email 2FA link → JAKH Help; contact-merge text; default terms disclaimer ("Odoo S.A."); payment-provider "Upgrade" button and "Enterprise" badge; activity "link to" glyph; expense emails ("Powered by Odoo", "…approval in Odoo"); hidden expense/timesheet/maintenance upsell settings; attendance help and manual link; resume placeholder |
| Attendance kiosk device | `jakh_resources/static/src/kiosk_identity.xml` in the kiosk bundle | "Powered by [Odoo logo]" → "JAKH ERP" |
| JAKH's own texts | source and Arabic | Reports catalogue filter "Built-in reports" and help; access-preset descriptions (HR manager, fleet coordinator; existing databases reworded exactly); meeting module summary; two portal help/error texts |

Arabic is covered by the same mechanisms (Arabic catalogue texts and data, including forms with an
attached preposition: "بأودو" → "بنظام JAKH ERP").

**Kept on purpose (legal or technical, not shown as product text):** licence names (e.g. "Odoo
Proprietary License v1.0" in module information), LICENSE files and source headers, the Settings link
"Open-source notices" (`/jakh/help#licenses`), "Author: Odoo S.A." on `/jakh/apps`. LGPL-3 requires
keeping notices in the source; it does not require an on-screen "Powered by". Also kept: module and
JavaScript namespaces, `/odoo/...` link paths (JAKH redirects them to `/jakh`), `X-Odoo-*` mail headers,
`ODOO.*` spreadsheet formula names, exception class names in technical error details.

**Not removed in R40 (each with the reason; for a later release):**
- Passkey prompt site name "Odoo" (`auth_passkey` `rp_name`) and the two-factor documentation icon on
  `/my/security` (`auth_totp_portal`): no JAKH addon depends on these modules yet.
- "Enterprise" invoice-policy setting in `sale_timesheet` (same reason).
- Vendor image defaults: web-push / desktop notification icon for messages without an author,
  `/logo.png` fallback, PDF `Creator`/`Producer` metadata "Odoo" (engine code: needs the flattened base
  image's fork rewrite), the database-manager and no-database pages (blocked at the gateway; only
  reachable bypassing it), the attendance-kiosk install manifest icon/colour.
- Admin-only or technical: the server-rendered `/doc` page title, Unsplash credential links in the
  editor, the "My Subscription" dashboard if its URL is typed, the API-key code sample, sample
  "Odoo Certification" survey template text, the never-sent lead-mining notice sender
  `noreply@odoo.com`, the assistant's contact address `odoobot@example.com`, the Gmail/Outlook OAuth
  consent screen when Odoo's proxy is used.
- Messages, mails and PDFs already created before R40 keep their text.

## B. Warehouses named after the old companies

- Which: each demo company's warehouses whose name is exactly an old company name, or starts with it
  followed by " - " (Odoo names extra warehouses "<company> - warehouse # 2"). Old names: "My Company"
  for the first company; "JAKH Contracting LLC" and its first name "JAKH Demo Contracting LLC" for the
  sales company (expand_sales_demo cleaned the company's label in November, not its warehouse's).
  Site stores ("<project> store") and the sales company's "Central store" are not named after a
  company and stay.
- What changes, names only: the warehouse name, and the old name inside that warehouse's own routes
  ("My Company: Receive in 1 step (stock)" → "Sandstone Fit-Out LLC: Receive in 1 step (stock)"), rules
  and operation-type sequence names ("My Company Sequence in" → "Sandstone Fit-Out LLC Sequence in").
  Operation types display "Sandstone Fit-Out LLC: Receipts" / "…: Delivery Orders" (computed from
  the warehouse name). Every stored language is updated exactly.
- What does not change: warehouse codes (`WH` …), locations ("WH/Stock"), sequence prefixes
  ("WH/IN/"), padding and next numbers, so every existing and future document number stays as it is.
  Odoo's own warehouse rename (Inventory → Warehouses) also rewrites each sequence's prefix and padding,
  so it is not used; the names are replaced exactly, as `expand_sales_demo.py` does for labels.
- Guarded like R39's rename: rows of `stock_warehouse`, `stock_route`, `stock_rule` and `ir_sequence`
  may change only their name, and only by the company-name substitution; anything else refuses.

Synthetic run (a fully seeded demo built the way the live one was: company first "JAKH Demo
Contracting LLC", then cleaned, then R39's names step): the first company's warehouse "My Company"
(code `WH`) became "Sandstone Fit-Out LLC"; its two routes ("Sandstone Fit-Out LLC: Receive in 1 step
(stock)", "…: Deliver in 1 step (ship)") and eight operation sequence names followed; prefixes
(`WH/IN/` …), padding 5 and next numbers unchanged; operation types display "Sandstone Fit-Out LLC:
Receipts"; the stock location stays "WH/Stock". The sales company's warehouses there are "Central
store" and a site store, so nothing to rename; the live sales warehouse is renamed if it still carries
an old name. The record keeps R39's company entries (schema 2, with the warehouses).

## C. Portal demo grants

| Persona (View as) | Firm / project | R40 |
|---|---|---|
| Vinod Pillai (Demo), Subcontractor | BlueShield Waterproofing, Marina Gate Residences G+4 (active agreement P00021) | **New Subcontractor reviewer grant until 12 Feb 2027**; View as → Subcontractor portal lists the agreement |
| Rania Saeed (Demo), Owner (client) | Marina Gate Holdings, Marina Gate Residences G+4 | Confirmed; **end date set to 12 Feb 2027** (it had none) |
| Leila Mansour, Consultant (Engineer) | Crescent Tower | Confirmed as it is (reviewer to 12 Feb 2027). Crescent Tower gets **2 fictional RFIs, 1 fictional submittal (with a PDF) and 1 fictional NCR shared with the Engineer**, all waiting for her |
| Maya Karim, Supplier | Gulf Readymix Concrete, Crescent Tower | Confirmed as it is |
| Firms without portal contacts (Skyline MEP, Apex Facade, Greenline, the migrated Employer parties) | — | Left alone |

- Grants through Give portal access (`jakh.external.access`) as the demo Director, no invitation email,
  audited as `external_access.granted`. Registers through their normal actions (technical engineer,
  document controller as reviewer, quality lead). Never as superuser; offline; no mail; accounting and
  project facts compared before commit; default rolls back.
- The consultant's and supplier's Crescent Tower access is found from the portal walkthrough's own
  record (`jakh.sales_demo.portal_walkthrough.v1`), not by assuming one membership per persona.
- Verified read-only: each persona's level and end date; the subcontractor page's own order scope
  lists the agreement's order; the consultant court shows 2 RFIs, 1 submittal, 1 NCR with the
  Engineer; a replay finds the record and creates nothing.
- **Extend the demo grants before 12 February 2027** (Give portal access again with a later end
  date, in a release so the nightly golden keeps it).

## Owner steps (Google Cloud Shell only, one at a time, after R39 passed)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on
the Mac. Type `exit` first if still logged in to the VM. Not between 21:50 and 22:40 UTC; close every
demo.jakh.net tab during step 2 (CPU contention stopped R38's first run). Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r39-live jakh-demo-r38-live
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name, code FROM stock_warehouse ORDER BY id"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r39-live running`; companies **Sandstone Fit-Out LLC** and **Sandstone Contracting
LLC** (R39's names); the warehouse list (R40 renames those still named after an old company); no active
JAKH job; at least **3.5G** free. If a company shows any other name, do not run step 2: ask first.

### Step 2 — R40 (about 30 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=f777eca5cdcb3076399e9e612b22463ed102044c
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r40-brand-grants-2026-11-15
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_brand_grants.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Brand and grants update service: jakh-brand-grants-<UTC time>`, progress lines including
`demo company names before R40`, `give the two demo companies their permanent fictional names` (now
also the warehouses) and `portal demo grants and the consultant registers`. If Cloud Shell stops
updating, the job continues; check read-only with `systemctl list-units --all "jakh-brand-grants-*"` and
`sudo journalctl -u "jakh-brand-grants-*" -n 20` over `gcloud compute ssh`.

A **good result** ends with exit 0 and `"passed": true`, `"release": "jakh-demo-20261115-r40"`,
`"nightly_restore_verified": true`, `"daily_backup_restore_verified": true`; inside `live_forms`:
`"company_names_verification"` with `"left_unchanged": {"contacts": 0, "warehouses": 0}`,
`"portal_grants_verification"` with `"consultant_court": {"ncr": 1, "rfi": 2, "submittal": 1}` and
`"subcontract_orders_listed": 1`, and `"brand"` with every `native_data_naming_vendor` count 0.
If it stops it prints `BRAND AND GRANTS UPDATE STOPPED: <reason>` and puts R39 back. Paste the last
lines; do not run it again before they are read.

No PDF-service rerun is needed after R40 (R40 does not change the PDF service code).

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name, code FROM stock_warehouse ORDER BY id"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    df -h / | tail -1
  '
```

Then in the browser at demo.jakh.net: the sign-in page, Home, Settings and a portal page in English and
Arabic show no "Odoo"; View as → Subcontractor portal lists "Subcontract terms — Marina Gate Residences
G+4"; View as → Consultant portal → My court shows 2 RFIs, 1 submittal, 1 NCR.

**Calendar: extend the demo portal grants before 12 February 2027** (a release that gives portal access
again with a later end date, so the nightly golden keeps it).

## Disk

R40 needs the inherited 3 GiB free at start. Same estimate as R39 (about 2–2.5 GB used during the run,
about 1 GB kept); after R39 and R40, retiring older release folders (archive-first) will be needed
before the flattened base image.

## Evidence (local synthetic targets only)

New synthetic cluster in the temporary worktree `JAKH-ERP/wt-r40` (PostgreSQL port 18771), full
160-module runtime, English and Arabic. Not `nm1`, not live data.

- **Native tests**, `native_staging.py test` with all 13 JAKH addons on customer B (fresh database):
  **973 tests, 0 failures, 0 errors, 0 skips**, all 13 test packages ran. New: `jakh_branding`
  `test_vendor_name.py` (data, every model's field metadata in EN/AR with licence names unchanged, user
  errors through a real JSON-RPC call, sign-in link previews, views/templates, bundles, vendor job) and
  `jakh_resources` `test_vendor_name.py` (expense emails, settings, attendance, resume, kiosk bundle).
- **Seeded demo, natively** (customer A): the sales demo seed (first company name "JAKH Demo Contracting
  LLC" as live), its expansion, showcase and the seven demo phases, then R39's names step from
  `14d71b0` (the names tool is byte-identical in `a4aac1d`), then R40's steps: names (dry run, run, verify, replay) and portal grants (dry run, run,
  verify, replay) as in "B" and "C" above; financial facts unchanged, no mail. The report-coverage step
  (R31's `complete_demo_report_coverage.py`) fails on a fresh seed with a duplicate equipment serial
  `GN-024`: an existing seed-tool issue, not R40's (the live demo got that step in R31).
- **Upgrade of the seeded database** to the R40 addons, then R40's acceptance check (`BRAND_CHECK`) in an
  Odoo shell: versions installed; every native data field the cleanup covers names the vendor 0 times;
  both presets reworded; the patch is in `web.assets_web` and `web.assets_frontend`; the Reports catalogue
  help is clean. Also: the patch is in `mail.assets_public`, the kiosk and API-doc bundles; field help
  reads "JAKH ERP" in English and Arabic.
- **Headless Chrome (DevTools protocol) on 127.0.0.1**, signed in as a temporary synthetic administrator
  (removed with the cluster): sign-in, Home, Settings, Operation Types, contact merge wizard and portal
  home, in English and Arabic: no vendor text or attributes, no "Enterprise" badge, no vendor links, no
  console errors; the web client loads with no failed or missing modules; "Odoo Server Error" now reads
  "JAKH ERP Server Error".
- **Portable:** 1,023 OK, 2 skipped (Linux-only reaper test, website build test); **22 frontend suites**
  pass, including the new `test_vendor_name_frontend.mjs`. After the commit the anchored release tests
  pass: `test_public_brand_grants.py` (exact R39 parent adoption, file delta, 463 → 465 layers, company
  precheck, demo steps strictness, transport hashes), `test_demo_company_names.py`,
  `test_demo_portal_grants.py`, and R39's `test_public_speed_names.py` unchanged.
- **Source audit:** all 160 installed modules' templates, JavaScript, Python and translations against the
  existing JAKH overrides (section A is its outcome).

## Not claimed

No hosted rehearsal, no live run, no live browser check. "No Odoo anywhere" is checked for the
surfaces listed above (source audit of all 160 installed modules, data scan, native tests and a
headless-browser check of key pages in English and Arabic); the list under "Not removed" is what
remains.
