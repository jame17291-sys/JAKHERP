# Material lifecycle — source candidate, 12 November 2026

The owner approved proceeding with the reviewed budget-to-installation design.
Operations 20.0.6.24.0 adds evidence-backed material plans and native inventory /
assurance integration. This is not a hosted release. R25 is the last confirmed
hosted parent; R26 text wrapping remains a separate pending correction.

## Operating path

1. Prepare a material WBS budget with an actual tracked product, stock unit,
   quantity and rate. Preserve the approved estimate / BOQ history.
2. Prepare a Material plan from the WBS **Budget basis** button or Stores &
   Inventory → Material plans & approvals. Link current approved quantity study,
   specification and material submittal revisions. Record manufacturer/model,
   specification comparison, rate quotation/revision and date. The source study's
   real approver/date is displayed; no approval is inferred from an attachment.
3. Allocate net quantities to floors/zones with drawing/schedule references.
   Enter a justified waste percentage and separate maintenance spares. Serial
   allowances round up to whole pieces. Default new-plan waste is zero.
4. Submit; a different Director/Finance user approves. Gross quantity and amount
   must reconcile to the material budget. This never edits released budgets.
   Approved plans/allocations are immutable. A replacement identifies the previous
   approved plan and reason, retaining the old plan and installation history.
5. Controlled project procurement cannot exceed the current plan's gross quantity.
   Completed supplier receipts are linked to exact lot/serial move lines. QA closes
   an inspection with explicit Accepted/Rejected, signed-response reference and
   attached evidence. Release requires Accepted and matching project/WBS/source.
6. Controlled site issues require an accepted receipt release for the actual lot /
   serial, within inspected quantity and net+allowance capacity. Uncompleted
   returns do not restore capacity; maintenance spares are not available to issue.
7. Record installation against a completed issue to the exact floor, stock source,
   receipt inspection and opening. A serial is one piece. Duplicate active
   openings/serials and excess floor quantities are blocked. A current approved
   method statement and ITP are required. Revisions superseding the evidence block
   further procurement/installation until the plan is reviewed.
8. Close the installation inspection against that exact installation. Record its
   result. Rejection requires a linked NCR/snag; it does not create scrap. Every
   decision is append-only; reinspection keeps the original rejection.
9. For replacement, record the original item's removal/disposition, then record
   the replacement at the same opening, linked to the original. Rework may retain
   the original piece. Returns reference the reviewed original issue return.
10. For scrap after issue, reverse the original issue using its approved return,
    then use native stock scrap. Link the completed disposition and record removal.
    The scrap destination needs Finance's native expense valuation configuration.
    A red Finance review remains until **Reconcile posted scrap cost** associates
    its exact existing posted expense with the project. It creates no second
    journal. Repeated reconciliation is idempotent. Net issued quantity plus
    recorded scrap remains consumed; scrap does not silently replenish allowance.

## Example: 20-floor window package

A reviewed schedule requiring 40 windows on each of 20 floors means 800 net
pieces. An explicitly approved 3% breakage allowance adds 24 pieces; 10 separate
maintenance spares gives 834 planned purchases. The budget must reconcile with
834 multiplied by the approved material unit rate. This is an illustration, not
an engineering quantity recommendation or a fabricated project approval.

Each installed window uses one serial and an opening such as F12-East-W023.
Floor allocations remain 40; the 24-piece allowance does not authorise extra
openings. A broken piece is removed with its reason and actual disposition;
its replacement links to the original opening. A consultant rejection creates
inspection/NCR history and requires correction/reinspection or replacement;
it never automatically approves work or writes off stock.

## Verification

- 782 portable tests passed; 18 frontend suites passed with the pinned native
  source and RTL compiler available.
- Fresh marked synthetic database: 356 combined Operations / Assurance tests,
  zero failures and errors. Includes 16 new material lifecycle tests and the 19
  existing material completion/accounting regressions. The fresh acceptance
  database had Arabic activated before the bilingual suites.
- Local browser: four plan tabs and two installation tabs opened in EN/AR;
  Arabic RTL observed; no error dialogs in that scoped check. Actual stock
  reference and document code/name/revision labels were inspected after update.
- Responsive checks observed narrow and wider layouts, but browser viewport
  tooling did not reliably preserve requested fixed dimensions. Full fixed-size
  desktop/mobile acceptance remains pending; do not infer all ERP pages passed.
- Synthetic preview screenshots/credentials/databases remain local; they are
  not publication candidates. No hosted service or customer data was touched.

## Boundaries and rollout requirements

- Opt-in per approved WBS/product plan. Existing projects, financial facts,
  posted journals, users and budgets are not backfilled or rewritten.
- The existing generic 5% budget-line warning remains for legacy unplanned lines.
  Planned lines use the explicit approved allowance; their legacy field is hidden.
- The controls govern JAKH project requisitions/issues and these installation
  records. They do not assert that every native administrative stock operation is
  blocked, automatically assess technical compliance, or provide electronic
  external-consultant signing. QA records the attached authorised response.
- A receipt release covers its actual completed move line; split inspected / held
  quantities into native receipt lines, not an unverified partial acceptance flag.
- One material plan uses one specific product and stock unit. Area conversions,
  component/assembly genealogy and alternate product substitutions require their
  own reviewed engineering basis; do not infer them from a serial number.
- No live data was changed and no historical approvals were fabricated. Demo
  examples used by tests are isolated and transactional.
- A new transport must explicitly admit only the two new menu/action identities
  in material_lifecycle_candidate.py, preserve all existing roles/action scopes,
  and prove bilingual forms, stock/cost regressions, PDFs, timing and backup/reset
  recovery on a copy of the observed current host. Do not weaken old release guards
  or rerun R24/R25/R26 helpers to deploy this feature.
- Browser/mobile acceptance and host rehearsal remain separate from compiled view
  and transaction tests. No final deployment command is issued for this source
  candidate until those requirements are met.

## Combined deployment follow-up

The owner confirms R26 was not executed. The combined R27 controller and pinned
transport are now prepared in the material-release-r27 handover. They retain
exact R25 identity checks and allow only the two specific additive menu actions.
Hosted execution/receipt and browser acceptance remain pending.
