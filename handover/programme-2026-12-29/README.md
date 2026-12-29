# The whole picture: fabrication, quality and the demo release

29 December 2026. This is the working plan. It lists what exists, what you asked for, what is missing and what I suggest at each step.
**Built** means in `main` and tested on synthetic data. **Building** means I have started. **Next** means agreed and not started. **You** means only you or your team can do it.
Nothing in this plan is on demo.jakh.net yet.

## 1. Where we stand

| Part | Status |
|---|---|
| Fabrication workshop from the Codex handover (28 December) | Built, in `main` since pull request 70 |
| Late supplier prices, project account at site issue, stock kept for its project | Built, in `main`. The last one is off until your storekeepers agree |
| Quality at receiving and in production | Partly there. Largest gap, first in line |
| Make to order, make to stock | Next. Today every batch is project work with approved drawings |
| Five workshop features (moulds, curing, labels, operator screen, cutting plans) | Next |
| Demo examples for all new fields | Next |
| Documentation with screenshots | Next, last on purpose, so it shows the final screens |
| Release to demo.jakh.net | You run the server steps. I prepare and rehearse them |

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

### Step 1. One product for the demo and for customers. Building

Fabrication was a separate option. It becomes a normal part of the product. demo.jakh.net gets the latest version with sample data. Every customer gets a separate, private, empty database on the same version.

| My suggestion | Why |
|---|---|
| Give each customer the version that has already run on the demo, never a newer one | A customer should not be the first to run a release |
| Keep fabrication screens visible only to workshop roles | A contractor without a workshop should not see them |
| Agree a release rhythm, for example monthly, with a tested way back | Customers will ask what changes and when |

### Step 2. Quality at receiving. Next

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

### Step 3. Quality in production. Next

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

### Step 4. Three ways to make. Next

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

### Step 5. Five workshop features. Next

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
| Removing the module from a copy | Passed. No tables, fields or records of it stay behind |
| Backup and restore, access rights by role | Repeated after steps 1 to 5, on the final version |
| Server package | Built again at the end, from the final version |
| Upgrade rehearsal on a copy of the real system | You run it on the server with my commands. I cannot reach it from here |

### Step 7. Demo data. Next

One connected story from tender to handover, using invented names only: a receipt that passes, one that fails and is returned with its credit note, a repaired unit, a dismantled one, a recycled one, a make-to-order and a make-to-stock order, moulds, curing tests, labels and a cutting plan.

| My suggestion | Why |
|---|---|
| Leave some work open for each role | The person who gives the demo needs something to click on |
| Move dates forward each night with the reset | A demo with old dates looks abandoned |
| Add a check that fails when a new field has no example | Then the demo never falls behind the product |
| Write a 20-minute walkthrough script | A smooth demo depends on the order of the screens |

### Step 8. Documentation. Next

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

## 5. What only you or your team can decide

| Question | Who | Holds up |
|---|---|---|
| Test ages, strengths and tolerances | Responsible engineer | Real use of curing and limits. Not the building work |
| Labour, machine and overhead rates | Finance | Real product costs |
| Switch on stock kept for its project | Storekeepers | That setting only |
| Local rule for waste carriers and permits | HSE officer | Real waste transfers |
| Time and person for the server steps | You | The demo release |

## 6. Order of work

1. One product, then quality at receiving and in production.
2. The three ways to make and the five features.
3. All tests in both languages, upgrade, backup and restore, access rights.
4. Demo data, screenshots, documentation.
5. You run the rehearsal and the release on the server.
