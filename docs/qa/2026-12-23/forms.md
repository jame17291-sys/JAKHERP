# Browser form saves and edits

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Opened a fresh form from each action in Chrome. Filled a fictional name, selected Save and looked up the new record through the application. Changed the name, saved again and verified the original ID had the edited value. Retested multiline name fields with the correct textarea control. Checks cover name and default values only.

| Action | Model | Destination | الوجهة | EN | AR |
| --- | --- | --- | --- | --- | --- |
| 53 | res.partner | Customers | العملاء | PASS | PASS |
| 183 | res.partner | Contacts | جهات الاتصال | PASS | PASS |
| 219 | maintenance.equipment | Equipment | المعدات | PASS | PASS |
| 221 | maintenance.equipment.category | Equipment categories | فئات المعدات | PASS | PASS |
| 223 | maintenance.team | Teams | الفِرَق | PASS | PASS |
| 224 | maintenance.team | Maintenance dashboard | فرق الصيانة | PASS | PASS |
| 245 | product.category | Categories | الفئات | PASS | PASS |
| 354 | product.template | Products | المنتجات | PASS | PASS |
| 355 | product.template | Products | المنتجات | PASS | PASS |
| 365 | res.partner | Customers | العملاء | PASS | PASS |
| 366 | res.partner | Vendors | الموردين | PASS | PASS |
| 389 | crm.lead | My activities | أنشطتي | PASS | PASS |
| 391 | crm.lead | Pipeline | مخطط سير العمل | PASS | PASS |
| 392 | crm.lead | Forecast | المتوقع | PASS | PASS |
| 399 | crm.lead | Pipeline analysis | تحليل مخطط سير العمل | PASS | PASS |
| 400 | crm.lead | Leads analysis | تحليل العملاء المهتمين | PASS | PASS |
| 416 | hr.job | Job positions | المناصب الوظيفية | PASS | PASS |
| 422 | hr.employee | Employees | الموظفون | PASS | PASS |
| 429 | hr.department | Departments | الأقسام | PASS | PASS |
| 450 | project.project | Projects | المشاريع | PASS | PASS |
| 452 | project.project | Projects | المشاريع | PASS | PASS |
| 454 | project.project | Project templates | قوالب المشروع | PASS | PASS |
| 463 | project.task | My tasks | مهامي | PASS | PASS |
| 464 | project.task | All tasks | كافة المهام | PASS | PASS |
| 571 | product.template | Products | المنتجات | PASS | PASS |
| 649 | hr.department | Departments | الأقسام | PASS | PASS |
| 654 | hr.job | Job positions | المناصب الوظيفية | PASS | PASS |
| 697 | project.task | To-dos | قوائم المهام | PASS | PASS |
| 703 | product.template | Products | المنتجات | PASS | PASS |
| 814 | product.template | Products | المنتجات | PASS | PASS |
| 894 | crm.lead | Tender register | سجل المناقصات | PASS | PASS |
