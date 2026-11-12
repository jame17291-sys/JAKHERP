# One product, clean customer enrollment — 12 November 2026

The owner requires every ongoing demo business capability to ship in the customer
ERP, with no fictitious operational data. Demo is a populated showcase of the same
product; customers receive a clean instance of the same accepted release.

## Audit and correction

The container initializer already uses the entire verified runtime module list and
`--without-demo`. It refuses populated databases, uses isolated volumes/roles and
enrolls a private owner. It does not invoke any JAKH demo seeder. Clean builds copy
all thirteen maintained JAKH addons. However, six native feature flags and three
presentation defaults were previously enabled only by complete_demo_showcase.py.
Clean customer initialization now applies the same six flags (project stages,
line discounts, pro-forma invoices, lot/serial support and stock warnings) and
three company settings (30-day quotation validity, product images and line numbers).
A regression test compares the actual demo declarations with the customer policy.

Fresh customer enrollment explicitly invokes scripts/customer_product.py before
replacing the factory admin identity. The policy validates the selected runtime
manifest and exact installed module inventory/addon versions. It refuses demo
markers, demo visitor accounts and business/approval records; it never scrubs a
copied database or invokes seeders. Owner display name is ERP owner instead of a
synthetic staging label in this customer path. Ordinary serving, upgrades and
local synthetic enrollment do not run the customer-default flag.

## Meaning of empty

No sample leads, sales/purchases, accounting entries/payments, construction projects,
employees, leave/attendance/expenses, timesheets, stock moves/lots/quants, equipment,
vehicles, estimates/contracts/WBS, documents/approvals, snapshots or material history.
Required technical/reference data remains: currencies/countries, users/roles,
sequences, warehouses/locations, workflow and report templates. Native HR/timesheets
also creates its company-linked Internal project with unbooked Training, Meeting
and Time Off reference tasks; native To-do creates an owner welcome/help task.
Those narrowly checked setup references remain functional. They are not fictional
construction work or posted transactions. No data is deleted to make the check pass.

## Release and customer implementation

Select the same accepted application release/image for demo and customer builds;
never provision from an older or smaller independent module list. A demo deployment
alone does not update a provisioning image or existing customers. Each customer
has separate secrets, database, filestore and runtime, receives its own company /
accounting / engineering configuration, and is filled during implementation.
Customer upgrades preserve their records and customizations through matched
backups, rehearsal and acceptance. No nightly demo reset runs on customer data.

Reusable Designer fields/views or database-only settings must be packaged in the
shared source or an approved clean implementation package. They do not propagate
merely because somebody edited the demo. Customer-specific integrations still
need their own credentials and authorization; paid/third-party services are not
activated implicitly. Demo visitor links/banner, demo seed records and outbound
mail containment are showcase infrastructure, not customer defaults.

## Evidence and remaining acceptance

Eight new portable checks cover demo/default parity, full-image/no-demo wiring,
fresh-only guards, demo-marker refusal and exact inventory/version rejection.
A marked local synthetic database exercised all six feature flags and three
settings, confirmed no business records were added, and rolled back all changes.
The runtime integrity function was mocked in that local policy probe because the
local target is native source, not the deployable renamed container runtime.
The existing Docker fresh-customer rehearsal verifies immutable image integrity,
initialization, owner access, isolation and matched restore. It must be run on the
new customer image before claiming end-to-end customer delivery acceptance.
Current public demo database-only customizations have not been exported or
certified identical by this source audit; do not claim 100% deployed parity yet.

The already-published R27 demo command remains pinned and unchanged. These changes
harden future clean-customer provisioning; they do not modify the running demo,
customer records or its R27 controller.
