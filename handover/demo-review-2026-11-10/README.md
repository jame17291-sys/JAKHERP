# Company-context correction for demo preparation

The owner-supplied saved traceback identifies `protected access` verification,
not demo account permission failure: `with_user` retained the owner's selected
demo company for other users. Native company validation correctly rejected a
user who did not belong to that company. The audit now selects each user's own
`company_ids` explicitly before checking protected models. It does not use sudo
for that check, grant a company or remove any record rule.

`local-company-scope-proof.json` records the exact release payload on a native
synthetic fixture with a new manager restricted to another company: the old
context reproduced AccessError, corrected completion passed, wrong-company
access remained denied, identities/companies and posted financial facts were
unchanged, no mail was queued, and the repeat was idempotent. The identity
baseline flushes pending native computed fields before taking its fingerprint.
The portable company-context regression and all 59 publication tests passed.

The combined update is ready for an owner-run retry. Its hosted completion and
public cutover are still unconfirmed; all backup, canonical-menu, identity,
financial, restore, PDF, speed and routing gates remain in force.

# Hosted R23 preflight: menu scope passed; demo completion stopped

The owner-run `c141f95` job `jakh-form-navigation-20261110T124453` passed
canonical action preservation for all 38 hosted internal users. It also passed
FORM_CHECK before failing at the separate demo-completion CLI. The trace points
to `upgrade_checked` line 357, not the earlier menu mismatch. Public upgrade or
routing were not reached. Do not rerun the whole release to read this error.
`inspect_demo_showcase_failure.py` reads only the recorded operation log and
parent status, exporting software frames and whitelisted non-record reasons.
That subsequent diagnostic identified the company-context issue described above.

The owner also attempted the original R23 command at `a311818`. It stopped
in checksum validation, before systemd job creation: a blank line terminated a
continued `printf`. The wrapper is corrected and a regression now executes the
actual checksum pipeline against all 47 files, rather than relying on Bash
syntax validation. The corrected menu preflight below is now prepared for a
controlled retry; it must prove hosted access preservation before publication.

# Corrected preflight after saved R22 review

The owner supplied the saved R22 comparison: 38 users checked, 27 affected,
75 menu/action types added and none removed; original parent running. This
narrows the problem to newly visible shortcuts; it does not by itself prove
that every addition is authorized.

The revised comparison records the original visible shortcuts, then runs a
canonical baseline probe under the original image. Only derived `parent_path`
values are reconstructed from unchanged parent links inside a SAVEPOINT. All
other menu columns must fingerprint identically, and ROLLBACK must restore the
exact original rows before the probe returns. No role, menu group, action,
workspace selection or account is changed by the probe.

The candidate must match the original image's canonical action scope exactly;
every originally visible shortcut must remain. A difference without stale paths,
an unaccounted addition/removal, failed rollback or changed policy still blocks
publication. The four previously reviewed landing headings remain the only
excluded actions. This is not an allowlist of the 75 observed additions.

`local-canonical-menu-proof.json` records a native reproduction: 22 deliberately
bad Fleet paths, 14 recovered preexisting shortcuts, canonical baseline equal
to the healthy original, exact rollback, and zero post-upgrade differences across
27 synthetic internal users. The 14 native navigation/workspace tests passed.
The hosted 38-user explanation remains pending; the owner-run preflight must
prove it before any public database upgrade is allowed.

R22 has no accepted hosted receipt and is explicitly refused as a parent or
rollback destination. Automatic review rejected expanding rollback selection to
R22; that expansion was not applied. The confirmed R19 parent remains supported.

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
feature activation. Publication/controller tests: 59; diagnostic tests: 5;
scroll tests: 7; actual RTL tests: 6; navigation frontend: 50 assertions. Dashboard
loader and overview search/pagination/drilldown/error regressions passed.

This is source/native engineering evidence, not a hosted visual acceptance claim.
After the owner-run R23 completes, check the actual signed-in desktop and mobile
pages, English/Arabic, report scrolling, card/table readability, owner access and
PDFs. The release separately gates warm native response-time regression; this
alone cannot establish public browser speed or capacity.

## Guarded owner-run update

Use `deploy/release/run_public_form_navigation.sh` at the exact published R23
commit. It accepts only known completed R19/R20/R21 parents; explicitly refuses unverified R22, refuses an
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
