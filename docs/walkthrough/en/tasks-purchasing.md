# Purchasing and subcontractors

[All chapters](README.md)

- [Ask for something to be bought, and order it](#requisition)
- [Ask suppliers for prices and compare them](#ask-quotes)
- [Follow deliveries that are late](#follow-deliveries)
- [Close the rest of an order that will not come](#close-order)
- [Send goods back to a supplier](#return-to-supplier)
- [Record the work of a subcontractor](#subcontract-work)
- [Certify and bill a subcontractor](#subcontract-certificate)

<a id="requisition"></a>
## Ask for something to be bought, and order it

When: When the project needs material, services or hire that is not in the store.  
For: Site Engineer, Project Manager, Procurement Officer  
Menu: **Procurement > Project requisitions**

1. Make a new requisition. Choose the **Project** and the **WBS** that pays.
2. Enter the **Required Date**: the day the site needs it.
3. Write in **Material Plan Reference** the plan, drawing or letter that asks for it.
4. Add a line for each **Product** and its **Quantity**.

<img src="../../../addons/jakh_core/static/documentation/guides/requisition-1-en.webp" alt="Ask for something to be bought, and order it" width="900">

5. The buyer chooses the **Supplier**.
6. Enter the **Unit Price** the supplier offered, without VAT.
7. Press **Submit quantities**.

<img src="../../../addons/jakh_core/static/documentation/guides/requisition-2-en.webp" alt="Ask for something to be bought, and order it" width="900">

8. The project manager presses **Approve budget reservation**. The amount is then kept in the budget.

<img src="../../../addons/jakh_core/static/documentation/guides/requisition-3-en.webp" alt="Ask for something to be bought, and order it" width="900">

9. The buyer presses **Create purchase order**, checks the order and confirms it.

<img src="../../../addons/jakh_core/static/documentation/guides/requisition-4-en.webp" alt="Ask for something to be bought, and order it" width="900">

**What happens next.** The order carries the project and the price that was approved, and the project shows the amount as committed.

### If something is different

- **The budget is not enough.** The approval is refused. Ask the project manager for a budget change or a smaller quantity.

<a id="ask-quotes"></a>
## Ask suppliers for prices and compare them

When: When a request is approved and you want the best offer.  
For: Procurement Officer, Purchasing Manager  
Menu: **Procurement > Purchasing > Orders > Requests for quotation**

1. Make a request for quotation and choose the **Vendor**.
2. Enter the **Order Deadline**, the last day for the answer.
3. Add the products and quantities. Leave the price empty.
4. Press **Send RFQ** to email it.

<img src="../../../addons/jakh_core/static/documentation/guides/ask-quotes-1-en.webp" alt="Ask suppliers for prices and compare them" width="900">

5. Enter the prices the suppliers sent and press **Price Comparison**.
6. On the best offer press **Confirm Order**, and cancel the others.

<img src="../../../addons/jakh_core/static/documentation/guides/ask-quotes-2-en.webp" alt="Ask suppliers for prices and compare them" width="900">

**What happens next.** The chosen offer is a purchase order and the project shows the amount as committed.

<a id="follow-deliveries"></a>
## Follow deliveries that are late

When: Every morning, so that the site does not wait.  
For: Procurement Officer, Purchasing Manager  
Menu: **Procurement > Purchasing > Orders > Purchase orders**

1. Open an order and check **Expected Arrival**.
2. Look at **Receipt Status**.
3. Compare **Received** with the ordered quantity.
4. Press **1 Receipt** to see the delivery.

<img src="../../../addons/jakh_core/static/documentation/guides/follow-deliveries-1-en.webp" alt="Follow deliveries that are late" width="900">

**What happens next.** You know which supplier to call and what the site will miss.

<a id="close-order"></a>
## Close the rest of an order that will not come

When: When a supplier delivered less than ordered and the rest will not come. The store answered “No Backorder”, or you agreed it with the supplier.  
For: Procurement Officer, Purchasing Manager  
Menu: **Procurement > Purchasing > Orders > Purchase orders**

1. Open your to-do “Close the rest of the order”, or the order itself, and compare **Received** with the ordered quantity.
2. Press **Close the rest**.

<img src="../../../addons/jakh_core/static/documentation/guides/close-order-1-en.webp" alt="Close the rest of an order that will not come" width="900">

3. Check **To close**. Remove a line that the supplier will still deliver.
4. **Freed in the project budget** shows how much money the project gets back.
5. Write the **Reason**.
6. Press **Close the rest**. This cannot be undone.

<img src="../../../addons/jakh_core/static/documentation/guides/close-order-2-en.webp" alt="Close the rest of an order that will not come" width="900">

**What happens next.** The money is free in the project budget again, and the project can be closed. The order, its price and its approval stay on record.

### If something is different

- **You still need the goods.** Close the rest first, then ask for them again with a new requisition.
- **The supplier billed more than arrived.** Correct the draft bill, or enter the credit note of the supplier, before you close the rest.
- **Nothing arrived at all.** Cancel the order instead.

<a id="return-to-supplier"></a>
## Send goods back to a supplier

When: When received goods are wrong or too many. Goods that failed a quality check go back from the rejection instead.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Operations > Transfers > Receipts**

1. Open the finished receipt and press **Return**.

<img src="../../../addons/jakh_core/static/documentation/guides/return-to-supplier-1-en.webp" alt="Send goods back to a supplier" width="900">

2. Enter in **Demand** how much goes back.
3. Press **Validate** when the driver has taken it.

<img src="../../../addons/jakh_core/static/documentation/guides/return-to-supplier-2-en.webp" alt="Send goods back to a supplier" width="900">

**What happens next.** The stock goes down and the order shows less received. Finance asks the supplier for a credit note.

<a id="subcontract-work"></a>
## Record the work of a subcontractor

When: Every month, when the subcontractor asks for payment.  
For: Subcontract Manager, Project Manager  
Menu: **Subcontracts > Subcontract service entries**

1. Make a new entry and choose the **Purchase Line**: the item of the subcontract order.
2. Enter the **Quantity** you measured on site since the last entry.
3. Enter the **Service Date**.
4. Attach the measurement sheet and press **Submit service entry**. Another person approves it.

<img src="../../../addons/jakh_core/static/documentation/guides/subcontract-work-1-en.webp" alt="Record the work of a subcontractor" width="900">

**What happens next.** After approval the cost shows on the project and the certificate can be made.

### If something is different

- **More work was done than was ordered.** The entry is refused. Ask procurement for an amendment of the order first.

<a id="subcontract-certificate"></a>
## Certify and bill a subcontractor

When: When the work of the month is accepted.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Subcontracts > Subcontract finance > Supplier certificates**

1. Choose the accepted **Service Entry**. Order, project and quantity follow from it.
2. Enter the **Quantity** you certify, not more than **Net Accepted Quantity**.
3. Check **Retention Amount**, **Recovery Amount** and **Net Before Tax**.
4. Press **Submit certificate**. After approval make the bill from the same page.

<img src="../../../addons/jakh_core/static/documentation/guides/subcontract-certificate-1-en.webp" alt="Certify and bill a subcontractor" width="900">

**What happens next.** The subcontractor bill is made with the retention and the advance recovery taken off.
