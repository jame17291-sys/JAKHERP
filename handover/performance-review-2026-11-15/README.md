# Speed, load and dead-code review — 15 November 2026

The owner asked to "check the speed and the load and remove any dead code". This review
measured the live demo **read-only**, profiled and load-tested **local synthetic targets
only**, fixed four measured hot spots, removed code that is provably unused, and lists what
is left. **Nothing was deployed.** The runtime changes reach the demo only through a future
owner-run guarded release (none is prepared here). Live is R34; R35 is prepared separately.

Evidence: [`measurements.json`](measurements.json) (sanitized numbers behind every table).

## Summary

| Area | Finding | Action |
|---|---|---|
| Reports hub (`jakh.report.catalogue.get_catalogue`) | ~160 SQL queries per load for **every** role: each report's action was read on its own | Fixed: one read per action model — **25 queries, 90–300 ms → ~15 ms** locally |
| Home dashboard (`jakh.dashboard.get_data`) | Card, reminder and report-shortcut actions resolved one by one; the 13-week cash projection ran 26 separate sums | Fixed: batched action lookups; cash projection in two grouped reads — **2–35 fewer queries per role** (finance 226 → 191) |
| Designer shortcuts (`studio_models`, every page load for settings administrators) | Built the whole Designer catalogue just to return model names | Fixed: model check only — **64 → 37 queries, ~109 → ~72 ms** |
| CDN caching | Anonymous requests for CSS and font bundles get a `Set-Cookie` from the ERP, so Cloudflare **bypasses** its cache for them (~420 ms each instead of ~45 ms) | Recommended gateway change (owner-run), below |
| Asset weight | Web client JS 8.6 MB raw / 1.95 MB compressed, CSS 1.36 MB / 219 KB; JAKH is **1.6 %** of the JS and **7 %** of the CSS | No JAKH bloat; native Odoo (web, mail, html_editor) dominates |
| Live capacity | Live runs **2 prefork HTTP workers**; the web client fires ~6 requests in parallel at start-up | Recommendation only; no load test was run against production |
| Dead code | Three unreferenced AI-library helpers, two blocks of unused CSS; two pure-Python test files that no suite ran | Removed / wired into the portable suite |

## 1. Existing performance evidence

- Every guarded release since R19 runs a **native performance guard**:
  `jakh.dashboard.get_data()` for the retained owner, one warm-up then three warm reads in
  the release's own process (`deploy/release/verify_public_r19_candidate.py`,
  `performance_guard`: baseline plus the greater of 250 ms or 50 %). R19 173.32 ms vs R14
  172.34 ms; R33 candidate 231.72 ms vs public 217.65 ms (limit 467.65 ms). R34 reuses the
  same timing gate and its receipt passed; the pasted summary does not carry its numbers.
  It is a regression screen for one call in-process, **not** browser speed, capacity or an SLA.
- No earlier browser timing, asset-size or load measurement existed in the handovers.

## 2. Live demo, read-only (15 November 2026, ~05:00 UTC)

Measured from the UAE through Cloudflare (Dubai edge) to the us-central1 origin. The
owner was already signed in in the in-app browser; only read requests were made, no record,
setting or language was changed. The browser pane was hidden, so the web client could not
render: **time-to-interactive, mobile emulation and Arabic were not measured live** (the
same bundles are served to phones). Server time below is the measured total minus the
network floor.

**Network floor:** `/web/health` 363 ms median (browser), ~405 ms TTFB (curl). Every
dynamic request from the UAE costs at least this.

**Timed read-only calls** (median of 3 warm, after 1 warm-up):

| Call | Total | ≈ Server | Payload |
|---|---:|---:|---:|
| `/web/health` | 363 ms | — | 18 B |
| Home bootstrap `/odoo` → 303 → `/jakh` | 811 ms | ~85 ms (two round trips) | 6.9 KB |
| `load_menus` | 474 ms | ~110 ms | 190 KB (58 KB on the wire) |
| `jakh.dashboard.get_data` | **1,051 ms** | **~690 ms** | 9.1 KB |
| Reports hub `get_catalogue` | **727 ms** | **~365 ms** | 31.8 KB |
| My Approvals `get_inbox` | 541 ms | ~180 ms | 5.4 KB |
| Global search `jakh_search('tower')` | 529 ms | ~165 ms | 1.1 KB |
| Project list (80 rows) | 396 ms | ~35 ms | 2.6 KB |
| Purchase request list (80 rows) | 378 ms | ~15 ms | 11.3 KB |
| Search panel, state / project | 372 / 373 ms | ~10 ms | 0.2 / 0.7 KB |
| Project form+list+search views | 485 ms | ~120 ms | 125 KB |

Sign-in already lands on `/jakh` directly (`_login_redirect`), so the extra hop above only
applies to a typed `/odoo` URL. Lists, forms and search panels are fast; the **dashboard and
reports hub are the slow screens**, which matches the local profile below.

**Assets and caching** (`cache-control: public, max-age=31536000, immutable` on all bundles):

| Bundle | Raw | Compressed | Cloudflare |
|---|---:|---:|---|
| `web.assets_web.min.js` (web client) | 8.64 MB | 1.95 MB | HIT (~0.1 s) |
| `web.assets_web.min.css` | 1.36 MB | 219 KB | **BYPASS** when fetched without a session |
| `web.assets_web_print.min.css` (native, `media=print`) | 1.37 MB | 220 KB | HIT |
| `web.assets_frontend.min.css` (sign-in page) | 486 KB | 73 KB | **BYPASS** |
| `web.assets_frontend_lazy.min.js` | 1.97 MB | 482 KB | HIT |
| Icon fonts (2 × woff2) | 39 KB each | — | **BYPASS** |

The web client start-up made 11 requests after the page (warm browser cache: bundles came
from disk): menus, `mail/store`, and three start-up calls (`jakh.ai.review.ui_state`,
`jakh.designer.design.studio_models`, `res.lang.get_installed`), each 0.6–1.0 s from the UAE.

**Why BYPASS:** an anonymous asset request gets `Set-Cookie: session_id=…` from the ERP, and
Cloudflare never caches a response that sets a cookie. Whether a bundle ends up cached depends
on whether the first request after a release came from a signed-in browser. JS bundles were
HIT; the main CSS bundle, the sign-in CSS and both fonts were not, so a new visitor pays a
full origin round trip (~420–1,000 ms) for each.

**Bundle composition** (live `web.assets_web`, by source addon): JS — web 52 %, mail 15 %,
html_editor 14 %, account 3 %, … **all JAKH addons 135 KB (1.6 %)**; CSS — web 59 %, mail 9 %,
html_editor 8 %, spreadsheet 5 %, **JAKH 94 KB (7 %)**. Bundle weight is native Odoo, not JAKH.

## 3. Local profile (synthetic `nm1`, in-process, per designation)

The shared synthetic database `nm1` (8 projects, 405 invoices/bills, 1,036 control entries,
35 users, 695 menus; much smaller than a real customer) was profiled in `odoo shell` with a
read-only, rolled-back transaction: median of 5 warm calls, record cache cleared before each
(as for a new HTTP request), SQL queries counted per call. Before → after this change:

| Role centre family | Dashboard before | Dashboard after | Reports hub before | Reports hub after |
|---|---:|---:|---:|---:|
| admin (no designation) | 129 ms / 89 q | 104 ms / 77 q | 307 ms / 165 q | 16 ms / 25 q |
| accounting | 386 ms / 185 q | 141 ms / 150 q | 136 ms / 160 q | 15 ms / 25 q |
| finance_exec (CFO) | 275 ms / 226 q | 181 ms / 191 q | 94 ms / 162 q | 16 ms / 25 q |
| leadership (director) | 291 ms / 103 q | 124 ms / 91 q | 95 ms / 165 q | 16 ms / 25 q |
| projects | 53 ms / 64 q | 42 ms / 58 q | 90 ms / 159 q | 15 ms / 25 q |
| procurement | 50 ms / 66 q | 40 ms / 58 q | 89 ms / 159 q | 14 ms / 24 q |
| stores | 50 ms / 59 q | 41 ms / 55 q | 83 ms / 157 q | 15 ms / 25 q |
| site | 54 ms / 66 q | 43 ms / 60 q | 101 ms / 155 q | 14 ms / 24 q |
| tendering | 29 ms / 40 q | 20 ms / 31 q | 101 ms / 159 q | 15 ms / 25 q |
| hr / plant / audit / quality_docs | 39–74 ms / 41–67 q | 30–49 ms / 39–65 q | 88–149 ms / 156–159 q | 14–15 ms / 24–25 q |

Timings on a laptop are noisy (the first and later medians differ by up to ±30 %); the
query counts are exact. Commercial-designation demo accounts on `nm1` get an `AccessError`
from the dashboard both before and after this change (shared database state; see
Remaining work).

Where the remaining dashboard queries go (finance, 191): the portfolio's per-project invoice
search (35, deliberately one per project, see `_collections_many`), one count per card (13)
and per reminder (8), and the portfolio summaries. Those are bounded by the number of cards
and visible projects (20 per page), not by data volume.

## 4. Local load test (modest, synthetic, not production capacity)

[`loadtest.py`](loadtest.py) (in-process profile: [`profile_calls.py`](profile_calls.py)):
N signed-in sessions of one temporary admin-equivalent user (created on `nm1` with a
generated password kept outside the checkout, removed afterwards) each
repeat a read-only scenario — home bootstrap, menus, dashboard, reports hub, two 80-row lists,
a search panel with counters, a form read — for 30 s per level. Target: a separate
**threaded single-process** server (`--workers 0`) on `nm1`, port 9860 (laptop launch
configuration `jakh-merged-perf`, not in Git), so the other session's `jakh-merged` preview
on 9800 was not disturbed. Prefork workers (live uses 2) could not
run on macOS (workers die on fork), so this is **not** a model of the live process layout.

| Sessions | Requests/s before → after | Scenarios/min | Dashboard p50 / p95 ms | Reports hub p50 / p95 ms | Lists, panel, form p50 ms |
|---:|---|---|---|---|---|
| 1 | 28.6 → 34.9 | 214 → 262 | 123 / 139 → 118 / 236 | 90 / 101 → 25 / 46 | 6–9 → 6–9 |
| 2 | 30.6 → 24.9 (repeat 39.1) | 229 → 186 (292) | 193 / 359 → 367 / 533 (176 / 487) | 133 / 375 → 76 / 167 (38 / 122) | 9–14 → 17–27 |
| 4 | 25.6 → 39.6 | 192 → 297 | 472 / 686 → 300 / 664 | 428 / 710 → 95 / 238 | 26–34 → 28–35 |
| 8 | 21.0 → 43.0 (repeat 46.9) | 157 → 322 (351) | 1093 / 1569 → 702 / 1291 (629 / 939) | 1184 / 2113 → 187 / 332 (191 / 398) | 66–86 → 46–59 |

No errors at any level, before or after. Before the change one process saturated near
30 requests/s and the dashboard plus reports hub took most of its time; after it, the same
process completes about twice as many scenarios at 8 sessions and the reports hub stays under
0.2 s p50. The laptop was shared with other sessions' builds and tests (load average 11–12
during the after runs; not recorded for the before run), so single runs vary: the first
2-session after run was slower than before, its repeat was faster. Read the trend, not single
cells.

## 5. Changes (runtime: `jakh_core`, `jakh_operations`, `jakh_designer`, `jakh_ai`)

All are Python/SCSS only: no field, view, data, access or schema change, so no module version
bump or migration is needed; a release still has to ship the new files and restart.

1. **Reports hub** — `report_catalogue.py` `_jakh_prefetch_actions`: reads every entry's menu
   action with one query per action model before the existing checks; it only fills the record
   cache, the checks themselves are unchanged. Verified identical output for all 26 internal
   users on `nm1` with and without the prefetch.
2. **Dashboard** — `dashboard.py` `_jakh_refs`: resolves the cards', reminders' and report
   shortcuts' XML IDs like `env.ref(…, raise_if_not_found=False)`, with at most one existence
   query per model and a shared prefetch set, so their groups are read in one query. Verified
   identical `get_data` for all users (the only difference is a "one year ago" timestamp that
   changes by the second between any two calls).
3. **Cash projection** — `role_centre.py` `_jakh_cash_projection`: one grouped read per
   direction by due day, bucketed into the same 13 weeks (overdue in week 1, nothing beyond
   week 13). Identical points (max difference 0.0) for all 12 users who can see it.
4. **Designer shortcuts** — `designer.py` `_catalog_entries`: `studio_models` keeps the
   form-availability check and skips the catalogue's states, designs and link targets.
   Identical result for all 28 internal users.

Tests added: `jakh_operations` `test_hub_reads_actions_per_model_not_per_entry` (would fail
on the old code: 74 reports, ~160 queries), `test_cash_projection_places_open_invoices_in_their_due_week`;
`jakh_core` `test_dashboard_resolves_actions_like_env_ref_with_one_query_per_model`;
`jakh_designer` `test_studio_shortcuts_list_exactly_the_catalog_models`.

## 6. Dead code

Method: tracked files only; `git grep` for every name; Python import graph from the AST;
manifest asset globs and data lists; OWL/QWeb template names; JS exports; JAKH CSS classes
against every XML/JS/Python file; engine source for overrides; manual review of each hit.
Dynamic registrations (`_jakh_role_centre_%s`, `_tool_*`, `_apply_*`, routes), migrations,
compatibility imports, licences, historical release recipes and frozen fixtures were kept.

**Removed** (provably unused — the name occurs nowhere else in the repository):

| What | Where | Why it was dead |
|---|---|---|
| `threshold_kwargs()` | `jakh_ai/lib/checks.py` | Never called since the AI review was added (31 Oct) |
| `rank_key()` | `jakh_ai/lib/checks.py` | Ranking lives in `verifier.py`; never called |
| `_tokens()` | `jakh_ai/lib/provider.py` | Superseded by `_usage()`; never called |
| `.jakh-guides-layout/-list/-steps` (~50 lines) | `jakh_core/static/src/home.scss` | The Guides journeys became the Documentation library (4 Nov); no template emits them |
| `.jakh-project-grid`, `.jakh-project-empty` | `jakh_operations/static/src/project_workspace.scss` | No template emits them since the 9 Nov project overview rework |

The accepted bytes of `project_workspace.scss` were frozen in `tests/fixtures/r29/` (it is
pinned by the R25–R27 transport tests; identical at the R30 parent `9f571e7`), as earlier
releases did; `home.scss` was already frozen.

**Not dead, now tested:** `jakh_estimate/tests/test_costing_standalone.py` (17 tests) and
`jakh_operations/tests/test_services.py` (10 tests) deliberately import no Odoo, so Odoo's
runner never loads them and no suite ran them. `tests/test_addon_standalone_units.py` now runs
them in the portable suite and CI.

**Unreferenced but kept (owner review):**

- `jakh_portal/controllers/access.py` `is_owner()` — unused helper; the portals are under a
  separate review session, so it was left to that work.
- `jakh_resources` `jakh.returnable.writeoff.action_open_feed()` — no button calls it, but
  it is a public action method that a Designer screen in a database could call; either add a
  smart button or remove it in a reviewed change.
- `jakh_portal/static/src/portal.scss` `.o_jakh_court_engineer` — no template emits it (portal review).
- Operator scripts with no reference in the repository, untouched since 15 October:
  `configure_synthetic`, `disable_automatic_enrichment`, `export_translation_templates`,
  `fetch_rtlcss_sources`, `inspect_legacy`, `install_native_dependencies`, `merge_native_arabic`,
  `verify_construction_exports`, `verify_image_tags`, `verify_staging`. They are deliberate
  manual tools (several are the reproducible RTL-compiler provenance), not dead code.

Static files outside every asset bundle, data files missing from manifests, unused OWL/QWeb
templates and unused JS exports: none found (two false positives — a native activity-view
template name and the `@spreadsheet/hooks` replacement — were checked).

## 7. Verification

- **Native (fresh synthetic target, not `nm1`):** a new cluster was prepared and the full
  runtime module set installed in a temporary worktree (`JAKH-ERP/wt-perf`, cluster port
  18631) at `90b2cc4`, then `native_staging.py test` for all 13 JAKH addons with these
  changes: **957 tests, 0 failures, 1 error** — a subtest of the new
  `test_dashboard_resolves_actions_like_env_ref_with_one_query_per_model` that read
  `group_ids` on client actions, which have no such field. The test was corrected and
  `TestJakhCore` rerun on the same target: **9 tests, 0 failures, 0 errors**. Every existing
  report-catalogue, dashboard, role-centre (all designations, all periods), Designer and AI
  test passed, as did the new catalogue, cash-projection and Designer tests.
  The branch moved on afterwards (OPS review, portals review/R37, R35/R36 and website R14
  commits); none of them touches these files, and the native run was not repeated on the
  newer HEAD.
- **Equivalence on `nm1`** (read-only, rolled back): reports hub identical for 26 users with
  and without the prefetch; dashboard identical for 23 users with per-ID `env.ref` (3
  commercial view-as accounts refused both ways); `_jakh_refs` equal to `env.ref` for all 72
  XML IDs used plus unknown ones; cash projection identical for 12 users (max difference 0.0);
  Designer shortcuts identical for 28 users.
- **Portable and frontend** (branch HEAD `bd33fa2` plus only these changes, in the temporary
  worktree, with the verified native source and the reviewed RTL compiler): **978 tests OK**
  (1 skipped: a website test that needs a built website), including the 28 newly wired
  standalone tests; **all 21 `tests/test_*_frontend.mjs` suites pass.** Before the frozen
  fixture was added, the R25–R27 transport tests failed on the changed
  `project_workspace.scss`, as expected. Five later website/handover commits (to `17a184c`)
  touch none of these files.
- **Publish check** (`scripts/verify_publish_tree.py`) on the staged files: `ok`.
- The `wt-perf` worktree and its synthetic cluster are temporary and are removed after the
  push; the temporary `nm1` user was removed. No live record, setting or language changed.

## 8. Recommendations (not done here)

1. **Let Cloudflare cache every asset bundle** (owner-run gateway change). In the generated
   demo server block (`deploy/release/gateway_config.py`, installed by `tenant.py route`), add
   before the catch-all location:

   ```nginx
   location ^~ /web/assets/ {
       proxy_hide_header Set-Cookie;
       proxy_ignore_headers Set-Cookie;
       proxy_pass http://jakh_erp_demo;
   }
   ```

   (or an equivalent Cloudflare cache rule for `/web/assets/*`). It removes ~0.4–1 s per CSS
   and font request for new visitors and after each release. Its generator tests and pinned
   gateway hashes must be updated in that change, and it goes live with the guarded gateway
   reload, not with an ERP release.
2. **Capacity:** live has 2 prefork HTTP workers. A single slow call (dashboard ~0.7 s) blocks
   one of them, and the web client opens ~6 requests at start-up, so a few simultaneous
   sign-ins already queue. Before onboarding several real users, measure on a production-like
   host (same image, 2 vs 4 workers, a restored copy of the demo data) and size workers/RAM;
   do not load-test the live demo.
3. **Fold start-up calls into the session payload:** `jakh.ai.review.ui_state` and
   `jakh.designer.design.studio_models` each cost a full round trip (0.6–1.0 s from the UAE)
   on every page load; returning them in `session_info` would remove two requests per load.
4. **Dashboard portfolio:** `_collections_many` runs one invoice search per visible project
   (35 queries for finance); a grouped search is possible but touches collection accounting,
   so it needs its own reviewed change with the reconciliation tests.
5. Re-run the release performance guard's dashboard timing after the next release: these
   changes should lower it for designations with role centres.

## Remaining work and limits

- Not deployed; no live acceptance. Live rendering speed, time-to-interactive, phone width
  and Arabic were not measured live (hidden browser pane; the owner's language was not changed).
- Local timings are from a laptop and a small synthetic database; they show relative gains and
  query counts, not production response times or capacity.
- On the shared `nm1` database, commercial-designation view-as accounts get `AccessError`
  from the dashboard on unchanged code; not investigated here (a fresh synthetic target's
  role-centre tests pass for every designation).
- The temporary sign-in user created on `nm1` for the load test was removed afterwards.
