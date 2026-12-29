# The whole picture: fabrication, quality and the demo release

29 December 2026. This is the working plan. It lists what exists, what you asked for, what is missing and what I suggest at each step.
**Built** means finished and tested on synthetic data. Steps 1 to 8 are on the branch of pull request 73 and reach `main` when you merge it. **You** means only you can do it.
All suggestions below were accepted by the owner on 29 December 2026 and are part of the work. Section 5 lists the decisions taken for the questions that depend on people.
Nothing in this plan is on demo.jakh.net yet.

## 1. Where we stand

| Part | Status |
|---|---|
| Fabrication workshop from the Codex handover (28 December) | Built, in `main` since pull request 70 |
| Fabrication as part of the one standard product (step 1) | Built on 29 December. Checks and result in step 6 |
| Late supplier prices, project account at site issue, stock kept for its project | Built, in `main`. The last one is off until a company switches it on |
| Quality at receiving and in production | Built (steps 2 and 3) |
| Make to order, make to stock, engineer to order | Built (step 4) |
| Five workshop features (moulds, curing, labels, operator screen, cutting plans) | Built (step 5) |
| Demo examples | Built. No menu that should have an example is empty |
| Documentation with screenshots | Built. 129 screens in English and Arabic, guides for each role, a 20-minute demo script |
| Release to demo.jakh.net | You run the server steps, see section 7 |

## 2. What the Codex handover contained

All 28 items of its phase list are built except one, the automatic cutting plan. 39 control gaps were found on the way and closed. Main results:

| Area | What works today |
|---|---|
| Engineering | Approved drawing, bill of materials, dates and limits. A second person approves. Changes after start keep the history |
| Buying | One request for what is short. Components are inspected before use |
| Making | Orders held to the approved quantity, sub-assemblies, alternates, capacity, stoppages |
| Quality | Measured values against the engineer's limits, decisions by lot, rework, replacement, supplier recall |
| Losses | Scrap decided by a second person and posted once, offcuts, waste transfers with evidence |
| Site | Release, issue to the project, installation record, acceptance |
| Finance | Project cost, cost check, corrections after late bills, repair and reversal losses |

Its open points were decisions, not code. They are in section 5.

## 3. The work, step by step

### Step 1. One product for the demo and for customers. Built

Fabrication was a separate option. It becomes a normal part of the product. demo.jakh.net gets the latest version with sample data. Every customer gets a separate, private, empty database on the same version.

| My suggestion | Why |
|---|---|
| Give each customer the version that has already run on the demo, never a newer one | A customer should not be the first to run a release |
| Keep fabrication screens visible only to workshop roles | A contractor without a workshop should not see them |
| Agree a release rhythm, for example monthly, with a tested way back | Customers will ask what changes and when |

### Step 2. Quality at receiving. Built

Goods arrive, and a control point says what must be checked. Until the check is done the goods sit in a hold area and nobody can use them.

| Result | What happens |
|---|---|
| Passed | Goods move to their shelf by the put-away rules |
| Partly passed | The good quantity goes in, the rest goes to quarantine |
| Failed | Quarantine. A second person decides: return for credit, return for replacement, accept with the engineer's approval, or scrap |

The money follows the goods. A return lowers the received quantity on the purchase order, so the supplier can bill only what was kept. If the bill is already posted, Finance gets a draft credit note tied to that bill. The case stays open until the credit is posted or the replacement has arrived.

| My suggestion | Why |
|---|---|
| Let the person who received the goods not be the one who passes them | Two-person control, as elsewhere in the system |
| Allow different rules for each product, category or supplier | Bolts and structural steel do not need the same check |
| Record short deliveries and wrong items as well as damage | They are the more common dispute with suppliers |
| Report rejections by supplier | It supports the next price negotiation and vendor approval |
| Put a time limit on quarantine and remind the owner | Rejected stock is money that stands still |

### Step 3. Quality in production. Built

Control points sit on operations and on finished units. An operation cannot be finished while its check is open or failed. A failed unit goes to quarantine first.

| Route | What happens | Money |
|---|---|---|
| Rework | Repair order, then a new inspection | Built. Finance decides who pays |
| Accept as it is | Written approval by the responsible engineer | No change |
| Dismantle | Reusable parts come back, are checked again and go to their shelves | Parts keep their value. The rest is a loss |
| Recycle | Scrap metal, crushed concrete or timber goes to the recycling area | No value until sold |
| Dispose | Leaves stock, then a waste transfer with evidence | Loss to the project or the company |

You asked for failed goods to go to scrap. I advise the quarantine step in between: it saves good parts and shows why units fail.

| My suggestion | Why |
|---|---|
| Tie repeated failures to a corrective action | Otherwise the same fault returns every month |
| Keep a register of measuring tools with calibration dates | A measurement with an expired gauge proves nothing in an audit |
| Show first-time pass rate and cost of poor quality by month | These two numbers tell you if quality improves |

### Step 4. Three ways to make. Built

| Way | Use it for | Start | Ends in |
|---|---|---|---|
| Make to order | A standard product for one customer or project | The order or the site request | Units kept for that order |
| Make to stock | Standard items used often, such as kerbs, blocks or brackets | Stock falls below its minimum | Stock, by the put-away rules |
| Engineer to order (my addition) | One-off project items | Approved drawing | Built today |

| My suggestion | Why |
|---|---|
| A second person approves a standard design once; every order then uses it | Quick orders without losing control |
| Set minimum and maximum levels from real use, and review them each quarter | Wrong levels tie up cash |
| Start with a few make-to-stock items | It is easier to correct five items than fifty |

### Step 5. Five workshop features. Built

| Feature | What it does | My suggestion |
|---|---|---|
| Mould and tooling register | Number, location, condition, uses, next inspection. A mould that is overdue or blocked cannot be used | Count uses against the maker's life, so replacement is budgeted in time |
| Curing and strength tests | Casting time, test dates and reminders. No lifting before the result is recorded | Your engineer sets the test ages and the strengths. The system will not suggest them |
| Printed QR labels | Label for a lot, a unit and a mould. A scan opens the record after sign-in | Keep prices and customer names off the label |
| Operator screen | Large buttons on a tablet: my work, start, pause, finish, report a problem | Test it with two operators for a day before everyone uses it |
| Cutting plans | Best use of bars and sheets, offcuts first, kerf included | A person approves the plan. The saw follows the plan, not the other way round |

### Step 6. Checks that were still open for this version

| Check | Status |
|---|---|
| Latest `main`: whole-system tests, website, CRM and gateway | Passed |
| Removing the module from a copy | Passed on the version before steps 2 to 5, not repeated: fabrication is now part of the product. No tables, fields or records of it stay behind |
| All product tests on a clean installation | Passed: 1,846 tests in English and the same tests again in Arabic, no failure |
| Backup and restore | Passed. The full sample company was restored as a separate system. All 1,252 tables and 325 stored files were identical |
| Access rights by role | Passed. Compared with the previous version nobody lost access. Management, technical, quality and workshop roles can also read a few workshop records. Portal users and employees without a role reach none of the new records. Only finance, managers and the platform owner see the cost of poor quality |
| Upgrade from the previous version | Passed on a test system, with the same access rights as a new installation |
| New customer system | Passed. No sample records and no demo accounts. One receiving check is ready to use |
| Server package | Built from this version by the checks on GitHub, including a new customer, their first sign-in and a restored backup |
| Upgrade rehearsal on a copy of the real system | You run it on the server with my commands. I cannot reach it from here |

### Step 7. Demo data. Built

One connected story from tender to handover, using invented names only: a receipt that passes, one that fails and is returned with its credit note, a repaired unit, a dismantled one, a recycled one, a make-to-order and a make-to-stock order, moulds, curing tests, labels and a cutting plan.

| My suggestion | Why |
|---|---|
| Leave some work open for each role | The person who gives the demo needs something to click on |
| Move dates forward each night with the reset | A demo with old dates looks abandoned |
| Add a check that fails when a new field has no example | Then the demo never falls behind the product |
| Write a 20-minute walkthrough script | A smooth demo depends on the order of the screens |

### Step 8. Documentation. Built

Every app and menu is compared with its article in English and Arabic. Steps are corrected and real screenshots added.

| My suggestion | Why |
|---|---|
| Make screenshots with a script, not by hand | They can be renewed at every release |
| One short guide for each role, plus the full handbook | A storekeeper reads two pages, not two hundred |

## 4. Missing points outside your list

| Point | My advice |
|---|---|
| Setting up a new customer | Write a fixed checklist: company, chart of accounts, taxes, stores, users, opening balances, control points |
| Upgrading existing customers | Always the same order: backup, rehearsal on a copy, short stop, checks, way back |
| Restoring a customer's data | Test a restore on a regular date for each customer, not only once |
| Training | Two hours for each role with their own guide before going live |
| Tax invoices, payroll and wage files | Need your specialists' approval before any customer relies on them |

## 5. Decisions taken for now

On 29 December 2026 the owner handed these decisions over. There is no separate team yet, and no real customer is expected before March 2027.
These are working assumptions for the demo and for new databases. All numbers are invented examples. They can be changed in the settings.

| Question | Assumed | Before a real customer relies on it |
|---|---|---|
| Test ages, strengths and tolerances | Demo examples only, marked as examples. Concrete tests at 7 and 28 days. A customer database starts without limits | The customer's responsible engineer enters and approves the limits |
| Labour, machine and overhead rates | Round example rates in the demo. A customer database starts without rates | The customer's finance team enters its own rates |
| Stock kept for its project | On in the demo, so it can be shown. Off in a customer database until switched on | The customer chooses during set-up |
| Waste carriers and permits | An example carrier in the demo. The permit number is required on every transfer | The customer checks the rule of its own municipality |
| Tax, e-invoicing and payroll points | No new claim is made | A qualified adviser checks them |
| Release rhythm | One release a month: demo first, then a rehearsal on a copy, then customers. Urgent corrections sooner | Nothing |
| Minimum and maximum stock | Examples in the demo for a few items | The customer enters its own |
| Trial of the operator screen | I test it myself at tablet and phone size | One day with two real operators at the first customer |
| Role training | A short guide per role, and one week before a customer goes live | Dates agreed with that customer |

One thing stays with the owner: running the server steps. The project rules keep the live server out of my reach. I prepare a short list of commands and rehearse them first.

## 6. Order of work

1. One product, then quality at receiving and in production.
2. The three ways to make and the five features.
3. All tests in both languages, upgrade, backup and restore, access rights.
4. Demo data, screenshots, documentation.
5. You run the rehearsal and the release on the server.

## 7. Your steps on the server

The live demo does not change before step 6. Details and the first-time setup are in `deploy/release/README-demo-release.md`. A release tool looks after the way back at each step.

1. Pull request 73 is merged (`2e7a043`). See the first rehearsal below before you go on.
2. On the server: `sudo systemctl start jakh-backup-verify.service`, then `systemctl show jakh-backup-verify.service -p Result`. It must say `success`.
3. In Cloud Shell, in a clean checkout of that commit: `python3 deploy/release/customer_image.py build`. It prints the image ID.
4. `bash deploy/release/run_demo_release.sh ship <image ID>`, then `check 1`. Go on only when it says `READY`.
5. `bash deploy/release/run_demo_release.sh rehearse 1`. This is the upgrade rehearsal on a copy of the real demo. It adds the new examples and prints a run name. Send me the output if it stops.
6. `bash deploy/release/run_demo_release.sh start <run>`, outside 00:00 to 03:00 Dubai time. The demo shows a maintenance page for up to 55 minutes. At `PRIVATE READY`, run `preview <run>`, look at the screens, then `accept <run>` or `reject <run>`. Without an answer within 20 minutes everything goes back.

### First rehearsal on the server, 29 December 2026

Steps 1 to 4 passed. The rehearsal of `2e7a043` stopped on the copy and the live demo was not changed. Do not start a release of that commit. Three faults were found there and corrected:

- **Posted supplier bills.** The upgrade moves the project name from the bill of stocked material to its issue. Bills of material that was requested for a project are protected, and the upgrade was refused. It now has the permission for this one correction. Amounts, accounts, dates and project cost stay the same.
- **Sample records.** The release tool added two sets in one process, and the second refuses to start while the first has a connection open. Each now has its own process.
- **An access right.** A sample job applicant made the sample director an interviewer, and Odoo then gave that account an extra access group. The sample HR manager, who has the right already, is the interviewer now.

The code review found a fourth, between midnight and 4 AM in Dubai: an approved building allocation counted as "current" by the day of the person who clicks. A colleague whose account has no time zone was still on the day before, and the site acceptance was refused. An approved allocation is never dated in the future, so it is now in force for everybody. The same change makes the approval of a second allocation see the first one at every hour.

The review then opened the pages of every sample role on an upgraded demo copy: 5,806 records, 2,126 lists and 1,185 empty new forms. Some pages refused to open for some roles, all for one reason: the page also counts documents that the role may not open, and the count refused the whole page.

| Who | What did not open |
|---|---|
| Tendering manager | Quotations and orders |
| Payables and receivables clerks | Payments |
| Timekeeper | Own leave and training |
| Director, stores, quality, planner, finance, project manager | Production orders, new with this release |
| Several roles, through a link on another page | Lots, transfers, work centres, vehicles, working schedules, sales teams, contracts, change events |

Now a counter shows only what the reader may open, and the page opens. The one added right is to read the name that ties production orders together. A new scrap or reversal page opened from the list no longer stops. A loan of stock agreed in the workshop now keeps its order when it is approved in the same second as the delivery.

After the correction one message is left, and it is correct: four sample people have no employee record, so they cannot enter an expense.

Checked afterwards on a sample company built with the code of the live release (`abbebd3`): 172 modules became 183 with the clean package and the release tool's own module list, steps and comparisons. Invoices, journal lines, project cost entries, accounts and 247 files were unchanged by the upgrade, and the upgraded copy was saved and loaded again with the same content. A new test repeats the refusal on the earlier code and passes now.

Merge the correction first. Then repeat steps 3 to 6 with the new commit.

What these tests do not show: the size and speed of the real demo, its own data, and a tablet or label printer in a real workshop.
