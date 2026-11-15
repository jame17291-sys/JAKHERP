# Sales demonstration data (`scripts/seed_sales_demo.py`)

A fictional UAE contractor with about a year of connected history, so every
designation's role centre has real figures to show. It is meant for a
database the owner has chosen as a demonstration system (jakh.net, decided on
21 October 2026).

## What it creates

- **Company:** "Sandstone Contracting LLC" (owner decision, 15 November 2026; earlier
  "JAKH Demo Contracting LLC", then "JAKH Contracting LLC"; on the public demo R39 renamed it
  and the first company "My Company" to "Sandstone Fit-Out LLC" with
  `scripts/demo_company_names.py`). It is new, based in Dubai, uses AED,
  and is set up with the UAE chart of accounts and 5% VAT (`l10n_ae`). Existing
  companies and their records are not changed. The owner only gains access to
  the new company.
- **People:** one named user per available designation. Logins follow the pattern
  `view-as.<designation code>`. These users have no password, no invitation and
  no API key, so nobody can sign in as them. **View as** switches into them.
- **Partners:** 10 clients, 12 suppliers, 6 subcontractors and 2 banks. All names
  end in "(Demo)".
- **Five awarded jobs** at different stages: villas, a G+4 tower, a warehouse
  (behind schedule and over cost, so it raises CPI/SPI exceptions), a school
  fit-out, and a completed retail fit-out with a retention release and an
  approved final account.
- **Every job runs through the normal business actions, as the named people:**
  - tender, estimate, award, contract, work breakdown and building budgets;
  - mobilisation advance, performance bond and advance-payment guarantee;
  - one subcontract with a received performance bond.
- **Each month of each job records:**
  - material demand, purchase, receipt, bill and issue. For the last two
    months, the site engineer confirms each delivery on a site receipt with a
    photo of the delivery note, and the storekeeper receives it into stock;
  - plant and crew actuals;
  - subcontract measurement, certificate and bill;
  - accepted progress (planned and earned value);
  - an interim payment certificate with its VAT invoice;
  - quality and HSE cases.
- **Controls:** owner variations (approved, priced and submitted), quarterly
  forecasts and weekly site diaries for the last three months. Diaries from the
  last six weeks carry a site photo shared with the client.
- **Drawings:** three sheet sets per job (general arrangement, structural, MEP),
  each revision a PDF sheet tagged to the BOQ items it covers and issued for
  construction. On the open jobs the general arrangement has a current
  revision B that superseded A, and the other two sets have a revision B
  waiting for the document controller.
- **Field entry (r5):** on each open job three snags with before photos (one
  closed with an after photo, one in progress, one just raised), and on two
  jobs this week's delivery confirmed on site and waiting for the storekeeper.
- **Project set-up:** the G+4 tower's completed five-step checklist, and a
  directly awarded project (Jumeirah Park Villa Renovation) created by the
  director, with its BOQ still to import.
- **Portals (r5, with `jakh_portal`):** a client contact at Marina Gate
  Holdings who acknowledged the tower's last three invoiced certificates, and a
  subcontractor contact at the tower's subcontractor with this month's payment
  application waiting for the QS. **View as** offers "Client portal" and
  "Subcontractor portal": portal-only users with no password
  (`view-as.portal-client`, `view-as.portal-subcontractor`).
- **Cash:** clients pay about 60 days after invoicing. The supplier payment
  run on the 15th pays the bills of the month before last (about 65 days), with
  one payment per partner per month. Recent items stay open, and the at-risk client is late.
- **Tender pipeline:** four open tenders with bid bonds (one received this
  month) and two lost tenders.
- **Settings:** it turns on Settings → Demonstration database, so View as works.

Document dates (certificates, invoices, bills, payments, progress, diaries,
tender received dates, breakdown reports) spread over the last twelve months.
Photos, delivery notes and drawing sheets are generated pictures marked "Demo"
(`scripts/seed_sales_demo_field.py`). The script freezes the clock month by month
to set them. Database creation timestamps and audit times stay real. Nothing is
sent by email or to a bank, payroll or vendor system. None of this is statutory
or tax acceptance.

### UAE calendar

All dates follow the UAE calendar only (`scripts/uae_calendar.py`):

- Business documents are dated Monday to Friday (the UAE's Saturday–Sunday
  weekend); site work also runs on Saturday. Nothing is dated on a public
  holiday.
- With the HR apps, HR enters the official UAE public holidays as the
  company's public holidays (UAE "Public holiday" time type, all working
  schedules), for last year, this year and as far into next year as the data
  goes. Upstream then books the holiday hours on the time-off timesheets.
- Annual leave is allocated per calendar year (1 January to 31 December, 30
  days), and every leave ends within its year. Leave, attendance and project
  timesheets skip public holidays and rest days.

The holiday dates are the private-sector days MoHRE announced under Cabinet
Resolution No. 27 of 2024, checked online on 22 October 2026. They cover
1 January 2025 to 28 February 2027. MoHRE had not yet announced National Day
2026, so the list uses the resolution's 2 and 3 December; check this when it is
announced. Islamic holidays depend on the moon sighting and can be moved, so the
list is never calculated. A run whose dates reach past the covered days stops
before it creates anything. Add the announced dates to the list first.

## Running it

It runs inside the ERP as the platform owner, in one transaction:

```python
import sys; sys.path.insert(0, '<reviewed checkout>/scripts')
from seed_sales_demo import run
run(env, commit=False)  # rehearsal: everything is rolled back
run(env, commit=True)   # keep it
```

The production release runs it as the optional `demo` stage of
`deploy/release/release.py`. That stage first rehearses on the restored copy,
then takes a fresh backup before the live run. A second run returns the saved
manifest (`jakh.sales_demo.manifest`) and creates nothing. If a `view-as.*`
login belongs to a real account, the run stops without changing anything.

It needs `l10n_ae` and the JAKH addons installed. It uses `freezegun` (from
Odoo's own requirements) to date documents. If that is missing it falls back to
setting Odoo's date helpers; that fallback has not been exercised in a full run.
With the HR, plant and fleet apps (`jakh_resources`) installed, it also calls
`scripts/seed_sales_demo_resources.py` for 60 employees, time off, attendance,
timesheets, 20 machines with maintenance and 10 vehicles.

## Removing it

There is no delete tool, by design: the records are posted accounting and audit
history. To return to the state before the demo, restore the backup taken just
before the `demo` stage.
