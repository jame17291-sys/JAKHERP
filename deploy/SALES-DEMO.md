# Sales demonstration data (`scripts/seed_sales_demo.py`)

A fictional UAE contractor with about a year of connected history, so every
designation's role centre has real figures to show. It is meant for a
database the owner has chosen as a demonstration system (jakh.net, decided on
21 October 2026).

## What it creates

- **Company:** "JAKH Demo Contracting LLC". It is new, based in Dubai, uses AED,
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
  - material demand, purchase, receipt, bill and issue;
  - plant and crew actuals;
  - subcontract measurement, certificate and bill;
  - accepted progress (planned and earned value);
  - an interim payment certificate with its VAT invoice;
  - quality and HSE cases.
- **Controls:** owner variations (approved, priced and submitted), quarterly
  forecasts, drawings with revisions, and weekly site diaries for the last
  three months.
- **Cash:** clients pay about 60 days after invoicing and suppliers about 45
  days after billing, with one payment per partner per month. Recent items stay
  open, and the at-risk client is late.
- **Tender pipeline:** four open tenders with bid bonds and two lost tenders.
- **Settings:** it turns on Settings → Demonstration database, so View as works.

Document dates (certificates, invoices, bills, payments, progress, diaries)
spread over the last twelve months. The script freezes the clock month by month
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
