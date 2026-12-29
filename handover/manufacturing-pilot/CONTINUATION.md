# JAKH Manufacturing · Continuation checklist and decision log

Started 28 December 2026 on `manufacturing/isolated-pilot`, from staged tree `81ad5552` (58 files) on base `65a71de7`.
Source only, on its own branch. Nothing has been published, enrolled or deployed. All figures and names are synthetic.

Status words: **Done** means built and its named tests passed in English and Arabic. **Building** means work has started.
**Open** means not started. **Owner** means a policy or engineering decision is needed. A skipped test is not a pass.

## Starting point, checked before any change

| Check | Result |
|---|---|
| Staged tree, base commit, patch reversal | Exact match with the handover |
| Manufacturing tests, English database | 26 run, 0 failed, 0 errors, 0 skipped, 183 modules |
| Manufacturing tests, Arabic database | 26 run, 0 failed, 0 errors, 0 skipped, 183 modules |
| Portable suite | 1,626 found, 0 failed, 15 skipped |
| Frontend scripts | 42 passed, 0 failed |

## Phase checklist

| Phase | Item | Status |
|---|---|---|
| 1 | Baseline reproduced, guarded test runner | Done |
| 1 | Install into a new empty database: 183 modules with the addon, 172 without it | Done |
| 1 | Repeatable server package, built and tested on this Mac on the engine the server uses. A customer with fabrication and one without it run side by side | Done locally; the container build on a server needs authorisation |
| 2 | Rejected or damaged unit replaced against the same approved demand | Done |
| 2 | Change of revision after purchasing or production has started: built units keep their revision, the balance is made again | Done |
| 2 | Native ways around a completed controlled order closed (reset, unbuild, edited or counted quantities) | Done |
| 2 | Production order held to the approved quantity and components | Done |
| 2 | Authorised two-person reversal of completed production | Done |
| 3 | Revision history with approvers, quantity, materials, limits and evidence | Done |
| 3 | Approved alternates; sub-assemblies on several levels with their own order and check; loops refused | Done |
| 3 | One approved request made in several batches, never above the approved quantity | Done |
| 3 | Shifts, weekly capacity, stoppages and moving interrupted work | Done |
| 3 | Finished units and components shared between projects; a batch uses shared stock or makes its own | Done |
| 4 | Scrap record: reason, second person, exact lot, one stock movement, one journal entry, one cost entry | Done |
| 4 | Spoiled component: fresh inspection, reuse of spare stock, one controlled repurchase | Done |
| 4 | Offcut stock list, offcut scrap and planned allowance comparison | Done |
| 4 | Waste transfers: weight, destination, carrier, transfer note, evidence, independent close, posted sale and haulage links | Done |
| 4 | Rework as its own order for the held lot, tied to a non-conformance report | Done |
| 4 | Serial split and merge, supplier recall, subcontract custody | Done |
| 5 | Realistic jobs: precast walls first (4 cases), then steel beams, curtain wall, doors and pipe spools | Done with synthetic data |
| 5 | Acceptance limits entered by engineering and values measured per lot | Done; the real limits must come from the engineers (O4) |
| 5 | Numbered elements and subcontracted trade work | Done |
| 5 | Automatic cutting plan for bars and sheets | Not built; see the suggested additions |
| 6 | Commitment, WIP, stock, journal and project reconciliation; late bills, credits, exchange rates, landed cost, period locks, closed projects and payroll overlap | Done with synthetic data; real rates, tax and payroll rules need the specialists |
| 7 | Workflow runs on the ERP's own designations, from its own screens; two workshop designations added | Done |
| 7 | Access given by the addon is taken back when the addon is removed | Done |
| 7 | Access of every designation compared with and without the addon | Done; effects outside manufacturing are listed below for the owner |
| 7 | New screens opened by the right roles in both languages at 1,440 and 390 pixels | Done |
| 7 | Role dashboards, in-app help and reports in both languages | Done |
| 7 | Direct calls, imports and exports by outsiders, readers and staff; United Arab Emirates, Saudi and Egyptian settings | Done |
| 8 | Simultaneous decisions on scrap, replacement and waste | Done |
| 8 | Upgrade of the populated 20.0.7.0.0 copy to 20.0.14.0.0, change-history migration, and removal | Done |
| 8 | Full four-group regression on the final build | Done |
| 8 | Matched database and file backup and restore of the upgraded copy | Done |
| 8 | Volume and response times | Done; measured with 252 batches and 303,126 stock records, limits below |

## Control gaps found by reading the native engine

Each gap gets a failing test before its fix.

| # | Gap | Status |
|---|---|---|
| G1 | Releasing a batch lifts the hold on every lot, including a rejected one | Closed |
| G2 | An order moved to another production group leaves fabrication control | Closed |
| G3 | Unbuild, reset to progress and reset to draft act on completed controlled orders | Closed |
| G4 | Writing the produced quantity on a completed order rewrites its posted finished move | Closed |
| G5 | A pending rework decision needs every order in the group finished | Closed |
| G6 | Native scrap of a fabricated lot needs no reason, second person or project cost | Closed: refused outside the scrap record |
| G7 | Scrap of a fully reserved lot leaves one unit of stock without a lot and one below zero | Closed: one line per stock record, exact lot |
| G8 | Scrap of a finished lot linked to its order takes stock from the virtual production location | Closed: source location and lot verified after posting |
| G9 | Scrap of material already entered as used leaves the order holding stock that is gone. Found by the simultaneous check | Closed: the entry is cleared, components are reserved and inspected again |
| G10 | None of the ERP's designations could open a batch. Earlier tests used hand-picked groups | Closed: tested with the designations themselves |
| G11 | Scrap and replacement forms saved in tests but not in a browser, which sends every field on the screen | Closed: tested with the browser's values |
| G12 | Removing the addon left native production rights on people whose designation was gone | Closed: taken back and logged |
| G13 | Odoo's sales link let the Estimator, Tendering Manager and Director edit production orders: quantity, dates, produced units and reservations | Closed: they read orders only. The original rights return if the addon is removed |
| G14 | An approved order's quantity or components could be changed before purchase, inspection or completion without a new approval | Closed: compared with the approved revision at each step |
| G15 | On an upgraded database the two workshop designations lacked their own leave and attendance access | Closed: added by the upgrade |
| G16 | The language check compared words, not screens, so a new screen could show English while the test passed | Closed: every label is checked on its own screen |
| G17 | Files on a closed waste transfer or decided scrap record could be rewritten, renamed or moved | Closed: the ERP's own file lock now covers them, and released batches |
| G18 | A manager could take over a colleague's draft, submit it and approve it alone. Only the first author was barred | Closed: the author and the submitter are both barred from approving and inspecting |
| G19 | One approved request could hold only one batch, and splitting it would have needed a new drawing | Closed: batches share a request by location, and the sum is locked |
| G20 | Odoo blocks a stopped machine without telling the planner, so work could be booked into the stoppage | Closed: one record blocks the start, the calendar and the load report |
| G21 | Odoo revives a cancelled component line when an order is split, which would bring back a replaced material | Closed: the line is removed and the use of the alternate stays on record |
| G22 | In an order that takes in and returns the same product, average cost could mix the repaired value into the units taken in | Closed: the units taken in are always valued first |
| G23 | A value measured before a repair still counted for the repaired lot | Closed: every value is recorded again after the repair |
| G24 | The history and spreadsheet registers did not know the new record types | Closed: registered, and a test compares them with the code |
| G25 | A supplier price that arrives after the units are built changes their stock value, but not the journals or the project cost | Closed for fabrication: the cost check shows the difference and Finance posts one correction |
| G26 | A supplier credit for the price only made Odoo treat the goods as not billed and use the order price again | Closed for fabrication components, and later for all stock (G35) |
| G27 | Goods received and used within the same second were valued at zero, because Odoo dates stock movements to the second | Closed: the posting waits for the next second, and a test forces the case |
| G28 | Opening a list of batches asked the database again for every batch | Closed: 281 questions became 44 for 80 batches, and a test fails if they grow with the list |
| G29 | Three buttons gave an outside user an empty window that contained record numbers | Closed: read access is checked first, and every button is tested with outside users |
| G30 | After a reversal and a late bill, the cost check asked for a correction of differences that cancel each other | Closed: differences of one product are added up before the check |
| G31 | Five workshop texts, among them the shortcut names on the production dashboard, stayed English for Arabic users. The language test only checked that the words existed | Closed: marked as program text, and the test now asks for the text a user would get |
| G32 | Two workshop reports had other names than their menus, and three help pages had fewer steps than the ERP requires. Found by the ERP's own tests | Closed: same names, five steps on every page |
| G33 | Standard ERP: a supplier bill or credit at another price was refused once average-cost or first-in-first-out goods were used on site | Closed: the bill posts, and the difference goes with it to stock, journals and the project |
| G34 | Standard ERP: with two receipts mixed at average cost, a late price was accepted but part of the difference disappeared without a message | Closed: every later use is calculated again |
| G35 | Standard ERP: a price-only credit made received goods look unbilled, and a price-only debit note billed them twice. Project closeout then refused the order | Closed for stock value and billed quantity. The upgrade corrects the billed quantity of existing orders |
| G36 | Standard ERP: goods sent back to the supplier kept the order price, so the goods that stayed took part of their difference | Closed: they take the billed price once everything kept is billed |
| G37 | Standard ERP: a Finance user could not post a bill for lot-valued goods, because Odoo asked for rights on lots | Closed: the server updates the value; Finance gets no new right |
| G38 | Standard ERP: at standard cost a bill at another price was refused, although a standard cost does not follow it | Closed: the bill posts and nothing else changes |
| G39 | Standard ERP: every Arabic dashboard gauge called its target "linked record number", the Arabic of a technical field with the same English name | Closed: "المستهدف", the word a screen reader already spoke. A test keeps the two the same. The technical field keeps its own Arabic |

## Decisions taken

| # | Decision | Reason |
|---|---|---|
| D1 | A replacement is its own authorised record, for exactly the rejected quantity | Keeps the batch quantity cap unchanged and the history intact |
| D2 | The replacement order joins the batch's production group | Holds, recall, trace and cost already follow the group |
| D3 | The batch and each replacement have separate caps, component checks and workshop evidence | A recast panel has its own mix, curing and strength record |
| D4 | A replacement needs a new output lot | A reused lot could inherit an earlier pass or reject |
| D5 | A rejected lot stays on hold after the batch is released | Release never disposes of a reject |
| D6 | A replacement runs on the batch's frozen revision, and only while its drawing is still current | It completes an approved batch; a superseded drawing already stops all work |
| D7 | No scrap, credit, certificate, invoice or contract quantity change comes from a replacement | Physical, financial and commercial decisions stay separate |
| D8 | A scrap record, not Odoo's own scrap screen, removes fabricated stock | One place for reason, authority, lot and cost |
| D9 | Stock with a value needs Finance, who chooses project or company cost. Stock without value needs any second authorised person | Matches the ERP's existing loss process; nothing is charged by default |
| D10 | Scrap posts only when the scrap location has a loss account | A movement without its journal entry would break reconciliation |
| D11 | The project cost entry uses the ERP's existing loss source and posting link | No second cost ledger; the ERP's own reconciliation report covers it |
| D12 | Scrap above the BOM allowance is shown, not blocked | The allowance is a planning figure, not an authority |
| D13 | A good unit scrapped after release needs a replacement until the site accepts | The approved quantity must still be met |
| D14 | A waste transfer records documents and weights only | It moves no stock, posts nothing and claims no compliance |
| D15 | Access follows the ERP's designations. The addon adds Production Manager and Production Operator, and read-only fabrication status for eight existing roles | People keep one designation; no hand-picked rights |
| D16 | The Production Manager prepares and produces, requests scrap, and approves nothing | Preparation and approval stay with different people |
| D17 | An order must match its approved quantity and exploded components. Splitting is allowed, within one rounding step per split | A change of recipe or quantity is an engineering decision |
| D18 | Sales and tendering roles see production orders but cannot change them | Their job needs status, not control of the workshop |
| D19 | On phones, scrap and waste lists open as cards; empty decision fields stay hidden until used | Wide tables do not fit a phone |
| D20 | Units already built keep their drawing, materials, limits and evidence. Only the remaining quantity is made again | A later drawing cannot rewrite what was built |
| D21 | Material already on order stays with the batch and counts towards the new need. Nothing is cancelled at the supplier | Cancelling an order is a purchasing decision |
| D22 | Hours worked on the cancelled balance stay in the batch cost | The work was done and paid |
| D23 | A unit that has passed inspection cannot be marked for replacement by a revision. It goes through scrap | Loss of a good unit needs the scrap authority |
| D24 | Alternates and sub-assemblies are part of the approved engineering. An alternate can be used only before the component inspection | The inspector checks what will really be used |
| D25 | A sub-assembly is made inside its batch, with its own order, inspection and lot | Holds, trace and cost already follow the batch |
| D26 | A stoppage uses Odoo's own downtime record and an absence in the work centre calendar | No second calendar |
| D27 | Rework is an order for the whole held lot. The same lot returns and stays on hold until a new inspection | No unit is added or lost |
| D28 | Rework uses the ERP's existing non-conformance report | No second quality register |
| D29 | The system suggests no acceptance limit. A batch without limits works as before | Limits are an engineering responsibility |

On 29 December 2026 the owner asked for the remaining items to be finished without further questions, using recognised
global practice. Each choice below names its reason, so any of them can be reviewed or changed. IAS and IFRS are used as
the accounting reference. They do not replace advice on local tax, payroll law or audit.

| # | Finance (owner questions O2, O3, O7, O10, O11) | Reason |
|---|---|---|
| D30 | Unit cost is material at average cost or FIFO, workshop hours at their rate, and overhead at normal capacity | IAS 2: cost of conversion; idle time is not inventory |
| D31 | Repair and reversal cost is a loss of the period by default. A company setting can keep repair cost in the unit | IAS 2.16(a): abnormal waste is an expense |
| D32 | Finance chooses project or company for every loss. The cause suggests an answer: design, client and test causes to the project, workshop, material and supplier causes to the company | IFRS 15.98(b): wasted cost is not a contract cost unless the contract allows it |
| D33 | A rejected unit stays in stock at cost, on hold, until Finance writes it off. Its value is shown and raised as an alert | No loss is hidden, and no loss is booked without a person |
| D34 | A project is charged once, when units are issued to site or written off | Making a unit is stock, not project cost |
| D35 | A late supplier bill corrects stock, unfinished work and the project in the share each one still holds | The value follows the goods |
| D36 | The system calculates a correction. One Finance user prepares it and another posts it. A company limit may allow one person for small amounts; it starts at zero | Two-person control |
| D37 | A correction is refused for a closed project, a locked period, a future date, or a date before the last stock closing | Closed periods stay closed. A closed project is reopened through its final account |
| D38 | Differences in unfinished work and labour are shown, never posted by the system | They need a person's judgement |
| D39 | A supplier credit for the price only lowers the cost of the batch components | Odoo alone would fall back to the order price |
| D40 | Odoo's landed cost is refused once the goods were used | It would leave part of the cost in stock that is gone |
| D41 | Payroll adjusts workshop cost by the hours recorded in the workshop | One set of hours, no second payroll ledger |

| # | Reversal, lots and sharing | Reason |
|---|---|---|
| D42 | Completed production is reversed by a request and a posting by Finance. Materials return at the cost they were used at. Labour and overhead become a loss | The original records stay; nothing is deleted |
| D43 | Units that were judged, delivered, shared or sent out cannot be reversed. They go through scrap or return | The history of a decision cannot be undone |
| D44 | A lot is split or joined only before its decision, by independent quality staff, with measurements taken again for every new lot | Nobody can rename a unit to avoid a rejection. This also answers O13 |
| D45 | Splitting and joining cost nothing and use one controlled order | Traceability runs through the ERP's own lot links |
| D46 | Sharing moves no stock and no money. The project that installs the unit pays at site issue. The giving batch must replace what it gave | One stock ledger and one project charge |
| D47 | Only units of the same recipe and size can be shared, and quality inspects the units on arrival | The second project has its own responsibility for acceptance |
| D48 | Components bought for a batch are kept for it against every other production order | They were approved and paid for that batch |

| # | Recalls and subcontractors | Reason |
|---|---|---|
| D49 | A supplier recall finds everything made from the named lots each time it is asked, in every project | A stored list would miss what is made later |
| D50 | A recalled lot stays on hold until a test record declares it safe, also after the recall is closed | ISO 9001 8.7: nonconforming output is controlled until it is decided |
| D51 | The person who placed the recall cannot declare a lot safe or close it. Closing needs a manager | Two-person control |
| D52 | A recall creates no supplier credit | A claim is a commercial decision |
| D53 | Goods at a subcontractor stay company stock at their value, in one place for each subcontractor | Ownership does not change with the delivery note |
| D54 | A batch cannot be released or accepted while its goods are away. A loss needs a scrap record | Nothing is accepted unseen |
| D55 | The subcontractor's work is bought with an ordinary purchase order linked to the record | No second purchasing process |

| # | Dashboards, speed and server | Reason |
|---|---|---|
| D56 | Fabrication reminders are added to the dashboards people already have. Production gets its own | One start screen for each person |
| D57 | A reminder counts only what the reader may open, and disappears at zero | The number and the list always agree |
| D58 | The server package is a separate edition. The standard inventory does not change | A customer without fabrication gets nothing new |
| D59 | A customer's module is never uninstalled to go back. An image is always paired with its own backup | Removing the module deletes its history |
| D60 | A production posting waits up to one second when its material was received in the same second | The right cost matters more than one second |
| D61 | The cost check compares each product in total, not each movement. Two products never cancel each other | A reversal returns material at the price it left with; different products can use different accounts |
| D62 | For ordinary stock the difference posts together with the supplier's document, without another approval | Posting the bill is already Finance's decision; the rest is arithmetic. Mainstream ERPs do the same |
| D63 | Nothing posted earlier changes. The difference is one new journal entry and one new cost line on the same project, WBS and accounts | A clear trail in both directions |
| D64 | The difference carries the date of the supplier's document, but never one before the issue it corrects or before a stock closing | A locked month stays locked |
| D65 | A closed project takes no more cost. The amount stays in the consumption account, and a note on the bill names it | Finance decides whether to reopen the project |
| D66 | Fuel issues, lost returnable items and recorded scrap losses follow the price too | They store the same cost |
| D67 | Fabrication batches keep their own cost check with two Finance users | A batch mixes material, labour and overhead; D35 stays as it is |
| D68 | Manual edits of a posted issue are still refused | Only a supplier's document may change its cost |
| D69 | Material charges its project when it is issued to site, not when the supplier bills it | Stock is an asset until it is used; IAS 2. Project account and project control then agree |
| D70 | The upgrade moves the project account on posted journals. No amount, ledger account or date changes | Otherwise material billed before and issued after the upgrade would be charged twice |
| D71 | Keeping stock for its project is a company setting that starts off | It changes daily work in the stores; the storekeepers have to agree first |
| D72 | What a project holds is worked out from the stock movements. There is no second stock record | Nothing can drift apart |
| D73 | The manager of the project that holds the stock, or a Director, decides. Never the person who asked | Two-person control |
| D74 | No money moves with a release. The project that uses the material pays on issue | One charge, at one point |
| D75 | A closed project holds nothing. An open request blocks the final closing | Leftover stock must not stay blocked for ever |
| D76 | An approved loan between batches writes the same release record | One rule for the store and the workshop |

## Policy questions and how they were settled

On 29 December 2026 the owner asked for global best practice instead of an answer to each question. Every choice can be changed. The numbers refer to the decision log above.

| # | Question | Decided | Basis |
|---|---|---|---|
| O1 | Who may authorise a replacement? | A manager who neither requested it nor rejected the lot | Two-person control |
| O2 | Who bears the cost of a rejected unit? | It stays in quarantined stock at cost, with an alert, until Finance writes it off or recovers it | D33 |
| O3 | Production valuation, overhead and scrap credit | Materials at average cost or FIFO, hours at their rate, overhead at normal capacity. Offcuts and scrap carry no value until sold | D30; IAS 2 |
| O4 | Engineering acceptance limits | **Still open.** Only the responsible engineer can give them. The system refuses to suggest any | Safety |
| O5 | Volume and response times | Limits below, each at least five times the measured value | Measured on 29 December 2026 |
| O6 | May the Production Manager prepare engineering and post production? | Yes. A Director still approves | Two-person control |
| O7 | Who bears scrap by cause? | Finance decides each case. The cause suggests project or company | D32; IFRS 15 |
| O8 | Carrier and permit fields on waste transfers | Hazardous waste needs a licensed treatment route and a carrier permit that is still valid on the day of dispatch. The local rule itself needs the HSE officer | Common duty-of-care practice |
| O9 | Access effects outside manufacturing | Accepted: read-only or narrower. Odoo's work-in-progress posting screen follows the ERP's existing accounting-manager right | Least privilege |
| O10 | Labour and overhead of reversed production | A loss on the project or the company. Only materials return to stock | D31, D42 |
| O11 | Cost of rework | A loss of the period by default. A company setting can keep it in the unit | D31; IAS 2.16(a) |
| O12 | Release while a non-conformance report is open | Allowed if the lot itself has passed. Site acceptance waits until every report is closed | ISO 9001 8.7 |
| O13 | Rework of part of a lot | Split the lot first, then judge and repair the part | D44 |
| O14 | Testing after a repair | Every value is entered again | ISO 9001 8.7.1: conformity is verified again after correction |

### Speed limits

Measured on this Mac with one process, 252 batches and 303,126 stock records. A server needs its own measurement before its limits are promised to a customer.

| Action | Measured, first and at full size | Limit |
|---|---|---|
| Open one batch | 0.05 and 0.22 s | 2 s |
| List 80 batches | 0.01 and 0.05 s | 1 s |
| Open a dashboard | 0.03 and 0.17 s | 2 s |
| Approve a batch | 0.12 and 0.20 s | 2 s |
| Complete an order | 0.98 and 0.98 s | 5 s |
| Decide a lot, release, or issue to site | 0.14 and 0.16 s at most | 2 s |
| Trace report data | 0.21 and 0.02 s | 3 s |
| Cost check of one batch | 0.01 and 0.17 s | 3 s |
| Find everything made from a recalled lot | 0.07 s | 5 s |

Measured on the final code. Completing an order takes up to one second longer when its material was received in the same second (D60), as in this test. Without that wait it took 0.16 and 0.50 s. The list and the dashboards no longer ask the database again for every batch, and a test fails if they start to.

## Access effects outside manufacturing

Measured by comparing 29 shared designations over 795 shared record types, with and without the addon. Repeated on 20.0.14.0.0 with the same result. Nothing changes where the addon is not installed.

| Effect | Who | Why |
|---|---|---|
| Can read stock lots | CFO, Accountant, Project Accountant, Auditor, Project Manager, Quality and HSE, Planner | Lots appear on releases, inspections and scrap records |
| Stock transfers and movements now limited to the person's own companies | Director, Project Manager | Already part of the staged work; narrower than before |
| Can open Odoo's work-in-progress posting screen | CFO, Director | Comes with Odoo's production accounting; it posts only when someone confirms it, and needs the ERP's own accounting-manager right |
| Can read bills of materials | 23 designations | Comes with Odoo's manufacturing application |
| Can read fabrication status | 14 designations | Read-only; costs stay limited to Finance and audit roles |

The comparison also showed multi-currency and price-list options. They come from a second active currency in the test data, not from the addon. This was confirmed on a copy without it.

## Findings in the standard ERP, for the owner

Found while testing against synthetic data. On 29 December 2026 the owner approved correcting the supplier bill problem. It is corrected for every customer, with or without fabrication (G33 to G38, D62 to D68). The owner then approved the Arabic word on the dashboards (G39). The owner later approved the last two points as well (D69 to D76). They are described in [project stock](../project-stock-2026-12-29/README.md).

| Finding | Effect | Now |
|---|---|---|
| Ordinary site issues carried no project account on their journal | The project account and project control differed until the bill arrived | Corrected: the issue charges the project account, the bill does not |
| Material bought for one project was not protected from a site issue of another project | One project could use what another had paid for | Built as a company setting, off until the storekeepers agree |

**What the correction does not do.** Differences that were lost before the upgrade are not searched for or posted. The normal stock closing shows them. A later supplier document can also bring some of them up. Exchange rate and tax rules are Odoo's and did not change.

## Suggested additions, not built

Mould and tooling register with use counts; curing schedule with strength-test reminders; printed lot labels with QR codes;
a simple operator screen for starting, stopping and recording output; an automatic cutting plan for bars and sheets.

## Test log

| Date | Scope | English | Arabic |
|---|---|---|---|
| 28 Dec 2026 | Starting baseline | 26 passed | 26 passed |
| 28 Dec 2026 | Four regression groups, first run | 1,463 passed, 4 failed; fixed | 1,462 passed, 4 failed, 1 skipped; fixed |
| 28 Dec 2026 | Four regression groups, final code | 1,479 passed | 1,478 passed, 1 skipped |
| 28 Dec 2026 | Manufacturing tests on a new empty installation | 117 passed | Not run; the Arabic run is in the final groups |
| 29 Dec 2026 | Four regression groups on 20.0.10.0.0 | 1,573 passed | 1,572 passed, 1 skipped |
| 29 Dec 2026 | Every manufacturing test again after a last column change | 211 passed | 211 passed |
| 29 Dec 2026 | Four regression groups on 20.0.14.0.0, first run | 1,696 passed, 3 failed; fixed | 1,695 passed, 3 failed, 1 skipped; fixed |
| 29 Dec 2026 | Four regression groups on 20.0.14.0.0, final run | 1,698 passed, 1 failed; fixed | 1,697 passed, 1 failed, 1 skipped; fixed |
| 29 Dec 2026 | The failed class again, with the language check | 17 passed | 17 passed |
| 29 Dec 2026 | Late supplier prices: the first 15 new tests on the old code | 15 failed, as intended | Not run |
| 29 Dec 2026 | Four regression groups on 20.0.14.0.1 with the standard ERP correction | 1,733 passed, 1 failed; fixed | 1,732 passed, 1 failed, 1 skipped; fixed |
| 29 Dec 2026 | The failed test again: loose steel and a batch on one bill | 1 passed | 1 passed |
| 29 Dec 2026 | Core group after the Arabic correction | 351 passed | 350 passed, 1 skipped |
| 29 Dec 2026 | 20.0.14.1.0, project account and kept stock: every native test with fabrication (183 modules) | 1,842 passed after a rerun | 1,842 passed after a rerun |
| 29 Dec 2026 | The same on a standard customer without fabrication (172 modules) | 1,413 passed after a rerun | 1,413 passed after a rerun |

| Date | Check that does not depend on language | Result |
|---|---|---|
| 28 Dec 2026 | Portable suite and frontend scripts | 1,619 passed, 15 skipped, 0 failed; 42 frontend passed |
| 28 Dec 2026 | Eight two-user races | All left one result |
| 28 Dec 2026 | New empty installation | 183 modules with the addon, 172 without |
| 28 Dec 2026 | Upgrade from 20.0.7.0.0 | 0 errors, business records identical |
| 28 Dec 2026 | Backup and restore after the upgrade | 1,184 tables, 116,116 rows and 307 files identical. A copy with replacement, scrap and waste records also matched |
| 28 Dec 2026 | Removal | No leftover rights or tables; counts unchanged; 182 modules |
| 28 Dec 2026 | Screens at 1,440 and 390 pixels | 36 views passed; every new form and list was also reviewed by eye |
| 29 Dec 2026 | Portable suite and frontend scripts | 1,619 passed, 15 skipped, 0 failed; 42 frontend passed. An earlier run had one failure, now fixed (G24) |
| 29 Dec 2026 | Seventeen two-user races, on two fresh copies | All left one consistent result. A first attempt stopped at race 11 on an error in the check script itself; the script was corrected |
| 29 Dec 2026 | New empty installation | 183 modules, 0 errors |
| 29 Dec 2026 | Upgrade from 20.0.7.0.0 to 20.0.10.0.0 | 0 errors, business records identical, one seeded engineering change filed once |
| 29 Dec 2026 | Backup and restore of a copy with the new records | 1,201 tables, 119,499 rows and 352 files identical |
| 29 Dec 2026 | Removal | No leftover rights or tables; counts unchanged |
| 29 Dec 2026 | Access of 31 designations over 830 shared record types | Unchanged from 20.0.9.1.0 except two display options that come from the test currency |
| 29 Dec 2026 | Screens at 1,440 and 390 pixels | 92 views passed; every new screen was also reviewed by eye |
| 29 Dec 2026 | 20.0.14.0.0: portable suite and frontend scripts | 1,624 passed, 15 skipped, 0 failed; 42 frontend passed |
| 29 Dec 2026 | 20.0.14.0.0: thirty-one two-user races on three fresh copies | All left one consistent result: 17 workshop, 10 stock and lot, 4 finance |
| 29 Dec 2026 | 20.0.14.0.0: new empty installation | 183 modules, 0 errors |
| 29 Dec 2026 | 20.0.14.0.0: upgrade from 20.0.7.0.0, run twice | 0 errors, business records identical, the AED 1,000 batch matches in stock, journals and project |
| 29 Dec 2026 | 20.0.14.0.0: backup and restore of a copy with recalls, split lots and subcontractor goods | 1,216 tables, 120,016 rows and 413 files identical |
| 29 Dec 2026 | 20.0.14.0.0: removal | No leftover rights or fabrication tables; counts unchanged |
| 29 Dec 2026 | 20.0.14.0.0: access of 31 designations | Outside manufacturing unchanged from the previous version |
| 29 Dec 2026 | 20.0.14.0.0: screens at 1,440 and 390 pixels | 120 views passed. Keyboard use passed on the batch, recall, subcontractor and dashboard screens in both languages |
| 29 Dec 2026 | 20.0.14.0.0: server package | Two identical builds. A customer with fabrication, one without, and one that added it later all signed in on the server's engine. The container build and the engine download were not tested |
| 29 Dec 2026 | 20.0.14.0.1: late price tests on a standard customer without manufacturing (172 modules) | 31 passed |
| 29 Dec 2026 | 20.0.14.0.1: portable suite and frontend scripts | 1,624 passed, 15 skipped, 0 failed; 42 frontend passed |
| 29 Dec 2026 | 20.0.14.0.1: thirty-five two-user races on four fresh copies | All left one consistent result. The four new ones: a bill against a site issue, two bills, one bill posted twice, a price credit against a site issue |
| 29 Dec 2026 | 20.0.14.0.1: new empty installations | 183 modules with the addon, 182 without it but with Odoo's manufacturing, 0 errors |
| 29 Dec 2026 | 20.0.14.0.1: upgrade from 20.0.7.0.0, run twice; then backup and restore | 0 errors, business records identical; 1,216 tables, 118,810 rows and 307 files identical |
| 29 Dec 2026 | 20.0.14.0.1: speed of one bill | 0.36 s when 50 earlier issues change price, 0.04 s when the price is as ordered. About 11 database questions for each issue that changes |
| 29 Dec 2026 | 20.0.14.0.1: server package | Two identical builds; three customers signed in: with fabrication, without, and with it added later |
| 29 Dec 2026 | After the Arabic correction: seven dashboards opened in both languages | All 15 gauges show the right word in each language |
| 29 Dec 2026 | After the Arabic correction: portable suite and frontend scripts | 1,625 passed, 15 skipped, 0 failed; 42 frontend passed |
| 29 Dec 2026 | 20.0.14.1.0: portable suite and frontend scripts | 1,626 passed, 14 skipped, 0 failed; 42 frontend passed |
| 29 Dec 2026 | 20.0.14.1.0: seven two-user races | All left one consistent result. Three are new: two issues of the last free stock, one release approved twice, a release against an issue |
| 29 Dec 2026 | 20.0.14.1.0: upgrade from the previous version, and new empty installations | 0 errors with fabrication (183 modules) and without (172). The new setting is off in both |
| 29 Dec 2026 | 20.0.14.1.0: speed over 150,000 stock movements and 200 products | Checking one product 0.08 s; the whole list of kept stock 0.7 s. The first version took 0.9 s for one product and was corrected |
| 29 Dec 2026 | 20.0.14.1.0: new screens at 1,440 and 390 pixels in both languages | Lists, release form and material request reviewed by eye at both sizes, the setting at 1,440 only. Quantity and unit overlapped on a phone; corrected |

The three failures of the first run were untranslated shortcut names, short help pages and a report list that did not know the new reports (G31, G32).
The one failure of the final run was a test that expected the old Arabic word for "Cause". Afterwards only that word and a blank line at the end of two test files changed. Those tests passed again.
The races, the new installation, the removal and the access comparison ran before the corrections of G31 and G32, which changed names, help text and tests only. The package check then repeated a new installation on the corrected files.
The files of 20.0.14.0.0 had the fingerprint `9602fd4a978cd530cf3fe2325759af88587e2d0e9fc4ab198a98efaa0f90909f` (SHA-256 over the checksums of `addons` and the optional addon).
The files of 20.0.14.0.1 have the fingerprint `5444c8a957de5fc0cb6489e1b53dc91726584bbb306109c2edba3bdcd811d5cd` by the same method. The one failure of its regression was a mistake in a new test, which was added while the run was under way. After it only that test changed. No screen changed, so the screen check was not repeated.

**About the last run (20.0.14.1.0).** It ran on Linux in a cloud container. The first pass showed one real gap: three Arabic entries were missing from the fabrication catalogue. They were added and the test passes. One Arabic test of plant rates opened a dialog without a language, which a browser never does, and failed on the old code too; the test now passes the language. The other failures came from the test setup (helper scripts that were not beside the staged copy, and the optional addon being visible to a standard customer). Those tests were run again with the setup corrected and passed. A backup and restore, the removal, the access comparison and the server package were not repeated for this version.
