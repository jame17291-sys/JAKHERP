The owner also attempted the original R23 command at `a311818`. It stopped
in checksum validation, before systemd job creation: a blank line terminated a
continued `printf`. The wrapper is corrected and a regression now executes the
actual checksum pipeline against all 47 files, rather than relying on Bash
syntax validation. This transport correction does not lift the menu-access hold.

# Deployment hold after owner R22 output

The owner subsequently supplied the older `8fc10b6` R22 run, not R23.
It failed the isolated menu/action reachability comparison again. No public
upgrade/cutover was reached. R23 is on hold because it includes that same
navigation source. The saved reader `inspect_saved_menu_mismatch.py` inspects
`public-r22-live-b2d28c152157` without rerunning any rehearsal, stopping services
or copying a database. Do not interpret the local 27-user proof as proof of the
hosted 38-user state. Earlier parent-path hypothesis has not resolved the hosted
failure and must not be presented as its confirmed cause.

# Consolidated demo review — source R23

The owner's 10 November messages are one release batch. Last confirmed hosted
receipt remains R19; neither R22 nor this R23 is declared live without its owner-run
receipt and browser acceptance. Do not rerun an older deployment concurrently.

## Implemented together

- Portfolio Health opens in native project cards with full names and amounts,
  red loss/fade/exception notices, and a read-only detail form. Its list opens
  with focused columns; other measures remain optional. Monetary totals across
  different currencies are not added together. A removable financial-activity
  filter omits empty internal projects from the opening portfolio.
- CVR and BOQ/building forms use full width and compact spacing. The default
  tables show fewer columns, preserve horizontal scrolling and complete amounts,
  and keep supporting measures available. CVR calculation guidance is secondary;
  genuine allocation/forecast warnings remain visible.
- Construction/Saved overviews have larger text, tighter panels, readable tables
  and red overdue counts. Duplicate overview tabs are hidden because the main
  sidebar already offers them. Spreadsheet detail remains accessible.
- Executive Portfolio's live error was reproduced in a signed-in browser:
  `TypeError: ctx.Number is not a function`. Conversion now happens in the
  component helper, not an unbound Owl global. The spreadsheet navigation panel
  is explicitly hidden in overview mode, retained in spreadsheet detail mode.
- Marked sales-demo completion fills only missing expected closing dates, uses
  native activity completion without notifications, and reconstructs four
  complete periods of native cost snapshots from dated ledger facts. Existing
  snapshots remain untouched. Historical figures are approved now, not falsely
  represented as historical approvals. Earned-value views read these snapshots.
- Explicit installed demo capabilities: project stages, sales discounts,
  pro-forma quotations, lot/serial tracking, packages and inventory warnings.
  Company presentation adds quotation line numbers and product images, retaining
  30-day quotation validity. Existing multiple locations and units of measure
  were already enabled in the test fixture. No module downloads, provider
  activation, live payroll/bank/email setup or accounting-policy changes.
- Includes prior direct CRM order/contract/project links, secondary workflow,
  ordinary contract approval guidance, secondary bounded map, grouped navigation,
  menu-index consistency repair and report-hub scrolling correction.

## Evidence

`local-showcase.json`: exact embedded release payload on the isolated original
synthetic fixture: 15 additional snapshots, 18 completed CRM activities, five
closing dates, six installed feature flags enabled. Repetition is idempotent.
Original posted journals, journal lines and project-control facts match exactly;
account identities/credentials/company access and protected model access remain
unchanged; no mail queued. Every change rolls back on a failed invariant.

`local-views.json`: eight normal-owner EN/AR portfolio/CVR/BOQ views compile,
18 native activity-report rows and 60 earned-value rows exist after completion.
Native tests: 38 report/snapshot workflow tests, zero failures/errors. Phased
navigation test: 27 internal users, zero changed action scopes before explicit
feature activation. Publication/controller tests: 54; diagnostic tests: 5;
scroll tests: 7; actual RTL tests: 6; navigation frontend: 50 assertions. Dashboard
loader and overview search/pagination/drilldown/error regressions passed.

This is source/native engineering evidence, not a hosted visual acceptance claim.
After the owner-run R23 completes, check the actual signed-in desktop and mobile
pages, English/Arabic, report scrolling, card/table readability, owner access and
PDFs. The release separately gates warm native response-time regression; this
alone cannot establish public browser speed or capacity.

## Guarded owner-run update

Use `deploy/release/run_public_form_navigation.sh` at the exact published R23
commit. It accepts only known completed R19/R20/R21/R22 parents, refuses an
in-flight maintenance lock, verifies every transported file, creates cloud-
verified matched recovery copies, rehearses original roles/ACLs and strict
business/Studio/action preservation, then runs the explicitly authorized demo
completion. It repeats those steps on a fresh final checkpoint before routing.
The new nightly golden includes the completed demo. Backup/restore, governed
PDFs, public HTTP/websocket, native performance and timers remain required.
Website and OPS stay on their original images. Interrupted jobs continue under
systemd; inspect the printed unit instead of starting another copy.

Earlier automatic approval review rejected direct agent SSH. The VM execution
therefore remains an owner-run Cloud Shell step, not a new publication approval.
