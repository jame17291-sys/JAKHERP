# R40 browser-check fixes — source only (16 November 2026)

**Not deployed.** The flattened base image R41 is live since 16 November 2026, 19:33 UTC (no product
changes; merged into `work/demo-readiness-2026-11-14` at `2e9251a`). These fixes ship in a later release
(R42 or later), chained on R41.

Branch `work/r40-ui-findings-2026-11-16`, cut from `35fbc0e` and rebased onto `2e9251a` (R41 live).
Findings: `handover/brand-grants-r40-2026-11-15/live-result-summary.json`, key `browser_checks_20261116`.

## What changed

| # | Finding (live R40) | Fix |
|---|---|---|
| 1 | Portal counts used fixed plurals: "1 submittals", "1 NCRs", Arabic "1 طلبات اعتماد" | Counts are built from singular/plural forms in both languages. Arabic follows the CLDR number forms: one and two in words ("طلب اعتماد واحد", "طلبا استيضاح"), 3–10 plural ("3 طلبات اعتماد"), 11–99 singular accusative ("12 فحصًا"), 0 and 100+ singular. Also fixed: "1 days late" (RFI/submittal heading, milestone rows) and "N overdue" on the consultant project page. `jakh_core/plural.py`, `jakh_portal/controllers/views.py` (`COUNT_FORMS`) |
| 2 | Project cards showed "3 Tasks" in English on Arabic screens | The task label gets Arabic "مهام" ("3 مهام"; indefinite after a count, not the heading form "المهام") for new projects at creation, for existing projects in the jakh_core 20.0.2.31.0 upgrade, and when Arabic is switched on later. A label someone typed (for example "Activities") is never changed. `jakh_core/models/project_language.py` |
| 3 | Task stages "New", "In Progress", "Done", "Cancelled" had no Arabic | Same mechanism: جديد, قيد التنفيذ, منجز, تم الإلغاء (wording already used in jakh_core). The sample stages from `scripts/refine_sales_demo.py` ("To plan", "In progress") get بانتظار التخطيط and قيد التنفيذ. Only stages whose text is still one of these default words are filled; typed stages are left as typed. That script is a frozen historical helper and was not changed; the upgrade covers any stages it made. |
| 4 | Long English project names in RTL cards were cut at their start ("…er — 20-floor glazing walkthrough") | The card's name takes its own direction (`dir="auto"`), so an English name on an Arabic screen is shortened at its end ("Crescent Tower — 20-floor gl…") and an Arabic name on an English screen keeps reading right to left. `jakh_core/views/project_language_views.xml` (inherits `project.view_project_card`, so the stage-grouped card gets it too) |
| 5 | English portal dates are US month/day (11/17/2026); Arabic is day/month | **Proposal only — nothing changed.** See below. |
| 6 | `<html lang>` was empty on portal and staff pages | `web.layout` now writes `lang="en-US"` or `lang="ar-001"` from the active language (the same form the printed reports use; the web client's own reader turns it back into `en_US`/`ar_001`). Applies to sign-in, staff, portal and every other page on that layout. `jakh_branding/views/branding_templates.xml` |

Versions: jakh_core 20.0.2.30.4 → **20.0.2.31.0** (new upgrade step), jakh_portal 20.0.3.0.4 → **20.0.3.0.5**,
jakh_branding 20.0.1.20.1 → **20.0.1.20.2**. No other addon changes. No vendor name in any new visible text.

## For whoever prepares the release (R42+)

- Chain on R41: `import update_public_flat_base as R41`, accept only the live R41 (image
  `sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823`, receipt
  `public-r41-live-e072c5b93d87`, app `jakh-demo-r41-live`), set `U.build_overlay = R41.COMPACT_BUILD`
  (see `handover/flat-base-r41-2026-11-16/README.md`), and add the three versions above to `VERSION_CHANGES`
  (they are also in `deploy/release/r40_ui_findings_candidate.py`).
- Inherited acceptance pins all three bumped addons: R40's `r40_expected` (`R40_VERSIONS`: jakh_branding
  20.0.1.20.1, jakh_core 20.0.2.30.4, jakh_portal 20.0.3.0.4) and R39's `r39_expected` (jakh_core). R41's
  `require_current_pins` will refuse them until they are rewritten for the composed chain; then run the
  composed tail natively (the release-chain pin lesson from R39 run 1).
- The upgrade step writes Arabic wording on existing projects' task label and default stages only
  (`fill_all`; a second run changes nothing). It does not rename anything, touch tasks, accounting or
  access. After the release, refresh the nightly golden so the reset keeps the Arabic wording.
- Browser recheck after release, in English and Arabic: consultant **My court** line, a consultant
  project page, an RFI with a late due date, the Projects board (task label, stage columns, a long
  English name such as the Crescent Tower walkthrough), and `document.documentElement.lang`.

## 5. English date order — proposal for the owner

English uses the language record's date format `%m/%d/%Y` (US). Arabic uses `%d/%m/%Y`. Changing it
is one setting (Settings → Languages → English → Date format), but it is **system wide**: every
English staff screen and date picker, every English portal page, every English PDF (invoices,
certificates, reports) and English email dates. Exports to Excel keep real dates and are unaffected.

Options:

1. **Day/month/year, `%d/%m/%Y`** (17/11/2026) — recommended. It is how UAE customers read dates,
   matches the Arabic screens and the same width as today.
2. Day, short month, year, `%d %b %Y` (17 Nov 2026) — unambiguous for any reader, slightly wider in lists.
3. Keep the US order.

If approved, ship it in a release (not by hand on the live demo): a jakh_core upgrade step that sets
the English date format, with a check that English invoices/certificate PDFs and the portal show the
new order. Related, not changed: English weeks start on Sunday in date pickers; UAE weeks start on Monday.

## Evidence

Details in `verification.json`. In short: portable suite (with the new `tests/test_r40_ui_findings.py`) and
all 23 frontend suites pass; 985 native tests on a new synthetic cluster, with the new native tests
(jakh_core `test_project_language`, jakh_branding `test_page_language`, jakh_portal `test_count_phrases`)
passing after test-side fixes. One jakh_operations HTTP test (`TestConstructionIntegrationHttp`) failed
intermittently with a connection reset on an unauthenticated request; the server answered correctly, later
runs here and the parent commit's runs passed, and that code is untouched — watch it in CI. English and
Arabic were checked in a local preview: portal counts, the RFI/milestone lateness, the Projects board at
phone width (English name now shortened at its end; with `dir` removed it loses its start as on R40),
the task label and stage columns, and `<html lang>`.

Release-guard bookkeeping: two files pinned by the historical R28 transport were frozen under
`tests/fixtures/r29/` (bytes equal commit `9f571e7`), and `deploy/release/r40_ui_findings_candidate.py`
records this candidate's versions and files for the version guard.
