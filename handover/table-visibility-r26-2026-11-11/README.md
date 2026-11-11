# R26 shared text visibility correction — candidate, not deployed

The owner reported overlapping task/responsibility wording on the existing
mobilisation plan. Fresh live inspection reproduced task text 626px wide in a
420px cell. The native renderer's long `td:not(...)` selector beat R25's normal
white-space rule; R25's blanket visible overflow exposed the text over its neighbour.

## Shared correction

- All descriptive native cells wrap, including arbitrary field names, selections,
  relation labels, multiline evidence and nested report widgets. Text widgets
  cannot retain a wider `min-width:max-content` than their cell.
- Preserve reasonable minimum column widths, exact unbroken amounts, dates,
  native editing controls and horizontal scrolling inside the table renderer.
  Long table headers wrap rather than using an ellipsis. Monetary sign semantics,
  red budget alerts, optional columns and data are unchanged.
- Action/status headers grow and cannot flex-shrink below wrapped buttons/states.
  Live preview caught the previous fixed-height header covering the record title.
- Full-width sheets cancel native negative side margins. The Arabic phone form
  previously extended to 398px in a 390px viewport; preview bounds became 8–382px.

Only two runtime files change: branding manifest (20.0.1.17.0) and interior.scss.
No models, records, translations, account credentials, groups, transactions or
permission logic change. No images are added. Native checksum-versioned asset
URLs rebuild on the branding upgrade; no broad cache/data purge is performed.

## Verification and scope

782 portable tests and 18 frontend suites passed. New tests compile the production
SCSS and transform it using the real pinned RTL compiler. A reusable browser
fixture (`tests/fixtures/table_visibility.html`) reproduces the exact native
selector and report sizing. Baseline R25 fails with 2 overflowing cells and a
non-contained header. The corrected stylesheet passes 112 cells, 28 numeric cells,
no clipped headers and a contained action bar at 1920/1280/390px in LTR and RTL.
The read-only browser probe is `scripts/probe_table_visibility.js`.

Actual signed-in preview checks cover mobilisation Tasks/Items in EN/AR, project
task summary, supplier-bill list and an invoice's native responsive cards.
Source inspection includes 191 XML files, 129 form definitions, 212 list definitions
and 36 custom HTML tables across the maintained addons. Those are source counts,
not claims that every screen/role was clicked. Print templates and marketing
pages are not exhaustively accepted by this focused native-ERP correction.
Arabic navigation initially stalled and recovered after reload; this does not
establish browser speed/SLA acceptance. All temporary styles are removed by
closing the agent's tabs. Existing user tabs and business records are preserved.

## Reproduce browser regression

Compile interior.scss with libsass into `corrected.css` in a new private work
folder; compile the same path from commit 907265e into `baseline.css`. Copy the
fixture there as index.html and serve only on loopback. Open `?mode=baseline&dir=ltr`,
then `?mode=fixed&dir=ltr` and `?mode=fixed&dir=rtl` at the three viewport sizes.
Run the exported read-only probe and assert nonzero baseline overflow, then zero
corrected overflow/clipped headers and `headerContained:true`. Do not automate
approval/posting actions to check layout. Retain actual compiler/native CSS rules.

## Guarded owner-run rollout

Use the new `run_public_table_visibility.sh`, not a completed R24/R25 helper.
It requires the exact successful R25 runtime/image/source/private receipt recorded
in verification.json. It changes only the two reviewed files and retains the
3GiB recovery safeguard, matched cold/cloud-verified checkpoints, original-role
isolated rehearsal, 38-user action preservation, financial/Studio/audit integrity,
PDF/performance checks, daily/nightly restores, timers, protected website/OPS and
R25 rollback. It never deletes releases or invokes old cleanup. No demo enrichment.

Direct VM SSH was blocked by earlier automatic approval review; the owner runs
the pinned command in Cloud Shell. Await its receipt and fresh live browser checks
before marking R26 deployed. A source push is not a deployment.
