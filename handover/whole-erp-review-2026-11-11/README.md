# Systemic ERP review — R24 candidate, not live acceptance

The owner asked that yesterday's and today's observations become ERP-wide
rules, not screenshot-specific patches. `verification.json` retains all 31
earlier requirements and today's two concrete defects, without closing missing
service capabilities or demo-data acceptance by assertion.

## Changes and source evidence

- 53 incomplete window-action dictionaries across 31 Python files now provide
  the views array required by the browser. All 70 maintained literal window
  actions are covered by the cross-module contract regression. Single linked
  records switch both view_mode and views to form together. Existing domains,
  ACLs, record rules and financial permission checks are retained.
- The shared journey widget uses native object-button processing; invalid or
  unsaved records do not navigate. The same fix covers projects and CRM.
- WBS cost-category overruns have red amounts, danger rows, explicit labels and
  a bilingual warning. CVR detail marks stale forecasts below actual cost,
  forecasts over budget and losses; BOQ results prominently warn about a final
  forecast below actual cost. Signed credits/reversals are not indiscriminately
  coloured as errors. No approved forecast or posted financial fact is rewritten.
- Portfolio cards identify currency; earned-value comparison lines explicitly
  disable stacking. Won/closed tenders hide bid-decision controls.
- Native tables use larger text with less wasted row padding; scoped report
  selectors cover classes placed on either native view root or renderer, allow
  monetary widths, and retain row identity during horizontal scrolling.

Local checks: 765 Python tests, zero failures/errors/skips, with actual pinned
native source and RTL compilation; all 17 frontend suites pass. These do not
constitute a new native business-database regression or deployed acceptance.
No claim is made that a new GitHub Actions run has passed.

## Exact current parent supplied by the owner

R23 is running as `jakh-demo-r23-live`, image
`sha256:7e30bbb9a47a537d83b628abb234951ca27d2d3b302c161b3c519d0e9d6c9907`,
source `1d912265709ee59a0d929fc47908c7db32bf660e`, completed receipt directory
`public-r23-live-350f59b9a7f5`. The owner reported 3.5 GB free. That receipt's
successful backup/reset checks are historical, not a fresh backup-age monitor.

## R24 owner-run execution and acceptance

`run_public_erp_review.sh` transports every overlay/dependency file with an exact
checksum and starts a journalled systemd job that survives Cloud Shell loss.
`update_public_erp_review.py` accepts only this exact running, committed R23 and
its matching successful receipt. It reuses all original-role cold recovery,
cloud readback, Studio/accounting/audit/user-menu preservation, governed PDF,
performance, nightly/daily restore, timer and protected website/OPS gates.

The isolated acceptance hook compiles accessible nonabstract JAKH model forms
in both languages, exercises project Workflow action/view/ACL contracts, checks
the actual bilingual overrun renderer, and rolls back transient report changes.
The demo-enrichment step is disabled for this correction; no reseeding or new
financial facts are part of it. Original R23 stays retained for rollback.

Do not rerun the completed R23 helper. Do not launch a second R24 while its job
is active. The full receipt and subsequent browser click-through are required;
native compilation is not proof that every clickable UI path works.

## Still open and retained

Detailed demo task/milestone/closing-date consistency and richer activity trends
remain a separate controlled fictional-data revision. Current-image fresh
customer provisioning, device sessions, strict monitored recovery-point age,
fleet orchestration and owner commercial settings remain open requirements.
They are listed explicitly in the 33-row coverage register and are not declared
implemented by this UI release.

## Initial R24 startup failure and correction

Owner-run source cf693fd2e609d626b325f395fb34066b729fd025 stopped in
jakh-erp-review-20261111T075540.service with TypeError during select_parent.
The command logger had WORK=None before its first docker inspect. The receipt
reports phase not started and public_stop_started=false; no cutover occurred.
The controller now creates its private operation journal before parent selection.
A regression executes main startup through the real inspection runner with a
local subprocess fixture, verifies private directory/log permissions, and stops
before any service mutation. The full 765-test suite passes with this correction.
The accepted parent and every deployment gate remain unchanged. R24 still needs
owner-run execution and live browser acceptance.
