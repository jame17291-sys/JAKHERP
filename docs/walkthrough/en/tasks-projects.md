# Projects and contracts

[All chapters](README.md)

- [Add a work package with its budget](#budget-line)
- [Change a budget](#change-budget)
- [Prepare the monthly certificate for the client](#client-certificate)
- [Record a change and price it](#variation)
- [Ask the consultant a question](#rfi)
- [Register a letter](#letter)

<a id="budget-line"></a>
## Add a work package with its budget

When: When a project has work that is not in the plan yet.  
For: Project Manager, Construction Director  
Menu: **Projects > WBS & budgets**

1. Make a new work package and give it a **Code** and a **Name**.
2. Choose the **Project**.
3. Add the budget by type of cost: material, labour, plant, subcontract.
4. Press **Release WBS**. Only a released package can be charged.

<img src="../../../addons/jakh_core/static/documentation/guides/budget-line-1-en.webp" alt="Add a work package with its budget" width="900">

**What happens next.** Requisitions, timesheets and bills can now be charged to it.

<a id="change-budget"></a>
## Change a budget

When: When a requisition is refused because the budget is used up.  
For: Project Manager, Chief Financial Officer (CFO), Construction Director  
Menu: **Projects > WBS & budgets > Budget revisions**

1. Make a new revision and choose the **WBS**.
2. Enter in **Proposed Budget** the new total, not the difference.
3. Give the **Reason**.
4. Press **Submit revision**.

<img src="../../../addons/jakh_core/static/documentation/guides/change-budget-1-en.webp" alt="Change a budget" width="900">

**What happens next.** After approval the new budget counts at once. The old amount stays in the history.

### If something is different

- **The client pays for the extra work.** Make a variation instead. It changes the contract and the budget together.

<a id="client-certificate"></a>
## Prepare the monthly certificate for the client

When: At the end of the month, after the work is measured.  
For: Quantity Surveyor, Commercial Manager  
Menu: **Commercial > Payment certificates**

1. Make a new certificate and choose the **Contract**.
2. Press **Prepare cumulative BOQ**. All items come in with the quantity of last month.
3. For each item enter the total done since the start, not only this month.
4. Press **Submit measurement**.

<img src="../../../addons/jakh_core/static/documentation/guides/client-certificate-1-en.webp" alt="Prepare the monthly certificate for the client" width="900">

**What happens next.** After approval Finance makes the invoice. Retention and advance recovery are taken off by the ERP.

### If something is different

- **The quantity is more than the contract.** Make a variation first. The certificate shows which item needs one.

<a id="variation"></a>
## Record a change and price it

When: When the client or the engineer asks for something that is not in the contract.  
For: Commercial Manager, Project Manager  
Menu: **Commercial > Change events**

1. Make a new change and write what is asked.
2. Choose the **Project** and the **Contract**.
3. Choose the **Origin** and enter the number of the letter in **Reference**.
4. Enter the date in **Received**. The time to claim runs from it.
5. Enter the **Rough value** and the **Rough cost**.
6. Save it. Then add the priced variation on the same page.

<img src="../../../addons/jakh_core/static/documentation/guides/variation-1-en.webp" alt="Record a change and price it" width="900">

**What happens next.** The forecast shows the change at once. The contract value changes only when the client has approved it.

<a id="rfi"></a>
## Ask the consultant a question

When: When a drawing or specification is not clear.  
For: Document Controller, Site Engineer, Project Manager  
Menu: **Contract administration > Requests for information (RFI)**

1. Make a new request and write the subject.
2. Choose the **Project** and the **Discipline**.
3. Enter in **Answer needed by** the day after which the work will wait.
4. Write one clear question. Name the drawing.
5. Write your **Contractor's proposal**. An answer comes faster.
6. Save it.

<img src="../../../addons/jakh_core/static/documentation/guides/rfi-1-en.webp" alt="Ask the consultant a question" width="900">

**What happens next.** The question is on the list with the days it has been open. The consultant can answer in the portal.

<a id="letter"></a>
## Register a letter

When: When a letter comes in or goes out.  
For: Document Controller, Project Manager  
Menu: **Contract administration > Project correspondence**

1. Make a new letter and enter the **Subject**.
2. Choose the **Direction**.
3. Enter the **Original reference**, the number on the letter.
4. Choose the **Project** and the **Sender or reviewer**.
5. Enter **Response due** and who must act in **Action owner**.
6. Press **Register now**.

<img src="../../../addons/jakh_core/static/documentation/guides/letter-1-en.webp" alt="Register a letter" width="900">

**What happens next.** The letter gets a number and the person who must act gets a task.
