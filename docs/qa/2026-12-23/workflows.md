# Workflows, shortcuts and portal

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Each save case wrote and edited synthetic data, flushed and reread it, filtered for the edited record and checked export values before transaction rollback. Draft orders were never posted or paid. The two Chrome print checks validate PDF bytes from rendered HTML separately from the native PDF test.

| Check | English | Arabic |
| --- | --- | --- |
| Create, edit, reload, filter and export res.partner | PASS | PASS |
| Create, edit, reload, filter and export project.project | PASS | PASS |
| Create, edit, reload, filter and export product.category | PASS | PASS |
| Create, edit, reload, filter and export product.template | PASS | PASS |
| Create, edit, reload, filter and export crm.lead | PASS | PASS |
| Create, edit, reload, filter and export hr.department | PASS | PASS |
| Create, edit, reload, filter and export hr.job | PASS | PASS |
| Create, edit, reload, filter and export hr.employee | PASS | PASS |
| Create, edit, reload, filter and export maintenance.equipment | PASS | PASS |
| Create, edit, reload, filter and export maintenance.team | PASS | PASS |
| Create, edit, reload, filter and export fleet.vehicle.model.brand | PASS | PASS |
| Create, edit, reload, filter and export calendar.event | PASS | PASS |
| Create, edit, reload, filter and export project.tags | PASS | PASS |
| Create, edit, reload, filter and export crm.tag | PASS | PASS |
| Create, edit, reload, filter and export res.partner.category | PASS | PASS |
| Create, edit, reload, filter and export hr.employee.category | PASS | PASS |
| Create, edit, reload, filter and export stock.warehouse.orderpoint | PASS | PASS |
| Create, edit, reload, filter and export account.analytic.plan | PASS | PASS |
| Create, edit, reload, filter and export survey.survey | PASS | PASS |
| Create, edit, reload, filter and export hr.work.location | PASS | PASS |
| Create, edit, reload, filter and export account.payment.term | PASS | PASS |
| Create, edit, reload, filter and export project.task.type | PASS | PASS |
| Create, edit, reload, filter and export maintenance.equipment.category | PASS | PASS |
| Create, edit, reload, filter and export fleet.vehicle.model.category | PASS | PASS |
| Create, edit, reload, filter and export hr.skill.type | PASS | PASS |
| Create, edit, reload, filter and export product.tag | PASS | PASS |
| Create, edit, reload, filter and export stock.location | PASS | PASS |
| Create, edit, reload, filter and export project.milestone | PASS | PASS |
| Create, edit, reload, filter and export hr.applicant | PASS | PASS |
| Create, edit, reload, filter and export project.task | PASS | PASS |
| sale.order draft and reference update | PASS | PASS |
| purchase.order draft and reference update | PASS | PASS |
| Site Notes save and duplicate prevention | PASS | PASS |
| Site Notes reject empty typed note | PASS | PASS |
| Watches create, list and stop | PASS | PASS |
| Jobs load type and input choices | PASS | PASS |
| Deny public writes to messages, audit, employees and journals | PASS | PASS |
| Print HTML sale.action_report_saleorder | PASS | PASS |
| Print HTML purchase.report_purchase_quotation | PASS | PASS |
| tile 0 | PASS | PASS |
| tile 1 | PASS | PASS |
| tile 2 | PASS | PASS |
| tile 3 | PASS | PASS |
| tile 4 | PASS | PASS |
| tile 5 | PASS | PASS |
| tile 6 | PASS | PASS |
| tile 7 | PASS | PASS |
| tile 8 | PASS | PASS |
| tile 9 | PASS | PASS |
| tile 10 | PASS | PASS |
| tile 11 | PASS | PASS |
| tile 12 | PASS | PASS |
| tile 13 | PASS | PASS |
| tile 14 | PASS | PASS |
| tile 15 | PASS | PASS |
| New job | PASS | PASS |
| KPI 0 | PASS | PASS |
| KPI 1 | PASS | PASS |
| KPI 2 | PASS | PASS |
| KPI 3 | PASS | PASS |
| KPI 4 | PASS | PASS |
| KPI 5 | PASS | PASS |
| KPI 6 | PASS | PASS |
| KPI 7 | PASS | PASS |
| KPI 8 | PASS | PASS |
| KPI 9 | PASS | PASS |
| KPI 10 | PASS | PASS |
| KPI 11 | PASS | PASS |
| KPI 12 | PASS | PASS |
| KPI 13 | PASS | PASS |
| KPI 14 | PASS | PASS |
| KPI 15 | PASS | PASS |
| KPI 16 | PASS | PASS |
| Chrome PDF sale.order | PASS | PASS |
| Chrome PDF purchase.order | PASS | PASS |

Tile and KPI numbers are zero-based display positions. A tile pass means the home screen changed to a rendered destination. A KPI pass means a drill-down or dialog opened.

## Portal

Restricted account, no customer grants. Checked HTTP 200, destination, language, direction, nonempty body and page exceptions. The temporary user was revoked.

| Page | English | Arabic |
| --- | --- | --- |
| /my | PASS | PASS |
| /my/account | PASS | PASS |
| /my/security | PASS | PASS |
| /my/jakh/projects | PASS | PASS |
| /my/jakh/court | PASS | PASS |
| /my/jakh/supply | PASS | PASS |
| /my/jakh/subcontracts | PASS | PASS |
| /my/jakh/inspections | PASS | PASS |
| /my/jakh/transmittals | PASS | PASS |
| /my/invoices | PASS | PASS |
| /my/purchase | PASS | PASS |
| /my/orders | PASS | PASS |
| /my/quotes | PASS | PASS |
| /my/tasks | PASS | PASS |
| /my/projects | PASS | PASS |

## Documentation

Checked the selected heading and nonempty workflow steps after the index loaded.

| Article | المقالة | EN | AR |
| --- | --- | --- | --- |
| Workspace, navigation and personal work | مساحة العمل والتنقل والعمل الشخصي | PASS | PASS |
| Opportunities, tenders and clarifications | الفرص والمناقصات والاستيضاحات | PASS | PASS |
| BOQ intake, estimating and award handover | استيراد جدول الكميات والتسعير وتسليم الترسية | PASS | PASS |
| Projects, WBS and budget control | المشاريع وهيكل تجزئة العمل وضبط الميزانية | PASS | PASS |
| Schedules, progress and earned value | الجداول الزمنية والتقدم والقيمة المكتسبة | PASS | PASS |
| Requisitions, purchasing and agreements | طلبات الشراء وأوامر الشراء والاتفاقيات | PASS | PASS |
| Stores, receipts, issues and material returns | المخازن والاستلام والصرف وإرجاع المواد | PASS | PASS |
| Freight, landed cost and overhead allocation | الشحن والتكلفة الإضافية وتوزيع المصاريف | PASS | PASS |
| Subcontract services, certificates and corrections | خدمات المقاولين والمستخلصات والتصحيحات | PASS | PASS |
| Client contracts, measurement and cash documents | عقود العملاء والقياس والمستندات النقدية | PASS | PASS |
| Changes, claims, revisions and guarantees | التغييرات والمطالبات والمراجعات والضمانات | PASS | PASS |
| Contract administration and external portals | إدارة العقود والبوابات الخارجية | PASS | PASS |
| Document control, site diaries, quality and HSE | ضبط المستندات ويوميات الموقع والجودة والسلامة | PASS | PASS |
| Plant register, rate cards and bookings | سجل الآليات وبطاقات الأسعار والحجوزات | PASS | PASS |
| Internal hire, idle time, fuel and recovery | التأجير الداخلي والتوقف والوقود والاسترداد | PASS | PASS |
| Transfers, returnable items and write-downs | النقل والعهد القابلة للإرجاع والتخفيض الدوري | PASS | PASS |
| Hired-in equipment and off-hire | المعدات المستأجرة وإيقاف الاستئجار | PASS | PASS |
| Project setup, mobilisation and demobilisation | إعداد المشروع والتجهيز والإخلاء | PASS | PASS |
| Maintenance, meters, spares and fleet | الصيانة والعدادات وقطع الغيار والمركبات | PASS | PASS |
| Employees, skills, attendance and time off | الموظفون والمهارات والحضور والإجازات | PASS | PASS |
| Timesheets and labour cost acceptance | سجلات الوقت وقبول تكلفة العمالة | PASS | PASS |
| Expenses and reimbursements | المصروفات واسترداد النفقات | PASS | PASS |
| Training, induction and renewals | التدريب والتعريف بالموقع والتجديدات | PASS | PASS |
| Invoices, bills, journals, payments and reconciliation | الفواتير واليوميات والمدفوعات والمطابقة | PASS | PASS |
| Fixed assets and depreciation | الأصول الثابتة والإهلاك | PASS | PASS |
| Cash forecasts and classification policy | التوقعات النقدية وسياسة التصنيف | PASS | PASS |
| Reports, dashboards, WIP and month-end packs | التقارير واللوحات والأعمال تحت التنفيذ وحزم نهاية الشهر | PASS | PASS |
| Approvals, delegation and locked records | الموافقات والتفويض والسجلات المقفلة | PASS | PASS |
| Integration inbox, P6 and Jisr sources | صندوق التكامل ومصادر P6 وجسر | PASS | PASS |
| Discuss, calendar, tasks and meeting records | المناقشات والتقويم والمهام وسجلات الاجتماعات | PASS | PASS |
| Users, designations, companies and access | المستخدمون والوظائف والشركات والصلاحيات | PASS | PASS |
| Studio: forms, screens, reports and bounded automation | الاستوديو: النماذج والشاشات والتقارير والأتمتة المضبوطة | PASS | PASS |
| AI reviews, consent and connection grants | مراجعات الذكاء الاصطناعي والموافقة والمنح | PASS | PASS |
| Implementation workbooks, imports and exports | ملفات التهيئة والاستيراد والتصدير | PASS | PASS |
| Configuration, service logs and production readiness | الإعدادات وسجلات الخدمات والجاهزية الإنتاجية | PASS | PASS |
| Products, categories and units | المنتجات والفئات والوحدات | PASS | PASS |
| Quotations, sales orders and document templates | عروض الأسعار وأوامر البيع وقوالب المستندات | PASS | PASS |
| Cost forecasts, thresholds and exceptions | توقعات التكلفة والحدود والاستثناءات | PASS | PASS |
| Reading any screen, tab, field or report | فهم أي شاشة أو تبويب أو حقل أو تقرير | PASS | PASS |
| Project overview, forecast explanations and billing journey | نظرة المشروع وتفسير التوقعات ومسار الفوترة | PASS | PASS |
| Finance WIP policies and adjustment drafts | سياسات المالية للأعمال تحت التنفيذ ومسودات التعديل | PASS | PASS |
| PDF evidence and guided estimate intake | أدلة PDF والاستيراد الموجّه للتقدير | PASS | PASS |
| Material budget basis, serial tracking and installation | أساس موازنة المواد وتتبع الأرقام التسلسلية والتركيب | PASS | PASS |
