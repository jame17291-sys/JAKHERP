# JAKH manufacturing · Local acceptance record
29 December 2026 · manufacturing/isolated-pilot · 20.0.14.1.0

**Decision — hold release.** An isolated fabrication workflow for five trades works from an approved BOQ allocation to site acceptance. Version 20.0.14.0.0 completes every item the owner listed. What remains needs engineers, tax and payroll specialists, a real server and the owner's approval. Nothing was published, enrolled or deployed. All figures and names are synthetic. This is an engineering worktree based on 65a71de775bbb9e5b38c9088259af8b8ed4154e4. The patch contains changes relative to that revision. Apply it in a clean isolated checkout with git apply --check before git apply. No dependencies or credentials are included.

> **Now part of the standard product (29 December 2026).** The sections below are the dated record of the separate trial.
> Since then the module moved to `addons/jakh_manufacturing` and every new customer receives it. Old paths such as
> `scripts/pilot_addons/` and commands that stage the trial are history. See `handover/programme-2026-12-29/README.md`
> for the present state and `docs/walkthrough/en/06-workshop.md` for how to use it.

## Revision 20.0.14.1.0

**Project account and kept stock in the standard ERP.** A site issue now charges the project account, and the supplier's bill no longer does. A company can keep stock for the project it was bought for; another project then needs a release. That setting is off by default. Workshop orders and batch loans follow the same rule. Details are in [the handover](../project-stock-2026-12-29/README.md), the evidence in the test log of [CONTINUATION.md](CONTINUATION.md). The server package was not rebuilt for this version.

## Revision 20.0.14.0.1

**Supplier prices in the standard ERP.** The owner approved correcting the supplier bill problem found during this work. A bill, credit or landed cost at another price now also reaches the goods that were already used on site, for every customer. Fabrication batches keep their own cost check. The addon lost the code that did part of this for its own components. Details are in [the handover](../late-supplier-prices-2026-12-29/README.md). The wrong Arabic word for "Target" on every dashboard gauge is also corrected.

**Evidence.** The four regression groups passed 1,733 tests in English and 1,732 in Arabic, with one known Arabic skip. One new test had a mistake; it was corrected and passes in both languages. Thirty-five two-user races, new installations, the upgrade, a restore and the standard edition without manufacturing also passed. The new package has the SHA-256 `0c7509739e25a74eb9ba2676daafe0955e06a9a102b27ace1e7e1e99930e3bbf` and replaces the one below.

## Revision 20.0.14.0.0

**Local decision.** Every item on the owner's list is built and tested on this computer. The release stays on hold until the owner approves it. Three things cannot be settled here: engineering acceptance limits, local tax and payroll rules, and a test on a real server. Policy choices follow recognised practice and are listed in [CONTINUATION.md](CONTINUATION.md) with their basis.

**Finance.** One cost check for each batch compares stock value, journals, project cost and the project account for materials, labour, finished units, sub-assemblies, unfinished work, site issues, scrap and losses. A late bill, a price credit, an exchange rate or a landed cost shows as a difference. One Finance user prepares the correction and another posts it. Locked periods, closed projects and future dates are refused. Payroll adjusts workshop cost by the recorded workshop hours, without a second ledger. Differences in labour and unfinished work are shown for a person to judge.

**Reversing completed production.** A manager requests it and Finance posts it. Materials return at the cost they were used at. Labour and overhead become a loss of the project or the company. The original records stay. Units that were judged, delivered, shared or sent out cannot be reversed.

**Sharing stock between projects.** A project can ask for spare units or components of another project. Two people decide. Sharing moves no money. The project that installs the unit pays when it is issued to site, and the giving batch makes a replacement.

**Lots, recalls and subcontractors.** A lot is split or joined only before its quality decision, and every new lot is measured again. A supplier recall finds every batch, project and site that used the named lots and holds what is left. A lot stays on hold until a test record declares it safe. Goods at a subcontractor stay company stock at their value until they are returned or written off.

**Dashboards and help.** Fabrication reminders appear on the dashboards people already have. Production has its own. A reminder counts only what that person may open. A help page in English and Arabic explains each step.

**Speed.** Limits were set from measurements with 252 batches and 303,126 stock records on this computer. They are listed in CONTINUATION.md. A server needs its own measurement.

**Server package.** The package is a separate edition. The standard customer inventory is unchanged. Two builds gave the same file, byte for byte. Its SHA-256 is `f80d5f56d6f60607914ee74292da4f18716692aaf1ef6999572099e4e948205d`. [INSTALL.md](INSTALL.md) covers a new customer, an existing customer and going back. **Not tested:** the container build itself, because this computer has no Docker, and the download of the engine archive. The check used the engine source that was already here.

**Install, upgrade, restore and removal.** A new empty installation gave 183 modules with no errors. The populated 20.0.7.0.0 copy upgraded twice with no errors and identical business records. A backup with recalls, split lots and subcontractor goods restored with 1,216 tables, 120,016 rows and 413 files identical. Removal left no fabrication tables or rights.

**Simultaneous use.** Thirty-one two-user races each left one consistent result: 17 in the workshop, 10 on stock and lots, and 4 in Finance.

**Screens.** One hundred and twenty views opened with the right role, language, direction and buttons at 1,440 and 390 pixels. The batch, recall, subcontractor and dashboard screens also work by keyboard alone in both languages.

## Regression evidence for 20.0.14.0.0

| Scope | English passed | Arabic passed | Not passed |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic skipped |
| Manufacturing and related integrations | 649 | 649 | 1 in each language, corrected |
| Total | 1,698 | 1,697 | See below |

One test expected an Arabic word that had been changed on purpose. After its correction the whole class and the language check passed: 17 in English and 17 in Arabic. Nothing else changed, so the other groups were not repeated. The Arabic skip is the known test of turning Arabic on.

The portable suite passed 1,624, with 15 skipped, and the 42 frontend scripts passed. No skipped check counts as a pass. These are local checks, not a hosted CI run or a production sign-off.
## Revision 20.0.10.0.0

**Local decision.** Keep the optional profile isolated and the release on hold. This revision covers engineering changes, planning, rework and realistic trade jobs. Finance reconciliation (phase 6) and the other open items are listed in [CONTINUATION.md](CONTINUATION.md).

**Change of revision.** A drawing or bill of materials can change at any point until the site accepts the batch, also after buying or production has started. A second manager decides. Units already built keep their drawing, materials, limits and evidence. Only the remaining quantity is cancelled and made again. Material on order stays with the batch and reduces the next purchase. Hours already worked stay a cost of the batch. Built units can be kept or marked for replacement. The revision history keeps every closed revision with its approvers and quantity. The upgrade files older recorded changes in the same history.

**Recipes and partial batches.** A component can be made in the batch from its own recipe, on several levels, with loops refused. Each sub-assembly has its own order, component inspection and lot. Approved alternates belong to the approved engineering, have a ratio and an approval reference, and can be used only before the component inspection. One approved request can be made in several batches. The total by location never exceeds the approved quantity.

**Capacity.** Shifts come from the working hours of each work centre. A weekly report compares planned hours with free hours and names no order, project or person. A stoppage stops running clocks, refuses new starts and blocks the calendar through one record. Interrupted work moves to the next clear time, and later steps follow. Hours already worked are kept.

**Rework.** A lot sent to rework gets its own order, requested by one person and approved by another manager, with a defect, an approved method, repair operations and materials. It is tied to one of the ERP's non-conformance reports. The same lot returns in the same quantity and stays on hold until a new inspection. The report can be closed only after the lot has a final decision. The repair cost is shown separately and stays in the value of the units until the company decides otherwise (O11).

**Acceptance limits.** Engineering can enter limits, each with its drawing or specification clause. An inspector records the measured value and its test record for each lot. A lot passes only when the latest value of every limit is inside it. After a repair, every value is recorded again. The system suggests no limit and does not judge a test reference.

**Trade jobs.** Eight synthetic jobs run in English and Arabic from the approved request to site acceptance. Each one reconciles its expected cost with stock value, work in progress and the site journal. Precast comes first: three casts with one weak result and one chipped panel, two buildings with a late revision, an anchor alternate, and limits controlled by engineering. The others are steel beams, curtain-wall units, joinery doors and pipe spools. Quantities, prices and limits are invented for testing. They are not engineering guidance.

**Simultaneous use.** Seventeen two-user races passed on two fresh copies. The nine new ones are: the last units of a request claimed by two batches, sub-assemblies started twice, an operation started as its work centre stops, one breakdown reported twice and ended twice, a change requested as the last operation ends, two rework requests for one lot, one rework approved twice, and a decision on a lot whose rework is still open. Each left one consistent result.

**Install, upgrade, restore and removal.** A one-pass install into a new empty database gave exactly 183 modules with no errors. The populated 20.0.7.0.0 copy upgraded with no errors, identical business records and its AED 1,000 value and site cost unchanged. No older copy held a real engineering change, so one was added in the old format. The upgrade filed it once in the revision history, and a second upgrade added nothing. A matched database and file backup of a copy with rework, measured values, alternates, stoppages and partial batches restored with 1,201 tables, 119,499 rows and 352 files identical. Removing the addon left no tables or production rights, and the cost, journal and stock counts were unchanged. Removal is still not a rollback method for populated systems.

**Screens.** Ninety-two views opened with the right role, language, direction and buttons at 1,440 and 390 pixels. The pictures of every new screen were then reviewed by eye. A batch now shows its mark beside the drawing, because several batches can share one drawing. Long column titles were shortened, and less important columns are hidden by default. Wide lists scroll sideways, as they do elsewhere in the ERP.

## Regression evidence for 20.0.10.0.0

| Scope | English passed | Arabic passed | Skipped |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic |
| Manufacturing and related integrations | 524 | 524 | 0 |
| Total | 1,573 | 1,572 | 1 Arabic |

All eight groups ran on one unchanged set of addon files, with no failures or errors. Each column is a separate default language. The Arabic skip is the known test of turning Arabic on, which only applies to an English database.

After that run, one column title and the visible columns of two lists changed. The final files then passed every manufacturing test again: 211 in English and 211 in Arabic. The other groups were not repeated for this change.

The portable suite passed 1,619, with 15 skipped: 14 website checks and one that needs Linux. The 42 frontend scripts passed. No skipped check counts as a pass. These are local JAKH checks, not a hosted CI run, a full vendor run or production sign-off.

An earlier portable run had one failure. The history and spreadsheet registers did not list the new record types. They were added in `scripts/stage_fabrication.py`, and a new private runtime was built before the runs above. No core application code changed in this revision.

## Revision 20.0.9.1.0

**Replacement of rejected units.** A rejected or damaged unit can be replaced against the same approved demand. The request names the exact lost lot, quantity, cause and reason. A second authorised person decides. The replacement gets its own order, component inspection, workshop evidence and lot. The rejected lot stays on hold, the batch quantity cap is unchanged, and acceptance waits for the approved quantity. Nothing is scrapped, credited or invoiced as a result.

**Scrap.** One record covers rejected units, finished units, components and offcuts, each with a cause and an exact lot. Finance decides stock that has a value and chooses whether the project or the company bears the cost. Stock without value needs a second authorised person. Posting makes one stock movement, one journal entry and, for a project, one cost entry through the ERP's existing loss process. A spoiled component releases the order's reservation, needs a fresh inspection and can start one controlled repurchase.

**Waste.** A transfer records the waste type, destination, net weight, carrier, transfer note and evidence. The storekeeper hands it over and Quality closes it. It can link to a posted sale or haulage bill. It moves no stock, posts nothing and makes no legal compliance claim. Files are locked once a transfer is closed or a scrap record is decided.

**Designations and access.** The workflow runs on the ERP's own designations. Two were added: Production Manager and Production Operator. The Production Manager approves nothing. Whoever writes or submits engineering can neither approve nor inspect it. Odoo's sales link had let the Estimator, Tendering Manager and Director edit production orders; they now read them only. Removing the addon takes back the production rights it gave and restores the original rules. Effects outside manufacturing are listed in CONTINUATION.md for the owner's decision.

**Approved orders.** Quantity and components are compared with the approved revision before purchase, inspection and completion. Reset, unbuild and edits of posted or counted quantities on completed controlled orders are refused. An authorised two-person reversal is not built yet, because it needs a finance policy (O10).

**Simultaneous use.** Eight two-user races passed: one scrap posted twice, scrap against production, two scrap requests or two replacement requests for one lot, one replacement approved twice, posting against refusal, one scrap on two waste transfers, and one transfer note entered twice. Each left one result. They found that scrapping material already entered as used left the order holding missing stock. That entry is now cleared, and the components are reserved and inspected again.

**Install, upgrade, restore and removal.** A one-pass install into a new empty database gave exactly 183 modules with no errors, and all 117 manufacturing tests passed on it. The same install without the addon gave exactly 172. The populated 20.0.7.0.0 copy upgraded with no errors and identical business records, and its finished value and site cost stayed at AED 1,000. A matched database and file backup of the upgraded copy restored with 1,184 tables, 116,116 rows and 307 files identical. A second copy holding replacement, scrap and waste records also restored exactly. Removing the addon left the cost, journal and stock counts unchanged. Removal is still not a rollback method for populated systems.

**Screens.** Thirty-six views opened with the right role, language, direction and buttons at 1,440 and 390 pixels. Pictures covering every new form and list were then reviewed by eye. This led to a clearer column order, cards on phones, consistent decimals and fewer empty fields.

## Regression evidence for 20.0.9.1.0

| Scope | English passed | Arabic passed | Skipped |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic |
| Manufacturing and related integrations | 430 | 430 | 0 |
| Total | 1,479 | 1,478 | 1 Arabic |

All eight groups ran on one unchanged set of addon files, with no failures or errors. Each column is a separate default language. The manufacturing group includes the 117 manufacturing tests. The Arabic skip is the known test of turning Arabic on, which only applies to an English database.

An earlier run of the same groups had four failures per language in two core test files: the reviewed rights and the number of designations did not allow for the optional addon. One was a real gap, G15 in CONTINUATION.md. Two core test files changed as a result: `addons/jakh_core/tests/test_access_setup_views.py` and `addons/jakh_resources/tests/test_resources.py`. No core application code changed.

The portable suite passed 1,619 of 1,634, with 14 website skips and one Linux-only skip. The 42 frontend scripts passed. No skipped check counts as a pass. These are local JAKH checks, not a hosted CI run, a full vendor run or production sign-off.

## Revision 20.0.7.0.0

**Local decision.** Keep the optional profile isolated. Retain quarantine for rejects and no automatic credit. The zero-value steel by-product is a synthetic inventory test. No supplier rate, engineering limit or accounting policy has been approved for production.

**Recovery and correction.** The steel exercise balances 20,000 mm against 18,000 mm cut parts, 200 mm loss and 1,800 mm of usable stock. Two native by-product receipts of 1,080 and 720 mm use REM-01. The lot is unavailable for reservation before clearance and on recall. The first negative test showed a 1 mm excess could reach the native backorder wizard. The release now checks before the wizard and checks again when posting. Reruns refused excess length and nonzero valuation, with no residual stock or journal. The corrected 6/4 split retained AED 1,000 in finished value, site cost and site journal balance. This test covers one zero-share by-product in millimetres, with no scrap credit, resale or further cutting.

**Planning.** On the precast fixture, a shutdown added after scheduling covered a booked start. The authorized manager moved the unstarted work using the native planner. Retry preserved the booking count. The indicator counts starts inside recorded absences. A shutdown interrupting work already in progress requires separate operational handling.

**Purchasing.** Finance sees approved commitments, cancellation reversals, signed receipt amounts and a line-by-line estimate awaiting receipt. Outstanding amount uses each approval times its undelivered quantity fraction, bounded to that line and rounded in company currency. The drill-down links project control entries. The four profiles at AED 30 produced AED 120 open at approval and zero after receipt. Net receipts reached AED 120. The original commitment stayed visible and site cost stayed zero until issue. No new financial posting was introduced. This is a release-level view. It does not perform company-wide commitment consolidation or match late bills.

**Removal and recovery.** Removing the optional addon on an empty test clone restored both original project-manager stock read domains and the expected 182-module native inventory. Reinstallation returned to 183. This is unsafe as a rollback procedure for populated systems. Use a matched database and filestore restore. The populated rehearsal checked 339 file references by digest, 183 installed modules, acceptance, active recall, three decisions, two orders, both prints and the three AED 1,000 totals after another upgrade.

**Guide and display.** Build the single-file training guide with `python3 handover/manufacturing-pilot/handbook.py Workshop.html`. The offline guide has 11 topics. Keyboard activation, no-result recovery, search by lot or topic and language switching passed at widths of 390 and 1,440 pixels. The signed-in release form passed the same widths in both languages. Synthetic release 311 links production order 644 in this disposable copy only. Each one-page PDF contains HEAT-1, PANEL-1, REM-01, 1,800 and three 1,000 amounts. The Arabic form translated the recall field. Two historical English messages contain rendered text saved by Odoo when those actions happened. They retain their source language. No historical record was rewritten.

## Regression evidence for 20.0.7.0.0

| Scope | English passed | Arabic passed | Skipped |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic |
| Manufacturing and related integrations | 339 | 339 | 0 |
| Total | 1,388 | 1,387 | 1 Arabic |

Each column represents an isolated default language. The groups include 26 manufacturing methods, including explicit language contexts. The 65 previously reported Arabic-first events map to 63 methods, all executed. The Arabic activation test ran on English because Arabic was already in use on the Arabic copy. Both initial integration runs caught the same two new remnant test failures. The entire affected group ran again in each language after the fix, with zero failures and errors. The six unaffected group runs were retained. These results are local JAKH checks, not a full vendor or release CI run.

The portable suite passed 1,611 of 1,626 with 14 website and one Linux-specific skip. The 42 frontend scripts passed. Six profile and 16 RTL checks were separately rechecked and are not added to the portable total. Runtime logs also included pre-existing portal tracking and non-searchable dependency warnings outside this addon. No skipped check counts as a pass.

## Historical revision 20.0.6.0.0

**Shared fabrication.** One primary request can link additional complete approved demand quantities for the same company, contract, project, WBS and unit. The primary quantity remains unchanged. The batch total drives dimensions, production, inspection and completion checks. Each positive BOQ allocation creates a separate site request, identified by both BOQ and location. Reopening a linked request leads back to the same release. Each release has a common drawing, mark, specification and BOM. A reviewer must verify technical compatibility before approving. Splitting a single demand among several batches, different cost codes and cross-project pooling remain outside this implementation.

**Stock and costs.** The test used P10 for six and P04 for four panels at the same East site. One BOM consumed 20 profiles and ten fittings. With 16 profiles available, a single four-profile requisition carried two whole profiles per BOQ. Shares use ordered cumulative rounding by source ID and assign the final residual to the last boundary. Whole shortages in the native Unit measure keep integer shares. Metres preserve the configured product precision, giving 2.4 and 1.6 for four metres. Other units and packaging rules need separate acceptance. The report reads net site entries and their journal lines, without issuing a second posting. P10 tied to AED 600 and P04 to AED 400 after return and reissue. The cost breakdown is limited to Finance. The full WIP scenario included the agreed synthetic AED 200 labour and AED 100 overhead.

**Failure and repair.** A trial linking a request while a second transaction made it the primary request for another release produced a PostgreSQL deadlock. The relationship inserts acquired foreign key locks before either transaction secured the demand. The fix locks and touches the full source set in ascending ID order before creating links. A stale transaction must retry with a new snapshot. In four separate synthetic copies, including reversed acquisition order, one claim succeeded, the competing claim was refused after retry and exactly ten units remained allocated. Tests also rejected nested edits, duplicate requests and changing the allocation after approval.

**Revision history.** The date window is optional and inclusive. Future review is allowed. Approval uses the company calendar date. A new revision must receive its own dates. Historical BOMs remain protected after cancellation. Protected prior orders cannot be deleted or repointed. Approved work is not silently cancelled when a validity date passes.

**Upgrade evidence.** The original ten-unit release retained its area, existing manager, two orders, 6/4 split, source lots, active recall hold, three decision records, two language reports and AED 1,000 balances. A test fixture initially tried to create an existing login. Fresh fixture tests and populated upgrade checks were then separated. The shared batch preview uses separate disposable records. Releases from this schema must not be opened by an earlier runtime that counts only the primary request.

## Regression evidence for 20.0.6.0.0

| Scope | English passed | Arabic passed | Skipped |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic |
| Manufacturing and related integrations | 337 | 337 | 0 |
| All local JAKH groups | 1,386 | 1,385 | 1 Arabic |

Zero failures or errors in the final group results. These counts include 24 manufacturing cases per language. The Arabic-default database already uses Arabic, so the test of turning it on later ran only in the English-default group. The 63 methods behind the previous 65 Arabic-first events ran successfully with both defaults.

The portable run passed 1,611 out of 1,626 cases. Fourteen website builds and one Linux process check were skipped. The 42 frontend scripts, 16 RTL checks and six profile and catalog checks passed. The unaffected groups and portable suite ran during development. The two 337-case groups were repeated after the final source changes. Results cover the local JAKH test inventory. Hosted checks, complete upstream coverage, platform-specific tests and production sign-off remain separate.

Signed-in checks confirmed actual session language and direction at desktop and mobile widths. English was explicitly activated on the disposable preview copy after the first session fell back to Arabic. Both reports printed on one page. The shared fixture has P10 and P04 at East. Earlier single-request figures and screenshots describe a different batch, with two locations.

## Previous revision 20.0.5.0.0

**Recall after quality release.** Open the affected release and record an incident reference. The hold covers every output lot of that release, including split orders. It stops new reservations and subsequent stock postings from internal or transit locations, site requests, installations and acceptance. Existing reservations remain for review. The original site acceptance, retained accounting and historical inspection totals are preserved. The trace report shows an active recall warning. A search does not place a hold. Apply the decision to every affected release. Physical recovery, communication to sites, disposition and any financial adjustment remain separate actions.

**Independence and retries.** A quality reviewer with release access places the hold. A different authorized manager with quality access must lift it using a new reference. A version check rejects a stale dialog, even after a hold and clearance return to the original status. The release keeps the reference, actor, timestamp and outcome for each decision. References are compared case-insensitively after trimming. The button is available even after site acceptance, since a late incident must remain reportable. Standard permissions still apply. No project or accounting group memberships changed.

**Concurrency evidence.** On a separate restored batch, a stock transaction read the release before an independent transaction committed a hold. The shared row lock rejected the stale snapshot with a serialization failure. A fresh transaction saw the blocked lot. A second user cleared it. Site acceptance and the two AED 1,000 cost and ledger measures were unchanged. The test exercised the hold predicate in separate PostgreSQL transactions. A separate native stock test tried to post a previously reserved movement, verified rollback and retried after clearance. A transit movement was refused as well.

**Signed-in review.** Initial screenshots exposed an untranslated heading and then a hidden label. The corrected label references a visible field. Browser assertions checked the English and Arabic alert text, incident reference, localized decision buttons, placement, independent clearance and zero page overflow at 1440 pixels. Synthetic names and earlier activity entries retain the language in which they were recorded. The browser check used a populated local upgrade. The earlier mobile, restore and performance results below are historical.

**Rollback.** A pre-recall client would ignore active holds. Do not use an older runtime against an upgraded database or remove this module to free held stock. Preserve the matching database and filestore, record all outstanding holds, and rehearse restoration and reconciliation before considering a version change.

## Historical verification on 20.0.5.0.0

| Group | English passed | Arabic passed | Skips |
|---|---:|---:|---|
| Operations | 423 | 423 | 0 |
| Resources and workflow | 275 | 275 | 0 |
| Core, branding, migration and designer | 351 | 350 | 1 Arabic |
| Manufacturing and related integrations | 335 | 335 | 0 |
| Total | 1,384 | 1,383 | 1 Arabic |

Zero failed and zero errors in these groups. The 22 fabrication cases are already in the last group. Runs used separate synthetic databases. The first six groups ran during development. Both affected manufacturing integration groups ran again after the final transit and banner edits. The Arabic-default database cannot disable its own active language. The English-default group executed that transition successfully. The original 65 Arabic-first events map to 63 methods, which ran successfully with each default language.

The language-independent portable run passed 1,611 of 1,626 tests. Fourteen website-build checks and one Linux-only process check were skipped. All 42 local frontend scripts passed. Focused repeats passed 16 RTL and six manufacturing profile and translation checks. These are overlapping results. No hosted CI, live provider, container release, or production acceptance is implied. The full tagged run covers the JAKH suite, not every upstream Odoo module or a country compliance audit.

A backup of a populated synthetic database with a live test hold restored into a new isolated database. All 339 file references matched their checksums, and all 183 modules were present. After upgrading the optional addon twice, the release still blocked its output lot. Three recall decisions, ten units, the two orders, installation split, source and finished lots, acceptance, cutting yield, matching AED 1,000 totals and two PDF renders survived.

## Earlier revision 20.0.4.1.0

The worktree adds exact consumed, produced and installed lot searches, installation location lookup, optional operational columns, overdue filtering and a predicted finish warning. The three lot searches returned AL-10 in six signed-in English and Arabic browser checks. The search is scoped to authorized records and traces through an order. It does not automatically quarantine goods, issue recalls, or infer piece-level genealogy across mixed batches. Native movements and inspection records remain authoritative. For the single-output pilot, use the production-order lines to verify the product before acting on a lot-name match.

The scheduler respected a three-day maintenance interval in the precast scenario. An open planned operation finishing after the required date is flagged using the resource time zone, with the release company and UTC as fallbacks. A missing slot is tracked separately. The test verified no immediate site overdue flag, no duplicate booking after retry and no active risk after completion. Retrospective downtime, priority reassignment and shared loads still require work.

Project managers inherit general financial visibility but can lack permission to read journal lines. Reconciliation fields, the journal action and the finance section of the PDF now require the existing Finance role in the optional addon. No shared group memberships changed. Manufacture-only operators and a manager of another company could not retrieve recall data through the tested searches, exports or trace action. Quality-only, operator, project receiver and combined inspector accounts could not access the reconciliation fields or journal action. Authorization for the entire persona matrix remains open.

The initial schedule dependency used a calendar field absent in the pinned version. The corrected implementation follows native resource scheduling. A malformed translation file in an intermediate build caused a logged catalog failure even though the test counter was green. That build was discarded. The corrected file parsed with 179 translated entries. The revised 22-case manufacturing suite passed once per default language. The populated upgrade retained 183 modules and both PDFs rendered. Earlier full-suite, restore, performance and concurrency figures below apply to 20.0.4.0.0 unless explicitly superseded.

The affected integration group passed 335 cases in English and 335 in Arabic, each including 22 manufacturing cases, without skips. The six portable manufacturing checks include a new catalog and view binding check. The full repository suite was not repeated on this revision.

## Acceptance by phase

| Phase | Evidence in this worktree | Remaining gate |
|---|---|---|
| 1. Discovery | Unchanged clean and lean inventories matched at 172. Explicit native profile reached 182 with nine bridges. Optional addon reached 183. Fresh installation, upgrades and isolated restore exercised. | Tenant-safe packaging and final migration rehearsal. Keep this profile private. |
| 2. BOQ to site | Current approved allocation, demand, drawing, BOM, independent approval, production, requisition, receipt, checks, timed work, issue, return, reissue, installation evidence and independent acceptance. Version 20.0.14.0.0 added the two-person reversal of completed production. | None known. |
| 3. Engineering and planning | Approved attached construction drawing checked against project, WBS, effective date and current revision. BOM and routing freeze, second-manager pre-work change review, cancellation, reservation release, replacement retry and history, native work-centre scheduling, retry without duplicate slots, conflict and shortage indicators. Later revisions added changes after purchasing or production, revision history, alternates, multilevel parts, partial batches, weekly load, interruptions, and stock shared between projects. | None known. |
| 4. Quality and workshop | Partial completion, lot tracing, reservations and transfer holds, independent decisions and rework evidence. Tracked steel recovery. Separate lots of 8, 1 and 1 led to 9 released and 1 blocked. A subsequent recall can stop dispatch even after approval. Refused release after rejection. Later revisions added replacement, scrap, offcuts, waste, rework orders, lot splits and joins, supplier recalls and subcontractor custody. | No acceptance limit is supplied. The responsible engineer must give them. |
| 5. Trades | Five paired language runs use the same panel fixture. Precast checks batch, mould, cast and cure order, strength evidence and lifting clearance. Metals check input lots, cutting balance and finish. Steel requires mass. Joinery checks area, grain, hardware and room tags. MEP requires a system test. Version 20.0.10.0.0 added eight realistic jobs with their own recipes, limits and costs. Numbered elements and subcontracted work followed. | Real company recipes, approved engineering limits and an automatic cutting plan. Evidence references do not certify engineering results. |
| 6. Finance | Synthetic moving average, perpetual stock, WIP clearing, two timed operations, journals, site costs, a material return, replay and requisition-level receipt relief. Version 20.0.14.0.0 reconciles stock, journals, project cost and the project account, and covers late bills, credits, period locks, exchange rates, landed costs and payroll overlap. | Real rates, and local tax and payroll rules confirmed by specialists. |
| 7. Access and reports | Signed-in release and production tab, Arabic and English. Stock and journal links, print action, bilingual one-page PDF and data export check. Later work added designation tests, direct calls, imports and exports by outsiders and staff, dashboards, help, and Emirati, Saudi and Egyptian companies. | A keyboard check of the whole ERP. Only the main fabrication screens were checked. |
| 8. Release | Branch-local tests, integrity checks, synthetic restore, concurrency probes and a reversible patch. Volume limits, a repeatable server package and an upgrade rehearsal on a populated copy followed. | Build the container on a server, measure its speed, rehearse with a copy of real data, pass the release pipeline and obtain separate authorization. |

## Decision log and reconciliations

- Operations owns scope, budgets and site facts. Native MRP owns production, stock owns moves, accounting owns journals. No commercial certificate or invoice is issued by this addon. The inspection and installation models store evidence and links. They do not post additional stock or costs.
- Only one current contract line and one company per demand. Approved allocation quantities determine the split. Drawing or BOM changes block the checked workflow until resolved. Approval by the author is refused. Unapproved edits to state, evidence and immutable history are refused.
- The owner approved an isolated absorption experiment. Inputs are 20 profiles at AED 30 plus 10 fittings at AED 10. Labour is two hours at AED 100. Machine overhead is two hours at AED 50. WIP debits reach AED 1,000 and net to zero. Expense absorption credits are AED 200 and AED 100. The net inventory change at completion is AED 300. Completion yields ten units at AED 100. A separate variant uses an extra BOM charge instead of machine absorption.
- Location issues of six and four create AED 600 and AED 400 of actuals. An internal bin round trip adds no journal or project entry. A one-unit return reduces net actuals and the linked journal balance to AED 900. Reissue restores AED 1,000, including after replay. The installation record is checked against completed moves. An independent receiver verifies every location before signing.
- **Valuation finding.** A manual zero-price reset in the same second as a receipt led to inconsistent average cost. Native AVCO excludes moves at or before the reset timestamp. The fixture now starts at zero. A pilot guard refuses a manual valuation at or beyond posting time. A forward-dated reset exercises rollback, zero finished stock and retry. No vendor algorithm was edited.
- **Approval race.** Separate English and Arabic transactions reached the same order in 0.370 s with one serialization retry, two raw moves and one output move. The first validation used a stale reader. A fresh transaction and a clean repeat confirmed the result.
- **Reservation race.** Two competing requests originally reserved 32 against 16. Locking the active fabrication input quants before reservation reduced this to 16 across both requests. Two isolated repeats took 0.144 and 0.178 s with one retry each. Returning the competing reservation and assigning twice left exactly four short. The local probe in scripts/fabrication_contention.py commits only on a disposable marked clone named mfg_contention with one approved AL-10 order and no initial stock. Never retry it on a used fixture.
- **Restore.** A private database dump and matching filestore restored 183 installed modules, the approved order link and all 336 referenced file checksums on the earlier populated pilot. A subsequent upgrade and stock contention run used that restored copy. A second matched restore of the completed batch on 20.0.3.1.0 verified its acceptance, order, 183 modules and 339 file references. Two consecutive upgrades of MRP, its nine bridges and the pilot retained exactly 183 modules. The restored release still showed 10 units, 6/4 installation, two orders, the original input and output lots, acceptance and all three AED 1,000 totals. Both PDFs rendered again. No backup, log or database accompanies the patch.
- **UI and load.** Synthetic users opened the accepted release at 1440 × 1000 and 390 × 844 in both languages, with the expected direction, no horizontal page overflow and no error dialog. The production tab was checked at desktop width. User-entered identifiers and original history may retain their source language. The two PDFs each have one page. Export returned 10, 1000, 1000. Fifty sequential cache-invalidated reads of one completed release per language gave median / nearest-rank p95 of 9.1 / 10.1 ms in English and 9.5 / 11.2 ms in Arabic. These local ORM timings exclude network and browser work. Four concurrent authorized roles then completed 200 transaction-scoped operational reads, alternating English and Arabic. All returned ten produced, ten cleared, four hours and 100% released yield. Median and p95 were 64.9 and 89.9 ms, with 4.29 s elapsed overall. No throughput threshold was assumed.

## Local decisions for 20.0.4.0.0

- Prioritize precast because multiple physical hold points precede lifting. Both whole-batch and lot decisions refused blank mix, missing mould, blank lifting clearance, absent timestamps, curing before casting and future completion. The batch also refused absent strength evidence. Keep design thresholds under engineering control.
- Use a logical stock hold pending disposition. The rejected unit stayed in stock. Counts of moves, journal entries, journal lines and project entries stayed unchanged. No automatic write-off or salvage credit. Finance must review final disposition and any impairment separately.
- For metals the test cut 18,000 mm from 20,000 mm with 1,800 mm reusable and 200 mm loss, giving 90% yield. The joinery case used 20 of 25 m² for 80%. These are synthetic balances.
- The earlier baseline reproduced 65 Arabic-first events in 63 methods. Test contexts now follow the active user, expected translations are checked in the intended language, and PDF checks account for Arabic glyph shaping and direction. Default task wording now writes the complete known language pair when a translation is missing. Three additional mobilisation and demobilisation approval tests were corrected and the 34-case workflow rerun passed.
- Signed-in desktop and phone checks at 1440 and 390 pixels showed the expected LTR and RTL directions, zero page overflow and zero reported errors. The offline gallery passed six navigation checks. Restore matched 339 file references and 183 modules.
- For a new local build supply --build-name integrated to scripts/stage_fabrication.py. Use work/integrated instead of work/pilot throughout that rehearsal. Never mix snapshots.

## Regression results for 20.0.4.0.0

Final coverage after replacing the affected integration group with its expanded rerun was 1,384 cases per language. English passed 1,384. Arabic passed 1,383 with the one documented skip. No failures or errors. Operations contributed 423, resources and workflow 275, core and design 351, and the expanded manufacturing and integration group 335. These totals supersede the initial run.

The first integrated rerun completed 1,382 cases per default language. English passed all. Arabic passed 1,381 and skipped the test that temporarily disables Arabic while Arabic users exist. English executed that test. Both runs had zero failures and errors. Matching by module and method confirmed every one of the 63 originally affected methods executed successfully with both defaults.

The dedicated manufacturing suite passed 22 cases after adding paired partial precast tests. Both combined scenarios refused missing strength evidence, froze the mix batch after release, held two units, released one after rework and blocked the rejected unit. The count checks covered stock moves, accounting entries, journal lines and project control entries before and after rejection.

The restored batch survived two upgrades of MRP, the bridges and the addon. Checks covered acceptance, two orders, the 6/4 split, lot links, cutting reference, yield, both PDFs and AED 1,000 in each of finished value, project cost and site ledger. Four readers made 200 cache-invalidated lookups of that same restored record in read-only transactions during other tests. Median and 95th percentile were 96.5 and 181.2 ms in English and 100.0 and 199.6 ms in Arabic. This measures repeated reads of one record. High-volume production load remains unproven.

Portable suite: 1,610 passed of 1,625. A focused rerun isolated 14 website-build skips and one Linux-only process cleanup skip on macOS. All 42 frontend scripts, 16 focused RTL tests and five profile tests passed. Focused runs overlap the larger suites. All tests used local synthetic data or mocks.

## Historical verification and exceptions

**Historical suite, version 20.0.3.1.0.** On four separate English-default synthetic databases with Arabic active, 1,379 tests passed, zero failures, errors or reported skips. Every test start matched the previous single-run inventory by module test file and method, including multiplicity. The four runs used disjoint JAKH tags after upgrading the JAKH modules on each database. The 18 manufacturing and 145 focused results below overlap with these cases. Do not add the counts.

| Group | Cases passed |
|---|---:|
| Operations | 423 |
| Resources and workflow | 275 |
| Core, branding and designer | 350 |
| Assistant, AI, assurance, estimate, health, manufacturing, MCP, meeting and portal | 331 |

The suite ran locally with no live service integration. This is distinct from a complete Arabic-first release run and hosted CI.

- Five local profile and registry checks passed. Sixteen RTL checks passed with the compiler present. The latest focused run passed 145 cases including manufacturing, report rendering, history, module icons, Excel decisions, costing, estimation and material operations.
- The Arabic-first full run on an earlier build reported 65 failures and one error. Replaying the affected non-manufacturing methods against the unchanged 172-module build reproduced 64 failure events and one error, including multiple subtest failures. These include English-only assertions against Arabic messages, translation discrepancies and mixed-direction invoice extraction. Comparison used method names and failure types. It does not establish that every underlying problem is cosmetic. The additional manufacturing valuation failure was addressed as described above. All 18 manufacturing cases then passed on the Arabic-first database. The later two WIP and PDF cases and the 18-case retest on version 20.0.3.1.0 passed.
- An earlier English-default run with both languages installed reported two failures in 1,379 cases on a process loaded before the zero-opening-price correction. Both were manufacturing valuation failures. Only the reruns below count as candidate evidence.
- No live setting is authorized. Keep WIP, absorption, scrap credit, pricing, intercompany and payroll decisions with the owner and finance team. No local compliance conclusions follow from this exercise. HR-11, disabled controls and external providers remain outside this change.

## Operator boundaries

A project manager may read permitted scope. A manager creates engineering records and a different authorized manager approves. Production scheduling requires native work-centre rights. Native operators record duration. Quality and project rights are combined in the test inspector, who cannot be the author or approver. The receiver cannot sign their own installation evidence. The Finance role controls reconciliation fields and journal navigation. Native ACLs also govern source records. These combinations are pilot fixtures pending a least-privilege review.

## Dependency review

The lean builder walks declared dependencies only. Generating the pilot explicitly closes newly triggered bridges, rejecting an unexpected delta. All listed vendor modules declare LGPL-3. The two shipping exclusions for mrp and project_mrp are removed only from the generated file.

| Component | Requires | Behavior and boundary |
|---|---|---|
| mrp | product, stock, resource | Manual root. BOM, work orders, production and component moves. |
| mrp_account | mrp, stock_account | Automatic. Finished cost, WIP actions, labour posting and revised FIFO/average values. Standard price uses the product standard. |
| project_mrp | mrp, project | Automatic project on MO, including BOM defaults. |
| project_mrp_account | mrp_account, project_mrp, project_stock_account | Automatic project analytics for components and work orders. Check against site cost. |
| mrp_landed_costs | stock_landed_costs, mrp | Automatic production targets for landed cost. |
| project_mrp_stock_landed_costs | project_mrp_account, mrp_landed_costs | Automatic analytic distribution for landed cost. |
| mrp_product_expiry | mrp, product_expiry | Automatic expiry check before completion. |
| purchase_mrp | mrp, purchase_stock | Automatic links to purchasing, kits and procurement rules. |
| sale_mrp | mrp, sale_stock | Automatic kit quantities and sales/production links. |
| project_mrp_sale | project_mrp, sale_mrp, sale_project | Automatic manufacturing analytic billable category. No authority to certify. |
| mrp_subcontracting | mrp | Manual, excluded from experiment. Its automatic account, purchase, landed cost and dropship extensions are absent. Custody and reconciliation unverified. |
| Other optional integrations | delivery, repair, POS, website, margin | No additional bridge installed. No Enterprise features assumed. |

## Event and posting map

| Event | Source, identity and permitted effect |
|---|---|
| Tender and estimate | jakh_estimate models boq_intake preview/review/commit, estimate submit/approve/handover and tender outcomes. Never treat a bid or priced line as production authority. |
| BOQ scope | jakh_operations boq_location_budget locks WBS, validates dated totals and assigns approved_revision. Latest approved per contract line. Unique allocation_id + location_id. Contract activation and released WBS required. |
| Request | jakh.fabrication.demand has a unique contract_line_id derived from allocation_id. WBS row version serializes requests. Repeated button opens the same record. No journal, move, MO or control entry. |
| Material plan | material_lifecycle links a budget line to approved document revisions, product and allocations. Unique plan_id + location_id. Keep material-plan quantities separate from commercial BOQ quantities. |
| Shortage and purchase | material_workflow action_prepare_shortage locks an approved site request and reopens request_id. procurement release uses unique jakh_request_id on PO and unique cost per request line. Do not treat site shortage as component procurement without an explicit link. |
| Receipt and bill | material_matching gates purchase matching. project_control creates signed receipt facts keyed by move. Real-time stocked bills go to inventory. Expense line actuals use line identity. Linked foreign-currency supplier bills currently refused. |
| Inspection | material_lifecycle requires a done supplier-to-internal lot move, matching purchase request/project/WBS and accepted assurance case. One release per receipt_line_id. Production needs a separate finished-output inspection and quantity hold. |
| Manufacturing | Native raw and finished stock moves and work orders own values. project_mrp_account may add analytics. Never repost these as project actuals from the request. |
| Issue, return and scrap | material_workflow locks requests/returns, checks perpetual inventory, journal and expense location. Project source keys use stock.move ID plus site_issue or site_return. Material scrap uses a distinct move key. Internal relocation must add zero consumption. |
| Site and commercial | Installation locks lot, WBS and project. Decisions unique by inspection_id. No second cost or automatic certificate. Commercial revenue remains with certified billing. |
| Overhead and reporting | cost_allocation posts and reverses by allocation line. landed_costs has its own posting path. Never duplicate native absorption. project_control enforces unique company_id + source_key. Reconcile its report to cost_snapshot, cost_control and analytic/journal lines. jakh_core lock_dates and native account.move fiscal lock checks remain authoritative. |

## Upgrade finding and reversal

A native-only upgrade after successful opt-in failed during stock view validation. The partially built registry queried two project-manager read permissions before jakh_operations supplied jakh_material_request_id. The pilot scopes both to allowed companies while retaining the original linked request read check. The contextual company domain defers resolution until access evaluation. The XML loader checks original group, operation, model and domain and refuses unexpected rules. No native source changes. This changes two permissions **inside the pilot database**, so do not enable it on an existing tenant. The uninstall hook targets the baseline domains. For recovery use a matched pre-pilot database and filestore or discard the synthetic environment. Uninstall and a full production migration remain unqualified.

## Reproduction

1. Use a new detached environment with the repository dependencies and private PostgreSQL socket. Keep generated runtimes under the checkout's ignored work directory. Use scripts/prepare_source.py with the locked Odoo archive and use the extracted version directory as SOURCE.
2. Run scripts/build_clean_runtime.py with --archive and --destination work/clean. Run scripts/build_lean_runtime.py with --source SOURCE --addons addons --profile deploy/runtime-modules.json --destination work/lean. Generate work/pilot.json with scripts/manufacturing_pilot.py SOURCE work/pilot.json. For the integrated profile run scripts/stage_fabrication.py SOURCE work/pilot.json with a fresh work/pilot destination. It registers the pilot icon, tracked history and four workflow-only Excel exclusions in temporary copies before invoking the lean builder. Native-only comparisons use the original lean builder without the additions. Never replace an existing runtime in place.
3. Validate each snapshot using native_staging.snapshot_addons. Initialize three new marked databases separately with --without-demo --no-http --max-cron-threads=0 --stop-after-init. Use bootstrap metadata only on initial install. Install baseline inventory for clean and lean. On fresh pilot add only mrp to the baseline install command. Confirm all installed names equal each runtime manifest. Activate en_US and ar_001 and check res.lang.
4. Switch the disposable lean database to pilot code and install mrp. Compare 172 → 182. Add scripts/pilot_addons to pilot paths only and install jakh_manufacturing. Confirm 183. Upgrade the ten native modules and the pilot twice. Never point this procedure at existing customer data.
5. Upgrade the addon before testing a changed schema, including the required-on-site date. Set JAKH_SOURCE_SCRIPTS to the absolute repository scripts directory, supply an offline Chromium binary in JAKH_PDF_CHROMIUM_BINARY and put rtlcss on PATH. Use a separate loopback test port for each process. Run the post-install test tag /jakh_manufacturing with both languages active. Fixtures use transaction rollback. Run tests/test_manufacturing_pilot.py for profile drift. Compare the selected native classes in the results below. Reset by starting with new private database and data directories. Keep old environments stopped.

## Baseline provenance

- [x] Use a separate worktree and a synthetic PostgreSQL cluster. No HTTP service for users, cron, demo fixtures or connected providers. Vendor archive Community 20.0.post20261012, 421913080 bytes, SHA-256 `53b2b33a58b9e0f743d2076b01b5a955a867c044de232aed109d838e45018961`. Python 3.12.14 and PostgreSQL 16.16 on macOS. PostgreSQL is a local test build, different from locked 16.15.
- [x] Preserve the clean product. The customer product test requires every addon in `addons/`. Keep the optional code in `scripts/pilot_addons/` until the owner approves product packaging. Do not expose that path or the pilot inventory to a normal tenant. This is an experiment, not a second customer edition.

Historical baseline only. The portable run discovered 1,619 cases before the new tests. It had 69 skips, 1,539 passes and 11 sandbox errors. All 11 passed when rerun with local sockets and process inspection available. The 42 frontend checks and the 103-case estimation and operations comparison preceded the final addon changes. These are separate from the current candidate evidence.
