# Fabrication and the workshop

[All chapters](README.md)

<a id="manufacturing"></a>
## Manufacturing: the first page and its sections

**What it is for.** See in one place what the workshop makes now, what waits for somebody, and where each screen is.

### Steps

1. Open Manufacturing. The first page shows batches in production, operations ready to start, operations running, late batches and stopped work centres.
2. Press a figure to open the records behind it.
3. Read "Waiting for a decision or a step". Each line is work that stops until somebody acts, such as a batch to approve or a part that is missing.
4. Look at "Work centres now" to see what runs at each work centre, what comes next and how full today is. Press Planning board to change the plan.
5. Use the sections on the left in the order of the work: Requests and releases, Workshop, Planning, Designs and materials, Quality, Curing and tools, Scrap and waste, Costs, Reporting.

### Screens

<img src="../../../addons/jakh_core/static/documentation/manufacturing-start-en.webp" alt="The first page: what runs, what waits for somebody, and every section." width="900">

*The first page: what runs, what waits for somebody, and every section.*<br>Menu: **Manufacturing**. Shown for: Production Manager.

### Check this

- You see only the sections, figures and projects that your role may open. Costs stay with Finance and audit.

### Words used

- Work centre = a place or machine where operations are done, such as the casting bed or the saw.
- Operation = one step of an order at one work centre.

<a id="workshop-methods"></a>
## Three ways to produce

**What it is for.** Each product says how it is made. The choice decides who asks for it, when it is made and where it is kept.

### Steps

1. Open Standard designs, choose the product and its drawing, and choose how it is made.
2. Choose Submit the design. Another person chooses Approve the design. Only an approved design can be produced.
3. Engineer to order: one design for one project. Start from a fabrication release of that project.
4. Make to order: a standard product made when somebody needs it. A confirmed sales order or an approved fabrication request creates the order.
5. Make to stock: a standard product kept on the shelf. Enter the lowest and highest quantity, and an order opens when stock falls below the lowest.
6. To improve a design, choose Change the design. Orders already open keep the design they started with.

### Screens

<img src="../../../addons/jakh_core/static/documentation/designs-en.webp" alt="Standard designs, with how each product is made." width="900">

*Standard designs, with how each product is made.*<br>Menu: **Manufacturing > Designs and materials > Standard designs**. Shown for: Production Manager.

### Check this

- Use engineer to order when the drawing or the size belongs to one project.
- Use make to stock only for products that sell or are used every month. Stock on the shelf is money that waits.

### Words used

- Design: the drawing, the materials and the operations of a product.
- Minimum: the stock level that opens a new order.
- Maximum: the stock level that a new order fills up to.

<a id="fabrication"></a>
## Fabrication, from request to site

**What it is for.** A fabrication release turns an approved bill of quantities item into checked units on site. One batch keeps the drawing, materials, operations, inspections and deliveries together.

### Steps

1. Start from an approved building allocation and open its fabrication request. Choose the trade, the construction drawing, the bill of materials and the sizes, then submit the engineering.
2. A different manager approves. The order is created, and missing components go to a requisition.
3. Quality checks the exact component lots before work starts. The workshop then records time and finished quantities.
4. Quality records the evidence and decides every finished lot. Rejected units stay in stock on hold and need an approved replacement.
5. Release the inspected batch, issue it to its site locations, record each installation, and let an independent person accept it.

### Screens

<img src="../../../addons/jakh_core/static/documentation/requests-en.webp" alt="Requests from sales and sites that wait for production." width="900">

*Requests from sales and sites that wait for production.*<br>Menu: **Manufacturing > Requests and releases > Fabrication requests**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/releases-en.webp" alt="Fabrication releases of every project with their progress." width="900">

*Fabrication releases of every project with their progress.*<br>Menu: **Manufacturing > Requests and releases > Fabrication releases**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/release-wp-a-en.webp" alt="A finished batch, from the drawing to the delivered lots." width="900">

*A finished batch, from the drawing to the delivered lots.*<br>Menu: **Manufacturing > Requests and releases > Fabrication releases**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/release-wp-d-en.webp" alt="A batch that needed a repair before it was accepted." width="900">

*A batch that needed a repair before it was accepted.*<br>Menu: **Manufacturing > Requests and releases > Fabrication releases**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/release-cp-a-en.webp" alt="A batch in work, with the next step for each person." width="900">

*A batch in work, with the next step for each person.*<br>Menu: **Manufacturing > Requests and releases > Fabrication releases**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/release-gf-a-en.webp" alt="A steel batch made from bars and plates." width="900">

*A steel batch made from bars and plates.*<br>Menu: **Manufacturing > Requests and releases > Fabrication releases**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/revisions-en.webp" alt="The revisions of each design and which one may be produced." width="900">

*The revisions of each design and which one may be produced.*<br>Menu: **Manufacturing > Requests and releases > Revision history**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/parts-en.webp" alt="Parts that are made first and then built into the unit." width="900">

*Parts that are made first and then built into the unit.*<br>Menu: **Manufacturing > Workshop > Sub-assemblies**. Shown for: Production Manager.

### Check this

- A person who prepared or approved the engineering cannot inspect the same batch.
- A new drawing or bill of materials after approval goes through a change request. Built units keep the revision they were made to.
- Measured limits come from your engineers. The system stores and compares them, it does not invent them.

### Words used

- Batch: the units of one fabrication release.
- Lot: units that share one number and one decision.
- Released units: passed by quality, less those scrapped later.

<a id="planning-board"></a>
## Planning board

**What it is for.** Give every order a day and a work centre, and move work when something changes.

### Steps

1. Open Manufacturing → Planning → Planning board. Work centres are on the left and days across the top.
2. Orders without a time stand above the board. Drag one to a day, or press it, choose the day and press Plan the order. Every operation gets the first free time from that day.
3. To plan them all at once, press Give them all the first free time. The order that is needed first goes first.
4. To move one operation, drag it to another day or work centre, or press it and choose. Later operations of the same order move along when they have to.
5. When a machine stopped, planned work can lose its time. Press Find a new time for them in the yellow line.
6. To take an order off the plan, press one of its operations and then Take the order off the plan. It goes back to the orders without a time.

### Screens

<img src="../../../addons/jakh_core/static/documentation/planning-board-en.webp" alt="Orders without a time on top, and the week at each work centre below." width="900">

*Orders without a time on top, and the week at each work centre below.*<br>Menu: **Manufacturing > Planning > Planning board**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/planning-board-move-en.webp" alt="The same step without dragging: press an order, choose the day and plan it." width="900">

*The same step without dragging: press an order, choose the day and plan it.*<br>Menu: **Manufacturing > Planning > Planning board**. Shown for: Production Manager.

### Check this

- The bar in each cell shows planned hours against open hours. A red bar is too full.
- Red text "Late: needed" means that the operation ends after the day the order is needed.
- Running operations keep their place. Finished hours stay recorded.

### Words used

- Open hours = the working hours of the work centre, less its stoppages.
- Production managers and directors change the plan. Planners read it.

<a id="material-plan"></a>
## Material plan: what is missing and when to order it

**What it is for.** Compare what every order, site and customer needs with what is in the store and on its way, and order in time.

### Steps

1. Open Manufacturing → Planning → Material plan. It is worked out again each time you open it, and it changes nothing by itself.
2. Read the status. Missing: nobody has asked for it. Comes too late: enough is coming, but after the day it is needed. Asked for: a request waits to be ordered.
3. Look at Order by. It is the day it runs out, less the days the supplier or the workshop needs.
4. Open a line to see how it was worked out: each need and each delivery by date, and what is left after it. Press a line there to open its document.
5. Press the blue button. Make what is missing starts an order for the workshop, Ask a supplier for a price starts a request for quotation, and Ask for it on the project document opens the project document that needs it.
6. When a part comes too late, agree an earlier day with the supplier or move the work on the planning board.

### Screens

<img src="../../../addons/jakh_core/static/documentation/material-plan-en.webp" alt="What is missing, what comes too late, and the last day to order it." width="900">

*What is missing, what comes too late, and the last day to order it.*<br>Menu: **Manufacturing > Planning > Material plan**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/material-need-en.webp" alt="How it was worked out: every need and delivery by date, and the step that solves it." width="900">

*How it was worked out: every need and delivery by date, and the step that solves it.*<br>Menu: **Manufacturing > Planning > Material plan**. Shown for: Production Manager.

### Check this

- Goods that wait for their quality check count as coming in, not as stock.
- Material kept for a project is asked for on that project's document, so its budget is checked.
- Needs that still wait for approval are shown apart, in the column Needed after approval. They are not part of what is missing.

### Words used

- Lowest level to keep = the stock you never want to go below. It is set on the product.

<a id="fabrication-capacity"></a>
## Workshop capacity and stoppages

**What it is for.** Compare planned hours with the hours each work centre has, and record a stopped machine so plans move with it.

### Steps

1. Check the working hours of each work centre. They decide how many hours are free in a week.
2. Plan the operations of a batch, then open workshop capacity to see overloaded weeks.
3. When a week is overloaded, plan some operations again or agree a later date with the project.
4. Record a stoppage when a machine stops, and end it when the machine works again.
5. Open the batches affected by the stoppage and plan their operations again. Hours already worked stay recorded.

### Screens

<img src="../../../addons/jakh_core/static/documentation/stoppages-en.webp" alt="Why and how long each work centre stopped." width="900">

*Why and how long each work centre stopped.*<br>Menu: **Manufacturing > Workshop > Work centre stoppages**. Shown for: Production Manager.

### Check this

- Operations planned during a stoppage are listed on their batch. Plan them again.

### Words used

- Load = planned hours divided by available hours.

<a id="workshop-screen"></a>
## Workshop screen and printed labels

**What it is for.** A simple screen for the person at the machine. It works on a phone or a tablet and shows only the work of one work centre.

### Steps

1. Print the labels of the work centres, orders, lots and tools, and fix them in the workshop.
2. Open the Workshop screen and scan the label of the work centre, or choose it from the list.
3. Open the operation and choose Start. Choose Pause for a break and Start again after it.
4. Answer the check on the screen. Yes and No are large buttons, and a measured value is compared with the limit.
5. Enter the finished quantity and choose Finish.
6. When the machine stops, choose Report a stop, choose the reason and write what happened.

### Screens

<img src="../../../addons/jakh_core/static/documentation/workshop-screen-en.webp" alt="The workshop screen on a tablet." width="900">

*The workshop screen on a tablet.*<br>Menu: **Manufacturing > Workshop > Workshop screen**. Shown for: Production Operator.

<img src="../../../addons/jakh_core/static/documentation/workshop-screen-phone-en.webp" alt="The same screen on a phone." width="280">

*The same screen on a phone.*<br>Menu: **Manufacturing > Workshop > Workshop screen**. Shown for: Production Operator.

### Check this

- Sign in with your own name. The hours and the checks are recorded under it.
- A check for an inspector shows on the screen, but the operator cannot answer it.
- The camera needs a secure address that starts with https.

### Words used

- Work centre: a machine or a work place with its own hours.

<a id="workshop-cutting"></a>
## Cutting plans

**What it is for.** The plan shows how to cut bars and sheets with the least loss, and uses kept offcuts first.

### Steps

1. Open Cutting plans from the batch. The lengths and quantities come from the approved design.
2. Enter the width of the saw cut, the end trim and the shortest piece worth keeping.
3. Choose Add offcuts from stock to use pieces that you kept before.
4. Choose Calculate the plan. Each bar shows its cuts and what is left.
5. Choose Send to the workshop and print the plan. It also shows on the Workshop screen.
6. After cutting, choose Cut as planned. Kept offcuts go to stock with their length.

### Screens

<img src="../../../addons/jakh_core/static/documentation/cutting-plans-en.webp" alt="Cutting plans and how much material each one uses." width="900">

*Cutting plans and how much material each one uses.*<br>Menu: **Manufacturing > Designs and materials > Cutting plans**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/cutting-plan-en.webp" alt="The cuts of each bar and the offcuts that are kept." width="900">

*The cuts of each bar and the offcuts that are kept.*<br>Menu: **Manufacturing > Designs and materials > Cutting plans**. Shown for: Production Manager.

### Check this

- When there is not enough material, the plan names what is missing.
- Calculate again after a change. A plan in the workshop must be taken back first.

### Words used

- Yield: the share of the material that becomes parts.
- Offcut: a piece that is left and long enough to use.

<a id="workshop-tools"></a>
## Moulds, tools and their services

**What it is for.** A register of moulds, jigs and lifting devices that counts their uses and says when a service is due.

### Steps

1. Open Moulds and tools and add the tool with its code, its products, its place and the person responsible.
2. Enter how many uses it can have, and after how many uses or days it needs a service.
3. Print its label and fix it on the tool. The workshop scans it.
4. Choose the mould on the operation. Each use is counted when the operation finishes.
5. When a service is due, choose Start its service, write the work done, add photos and choose Service is done.
6. Choose Take out of use for a worn or broken tool.

### Screens

<img src="../../../addons/jakh_core/static/documentation/tools-en.webp" alt="Moulds and tools with the uses that are left." width="900">

*Moulds and tools with the uses that are left.*<br>Menu: **Manufacturing > Curing and tools > Moulds and tools**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/tool-en.webp" alt="One mould: its products, its uses and its services." width="900">

*One mould: its products, its uses and its services.*<br>Menu: **Manufacturing > Curing and tools > Moulds and tools**. Shown for: Production Manager.

### Check this

- A tool that must stop when a service is due cannot be used until the service is done.
- A mould with a unit still in it is occupied.

### Words used

- Uses left: how many times the tool can still be used before the end of its life.

<a id="workshop-curing"></a>
## Curing and strength tests

**What it is for.** Each cast unit has a schedule: when it may leave the mould, how long it cures, and which strength it needs first.

### Steps

1. Open Curing schedules. Your engineer enters the hours in the mould, the days of curing and the strength for each test.
2. Cast the unit. A curing record opens with its dates, and the tests are planned.
3. Open Strength tests each morning. Enter the result, the laboratory reference and the file.
4. Choose Taken out of the mould when the time and the strength allow it. The mould is then free.
5. Record temperature or moisture when your schedule asks for it.
6. Choose Curing is complete at the end. The unit can then be accepted and delivered.

### Screens

<img src="../../../addons/jakh_core/static/documentation/curing-plans-en.webp" alt="Schedules that the engineer entered. The numbers are examples." width="900">

*Schedules that the engineer entered. The numbers are examples.*<br>Menu: **Manufacturing > Curing and tools > Curing schedules**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/curings-en.webp" alt="Units that are curing today and what comes next." width="900">

*Units that are curing today and what comes next.*<br>Menu: **Manufacturing > Curing and tools > Curing**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/curing-en.webp" alt="One unit from casting to the end of curing." width="900">

*One unit from casting to the end of curing.*<br>Menu: **Manufacturing > Curing and tools > Curing**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/strength-tests-en.webp" alt="Tests that are due, late and finished." width="900">

*Tests that are due, late and finished.*<br>Menu: **Manufacturing > Curing and tools > Strength tests**. Shown for: Production Manager.

### Check this

- A result below the limit stops the unit. Test again, or let the engineer decide.
- The system never proposes a strength. Every limit comes from your engineer.

### Words used

- Specimen: a cube or cylinder cast with the unit and broken in the laboratory.

<a id="workshop-quality"></a>
## When a unit fails in the workshop

**What it is for.** A failed check stops the unit. Somebody then decides what happens to it, and the unit goes to the right place with its cost.

### Steps

1. Set control points for an operation or for finished goods. Say if the operator may answer or if an inspector must.
2. The check opens during the work. The operation cannot finish until the check is in order.
3. Rework: open a rework order, describe the repair, add materials, and check the unit again.
4. Accept as it is: describe the difference and the reason. The engineer approves it, with a condition when one is needed.
5. Recycle or dismantle: scrap the unit and record what came out of it. Good parts go back to the store after a check.
6. Throw away: scrap the unit and send it out with a waste transfer.
7. Ask for a replacement when the project still needs the unit.
8. Start a corrective action when the same fault comes back, and follow the First-time pass rate.

### Screens

<img src="../../../addons/jakh_core/static/documentation/workshop-checks-en.webp" alt="All checks of the workshop, open and finished." width="900">

*All checks of the workshop, open and finished.*<br>Menu: **Manufacturing > Quality > Workshop checks**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/rework-en.webp" alt="A repair, its materials and the new check." width="900">

*A repair, its materials and the new check.*<br>Menu: **Manufacturing > Workshop > Rework orders**. Shown for: Production Manager.

<img src="../../../addons/jakh_core/static/documentation/concession-en.webp" alt="A unit accepted as it is, with the reason of the engineer." width="900">

*A unit accepted as it is, with the reason of the engineer.*<br>Menu: **Manufacturing > Quality > Units accepted as they are**. Shown for: Construction Director.

<img src="../../../addons/jakh_core/static/documentation/first-pass-en.webp" alt="How many units pass at the first check." width="900">

*How many units pass at the first check.*<br>Menu: **Manufacturing > Quality > First-time pass rate**. Shown for: Quality & HSE Officer.

### Check this

- A failed unit cannot be delivered. It waits on hold until a decision.
- The person who asks to accept a unit cannot approve it.

### Words used

- First-time pass rate: the share of checks that passed without a repair.
- Condition: what must be done or respected when a unit is accepted as it is.

<a id="fabrication-lots"></a>
## Lot numbers, sharing, recalls and subcontractors

**What it is for.** These records follow units and components when a lot is split, given to another project, recalled by a supplier or sent out for work. Stock and its value stay complete throughout.

### Steps

1. Split or join lots before they are judged, so one damaged unit does not decide the others. Every new lot is measured and judged on its own.
2. Use stock of another batch when a second project needs the same unit sooner. A second manager approves, and quality inspects the units on arrival.
3. Enter a supplier recall with the supplier's notice and lots. Everything made from them is found and held in every project.
4. Decide each recalled lot with a test record: safe to use, or take out of use. Return recalled supplies to the supplier through the receipt.
5. Send units or components to a subcontractor with a delivery note and a due date, then record each return. Report a loss from the same record.

### Screens

<img src="../../../addons/jakh_core/static/documentation/relabel-en.webp" alt="A lot that received a new number, with the reason." width="900">

*A lot that received a new number, with the reason.*<br>Menu: **Manufacturing > Designs and materials > New lot numbers**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/custody-en.webp" alt="Units at a subcontractor for galvanising or painting." width="900">

*Units at a subcontractor for galvanising or painting.*<br>Menu: **Manufacturing > Requests and releases > Work at subcontractors**. Shown for: Storekeeper.

<img src="../../../addons/jakh_core/static/documentation/recall-en.webp" alt="A supplier recall and every unit that contains the material." width="900">

*A supplier recall and every unit that contains the material.*<br>Menu: **Manufacturing > Quality > Supplier recalls**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/transfer-en.webp" alt="A unit that moved from one project to another." width="900">

*A unit that moved from one project to another.*<br>Menu: **Manufacturing > Requests and releases > Shared stock**. Shown for: Production Manager.

### Check this

- Whoever placed a supplier recall cannot declare a lot safe or close it.
- A batch cannot be released or accepted while its goods are at a subcontractor.
- The project that installs a shared unit pays for it at site issue.

### Words used

- Sent quantity = returned + scrapped + still there.
- On hold: the lot cannot be used, moved or delivered.

<a id="fabrication-losses"></a>
## Rework, reversal, scrap and waste

**What it is for.** Mistakes are repaired, reversed or scrapped through a second person. History stays, and every cost that made nothing is charged once.

### Steps

1. Send a lot to rework, describe the repair method and extra materials, and inspect the unit again after the repair.
2. Ask for a replacement of a rejected or lost unit. A second person approves it, and the new unit gets its own order, inspection and lot.
3. Reverse production when a completed order was entered wrongly or dismantled. Components return at the cost they were used at.
4. Record scrap for a rejected unit, a damaged component or a short offcut. Finance decides when the stock has a value.
5. Hand waste to a licensed carrier with a transfer note, and close the record when the final receipt arrives.

### Screens

<img src="../../../addons/jakh_core/static/documentation/reversal-en.webp" alt="A production order that was reversed, with the stock and the cost." width="900">

*A production order that was reversed, with the stock and the cost.*<br>Menu: **Manufacturing > Workshop > Reversed production**. Shown for: Chief Financial Officer (CFO).

<img src="../../../addons/jakh_core/static/documentation/losses-en.webp" alt="Losses that wait for Finance to say who pays." width="900">

*Losses that wait for Finance to say who pays.*<br>Menu: **Manufacturing > Costs > Repair and reversal losses**. Shown for: Chief Financial Officer (CFO).

<img src="../../../addons/jakh_core/static/documentation/scrap-en.webp" alt="A scrap record with its cause, photos and approval." width="900">

*A scrap record with its cause, photos and approval.*<br>Menu: **Manufacturing > Scrap and waste > Scrap records**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/waste-en.webp" alt="Waste that left the workshop." width="900">

*Waste that left the workshop.*<br>Menu: **Manufacturing > Scrap and waste > Waste transfers**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/waste-transfer-en.webp" alt="One transfer: the carrier, the permit and the weight ticket." width="900">

*One transfer: the carrier, the permit and the weight ticket.*<br>Menu: **Manufacturing > Scrap and waste > Waste transfers**. Shown for: Quality & HSE Officer.

### Check this

- A rejection never changes and the approved quantity never grows. A lost unit needs an approved replacement.
- The person who asks cannot decide.

### Words used

- Repair and reversal losses stay outside unit cost, so a repaired unit keeps its value.

<a id="fabrication-cost"></a>
## Fabrication cost check

**What it is for.** One screen compares stock, journals, project control and the project account for every batch. It shows what agrees and what Finance still has to post.

### Steps

1. Open the cost check and filter the rows that need a correction or a decision.
2. When a supplier bill arrives late, one Finance user prepares the correction and another posts it.
3. Decide who bears each repair or reversal loss: the project or the company.
4. Units that were rejected keep their cost while they are in stock. Write them off with a scrap record or recover the cost.
5. Review the rows marked Check the setup with your accountant. The system never posts a difference in labour or unfinished work.

### Screens

<img src="../../../addons/jakh_core/static/documentation/cost-check-en.webp" alt="Planned and actual cost of each batch." width="900">

*Planned and actual cost of each batch.*<br>Menu: **Manufacturing > Costs > Fabrication cost check**. Shown for: Chief Financial Officer (CFO).

<img src="../../../addons/jakh_core/static/documentation/cost-correction-en.webp" alt="A cost correction that Finance prepared." width="900">

*A cost correction that Finance prepared.*<br>Menu: **Manufacturing > Costs > Cost corrections**. Shown for: Chief Financial Officer (CFO).

### Check this

- The project is charged when units are issued to site, not when they are made.
- Corrections are calculated by the system. Closed projects and locked periods are not changed.

### Words used

- Unit cost = materials used + workshop hours at their rate + overhead.
