# Project decisions and controlled Finance drafts — 5 November 2026

The owner authorized implementation of the construction review recommendations
and selected preparation of WIP adjustment drafts after Finance configuration.
This checkpoint adds those workflows to the existing JAKH ecosystem. It is a
source/local-preview checkpoint, not a hosted ERP cutover.

## What is implemented

- **Project overview:** project/company-scoped CVR figures, forecast margin or
  loss, certified versus posted gross billing, an actionable review queue, a
  six-stage billing journey, dated WBS forecast sources and explicit budget
  fallback/staleness indicators. Previous approved month-end movement and frozen
  WIP are distinguished from current figures. No budget or contract basis is
  presented as an invented zero. Currency precision follows the company currency.
- **Billing guidance:** opens an existing draft application or a native scoped
  application form. The overview does not create, approve or post an application.
  Milestones are one evidence source; contract measurement methods remain native.
  Collection links open outstanding invoices rather than inventing cash receipts.
- **Explanations and optional AI:** four deterministic, source-backed explanations
  are always available. The existing AI review integration receives only the
  saved project reference and selected-company context; the server rereads records
  under the current user's rights. Existing consent/provider controls remain.
  No external AI calls are made by simply opening the overview.
- **WIP adjustment drafts:** Finance configures and approves a company policy,
  journal and dedicated asset/liability/revenue accounts with a documented basis.
  No policy/account mappings are silently activated on upgrade. Approved,
  completed month-end snapshots can prepare balanced, idempotent **drafts**.
  Targets reconcile against actual posted, project/policy-attributed balances,
  including native reversals. Forecast cost and original billing remain intact.
  Posting is a separate native Finance action and revalidates amounts, policy,
  period and access. Account mappings freeze on approval; retirement checks all
  company projects for draft/balance blockers, including projects hidden from a
  scoped Finance user. This enforcement returns no hidden balances.
- **PDF evidence in BOQ intake:** retain an uploaded text PDF, its SHA-256,
  page count, page-referenced text and unresolved mapping question. Follow the
  existing structured CSV/XLSX mapping, reconciliation, review and draft BOQ
  commit. Reading a PDF cannot generate quantities, approve a contract or bypass
  the existing import review. Encrypted, scanned/non-text, excessive-page and
  oversized documents fail safely. No OCR or autonomous estimating agent is claimed.
- **Documentation:** 42 bilingual knowledge articles, including the overview,
  WIP adjustments and PDF evidence, plus the existing live permission-filtered
  screen/tab/field reference. Finance configuration is excluded from uncontrolled
  Excel bulk import; PDF attachment evidence uses its controlled intake flow.

## Where to open it

The retained local preview is `http://127.0.0.1:10330/jakh/home`.
Project form → **Project overview**, or the project rows on the executive,
project performance and project overview construction dashboards.
Finance & Accounting → **WIP adjustment policies**. An approved detailed month-end
snapshot → **Prepare WIP adjustment draft**. Tender & Estimating → BOQ intake →
**Read and reference the source documents**.

The populated local practice company has a training-only approved policy, one
unposted WIP draft linked to the Marina Gate October snapshot, and a two-page
PDF evidence example attached to a draft intake. Records avoid repetitive
“demo” labels. The policy's basis explicitly limits it to synthetic training;
it is not a customer statutory accounting-policy approval. No sample journal
was posted, application approved, or BOQ committed by this addition.

## Safety and continuation

The local preview was stopped before module changes and paired private database,
application-files and configuration backups were made. Existing 395 accounting
moves and 935 lines match their pre-change fingerprints; the new WIP draft adds
separate rows. The isolated acceptance database is a different marked target.
Private database/files/credential backups and raw recording are outside GitHub.
GitHub contains maintained source, tests and this sanitized handover.

The website R13 remains live. At the last operator observation cloud ERP remains
r14. The owner successfully built and exported the r16c baseline from `1b03eda`
(see preparation receipt); that archive predates these features. A new pinned
candidate build, dependency/import/manifest checks, restored-data upgrade, PDF,
Arabic/RTL, browser and nightly-reset rehearsal are still required before ERP
cutover. Keep the verified parent backup and rollback image. Do not run the old
R15 cutover controller for this release. Direct agent SSH is restricted; cloud
commands remain owner-executed.

Verification counts, exact scope and remaining limitations are recorded in
`verification.json`. Passing tests are evidence for those checks, not a claim
that every customer scenario or production acceptance has been completed.
