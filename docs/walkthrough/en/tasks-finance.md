# Finance

[All chapters](README.md)

- [Invoice the client from an approved certificate](#invoice-certificate)
- [Enter a supplier bill from its purchase order](#supplier-bill)
- [Pay a supplier bill](#pay-supplier)
- [Record money received from a client](#receive-payment)
- [Correct a posted bill or invoice with a credit note](#credit-note)
- [Reverse a certificate invoice](#reverse-certificate)
- [Make a journal entry](#journal-entry)
- [Approve and pay an expense](#review-expense)
- [Check the bank balance](#bank-check)
- [Add a fixed asset and its depreciation](#fixed-asset)
- [Prepare the VAT return figures](#vat-summary)
- [Close the month](#close-month)

<a id="invoice-certificate"></a>
## Invoice the client from an approved certificate

When: When the consultant or the Director has approved the client payment certificate and you want to bill it.  
For: Accountant, Chief Financial Officer (CFO), Project Accountant  
Menu: **Commercial > Payment certificates**

1. Open the certificate and check that its status is **Approved**. A certificate in another status cannot be invoiced.
2. Press **Create draft invoice**. The client, the work, the retention, the advance recovery and the VAT are filled in for you.

<img src="../../../addons/jakh_core/static/documentation/guides/invoice-certificate-1-en.webp" alt="Invoice the client from an approved certificate" width="900">

3. Enter **Invoice Date**. The due date follows the payment terms of the client.
4. Compare the lines under **Invoice Lines** with the certificate the client signed: the work of the period, less retention and advance recovery. Do not change amounts here: if one is wrong, correct the certificate.
5. Press **Confirm**. The invoice gets its number and is entered in the accounts.

<img src="../../../addons/jakh_core/static/documentation/guides/invoice-certificate-2-en.webp" alt="Invoice the client from an approved certificate" width="900">

6. Press **Print** for the PDF, or **Send** to email it to the client.

<img src="../../../addons/jakh_core/static/documentation/guides/invoice-certificate-3-en.webp" alt="Invoice the client from an approved certificate" width="900">

**What happens next.** The certificate shows as invoiced, the client owes the amount and the project shows it as billed.

### If something is different

- **The button is missing.** The certificate is not approved yet, or your role cannot invoice. Ask the person shown as reviewer on the certificate.
- **The amount is wrong after posting.** Do not change the invoice. Make a credit note and correct the certificate.

<a id="supplier-bill"></a>
## Enter a supplier bill from its purchase order

When: When a supplier sends a bill for goods or services you ordered.  
For: Accountant, Chief Financial Officer (CFO), Project Accountant, Accounts Payable Clerk  
Menu: **Finance & accounting > Vendors > Bills**

1. Press **New**.

<img src="../../../addons/jakh_core/static/documentation/guides/supplier-bill-1-en.webp" alt="Enter a supplier bill from its purchase order" width="900">

2. Choose the **Vendor**.
3. In **Auto-Complete** choose the purchase order. The lines and the VAT fill in from the order.

<img src="../../../addons/jakh_core/static/documentation/guides/supplier-bill-2-en.webp" alt="Enter a supplier bill from its purchase order" width="900">

4. Enter the supplier's own bill number in **Bill Reference**. It stops the same bill from being entered twice.
5. Enter the **Bill Date** printed on the paper.
6. Compare quantity, price and VAT under **Invoice Lines** with the paper.
7. Press **Confirm** when both agree.

<img src="../../../addons/jakh_core/static/documentation/guides/supplier-bill-3-en.webp" alt="Enter a supplier bill from its purchase order" width="900">

8. The bill now has a number and shows its order under **P00061 Purchases**. Attach the paper with the paper clip at the bottom of the page.

<img src="../../../addons/jakh_core/static/documentation/guides/supplier-bill-4-en.webp" alt="Enter a supplier bill from its purchase order" width="900">

**What happens next.** The supplier is owed the amount and the order shows the quantity as billed.

### If something is different

- **The order is not in the list.** The goods are not received yet, or the bill is from another supplier name. Ask the storekeeper to record the receipt first.
- **The price or quantity is different.** Do not post. Ask the buyer to settle it with the supplier. A difference you accept is charged to the project.

<a id="pay-supplier"></a>
## Pay a supplier bill

When: When you have paid the supplier by bank transfer, cheque or cash and want to record it.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Vendors > Bills**

1. Open the bill and check **Due Date**. Late bills show the date in red.
2. Press **Pay**.

<img src="../../../addons/jakh_core/static/documentation/guides/pay-supplier-1-en.webp" alt="Pay a supplier bill" width="900">

3. In **Journal** choose the bank or cash account the money left.
4. Keep the **Amount**, or lower it for a part payment.
5. Enter the day the money left as **Payment Date**.
6. Write the transfer or cheque number in **Memo**.
7. Press **Create Payment**.

<img src="../../../addons/jakh_core/static/documentation/guides/pay-supplier-2-en.webp" alt="Pay a supplier bill" width="900">

**What happens next.** The bill shows as paid and the bank balance goes down. This records the payment; it does not send money. Send it in your bank first.

### If something is different

- **You pay by cheque.** Write the cheque number in the memo and use the date the cheque leaves the bank. The ERP does not print cheques or keep a list of post-dated cheques.
- **The window says Already paid.** The bill was paid after you opened the window. Nothing was paid again. Close the window and open the bill to see its payment.

<a id="receive-payment"></a>
## Record money received from a client

When: When a client payment arrives in the bank.  
For: Accountant, Chief Financial Officer (CFO), Accounts Receivable Clerk  
Menu: **Finance & accounting > Customers > Invoices**

1. Open the invoice the client paid. Check the **Customer** and the number on the transfer.
2. Press **Pay**.

<img src="../../../addons/jakh_core/static/documentation/guides/receive-payment-1-en.webp" alt="Record money received from a client" width="900">

3. Enter the **Amount** that really arrived.
4. If the client paid less, choose what happens to the rest. Keep it open when the client still owes it.
5. Enter the day the money arrived as **Payment Date**.
6. Press **Create Payment**.

<img src="../../../addons/jakh_core/static/documentation/guides/receive-payment-2-en.webp" alt="Record money received from a client" width="900">

**What happens next.** The invoice shows the part that is paid and the part still owed.

### If something is different

- **One transfer pays several invoices.** In the list of invoices tick them all, then press Pay above the list.
- **The window says Already paid.** Someone recorded this payment after you opened the window. Nothing was recorded again. Close the window and open the invoice to see it.

<a id="credit-note"></a>
## Correct a posted bill or invoice with a credit note

When: When a posted bill or invoice is wrong, or the supplier sends you a credit note. A posted document is never deleted.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Vendors > Bills**

1. Open the posted bill and open **Corrections**.
2. Press **Credit Note**.

<img src="../../../addons/jakh_core/static/documentation/guides/credit-note-1-en.webp" alt="Correct a posted bill or invoice with a credit note" width="900">

3. Write **Reason displayed on Credit Note**, so that everybody can see why.
4. Check the **Reversal date**.
5. Press **Reverse**. A draft credit note opens.

<img src="../../../addons/jakh_core/static/documentation/guides/credit-note-2-en.webp" alt="Correct a posted bill or invoice with a credit note" width="900">

6. Under **Invoice Lines** keep only what must be corrected: change the quantity or delete lines.
7. Press **Confirm**.

<img src="../../../addons/jakh_core/static/documentation/guides/credit-note-3-en.webp" alt="Correct a posted bill or invoice with a credit note" width="900">

**What happens next.** You owe the supplier less, the VAT is corrected and both documents stay in the history.

### If something is different

- **You correct a client invoice.** It works the same way from the client invoice. If the invoice came from a payment certificate, use “Reverse a certificate invoice” instead.

<a id="reverse-certificate"></a>
## Reverse a certificate invoice

When: When a client certificate was invoiced with a wrong measurement. Only the latest certificate of a contract can be reversed.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Customers > Invoices**

1. Open the invoice of the latest certificate and open **Corrections**.
2. Press **Credit Note**, write the reason and confirm.

<img src="../../../addons/jakh_core/static/documentation/guides/reverse-certificate-1-en.webp" alt="Reverse a certificate invoice" width="900">

3. Do not change the lines: the credit note must equal the invoice. Press **Confirm**.

<img src="../../../addons/jakh_core/static/documentation/guides/reverse-certificate-2-en.webp" alt="Reverse a certificate invoice" width="900">

4. Open the certificate and press **Acknowledge credit note**.

<img src="../../../addons/jakh_core/static/documentation/guides/reverse-certificate-3-en.webp" alt="Reverse a certificate invoice" width="900">

**What happens next.** The certificate shows as reversed and the project no longer counts it as billed. Prepare a new certificate with the right measurement.

### If something is different

- **The ERP asks you to reverse later certificates first.** Every certificate continues from the one before. Reverse the newest first, then go back one by one.

<a id="journal-entry"></a>
## Make a journal entry

When: For accruals, prepayments and corrections that have no invoice or bill.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Accounting > Transactions > Journal entries**

1. Write in **Reference** what the entry is for.
2. Choose the **Accounting Date**. It decides the month.
3. Add a line, choose the **Account** and enter the amount in **Debit**.
4. Add the other account and enter the same amount in **Credit**.
5. Press **Post**. It works only when both sides are equal.

<img src="../../../addons/jakh_core/static/documentation/guides/journal-entry-1-en.webp" alt="Make a journal entry" width="900">

**What happens next.** The entry gets a number and counts in the reports of that month.

### If something is different

- **The cost belongs to a project.** Use a supplier bill or an expense, where you choose the project and work package. A plain journal entry does not reach the project report.
- **The date is refused.** The month is locked. Ask the CFO.

<a id="review-expense"></a>
## Approve and pay an expense

When: When an employee has sent an expense with its receipt.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **People & HR > Expenses & reimbursements > My expenses > Expenses to process**

1. Open the receipt and compare the **Total**, the date and the VAT with it.
2. Check the **Project WBS**. It decides which project pays.
3. Press **Approve**, or refuse it and write why.

<img src="../../../addons/jakh_core/static/documentation/guides/review-expense-1-en.webp" alt="Approve and pay an expense" width="900">

4. Open the **Journal Entry** that was made.

<img src="../../../addons/jakh_core/static/documentation/guides/review-expense-2-en.webp" alt="Approve and pay an expense" width="900">

5. Press **Confirm**, then pay it like a supplier bill.

<img src="../../../addons/jakh_core/static/documentation/guides/review-expense-3-en.webp" alt="Approve and pay an expense" width="900">

**What happens next.** The employee sees the expense as paid and the project shows the cost.

### If something is different

- **The project is missing.** Refuse the expense and ask the employee to choose the project work package. Without it the project report is too low.

<a id="bank-check"></a>
## Check the bank balance

When: Every week, and before you close a month.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Dashboard**

1. Compare the balance of the bank card with the bank statement of the same day.

<img src="../../../addons/jakh_core/static/documentation/guides/bank-check-1-en.webp" alt="Check the bank balance" width="900">

2. If they differ, open the payments to suppliers and look for payments the bank has not taken yet. Do the same with the payments from customers.
3. A payment on the statement that is not in this list was never recorded. Record it from its bill or invoice.

<img src="../../../addons/jakh_core/static/documentation/guides/bank-check-2-en.webp" alt="Check the bank balance" width="900">

**What happens next.** You know why the two balances differ.

### If something is different

- **Bank fees.** Enter them as a supplier bill from the bank and pay it from that bank account.
- **Can the ERP read the bank statement?.** Not in this version. You compare the two lists.

<a id="fixed-asset"></a>
## Add a fixed asset and its depreciation

When: When the company buys a machine, vehicle or equipment that lasts more than a year.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Accounting > Fixed assets**

1. Give the asset a name, then choose the **Machine** it belongs to, if there is one.
2. Enter the **Cost** without VAT and the date you bought it.
3. In **Salvage value** enter what you expect to sell it for at the end.
4. Enter the **Useful life (months)**.
5. Choose **Asset account**, **Accumulated depreciation account** and **Depreciation expense account**.
6. Press **Confirm and build the schedule**.

<img src="../../../addons/jakh_core/static/documentation/guides/fixed-asset-1-en.webp" alt="Add a fixed asset and its depreciation" width="900">

7. **Depreciation schedule** lists every month until the end of its life.
8. Each month press **Prepare due entries**, then review and post the entry it made.

<img src="../../../addons/jakh_core/static/documentation/guides/fixed-asset-2-en.webp" alt="Add a fixed asset and its depreciation" width="900">

**What happens next.** The asset loses value every month in the accounts and in the cost of the machine.

<a id="vat-summary"></a>
## Prepare the VAT return figures

When: At the end of each tax period, before you file the return.  
For: Accountant, Chief Financial Officer (CFO)  
Menu: **Reports > Commercial & cash > VAT summary by return box**

1. Use the **Search...** box to show only the period you file.
2. Read each row as one box of the return. Press a figure to see the invoices behind it.
3. Download the table to Excel and keep it with the return.

<img src="../../../addons/jakh_core/static/documentation/guides/vat-summary-1-en.webp" alt="Prepare the VAT return figures" width="900">

**What happens next.** You have the figures for each box. File the return yourself on the tax authority's website; the ERP does not send it.

### If something is different

- **After you filed.** Lock the period, so that nobody can change its VAT. See “Close the month”.

<a id="close-month"></a>
## Close the month

When: When all bills, invoices, payroll and depreciation of the month are posted.  
For: Chief Financial Officer (CFO)  
Menu: **Finance & accounting > Configuration > Lock dates**

1. Open the search box, choose **Unposted** and remove the filter for posted entries. Post or delete every draft of the month.

<img src="../../../addons/jakh_core/static/documentation/guides/close-month-1-en.webp" alt="Close the month" width="900">

2. Set **Sales lock date** and **Purchases lock date** to the last day of the month.
3. Set **Tax return lock date** after you filed the VAT return.
4. Write the **For example: Q3 closed and reviewed**. The change is kept in the audit record.
5. Press **Save lock dates**.

<img src="../../../addons/jakh_core/static/documentation/guides/close-month-2-en.webp" alt="Close the month" width="900">

6. Choose the **Report Type**: profit and loss, balance sheet, trial balance and more.
7. Enter the first and last day of the month.
8. Press **Generate from posted ledger**.
9. Use **Company-branded PDF** or the Excel button to share it.

<img src="../../../addons/jakh_core/static/documentation/guides/close-month-3-en.webp" alt="Close the month" width="900">

**What happens next.** Nobody can change the closed month by accident and the statements stay the same.

### If something is different

- **You must correct a closed month.** Post the correction in the open month. Only an accounting administrator can move a lock date back, with a reason. A hard lock can never be moved back.
