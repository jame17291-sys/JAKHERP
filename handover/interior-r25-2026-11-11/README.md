# R25 completed on the host — 11 November 2026

The owner-run successful receipt is in `hosted-r25-receipt.json`. R25 is now the
confirmed live parent. The receipt validates 406 visible window actions and
retains explicit browser/business-write acceptance limits. Do not rerun its helper.
The later R26 shared text correction supersedes the candidate follow-up below.

# R25 interior refinement — verified candidate, not deployed

The owner approved applying the ten-view interior review as a shared usability
standard. R24 remains the last confirmed live release. Do not rerun its helper.
Use `deploy/release/run_public_interior.sh` from this committed source for R25.
Direct agent SSH remains unavailable after the earlier automatic approval review;
the owner executes the pinned Cloud Shell transport.

## Resulting behavior

- Native forms use the available width, readable labels and exact monetary cells.
  Large tables scroll within their container instead of squeezing amounts into
  ellipses. Optional columns remain recoverable. Empty form headers disappear.
  The chatter/audit trail remains below the form rather than reserving a side column.
- Projects start on Overview with native task completion and next actions.
  The explanation distinguishes closed tasks from certified/physical progress.
  Existing cost/billing/approval workspace, Workflow, location, imports and setup
  remain accessible; no financial progress is invented from task counts.
- Won opportunities emphasize the awarded project/contract; repeat quotations
  remain available. Estimates show a single totals summary and move pricing
  controls to Pricing setup; advanced BOQ columns remain optional.
- Contracts have a two-column identity, value summary, leaner BOQ defaults and
  a secondary Approval policy tab. Frozen policy controls and reviewer rules stay
  intact. Every source/drawing/measurement action remains available.
- Requisitions show Open purchase order when linked. Create purchase order is
  restricted to approved unlinked requests. Hire/lease columns appear when any
  line requires them; no budget-reservation rules change.
- Invoices keep Pay separate from Send/Print and group native Credit Note, Debit
  Note and Reset to Draft under Corrections, preserving native modifiers/security.
  Account/unit columns are optional; journal items and the tax summary remain.
  `account_debit_note` is now an explicit operations dependency; it is already
  installed in the accepted R24 runtime and synthetic rehearsal.
- WBS identity is compact and category overruns are explained separately from
  overall forecast variance. Negative credits/retention are not mislabeled as
  budget errors. Existing red amounts/rows/labels are retained bilingually.
- BOQ reports put four whole-project measures before detail, with Progress and
  billing / Forecast review / Data quality tabs. Warnings, zero/unallocated rows,
  source facts, exports and calculation basis remain intact.
- People & HR promotes only already-visible native Management/Directory leaves.
  Other HR/admin branches remain. Public/private directory cards use existing
  photos and reliable initials fallback without inventing or widening access.

## Evidence and limits

Read verification.json. Final local portable suite: 778 passed, no failures,
errors or skips; 18 frontend suites passed. Twelve focused native tests passed
in a newly restored synthetic copy, including a technical-role financial boundary
and purchase/hire column behavior. The actual combined rollout acceptance hook
also ran: 183 JAKH models and 404 visible window actions compiled bilingually,
58 project Workflow actions checked, bilingual red renderer passed, 27-user menu
scope unchanged. All acceptance writes were rolled back.

Browser work covered 81 tab visits (including repeats) across the reviewed forms,
EN/AR linked navigation, red Arabic amounts and public/private directories with
61 cards each. Actual Arabic direction was verified as RTL. At the measured
1440px desktop viewport the invoice table fit its 1094px content area with no
numeric clipping. Narrow layout was inspected at actual 300px and 552px widths;
tables may require horizontal scrolling and this is not a WCAG certificate.

The browser caught and corrected missing template `this` bindings, the renderer's
inline fixed table layout, and an outer native group incorrectly sized as four
columns. The local native server initially lacked RTL compiler PATH even though
the standalone compiler tests passed. The final server was corrected and R25
now verifies the actual native asset conversion rather than trusting a `.rtl` URL.

This is not exhaustive business-transaction, every-role or live acceptance. The
47 visible client/server actions are inventoried, not automatically invoked:
some create, approve or post records. Existing managed-service and demo-quality
gaps in the earlier 33-row register remain open. No live ERP/website/OPS data,
credentials or configuration were changed by the local work.

## Guarded publication

The new wrapper accepts only the running, committed R24 image/source/receipt:
`jakh-demo-r24-live`, `public-r24-live-a14dde2933bd`, source
`a3ca92a997a5081d2c1efdc8ae36a3bb8e0fbea8`, image
`sha256:6fc3254a438a3de78b067faeb1cd025f26a18a873756ef8039298cd1d68f5c3d`.
It retains the 3GB capacity guard, matched cold/cloud-verified checkpoints,
isolated original-role rehearsal, financial/Studio/audit/menu preservation,
PDF/timing checks, daily/nightly restore tests, protected website/OPS checks and
rollback parent. No demo enrichment or failed-R24 cleanup is invoked.

New runtime files are explicitly enumerated. The shared overlay refuses any
undeclared new path, updates hashes/byte counts for declared files and re-verifies
the runtime manifest. Portable tests execute both allowed and denied paths.
All transported dependencies have pinned checksums. The systemd job survives
Cloud Shell loss; never start a duplicate. Collect its final JSON and fresh live
browser checks before describing R25 as accepted.
