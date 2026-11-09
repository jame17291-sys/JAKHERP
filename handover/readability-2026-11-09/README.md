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

The hosted private preview now displays the applied correction. See the latest
browser follow-up and final saved receipt below. The owner
ran the pinned `run_private_preview_readability.sh`.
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
receipts remain on the VM. The owner has now confirmed the exact derived image/build and saved passed VM
receipt; authenticated overview presentation is independently confirmed. This update does not perform
public cutover or establish original SQL owner/ACL recovery.

After success, refresh the existing private-preview tab and use the same review
credentials. Do not rerun the original account setup: its guard deliberately
expects the old unmodified image. The original preview stop helper still checks
lifecycle labels, but the retained `-before-readability` container/checkpoint also
need deliberate cleanup only after review. Do not reset/recreate the copy.


### Hosted browser follow-up — 9 November 2026

The owner terminal history shows Ctrl+C during the first run and a later retry
refused by the original-image/container guard. The first run's outcome must not
be inferred from that retry alone. An independently reopened authenticated
private preview DOES now show the patched red attention panel, whole monetary
figures, cleaned JAKH Contracting LLC name and revised sample banner. Its figures
match the previous hosted observations. This confirms presentation is applied
and the private application responds. Do not rerun or weaken the old-container
guard; the derived image is expected to fail that old identity check.

At that browser-only checkpoint, the saved VM receipt was still pending. The
following owner receipt closes the update-operation check, without accepting
all remaining browser/PDF workflows or public cutover.


### Owner saved completion receipt confirmed

The owner returned `passed: true` for source `2035dec4f0ef2aa418cd2787f602002325f3c17c`.
The app runs derived image `sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a`;
private gateway, PDF and PostgreSQL are running. The old app is stopped and retained.
The matched private checkpoint is in operator-home-relative
`.jakh-releases/demo-20261109-r19-preparation/r19-readability-p_ycrtei`,
SHA-256 `a13af12fc81c0b50ac633b84693cb104101bb73393adc3c64817d151673e4728`.
All 13 owner-reported patch input hashes independently match the pinned Git source.

Seventeen tasks added and sixteen labels cleaned. All 431 original accounting
documents, 1,016 journal lines and 1,068 cost entries are preserved. The 215 invoice
partner display labels updated are presentation propagation, not new postings.
Existing users/groups, tasks and credentials are unchanged; no accounting posted.
Private gateway address and port isolation are unchanged; public services were
not changed. The original receipt still flags browser acceptance pending. Keep
original SQL ACL recovery, full host browser/PDF review, fresh final checkpoint
and reset-baseline review as gates before public replacement. Do not rerun the
updater or account setup on the derived image, or remove rollback material yet.

See [sanitized saved receipt](hosted-update-receipt.json).
