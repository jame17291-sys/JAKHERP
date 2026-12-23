# Search filters and grouping 7

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Server-side queries using synthetic data. A pass means the domain or grouping executed. It does not establish that every matching business record was returned. Date fields use monthly grouping or December 2026 bounds. Context-dependent filters used the synthetic user. OPEN includes property groupings without configured properties and expressions that could not be resolved.

| Model / filter / action | English label | Arabic label | EN | AR |
| --- | --- | --- | --- | --- |
| res.users / filter_share / 857 | Portal Users | مستخدمي البوابة | PASS filter | PASS filter |
| res.users / group_by_company / 67 | Company | الشركة | PASS group | PASS group |
| res.users / group_by_company / 857 | Company | الشركة | PASS group | PASS group |
| res.users / group_by_language / 67 | Language | Language | PASS group | PASS group |
| res.users / group_by_language / 857 | Language | Language | PASS group | PASS group |
| res.users / totp_disabled / 67 | Two-factor authentication Disabled | تم تعطيل المصادقة ثنائية العوامل | PASS filter | PASS filter |
| res.users / totp_disabled / 857 | Two-factor authentication Disabled | تم تعطيل المصادقة ثنائية العوامل | PASS filter | PASS filter |
| res.users / totp_enabled / 67 | Two-factor authentication Enabled | تم تشغيل المصادقة ثنائية العوامل | PASS filter | PASS filter |
| res.users / totp_enabled / 857 | Two-factor authentication Enabled | تم تشغيل المصادقة ثنائية العوامل | PASS filter | PASS filter |
| resource.calendar / groupby_company / 101 |  |  | PASS group | PASS group |
| resource.calendar / inactive / 101 | Archived | مؤرشف | PASS filter | PASS filter |
| resource.calendar / partial_working_schedules / 101 | Partial working schedules | جداول العمل الجزئي | PASS filter | PASS filter |
| resource.calendar.leaves / filter_date / 752 | Period | الفترة | PASS month | PASS month |
| resource.calendar.leaves / leave_month / 752 | Date | التاريخ | PASS filter | PASS filter |
| resource.calendar.leaves / resource / 752 | Resource | المورد | PASS filter | PASS filter |
| resource.calendar.leaves / work_entry / 752 | Time Type | Time Type | PASS group | PASS group |
| sale.order / activities_overdue / 797 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| sale.order / activities_overdue / 798 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| sale.order / activities_overdue / 799 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| sale.order / activities_today / 797 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| sale.order / activities_today / 798 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| sale.order / activities_today / 799 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| sale.order / activities_upcoming_all / 797 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| sale.order / activities_upcoming_all / 798 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| sale.order / activities_upcoming_all / 799 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| sale.order / customer / 797 | Customer | العميل | PASS group | PASS group |
| sale.order / customer / 798 | Customer | العميل | PASS group | PASS group |
| sale.order / customer / 799 | Customer | العميل | PASS group | PASS group |
| sale.order / draft / 798 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.order / draft / 799 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.order / expired / 798 | Expired | منتهي الصلاحية | PASS filter | PASS filter |
| sale.order / expired / 799 | Expired | منتهي الصلاحية | PASS filter | PASS filter |
| sale.order / filter_activities_my / 797 | My Activities | أنشطتي | PASS filter | PASS filter |
| sale.order / filter_activities_my / 798 | My Activities | أنشطتي | PASS filter | PASS filter |
| sale.order / filter_activities_my / 799 | My Activities | أنشطتي | PASS filter | PASS filter |
| sale.order / filter_create_date / 798 | Create Date | تاريخ الإنشاء | PASS month | PASS month |
| sale.order / filter_create_date / 799 | Create Date | تاريخ الإنشاء | PASS month | PASS month |
| sale.order / filter_not_cancelled / 798 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.order / filter_not_cancelled / 799 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.order / late_availability / 797 | Late Availability | التوافر المتأخر | PASS filter | PASS filter |
| sale.order / my_quotation / 798 | My Quotations | عروض أسعاري | PASS filter | PASS filter |
| sale.order / my_quotation / 799 | My Quotations | عروض أسعاري | PASS filter | PASS filter |
| sale.order / my_sale_orders_filter / 797 | My Orders | طلباتي | PASS filter | PASS filter |
| sale.order / order_date / 797 | Order Date | تاريخ الطلب | PASS month | PASS month |
| sale.order / order_month / 797 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.order / order_month / 798 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.order / order_month / 799 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.order / preferred_payment_method_line_groupby / 797 | Payment Method | طريقة الدفع | PASS group | PASS group |
| sale.order / preferred_payment_method_line_groupby / 798 | Payment Method | طريقة الدفع | PASS group | PASS group |
| sale.order / preferred_payment_method_line_groupby / 799 | Payment Method | طريقة الدفع | PASS group | PASS group |
| sale.order / sales / 797 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.order / sales / 798 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.order / sales / 799 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.order / salesperson / 797 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.order / salesperson / 798 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.order / salesperson / 799 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.order / to_confirm / 798 | To Confirm | To Confirm | PASS filter | PASS filter |
| sale.order / to_confirm / 799 | To Confirm | To Confirm | PASS filter | PASS filter |
| sale.order / to_fulfill / 797 | To Deliver | To Deliver | PASS filter | PASS filter |
| sale.order / to_fulfill / 798 | To Deliver | To Deliver | PASS filter | PASS filter |
| sale.order / to_fulfill / 799 | To Deliver | To Deliver | PASS filter | PASS filter |
| sale.order / to_invoice / 797 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.order / to_invoice / 798 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.order / to_invoice / 799 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.order / to_upsell / 797 | To Upsell | للارتقاء بالصفقة | PASS filter | PASS filter |
| sale.order / to_upsell / 798 | To Upsell | للارتقاء بالصفقة | PASS filter | PASS filter |
| sale.order / to_upsell / 799 | To Upsell | للارتقاء بالصفقة | PASS filter | PASS filter |
| sale.order.template / inactive / 821 | Archived | مؤرشف | PASS filter | PASS filter |
| sale.order.template / template_type / 821 | Type | Type | PASS group | PASS group |
| sale.order.template / template_type_quotation / 821 | Quotation Templates | قوالب عرض السعر | PASS filter | PASS filter |
| sale.order.template / template_type_section / 821 | Section Templates | Section Templates | PASS filter | PASS filter |
| sale.report / Category / 783 | Product Category | فئة المنتج | PASS group | PASS group |
| sale.report / Category / 784 | Product Category | فئة المنتج | PASS group | PASS group |
| sale.report / Category / 785 | Product Category | فئة المنتج | PASS group | PASS group |
| sale.report / Category / 786 | Product Category | فئة المنتج | PASS group | PASS group |
| sale.report / Category / 865 | Product Category | فئة المنتج | PASS group | PASS group |
| sale.report / Customer / 783 | Customer | العميل | PASS group | PASS group |
| sale.report / Customer / 784 | Customer | العميل | PASS group | PASS group |
| sale.report / Customer / 785 | Customer | العميل | PASS group | PASS group |
| sale.report / Customer / 786 | Customer | العميل | PASS group | PASS group |
| sale.report / Customer / 865 | Customer | العميل | PASS group | PASS group |
| sale.report / Project / 783 | Project | المشروع | PASS group | PASS group |
| sale.report / Project / 784 | Project | المشروع | PASS group | PASS group |
| sale.report / Project / 785 | Project | المشروع | PASS group | PASS group |
| sale.report / Project / 786 | Project | المشروع | PASS group | PASS group |
| sale.report / Project / 865 | Project | المشروع | PASS group | PASS group |
| sale.report / Quotations / 783 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.report / Quotations / 784 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.report / Quotations / 785 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.report / Quotations / 786 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.report / Quotations / 865 | Quotations | عروض الأسعار | PASS filter | PASS filter |
| sale.report / Sales / 783 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.report / Sales / 784 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.report / Sales / 785 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.report / Sales / 786 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.report / Sales / 865 | Sales Orders | أوامر البيع | PASS filter | PASS filter |
| sale.report / User / 783 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.report / User / 784 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.report / User / 785 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.report / User / 786 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.report / User / 865 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| sale.report / country_id / 783 | Customer Country | بلد العميل | PASS group | PASS group |
| sale.report / country_id / 784 | Customer Country | بلد العميل | PASS group | PASS group |
| sale.report / country_id / 785 | Customer Country | بلد العميل | PASS group | PASS group |
| sale.report / country_id / 786 | Customer Country | بلد العميل | PASS group | PASS group |
| sale.report / country_id / 865 | Customer Country | بلد العميل | PASS group | PASS group |
| sale.report / filter_date / 783 |  |  | PASS month | PASS month |
| sale.report / filter_date / 784 |  |  | PASS month | PASS month |
| sale.report / filter_date / 785 |  |  | PASS month | PASS month |
| sale.report / filter_date / 786 |  |  | PASS month | PASS month |
| sale.report / filter_date / 865 |  |  | PASS month | PASS month |
| sale.report / filter_not_cancelled / 783 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.report / filter_not_cancelled / 784 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.report / filter_not_cancelled / 785 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.report / filter_not_cancelled / 786 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.report / filter_not_cancelled / 865 | Not Cancelled | Not Cancelled | PASS filter | PASS filter |
| sale.report / filter_order_date / 783 | Order Date: Last 365 Days | تاريخ الطلب: آخر 365 يوم | PASS filter | PASS filter |
| sale.report / filter_order_date / 784 | Order Date: Last 365 Days | تاريخ الطلب: آخر 365 يوم | PASS filter | PASS filter |
| sale.report / filter_order_date / 785 | Order Date: Last 365 Days | تاريخ الطلب: آخر 365 يوم | PASS filter | PASS filter |
| sale.report / filter_order_date / 786 | Order Date: Last 365 Days | تاريخ الطلب: آخر 365 يوم | PASS filter | PASS filter |
| sale.report / filter_order_date / 865 | Order Date: Last 365 Days | تاريخ الطلب: آخر 365 يوم | PASS filter | PASS filter |
| sale.report / fully_invoiced / 783 | Fully Invoiced | مفوتر بالكامل | PASS filter | PASS filter |
| sale.report / fully_invoiced / 784 | Fully Invoiced | مفوتر بالكامل | PASS filter | PASS filter |
| sale.report / fully_invoiced / 785 | Fully Invoiced | مفوتر بالكامل | PASS filter | PASS filter |
| sale.report / fully_invoiced / 786 | Fully Invoiced | مفوتر بالكامل | PASS filter | PASS filter |
| sale.report / fully_invoiced / 865 | Fully Invoiced | مفوتر بالكامل | PASS filter | PASS filter |
| sale.report / group_by_date / 783 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date / 784 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date / 785 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date / 786 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date / 865 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date_day / 783 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date_day / 784 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date_day / 785 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date_day / 786 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / group_by_date_day / 865 | Order Date | تاريخ الطلب | PASS group | PASS group |
| sale.report / industry_id / 783 | Customer Industry | مجال عمل العميل | PASS group | PASS group |
| sale.report / industry_id / 784 | Customer Industry | مجال عمل العميل | PASS group | PASS group |
| sale.report / industry_id / 785 | Customer Industry | مجال عمل العميل | PASS group | PASS group |
| sale.report / industry_id / 786 | Customer Industry | مجال عمل العميل | PASS group | PASS group |
| sale.report / industry_id / 865 | Customer Industry | مجال عمل العميل | PASS group | PASS group |
| sale.report / partner_tag_ids / 783 | Customer Tags | علامات تصنيف العميل | PASS group | PASS group |
| sale.report / partner_tag_ids / 784 | Customer Tags | علامات تصنيف العميل | PASS group | PASS group |
| sale.report / partner_tag_ids / 785 | Customer Tags | علامات تصنيف العميل | PASS group | PASS group |
| sale.report / partner_tag_ids / 786 | Customer Tags | علامات تصنيف العميل | PASS group | PASS group |
| sale.report / partner_tag_ids / 865 | Customer Tags | علامات تصنيف العميل | PASS group | PASS group |
| sale.report / product_tmpl_id / 783 | Product | المنتج | PASS group | PASS group |
| sale.report / product_tmpl_id / 784 | Product | المنتج | PASS group | PASS group |
| sale.report / product_tmpl_id / 785 | Product | المنتج | PASS group | PASS group |
| sale.report / product_tmpl_id / 786 | Product | المنتج | PASS group | PASS group |
| sale.report / product_tmpl_id / 865 | Product | المنتج | PASS group | PASS group |
| sale.report / sales_channel / 783 | Sales Team | فريق المبيعات | PASS group | PASS group |
| sale.report / sales_channel / 784 | Sales Team | فريق المبيعات | PASS group | PASS group |
| sale.report / sales_channel / 785 | Sales Team | فريق المبيعات | PASS group | PASS group |
| sale.report / sales_channel / 786 | Sales Team | فريق المبيعات | PASS group | PASS group |
| sale.report / sales_channel / 865 | Sales Team | فريق المبيعات | PASS group | PASS group |
| sale.report / status / 783 | Status | الحالة | PASS group | PASS group |
| sale.report / status / 784 | Status | الحالة | PASS group | PASS group |
| sale.report / status / 785 | Status | الحالة | PASS group | PASS group |
| sale.report / status / 786 | Status | الحالة | PASS group | PASS group |
| sale.report / status / 865 | Status | الحالة | PASS group | PASS group |
| sale.report / to_invoice / 783 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.report / to_invoice / 784 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.report / to_invoice / 785 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.report / to_invoice / 786 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.report / to_invoice / 865 | To Invoice | بانتظار الفوترة | PASS filter | PASS filter |
| sale.report / year / 783 | Date | التاريخ | PASS month | PASS month |
| sale.report / year / 784 | Date | التاريخ | PASS month | PASS month |
| sale.report / year / 785 | Date | التاريخ | PASS month | PASS month |
| sale.report / year / 786 | Date | التاريخ | PASS month | PASS month |
| sale.report / year / 865 | Date | التاريخ | PASS month | PASS month |
| spreadsheet.dashboard / filter_published / 486 | Published | Published | PASS filter | PASS filter |
| spreadsheet.dashboard / groupby_dashboard_group_id / 486 | Section | Section | PASS group | PASS group |
| spreadsheet.dashboard.share / filter_active / 488 | Active | Active | PASS filter | PASS filter |
| spreadsheet.dashboard.share / filter_inactive / 488 | Inactive | Inactive | PASS filter | PASS filter |
| spreadsheet.dashboard.share / groupby_create_uid / 488 | Created by | أنشئ بواسطة | PASS group | PASS group |
| spreadsheet.dashboard.share / groupby_dashboard_id / 488 | Dashboard | لوحة البيانات | PASS group | PASS group |
| stock.landed.cost / activities_overdue / 826 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| stock.landed.cost / activities_today / 826 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| stock.landed.cost / activities_upcoming_all / 826 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| stock.landed.cost / date / 826 | Date | التاريخ | PASS month | PASS month |
| stock.landed.cost / done / 826 | Done | منتهي | PASS filter | PASS filter |
| stock.landed.cost / draft / 826 | Draft | مسودة | PASS filter | PASS filter |
| stock.landed.cost / filter_activities_my / 826 | My Activities | أنشطتي | PASS filter | PASS filter |
| stock.landed.cost / group_by_month / 826 | Date | التاريخ | PASS group | PASS group |
| stock.landed.cost / status / 826 | Status | الحالة | PASS group | PASS group |
| stock.lot / activities_overdue / 516 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| stock.lot / activities_today / 516 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| stock.lot / activities_upcoming_all / 516 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| stock.lot / at_customer / 516 | At Customer | عند العميل | PASS filter | PASS filter |
| stock.lot / creation_date / 516 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| stock.lot / expiration_alerts / 516 | Expiration Alerts | تنبيهات انتهاء الصلاحية | PASS filter | PASS filter |
| stock.lot / filter_activities_my / 516 | My Activities | أنشطتي | PASS filter | PASS filter |
| stock.lot / group_by_Company / 516 | Company | الشركة | PASS filter | PASS filter |
| stock.lot / group_by_Customers / 516 | Customers | العملاء | PASS filter | PASS filter |
| stock.lot / group_by_creation_date / 516 | Creation date | تاريخ الإنشاء | PASS filter | PASS filter |
| stock.lot / group_by_lot_properties / 516 | Properties | الخصائص | OPEN | OPEN |
| stock.lot / group_by_product / 516 | Product | المنتج | PASS filter | PASS filter |
| stock.lot / on_hand / 516 | On Hand | الكمية في اليد | PASS filter | PASS filter |
| stock.move / by_product / 533 | Product | المنتج | PASS filter | PASS filter |
| stock.move / by_product / 536 | Product | المنتج | PASS filter | PASS filter |
| stock.move / done / 533 | Done | منتهي | PASS filter | PASS filter |
| stock.move / done / 536 | Done | منتهي | PASS filter | PASS filter |
| stock.move / future / 533 | To Do | المهام المراد تنفيذها | PASS filter | PASS filter |
| stock.move / future / 536 | To Do | المهام المراد تنفيذها | PASS filter | PASS filter |
| stock.move / groupby_create_date / 533 | Creation Date | تاريخ الإنشاء | PASS filter | PASS filter |
| stock.move / groupby_create_date / 536 | Creation Date | تاريخ الإنشاء | PASS filter | PASS filter |
| stock.move / groupby_date / 533 | Date | التاريخ | PASS filter | PASS filter |
| stock.move / groupby_date / 536 | Date | التاريخ | PASS filter | PASS filter |
| stock.move / groupby_picking_id / 533 | Picking | الانتقاء | PASS filter | PASS filter |
| stock.move / groupby_picking_id / 536 | Picking | الانتقاء | PASS filter | PASS filter |
| stock.move / groupby_picking_type_id / 533 | Operation Type | نوع العملية | PASS filter | PASS filter |
| stock.move / groupby_picking_type_id / 536 | Operation Type | نوع العملية | PASS filter | PASS filter |
| stock.move / incoming / 533 | Incoming | واردة | PASS filter | PASS filter |
| stock.move / incoming / 536 | Incoming | واردة | PASS filter | PASS filter |
| stock.move / inventory / 533 | Inventory | المخزون | PASS filter | PASS filter |
| stock.move / inventory / 536 | Inventory | المخزون | PASS filter | PASS filter |
| stock.move / outgoing / 533 | Outgoing | الصادرة | PASS filter | PASS filter |
| stock.move / outgoing / 536 | Outgoing | الصادرة | PASS filter | PASS filter |
| stock.move / ready / 533 | Ready | جاهز | PASS filter | PASS filter |
| stock.move / ready / 536 | Ready | جاهز | PASS filter | PASS filter |
| stock.move / remaining / 533 | Remaining | Remaining | PASS filter | PASS filter |
| stock.move / remaining / 536 | Remaining | Remaining | PASS filter | PASS filter |
| stock.move / scrapped / 533 | Scrapped | مخلفات التصنيع | PASS filter | PASS filter |
| stock.move / scrapped / 536 | Scrapped | مخلفات التصنيع | PASS filter | PASS filter |
| stock.move / status / 533 | Status | الحالة | PASS filter | PASS filter |
| stock.move / status / 536 | Status | الحالة | PASS filter | PASS filter |
| stock.move / today / 533 | Date | التاريخ | PASS month | PASS month |
| stock.move / today / 536 | Date | التاريخ | PASS month | PASS month |
| stock.move.line / by_category / 532 | Category | الفئة | PASS filter | PASS filter |
| stock.move.line / by_date / 532 | Date | التاريخ | PASS filter | PASS filter |
| stock.move.line / by_location / 532 | Location | الموقع | PASS filter | PASS filter |
| stock.move.line / by_picking / 532 | Transfers | التحويلات | PASS filter | PASS filter |
| stock.move.line / by_state / 532 | Status | الحالة | PASS filter | PASS filter |
| stock.move.line / date / 532 |  |  | PASS month | PASS month |
| stock.move.line / done / 532 | Done | منتهي | PASS filter | PASS filter |
| stock.move.line / filter_last_12_months / 532 | Last 12 Months | آخر 12 شهراً | PASS filter | PASS filter |
| stock.move.line / filter_last_30_days / 532 | Last 30 Days | آخر 30 يوم | PASS filter | PASS filter |
| stock.move.line / filter_last_3_months / 532 | Last 3 Months | آخر 3 أشهر | PASS filter | PASS filter |
| stock.move.line / groupby_product_id / 532 | Product | المنتج | PASS filter | PASS filter |
| stock.move.line / incoming / 532 | Incoming | واردة | PASS filter | PASS filter |
| stock.move.line / internal / 532 | Internal | داخلي | PASS filter | PASS filter |
| stock.move.line / inventory / 532 | Inventory Adjustments | تعديلات المخزون | PASS filter | PASS filter |
| stock.move.line / outgoing / 532 | Outgoing | الصادرة | PASS filter | PASS filter |
| stock.move.line / scrapped / 532 | Scrapped | مخلفات التصنيع | PASS filter | PASS filter |
| stock.move.line / todo / 532 | To Do | المهام المراد تنفيذها | PASS filter | PASS filter |
| stock.picking / activities_exception / 824 | Warnings | تحذيرات | PASS filter | PASS filter |
| stock.picking / activities_exception / 899 | Warnings | تحذيرات | PASS filter | PASS filter |
| stock.picking / activities_overdue / 824 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| stock.picking / activities_overdue / 899 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| stock.picking / activities_today / 824 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| stock.picking / activities_today / 899 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| stock.picking / activities_upcoming_all / 824 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| stock.picking / activities_upcoming_all / 899 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| stock.picking / after / 824 | After | بعد | PASS filter | PASS filter |
| stock.picking / after / 899 | After | بعد | PASS filter | PASS filter |
| stock.picking / available / 824 | Ready | جاهز | PASS filter | PASS filter |
| stock.picking / available / 899 | Ready | جاهز | PASS filter | PASS filter |
| stock.picking / backorder / 824 | Backorders | الطلبات المتأخرة | PASS filter | PASS filter |
| stock.picking / backorder / 899 | Backorders | الطلبات المتأخرة | PASS filter | PASS filter |
| stock.picking / before / 824 | Before | قبل | PASS filter | PASS filter |
| stock.picking / before / 899 | Before | قبل | PASS filter | PASS filter |
| stock.picking / day_1 / 824 | Tomorrow | غداً | PASS filter | PASS filter |
| stock.picking / day_1 / 899 | Tomorrow | غداً | PASS filter | PASS filter |
| stock.picking / day_2 / 824 | The day after tomorrow | بعد غد | PASS filter | PASS filter |
| stock.picking / day_2 / 899 | The day after tomorrow | بعد غد | PASS filter | PASS filter |
| stock.picking / delivery / 824 | Deliveries | التوصيلات | PASS filter | PASS filter |
| stock.picking / delivery / 899 | Deliveries | التوصيلات | PASS filter | PASS filter |
| stock.picking / draft / 824 | Draft | مسودة | PASS filter | PASS filter |
| stock.picking / draft / 899 | Draft | مسودة | PASS filter | PASS filter |
| stock.picking / dropships / 824 | Dropships | إحالة الشحن | PASS filter | PASS filter |
| stock.picking / dropships / 899 | Dropships | إحالة الشحن | PASS filter | PASS filter |
| stock.picking / expected_date / 824 | Scheduled Date | التاريخ المجدول | PASS filter | PASS filter |
| stock.picking / expected_date / 899 | Scheduled Date | التاريخ المجدول | PASS filter | PASS filter |
| stock.picking / filter_activities_my / 824 | My Activities | أنشطتي | PASS filter | PASS filter |
| stock.picking / filter_activities_my / 899 | My Activities | أنشطتي | PASS filter | PASS filter |
| stock.picking / group_by_picking_properties / 824 | Properties | الخصائص | OPEN | OPEN |
| stock.picking / group_by_picking_properties / 899 | Properties | الخصائص | OPEN | OPEN |
| stock.picking / internal / 824 | Internal | داخلي | PASS filter | PASS filter |
| stock.picking / internal / 899 | Internal | داخلي | PASS filter | PASS filter |
| stock.picking / late / 824 | Late | متأخر | OPEN | OPEN |
| stock.picking / late / 899 | Late | متأخر | OPEN | OPEN |
| stock.picking / late_availability / 824 | Late Availability | التوافر المتأخر | PASS filter | PASS filter |
| stock.picking / late_availability / 899 | Late Availability | التوافر المتأخر | PASS filter | PASS filter |
| stock.picking / my_transfers / 824 | My Transfers | شحناتي | PASS filter | PASS filter |
| stock.picking / my_transfers / 899 | My Transfers | شحناتي | PASS filter | PASS filter |
| stock.picking / origin / 824 | Source Document | المستند المصدر | PASS filter | PASS filter |
| stock.picking / origin / 899 | Source Document | المستند المصدر | PASS filter | PASS filter |
| stock.picking / partner_country / 824 | Destination Country | الدولة الوجهة | PASS group | PASS group |
| stock.picking / partner_country / 899 | Destination Country | الدولة الوجهة | PASS group | PASS group |
| stock.picking / picking_type / 824 | Operation Type | نوع العملية | PASS filter | PASS filter |
| stock.picking / picking_type / 899 | Operation Type | نوع العملية | PASS filter | PASS filter |
| stock.picking / reception / 824 | Receipts | الإيصالات | PASS filter | PASS filter |
| stock.picking / reception / 899 | Receipts | الإيصالات | PASS filter | PASS filter |
| stock.picking / starred / 824 | Starred | معلم بنجمة | PASS filter | PASS filter |
| stock.picking / starred / 899 | Starred | معلم بنجمة | PASS filter | PASS filter |
| stock.picking / status / 824 | Status | الحالة | PASS filter | PASS filter |
| stock.picking / status / 899 | Status | الحالة | PASS filter | PASS filter |
| stock.picking / to_do_transfers / 824 | To Do | المهام المراد تنفيذها | PASS filter | PASS filter |
| stock.picking / to_do_transfers / 899 | To Do | المهام المراد تنفيذها | PASS filter | PASS filter |
| stock.picking / today / 824 | Today | اليوم | PASS filter | PASS filter |
| stock.picking / today / 899 | Today | اليوم | PASS filter | PASS filter |
| stock.picking / waiting / 824 | Waiting | قيد الانتظار | PASS filter | PASS filter |
| stock.picking / waiting / 899 | Waiting | قيد الانتظار | PASS filter | PASS filter |
| stock.picking / yesterday / 824 | Yesterday | أمس | PASS filter | PASS filter |
| stock.picking / yesterday / 899 | Yesterday | أمس | PASS filter | PASS filter |
| stock.picking.type / favorites / 563 | Favorites | المفضلة | PASS filter | PASS filter |
| stock.picking.type / favorites / 564 | Favorites | المفضلة | PASS filter | PASS filter |
| stock.picking.type / groupby_code / 563 | Operation Category | Operation Category | PASS filter | PASS filter |
| stock.picking.type / groupby_code / 564 | Operation Category | Operation Category | PASS filter | PASS filter |
| stock.picking.type / groupby_warehouse_id / 563 | Warehouse | المستودع | PASS filter | PASS filter |
| stock.picking.type / groupby_warehouse_id / 564 | Warehouse | المستودع | PASS filter | PASS filter |
| stock.picking.type / inactive / 563 | Archived | مؤرشف | PASS filter | PASS filter |
| stock.picking.type / inactive / 564 | Archived | مؤرشف | PASS filter | PASS filter |
| stock.warehouse / inactive / 527 | Archived | مؤرشف | PASS filter | PASS filter |
| timesheets.analysis.report / billable / 1018 | Billable | قابل للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / billable / 680 | Billable | قابل للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / billable / 681 | Billable | قابل للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / billable / 682 | Billable | قابل للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / group_date / 1018 | Date | التاريخ | PASS group | PASS group |
| timesheets.analysis.report / group_date / 680 | Date | التاريخ | PASS group | PASS group |
| timesheets.analysis.report / group_date / 681 | Date | التاريخ | PASS group | PASS group |
| timesheets.analysis.report / group_date / 682 | Date | التاريخ | PASS group | PASS group |
| timesheets.analysis.report / groupby_billable_type / 1018 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_billable_type / 680 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_billable_type / 681 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_billable_type / 682 | Billing Type | نوع الفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_employee / 1018 | Employee | الموظف | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_employee / 680 | Employee | الموظف | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_employee / 681 | Employee | الموظف | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_employee / 682 | Employee | الموظف | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_jakh_wbs / 1018 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_jakh_wbs / 680 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_jakh_wbs / 681 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_jakh_wbs / 682 | WBS | هيكل تجزئة العمل | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_project / 1018 | Project | المشروع | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_project / 680 | Project | المشروع | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_project / 681 | Project | المشروع | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_project / 682 | Project | المشروع | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_sale_order_item / 1018 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_sale_order_item / 680 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_sale_order_item / 681 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_sale_order_item / 682 | Sales Order Item | عنصر أمر المبيعات | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_task / 1018 | Task | المهمة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_task / 680 | Task | المهمة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_task / 681 | Task | المهمة | PASS filter | PASS filter |
| timesheets.analysis.report / groupby_task / 682 | Task | المهمة | PASS filter | PASS filter |
| timesheets.analysis.report / mine / 1018 | My Timesheets | جداولي الزمنية | PASS filter | PASS filter |
| timesheets.analysis.report / mine / 680 | My Timesheets | جداولي الزمنية | PASS filter | PASS filter |
| timesheets.analysis.report / mine / 681 | My Timesheets | جداولي الزمنية | PASS filter | PASS filter |
| timesheets.analysis.report / mine / 682 | My Timesheets | جداولي الزمنية | PASS filter | PASS filter |
| timesheets.analysis.report / month / 1018 | Date | التاريخ | PASS month | PASS month |
| timesheets.analysis.report / month / 680 | Date | التاريخ | PASS month | PASS month |
| timesheets.analysis.report / month / 681 | Date | التاريخ | PASS month | PASS month |
| timesheets.analysis.report / month / 682 | Date | التاريخ | PASS month | PASS month |
| timesheets.analysis.report / my_projects_and_tasks / 1018 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| timesheets.analysis.report / my_projects_and_tasks / 680 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| timesheets.analysis.report / my_projects_and_tasks / 681 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| timesheets.analysis.report / my_projects_and_tasks / 682 | My Projects/Tasks | My Projects/Tasks | PASS filter | PASS filter |
| timesheets.analysis.report / non_billable / 1018 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / non_billable / 680 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / non_billable / 681 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| timesheets.analysis.report / non_billable / 682 | Non-Billable | غير قابلة للفوترة | PASS filter | PASS filter |
| uom.uom / inactive / 79 | Archived | مؤرشف | PASS filter | PASS filter |
