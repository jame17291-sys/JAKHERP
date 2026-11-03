<!-- Recovered from recorded Write/Edit inputs; original scratch file no longer exists. Historical laptop paths require adaptation. -->
# Plant, mobilisation and reports: the binding build brief (owner chose "use your defaults", 31 Oct 2026)

Read together with:
- the design: `<OLD_SESSION_TMP>/scratchpad/eq-design.md`
- the independent critique: `<OLD_SESSION_TMP>/scratchpad/eq-critique.md`

Where the design and the critique disagree, **the critique wins**. Every critique item listed for a slice is binding for that slice.

The owner-facing plan, with the same decisions in plain words, is published at
https://claude.ai/artifact/Gn6pR5ZZ7abZE9uebGADXc. Its HTML source is `.../scratchpad/plan/plant-reports-plan.html`.

## Owner decisions (all defaults accepted)

| # | Decision | What to build |
|---|---|---|
| 1 | Capex threshold | A company setting `jakh_capex_threshold` (Monetary), empty by default. While it is empty, every plant or equipment purchase or lease routes through the Construction Director step. When it is set, only purchases above it do. |
| 2 | Plant & Equipment Manager and money | Quantities only: hours, days, utilisation, units. No new financial-data rights for the plant group. Money columns and KPIs are gated by `jakh_core.group_financial` (PM, Finance, Director) and amounts that only finance writes by `group_finance`. |
| 3 | Plant and stores creating bookings and requisitions | No new rights. The system creates them on their behalf from an approved request, inside server methods that check the caller's role (plant for machines, stores for tools) and run privileged writes with `sudo()`. The real user is recorded in `jakh.audit.event` and on the created record (for example a `created_from_request_by` field). Never widen ACLs for the plant or storekeeper groups. |
| 4 | Who approves rate cards | Finance (`group_finance`) approves. Project managers read and cannot change. |
| 5 | Small tools | Consumables are charged at issue. Quantity tools get a one-off assignment charge (a percentage of value, capped; both are company settings). Returnables and unique tools are charged quantity × days. |
| 6 | Day count | A month rate covers the calendar month. Day and week rates count working days on the company calendar with UAE official holidays (MoHRE dates only, from `scripts/uae_calendar.py` / global leaves). A company setting allows a fixed 26-day month as the alternative. |
| 7 | Idle time | No-work idle stays with the plant cost centre and applies to hourly units only. Units on day, week or month rates are charged every day they are on site. Client-caused standby is charged at the standby rate and linked to the claims register (critique 46). |
| 8 | Transport | Inbound goes to the receiving project; the return to the yard goes to the releasing project. Transit days are not charged. |
| 9 | Reusables bought for one project | Held as returnable stock with a rate. A material return may instead use assessed valuation (salvage credit, approved by Finance) where the company policy says "charge in full". |
| 10 | Returnable value loss | A monthly write-down over a useful life (months) per product category, as a stock valuation adjustment. The setting is Finance-only and needs Finance sign-off. |
| 11 | Damage beyond fair wear | Charged to the project that held the item, at assessed repair cost, approved by the Plant Manager and Finance. |
| 12 | Leases over 12 months | Treated like owned plant, charged by internal hire. The lease cost stays with the plant cost centre. No IFRS 16 claim anywhere. |
| 13 | Hire-ins and off-hire | In scope. Update `docs/PLANT.md` to say so. |
| 14 | Lifting operator with lapsed certificate | Block the booking for lifting categories. |
| 15 | Native Odoo project margin screens | Hidden for non-finance designations, so the CVR is the only margin people see. |
| 16 | Purchase analysis for procurement officers | Yes, read-only. |
| 17 | Borrowing from a sister company | Out of v1. Document why: intercompany invoices and 5% VAT. |

## Standing rules (from the critique and the repository)

**Ledger**
- Never backfill or rewrite the ledger (`jakh.project.control.entry` refuses writes). `cost_source` and `equipment_id` are set only on new facts. For old rows, the source is derived inside SQL views from `source_model`.
- A WBS line flagged preliminaries wins over the product category when deciding the cost type (critique 29).
- Every new report or dataset must reconcile to the CVR. Use an "unallocated / not by cost type" bucket, and test that totals equal the CVR revised budget and the ledger sums.

**Approval engine**
- The only engine change allowed is optional step conditions. Do not add document-role approver kinds (critique 66).
- An empty step never auto-skips: it escalates to the Construction Director. The submitter never approves.
- Re-check the document's own approval groups at the final step.
- Releasing-site consent is taken on the transfer document, not on the request.

**Purchasing and hire**
- Company-owned purchases (capital items, yard stock, returnable pools) go through a company route that never leaves a permanent project commitment (critique 21).
- Hire extensions use a new requisition (critique 22).
- Hire-in month-end figures are ledger `receipt` exposure only, never reversed, with no GL accrual in v1 (critique 23).

**Old projects and data**
- Old projects keep "Allocated site indirects". Reports handle both models (critique 51).
- Existing allocated bookings get an opening commitment at upgrade through a migration that appends facts. Never edit facts (critique 24).
- Keep `menu_site_resources`. Directors and PMs reach the register through it (critique 5).

**Menus and workspaces**
- Every new menu is added to the designation workspaces in `addons/jakh_core/models/workspace.py` (`DEFAULT_WORKSPACES` and the always-shown list), with tests (critique 18).
- The catalogue respects workspaces. LATER entries stay hidden from users.

**Modules, dependencies and versions**
- No new addon. Put the work in the existing modules: `jakh_resources` (plant), `jakh_workflow` (mobilisation), `jakh_estimate` (preliminaries in the estimate), `jakh_operations` (ledger, stores, procurement, reports) and `jakh_core` (catalogue model, approval step conditions, workspaces).
- `jakh_resources` must declare `stock_maintenance`, `hr_skills` and `hr_maintenance` as explicit dependencies (critique 3).
- `board` / "My Dashboard": `board` exists in the engine source (native tests use it), but the live production image does not contain it. Releases are source-only overlays and cannot add upstream modules.
  - Add `"board"` to `deploy/runtime-modules.json` so the next base image carries it.
  - NO JAKH module may depend on `board`.
  - Integrate softly: the menu placement, reparenting and catalogue entry look it up with `raise_if_not_found=False`, the same pattern as `spreadsheet_dashboard` in `jakh_core/models/foundation.py`.
  - Record "My Dashboard arrives with the next base image" in the docs.
  - Do not edit `framework/` or `scripts/build_framework_fork.py`.
- Bump the version of every module you change and add `migrations/<version>/` scripts where data changes. Parallel branches also bump versions (`jakh_resources`, `jakh_portal`, `jakh_mcp`), so record each bump in the slice report; the integrator renumbers at merge if needed.

**Translations and naming**
- Every new or changed user-visible string gets Arabic in that module's `i18n/ar.po`. `tests/test_arabic_catalogs.py` must pass.
- One name per report everywhere: menu, catalogue, role-centre shortcut, PDF title.

**Security and claims**
- Least privilege. Use `groups=` on money fields. Add the record rules the existing models use: company, project scope, `managed_readonly_*` rows and auditor read. Respect data-file load order (`tests/test_data_load_order.py`).
- No compliance or legal claims (IFRS 16, VAT filing, safety certification).
- Never write secret-shaped literals in tests (`scripts/verify_publish_tree.py`).

**Dates and calendar**
- UAE calendar only.

**Demo data**
- Extend the demo seed (`scripts/seed_sales_demo*.py`) with plant categories, units, rates, a request, a transfer, a hire-in and a mobilisation plan. Mark them "(Demo)" where they are names. Keep the repository seed tests green.

## Testing per slice (required before committing)
- Run the native tests on a NEW synthetic database with the helper
  `sh <OLD_SESSION_TMP>/scratchpad/native-wt.sh <WORKSPACE>/wt-plant new <name> <pgport> <httpport>`,
  then `test <name>`, then `summary <name>`. The summary must show 0 failures and 0 errors across all 11 addons.
  - Afterwards run `... stop <name>` to free the cluster.
  - Use the ports given for the slice.
  - Run long commands in the background and wait for them.
  - Never read files under a `work/` directory directly; use the helper's `check` and `summary`.
- Run the portable suite from `wt-plant`:
  `JAKH_NATIVE_SOURCE=<WORKSPACE>/engine-source/odoo-20.0.post20261012 JAKH_RTLCSS=<WORKSPACE>/.local-tools/rtlcss/node_modules/.bin/rtlcss <WORKSPACE>/.venv/bin/python -B -m unittest discover -s tests -p 'test_*.py'`
  It must pass, and every node test in `tests/test_*_frontend.mjs` must pass.
- After staging, `<WORKSPACE>/.venv/bin/python -B scripts/verify_publish_tree.py --root . --json` must report ok.
- Commit on branch `plant-reports` in `<WORKSPACE>/wt-plant` as `jame17291-sys <jame17291-sys@users.noreply.github.com>`. End the message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Never push or merge.
  - Never touch `<WORKSPACE>/erp` (main) or the other worktrees (`wt-portal`, `wt-meeting`, `wt-ai`).
- Update `docs/PLANT.md`, `docs/PRODUCT-REVIEW.md` (the "Delivered" section for this work) and `ROADMAP.md` as each slice lands.
