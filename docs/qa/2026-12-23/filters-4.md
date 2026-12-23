# Search filters and grouping 4

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Server-side queries using synthetic data. A pass means the domain or grouping executed. It does not establish that every matching business record was returned. Date fields use monthly grouping or December 2026 bounds. Context-dependent filters used the synthetic user. OPEN includes property groupings without configured properties and expressions that could not be resolved.

| Model / filter / action | English label | Arabic label | EN | AR |
| --- | --- | --- | --- | --- |
| jakh.employee.review / draft / 1115 | Draft | مسودة | PASS filter | PASS filter |
| jakh.employee.review / probation / 1115 | Probation reviews | تقييمات فترة التجربة | PASS filter | PASS filter |
| jakh.employee.review / yearly / 1115 | Yearly reviews | التقييمات السنوية | PASS filter | PASS filter |
| jakh.equipment.diary.hours / approved / 1059 | Approved diaries | اليوميات المعتمدة | PASS filter | PASS filter |
| jakh.equipment.diary.hours / client / 1059 | Caused by the client | بسبب العميل | PASS filter | PASS filter |
| jakh.equipment.diary.hours / date / 1059 | Date | التاريخ | PASS month | PASS month |
| jakh.equipment.diary.hours / group_cause / 1059 | Why idle | سبب التوقف | PASS group | PASS group |
| jakh.equipment.diary.hours / group_equipment / 1059 | Machine | الآلة | PASS group | PASS group |
| jakh.equipment.diary.hours / group_month / 1059 | Month | الشهر | PASS group | PASS group |
| jakh.equipment.diary.hours / group_project / 1059 | Project | المشروع | PASS group | PASS group |
| jakh.equipment.diary.hours / not_charged / 1059 | Not charged yet | لم تُحمَّل بعد | PASS filter | PASS filter |
| jakh.equipment.diary.hours / standby / 1059 | Standby | انتظار | PASS filter | PASS filter |
| jakh.equipment.diary.hours / to_confirm / 1059 | Causes to confirm | أسباب بانتظار التأكيد | PASS filter | PASS filter |
| jakh.equipment.meter.reading / by_equipment / 1052 | Equipment | المعدة | PASS group | PASS group |
| jakh.equipment.meter.reading / corrections / 1052 | Corrections | التصحيحات | PASS filter | PASS filter |
| jakh.equipment.meter.reading / from_bookings / 1052 | From project bookings | من حجوزات المشاريع | PASS filter | PASS filter |
| jakh.equipment.rate / approved / 1056 | Approved | معتمد | PASS filter | PASS filter |
| jakh.equipment.rate / draft / 1056 | Draft | مسودة | PASS filter | PASS filter |
| jakh.equipment.rate / group_basis / 1056 | Rate basis | وحدة السعر | PASS group | PASS group |
| jakh.equipment.rate / group_category / 1056 | Equipment type or category | نوع المعدات أو فئتها | PASS group | PASS group |
| jakh.equipment.rate / group_state / 1056 | Status | الحالة | PASS group | PASS group |
| jakh.equipment.rate / in_force / 1056 | In force today | السارية اليوم | PASS filter | PASS filter |
| jakh.equipment.rate / retired / 1056 | Retired | موقوف | PASS filter | PASS filter |
| jakh.equipment.rate / submitted / 1056 | Waiting for approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.equipment.request / done / 1065 | Fulfilled | منفّذ | PASS filter | PASS filter |
| jakh.equipment.request / from_mobilisation / 1065 | From a mobilisation plan | من خطة تعبئة وحشد | PASS filter | PASS filter |
| jakh.equipment.request / group_project / 1065 | Project | المشروع | PASS group | PASS group |
| jakh.equipment.request / group_state / 1065 | Status | الحالة | PASS group | PASS group |
| jakh.equipment.request / mine / 1065 | My requests | طلباتي | PASS filter | PASS filter |
| jakh.equipment.request / needed / 1065 | Needed on site | مطلوب في الموقع | PASS month | PASS month |
| jakh.equipment.request / to_approve / 1065 | Waiting for approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.equipment.request / to_fulfil / 1065 | To fulfil | بانتظار التنفيذ | PASS filter | PASS filter |
| jakh.equipment.request / urgent / 1065 | Urgent | عاجل | PASS filter | PASS filter |
| jakh.equipment.transfer / approved / 1060 | To dispatch | للإرسال | PASS filter | PASS filter |
| jakh.equipment.transfer / group_from / 1060 | From project | من المشروع | PASS group | PASS group |
| jakh.equipment.transfer / group_state / 1060 | Status | الحالة | PASS group | PASS group |
| jakh.equipment.transfer / group_to / 1060 | To project | إلى المشروع | PASS group | PASS group |
| jakh.equipment.transfer / in_transit / 1060 | In transit | قيد النقل | PASS filter | PASS filter |
| jakh.equipment.transfer / no_haulage / 1060 | Haulage not linked | النقل بالشاحنات غير مربوط | PASS filter | PASS filter |
| jakh.equipment.transfer / planned / 1060 | Planned arrival | الوصول المخطط | PASS month | PASS month |
| jakh.equipment.transfer / received / 1060 | Received | المستلم | PASS filter | PASS filter |
| jakh.equipment.transfer / waiting / 1060 | Waiting for consent | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.equipment.whereabouts / archived / 1057 | Archived | مؤرشفة | PASS filter | PASS filter |
| jakh.equipment.whereabouts / available / 1057 | Available | متاحة | PASS filter | PASS filter |
| jakh.equipment.whereabouts / down_for_repair / 1057 | Down for repair | معطلة للإصلاح | PASS filter | PASS filter |
| jakh.equipment.whereabouts / due_back / 1057 | Due back within 7 days | تعود خلال 7 أيام | PASS filter | PASS filter |
| jakh.equipment.whereabouts / group_category / 1057 | Category | الفئة | PASS group | PASS group |
| jakh.equipment.whereabouts / group_ownership / 1057 | Ownership | الملكية | PASS group | PASS group |
| jakh.equipment.whereabouts / group_project / 1057 | Project | المشروع | PASS group | PASS group |
| jakh.equipment.whereabouts / group_status / 1057 | Status | الحالة | PASS group | PASS group |
| jakh.equipment.whereabouts / group_type / 1057 | Type | النوع | PASS group | PASS group |
| jakh.equipment.whereabouts / idle / 1057 | Idle on a project | متوقفة في مشروع | PASS filter | PASS filter |
| jakh.equipment.whereabouts / not_owned / 1057 | Not owned | غير مملوكة للشركة | PASS filter | PASS filter |
| jakh.equipment.whereabouts / on_project / 1057 | On a project | في مشروع | PASS filter | PASS filter |
| jakh.equipment.whereabouts / overdue / 1057 | Overdue return | متأخرة عن الإرجاع | PASS filter | PASS filter |
| jakh.equipment.whereabouts / owned / 1057 | Company-owned | مملوكة للشركة | PASS filter | PASS filter |
| jakh.equipment.whereabouts / registered / 1057 | In the plant register | في سجل الآليات | PASS filter | PASS filter |
| jakh.equipment.whereabouts / scrapped / 1057 | Scrapped | مُكهّنة | PASS filter | PASS filter |
| jakh.estimate / approved / 889 | Approved | معتمد | PASS filter | PASS filter |
| jakh.estimate / draft / 889 | Draft | مسودة | PASS filter | PASS filter |
| jakh.estimate / group_currency / 889 | Currency | العملة | PASS group | PASS group |
| jakh.estimate / group_customer / 889 | Customer | العميل | PASS group | PASS group |
| jakh.estimate / group_estimator / 889 | Estimator | مهندس التكاليف والتقدير | PASS group | PASS group |
| jakh.estimate / group_state / 889 | Status | الحالة | PASS group | PASS group |
| jakh.estimate / handed_over / 889 | Handed over | تم التسليم | PASS filter | PASS filter |
| jakh.estimate / my_studies / 889 | My studies | دراساتي | PASS filter | PASS filter |
| jakh.estimate / review / 889 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.fixed.asset / acquisition_date_period / 1055 | Acquired | Acquired | PASS month | PASS month |
| jakh.fixed.asset / group_acquisition_date_month / 1055 | Acquired (month) | Acquired (month) | PASS group | PASS group |
| jakh.fixed.asset / group_equipment_id / 1055 | Machine | Machine | PASS group | PASS group |
| jakh.fixed.asset / group_state / 1055 | Status | Status | PASS group | PASS group |
| jakh.fixed.asset / state_disposed / 1055 | Disposed | مُستبعَد | PASS filter | PASS filter |
| jakh.fixed.asset / state_draft / 1055 | Draft | Draft | PASS filter | PASS filter |
| jakh.fixed.asset / state_running / 1055 | Running | Running | PASS filter | PASS filter |
| jakh.health.insurance / active_cover / 1117 | Active | نشطة | PASS filter | PASS filter |
| jakh.health.insurance / by_insurer / 1117 | Insurer | شركة التأمين | PASS group | PASS group |
| jakh.health.insurance / by_status / 1117 | Status | الحالة | PASS group | PASS group |
| jakh.health.insurance / draft / 1117 | Draft | مسودة | PASS filter | PASS filter |
| jakh.health.insurance / ended / 1117 | Ended | منتهية | PASS filter | PASS filter |
| jakh.health.insurance / ending_soon / 1117 | Ending within 90 days | تنتهي خلال 90 يوماً | PASS filter | PASS filter |
| jakh.hire.order / bills_to_check / 1066 | Bills to check | فواتير للمراجعة | PASS filter | PASS filter |
| jakh.hire.order / group_project / 1066 | Project | المشروع | PASS group | PASS group |
| jakh.hire.order / group_state / 1066 | Status | الحالة | PASS group | PASS group |
| jakh.hire.order / group_supplier / 1066 | Supplier | المورد | PASS group | PASS group |
| jakh.hire.order / leases / 1066 | Leases | الإيجارات | PASS filter | PASS filter |
| jakh.hire.order / off_hire_due / 1066 | Off-hire due | موعد إنهاء الاستئجار | PASS filter | PASS filter |
| jakh.hire.order / on_hire / 1066 | On hire | قيد الاستئجار | PASS filter | PASS filter |
| jakh.hire.order / open / 1066 | Open | مفتوح | PASS filter | PASS filter |
| jakh.hire.order / overdue / 1066 | Off-hire overdue | تأخر إنهاء الاستئجار | PASS filter | PASS filter |
| jakh.hire.order / to_collect / 1066 | Off hire, to collect | منتهي الاستئجار، بانتظار الاسترجاع | PASS filter | PASS filter |
| jakh.hire.order / waiting / 1066 | Waiting for the unit | بانتظار الوحدة | PASS filter | PASS filter |
| jakh.housing.assignment / beds / 1110 | Beds | الأسرّة | PASS filter | PASS filter |
| jakh.housing.assignment / by_camp / 1110 | Camp | سكن العمال | PASS group | PASS group |
| jakh.housing.assignment / by_route / 1110 | Bus | الحافلة | PASS group | PASS group |
| jakh.housing.assignment / current / 1110 | Current | الحالية | PASS filter | PASS filter |
| jakh.housing.assignment / seats / 1110 | Bus seats | مقاعد الحافلات | PASS filter | PASS filter |
| jakh.housing.recharge.line / by_month / 1112 | Month | الشهر | PASS group | PASS group |
| jakh.housing.recharge.line / by_project / 1112 | Project | المشروع | PASS group | PASS group |
| jakh.integration.event / failed / 928 | Needs attention | يحتاج إلى متابعة | PASS filter | PASS filter |
| jakh.integration.event / project / 928 | Project | المشروع | PASS group | PASS group |
| jakh.integration.event / source / 928 | Source | المصدر | PASS group | PASS group |
| jakh.labour.trueup.line / by_month / 1107 | Month | الشهر | PASS group | PASS group |
| jakh.labour.trueup.line / by_project / 1107 | Project | المشروع | PASS group | PASS group |
| jakh.landed.cost / date_period / 982 | Date | Date | PASS month | PASS month |
| jakh.landed.cost / state_done / 982 | Posted | Posted | PASS filter | PASS filter |
| jakh.landed.cost / state_draft / 982 | Draft | Draft | PASS filter | PASS filter |
| jakh.ledger.reconciliation / date / 994 | Month | الشهر | PASS month | PASS month |
| jakh.ledger.reconciliation / group_month / 994 | Month | الشهر | PASS group | PASS group |
| jakh.ledger.reconciliation / group_project / 994 | Project | المشروع | PASS group | PASS group |
| jakh.ledger.reconciliation / group_status / 994 | Status | الحالة | PASS group | PASS group |
| jakh.ledger.reconciliation / unmatched / 994 | Differences | الفروقات | PASS filter | PASS filter |
| jakh.material.installation / floor / 1008 | Floor / zone | الطابق أو المنطقة | PASS group | PASS group |
| jakh.material.installation / rejected / 1008 | Rejected / action required | مرفوض — إجراء مطلوب | PASS filter | PASS filter |
| jakh.material.installation / waiting / 1008 | Awaiting inspection | بانتظار الفحص | PASS filter | PASS filter |
| jakh.material.plan / approved / 1007 | Current approved plans | الخطط المعتمدة الحالية | PASS filter | PASS filter |
| jakh.material.plan / project / 1007 | Project | المشروع | PASS group | PASS group |
| jakh.material.plan / waiting / 1007 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.material.request / group_product_id / 945 | Product | الصنف | PASS group | PASS group |
| jakh.material.request / group_product_id / 990 | Product | الصنف | PASS group | PASS group |
| jakh.material.request / group_project_id / 945 | Project | المشروع | PASS group | PASS group |
| jakh.material.request / group_project_id / 990 | Project | المشروع | PASS group | PASS group |
| jakh.material.request / group_required_date_month / 945 | Required date (month) | التاريخ المطلوب (شهرياً) | PASS group | PASS group |
| jakh.material.request / group_required_date_month / 990 | Required date (month) | التاريخ المطلوب (شهرياً) | PASS group | PASS group |
| jakh.material.request / group_state / 945 | Status | الحالة | PASS group | PASS group |
| jakh.material.request / group_state / 990 | Status | الحالة | PASS group | PASS group |
| jakh.material.request / group_wbs_id / 945 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.material.request / group_wbs_id / 990 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.material.request / mine / 945 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.material.request / mine / 990 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.material.request / open / 945 | Open demand | طلبات المواد المفتوحة | PASS filter | PASS filter |
| jakh.material.request / open / 990 | Open demand | طلبات المواد المفتوحة | PASS filter | PASS filter |
| jakh.material.request / required_date_period / 945 | Required date | التاريخ المطلوب | PASS month | PASS month |
| jakh.material.request / required_date_period / 990 | Required date | التاريخ المطلوب | PASS month | PASS month |
| jakh.material.request / state_approved / 945 | Approved | معتمد | PASS filter | PASS filter |
| jakh.material.request / state_approved / 990 | Approved | معتمد | PASS filter | PASS filter |
| jakh.material.request / state_cancelled / 945 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.material.request / state_cancelled / 990 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.material.request / state_done / 945 | Issued | مصروفة | PASS filter | PASS filter |
| jakh.material.request / state_done / 990 | Issued | مصروفة | PASS filter | PASS filter |
| jakh.material.request / state_draft / 945 | Draft | مسودة | PASS filter | PASS filter |
| jakh.material.request / state_draft / 990 | Draft | مسودة | PASS filter | PASS filter |
| jakh.material.request / state_submitted / 945 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.material.request / state_submitted / 990 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.material.request / to_approve / 945 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.material.request / to_approve / 990 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.material.request.batch / group_project_id / 979 | Project | المشروع | PASS group | PASS group |
| jakh.material.request.batch / group_state / 979 | Status | الحالة | PASS group | PASS group |
| jakh.material.request.batch / mine / 979 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.material.request.batch / required_date_period / 979 | Required date | التاريخ المطلوب | PASS month | PASS month |
| jakh.material.request.batch / state_done / 979 | Fully issued | تم الصرف بالكامل | PASS filter | PASS filter |
| jakh.material.request.batch / state_draft / 979 | Draft | مسودة | PASS filter | PASS filter |
| jakh.material.request.batch / state_submitted / 979 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.material.return / assessed / 947 | At assessed value | بالقيمة المقدّرة | PASS filter | PASS filter |
| jakh.material.return / assessed / 948 | At assessed value | بالقيمة المقدّرة | PASS filter | PASS filter |
| jakh.material.return / group_product_id / 947 | Product | الصنف | PASS group | PASS group |
| jakh.material.return / group_product_id / 948 | Product | الصنف | PASS group | PASS group |
| jakh.material.return / group_project_id / 947 | Project | المشروع | PASS group | PASS group |
| jakh.material.return / group_project_id / 948 | Project | المشروع | PASS group | PASS group |
| jakh.material.return / group_state / 947 | Status | الحالة | PASS group | PASS group |
| jakh.material.return / group_state / 948 | Status | الحالة | PASS group | PASS group |
| jakh.material.return / mine / 947 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.material.return / mine / 948 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.material.return / salvage_to_approve / 947 | Salvage credits to approve | قيود القيمة المستردة بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.material.return / salvage_to_approve / 948 | Salvage credits to approve | قيود القيمة المستردة بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.material.return / state_approved / 947 | Approved | معتمد | PASS filter | PASS filter |
| jakh.material.return / state_approved / 948 | Approved | معتمد | PASS filter | PASS filter |
| jakh.material.return / state_done / 947 | Returned | تم الإرجاع | PASS filter | PASS filter |
| jakh.material.return / state_done / 948 | Returned | تم الإرجاع | PASS filter | PASS filter |
| jakh.material.return / state_draft / 947 | Draft | مسودة | PASS filter | PASS filter |
| jakh.material.return / state_draft / 948 | Draft | مسودة | PASS filter | PASS filter |
| jakh.material.return / state_rejected / 947 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.material.return / state_rejected / 948 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.material.return / state_submitted / 947 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.material.return / state_submitted / 948 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.material.return / to_approve / 947 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.material.return / to_approve / 948 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.mcp.grant / connected / 901 | Connected | متصل | PASS filter | PASS filter |
| jakh.mcp.grant / ended / 901 | Disconnected | مقطوع | PASS filter | PASS filter |
| jakh.midday.flag / by_day / 1104 | Day | اليوم | PASS group | PASS group |
| jakh.midday.flag / by_employee / 1104 | Employee | الموظف | PASS group | PASS group |
| jakh.midday.flag / exception / 1104 | Allowed exceptions | الاستثناءات المسموح بها | PASS filter | PASS filter |
| jakh.midday.flag / not_allowed / 1104 | Not allowed | غير مسموح | PASS filter | PASS filter |
| jakh.midday.flag / to_review / 1104 | To review | للمراجعة | PASS filter | PASS filter |
| jakh.mobilisation.asset / bought / 1122 | Bought for the site | يُشترى للموقع | PASS filter | PASS filter |
| jakh.mobilisation.asset / group_heading / 1122 | Preliminaries heading | عنوان الأعمال التمهيدية | PASS group | PASS group |
| jakh.mobilisation.asset / group_kind / 1122 | Kind | النوع | PASS group | PASS group |
| jakh.mobilisation.asset / group_plan / 1122 | Mobilisation plan | خطة التعبئة والحشد | PASS group | PASS group |
| jakh.mobilisation.asset / group_source / 1122 | Source | المصدر | PASS group | PASS group |
| jakh.mobilisation.asset / group_status / 1122 | Progress | التقدم | PASS group | PASS group |
| jakh.mobilisation.asset / items / 1122 | Tools and items lent | العدد والمواد المعارة | PASS filter | PASS filter |
| jakh.mobilisation.asset / machines / 1122 | Machines | الآليات | PASS filter | PASS filter |
| jakh.mobilisation.asset / not_fulfilled / 1122 | Not fulfilled | لم تُلبَّ | PASS filter | PASS filter |
| jakh.mobilisation.plan / demobilising / 1120 | Demobilising | قيد التسريح | PASS filter | PASS filter |
| jakh.mobilisation.plan / demobilising / 1121 | Demobilising | قيد التسريح | PASS filter | PASS filter |
| jakh.mobilisation.plan / group_project / 1120 | Project | المشروع | PASS group | PASS group |
| jakh.mobilisation.plan / group_project / 1121 | Project | المشروع | PASS group | PASS group |
| jakh.mobilisation.plan / group_state / 1120 | Status | الحالة | PASS group | PASS group |
| jakh.mobilisation.plan / group_state / 1121 | Status | الحالة | PASS group | PASS group |
| jakh.mobilisation.plan / mobilise_on / 1120 | Mobilise on | التعبئة في | PASS month | PASS month |
| jakh.mobilisation.plan / mobilise_on / 1121 | Mobilise on | التعبئة في | PASS month | PASS month |
| jakh.mobilisation.plan / mobilising / 1120 | Mobilising | قيد التعبئة | PASS filter | PASS filter |
| jakh.mobilisation.plan / mobilising / 1121 | Mobilising | قيد التعبئة | PASS filter | PASS filter |
| jakh.mobilisation.plan / open / 1120 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.mobilisation.plan / open / 1121 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.mobilisation.plan / to_approve / 1120 | Waiting for approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.mobilisation.plan / to_approve / 1121 | Waiting for approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.payment.certificate / date_period / 913 | Certificate date | تاريخ المستخلص | PASS month | PASS month |
| jakh.payment.certificate / date_period / 987 | Certificate date | تاريخ المستخلص | PASS month | PASS month |
| jakh.payment.certificate / group_contract_id / 913 | Contract | العقد | PASS group | PASS group |
| jakh.payment.certificate / group_contract_id / 987 | Contract | العقد | PASS group | PASS group |
| jakh.payment.certificate / group_date_month / 913 | Certificate date (month) | تاريخ المستخلص (شهرياً) | PASS group | PASS group |
| jakh.payment.certificate / group_date_month / 987 | Certificate date (month) | تاريخ المستخلص (شهرياً) | PASS group | PASS group |
| jakh.payment.certificate / group_state / 913 | Status | الحالة | PASS group | PASS group |
| jakh.payment.certificate / group_state / 987 | Status | الحالة | PASS group | PASS group |
| jakh.payment.certificate / mine / 913 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.payment.certificate / mine / 987 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.payment.certificate / state_approved / 913 | Approved | معتمد | PASS filter | PASS filter |
| jakh.payment.certificate / state_approved / 987 | Approved | معتمد | PASS filter | PASS filter |
| jakh.payment.certificate / state_draft / 913 | Draft | مسودة | PASS filter | PASS filter |
| jakh.payment.certificate / state_draft / 987 | Draft | مسودة | PASS filter | PASS filter |
| jakh.payment.certificate / state_invoiced / 913 | Invoiced | مفوترة | PASS filter | PASS filter |
| jakh.payment.certificate / state_invoiced / 987 | Invoiced | مفوترة | PASS filter | PASS filter |
| jakh.payment.certificate / state_submitted / 913 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.payment.certificate / state_submitted / 987 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.payment.certificate / to_approve / 913 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.payment.certificate / to_approve / 987 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.plant.custody / group_item / 1071 | Item | المادة | PASS group | PASS group |
| jakh.plant.custody / group_project / 1071 | Project | المشروع | PASS group | PASS group |
| jakh.plant.custody / group_tracking / 1071 | Site tracking | التتبع في الموقع | PASS group | PASS group |
| jakh.plant.custody / lost_or_damaged / 1071 | Lost or damaged | مفقود أو تالف | PASS filter | PASS filter |
| jakh.plant.custody / on_site / 1071 | On site | في الموقع | PASS filter | PASS filter |
| jakh.plant.custody / overdue / 1071 | Overdue | متأخرة | PASS filter | PASS filter |
| jakh.plant.fuel.issue / draft / 1067 | To issue | للصرف | PASS filter | PASS filter |
| jakh.plant.fuel.issue / group_machine / 1067 | Machine | الآلة | PASS group | PASS group |
| jakh.plant.fuel.issue / group_month / 1067 | Month | الشهر | PASS group | PASS group |
| jakh.plant.fuel.issue / group_product / 1067 | Fuel | الوقود | PASS group | PASS group |
| jakh.plant.fuel.issue / issued / 1067 | Issued | المصروف | PASS filter | PASS filter |
| jakh.plant.fuel.issue / issued_at / 1067 | Issued on | صُرف في | PASS month | PASS month |
| jakh.plant.recharge.log / accepted / 1072 | Charges accepted by Finance | رسوم قبلتها المالية | PASS filter | PASS filter |
| jakh.plant.recharge.log / charges / 1072 | Internal hire charges | رسوم التأجير الداخلي | PASS filter | PASS filter |
| jakh.plant.recharge.log / date / 1072 | Date | التاريخ | PASS month | PASS month |
| jakh.plant.recharge.log / group_charge_state / 1072 | Charge status | حالة الرسم | PASS group | PASS group |
| jakh.plant.recharge.log / group_kind / 1072 | What | البيان | PASS group | PASS group |
| jakh.plant.recharge.log / group_machine / 1072 | Machine | الآلة | PASS group | PASS group |
| jakh.plant.recharge.log / group_month / 1072 | Month | الشهر | PASS group | PASS group |
| jakh.plant.recharge.log / group_project / 1072 | Project | المشروع | PASS group | PASS group |
| jakh.plant.recharge.log / prepared / 1072 | Charges waiting for Finance | رسوم بانتظار المالية | PASS filter | PASS filter |
| jakh.plant.recharge.log / transfers / 1072 | Transfers | عمليات النقل | PASS filter | PASS filter |
| jakh.plant.recharge.log / transport / 1072 | Haulage | النقل البري | PASS filter | PASS filter |
| jakh.plant.recovery / date / 1069 | Month | الشهر | PASS month | PASS month |
| jakh.plant.recovery / group_category / 1069 | Category | الفئة | PASS group | PASS group |
| jakh.plant.recovery / group_machine / 1069 | Machine | الآلة | PASS group | PASS group |
| jakh.plant.recovery / group_month / 1069 | Month | الشهر | PASS group | PASS group |
| jakh.plant.recovery / group_ownership / 1069 | Ownership | الملكية | PASS group | PASS group |
| jakh.plant.recovery / owned / 1069 | Owned plant | الآليات المملوكة | PASS filter | PASS filter |
| jakh.plant.recovery / under / 1069 | Under-recovered | استرداد ناقص | PASS filter | PASS filter |
| jakh.plant.utilisation / client / 1068 | Standby caused by the client | انتظار بسبب العميل | PASS filter | PASS filter |
| jakh.plant.utilisation / date / 1068 | Date | التاريخ | PASS month | PASS month |
| jakh.plant.utilisation / group_category / 1068 | Category | الفئة | PASS group | PASS group |
| jakh.plant.utilisation / group_cause / 1068 | Why idle | سبب التوقف | PASS group | PASS group |
| jakh.plant.utilisation / group_machine / 1068 | Machine | الآلة | PASS group | PASS group |
| jakh.plant.utilisation / group_month / 1068 | Month | الشهر | PASS group | PASS group |
| jakh.plant.utilisation / group_project / 1068 | Project | المشروع | PASS group | PASS group |
| jakh.plant.utilisation / group_type / 1068 | Type | النوع | PASS group | PASS group |
| jakh.plant.utilisation / idle / 1068 | Idle | متوقفة | PASS filter | PASS filter |
| jakh.prelims.recovery / boq_item / 998 | Recovered through the client's item | مستردة عبر بند العميل | PASS filter | PASS filter |
| jakh.prelims.recovery / date / 998 | Month | الشهر | PASS month | PASS month |
| jakh.prelims.recovery / fixed / 998 | Fixed | ثابتة | PASS filter | PASS filter |
| jakh.prelims.recovery / group_charge / 998 | Charge | نوع الرسوم | PASS group | PASS group |
| jakh.prelims.recovery / group_heading / 998 | Preliminaries heading | عنوان الأعمال التمهيدية | PASS group | PASS group |
| jakh.prelims.recovery / group_month / 998 | Month | الشهر | PASS group | PASS group |
| jakh.prelims.recovery / group_project / 998 | Project | المشروع | PASS group | PASS group |
| jakh.prelims.recovery / group_route / 998 | Recovered through | طريقة الاسترداد | PASS group | PASS group |
| jakh.prelims.recovery / group_wbs / 998 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.prelims.recovery / in_rates / 998 | Recovered through measured rates | مستردة عبر أسعار الأعمال المقاسة | PASS filter | PASS filter |
| jakh.prelims.recovery / removal / 998 | Removal | إزالة | PASS filter | PASS filter |
| jakh.prelims.recovery / time_related / 998 | Time-related | مرتبط بالمدة | PASS filter | PASS filter |
| jakh.project.actual.feed / cost_type_group / 1051 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.actual.feed / cost_type_group / 920 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.actual.feed / cost_type_group / 986 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.actual.feed / labour / 1051 | Labour | العمالة | PASS filter | PASS filter |
| jakh.project.actual.feed / labour / 920 | Labour | العمالة | PASS filter | PASS filter |
| jakh.project.actual.feed / labour / 986 | Labour | العمالة | PASS filter | PASS filter |
| jakh.project.actual.feed / pending / 1051 | Awaiting acceptance | بانتظار القبول | PASS filter | PASS filter |
| jakh.project.actual.feed / pending / 920 | Awaiting acceptance | بانتظار القبول | PASS filter | PASS filter |
| jakh.project.actual.feed / pending / 986 | Awaiting acceptance | بانتظار القبول | PASS filter | PASS filter |
| jakh.project.actual.feed / plant / 1051 | Plant | المعدات والآليات | PASS filter | PASS filter |
| jakh.project.actual.feed / plant / 920 | Plant | المعدات والآليات | PASS filter | PASS filter |
| jakh.project.actual.feed / plant / 986 | Plant | المعدات والآليات | PASS filter | PASS filter |
| jakh.project.actual.feed / project_group / 1051 | Project | المشروع | PASS group | PASS group |
| jakh.project.actual.feed / project_group / 920 | Project | المشروع | PASS group | PASS group |
| jakh.project.actual.feed / project_group / 986 | Project | المشروع | PASS group | PASS group |
| jakh.project.actual.feed / source_group / 1051 | Source | المصدر | PASS group | PASS group |
| jakh.project.actual.feed / source_group / 920 | Source | المصدر | PASS group | PASS group |
| jakh.project.actual.feed / source_group / 986 | Source | المصدر | PASS group | PASS group |
| jakh.project.budget.revision / date_period / 915 | Date | التاريخ | PASS month | PASS month |
| jakh.project.budget.revision / group_date_month / 915 | Date (month) | التاريخ (شهرياً) | PASS group | PASS group |
| jakh.project.budget.revision / group_project_id / 915 | Project | المشروع | PASS group | PASS group |
| jakh.project.budget.revision / group_state / 915 | Status | الحالة | PASS group | PASS group |
| jakh.project.budget.revision / group_wbs_id / 915 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.budget.revision / mine / 915 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.budget.revision / state_approved / 915 | Approved | معتمد | PASS filter | PASS filter |
| jakh.project.budget.revision / state_draft / 915 | Draft | مسودة | PASS filter | PASS filter |
| jakh.project.budget.revision / state_rejected / 915 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.project.budget.revision / state_submitted / 915 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.project.budget.revision / to_approve / 915 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.project.contract / group_partner_id / 912 | Client | العميل | PASS group | PASS group |
| jakh.project.contract / group_project_id / 912 | Project | المشروع | PASS group | PASS group |
| jakh.project.contract / group_state / 912 | Status | الحالة | PASS group | PASS group |
| jakh.project.contract / mine / 912 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.contract / state_active / 912 | Active | سارية | PASS filter | PASS filter |
| jakh.project.contract / state_closed / 912 | Closed | مقفلة | PASS filter | PASS filter |
| jakh.project.contract / state_draft / 912 | Draft | مسودة | PASS filter | PASS filter |
| jakh.project.control.entry / actuals / 1070 | Actual costs | التكاليف الفعلية | PASS filter | PASS filter |
| jakh.project.control.entry / actuals / 918 | Actual costs | التكاليف الفعلية | PASS filter | PASS filter |
| jakh.project.control.entry / actuals / 972 | Actual costs | التكاليف الفعلية | PASS filter | PASS filter |
| jakh.project.control.entry / commitments / 1070 | Commitments | الالتزامات | PASS filter | PASS filter |
| jakh.project.control.entry / commitments / 918 | Commitments | الالتزامات | PASS filter | PASS filter |
| jakh.project.control.entry / commitments / 972 | Commitments | الالتزامات | PASS filter | PASS filter |
| jakh.project.control.entry / date / 1070 | Date | التاريخ | PASS month | PASS month |
| jakh.project.control.entry / date / 918 | Date | التاريخ | PASS month | PASS month |
| jakh.project.control.entry / date / 972 | Date | التاريخ | PASS month | PASS month |
| jakh.project.control.entry / group_cost_source / 1070 | Cost source | مصدر التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_cost_source / 918 | Cost source | مصدر التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_cost_source / 972 | Cost source | مصدر التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_cost_type / 1070 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_cost_type / 918 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_cost_type / 972 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.control.entry / group_entry_type / 1070 | Entry type | نوع القيد | PASS group | PASS group |
| jakh.project.control.entry / group_entry_type / 918 | Entry type | نوع القيد | PASS group | PASS group |
| jakh.project.control.entry / group_entry_type / 972 | Entry type | نوع القيد | PASS group | PASS group |
| jakh.project.control.entry / group_equipment / 1070 | Equipment | المعدة | PASS group | PASS group |
| jakh.project.control.entry / group_equipment / 918 | Equipment | المعدة | PASS group | PASS group |
| jakh.project.control.entry / group_equipment / 972 | Equipment | المعدة | PASS group | PASS group |
| jakh.project.control.entry / group_month / 1070 | Month | الشهر | PASS group | PASS group |
| jakh.project.control.entry / group_month / 918 | Month | الشهر | PASS group | PASS group |
| jakh.project.control.entry / group_month / 972 | Month | الشهر | PASS group | PASS group |
| jakh.project.control.entry / group_partner / 1070 | Supplier | المورد | PASS group | PASS group |
| jakh.project.control.entry / group_partner / 918 | Supplier | المورد | PASS group | PASS group |
| jakh.project.control.entry / group_partner / 972 | Supplier | المورد | PASS group | PASS group |
| jakh.project.control.entry / group_project / 1070 | Project | المشروع | PASS group | PASS group |
| jakh.project.control.entry / group_project / 918 | Project | المشروع | PASS group | PASS group |
| jakh.project.control.entry / group_project / 972 | Project | المشروع | PASS group | PASS group |
| jakh.project.control.entry / group_wbs / 1070 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.control.entry / group_wbs / 918 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.control.entry / group_wbs / 972 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.control.entry / receipts / 1070 | Received | مستلم | PASS filter | PASS filter |
| jakh.project.control.entry / receipts / 918 | Received | مستلم | PASS filter | PASS filter |
| jakh.project.control.entry / receipts / 972 | Received | مستلم | PASS filter | PASS filter |
| jakh.project.control.entry / revisions / 1070 | Budget revisions | تعديلات الميزانية | PASS filter | PASS filter |
| jakh.project.control.entry / revisions / 918 | Budget revisions | تعديلات الميزانية | PASS filter | PASS filter |
| jakh.project.control.entry / revisions / 972 | Budget revisions | تعديلات الميزانية | PASS filter | PASS filter |
| jakh.project.correspondence / by_kind / 1046 | Record Type | نوع السجل | PASS group | PASS group |
| jakh.project.correspondence / by_kind / 1047 | Record Type | نوع السجل | PASS group | PASS group |
| jakh.project.correspondence / by_kind / 1048 | Record Type | نوع السجل | PASS group | PASS group |
| jakh.project.correspondence / by_owner / 1046 | Action Owner | المسؤول عن الإجراء | PASS group | PASS group |
| jakh.project.correspondence / by_owner / 1047 | Action Owner | المسؤول عن الإجراء | PASS group | PASS group |
| jakh.project.correspondence / by_owner / 1048 | Action Owner | المسؤول عن الإجراء | PASS group | PASS group |
| jakh.project.correspondence / by_project / 1046 | Project | Project | PASS group | PASS group |
| jakh.project.correspondence / by_project / 1047 | Project | Project | PASS group | PASS group |
| jakh.project.correspondence / by_project / 1048 | Project | Project | PASS group | PASS group |
| jakh.project.correspondence / incoming / 1046 | Incoming | وارد | PASS filter | PASS filter |
| jakh.project.correspondence / incoming / 1047 | Incoming | وارد | PASS filter | PASS filter |
| jakh.project.correspondence / incoming / 1048 | Incoming | وارد | PASS filter | PASS filter |
| jakh.project.correspondence / mailbox_drafts / 1046 | Mailbox Drafts | مسودات البريد الوارد | PASS filter | PASS filter |
| jakh.project.correspondence / mailbox_drafts / 1047 | Mailbox Drafts | مسودات البريد الوارد | PASS filter | PASS filter |
| jakh.project.correspondence / mailbox_drafts / 1048 | Mailbox Drafts | مسودات البريد الوارد | PASS filter | PASS filter |
| jakh.project.correspondence / my_actions / 1046 | My Open Responses | الردود المفتوحة المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / my_actions / 1047 | My Open Responses | الردود المفتوحة المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / my_actions / 1048 | My Open Responses | الردود المفتوحة المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / my_approvals / 1046 | My Pending Approvals | الموافقات المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / my_approvals / 1047 | My Pending Approvals | الموافقات المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / my_approvals / 1048 | My Pending Approvals | الموافقات المسندة إليّ | PASS filter | PASS filter |
| jakh.project.correspondence / outgoing / 1046 | Outgoing | صادر | PASS filter | PASS filter |
| jakh.project.correspondence / outgoing / 1047 | Outgoing | صادر | PASS filter | PASS filter |
| jakh.project.correspondence / outgoing / 1048 | Outgoing | صادر | PASS filter | PASS filter |
| jakh.project.correspondence / overdue / 1046 | Overdue Responses | الردود المتأخرة | PASS filter | PASS filter |
| jakh.project.correspondence / overdue / 1047 | Overdue Responses | الردود المتأخرة | PASS filter | PASS filter |
| jakh.project.correspondence / overdue / 1048 | Overdue Responses | الردود المتأخرة | PASS filter | PASS filter |
| jakh.project.cost.analysis / date / 960 | Month | الشهر | PASS month | PASS month |
| jakh.project.cost.analysis / group_boq / 960 | BOQ item | بند جدول الكميات | PASS group | PASS group |
| jakh.project.cost.analysis / group_cost_source / 960 | Cost source | مصدر التكلفة | PASS group | PASS group |
| jakh.project.cost.analysis / group_cost_type / 960 | Cost type | نوع التكلفة | PASS group | PASS group |
| jakh.project.cost.analysis / group_month / 960 | Month | الشهر | PASS group | PASS group |
| jakh.project.cost.analysis / group_project / 960 | Project | المشروع | PASS group | PASS group |
| jakh.project.cost.analysis / group_wbs / 960 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.cost.analysis / not_by_type / 960 | Not by cost type | غير مصنّف حسب نوع التكلفة | PASS filter | PASS filter |
| jakh.project.cost.analysis / prelims / 960 | Preliminaries | الأعمال التمهيدية | PASS filter | PASS filter |
| jakh.project.final.account / group_project_id / 937 | Project | المشروع | PASS group | PASS group |
| jakh.project.final.account / group_state / 937 | Status | الحالة | PASS group | PASS group |
| jakh.project.final.account / mine / 937 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.final.account / state_approved / 937 | Approved | معتمد | PASS filter | PASS filter |
| jakh.project.final.account / state_closed / 937 | Closed | مقفلة | PASS filter | PASS filter |
| jakh.project.final.account / state_draft / 937 | Draft | مسودة | PASS filter | PASS filter |
| jakh.project.final.account / state_reopened / 937 | Reopened | أعيد فتحه | PASS filter | PASS filter |
| jakh.project.final.account / state_submitted / 937 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.project.final.account / to_approve / 937 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.project.forecast / as_of_date_period / 916 | As of | حتى تاريخ | PASS month | PASS month |
| jakh.project.forecast / as_of_date_period / 985 | As of | حتى تاريخ | PASS month | PASS month |
| jakh.project.forecast / current / 916 | Used by the cost report | يستخدمه تقرير التكلفة | PASS filter | PASS filter |
