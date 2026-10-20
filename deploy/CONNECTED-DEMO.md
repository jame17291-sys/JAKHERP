# Add a connected demonstration to an existing company

`scripts/seed_connected_demo.py` is the additive v2 ORM seed candidate. It does
not reuse, relax or impersonate the v1 native staging CLI. Source installation
alone does not populate a hosted company. A live application cutover and its
backup remain separate operations.

## Preconditions

- The owner has explicitly selected the existing database/company. Supply its
  exact ID, unchanged name and currency, plus the actual private database host
  and port. The selected non-superuser owner must retain Platform Owner,
  Construction Director and normal company/metadata write access.
- Rehearse the exact candidate on an isolated synthetic acceptance target first.
  Take a coordinated database and matching filestore backup before hosted use.
- Stop HTTP, cron and other database clients for creation. The seed rejects even
  idle other client connections. Do not run database installation tests over the
  retained scenario after committing it.
- Retain the dedicated unprivileged database-owner role. All five construction
  addons, including `jakh_workflow`, must already be installed and upgraded.
- Run the worker with database-only network access and no live SMTP/vendor
  credentials. Its Python socket/SMTP guard is additional defense; it is not an
  OS sandbox and does not intercept libpq or arbitrary native subprocess IO.
- The bounded v2 fixture requires exactly one existing active same-company
  warehouse. It uses that warehouse as a read-only reference, creating separate
  demo site locations and receipt/internal operation types. It does not create
  a second warehouse, activate an existing operation or enable global features.

## Execution contract

Use the verified native/container Python and addon source, with `scripts/` on
the Python path. The CLI accepts `--config`, `--database`, `--owner-login`,
`--company-id`, `--company-name`, `--currency`, `--db-host` and `--db-port`.
`--prefix` defaults to `JD2`. Keep configuration and credentials private; never
put a database password on the command line or publish a completion manifest.

Without `--commit`, the complete scenario is rehearsed and rolled back. With
`--commit`, successful validation is followed by one final commit, still inside
the transport guard. Business actions cannot commit early. Failures roll back
the whole transaction. The Python API is:

```python
target = Target(database, company_id, company_name, currency, db_host, db_port)
result = run_seed(owner_env, target, commit=False,
                  allow_fill_stock_defaults=False)
```

`allow_fill_stock_defaults` is false by default. If explicitly authorized through
the API or `--allow-fill-empty-stock-defaults`, only empty company stock-journal
and inventory-asset defaults can be filled with new demo records. Existing
compatible values are retained; incompatible values cause rejection. The
manifest records exactly which of these two defaults were filled. No country,
currency, company identity, existing account choice or customer opening balance
is changed.

The worker compares existing users' company/group membership, implied groups,
warehouses, operation types, pricelists and configuration parameters before and
after the scenario. Unexpected changes reject the transaction. Configuration
values are compared in memory and are not exported. New demo pricelists are
explicitly active, without enabling the pricelist feature globally.

## Retention and links

The metadata key is `jakh.connected_demo.<company_id>.jd2.manifest` for the default
prefix. It is schema 2, with seed version `jakh-connected-demo-v2`, exact company
and database identity, unique scenario references and normal native record IDs.
It never overwrites `jakh.demo.manifest` or `jakh.demo.enabled` and never renames
the company to pass a walkthrough guard.

The scenario contains an active eleven-villa job, a separate fully closed
reference job and independent editable practice records. It connects tender,
estimate, award, project/WBS/building budgets, owner variation, materials,
subcontract, labour/plant/progress, quality/documents, client certificates,
posted invoices, manually reconciled payments, reports and final account.
Payments and vendor-shaped integrations are synthetic; there is no banking,
payroll, email, P6 or Jisr transport and no statutory localization acceptance.

The improved fixture records 132 source references, including four distinct
scenario/BOQ service products and two explicit unstarted-work progress updates.
The earlier isolated B acceptance retained 126 references; that historical
commit is evidence for the earlier fixture, not a commit of these improvements.

### Native sales cost and progress basis

Before saving a version or submitting the draft estimate, v2 creates a separate
service product for each awarded BOQ line in each scenario. Its company and UOM
match the estimate, and its standard cost is the line's computed direct plus
allocated indirect budget divided by the computed total quantity. The active
job includes the Villa 11 quantity variant before calculating these inputs.
Native sales handover therefore captures the correct fixture product costs
through its ordinary cost computation; no frozen estimate, confirmed sale line,
shared product cost or posted source is edited to change a displayed margin.
The v1 preparation hook does nothing and preserves its earlier behavior.

For the synthetic active award, the three unit costs are 88, 44 and 550 in the
selected company currency. Native sales cost is 25,872 against an original sale
value of 34,151.04, giving margin 8,279.04 (24.24%). The completed reference has
cost 800, original sale value 1,000 and margin 200 (20%). These original-award
sales margins do not include later owner-variation billing. They are fixture
inputs and calculations, not a production rule that product costs automatically
track approved construction budgets.

Structure retains its accepted offline P6-shaped 40% progress source. The
project manager separately creates verified 0% updates for the unstarted
Finishes and MEP packages, submits them, and the construction director accepts
them through the native actions. Each has its own source ID/reference and
server-assigned acceptance identity/time. Zero planned and earned values are
explicit reviewed assumptions at the synthetic data date; missing progress is
never silently converted to zero. All three positive-budget WBS are covered,
so original-budget-weighted physical progress is 15.2381%, displayed as 15.24%.
The completed reference covers its one budgeted WBS at 100%.

Before a successful run returns, the worker checks native sale-line costs and
order margins against the approved estimate budget, complete accepted progress
coverage, acceptance metadata, and the saved native construction report's
percentage. The manifest retains these scalar checks. The improved isolated A
rehearsal passed with 30 balanced posted moves and eight ledger-linked actual
cost entries, then rolled back all 132 references without changing prior record
counts or configuration. It did not update the retained B scenario or a hosted
ERP. New navigation buttons use the pinned native20 backend Material Symbols
glyph names; icon source changes still require the ordinary module upgrade.

An identical retry validates saved IDs, creators, company/currency scope,
credential-free actors, balanced posted moves and ledger-linked actual costs.
It returns existing metadata without replaying actions, recreating expired
report wizards, resetting states or undoing practice edits. Unknown collisions
are rejected. Never change a prefix or delete a marker to bypass a refusal.
In particular, retrying an earlier 126-reference manifest with the improved
source leaves that retained scenario at 126 references: it does not retrofit
product costs or add accepted progress to existing frozen work. Rehearse the
improved fixture in a separately authorized isolated target instead of resetting
or silently migrating a retained demonstration.

Native forms use `/jakh/<model>/<id>` under ordinary role access. A walkthrough
must use a fixed model/key allowlist and its own selected-company/manifest
checks; stored labels and URLs are not executable authority.
