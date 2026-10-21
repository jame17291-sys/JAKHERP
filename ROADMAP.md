# JAKH ERP roadmap

Agreed with the owner on 21 October 2026, after comparing JAKH with NetSuite's
construction-management capabilities. Order: finish the current release, then
Phase 0 → 1 → 2 and 3 → 4 → 5. Phase 1 starts with the Financial Controller
role centre and "View as".

## Current release (in progress)

`jakh-maintenance-20261021-r1`: login at every width and in Arabic, invite-only
accounts with email invitations, website enquiries at jakh.net/enquiries with
ERP notifications, PDF reports under Odoo's memory cap, 4bb0fe6 review fixes.
Built and verified on the server; next: backup → rehearsal → switch-over
(`deploy/release/release.py`, plan in `deploy/RELEASE-PLAN-NEXT.md`).

## Phase 0 — Foundations

- Working outgoing email for the ERP and website through a transactional
  provider on `jakh.net` (Cloudflare DNS: SPF/DKIM). Today the ERP has no mail
  server and Yahoo rejects the website's messages.
- Automatic daily database+filestore backups kept off the VM, with restore
  tests, and uptime monitoring. None exist today.

## Phase 1 — User experience (next release)

- Role centres for every designation (NetSuite pattern): reminders, KPIs with
  period comparison and trend, gauges, report tiles, grouped navigation, cash
  projection. About nine role families cover the 26 designation presets.
  First: Financial Controller (contracting KPIs: certified/billed revenue,
  posted cost, receivables/payables, retention, cash; reminders for
  certificates, unbilled work, subcontractor certificates, bill matching,
  unposted journals, overdue invoices, retention releases, cost alerts).
- "View as" (top right, administrators, demonstration databases only): switch
  into a demo user for a designation to see its real menus and dashboard;
  "Return to admin" banner; every switch audited.
- Menus simplified per role with contracting names.

## Phase 2 — Site and schedule

- Mobile daily site log: manpower, equipment, weather, progress, photos linked
  to WBS/location; tolerant of weak connections.
- Schedule view: WBS Gantt with baseline vs actual, P6/MS Project import,
  progress feeding earned value.

## Phase 3 — Subcontractors and compliance

- Vendor/subcontractor prequalification: trade licence, insurance, bank
  details, expiry alerts and a payment block on expired documents.
- Permit and authority register with an expiry calendar.
- HSE incidents and inspections with corrective actions and trends.

## Phase 4 — Transparency and analytics

- Client portal: view/approve certificates and variations, download documents.
- Trend analytics by period and project; scheduled report emails.

## Phase 5 — Intelligence

- Cost-anomaly alerts, generated project status summaries, supplier-invoice
  reading (OCR).

## Not claimed (needs a specialist partner and real acceptance)

Payroll/WPS, bank transfers, GCC tax e-invoicing.
