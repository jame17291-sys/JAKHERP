# Workshop

[All chapters](README.md)

- [Send a batch to the workshop](#release-batch)
- [Plan the week of the workshop](#plan-week)
- [Order the material the workshop will miss](#order-missing-material)
- [Work from the workshop screen](#workshop-work)
- [Inspect finished units and release them](#inspect-batch)
- [Decide about a failed unit](#failed-unit)
- [Follow the curing of cast units](#cure-unit)
- [Plan cutting with little waste](#cutting-plan)
- [Look after moulds and tools](#tool-service)
- [Send units to a subcontractor and take them back](#send-out-work)
- [Stop material that a supplier recalled](#supplier-recall)
- [Hand waste to a carrier](#waste-transfer)
- [Record installed units and accept them](#install-unit)

<a id="release-batch"></a>
## Send a batch to the workshop

When: When the drawing is approved and the site needs the units.  
For: Production Manager, Technical Engineer, Construction Director  
Menu: **Manufacturing > Requests and releases > Fabrication releases**

1. Make a new release and choose the **Fabrication request**. Project and quantity come with it.
2. Choose the **Trade** and enter the **Section, mix, finish or system**.
3. Choose the **Bill of materials** with the materials and the work steps.
4. Choose the **Construction drawing**. Only an approved drawing can be chosen.
5. Enter the **Panel mark**, the **Width (mm)** and the **Height (mm)**.
6. Open **Acceptance criteria** and enter what will be measured and its limits.
7. Press **Submit engineering**.

<img src="../../../addons/jakh_core/static/documentation/guides/release-batch-1-en.webp" alt="Send a batch to the workshop" width="900">

8. Another manager checks the batch and presses **Approve and manufacture**. The order goes to the workshop.

<img src="../../../addons/jakh_core/static/documentation/guides/release-batch-2-en.webp" alt="Send a batch to the workshop" width="900">

**What happens next.** The workshop sees the order on its screen. Missing materials are listed for purchasing.

### If something is different

- **The drawing is not in the list.** It is not approved, or it was replaced by a newer one. Ask the technical office.
- **Something changed after approval.** Press Request change on the batch. Do not start a second batch.

<a id="plan-week"></a>
## Plan the week of the workshop

When: Every week, and again when a machine stops or an order changes.  
For: Production Manager, Construction Director  
Menu: **Manufacturing > Planning > Planning board**

1. Start with the orders without a time. The date each one is needed is on its card.
2. Press **Give them all the first free time** to plan them all, or press one card to plan only that order.
3. Each row is a work centre and each column a day. The bar shows how many of its hours are used.

<img src="../../../addons/jakh_core/static/documentation/guides/plan-week-1-en.webp" alt="Plan the week of the workshop" width="900">

4. Drag an operation to another day, or press it and choose the day here.
5. Choose another work centre if this one is full or stopped.
6. Press **Move**. The later operations of the order move along when they have to.

<img src="../../../addons/jakh_core/static/documentation/guides/plan-week-2-en.webp" alt="Plan the week of the workshop" width="900">

**What happens next.** The workshop screen shows the work in the new order. Orders that end after the day they are needed are marked as late.

### If something is different

- **A work centre broke down.** Enter the stoppage on the work centre. The board then says which operations lost their time and offers a new time for them.
- **The operation cannot be moved.** Work that has started stays where it is until the workshop finishes it.

<a id="order-missing-material"></a>
## Order the material the workshop will miss

When: After you plan the week, and whenever a delivery is late.  
For: Production Manager, Procurement Officer, Storekeeper  
Menu: **Manufacturing > Planning > Material plan**

1. Open a product that is missing. Red is missing and orange comes too late.
2. **Still to order** is the quantity nobody has ordered yet. **Order by** is the last day to order it.

<img src="../../../addons/jakh_core/static/documentation/guides/order-missing-material-1-en.webp" alt="Order the material the workshop will miss" width="900">

3. Check how it was worked out: every need and every delivery by date, and what is left after each.
4. Press **Ask a supplier for a price**. A request for quotation opens with the supplier, the quantity and the day filled in.

<img src="../../../addons/jakh_core/static/documentation/guides/order-missing-material-2-en.webp" alt="Order the material the workshop will miss" width="900">

**What happens next.** The product leaves the list of missing material once the order is confirmed.

### If something is different

- **The material is for one project.** The button opens the document of that project. Ask for the material there, so the budget of the project is checked first.
- **The workshop makes it itself.** The production manager sees a button that starts a manufacturing order for the missing quantity.

<a id="workshop-work"></a>
## Work from the workshop screen

When: At the machine, with a phone, a tablet or a computer.  
For: Production Operator, Production Manager  
Menu: **Manufacturing > Workshop > Workshop screen**

1. Choose your work centre, or scan its label.
2. Press the job at the top.

<img src="../../../addons/jakh_core/static/documentation/guides/workshop-work-1-en.webp" alt="Work from the workshop screen" width="900">

3. Choose the mould or tool, or scan its label.
4. Press **Start** when you begin.
5. Press **Finish** when the units are ready and the check is answered.

<img src="../../../addons/jakh_core/static/documentation/guides/workshop-work-2-en.webp" alt="Work from the workshop screen" width="900">

**What happens next.** Your time and the finished quantity are recorded. The next job moves up.

### If something is different

- **The machine stopped.** Press Report a stop, choose the reason and write what happened.
- **Finish cannot be pressed.** The check still needs an answer, or the inspector must do it.

<a id="inspect-batch"></a>
## Inspect finished units and release them

When: When the workshop has finished units.  
For: Quality & HSE Officer  
Menu: **Manufacturing > Quality > Workshop checks**

1. Open the check and answer each question. Enter the measured values.
2. Enter in **Rejected** how many units failed.
3. Press **Complete the check**.

<img src="../../../addons/jakh_core/static/documentation/guides/inspect-batch-1-en.webp" alt="Inspect finished units and release them" width="900">

4. Open the batch. Press **Inspect output lot** and decide each finished lot.
5. When all lots are decided, press **Release inspected batch**.

<img src="../../../addons/jakh_core/static/documentation/guides/inspect-batch-2-en.webp" alt="Inspect finished units and release them" width="900">

**What happens next.** Good units can go to site. Failed units stay on hold.

### If something is different

- **A unit failed.** See “Decide about a failed unit”.

<a id="failed-unit"></a>
## Decide about a failed unit

When: When a unit did not pass its check.  
For: Quality & HSE Officer, Production Manager, Technical Engineer  
Menu: **Manufacturing > Quality > Units accepted as they are**

1. If the unit can be used as it is, make a new record. Choose the **Fabrication release** and the **Output lot**.
2. Write **What is different from the drawing**.
3. Write **Why it can be used**, and add photos.
4. Save it. The engineer decides.

<img src="../../../addons/jakh_core/static/documentation/guides/failed-unit-1-en.webp" alt="Decide about a failed unit" width="900">

**What happens next.** The unit goes to site only after the engineer agrees.

### If something is different

- **The unit can be repaired.** On the batch, press Rework units. Write the repair and the materials. It is checked again.
- **The unit cannot be used.** On the batch, press Record scrap. Say what can be taken out and used again.
- **The project still needs it.** On the batch, press Replace units. A second person approves.

<a id="cure-unit"></a>
## Follow the curing of cast units

When: Every morning after casting.  
For: Production Manager, Quality & HSE Officer  
Menu: **Manufacturing > Curing and tools > Curing**

1. Find today's test. Enter the result in **Strength (MPa)** and the **Laboratory report**.
2. Press **Record**.

<img src="../../../addons/jakh_core/static/documentation/guides/cure-unit-1-en.webp" alt="Follow the curing of cast units" width="900">

3. Open the unit. It may leave the mould after the time in **May leave the mould from**.
4. When the time and the strength are reached, press **Taken out of the mould**.
5. Enter readings in **Temperatures** if your schedule asks for them.

<img src="../../../addons/jakh_core/static/documentation/guides/cure-unit-2-en.webp" alt="Follow the curing of cast units" width="900">

**What happens next.** The mould is free for the next unit. When curing is complete, the unit can be inspected.

### If something is different

- **The strength is too low.** Leave the unit in curing and test again. Tell the engineer.

<a id="cutting-plan"></a>
## Plan cutting with little waste

When: Before bars or sheets are cut.  
For: Production Manager, Production Operator  
Menu: **Manufacturing > Designs and materials > Cutting plans**

1. Make a new plan and give it a name.
2. Choose the **Material** and say if it is bars or sheets in **Bars and profiles**.
3. Enter the **Saw blade (mm)** and the **Keep offcuts from (mm)**.
4. Press **Add a line** for each length and its quantity.
5. Save it, then press Calculate the plan and Send to the workshop.

<img src="../../../addons/jakh_core/static/documentation/guides/cutting-plan-1-en.webp" alt="Plan cutting with little waste" width="900">

6. In the workshop, open the plan and cut as shown in **Pieces**.
7. Then press **Cut as planned**.

<img src="../../../addons/jakh_core/static/documentation/guides/cutting-plan-2-en.webp" alt="Plan cutting with little waste" width="900">

**What happens next.** The material leaves stock. Pieces long enough to keep come back to stock with their length.

### If something is different

- **There are kept pieces in stock.** Press Add offcuts from stock before you calculate.

<a id="tool-service"></a>
## Look after moulds and tools

When: When a tool is new, damaged or due for service.  
For: Production Manager  
Menu: **Manufacturing > Curing and tools > Moulds and tools**

1. Make a new tool. Enter its name and the **Number**.
2. Choose the **Type** and where it is used in **Work centre**.
3. Enter the **Expected life (uses)**.
4. Enter **Service after (uses)** or **Service after (days)**. The ERP warns when it is due.
5. Save it. Then print its label and fix it on the tool.

<img src="../../../addons/jakh_core/static/documentation/guides/tool-service-1-en.webp" alt="Look after moulds and tools" width="900">

**What happens next.** Each use is counted when the workshop finishes a job with the tool.

### If something is different

- **The tool is due for service.** Open it, press Start its service, write the work done, then press Service is done.
- **The tool is worn or broken.** Open it and press Take out of use.

<a id="send-out-work"></a>
## Send units to a subcontractor and take them back

When: For galvanising, painting or other work outside.  
For: Storekeeper, Production Manager  
Menu: **Manufacturing > Requests and releases > Work at subcontractors**

1. Open the batch and press **Send to a subcontractor**.

<img src="../../../addons/jakh_core/static/documentation/guides/send-out-work-1-en.webp" alt="Send units to a subcontractor and take them back" width="900">

2. Choose the **Subcontractor** and enter the **Work to do**.
3. Enter the **Quantity** and the **Due back** date.
4. Enter the number in **Delivery note out**.
5. Press **Send out**.

<img src="../../../addons/jakh_core/static/documentation/guides/send-out-work-2-en.webp" alt="Send units to a subcontractor and take them back" width="900">

**What happens next.** The units stay in your stock, at the subcontractor. The list shows what is late.

### If something is different

- **The units come back.** Open the record and press Receive back. Quality checks them.
- **Something is lost or damaged.** Press Record loss or damage on the same record.

<a id="supplier-recall"></a>
## Stop material that a supplier recalled

When: When a supplier says that a lot is bad.  
For: Quality & HSE Officer  
Menu: **Manufacturing > Quality > Supplier recalls**

1. Make a new recall and choose the **Supplier**.
2. Enter the number of **Supplier's notice** and **What is wrong**.
3. Choose the **Recalled lots**.
4. Press **Place on hold**.

<img src="../../../addons/jakh_core/static/documentation/guides/supplier-recall-1-en.webp" alt="Stop material that a supplier recalled" width="900">

**What happens next.** Everything made from these lots is found and stopped, in every project.

### If something is different

- **You have the test result.** Press Decide lots and choose Safe to use or Take out of use for each lot.

<a id="waste-transfer"></a>
## Hand waste to a carrier

When: When a waste company collects scrap.  
For: Storekeeper  
Menu: **Manufacturing > Scrap and waste > Waste transfers**

1. Make a new transfer. Choose the **Waste type** and **Where it goes**.
2. Enter the **Net weight (kg)** from the weighbridge.
3. Choose who took it in **Collected by** and enter the **Transfer note number**.
4. Enter the **Carrier permit reference** and **Permit valid until**.
5. Save it.

<img src="../../../addons/jakh_core/static/documentation/guides/waste-transfer-1-en.webp" alt="Hand waste to a carrier" width="900">

**What happens next.** The weight counts in the waste report of the project.

<a id="install-unit"></a>
## Record installed units and accept them

When: When units from the workshop are fixed on site.  
For: Project Manager  
Menu: **Manufacturing > Requests and releases > Fabrication releases**

1. Open the batch and press **Record installation** for each location.
2. After the site inspection, enter its number in **Site inspection reference**.
3. Press **Accept at site**. It must be another person than the installer.

<img src="../../../addons/jakh_core/static/documentation/guides/install-unit-1-en.webp" alt="Record installed units and accept them" width="900">

**What happens next.** The units count as installed work in the certificate of the client.
