# Sample data and clean record labels

The retained sales walkthrough is extended by `scripts/expand_sales_demo.py`.
It appends examples to the existing marked sales database; it does not reset a
company, replace practice work or rerun the original sales seeder.

The original sales seed now creates natural company, partner, plant and document
names. The database-level demonstration flag remains the authority that the
contents are fictional. Technical scenario keys, document numbers and external
source identifiers remain stable.

## Safe application

1. Select exactly the company recorded by `jakh.sales_demo.manifest` using the
   normal enrolled platform owner. Never use a superuser business environment.
2. Stop HTTP and cron writers and make a coordinated private database and
   filestore backup. Do not publish either in GitHub.
3. Restore that checkpoint into a separate empty database and copy its matching
   filestore. Preserve the restored flags; never forge enrollment markers.
4. In a dedicated ORM cursor call `expand_sales_demo.run(env)`. It defaults to
   rollback. Review the returned record inventory and financial integrity checks.
5. Rehearse `run(env, commit=True)` on the copy; reopen it and repeat the call.
   A completed manifest is read and its IDs checked instead of creating duplicates.
6. Apply with explicit `commit=True` to the stopped, backed-up retained database.
   Take a matching post-update checkpoint, restart HTTP, and inspect the screens.

For a later preview administrator, `refresh_personal_examples(env, commit=True)`
adds only that account’s missing personal examples. Its default also rolls back.

The entry point rejects unmarked databases, the wrong company, a superuser
business caller and concurrent database clients. It makes no network or SMTP
calls. All new business transactions use native role checks and workflow actions.
The operation uses one savepoint and final commit. A failed operation rolls back
its business changes. PostgreSQL sequence gaps from rehearsal are expected.

## Examples

- Scheduling: local P6-shaped XML imports matched to awarded work packages;
  activities do not overwrite the previously accepted progress baseline.
- Commercial: tender clarification, populated CSV BOQ intake preview, claims,
  proposed BOQ revision, subcontract amendment and service correction.
- Review: a project-scoped approval route, pending budget review and future
  leave delegation between existing authorized designations.
- Stores: multi-product request workspace, draft material return, supplier prices,
  blanket agreement, pallet/lot records and a receiving batch.
- Plant: named generator, approved bookings and diary hours, meter readings,
  accepted monthly internal hire, fuel request, returnable receipt and approved
  transfer, custody, pending condition review and calculated write-down.
- Finance: approved month-end snapshots, cash forecasts, preliminaries budget,
  fixed asset and depreciation schedule, overhead and landed-cost workspaces,
  cash classification draft and manual bank reconciliation example.
- People: role-owned induction assignments, administrator and preview-account learning/expense drafts, work location,
  ordinary skills/experience and fleet odometer readings.
- Reports: generated project pack, plant, preliminaries and portfolio deliveries,
  calculated separately under each recipient's permissions. Schedules are paused
  after the example run. Use the existing **View as** designation control for a
  recipient's **My scheduled reports**; an administrator has no assigned preset.

The generator's recovery needs the plant cost centre; returnables need a yard and
project cost target. These empty settings are filled, never replaced. Stock,
accounting and report records retain links to their actual native sources.

## Label migration and integrity

The expansion removes standalone `Demo` markers from an explicit allowlist of
presentation fields, including names, subjects, brief descriptions and synthetic
contact placeholders. It leaves **Demobilisation** and **Demonstration** intact.
A normal ORM edit is attempted first. Where a submitted title is locked, a bounded
one-time title migration retains its original value in the private database
manifest. It does not loosen runtime edit permissions or change approval states,
controlled file contents, document identifiers or accounting references.

Every existing journal entry, journal line and project-control entry is compared
before and after. Only a supplier's expected cleaned display name on an existing
invoice and its write metadata may propagate; no other original financial field
may change. New sample movements and costs are additional native records.

Live service credentials, call/consent history, customer ratings, public share
links, AI access grants and production-readiness acceptance are not fabricated.
Optional policy/configuration screens may remain unconfigured. The coverage
receipt distinguishes those screens from the operational examples.

## Workshop, quality, people and contract examples (29 December 2026)

These steps fill the screens that were added since the last release. They default to rollback, compare the earlier
accounting rows before and after, and change nothing when they run again:

- `scripts/demo_workshop.py`: receiving checks, rejected goods and their return, recovered material, stock kept for
  projects, standard designs, moulds, curing, strength tests, cutting plans, rework, accepted units, scrap and waste.
- `scripts/demo_people_and_contracts.py`: payroll, provisions, settlements, housing, insurance, document renewals,
  reviews, letters, notice clauses, enquiries, tenders, quotations, permits and a health check.
  It adds its own payroll, leaver and site hours, so it also works where a payroll or letters are already there.
- `scripts/demo_order_closing.py` (30 December 2026): two orders that did not arrive in full. The rest of one is
  closed; the other waits for purchasing, for the presenter and for the guide. A script of its own, because the two above
  run only once on a demonstration.
- `scripts/demo_planning.py` (1 January 2027): orders on the planning board, some booked and some waiting, and a material
  plan with a part that is short, one that comes too late and one that is already asked for. Two finished orders for
  handrail posts left offcuts with their own number in the store.
- `scripts/demo_corrections.py` (1 January 2027): puts right sample data that did not fit its project or left a screen
  empty: employee records of every sample person, hours with a work package and a cost, machines of the plant register with
  their bookings, guarantees with their advance, and wrong places, snags and texts. It looks for what is wrong, so data that
  is already right stays as it is.
- `scripts/demo_steel.py` (2 January 2027): one small steel job for the steelwork screens: a canopy of 19 pieces with its 3D
  model, cutting files, mill certificates, three trucks and pieces at every step, a second parts list that waits to be sent
  to the workshop, and a tender priced from the same steel. Run it after `demo_workshop.py`. The files of the drawing office
  come from `scripts/demo_steel_files.py`, which writes them itself.

A coverage check lists every menu without an example, so a new screen cannot be forgotten. Every engineering limit,
rate and permit number is marked as an example. A customer's database receives none of these records, which
`tests/test_customer_product.py` checks.

## Hosted report coverage correction (14 November 2026, R31 live)

R30's live browser audit found sixteen default operational reports without useful
examples. The local expanded fixture was broader than the hosted seed; its counts
were not evidence of live population. The separate
`scripts/complete_demo_report_coverage.py` completes those observed gaps without
rerunning `expand_sales_demo.run`, changing existing titles or reapproving saved
snapshots. It requires the retained marked company, normal owner, exclusive
connection and completed R30 phases. It defaults to rollback and refuses missing
saved examples rather than recreating them. Verification is read-only and checks
actual menu default domains, then zero-write replay.

Use the guarded R31 release, not an ad hoc live shell call. See
[the current report audit and rollout handover](../handover/demo-report-coverage-2026-11-14/README.md).
Every new customer continues to initialize without fictional business data.
Consultant status wording belongs to the shared application; illustrative plant,
finance and mobilisation records belong only to the demo. Technical credentials,
provider connections, audit events and pending approval queues must not be forged
merely to make an administrator's menu nonempty.

The owner-confirmed R31 rollout and all sixteen targeted live browser rechecks
passed. See the linked handover for exact scope and remaining acceptance limits.
