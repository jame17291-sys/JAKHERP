# Search filters and grouping 1

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Server-side queries using synthetic data. A pass means the domain or grouping executed. It does not establish that every matching business record was returned. Date fields use monthly grouping or December 2026 bounds. Context-dependent filters used the synthetic user. OPEN includes property groupings without configured properties and expressions that could not be resolved.

| Model / filter / action | English label | Arabic label | EN | AR |
| --- | --- | --- | --- | --- |
| account.account / accounttype / 339 | Account Type | نوع الحساب | PASS group | PASS group |
| account.account / activities_overdue / 339 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.account / activities_today / 339 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.account / activities_upcoming_all / 339 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.account / assetsacc / 339 | Assets | أصول | PASS filter | PASS filter |
| account.account / equityacc / 339 | Equity | رأس المال | PASS filter | PASS filter |
| account.account / expensesacc / 339 | Expenses | النفقات | PASS filter | PASS filter |
| account.account / filter_activities_my / 339 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.account / inactiveacc / 339 | Inactive Accounts | الحسابات غير النشطة | PASS filter | PASS filter |
| account.account / incomeacc / 339 | Income | الدخل | PASS filter | PASS filter |
| account.account / liabilityacc / 339 | Liability | التزام | PASS filter | PASS filter |
| account.account / payableacc / 339 | Payable | الدائن | PASS filter | PASS filter |
| account.account / receivableacc / 339 | Receivable | المدين | PASS filter | PASS filter |
| account.account / type_asset_fixed / 339 | Fixed Assets | أصول ثابتة | PASS filter | PASS filter |
| account.account / type_expense / 339 | Frequent Expenses | النفقات المتكررة | PASS filter | PASS filter |
| account.account / type_expense_direct_cost / 339 | Cost of revenue | تكلفة الإيرادات | PASS filter | PASS filter |
| account.account / used / 339 | Account with Entries | حساب مع قيود | PASS filter | PASS filter |
| account.analytic.line / account_id / 356 |  |  | PASS group | PASS group |
| account.analytic.line / account_id / 898 |  |  | PASS group | PASS group |
| account.analytic.line / billable / 356 | Billable | قابل للفوترة | PASS filter | PASS filter |
| account.analytic.line / billable / 673 | Billable | قابل للفوترة | PASS filter | PASS filter |
| account.analytic.line / billable / 676 | Billable | قابل للفوترة | PASS filter | PASS filter |
| account.analytic.line / category / 356 | Category | الفئة | PASS group | PASS group |
| account.analytic.line / category / 898 | Category | Category | PASS group | PASS group |
| account.analytic.line / fiscal_date / 356 | From last fiscal year | من آخر سنة مالية | PASS filter | PASS filter |
| account.analytic.line / fiscal_date / 898 | From last fiscal year | من آخر سنة مالية | PASS filter | PASS filter |
| account.analytic.line / group_by_financial_account / 356 | Financial Account | الحساب المالي | PASS group | PASS group |
| account.analytic.line / group_by_financial_account / 898 | Financial Account | الحساب المالي | PASS group | PASS group |
| account.analytic.line / group_date / 356 | Date | التاريخ | PASS group | PASS group |
| account.analytic.line / group_date / 673 | Date | التاريخ | PASS group | PASS group |
| account.analytic.line / group_date / 676 | Date | التاريخ | PASS group | PASS group |
| account.analytic.line / group_date / 898 | Date | التاريخ | PASS group | PASS group |
| account.analytic.line / groupby_billable_type / 356 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| account.analytic.line / groupby_billable_type / 673 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| account.analytic.line / groupby_billable_type / 676 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| account.analytic.line / groupby_billable_type / 898 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| account.analytic.line / groupby_employee / 356 | Employee | الموظف | PASS filter | PASS filter |
| account.analytic.line / groupby_employee / 676 | Employee | الموظف | PASS filter | PASS filter |
| account.analytic.line / groupby_jakh_wbs / 356 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| account.analytic.line / groupby_jakh_wbs / 673 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| account.analytic.line / groupby_jakh_wbs / 676 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| account.analytic.line / groupby_jakh_wbs / 898 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| account.analytic.line / groupby_project / 356 | Project | المشروع | PASS filter | PASS filter |
| account.analytic.line / groupby_project / 673 | Project | المشروع | PASS filter | PASS filter |
| account.analytic.line / groupby_project / 676 | Project | المشروع | PASS filter | PASS filter |
| account.analytic.line / groupby_project / 898 | Project | المشروع | PASS filter | PASS filter |
| account.analytic.line / groupby_sale_order_item / 356 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| account.analytic.line / groupby_sale_order_item / 673 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| account.analytic.line / groupby_sale_order_item / 676 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| account.analytic.line / groupby_task / 356 | Task | المهمة | PASS filter | PASS filter |
| account.analytic.line / groupby_task / 673 | Task | المهمة | PASS filter | PASS filter |
| account.analytic.line / groupby_task / 676 | Task | المهمة | PASS filter | PASS filter |
| account.analytic.line / groupby_task / 898 | Task | المهمة | PASS filter | PASS filter |
| account.analytic.line / last_365_days / 356 | For the Last 365 Days | خلال آخر 365 يوم | PASS filter | PASS filter |
| account.analytic.line / last_365_days / 898 | For the Last 365 Days | خلال آخر 365 يوم | PASS filter | PASS filter |
| account.analytic.line / mine / 356 | Mine | Mine | PASS filter | PASS filter |
| account.analytic.line / mine / 676 | My Timesheets | جداولي الزمنية | PASS filter | PASS filter |
| account.analytic.line / month / 356 | Date | التاريخ | PASS month | PASS month |
| account.analytic.line / month / 673 | Date | التاريخ | PASS month | PASS month |
| account.analytic.line / month / 676 | Date | التاريخ | PASS month | PASS month |
| account.analytic.line / month / 898 | Date | التاريخ | PASS month | PASS month |
| account.analytic.line / my_projects_and_tasks / 356 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| account.analytic.line / my_projects_and_tasks / 673 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| account.analytic.line / my_projects_and_tasks / 676 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| account.analytic.line / my_projects_and_tasks / 898 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| account.analytic.line / non_billable / 356 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| account.analytic.line / non_billable / 673 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| account.analytic.line / non_billable / 676 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| account.analytic.line / partner / 356 | Partner | الشريك | PASS group | PASS group |
| account.analytic.line / partner / 898 | Partner | الشريك | PASS group | PASS group |
| account.analytic.line / product / 356 | Product | المنتج | PASS group | PASS group |
| account.analytic.line / product / 898 | Product | المنتج | PASS group | PASS group |
| account.analytic.line / profit_loss_accounts / 356 | P&L Accounts | حسابات الربح والخسارة | PASS filter | PASS filter |
| account.bank.statement.line / bank / 346 | Bank | البنك | PASS filter | PASS filter |
| account.bank.statement.line / cash / 346 | Cash | نقدي | PASS filter | PASS filter |
| account.bank.statement.line / cash_in / 346 | Cash In | Cash In | PASS filter | PASS filter |
| account.bank.statement.line / cash_out / 346 | Cash Out | Cash Out | PASS filter | PASS filter |
| account.bank.statement.line / credit / 346 | Credit | الدائن | PASS filter | PASS filter |
| account.bank.statement.line / date / 346 | Date | التاريخ | PASS month | PASS month |
| account.bank.statement.line / group_by_company_id / 346 | Company | الشركة | PASS group | PASS group |
| account.bank.statement.line / group_by_currency_id / 346 | Currency | العملة | PASS group | PASS group |
| account.bank.statement.line / group_by_date / 346 | Date | التاريخ | PASS group | PASS group |
| account.bank.statement.line / group_by_journal / 346 | Journal | دفتر اليومية | PASS group | PASS group |
| account.bank.statement.line / last_12_months / 346 | Last 12 Months | Last 12 Months | PASS filter | PASS filter |
| account.fiscal.position / active / 364 | Archived | مؤرشف | PASS filter | PASS filter |
| account.fiscal.position / domestic / 364 | Domestic | محلي | PASS filter | PASS filter |
| account.invoice.report / category_product / 358 | Product Category | فئة المنتج | PASS group | PASS group |
| account.invoice.report / creditnote / 358 | Credit Notes | إشعارات دائنة | PASS filter | PASS filter |
| account.invoice.report / current / 358 | Invoiced | مفوتر | PASS filter | PASS filter |
| account.invoice.report / customer / 358 | Customers | العملاء | PASS filter | PASS filter |
| account.invoice.report / duemonth / 358 | Due Date | تاريخ الاستحقاق | PASS group | PASS group |
| account.invoice.report / filter_invoice_date / 358 |  |  | PASS month | PASS month |
| account.invoice.report / group_by_invoice_date_week / 358 | Date | التاريخ | PASS group | PASS group |
| account.invoice.report / invoice / 358 | Invoices | فواتير العملاء | PASS filter | PASS filter |
| account.invoice.report / invoice_date / 358 | Date | التاريخ | PASS group | PASS group |
| account.invoice.report / invoice_date_due / 358 |  |  | PASS month | PASS month |
| account.invoice.report / my_invoice / 358 | My Invoices | فواتيري | PASS filter | PASS filter |
| account.invoice.report / partner_id / 358 | Partner | الشريك | PASS group | PASS group |
| account.invoice.report / sales_channel / 358 | Sales Team | فريق المبيعات | PASS group | PASS group |
| account.invoice.report / source_id / 358 | Source | المصدر | PASS group | PASS group |
| account.invoice.report / status / 358 | Status | الحالة | PASS group | PASS group |
| account.invoice.report / supplier / 358 | Vendors | الموردين | PASS filter | PASS filter |
| account.invoice.report / toinvoice / 358 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| account.invoice.report / user / 358 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| account.journal / dashboard / 341 | Favorites | المفضلات | PASS filter | PASS filter |
| account.journal / dashboard / 367 | Favorites | المفضلات | PASS filter | PASS filter |
| account.journal / inactive / 341 | Archived | مؤرشف | PASS filter | PASS filter |
| account.journal / inactive / 367 | Archived | مؤرشف | PASS filter | PASS filter |
| account.journal / liquidity / 341 | Liquidity | السيولة | PASS filter | PASS filter |
| account.journal / liquidity / 367 | Liquidity | السيولة | PASS filter | PASS filter |
| account.journal / miscellaneous / 341 | Miscellaneous | متفرقات | PASS filter | PASS filter |
| account.journal / miscellaneous / 367 | Miscellaneous | متفرقات | PASS filter | PASS filter |
| account.journal / purchases / 341 | Purchases | المشتريات | PASS filter | PASS filter |
| account.journal / purchases / 367 | Purchases | المشتريات | PASS filter | PASS filter |
| account.journal / sales / 341 | Sales | المبيعات | PASS filter | PASS filter |
| account.journal / sales / 367 | Sales | المبيعات | PASS filter | PASS filter |
| account.move / accounting_date / 326 | Accounting Date | تاريخ المحاسبة | PASS group | PASS group |
| account.move / accounting_date / 327 | Accounting Date | تاريخ المحاسبة | PASS group | PASS group |
| account.move / accounting_date / 329 | Accounting Date | تاريخ المحاسبة | PASS group | PASS group |
| account.move / accounting_date / 330 | Accounting Date | تاريخ المحاسبة | PASS group | PASS group |
| account.move / activities_overdue / 326 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.move / activities_overdue / 327 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.move / activities_overdue / 329 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.move / activities_overdue / 330 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.move / activities_today / 326 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.move / activities_today / 327 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.move / activities_today / 329 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.move / activities_today / 330 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.move / activities_upcoming_all / 326 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.move / activities_upcoming_all / 327 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.move / activities_upcoming_all / 329 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.move / activities_upcoming_all / 330 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.move / bankoperations / 323 | Bank | البنك | PASS filter | PASS filter |
| account.move / by_date / 323 | Date | التاريخ | PASS filter | PASS filter |
| account.move / by_invoice_date / 323 | Invoice Date | تاريخ الفاتورة | PASS filter | PASS filter |
| account.move / cancel / 326 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| account.move / cancel / 327 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| account.move / cancel / 329 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| account.move / cancel / 330 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| account.move / cashoperations / 323 | Cash | نقدي | PASS filter | PASS filter |
| account.move / credit / 323 | Credit | الدائن | PASS filter | PASS filter |
| account.move / date / 323 | Date | التاريخ | PASS month | PASS month |
| account.move / date / 326 | Accounting Date | تاريخ المحاسبة | PASS month | PASS month |
| account.move / date / 327 | Accounting Date | تاريخ المحاسبة | PASS month | PASS month |
| account.move / date / 329 | Accounting Date | تاريخ المحاسبة | PASS month | PASS month |
| account.move / date / 330 | Accounting Date | تاريخ المحاسبة | PASS month | PASS month |
| account.move / debit_note_filter / 323 | Debit Note | إشعار مدين | PASS filter | PASS filter |
| account.move / debit_note_filter / 326 | Debit Notes | إشعارات مدينة | PASS filter | PASS filter |
| account.move / debit_note_filter / 327 | Debit Notes | إشعارات مدينة | PASS filter | PASS filter |
| account.move / debit_note_filter / 329 | Debit Notes | إشعارات مدينة | PASS filter | PASS filter |
| account.move / debit_note_filter / 330 | Debit Notes | إشعارات مدينة | PASS filter | PASS filter |
| account.move / draft / 326 | Draft | مسودة | PASS filter | PASS filter |
| account.move / draft / 327 | Draft | مسودة | PASS filter | PASS filter |
| account.move / draft / 329 | Draft | مسودة | PASS filter | PASS filter |
| account.move / draft / 330 | Draft | مسودة | PASS filter | PASS filter |
| account.move / due_date / 326 | Due Date | تاريخ الاستحقاق | PASS month | PASS month |
| account.move / due_date / 327 | Due Date | تاريخ الاستحقاق | PASS month | PASS month |
| account.move / due_date / 329 | Due Date | تاريخ الاستحقاق | PASS month | PASS month |
| account.move / due_date / 330 | Due Date | تاريخ الاستحقاق | PASS month | PASS month |
| account.move / duedate / 326 | Due Date | تاريخ الاستحقاق | PASS group | PASS group |
| account.move / duedate / 327 | Due Date | تاريخ الاستحقاق | PASS group | PASS group |
| account.move / duedate / 329 | Due Date | تاريخ الاستحقاق | PASS group | PASS group |
| account.move / duedate / 330 | Due Date | تاريخ الاستحقاق | PASS group | PASS group |
| account.move / expenses_to_post / 326 | Expenses to post | Expenses to post | PASS filter | PASS filter |
| account.move / expenses_to_post / 327 | Expenses to post | Expenses to post | PASS filter | PASS filter |
| account.move / expenses_to_post / 329 | Expenses to post | Expenses to post | PASS filter | PASS filter |
| account.move / expenses_to_post / 330 | Expenses to post | Expenses to post | PASS filter | PASS filter |
| account.move / filter_activities_my / 326 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.move / filter_activities_my / 327 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.move / filter_activities_my / 329 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.move / filter_activities_my / 330 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.move / group_by_sequence_prefix / 326 | Sequence Prefix | بادئة التسلسل | PASS group | PASS group |
| account.move / group_by_sequence_prefix / 327 | Sequence Prefix | بادئة التسلسل | PASS group | PASS group |
| account.move / group_by_sequence_prefix / 329 | Sequence Prefix | بادئة التسلسل | PASS group | PASS group |
| account.move / group_by_sequence_prefix / 330 | Sequence Prefix | بادئة التسلسل | PASS group | PASS group |
| account.move / groupy_by_journal / 326 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move / groupy_by_journal / 327 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move / groupy_by_journal / 329 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move / groupy_by_journal / 330 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move / in_invoice / 329 | Bills | الفواتير | PASS filter | PASS filter |
| account.move / in_invoice / 330 | Bills | الفواتير | PASS filter | PASS filter |
| account.move / in_payment / 326 | In payment | قيد الدفع | PASS filter | PASS filter |
| account.move / in_payment / 327 | In payment | قيد الدفع | PASS filter | PASS filter |
| account.move / in_payment / 329 | In payment | قيد الدفع | PASS filter | PASS filter |
| account.move / in_payment / 330 | In payment | قيد الدفع | PASS filter | PASS filter |
| account.move / in_receipt / 329 | Receipt | الإيصال | PASS filter | PASS filter |
| account.move / in_receipt / 330 | Receipt | الإيصال | PASS filter | PASS filter |
| account.move / in_refund / 329 | Refunds | الاستردادات | PASS filter | PASS filter |
| account.move / in_refund / 330 | Refunds | الاستردادات | PASS filter | PASS filter |
| account.move / invoice_date / 323 | Invoice Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move / invoice_date / 326 | Invoice Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move / invoice_date / 327 | Invoice Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move / invoice_date / 329 | Bill Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move / invoice_date / 330 | Bill Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move / invoicedate / 326 | Invoice Date | تاريخ الفاتورة | PASS group | PASS group |
| account.move / invoicedate / 327 | Invoice Date | تاريخ الفاتورة | PASS group | PASS group |
| account.move / invoicedate / 329 | Bill Date | تاريخ الفاتورة | PASS group | PASS group |
| account.move / invoicedate / 330 | Bill Date | تاريخ الفاتورة | PASS group | PASS group |
| account.move / journal / 323 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move / late / 326 | Overdue | متأخر | PASS filter | PASS filter |
| account.move / late / 327 | Overdue | متأخر | PASS filter | PASS filter |
| account.move / late / 329 | Overdue | متأخر | PASS filter | PASS filter |
| account.move / late / 330 | Overdue | متأخر | PASS filter | PASS filter |
| account.move / misc_filter / 323 | Miscellaneous | متفرقات | PASS filter | PASS filter |
| account.move / myinvoices / 326 |  |  | PASS filter | PASS filter |
| account.move / myinvoices / 327 |  |  | PASS filter | PASS filter |
| account.move / no_auto_post / 323 | Manual | يدوي | PASS filter | PASS filter |
| account.move / not_sent / 326 | Not Sent | لم يتم الإرسال | PASS filter | PASS filter |
| account.move / not_sent / 327 | Not Sent | لم يتم الإرسال | PASS filter | PASS filter |
| account.move / not_sent / 329 | Not Sent | لم يتم الإرسال | PASS filter | PASS filter |
| account.move / not_sent / 330 | Not Sent | لم يتم الإرسال | PASS filter | PASS filter |
| account.move / open / 326 | To pay | للدفع | PASS filter | PASS filter |
| account.move / open / 327 | To pay | للدفع | PASS filter | PASS filter |
| account.move / open / 329 | To pay | للدفع | PASS filter | PASS filter |
| account.move / open / 330 | To pay | للدفع | PASS filter | PASS filter |
| account.move / out_invoice / 326 | Invoices | فواتير العملاء | PASS filter | PASS filter |
| account.move / out_invoice / 327 | Invoices | فواتير العملاء | PASS filter | PASS filter |
| account.move / out_receipt / 326 | Receipts | الإيصالات | PASS filter | PASS filter |
| account.move / out_receipt / 327 | Receipts | الإيصالات | PASS filter | PASS filter |
| account.move / out_refund / 326 | Credit Notes | إشعارات دائنة | PASS filter | PASS filter |
| account.move / out_refund / 327 | Credit Notes | إشعارات دائنة | PASS filter | PASS filter |
| account.move / partner / 323 | Partner | الشريك | PASS filter | PASS filter |
| account.move / partner / 326 | Partner | الشريك | PASS group | PASS group |
| account.move / partner / 327 | Partner | الشريك | PASS group | PASS group |
| account.move / partner / 329 | Partner | الشريك | PASS group | PASS group |
| account.move / partner / 330 | Partner | الشريك | PASS group | PASS group |
| account.move / posted / 323 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move / posted / 326 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move / posted / 327 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move / posted / 329 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move / posted / 330 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move / preferred_payment_method / 323 | Payment Method | طريقة الدفع | PASS group | PASS group |
| account.move / preferred_payment_method_line / 326 | Payment Method | طريقة الدفع | PASS group | PASS group |
| account.move / preferred_payment_method_line / 327 | Payment Method | طريقة الدفع | PASS group | PASS group |
| account.move / preferred_payment_method_line / 329 | Payment Method | طريقة الدفع | PASS group | PASS group |
| account.move / preferred_payment_method_line / 330 | Payment Method | طريقة الدفع | PASS group | PASS group |
| account.move / purchases / 323 | Purchases | المشتريات | PASS filter | PASS filter |
| account.move / reversed / 323 | Reversed | معكوس | PASS filter | PASS filter |
| account.move / sales / 323 | Sales | المبيعات | PASS filter | PASS filter |
| account.move / sales_channel / 326 | Sales Team | فريق المبيعات | PASS filter | PASS filter |
| account.move / sales_channel / 327 | Sales Team | فريق المبيعات | PASS filter | PASS filter |
| account.move / sales_channel / 329 | Sales Team | فريق المبيعات | PASS filter | PASS filter |
| account.move / sales_channel / 330 | Sales Team | فريق المبيعات | PASS filter | PASS filter |
| account.move / salesperson / 326 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| account.move / salesperson / 327 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| account.move / status / 323 | Status | الحالة | PASS filter | PASS filter |
| account.move / status / 326 | Status | الحالة | PASS group | PASS group |
| account.move / status / 327 | Status | الحالة | PASS group | PASS group |
| account.move / status / 329 | Status | الحالة | PASS group | PASS group |
| account.move / status / 330 | Status | الحالة | PASS group | PASS group |
| account.move / to_check / 326 | To Review | بانتظار المراجعة | PASS filter | PASS filter |
| account.move / to_check / 327 | To Review | بانتظار المراجعة | PASS filter | PASS filter |
| account.move / to_check / 329 | To Review | بانتظار المراجعة | PASS filter | PASS filter |
| account.move / to_check / 330 | To Review | بانتظار المراجعة | PASS filter | PASS filter |
| account.move / unposted / 323 | Unposted | غير مُرحل | PASS filter | PASS filter |
| account.move.line / account_with_children / 322 | Account (with children) | الحساب (مع الحسابات التابعة) | PASS filter | PASS filter |
| account.move.line / analytic_accounts / 322 | Analytic Accounts | الحسابات التحليلية | PASS filter | PASS filter |
| account.move.line / bank / 322 | Bank | البنك | PASS filter | PASS filter |
| account.move.line / cash / 322 | Cash | نقدي | PASS filter | PASS filter |
| account.move.line / credit / 322 | Credit | الدائن | PASS filter | PASS filter |
| account.move.line / date / 322 | Date | التاريخ | PASS month | PASS month |
| account.move.line / date_before / 322 | Report Dates | تواريخ التقرير | PASS filter | PASS filter |
| account.move.line / date_between / 322 | Report Dates | تواريخ التقرير | PASS filter | PASS filter |
| account.move.line / debit_note_filter / 322 | Debit Note | إشعار مدين | PASS filter | PASS filter |
| account.move.line / group_by_account / 322 | Account | الحساب | PASS filter | PASS filter |
| account.move.line / group_by_matching / 322 | Matching | مطابقة | PASS filter | PASS filter |
| account.move.line / group_by_move / 322 | Journal Entry | قيد اليومية | PASS filter | PASS filter |
| account.move.line / group_by_partner / 322 | Partner | الشريك | PASS filter | PASS filter |
| account.move.line / group_by_tax_tags / 322 | Tax Grid | شبكة الضريبة | PASS filter | PASS filter |
| account.move.line / group_by_taxes / 322 | Taxes | الضرائب | PASS filter | PASS filter |
| account.move.line / groupby_date / 322 | Date | التاريخ | PASS filter | PASS filter |
| account.move.line / groupby_invoice_date / 322 | Invoice Date | تاريخ الفاتورة | PASS filter | PASS filter |
| account.move.line / invoice_date / 322 | Invoice Date | تاريخ الفاتورة | PASS month | PASS month |
| account.move.line / journal / 322 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.move.line / journal_ids / 322 | Journals | دفاتر اليومية | PASS filter | PASS filter |
| account.move.line / misc_filter / 322 | Miscellaneous | متفرقات | PASS filter | PASS filter |
| account.move.line / no_st_line_id / 322 | No Bank Transaction | لا توجد معاملة بنكية | PASS filter | PASS filter |
| account.move.line / non_trade_payable / 322 | Non Trade Payable | حساب الدائنين غير التجاري | PASS filter | PASS filter |
| account.move.line / non_trade_receivable / 322 | Non Trade Receivable | حساب المدينين غير التجاري | PASS filter | PASS filter |
| account.move.line / pl_accounts / 322 | P&L Accounts | حسابات الربح والخسارة | PASS filter | PASS filter |
| account.move.line / posted / 322 | Posted | مُرحّل | PASS filter | PASS filter |
| account.move.line / purchases / 322 | Purchases | المشتريات | PASS filter | PASS filter |
| account.move.line / reconcilable_account / 322 | Unreconciled | غير المسواة | PASS filter | PASS filter |
| account.move.line / sales / 322 | Sales | المبيعات | PASS filter | PASS filter |
| account.move.line / to_check / 322 | To Review | بانتظار المراجعة | PASS filter | PASS filter |
| account.move.line / trade_payable / 322 | Payable | الدائن | PASS filter | PASS filter |
| account.move.line / trade_receivable / 322 | Receivable | المدين | PASS filter | PASS filter |
| account.move.line / unposted / 322 | Unposted | غير مُرحل | PASS filter | PASS filter |
| account.move.line / unreconciled / 322 | With residual | مع متبقي | PASS filter | PASS filter |
| account.payment / activities_overdue / 299 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.payment / activities_overdue / 300 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| account.payment / activities_today / 299 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.payment / activities_today / 300 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| account.payment / activities_upcoming_all / 299 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.payment / activities_upcoming_all / 300 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| account.payment / date / 299 | Payment Date | تاريخ الدفع | PASS month | PASS month |
| account.payment / date / 300 | Payment Date | تاريخ الدفع | PASS month | PASS month |
| account.payment / filter_activities_my / 299 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.payment / filter_activities_my / 300 | My Activities | أنشطتي | PASS filter | PASS filter |
| account.payment / groupby_date / 299 | Payment Date | تاريخ الدفع | PASS filter | PASS filter |
| account.payment / groupby_date / 300 | Payment Date | تاريخ الدفع | PASS filter | PASS filter |
| account.payment / inbound_filter / 299 | Customer Payments | مدفوعات العميل | PASS filter | PASS filter |
| account.payment / inbound_filter / 300 | Customer Payments | مدفوعات العميل | PASS filter | PASS filter |
| account.payment / journal / 299 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.payment / journal / 300 | Journal | دفتر اليومية | PASS filter | PASS filter |
| account.payment / outbound_filter / 299 | Vendor Payments | مدفوعات الموردين | PASS filter | PASS filter |
| account.payment / outbound_filter / 300 | Vendor Payments | مدفوعات الموردين | PASS filter | PASS filter |
| account.payment / outstanding / 299 | Outstanding | Outstanding | PASS filter | PASS filter |
| account.payment / outstanding / 300 | Outstanding | Outstanding | PASS filter | PASS filter |
| account.payment / partner / 299 | Partner | الشريك | PASS filter | PASS filter |
| account.payment / partner / 300 | Partner | الشريك | PASS filter | PASS filter |
| account.payment / paymentmethodline / 299 | Payment Method Line | بند طريقة الدفع | PASS filter | PASS filter |
| account.payment / paymentmethodline / 300 | Payment Method Line | بند طريقة الدفع | PASS filter | PASS filter |
| account.payment / state / 299 | Status | الحالة | PASS filter | PASS filter |
| account.payment / state / 300 | Status | الحالة | PASS filter | PASS filter |
| account.payment / state_draft / 299 | Draft | مسودة | PASS filter | PASS filter |
| account.payment / state_draft / 300 | Draft | مسودة | PASS filter | PASS filter |
| account.payment / state_paid / 299 | Paid | مدفوع | PASS filter | PASS filter |
| account.payment / state_paid / 300 | Paid | مدفوع | PASS filter | PASS filter |
| account.payment / state_rejected / 299 | Rejected | تم الرفض | PASS filter | PASS filter |
| account.payment / state_rejected / 300 | Rejected | تم الرفض | PASS filter | PASS filter |
| account.payment.term / archived / 351 | Archived | مؤرشف | PASS filter | PASS filter |
| account.tax / active / 349 | Active | نشط | PASS filter | PASS filter |
| account.tax / domestictax / 349 | Domestic | محلي | PASS filter | PASS filter |
| account.tax / goods / 349 | Goods | البضائع | PASS filter | PASS filter |
| account.tax / groupfp / 349 | Fiscal Position | الوضع المالي | PASS filter | PASS filter |
| account.tax / inactive / 349 | Inactive | غير نشط | PASS filter | PASS filter |
| account.tax / is_withholding_tax / 349 | Withholding | Withholding | PASS filter | PASS filter |
| account.tax / purchase / 349 | Purchase | الشراء | PASS filter | PASS filter |
| account.tax / sale / 349 | Sale | بيع | PASS filter | PASS filter |
| account.tax / service / 349 | Services | الخدمات | PASS filter | PASS filter |
| account.tax / tax_scope / 349 | Tax Scope | نطاق الضريبة | PASS filter | PASS filter |
| account.tax / type_tax_use / 349 | Tax Type | نوع الضريبة | PASS filter | PASS filter |
| calendar.alarm / group_by_alarm_type / 180 | Type | النوع | PASS group | PASS group |
| calendar.event / activities_overdue / 181 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| calendar.event / activities_today / 181 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| calendar.event / activities_upcoming_all / 181 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| calendar.event / busy / 181 | Busy | مشغول | PASS filter | PASS filter |
| calendar.event / confidential / 181 | Only Internal Users | فقط المستخدمين الداخليين | PASS filter | PASS filter |
| calendar.event / default / 181 | Default Privacy | الخصوصية الافتراضية | PASS filter | PASS filter |
| calendar.event / draft / 181 | Draft | Draft | PASS filter | PASS filter |
| calendar.event / filter_activities_my / 181 | My Activities | أنشطتي | PASS filter | PASS filter |
| calendar.event / filter_start_date / 181 | Date | التاريخ | PASS month | PASS month |
| calendar.event / free / 181 | Free | مجاني | PASS filter | PASS filter |
| calendar.event / group_by_start / 181 | Date | التاريخ | PASS filter | PASS filter |
| calendar.event / inactive / 181 | Archived | مؤرشف | PASS filter | PASS filter |
| calendar.event / mymeetings / 181 | My Meetings | اجتماعاتي | PASS filter | PASS filter |
| calendar.event / private / 181 | Private | خاص | PASS filter | PASS filter |
| calendar.event / public / 181 | Public | عام | PASS filter | PASS filter |
| calendar.event / recurrent / 181 | Recurrent | متكرر | PASS filter | PASS filter |
| calendar.event / responsible / 181 | Responsible | المسؤول | PASS filter | PASS filter |
| crm.activity.report / completion_date / 397 | Trailing 12 months | متأخر لمدة 12 شهراً | PASS filter | PASS filter |
| crm.activity.report / filter_date / 397 |  |  | PASS month | PASS month |
| crm.activity.report / group_by_activity_type / 397 | Activity | النشاط | PASS group | PASS group |
| crm.activity.report / group_by_author_id / 397 | Assigned To | مُسنَد إلى | PASS group | PASS group |
| crm.activity.report / group_by_completion_date / 397 | Completion Date | تاريخ الإكمال | PASS group | PASS group |
| crm.activity.report / group_by_date_closed / 397 | Closed Date | التاريخ المقفل | PASS group | PASS group |
| crm.activity.report / group_by_date_deadline / 397 | Expected Closing | إقفال متوقع | PASS group | PASS group |
| crm.activity.report / group_by_lead_date_creation / 397 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.activity.report / group_by_subtype / 397 | Type | النوع | PASS group | PASS group |
| crm.activity.report / group_by_user_id / 397 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.activity.report / inactive / 397 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.activity.report / lost / 397 | Lost | ضائع | PASS filter | PASS filter |
| crm.activity.report / saleschannel / 397 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.activity.report / stage / 397 | Stage | المرحلة | PASS group | PASS group |
| crm.activity.report / won / 397 | Won | تم الفوز بها | PASS filter | PASS filter |
| crm.lead / active_tenders / 894 | Active tenders | المناقصات الجارية | PASS filter | PASS filter |
| crm.lead / activities_overdue / 389 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| crm.lead / activities_overdue / 391 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| crm.lead / activities_overdue / 392 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| crm.lead / activities_today / 389 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| crm.lead / activities_today / 391 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| crm.lead / activities_today / 392 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| crm.lead / activities_upcoming_all / 389 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| crm.lead / activities_upcoming_all / 391 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| crm.lead / activities_upcoming_all / 392 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| crm.lead / assigned_to_me / 389 | My Activities | أنشطتي | PASS filter | PASS filter |
| crm.lead / assigned_to_me / 391 | My Opportunities | My Opportunities | PASS filter | PASS filter |
| crm.lead / assigned_to_me / 392 | My Opportunities | My Opportunities | PASS filter | PASS filter |
| crm.lead / city / 389 | City | المدينة | PASS group | PASS group |
| crm.lead / city / 391 | City | المدينة | PASS group | PASS group |
| crm.lead / city / 392 | City | المدينة | PASS group | PASS group |
| crm.lead / city / 399 | City | المدينة | PASS group | PASS group |
| crm.lead / city / 400 | City | المدينة | PASS group | PASS group |
| crm.lead / close_date / 391 | Closed Date | التاريخ المقفل | PASS month | PASS month |
| crm.lead / close_date / 392 | Closed Date | التاريخ المقفل | PASS month | PASS month |
| crm.lead / compaign / 389 | Campaign | الحملة | PASS filter | PASS filter |
| crm.lead / compaign / 391 | Campaign | الحملة | PASS filter | PASS filter |
| crm.lead / compaign / 392 | Campaign | الحملة | PASS filter | PASS filter |
| crm.lead / compaign / 399 | Campaign | الحملة | PASS filter | PASS filter |
| crm.lead / compaign / 400 | Campaign | الحملة | PASS filter | PASS filter |
| crm.lead / country / 389 | Country | الدولة | PASS group | PASS group |
| crm.lead / country / 391 | Country | الدولة | PASS group | PASS group |
| crm.lead / country / 392 | Country | الدولة | PASS group | PASS group |
| crm.lead / country / 399 | Country | الدولة | PASS group | PASS group |
| crm.lead / country / 400 | Country | الدولة | PASS group | PASS group |
| crm.lead / creation_date / 391 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| crm.lead / creation_date / 392 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| crm.lead / date_closed / 389 | Closed Date | التاريخ المقفل | PASS group | PASS group |
| crm.lead / date_closed / 391 | Closed Date | التاريخ المقفل | PASS group | PASS group |
