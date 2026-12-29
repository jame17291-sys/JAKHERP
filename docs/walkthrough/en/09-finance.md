# Finance and reports

[All chapters](README.md)

<a id="accounting"></a>
## Invoices, bills, journals, payments and reconciliation

**What it is for.** Accounting records posted financial facts. Construction documents supply their governed quantities, accounts and project links. Drafting, approval, posting, paying and reconciling must not be confused; a posted invoice is not automatically paid.

### Steps

1. Create or open the invoice/bill from its approved construction source where matching is required. Check partner, company, currency, dates and journal.
2. Review lines, quantities, taxes, accounts, analytic/project attribution and payment terms. Resolve mismatches with the source workflow before posting.
3. Post with the authorized finance role and an open accounting period. Inspect the generated journal items and control-ledger links.
4. Record the actual manual payment or enrolled payment flow, then reconcile against the correct invoice and bank/cash statement line.
5. Use credit notes/reversals for posted corrections. Preserve original posted references and follow source-specific restrictions.
6. Configure journals, accounts, cash rounding and analytic distribution only after finance review; these settings can affect later transactions.

### Screens

<img src="../../../addons/jakh_core/static/documentation/invoices-en.webp" alt="Client invoices with their due dates." width="900">

*Client invoices with their due dates.*<br>Menu: **Finance & accounting > Customers > Invoices**. Shown for: Accountant.

<img src="../../../addons/jakh_core/static/documentation/bills-en.webp" alt="Supplier bills and credit notes." width="900">

*Supplier bills and credit notes.*<br>Menu: **Finance & accounting > Vendors > Bills**. Shown for: Accountant.

<img src="../../../addons/jakh_core/static/documentation/financial-statements-en.webp" alt="A trial balance made from posted entries." width="900">

*A trial balance made from posted entries.*<br>Menu: **Finance & accounting > Reporting > Financial statements**. Shown for: Chief Financial Officer (CFO).

### Check this

- Bank statement import/reconciliation does not itself establish a live bank connection.
- A manually recorded payment is not proof of bank transport or settlement outside the ERP.
- Locked periods, source matching, balanced entries and immutable project-control sources can block a change; correct it through the authorized workflow.
- A supplier bill or price credit that differs from the order also changes the cost of goods already issued. The difference is posted with that document and charged to the same project and WBS; the original issue stays as posted.
- Tax configuration is not evidence of statutory localization or e-invoicing acceptance.

### Words used

- Debit and credit must balance in the company currency.
- Residual is the unreconciled balance, not the original invoice total.
- Payment status follows accounting reconciliation and source state.
- Journal items are the posted accounting detail; a management report is a view or snapshot over those facts.

<a id="assets"></a>
## Fixed assets and depreciation

**What it is for.** The asset register retains acquisition basis, salvage, useful life, accounts and an optional machine/bill source. Confirmation calculates its schedule. Preparing and posting depreciation entries are later actions; a running schedule does not mean every month has been posted.

### Steps

1. Create the asset in the correct company with acquisition date/value, salvage value, useful life and source machine or posted acquisition bill line where applicable.
2. Finance selects separate asset, accumulated depreciation and depreciation expense accounts plus a general journal.
3. Confirm the draft and review monthly amounts, first depreciation date, final rounding and total depreciable basis.
4. Prepare and post eligible period entries through their actions; compare posted depreciation and remaining book value with the source journal.
5. Use the controlled disposal or reversal workflow for a sale, loss or correction. Do not alter the confirmed cost basis after entries exist.

### Screens

<img src="../../../addons/jakh_core/static/documentation/fixed-assets-en.webp" alt="Fixed assets with cost and depreciation." width="900">

*Fixed assets with cost and depreciation.*<br>Menu: **Finance & accounting > Accounting > Fixed assets**. Shown for: Accountant.

### Check this

- Asset and accumulated-depreciation accounts must be separate and company-compatible.
- A linked bill line must be an eligible posted acquisition source, not an arbitrary expense line.
- Plant ownership-cost analysis needs the correct machine-to-asset linkage and posted depreciation; an unposted schedule contributes no posted depreciation.

### Words used

- Depreciable basis = acquisition cost minus salvage value.
- Book value reflects posted depreciation and disposal, not merely the planned schedule.
- Useful life is in months.
- Asset confirmation and depreciation posting have different effects.

<a id="cash"></a>
## Cash forecasts and classification policy

**What it is for.** Cash forecasting records expected receipts and payments by project and date; approved forecasts remain planning assumptions. Posted cash analysis instead reads accounting under a reviewed cash-account and counterpart classification policy.

### Steps

1. Create the project/WBS forecast with direction, positive amount, expected date, basis and source reference.
2. Submit for independent review and approve it. Replace/supersede an outdated approved forecast through its controlled workflow rather than changing history.
3. Generate the project cash-flow report for a stated date range, horizon and opening cash assumption.
4. For posted cash reporting, Finance defines the eligible cash-equivalent accounts and classification lines with effective dates and a documented policy basis.
5. Compare forecast receipts/payments with actual collections, supplier payments and reconciliation sources. Explain differences rather than converting forecasts into actual cash.

### Screens

<img src="../../../addons/jakh_core/static/documentation/cash-forecast-en.webp" alt="Money in and out of each project by month." width="900">

*Money in and out of each project by month.*<br>Menu: **Projects > WBS & budgets > Project cash forecasts**. Shown for: Chief Financial Officer (CFO).

### Check this

- An approved forecast does not create a bank statement line, invoice or payment.
- Opening cash entered for a forecast report is an assumption and must be labelled/reconciled to the intended source.
- A draft classification policy is not the approved effective policy; review unclassified accounts and overlapping dates.

### Words used

- In/out describes forecast direction.
- Expected date is not the invoice due date unless deliberately aligned.
- Forecast closing cash = opening assumption plus forecast inflows minus outflows.
- Cash classification follows the approved account policy, not a free-text report category.

<a id="reports"></a>
## Reports, dashboards, WIP and month-end packs

**What it is for.** Reports answer defined questions over source facts; dashboards and snapshots do not create those facts. The Reports hub groups available reports by purpose, audience and output. Live lists, stored portfolio summaries and approved month-end snapshots have different refresh and locking behaviour.

### Steps

1. Choose the report by business question, not just its chart type. Check company, project, period, as-of date, scope and available export formats.
2. For CVR, compare original/revised budget, commitments, actual, forecast final cost, certified/billed values and margin at the same cutoff.
3. For month-end history, prepare/refresh the project period snapshot, review its WBS and cost-type detail, then approve it. Approval locks that period’s recorded basis.
4. Review WIP/cost-to-cost earned revenue against billing, over/under billing and the forecast basis; these are management calculations, not automatic invoice postings.
5. Refresh the portfolio summary when current facts are needed. Open the newest generated report, checking both its generation time and source as-of/refresh dates.
6. Create a report schedule with an eligible owner, frequency, next run and recipient designations. Run and inspect its delivery; each recipient’s snapshot is calculated under that person’s rights.

### Screens

<img src="../../../addons/jakh_core/static/documentation/cost-by-type-en.webp" alt="Budget, commitment and actual cost by type." width="900">

*Budget, commitment and actual cost by type.*<br>Menu: **Reports > Project cost & forecast > Budget vs committed vs actual by cost type**. Shown for: Chief Financial Officer (CFO).

<img src="../../../addons/jakh_core/static/documentation/cost-ledger-en.webp" alt="Every cost line of a project with its source." width="900">

*Every cost line of a project with its source.*<br>Menu: **Reports > Project cost & forecast > Cost ledger detail**. Shown for: Project Accountant.

### Check this

- A generated report can faithfully preserve older data. Refresh the underlying summary and generate a new snapshot; never rewrite an approved historical pack to make it appear current.
- An empty personal inbox can be correct when the user is not a designated recipient. A broad owner snapshot is not copied to everyone.
- Saved spreadsheet/dashboard changes alter presentation, not the underlying ledger. Public sharing requires explicit configured authorization.
- An export respects its source scope; a chart or PDF does not certify tax, regulatory or financial acceptance.
- A red number is a rule on figures, not a decision. Open it, review the CVR lines, forecasts or certificates behind it, and follow the normal approvals; the status chip (On track, At risk, Over budget, Not enough data) uses the same rules.

### Words used

- As-of date cuts off source facts; generated time says when the snapshot was made.
- Forecast margin = current contractual value minus forecast final cost under that report’s basis.
- Cost-to-cost completion uses eligible actual cost and forecast final cost; inspect the report’s denominator and cap.
- WIP, certified revenue, posted billing and collected cash are different measures.
- Approved month-end packs preserve the approved month, even if later facts are recorded with earlier dates.
- Red figures (R44): on the My Work dashboard, the Projects cards, the project page, the CVR rows and Portfolio health a number is red only when one shared rule holds, and selecting it opens what explains it. Forecast final cost above a positive revised budget opens the CVR lines over budget; posted cost above the forecast final cost opens the lines where that holds; a forecast margin below 0 opens the CVR; CPI below 1 (also 0 when costs are posted but no value is earned) and SPI below 1 open the CVR lines below 1; certified financial progress more than 10 percentage points behind physical progress opens the project's payment certificates (the product had no such threshold before; 10 points is the R44 value). The project name stays normal and Not enough data is never red.
