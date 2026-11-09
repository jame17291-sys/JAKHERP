# Readability and private-review corrections — 9 November 2026

The owner requested simple, friendly screens with readable cards and highlighted
red alerts for items needing attention. This is an incremental correction in the
existing JAKH ecosystem; native financial/approval/security rules are unchanged.

## Implemented

- Project overview responds to available content width beside the sidebar.
  Whole numeric amounts remain together, with an explicit currency label and
  full precision. No rounding to abbreviated millions, clipping or ellipsis.
- Pending queues, older forecasts and a forecast loss appear in a red **Needs
  attention** panel, with text, counts, icon and ordinary scoped source links.
  It does not assert that every pending invoice is overdue. Empty queues are not
  red. All-clear text is limited to the queues the user may access.
- Shared native forms get clearer section headings, readable labels and distinct
  red danger, amber warning and blue information notices. Mobile construction
  dashboard cards also reserve sufficient width for whole numeric tokens.
- Before Finance approval, certificate lists show the next review and leave
  approved-total cells blank. Forms explain that totals and period-quantity
  snapshots are calculated at approval. Unfrozen snapshot columns are hidden;
  cumulative measurements, review evidence and editable deductions remain.
- The sample banner no longer promises an active nightly reset in every copy.
  Its shared-information/fictional-data notice remains visible when enabled.
- `scripts/refine_sales_demo.py` runs offline only in the explicitly selected,
  marked sales-scenario company. It cleans bounded company/partner/record names
  without changing user logins, emails, document numbers, quantities, attachments
  or financial states. Shared cross-company partner use stops the operation.
  Empty project boards receive assigned work-package tasks and use the project's
  existing stages. Existing tasks and the separate practice company are preserved.
  A saved marker makes retries read-only and rejects missing/moved saved samples.

Versions: operations `20.0.6.20.0`, branding `20.0.1.15.0`.

## Verification

- The portable Python regression run ran 662 tests: 626 passed and 36 optional checks
  skipped (socket-based checks ran with local test permissions).
- All 16 frontend suites passed, including new pending/loss/stale alert logic,
  unavailable-versus-zero handling, exact English/Arabic amounts and scoped links.
- Eight compiled label/layout tests passed. Both changed construction sheets
  compiled with libsass and the actual pinned rtlcss 4.3.0/native configuration.
- A NEW restored fictional sales fixture passed module upgrade and eight native
  form/list compilations. Final sample refinement added 17 tasks across the six
  same-company projects, reused project-owned stages, removed two deliberately
  introduced legacy label examples and passed an unchanged repeat run.
- All 395 original accounting documents, 935 journal lines and 1,031 project
  control entries were preserved. Twenty invoice partner display labels followed
  the expected name cleanup; no amount/state/source changed. Existing user rows
  and access-group memberships were fingerprinted and stayed unchanged.
- Actual authenticated local native browser: red attention panel, readable cards,
  real task cards and six-project navigation, approval list/form explanation,
  English and Arabic text. The six amounts fit at observed 888px and English
  mobile 390px; fresh native RTL assets mirrored the sidebar to the right at
  888px. At an observed 300px Arabic viewport, card amounts still fitted; a 7px
  root scroll extent from off-canvas layout/debug mode was observed, with no
  visible overflowing content. This is not an exhaustive device certification.
- The local browser first reused cached RTL CSS generated without the compiler.
  Correct compiler PATH, derived-asset rebuild and native debug asset verification
  established actual RTL. Missing JS translation flags were corrected and the
  new attention strings were observed in Arabic. Never call an RTL skip a pass.
- Five update-tool guard/rollback/manifest tests passed. They reject live mounts, public
  ports, external networks and unsafe archives; runtime file closure/provenance is verified. Simulated upgrade and startup
  failures restore all three matched private directories and the old application.

## Hosted status / owner step

The already-open hosted private preview still uses the accepted original R19
image until the owner runs the pinned `run_private_preview_readability.sh`.
The tool derives a small local image from that R19 base, verifies the original
runtime manifest, updates the changed-file hashes and records the exact source
overlay. It copies only the listed
presentation files and sample script, and cold-checkpoints the exact private
PostgreSQL/data/control directories before upgrade. It retains the original
container, private IP, internal network, gateway and credentials. It publishes
no ports and does not stop/change public ERP, OPS, the website or their databases.
No new 445MB image upload or new preview creation is needed.

The operation refuses any target other than the exact retained preview. Failure
restores the old application AND its matched database/files checkpoint, rather
than treating a source rollback as a database rollback. Private diagnostics and
receipts remain on the VM. The derived image/build, host update and subsequent
browser confirmation remain pending owner execution. This update does not perform
public cutover or establish original SQL owner/ACL recovery.

After success, refresh the existing private-preview tab and use the same review
credentials. Do not rerun the original account setup: its guard deliberately
expects the old unmodified image. The original preview stop helper still checks
lifecycle labels, but the retained `-before-readability` container/checkpoint also
need deliberate cleanup only after review. Do not reset/recreate the copy.
