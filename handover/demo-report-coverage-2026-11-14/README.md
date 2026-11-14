# R31 report coverage correction — prepared, not live

The signed-in R30 audit opened all **78 report catalogue entries** without an
observed runtime error dialog. It found **16 empty default report presentations**.
The [live ledger](live-browser-checks.json) records 126 focused checks, including
14 Settings sections, ten Data Centre workbook preparation controls, native Arabic,
project Workflow links and real Supplier/Consultant View-as roles. Its passing
navigation checks do not certify every business action or transactional state.

Confirmed improvements include readable portfolio cards and adverse warnings,
linked project Workflow navigation, populated month-end/earned-value reports and
working timesheet analysis. The supplier form changes visible inputs by response
type after its interaction initializes. Consultant access to an unassigned project
and a supplier invoice attachment was denied. No external messages were sent.

The old mobilisation record-2 bookmark now points to an absent practice record;
it produced a missing-record notification, not a runtime exception. Never forge
IDs or reset owner practice to revive a historical bookmark. The new plan below
provides a current example through normal menus.

## Prepared correction

`complete_demo_report_coverage.py` is an explicit offline, additive, demo-only
operation. It uses normal role/workflow actions to add named plant equipment,
approved bookings and diary hours, meter readings, accepted internal hire, hire-in
purchase, draft requests and transfers, a mobilisation plan with its native task
and item template, custody/returnables, fixed asset, draft overhead/landed-cost
workspaces and a presenter expense. It never reruns the sales seeder, standardizes
old titles, reapproves old snapshots or initializes customers with examples.

The shared consultant inspection list now says **Awaiting your decision** or
**Response recorded**, including native Arabic, instead of exposing an internal
resolved-case status as if the consultant had already decided. Existing
conditional approval, evidence, resubmission, final release and security controls
are unchanged. Customer releases receive this shared code correction too.

The sixteen gated report actions cover equipment whereabouts/requests, hire-ins,
plant utilisation/recovery/cost/recharge, site transfers, tool custody, meters,
fixed assets, mobilisation status/assets, overheads, landed costs and expenses.
Default action and search-filter domains must contain rows, followed by a read-only
replay that creates no duplicates. [Local evidence](local-verification.json).

A new disposable legacy fixture passed rollback, committed completion, preservation,
mail containment and all sixteen default action gates. Two native consultant HTTP
workflows passed, including English/Arabic status and external access denial.
866 portable tests and 20 frontend suites passed without skips. The native
completion also rejected superuser and wrong-company business callers. Historical R28/R30 transport tests use
frozen accepted bytes; the R31 transport checks all current archived bytes.

## Owner rollout and acceptance

Use `deploy/release/run_public_demo_coverage.sh` only from the full published
reviewed commit. It accepts **only** the exact R30 source
`47a7c9edef7e3bbf359be5c18308b2a7182ad304`, image
`sha256:948df81fd23f49178d44c747f6af4bdd5c24fa18007b76142d0569681e5b44fb`,
app `jakh-demo-r30-live`, receipt `public-r30-live-0fc79938e308`.

The R31 job retains matched backups, isolated rehearsal, original financial/Studio
and existing user/menu preservation, fresh full-product customer initialization
without demo and matched restore, bilingual compilation, PDFs, timing, cloud
backup/reset restores and the capacity gate. It keeps R30 rollback. The shared
portal overlay contains only its manifest, controller wording and Arabic terms.
No disk resize, deletion, image prune or access expansion is part of this update.

Direct agent SSH was previously rejected by automatic approval review. The owner
runs Cloud Shell; do not access the VM by another route to evade that restriction.
A disconnection does not require rerunning the job: inspect `jakh-demo-coverage-*`
units/journal and its final receipt. Never overlap deployments.

After a successful receipt, recheck all sixteen presentations in the main demo
company and consultant pending/responded labels in EN/AR. Verify mobilisation
long descriptions, task/item forms and horizontal scrolling visually. Preserve
truthful limits: technical logs/provider credentials and empty action queues must
not be forged to satisfy a record count; additional operational gaps need separate
review. R31 and exhaustive browser acceptance remain pending. Main stays at R29
until the combined accepted release is promoted deliberately.
