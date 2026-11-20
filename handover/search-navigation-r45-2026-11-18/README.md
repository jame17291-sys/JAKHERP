# R45 — search panel, custom filter window and getting around (18 November 2026)

**Source only, not released, not deployed.** Branch `work/r45-search-panel-2026-11-18` (from the R44 branch tip `a3ab45a`),
worktree `JAKH-ERP/wt-r45-search`. The R45 release controller comes after R44's live receipt; nothing here changes a
database, so the release needs no upgrade step for it (assets and Arabic text are read from the files).

## What the owner asked (18 November 2026)

1. "this drop down menu when you click on the search bar is as is from Odoo, study it carefully, enhance it based on what
   makes sense up to 100% based on best practices"
2. "also study the custom filter window fully and make sure it makes sense based on best practices"
3. "once you are in a screen, going back is difficult, make it easier, right now I am click on all apps again, also the
   things which were opened in all apps, stay open, not sure if this is right, follow best practices"

## What changed for the user

### 1. The search panel (every list, kanban, pivot and graph screen)
- **Three clear sections, each with a one-line hint:** Filters, Group by, Saved views.
- **Active filters at the top** as chips, each removable, with **Clear all**.
- **Find box** at the top: typing narrows the filters, groupings and saved views at once (Arabic letter forms and
  short vowels are ignored). Enter picks the first match; Escape clears the words, a second Escape closes.
- **Quick dates:** This month, Last 12 months, This year, on the screen's own date (a choice when it has several,
  e.g. "by Invoice Date / Due Date"). They use the screen's native date filter, so the facet, its ‹ › arrows, the
  address and saved views behave as before. "Last 12 months" is the R44 dashboards' window (from the day after the
  same date a year ago up to today). Periods are calendar months / Jan–Dec years, worked out by the server on the day
  the search runs in the user's time zone (Asia/Dubai for UAE users), so a saved view stays current. A screen without
  a date filter gets them on its main date field (business date first, "Created on" last).
- **Filters under headings** (Type, Status, Ownership, Dates, Activities, Other filters) instead of bare separators.
  Every native filter is still there, once, with its own domain; the screen's own groups are kept (a thin line
  between them) because ticks in one group widen the list and ticks in different groups narrow it — the hint says so.
- **Group by:** the screen's suggestions first, date groupings as Year/Quarter/Month/Week/Day chips, the current
  grouping order numbered (1, 2…); then "Any other field", most useful first (stages, people, partners/projects,
  dates…), six shown with "Show all fields", searchable through the Find box.
- **Saved views** (the engine's own `ir.filters`, renamed from Favorites): "Save current view…" opens a small window —
  name, **who can see it** (Only me / My team / Everyone) and **Open this screen with this view**. "My team" proposes
  the person's department, manager and the people they lead (read from the public employee directory with their own
  access) and can be edited. The list shows **My views** and **Shared with me** (badges "Team · n" / "Everyone",
  "Default"), a star to make one of *my own* views the screen's default, and a pencil to rename/share/remove.
  Only a view kept for yourself can open by default, so nobody else's screen ever changes.
- **Phones (390 px):** the panel is a full-screen sheet with a title and a "Show results" button.
- Keyboard: the find box is focused when the panel opens (not on touch screens); arrows move through every entry.

### 2. The custom filter window ("Build a custom filter…")
- Title "Build a filter", one line saying what a rule is, then **"Show records that match [all ▾] of these rules"**
  with the all/any choice explained. A new filter starts with "all" (the old window started with "any").
- Fields by their labels, **the screen's usual fields first** (the search's own fields, the fields its filters use,
  then name, partner, people, status, main dates); related fields stay reachable and searchable in the field list.
- Comparisons in plain words per field type: text *contains / does not contain / is exactly / starts with*, dates
  *is within* (Today, Last 7/30 days, Month to date, Last month, Year to date, Last 365 days, a custom range) /
  *is before / is after / is on*, numbers *is more than / is less than / is between*, lists and links *is any of /
  is none of*, *has a value / is empty*, yes/no fields *is yes / is no*. The value pickers are the engine's own.
- Rule groups are boxed and indented with a teal line; the group button is labelled **Add group**; **Add a rule**.
- **A live count**: "N records on this screen match these rules" (the screen's own scope plus these rules).
- Messages instead of silent no-ops: no rule, an unfinished rule ("Rule 2 needs a value"), rules the screen can't use.
- **"Search and save as view…"** next to Search opens the Saved views window. Ctrl+Enter searches.
- **"Include archived records"** with a line saying what archived records are.
- The engine editor itself is unchanged elsewhere (automation rules, Studio…): the plainer words apply only inside
  this window. The code editor stays for debug mode only.

### 3. Getting around
- In an area, the sidebar starts with **"← All apps"** (mirrored in Arabic), then the **area's name** with "Overview of
  this area", which opens the area page.
- **The breadcrumb's first item is the area** ("Sales & tenders › Pipeline"); it opens the area page (not on phones,
  which keep their back arrow).
- **The sidebar follows the screen shown**: a screen reached by link, search, breadcrumb or browser Back shows its own
  area with its group open and the screen highlighted (before: Invoices opened by link stayed under "Productivity").
- **Accordion:** opening a group closes the others; the group just opened and the current screen's group stay open.
  Arriving on a new screen leaves only its own group open.
- **Each area remembers its last screen**: its tile on All apps says "Continue: <screen>" and opens it; the area's
  overview page stays one click away (sidebar header, breadcrumb).
- Keyboard in the sidebar: Up/Down, Home/End, Right opens a group and Left closes it (mirrored in Arabic).
- Same in the 390 px drawer. No menu was added or removed; every user's menus are exactly as before.

## Files

| Area | Files |
|---|---|
| Search panel | `addons/jakh_branding/static/src/search_menu{_logic.js,.js,.xml,.scss}` |
| Custom filter | `addons/jakh_branding/static/src/filter_builder{_logic.js,.js,.xml,.scss}` |
| Getting around | `jakh_branding/static/src/{sidebar.js,sidebar.xml,sidebar.scss,area_crumb.js,area_crumb.xml}`, `jakh_core/static/src/{navigation.js,home.js,home.xml,home.scss}` |
| Arabic | 111 entries in `jakh_branding/i18n/ar.po` (+ the JS marker on "Status" and "Name"), 1 in `jakh_core/i18n/ar.po` |
| Tests | `tests/test_search_panel_frontend.mjs` (in CI), `addons/jakh_branding/tests/test_saved_views.py` (native) |

No Python model, view, menu, access rule or data file changed. Module versions are unchanged (jakh_branding
20.0.1.22.0, jakh_core 20.0.2.33.0): the R45 release recipe decides any bump.

## Evidence (details in `verification.json`)

- Frontend: `tests/test_search_panel_frontend.mjs` 116 checks; all 34 frontend test files pass.
- Native, new synthetic cluster with the full runtime: all 1,147 JAKH tests ran; the only failure was a wrong
  assumption in the new saved-views test (corrected); `jakh_branding` re-run 119 tests, 0 failed.
- Browser (headless Chrome, a copy of the R44 rehearsal database, company Sandstone Contracting LLC): CRM, purchase,
  invoices, projects, employees, stock, contacts in EN and AR at 1280 and 390 px — 40 after and 30 before
  screenshots on the same data, no console errors; the phone panel fills the screen (390×844) in both languages.
- Every menu screen (375), EN and AR: the search panel opens wherever the screen has a search, no console errors.
  Saved dashboards keep their own separate search menu (not part of this change).
- Portable suite: 1,173 tests OK (4 skipped).
- Scroll sweep, EN "Sales & tenders" (270 pages) and AR first 25 menus (134 pages): no console errors and no new
  failure. 7 pivot reports fail "figures in a straight line" exactly as on the unchanged R44 code (pre-existing, see follow-ups).
- Before/after screenshots are kept outside Git: `JAKH-ERP/laptop-media-not-in-git/r45-search-2026-11-18/index.html`.

## Follow-ups (not done here)

- Saved dashboards (spreadsheet) use their own search menu; give it the same Saved views design if the owner wants.
- The scroll sweep recognises a "may not create" refusal only in English (Call History, Arabic): a sweep-tool fix.
- 7 pivot reports (CRM Activities/Pipeline, Sales Orders, Sales Customers/Products/Sales/Salespersons) fail "figures in
  a straight line" on this branch's base `a3ab45a` too. R44 fixed them later in `c697f92` (pivot headings in a straight
  line); this branch picks the fix up when it is rebased on R44. No R45 action.

- **My Work (R44's dashboard), not a side-panel register:** the project control table centres its cells vertically
  and left-aligns its amounts, so at 1,100 and 1,280 px a wrapped project name puts that row's figures 21 px lower and
  the amounts do not share one right edge ("figures not in a straight line"). The fix belongs in
  `jakh_core/static/src/dashboard.xml` / `theme.scss` (top-aligned cells, amounts at the end), which R44 owns; reported
  to the coordinator, not changed here.

## Not checked / for the release

- The live demo itself (only a local copy of the R44 rehearsal database was used).
- Hosted R45 rehearsal and release acceptance.

## R45 walkthrough fixes (19 November 2026)

Six fixes from the coordinator (owner's walkthrough), each with its own commit and test, branch rebased on R44 `0fa2762`.

| # | What the user saw | Fix (shared rule) | Commit | Test |
|---|---|---|---|---|
| 1 | Procurement > Requests for Quotation: "Days to Order" -155.66 | Orders approved before they were created (seeded or imported history) are left out; "Not enough data" (muted) when none is left, EN/AR. Demo phase `scripts/demo_r45_walkthrough.py` dates the demo's orders 1–4 days before their approval and moves each creation entry with it | fe42296 | `jakh_operations/tests/test_purchase_dashboard.py`, `tests/test_demo_r45_walkthrough.py` |
| 2 | Some contacts end in "(Demo)" | The R45 demo phase removes the suffix from every contact (never a company's own record) and from resume lines; `demo_r44_team` no longer writes it; no seed or demo tool writes it | c9d9380 (+ the phase in fe42296) | `tests/test_demo_r45_walkthrough.py` |
| 3 | Reports hub card D1 "Who uses it" = its own name | D1–D6 name the roles their access groups allow and what they answer, EN/AR; all 95 cards checked | b78f2a9 | `tests/test_report_catalogue_audience.py` |
| 4 | Tender register scrolls sideways at ~1,000 px | Owner decision "Fold the side panel", one shared rule for every list beside a side panel (`jakh_branding/static/src/register_fit.js` and `.scss`): below 1,280 px the panel starts folded to its narrow strip (it still shows the selection); text columns 120 px and wrapping, money never cut; every column except the record name, its main status and its first and last money column can be hidden from the column picker, and columns that do not fit start hidden (the view's own optional ones first, then the others, then the money columns in between, rightmost first). A person's own panel or column choice always wins and is remembered. Left menu unchanged, no frozen column | (this change) | `tests/test_register_fit_frontend.mjs`; side-panel sweep below |
| 5 | History lines say "State" | 70 JAKH status fields labelled "Status" (EN), "الحالة" (AR) moved to "Status" in each catalogue | fe886ec | `tests/test_status_labels.py` |
| 6 | English refusals on Arabic screens; "Late RFQ" in English | jakh_core rewords the engine's access refusals from its own catalogue (model, record, file); English keeps the engine text minus the vendor name; purchase dashboard words in Arabic | 142d12d | `tests/test_engine_messages.py`, `jakh_core/tests/test_engine_messages.py` |

Rehearsal of the R45 demo phase on a copy of the R44 rehearsal database: 48 orders dated (Days to Order 2.18), the
marked contacts renamed, 61 resume lines, 24 bills' stored display names (the only accounting change allowed);
`verify()` and R44's history and team replays pass afterwards.

**Fix 4 proof (owner: "Prove it with the sweep at 1,100 and 1,280 px in EN and AR, on every register with a side
panel").** `node tests/browser_scroll_sweep.mjs ... --sizes 1100x800,1280x800 --side-panel-only`, as the administrator
(every company), on the s1 copy: see `verification.json` (`fix4_side_panel_sweep`). The tender register needed 1,836 px
at JAKH's old minimums. With the panel fold, the tighter minimums and only the views' own optional columns hidden, 38
registers still scrolled sideways at both widths (the tender register 954 px in a 780 px space): most have few or no
optional columns. With every column but the kept ones choosable, none does. The sweep gained `--side-panel-only` (lists beside a side panel only; client
pages and dialogs have none), WIDTHxHEIGHT sizes, a "list scrolls sideways beside its side panel" check, a 3 s wait for
the panel, and its "figures in a straight line" heading check now compares the edge a column is aligned to (account
codes start at the left in English, at the right in Arabic; the English Chart of Accounts failed only because of that).
Found on the way and fixed: the first version read the engine's removed `env.isSmall` and showed an error on 17 lists
(21 in Arabic; the test now guards it); the "Save current view" icon (`bookmark_add`) is not in the engine's icon font, now `bookmark` (R44's icon
test).

**Arabic names (main session, 19 November 2026, found while building the sales deck).** One Arabic name per term:
"Retention held" is "المحتجزات القائمة" everywhere (the projects summary strip said "المحتجزات المحجوزة"); WBS is
"هيكل تجزئة العمل" everywhere ("هيكل تجزئة عمل" where the sentence needs the indefinite form), replacing "هيكل تقسيم
العمل" and the shorter "هيكل العمل" / "هيكل الأعمال" / "هيكل أعمال" (112 places in 10 catalogues, the documentation
handbook and one Excel transfer heading; "Project Work Breakdown Structure" is "هيكل تجزئة العمل للمشروع"). Test
`tests/test_arabic_terms.py`. Applied by the module upgrade. A trial merge with the other R45 branches (employee 360,
demo data, demo pictures) adds no conflict: the conflicts those merges have in `jakh_resources` and `jakh_operations`
`ar.po` are the same with or without this change (both sides append entries at the end; keep both). None of those
branches, nor R44's newer commits, adds text with an old wording. The public website (`website/`) was not changed.

**For the R45 release recipe:** run `scripts/demo_r45_walkthrough.py` (run, then verify) after every inherited phase
and replay, before the nightly golden is refreshed, as R44 does with its phases; upgrade every JAKH module (fix 5's
labels and fix 3's catalogue data are applied by the upgrade; no module version was bumped here).
