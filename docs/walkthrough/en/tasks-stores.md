# Stores

[All chapters](README.md)

- [Receive goods from a supplier](#receive-goods)
- [Check goods that arrived](#check-goods)
- [Decide what happens to rejected goods](#rejected-goods)
- [Ask the store for material](#site-request)
- [Issue material to the site](#issue-material)
- [Take unused material back from the site](#return-material)
- [Move goods between stores](#move-stock)
- [Count the stock](#count-stock)
- [Find where a lot or serial number is](#trace-lot)
- [Write off damaged stock](#scrap-stock)

<a id="receive-goods"></a>
## Receive goods from a supplier

When: When a delivery arrives at the store.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Operations > Transfers > Receipts**

1. Open the receipt of the order. **Source Document** shows the order number that is on the delivery note.
2. Count the goods and enter in **Quantity** only what really arrived.
3. Press **Validate**.

<img src="../../../addons/jakh_core/static/documentation/guides/receive-goods-1-en.webp" alt="Receive goods from a supplier" width="900">

4. If less arrived than ordered, press **Create Backorder**. The rest stays open for the next delivery.

<img src="../../../addons/jakh_core/static/documentation/guides/receive-goods-2-en.webp" alt="Receive goods from a supplier" width="900">

**What happens next.** The goods are in stock, the buyer sees them as received and the supplier bill can be entered.

### If something is different

- **The rest will not come.** Press **No Backorder**. Purchasing then gets a to-do to close the rest of the order.
- **The goods must be checked first.** They go to a waiting place, not to stock. See “Check goods that arrived”.
- **Something is damaged.** Enter only the good quantity, take a photo and tell the buyer.

<a id="check-goods"></a>
## Check goods that arrived

When: When goods wait for a quality check after receiving.  
For: Quality & HSE Officer  
Menu: **Site, quality & HSE > Quality control > Quality checks**

1. Answer every question in **Yes or no**.
2. Attach **Photos and certificates**.
3. If part of it fails, enter that quantity in **Rejected**.
4. Press **Complete the check**.

<img src="../../../addons/jakh_core/static/documentation/guides/check-goods-1-en.webp" alt="Check goods that arrived" width="900">

**What happens next.** What passed goes to stock. What failed goes to quarantine and waits for a decision.

### If something is different

- **Nobody checked in time.** The person responsible gets a reminder. The goods cannot be used until the check is done.

<a id="rejected-goods"></a>
## Decide what happens to rejected goods

When: When goods failed a check and wait in quarantine.  
For: Quality & HSE Officer  
Menu: **Site, quality & HSE > Quality control > Rejected goods**

1. Choose the **Reason for rejection** and write what was found.
2. Choose the **Decision**: return to the supplier, use as it is, repair, recycle or dispose.
3. Give the **Reason for the decision**.
4. Press **Ask for approval**. Another person approves it.

<img src="../../../addons/jakh_core/static/documentation/guides/rejected-goods-1-en.webp" alt="Decide what happens to rejected goods" width="900">

**What happens next.** After approval the ERP makes the next document: the return and a draft credit note or a replacement, or the move to another place.

### If something is different

- **Only part of the lot is bad.** Enter that quantity in the split field and split it off first. Then decide on each part.

<a id="site-request"></a>
## Ask the store for material

When: When the site needs material for work that is released.  
For: Project Manager  
Menu: **Stores & inventory > Site materials & issues**

1. Choose the **Project**, the work package and the BOQ item the material is for.
2. Choose the **Product** and enter the **Quantity**.
3. Enter the **Required Date**.
4. Press **Submit demand**. When it is approved the store can issue it.

<img src="../../../addons/jakh_core/static/documentation/guides/site-request-1-en.webp" alt="Ask the store for material" width="900">

**What happens next.** The store sees the request with the quantity it has and the quantity that is short.

### If something is different

- **You need many products at once.** Use Material requests (several items) and enter all of them on one page.

<a id="issue-material"></a>
## Issue material to the site

When: When a material request is approved and the site comes to collect.  
For: Storekeeper  
Menu: **Stores & inventory > Site materials & issues**

1. Compare **Available Quantity** with **Remaining Quantity**.
2. If there is not enough, press **Prepare shortage requisition**. The buyer gets a requisition for the rest.
3. Press **Reserve / open stock issue**.

<img src="../../../addons/jakh_core/static/documentation/guides/issue-material-1-en.webp" alt="Issue material to the site" width="900">

4. Enter in **Quantity** what you hand over.
5. Press **Validate** when the site has signed for it.

<img src="../../../addons/jakh_core/static/documentation/guides/issue-material-2-en.webp" alt="Issue material to the site" width="900">

**What happens next.** The stock goes down and the project is charged with the material.

### If something is different

- **The stock is kept for another project.** The manager of that project or the Director must release it first.

<a id="return-material"></a>
## Take unused material back from the site

When: When the site sends back material that it did not use.  
For: Storekeeper  
Menu: **Stores & inventory > Material returns**

1. Choose the **Issue Move** it was issued with. Project and product follow from it.
2. Enter the **Quantity** that came back in good condition.
3. Press **Submit return**. After approval open the return again and take the goods into stock.

<img src="../../../addons/jakh_core/static/documentation/guides/return-material-1-en.webp" alt="Take unused material back from the site" width="900">

**What happens next.** The goods are back in stock and the project gets their cost back.

### If something is different

- **The material is worn or cut.** Choose the value it still has instead of the full cost. Finance approves it.

<a id="move-stock"></a>
## Move goods between stores

When: When goods go from one store or shelf to another.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Operations > Transfers > Internal**

1. Choose the **Source Location** where the goods are now.
2. Choose the **Destination Location**.
3. Press **Add a Product** and enter product and quantity.
4. Press **Validate** when the goods have arrived there.

<img src="../../../addons/jakh_core/static/documentation/guides/move-stock-1-en.webp" alt="Move goods between stores" width="900">

**What happens next.** The stock shows in the new place. The value and the project do not change.

<a id="count-stock"></a>
## Count the stock

When: At month end, or when a shelf looks wrong.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Operations > Adjustments > Physical inventory**

1. **On Hand** is what the ERP expects. Do not show it to the person who counts.
2. Enter what you counted in **Counted**.
3. Look at the **Difference**. Count again when it is large.
4. Press **Apply All** when all counts are right.

<img src="../../../addons/jakh_core/static/documentation/guides/count-stock-1-en.webp" alt="Count the stock" width="900">

**What happens next.** The stock is corrected and the difference in value goes to the accounts.

### If something is different

- **The difference is large.** Look for an issue or a receipt that was not entered before you apply the count.

<a id="trace-lot"></a>
## Find where a lot or serial number is

When: When you must know where a batch came from or where it was used.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Products > Lots / serial numbers**

1. Open the number and check the **Product**.
2. Press **Location** to see where it is now.
3. Press **Traceability** to see every receipt, move and use.

<img src="../../../addons/jakh_core/static/documentation/guides/trace-lot-1-en.webp" alt="Find where a lot or serial number is" width="900">

**What happens next.** You see the supplier delivery it came with and the project that used it.

<a id="scrap-stock"></a>
## Write off damaged stock

When: When goods in the store are broken, expired or lost.  
For: Storekeeper, Inventory Manager  
Menu: **Stores & inventory > Inventory > Operations > Adjustments > Scrap**

1. Make a new record and choose the **Product**.
2. Enter in **Quantity** how much is lost.
3. Give the **Scrap Reason**.
4. Press **Confirm**.

<img src="../../../addons/jakh_core/static/documentation/guides/scrap-stock-1-en.webp" alt="Write off damaged stock" width="900">

**What happens next.** The stock goes down and its value is booked as a loss.

### If something is different

- **It was damaged on the site.** Do not scrap it here. It was already charged to the project when it was issued.
