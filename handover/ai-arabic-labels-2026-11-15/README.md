# AI review panel: Arabic gaps fixed — 15 November 2026

**Source and tests only. Not released, not deployed. Nothing changed on the live demo.**

Found in the checks-only browser check (`handover/ai-review-checks-only-2026-11-15/`, screenshots
12 and 15): in Arabic the AI review panel showed measured values such as "Index: 0.75 · Red below:
0.9", and "At a glance" on a project showed Currency, Sale Order Amount Total, Estimated Cost and
Real Cost in English.

## What was wrong and what changed (`jakh_ai 20.0.1.4.2`)

| Gap | Cause | Fix |
|---|---|---|
| 18 measured keys in English | No entry in `MEASURED_LABELS` (`lib/checks.py`); `review.py` fell back to `key.replace('_', ' ').capitalize()`. 11 literal keys (`amber_below`, `days_to_decide`, `due`, `forecast_margin_percent`, `index`, `party`, `red_below`, `remaining_without_this`, `requested`, `step`, `waiting_since`) and the 7 certificate dry-run amounts passed straight from `services.certificate_amounts` (`cumulative_gross`, `previous_gross`, `period_gross`, `retention_amount`, `recovery_amount`, `other_deductions`, `net_before_tax`). `open` and `escalated` already had labels. | `_lt` labels plus Arabic entries |
| Code values in English | `forecast_basis` (`approved_forecast`, `budget_fallback`), claim `next_step` (`notice_due`, `detailed_due`), claim `party` (`contractor`, `employer`), PO `budget_check` (`block`, `warn`) were shown as "budget fallback" etc. | `MEASURED_VALUES` entries plus Arabic |
| Status and review stage codes | `gen.stale_state` `state` and `ipc.review_waiting` `stage` showed the raw code ("submitted") | `review.py` shows the record's own selection label, in the person's language (`MEASURED_SELECTIONS`) |
| "At a glance" in English | **A JAKH label path, not a missing native load.** `_jakh_ai_glance_form` took the first form fields, which on the project form include hidden technical fields (`project.currency_id`, `sale_project` `sale_order_amount_total` and `real_cost`, `sale_project_margin` `estimated_cost`). The engine marks them `export_string_translation=False`, so no Arabic exists for them in any catalogue. | The glance skips fields marked `export_string_translation=False` |

26 new `ar.po` entries, all `#. module: jakh_ai`, `#. odoo-python`, `code:addons/jakh_ai/lib/checks.py:0`.

## Tests

- New portable `tests/test_ai_review_static.py::test_every_measured_key_and_code_is_written_out_for_the_person`:
  reads every `measured=` key from `lib/checks.py` and `models/collect.py` (dict literals and names
  assigned one), plus the keys `certificate_amounts` returns, and fails on any key without a label,
  any label no check emits, any fixed code without a value text, and any new `measured=` expression
  it cannot read. It also covers the record codes (claim party and next step, company budget check).
  It fails on the old `checks.py` (18 keys missing).
- New native `TestAiArabic.test_arabic_measured_labels_codes_and_glance`: every label and value
  translates to Arabic with the catalogue loaded; panel rows for index, status, claim time bar,
  certificate dry run, WBS and PO checks read in Arabic; a status code reads as the status label;
  the project "At a glance" has no technical field.
- `tests/test_public_form_navigation_update.py` requires every source manifest to equal the
  latest release recipe's version. With no release recipe yet, 20.0.1.4.2 is listed there as a
  pending source-only candidate; the test fails once a release carries it, to remove the entry.
- Results: see `verification.json`.

## Shipping it

Needs its own owner-run guarded release **chained after R38** (`37d2e7b`), and **after R39** if the
performance-review release (`3838e10`) exists by then: this branch is cut from
`work/demo-readiness-2026-11-14` (`3fdd055`), whose `jakh_ai/lib/checks.py` already carries the
`3838e10` changes, so shipping it before R39 would also ship those. The release must upgrade
`jakh_ai` (20.0.1.4.2) so the new Arabic terms load; runtime files: `__manifest__.py`,
`i18n/ar.po`, `lib/checks.py`, `models/collect.py`, `models/review.py` (no field, view, access,
data or migration change). Stored reviews keep their old rows until they are recomputed. No
`deploy/release/*` file was changed.
