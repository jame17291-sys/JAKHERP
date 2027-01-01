# Purchasing, stores and receiving quality

[All chapters](README.md)

<a id="procurement"></a>
## Requisitions, purchasing and agreements

**What it is for.** A site requisition records demand and budget attribution. Procurement prices it, authorized reviewers approve it, and release creates the purchasing document. Purchase agreements and supplier prices support sourcing; they do not replace the construction approval trail.

### Steps

1. Choose the open project and released WBS, required date, scope references and proposed supplier. Add product, unit and quantity for every requested item.
2. Record the procurement price and cost basis using the financial fields available to the buyer. Distinguish purchase, hire and subcontract acquisitions.
3. Submit the request; its approval checks company, scope, budget and the configured separation of duties.
4. Release the approved request to the linked order. Inspect vendor, delivery operation, quantities, currency, taxes and dates before order confirmation.
5. Receive goods through stores, accept subcontract services through service entries, or manage hire through the hire-in workflow. Goods that will not come are closed on the order with Close the rest and a reason: the budget is free again, and the order and its approval stay on record.
6. Create and review the vendor bill separately. Compare ordered, received/accepted and billed quantities before posting or payment.

### Screens

<img src="../../../addons/jakh_core/static/documentation/requisitions-en.webp" alt="Requests to buy, checked against the budget." width="900">

*Requests to buy, checked against the budget.*<br>Menu: **Procurement > Project requisitions**. Shown for: Procurement Officer.

<img src="../../../addons/jakh_core/static/documentation/requisition-en.webp" alt="One request with its quantities and its order." width="900">

*One request with its quantities and its order.*<br>Menu: **Procurement > Project requisitions**. Shown for: Procurement Officer.

<img src="../../../addons/jakh_core/static/documentation/purchase-orders-en.webp" alt="Purchase orders of all projects." width="900">

*Purchase orders of all projects.*<br>Menu: **Procurement > Purchasing > Orders > Purchase orders**. Shown for: Procurement Officer.

### Check this

- An approved requisition is not a completed receipt or posted expense. Each later document has its own review and accounting effect.
- Do not change a governed subcontract order directly after release; use its approved amendment path.
- Blanket agreements set reusable supplier terms. A supplier pricelist provides product, minimum quantity, price and lead time; review the selected price on each actual order.

### Words used

- Required date is the site need, not proof of supplier delivery.
- Release links the approved request to the purchasing order.
- Received quantity and billed quantity can differ and require matching.
- Vendor reference identifies the supplier’s document; keep the internal order number unchanged.

<a id="stores"></a>
## Stores, receipts, issues and material returns

**What it is for.** Physical stock movements, site acknowledgements and job-cost movements must remain linked. A site photo documents delivery; stores validation completes the stock movement. Consumable material is issued to work, while returnable tools and equipment follow the custody/loan workflow.

### Steps

1. Open the expected incoming transfer, verify the actual products, quantities, units, lot/serial numbers and destination store, then attach delivery evidence where required.
2. Record discrepancies and validate only what arrived. Process the backorder decision for the remaining quantity instead of marking an incomplete delivery as complete. When the supplier will not deliver the rest, answer No Backorder; purchasing then closes the rest of the order.
3. Raise a multi-product request for the correct project, WBS and BOQ/location, choosing source stock and the permitted consumption location.
4. Review and approve the demand, resolve a shortage through procurement where needed, then prepare and validate its linked stock issue.
5. For unused material, create a return against the original completed issue. State quantity, reason and evidence; use the review and return actions to reverse stock and job cost correctly.
6. Use material-use analysis to compare budgeted and issued quantities, returned quantities and the configured wastage allowance.

### Screens

<img src="../../../addons/jakh_core/static/documentation/site-receipts-en.webp" alt="Deliveries received on site." width="900">

*Deliveries received on site.*<br>Menu: **Stores & inventory > Site receipts**. Shown for: Storekeeper.

<img src="../../../addons/jakh_core/static/documentation/material-requests-en.webp" alt="Material asked for and issued to the work." width="900">

*Material asked for and issued to the work.*<br>Menu: **Stores & inventory > Site materials & issues**. Shown for: Storekeeper.

### Check this

- Issuing from the wrong location or project can misstate both stock and cost. Check project attribution before validation, not after posting.
- An assessed-value return needs the permitted salvage policy and independent finance approval; it is not an arbitrary stock adjustment.
- Lot and package masters do not create stock quantities. A batch groups transfers for handling; each transfer still has its own validation and traceability.
- Material charges its project when it is issued to site, never when the supplier bills it. The project's account and project control then show the same cost.
- Where the company keeps stock for the project it was bought for, another project uses it only after the holding project's manager or a Director releases it. The project that uses the material pays for it.

### Words used

- On hand is physical stock; available stock also considers reservations.
- Lot/serial identifies the tracked goods; package groups goods physically.
- Issue cost follows native stock valuation.
- A material return must not exceed the remaining returnable quantity of its source issue.

<a id="receiving-quality"></a>
## Quality check when goods arrive

**What it is for.** Goods wait in the receiving area until somebody checks them. What passes goes to the store. What fails goes to quarantine, and a decision closes both the stock and the money.

### Steps

1. In Quality control points, say what to check, for which products or suppliers, who checks, and how many hours they have.
2. Receive the delivery as usual. A check opens by itself for each product that has a control point.
3. Open Goods waiting for a check, answer the questions, enter the rejected quantity, and choose Complete the check.
4. For rejected goods, choose Move to quarantine and open the rejection. It has a last day for the decision.
5. Choose one decision: return for a credit, return for a replacement, correct it here, accept as it is, recycle, dismantle, or throw away.
6. Choose Ask for approval. Another person approves. To accept goods as they are, an engineer must approve.
7. When the supplier collects the goods, choose Goods have left. Stock goes down and the supplier is asked for the credit or the replacement.
8. Accounts chooses Prepare the credit note and posts it. If nothing was billed yet, the bill is limited to the accepted quantity.

### Screens

<img src="../../../addons/jakh_core/static/documentation/receiving-point-en.webp" alt="A control point: what to check, for which products, who checks and how fast." width="900">

*A control point: what to check, for which products, who checks and how fast.*<br>Menu: **Site, quality & HSE > Quality control > Quality control points**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/receiving-checks-en.webp" alt="Every delivery waiting for a check, with its last hour." width="900">

*Every delivery waiting for a check, with its last hour.*<br>Menu: **Site, quality & HSE > Quality control > Quality checks**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/receiving-check-en.webp" alt="One check: the answers, the measurements and the rejected quantity." width="900">

*One check: the answers, the measurements and the rejected quantity.*<br>Menu: **Site, quality & HSE > Quality control > Quality checks**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/stock-for-check-en.webp" alt="The storekeeper sees the same list and knows what may not be used yet." width="900">

*The storekeeper sees the same list and knows what may not be used yet.*<br>Menu: **Stores & inventory > Goods waiting for a check**. Shown for: Storekeeper.

<img src="../../../addons/jakh_core/static/documentation/rejections-en.webp" alt="Rejected goods, with the decision and what is still open." width="900">

*Rejected goods, with the decision and what is still open.*<br>Menu: **Site, quality & HSE > Quality control > Rejected goods**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/rejection-en.webp" alt="One rejection from the reason to the credit note or the replacement." width="900">

*One rejection from the reason to the credit note or the replacement.*<br>Menu: **Site, quality & HSE > Quality control > Rejected goods**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/gauges-en.webp" alt="Measuring tools with their calibration dates." width="900">

*Measuring tools with their calibration dates.*<br>Menu: **Site, quality & HSE > Quality control > Measuring tools**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/supplier-quality-en.webp" alt="How much each supplier delivered and how much was rejected." width="900">

*How much each supplier delivered and how much was rejected.*<br>Menu: **Site, quality & HSE > Analysis > Quality of suppliers**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/recoveries-en.webp" alt="Material that comes back from scrap and dismantled units." width="900">

*Material that comes back from scrap and dismantled units.*<br>Menu: **Stores & inventory > Recovered material**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/recovery-en.webp" alt="What was recovered, its value and the store it goes to." width="900">

*What was recovered, its value and the store it goes to.*<br>Menu: **Stores & inventory > Recovered material**. Shown for: Quality & HSE Officer.

<img src="../../../addons/jakh_core/static/documentation/quality-costs-en.webp" alt="What failed goods and repairs cost, by month and cause." width="900">

*What failed goods and repairs cost, by month and cause.*<br>Menu: **Site, quality & HSE > Analysis > Cost of poor quality**. Shown for: Construction Director.

### Check this

- Rejected goods cannot be issued to a project or used in the workshop.
- A check that needs a measuring tool refuses a tool whose calibration has ended.
- The person who received the goods cannot check them when the control point asks for somebody else.
- Goods that stay in quarantine after the last day remind the person who decides.

### Words used

- Quarantine: a stock location that no order can take from.
- Recovered material: scrap metal, reusable parts or crushed concrete that goes back to the store with a value.
- Cost of poor quality: what failed goods and repairs cost, by cause and supplier.
- Control point: the rule that says what to check and when.

<a id="project-stock"></a>
## Stock kept for one project

**What it is for.** Material bought for a project can be kept for that project. Another project gets it only after the holder agrees.

### Steps

1. Turn on the setting that keeps stock for the project it was bought for.
2. Receive the purchase as usual. The project on the order becomes the holder of the stock.
3. Open Stock kept for projects to see what each project holds, and where.
4. When another project needs it, open Releases of project stock, write the quantity and the reason, and choose Ask for approval.
5. The manager of the holding project, or a Director, chooses Release stock or Refuse.
6. Issue the material. Its cost goes to the project that uses it.

### Screens

<img src="../../../addons/jakh_core/static/documentation/project-stock-en.webp" alt="Stock that each project holds, by place." width="900">

*Stock that each project holds, by place.*<br>Menu: **Stores & inventory > Stock kept for projects**. Shown for: Storekeeper.

<img src="../../../addons/jakh_core/static/documentation/project-stock-release-en.webp" alt="A request to use stock of another project, with its reason and approval." width="900">

*A request to use stock of another project, with its reason and approval.*<br>Menu: **Stores & inventory > Releases of project stock**. Shown for: Construction Director.

### Check this

- A person cannot release stock to their own request.
- Stock with no holder is free for every project.
- The quantity to release cannot be more than the holder has.

### Words used

- Holder: the project the stock was bought for.
- Release: permission to use stock that belongs to another project.
- Held quantity: what a project still has in the store.
- Free stock: stock with no holder.

<a id="landed"></a>
## Freight, landed cost and overhead allocation

**What it is for.** Landed cost allocates eligible posted freight/customs/handling charges to received purchases. Overhead allocation distributes a reviewed period cost to projects. Both generate accounting only through their posting actions, after the allocation basis and accounts have been checked.

### Steps

1. For landed cost, select eligible charge bill lines and received purchase orders in the same company. Choose value, quantity or equal allocation as supported.
2. Calculate the distribution and inspect every receiving line, stock-versus-consumed treatment and total reconciliation before posting.
3. For overhead, define period, description, total amount and direct-cost, labour-hour, equal or fixed-share basis.
4. Choose each project and released WBS to charge, compute its share, then check that the allocated total equals the intended amount.
5. Set the appropriate journal, project expense and recovery accounts and post through finance. Reverse a posted allocation through its reversal action instead of editing history.

### Screens

<img src="../../../addons/jakh_core/static/documentation/landed-costs-en.webp" alt="Freight and customs that are shared over a delivery." width="900">

*Freight and customs that are shared over a delivery.*<br>Menu: **Procurement > Landed costs**. Shown for: Procurement Officer.

### Check this

- A draft allocation is a workpaper, not actual cost.
- Do not allocate an ineligible or already-used source charge twice.
- If the basis has no qualifying cost or hours, investigate the source period; do not create fictitious hours merely to enable allocation.

### Words used

- Basis determines the relative shares; total amount determines the pool.
- Recovery is the credit offset that removes cost from the original pool.
- Posting is distinct from calculation.
- A reversal preserves the original accounting trail.

<a id="subcontracts"></a>
## Subcontract services, certificates and corrections

**What it is for.** The subcontract workflow separates ordered work, accepted service, certified value, supplier billing and payment. Finance terms govern advance and retention. Corrections and amendments keep the original accepted quantities and commitments traceable.

### Steps

1. Link the subcontract order to its project, WBS and service scope, then review and approve the agreement’s advance, retention and accounting terms.
2. Enter a service entry against the correct service order line, with date, quantity and evidence of completed work.
3. Submit and accept the service independently. The accepted entry is the matching source for governed supplier billing.
4. Prepare the subcontract certificate from eligible accepted work, check cumulative values and deductions, and obtain approval.
5. Create and post the supplier bill separately, then record/reconcile payment through finance.
6. Use a service reversal for an over-accepted quantity and a priced/approved subcontract variation plus order amendment for changed scope or rates.

### Screens

<img src="../../../addons/jakh_core/static/documentation/subcontracts-en.webp" alt="Subcontract agreements." width="900">

*Subcontract agreements.*<br>Menu: **Subcontracts > Agreements**. Shown for: Construction Director.

<img src="../../../addons/jakh_core/static/documentation/subcontract-en.webp" alt="One subcontract order with its work items." width="900">

*One subcontract order with its work items.*<br>Menu: **Subcontracts > Agreements**. Shown for: Construction Director.

<img src="../../../addons/jakh_core/static/documentation/service-entries-en.webp" alt="Work that each subcontractor finished in the month." width="900">

*Work that each subcontractor finished in the month.*<br>Menu: **Subcontracts > Subcontract service entries**. Shown for: Subcontract Manager.

### Check this

- A supplier bill must not bypass required service-entry matching.
- An amendment must match the variation’s project, WBS, supplier and unit; draft preparation does not itself change the commitment.
- Advance payment, recovery, retention withholding and release are different source documents and must reconcile to the agreement and certificates.

### Words used

- Accepted quantity is approved work, not automatically paid quantity.
- A cumulative certificate measures to date; the period amount deducts prior certification.
- Retention remains a liability until its governed release.
- Corrections append a traceable adjustment instead of overwriting accepted evidence.

<a id="material-traceability"></a>
## Material budget basis, serial tracking and installation

**What it is for.** Follow one material from the approved quantity study and budget to its received serial or batch, floor/opening, inspection, replacement and loss. Issuing material and accepting an installation are different events; recording installation does not post its cost a second time.

### Steps

1. Specify the exact product, unit, quantity and rate source in the budget breakdown. Link the current approved study/drawing, specification and material-approval revisions in the material plan.
2. Allocate the net requirement by building and floor. State the waste/process percentage, maintenance spares and justification separately. A different authorised reviewer approves; gross quantity and amount must match the budget. Released budgets change only through an approved revision.
3. Use serial tracking for individually identifiable windows and equipment; use lots for batch materials. Receive the actual serials/lots against the purchase order and retain manufacturer certificates and the receipt inspection.
4. Release only accepted receipt evidence. Material on quality hold cannot be issued as approved material. Issue to the correct project, WBS/BOQ and floor using the normal stock workflow.
5. Record installation against the completed issue, released receipt and exact opening. Retain the current installation method and inspection/test plan. Record the inspection response and its evidence.
6. A rejection requires an NCR. Keep the rejected decision, repair and reinspect; the later acceptance appends history. For replacement, record removal before placing the new serial at the same opening.
7. For a broken installed piece, review its return before native scrap in stores/quarantine. Finance reconciles the existing posted scrap expense to the project loss; never enter a second manual cost for the same event.

### Screens

<img src="../../../addons/jakh_core/static/documentation/material-plans-en.webp" alt="Material plans: what was budgeted and where it is used." width="900">

*Material plans: what was budgeted and where it is used.*<br>Menu: **Stores & inventory > Material plans & budget basis**. Shown for: Project Manager.

### Check this

- Confirm the selected company/project and the current approved revision before presenting or transacting.
- Do not treat an empty personal queue as proof the company has no records; check the responsible user, company and default filters.
- A fictional walkthrough demonstrates controls; it is not a consultant certification or customer opening balance.

### Words used

- Net requirement + justified process allowance + maintenance spares = gross planned purchase.
- Receipt acceptance, stock issue, installation and consultant acceptance remain separately traceable.
- Negative remaining budget is adverse; negative accounting entries are interpreted by their transaction meaning.
- A controlled document revision retains its reviewer and actual approval timestamp; a spreadsheet reference alone is not approval evidence.
