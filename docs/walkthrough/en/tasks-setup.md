# Set-up and administration

[All chapters](README.md)

- [Add a user](#add-user)
- [Decide who approves what](#approval-rule)
- [Bring your data in from Excel](#import-data)
- [Get a report every week](#schedule-report)
- [Check the company data](#health-check)

<a id="add-user"></a>
## Add a user

When: When a person needs to sign in.  
For: Administrator  
Menu: **Settings & administration > Users & access > Add user**

1. Enter the **Full name** and the **Login**.
2. Choose the **Access preset**: the job of the person. It decides what he sees.
3. Choose in **Project access** all projects or only some.
4. Write the **Reason for access change**.
5. Press **Review Effective Access** and read the list before you confirm.

<img src="../../../addons/jakh_core/static/documentation/guides/add-user-1-en.webp" alt="Add a user" width="900">

**What happens next.** The person can sign in. The change is in the audit history with your reason.

### If something is different

- **The person changes job.** Open the user, choose the new preset and review again. Do not add single rights by hand.
- **The person leaves.** Archive the user on the same day. The records stay.

<a id="approval-rule"></a>
## Decide who approves what

When: When you start, and when limits or people change.  
For: Administrator, Construction Director  
Menu: **Settings & administration > Approvals > Approval rules**

1. Make a new rule and choose the **Document**.
2. Enter **From amount** and **Up to amount**. Leave both empty for every amount.
3. Keep **Submitter cannot approve** ticked.
4. Add the steps in order. Choose a role, not a person, where you can.
5. Save it.

<img src="../../../addons/jakh_core/static/documentation/guides/approval-rule-1-en.webp" alt="Decide who approves what" width="900">

**What happens next.** New documents follow the rule. Documents already sent keep the old one.

<a id="import-data"></a>
## Bring your data in from Excel

When: When you start with the ERP, or for a long list.  
For: Administrator  
Menu: **Productivity > Implementation & data centre > Implementation workbook**

1. Make a new import. Tick **Include existing records** if you want to correct data that is already there.
2. Press **Download Excel template** and fill in the workbook. Do not change the headings.
3. Choose the filled workbook here and check it.

<img src="../../../addons/jakh_core/static/documentation/guides/import-data-1-en.webp" alt="Bring your data in from Excel" width="900">

**What happens next.** The ERP lists every mistake with its row. Nothing is written until you confirm.

### If something is different

- **Many mistakes.** Correct them in the workbook and upload it again. Rows are not doubled.

<a id="schedule-report"></a>
## Get a report every week

When: When you read the same report again and again.  
For: Administrator, Chief Financial Officer (CFO), Construction Director  
Menu: **Reports > Scheduled reports**

1. Make a new schedule and give it a **Name**.
2. Choose the **Report Type** and the **Project**.
3. Choose the **Frequency** and the **Next Run On**.
4. Save it.

<img src="../../../addons/jakh_core/static/documentation/guides/schedule-report-1-en.webp" alt="Get a report every week" width="900">

**What happens next.** The report waits in My scheduled reports on that day.

<a id="health-check"></a>
## Check the company data

When: Before you close a month or start using a new part.  
For: Administrator, Construction Director, Read-only Auditor  
Menu: **Reports > Audit & data quality > Health Check**

1. Press **Start check**.
2. Open the finished check. Start with the red lines.

<img src="../../../addons/jakh_core/static/documentation/guides/health-check-1-en.webp" alt="Check the company data" width="900">

**What happens next.** Each line says what is wrong, who can correct it and opens the record.
