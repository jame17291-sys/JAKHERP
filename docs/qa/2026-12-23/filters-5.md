# Search filters and grouping 5

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Server-side queries using synthetic data. A pass means the domain or grouping executed. It does not establish that every matching business record was returned. Date fields use monthly grouping or December 2026 bounds. Context-dependent filters used the synthetic user. OPEN includes property groupings without configured properties and expressions that could not be resolved.

| Model / filter / action | English label | Arabic label | EN | AR |
| --- | --- | --- | --- | --- |
| jakh.project.forecast / current / 985 | Used by the cost report | يستخدمه تقرير التكلفة | PASS filter | PASS filter |
| jakh.project.forecast / group_as_of_date_month / 916 | As of (month) | حتى تاريخ (شهرياً) | PASS group | PASS group |
| jakh.project.forecast / group_as_of_date_month / 985 | As of (month) | حتى تاريخ (شهرياً) | PASS group | PASS group |
| jakh.project.forecast / group_project_id / 916 | Project | المشروع | PASS group | PASS group |
| jakh.project.forecast / group_project_id / 985 | Project | المشروع | PASS group | PASS group |
| jakh.project.forecast / group_state / 916 | Status | الحالة | PASS group | PASS group |
| jakh.project.forecast / group_state / 985 | Status | الحالة | PASS group | PASS group |
| jakh.project.forecast / group_wbs_id / 916 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.forecast / group_wbs_id / 985 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.project.forecast / mine / 916 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.forecast / mine / 985 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.forecast / state_approved / 916 | Approved | معتمد | PASS filter | PASS filter |
| jakh.project.forecast / state_approved / 985 | Approved | معتمد | PASS filter | PASS filter |
| jakh.project.forecast / state_draft / 916 | Draft | مسودة | PASS filter | PASS filter |
| jakh.project.forecast / state_draft / 985 | Draft | مسودة | PASS filter | PASS filter |
| jakh.project.forecast / state_rejected / 916 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.project.forecast / state_rejected / 985 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.project.forecast / state_submitted / 916 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.project.forecast / state_submitted / 985 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.project.forecast / to_approve / 916 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.project.forecast / to_approve / 985 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.project.onboarding / direct / 1118 | Direct award | ترسية مباشرة | PASS filter | PASS filter |
| jakh.project.onboarding / group_path / 1118 | Route | المسار | PASS group | PASS group |
| jakh.project.onboarding / mine / 1118 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.project.onboarding / tender / 1118 | From a tender | من مناقصة | PASS filter | PASS filter |
| jakh.project.party / active_parties / 1032 | Appointed | معيَّن | PASS filter | PASS filter |
| jakh.project.party / consultants / 1032 | Engineer and sub-consultants | المهندس والاستشاريون الفرعيون | PASS filter | PASS filter |
| jakh.project.party / group_project / 1032 | Project | المشروع | PASS group | PASS group |
| jakh.project.party / group_role / 1032 | Role | الدور | PASS group | PASS group |
| jakh.project.party / owners / 1032 | Employer side | جهة صاحب العمل | PASS filter | PASS filter |
| jakh.project.portfolio.summary / alerts / 993 | With open exceptions | بها استثناءات مفتوحة | PASS filter | PASS filter |
| jakh.project.portfolio.summary / fade / 993 | Margin fade | تراجع الهامش | PASS filter | PASS filter |
| jakh.project.portfolio.summary / funded / 993 | Projects with financial activity | Projects with financial activity | PASS filter | PASS filter |
| jakh.project.portfolio.summary / group_company / 993 | Company | الشركة | PASS group | PASS group |
| jakh.project.portfolio.summary / loss / 993 | Forecast loss | خسارة متوقعة | PASS filter | PASS filter |
| jakh.project.threshold.alert / by_project / 954 | Project | المشروع | PASS group | PASS group |
| jakh.project.threshold.alert / escalated / 954 | Escalated | تم التصعيد | PASS filter | PASS filter |
| jakh.project.threshold.alert / open / 954 | Open exceptions | الاستثناءات المفتوحة | PASS filter | PASS filter |
| jakh.project.variation / owner / 914 | Owner | المالك | PASS filter | PASS filter |
| jakh.project.variation / pending / 914 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.project.variation / project_group / 914 | Project | المشروع | PASS group | PASS group |
| jakh.project.variation / state_group / 914 | Status | الحالة | PASS group | PASS group |
| jakh.project.variation / subcontract / 914 | Subcontract | مقاولة من الباطن | PASS filter | PASS filter |
| jakh.purchase.request / group_project_id / 911 | Project | المشروع | PASS group | PASS group |
| jakh.purchase.request / group_project_id / 988 | Project | المشروع | PASS group | PASS group |
| jakh.purchase.request / group_required_date_month / 911 | Required date (month) | التاريخ المطلوب (شهرياً) | PASS group | PASS group |
| jakh.purchase.request / group_required_date_month / 988 | Required date (month) | التاريخ المطلوب (شهرياً) | PASS group | PASS group |
| jakh.purchase.request / group_state / 911 | Status | الحالة | PASS group | PASS group |
| jakh.purchase.request / group_state / 988 | Status | الحالة | PASS group | PASS group |
| jakh.purchase.request / group_supplier_id / 911 | Supplier | المورد | PASS group | PASS group |
| jakh.purchase.request / group_supplier_id / 988 | Supplier | المورد | PASS group | PASS group |
| jakh.purchase.request / group_wbs_id / 911 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.purchase.request / group_wbs_id / 988 | WBS | هيكل تجزئة العمل | PASS group | PASS group |
| jakh.purchase.request / mine / 911 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.purchase.request / mine / 988 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.purchase.request / required_date_period / 911 | Required date | التاريخ المطلوب | PASS month | PASS month |
| jakh.purchase.request / required_date_period / 988 | Required date | التاريخ المطلوب | PASS month | PASS month |
| jakh.purchase.request / state_approved / 911 | Approved | معتمد | PASS filter | PASS filter |
| jakh.purchase.request / state_approved / 988 | Approved | معتمد | PASS filter | PASS filter |
| jakh.purchase.request / state_cancelled / 911 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.purchase.request / state_cancelled / 988 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.purchase.request / state_draft / 911 | Draft | مسودة | PASS filter | PASS filter |
| jakh.purchase.request / state_draft / 988 | Draft | مسودة | PASS filter | PASS filter |
| jakh.purchase.request / state_released / 911 | Released to purchase order | محوّلة إلى أمر شراء | PASS filter | PASS filter |
| jakh.purchase.request / state_released / 988 | Released to purchase order | محوّلة إلى أمر شراء | PASS filter | PASS filter |
| jakh.purchase.request / state_submitted / 911 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.purchase.request / state_submitted / 988 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.purchase.request / to_approve / 911 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.purchase.request / to_approve / 988 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.report.catalogue / available / 863 | Available | متاح | PASS filter | PASS filter |
| jakh.report.catalogue / group_plan / 863 | Plan | الخطة | PASS group | PASS group |
| jakh.report.catalogue / group_section / 863 | Subject | الموضوع | PASS group | PASS group |
| jakh.report.catalogue / group_status / 863 | Status | الحالة | PASS group | PASS group |
| jakh.report.catalogue / later / 863 | Not built yet | لم يُنشأ بعد | PASS filter | PASS filter |
| jakh.report.catalogue / native / 863 | Built-in reports | التقارير المدمجة | PASS filter | PASS filter |
| jakh.resource.assignment / group_project_id / 930 | Project | المشروع | PASS group | PASS group |
| jakh.resource.assignment / group_project_id / 991 | Project | المشروع | PASS group | PASS group |
| jakh.resource.assignment / group_resource_id / 930 | Resource | المورد | PASS group | PASS group |
| jakh.resource.assignment / group_resource_id / 991 | Resource | المورد | PASS group | PASS group |
| jakh.resource.assignment / group_start_at_month / 930 | Start (month) | البداية (شهرياً) | PASS group | PASS group |
| jakh.resource.assignment / group_start_at_month / 991 | Start (month) | البداية (شهرياً) | PASS group | PASS group |
| jakh.resource.assignment / group_state / 930 | Status | الحالة | PASS group | PASS group |
| jakh.resource.assignment / group_state / 991 | Status | الحالة | PASS group | PASS group |
| jakh.resource.assignment / mine / 930 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.resource.assignment / mine / 991 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.resource.assignment / start_at_period / 930 | Start | البداية | PASS month | PASS month |
| jakh.resource.assignment / start_at_period / 991 | Start | البداية | PASS month | PASS month |
| jakh.resource.assignment / state_approved / 930 | Approved | معتمد | PASS filter | PASS filter |
| jakh.resource.assignment / state_approved / 991 | Approved | معتمد | PASS filter | PASS filter |
| jakh.resource.assignment / state_cancelled / 930 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.resource.assignment / state_cancelled / 991 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.resource.assignment / state_completed / 930 | Completed | مكتملة | PASS filter | PASS filter |
| jakh.resource.assignment / state_completed / 991 | Completed | مكتملة | PASS filter | PASS filter |
| jakh.resource.assignment / state_draft / 930 | Draft | مسودة | PASS filter | PASS filter |
| jakh.resource.assignment / state_draft / 991 | Draft | مسودة | PASS filter | PASS filter |
| jakh.resource.charge / accepted / 1058 | Accepted | مقبول | PASS filter | PASS filter |
| jakh.resource.charge / corrections / 1058 | Corrections | التصحيحات | PASS filter | PASS filter |
| jakh.resource.charge / group_equipment / 1058 | Machine | الآلة | PASS group | PASS group |
| jakh.resource.charge / group_month / 1058 | Month | الشهر | PASS group | PASS group |
| jakh.resource.charge / group_project / 1058 | Project | المشروع | PASS group | PASS group |
| jakh.resource.charge / group_state / 1058 | Status | الحالة | PASS group | PASS group |
| jakh.resource.charge / items / 1058 | Items lent to projects | المواد المُعارة للمشاريع | PASS filter | PASS filter |
| jakh.resource.charge / period / 1058 | Period | الفترة | PASS month | PASS month |
| jakh.resource.charge / prepared / 1058 | Waiting for Finance | بانتظار المالية | PASS filter | PASS filter |
| jakh.resource.charge / rejected / 1058 | Rejected by Finance | رفضته المالية | PASS filter | PASS filter |
| jakh.returnable.writeoff / done / 1063 | Charged | محمّلة | PASS filter | PASS filter |
| jakh.returnable.writeoff / group_project / 1063 | Project | المشروع | PASS group | PASS group |
| jakh.returnable.writeoff / to_approve / 1063 | To approve | للاعتماد | PASS filter | PASS filter |
| jakh.returnable.writeoff / to_confirm / 1063 | To confirm | بانتظار التأكيد | PASS filter | PASS filter |
| jakh.rfi / group_court / 1033 | Ball in court | لدى من الإجراء | PASS group | PASS group |
| jakh.rfi / group_project / 1033 | Project | المشروع | PASS group | PASS group |
| jakh.rfi / group_state / 1033 | Status | الحالة | PASS group | PASS group |
| jakh.rfi / impact / 1033 | Cost or time impact | أثر على التكلفة أو المدة | PASS filter | PASS filter |
| jakh.rfi / open / 1033 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.rfi / overdue / 1033 | Overdue | متأخر | PASS filter | PASS filter |
| jakh.rfi / with_engineer / 1033 | With the Engineer | لدى المهندس | PASS filter | PASS filter |
| jakh.schedule.activity / complete / 983 | Complete | مكتمل | PASS filter | PASS filter |
| jakh.schedule.activity / critical / 983 | Critical | حرج | PASS filter | PASS filter |
| jakh.schedule.activity / finish_period / 983 | Finish | النهاية | PASS month | PASS month |
| jakh.schedule.activity / group_project / 983 | Project | Project | PASS group | PASS group |
| jakh.schedule.activity / group_status / 983 | Status | Status | PASS group | PASS group |
| jakh.schedule.activity / group_wbs / 983 | WBS line | بند هيكل تجزئة العمل | PASS group | PASS group |
| jakh.schedule.activity / in_progress / 983 | In progress | قيد التنفيذ | PASS filter | PASS filter |
| jakh.schedule.activity / late / 983 | Finishing late | متأخر الإنجاز | PASS filter | PASS filter |
| jakh.schedule.activity / milestones / 983 | Milestones | المعالم الرئيسية | PASS filter | PASS filter |
| jakh.schedule.activity / not_started / 983 | Not started | لم يبدأ | PASS filter | PASS filter |
| jakh.site.diary / by_month / 939 | Month | Month | PASS group | PASS group |
| jakh.site.diary / by_month / 992 | Month | Month | PASS group | PASS group |
| jakh.site.diary / by_project / 939 | Project | Project | PASS group | PASS group |
| jakh.site.diary / by_project / 992 | Project | Project | PASS group | PASS group |
| jakh.site.diary / delays / 939 | With delays | مع تأخيرات | PASS filter | PASS filter |
| jakh.site.diary / delays / 992 | With delays | مع تأخيرات | PASS filter | PASS filter |
| jakh.site.diary / draft / 939 | Draft | Draft | PASS filter | PASS filter |
| jakh.site.diary / draft / 992 | Draft | Draft | PASS filter | PASS filter |
| jakh.site.diary / to_approve / 939 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.site.diary / to_approve / 992 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.site.receipt / by_project / 941 | Project | Project | PASS group | PASS group |
| jakh.site.receipt / draft / 941 | Draft | Draft | PASS filter | PASS filter |
| jakh.site.receipt / waiting / 941 | Waiting for stores | بانتظار المخازن | PASS filter | PASS filter |
| jakh.site.resource / archived / 929 | Archived | مؤرشفة | PASS filter | PASS filter |
| jakh.site.resource / group_kind / 929 | Kind | نوع المصدر | PASS group | PASS group |
| jakh.site.resource / group_ownership / 929 | Ownership | الملكية | PASS group | PASS group |
| jakh.site.resource / labour / 929 | Labour | العمالة | PASS filter | PASS filter |
| jakh.site.resource / mine / 929 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.site.resource / not_owned / 929 | Not owned | غير مملوكة للشركة | PASS filter | PASS filter |
| jakh.site.resource / owned / 929 | Company-owned | مملوكة للشركة | PASS filter | PASS filter |
| jakh.site.resource / plant / 929 | Plant | المعدات والآليات | PASS filter | PASS filter |
| jakh.subcontract.amendment / pending / 932 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.subcontract.amendment / project_group / 932 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.amendment / status_group / 932 | Status | الحالة | PASS group | PASS group |
| jakh.subcontract.application / group_partner_id / 1031 | Subcontractor | مقاول الباطن | PASS group | PASS group |
| jakh.subcontract.application / group_period_end_month / 1031 | Period end (month) | نهاية الفترة (شهرياً) | PASS group | PASS group |
| jakh.subcontract.application / group_project_id / 1031 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.application / group_state / 1031 | Status | الحالة | PASS group | PASS group |
| jakh.subcontract.application / period_end_period / 1031 | Period end | نهاية الفترة | PASS month | PASS month |
| jakh.subcontract.application / state_accepted / 1031 | Accepted | مقبول | PASS filter | PASS filter |
| jakh.subcontract.application / state_rejected / 1031 | Rejected | مرفوض | PASS filter | PASS filter |
| jakh.subcontract.application / state_submitted / 1031 | To review | للمراجعة | PASS filter | PASS filter |
| jakh.subcontract.finance.agreement / active / 942 | Active | سارية | PASS filter | PASS filter |
| jakh.subcontract.finance.agreement / project_group / 942 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.finance.agreement / supplier_group / 942 | Supplier | المورد | PASS group | PASS group |
| jakh.subcontract.payment.certificate / date_period / 943 | Certificate date | تاريخ المستخلص | PASS month | PASS month |
| jakh.subcontract.payment.certificate / group_agreement_id / 943 | Agreement | الاتفاقية المالية | PASS group | PASS group |
| jakh.subcontract.payment.certificate / group_date_month / 943 | Certificate date (month) | تاريخ المستخلص (شهرياً) | PASS group | PASS group |
| jakh.subcontract.payment.certificate / group_project_id / 943 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.payment.certificate / group_state / 943 | Status | الحالة | PASS group | PASS group |
| jakh.subcontract.payment.certificate / mine / 943 | Created by me | أنشأتها أنا | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / state_approved / 943 | Approved | معتمد | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / state_billed / 943 | Billed | مفوترة للمورد | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / state_cancelled / 943 | Cancelled | ملغى | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / state_draft / 943 | Draft | مسودة | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / state_submitted / 943 | Submitted | مقدّم للاعتماد | PASS filter | PASS filter |
| jakh.subcontract.payment.certificate / to_approve / 943 | Waiting for approval | بانتظار الموافقة | PASS filter | PASS filter |
| jakh.subcontract.service.entry / pending / 919 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.subcontract.service.entry / pending / 989 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.subcontract.service.entry / project_group / 919 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.service.entry / project_group / 989 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.service.entry / status_group / 919 | Status | الحالة | PASS group | PASS group |
| jakh.subcontract.service.entry / status_group / 989 | Status | الحالة | PASS group | PASS group |
| jakh.subcontract.service.entry / supplier_group / 919 | Supplier | المورد | PASS group | PASS group |
| jakh.subcontract.service.entry / supplier_group / 989 | Supplier | المورد | PASS group | PASS group |
| jakh.subcontract.service.reversal / pending / 931 | Awaiting approval | بانتظار الاعتماد | PASS filter | PASS filter |
| jakh.subcontract.service.reversal / project_group / 931 | Project | المشروع | PASS group | PASS group |
| jakh.subcontract.service.reversal / status_group / 931 | Status | الحالة | PASS group | PASS group |
| jakh.submittal / group_code / 1034 | Review code | رمز المراجعة | PASS group | PASS group |
| jakh.submittal / group_code / 1040 | Review code | رمز المراجعة | PASS group | PASS group |
| jakh.submittal / group_code / 1041 | Review code | رمز المراجعة | PASS group | PASS group |
| jakh.submittal / group_code / 1042 | Review code | رمز المراجعة | PASS group | PASS group |
| jakh.submittal / group_court / 1034 | Ball in court | لدى من الإجراء | PASS group | PASS group |
| jakh.submittal / group_court / 1040 | Ball in court | لدى من الإجراء | PASS group | PASS group |
| jakh.submittal / group_court / 1041 | Ball in court | لدى من الإجراء | PASS group | PASS group |
| jakh.submittal / group_court / 1042 | Ball in court | لدى من الإجراء | PASS group | PASS group |
| jakh.submittal / group_project / 1034 | Project | المشروع | PASS group | PASS group |
| jakh.submittal / group_project / 1040 | Project | المشروع | PASS group | PASS group |
| jakh.submittal / group_project / 1041 | Project | المشروع | PASS group | PASS group |
| jakh.submittal / group_project / 1042 | Project | المشروع | PASS group | PASS group |
| jakh.submittal / open / 1034 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.submittal / open / 1040 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.submittal / open / 1041 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.submittal / open / 1042 | Open | المفتوحة | PASS filter | PASS filter |
| jakh.submittal / overdue / 1034 | Overdue | متأخر | PASS filter | PASS filter |
| jakh.submittal / overdue / 1040 | Overdue | متأخر | PASS filter | PASS filter |
| jakh.submittal / overdue / 1041 | Overdue | متأخر | PASS filter | PASS filter |
| jakh.submittal / overdue / 1042 | Overdue | متأخر | PASS filter | PASS filter |
| jakh.submittal / resubmit / 1034 | To resubmit (C or D) | للإعادة (C أو D) | PASS filter | PASS filter |
| jakh.submittal / resubmit / 1040 | To resubmit (C or D) | للإعادة (C أو D) | PASS filter | PASS filter |
| jakh.submittal / resubmit / 1041 | To resubmit (C or D) | للإعادة (C أو D) | PASS filter | PASS filter |
| jakh.submittal / resubmit / 1042 | To resubmit (C or D) | للإعادة (C أو D) | PASS filter | PASS filter |
| jakh.submittal / with_engineer / 1034 | With the Engineer | لدى المهندس | PASS filter | PASS filter |
| jakh.submittal / with_engineer / 1040 | With the Engineer | لدى المهندس | PASS filter | PASS filter |
| jakh.submittal / with_engineer / 1041 | With the Engineer | لدى المهندس | PASS filter | PASS filter |
| jakh.submittal / with_engineer / 1042 | With the Engineer | لدى المهندس | PASS filter | PASS filter |
| jakh.tender.clarification / answered / 896 | Answered | تم الرد | PASS filter | PASS filter |
| jakh.tender.clarification / group_lead / 896 | Tender | المناقصة | PASS group | PASS group |
| jakh.tender.clarification / open / 896 | Waiting for answer | بانتظار الرد | PASS filter | PASS filter |
| jakh.training.assignment / awaiting / 1081 | Awaiting completion | بانتظار الإكمال | PASS filter | PASS filter |
| jakh.training.assignment / by_course / 1081 | Course | الدورة | PASS group | PASS group |
| jakh.training.assignment / by_project / 1081 | Project | المشروع | PASS group | PASS group |
| jakh.training.assignment / expired / 1081 | Renewal due | حان التجديد | PASS filter | PASS filter |
| jakh.training.assignment / my_learning / 1081 | My learning | تعلمي | PASS filter | PASS filter |
| jakh.vat.return.summary / date / 996 | Return period | Return period | PASS month | PASS month |
| jakh.vat.return.summary / group_box / 996 | Box | الخانة | PASS group | PASS group |
| jakh.vat.return.summary / group_company / 996 | Company | الشركة | PASS group | PASS group |
| jakh.vat.return.summary / group_period / 996 | Return period | Return period | PASS group | PASS group |
| jakh.wbs / group_cost_code_id / 841 | Cost code | رمز التكلفة | PASS group | PASS group |
| jakh.wbs / group_parent_id / 841 | Parent | العنصر الرئيسي | PASS group | PASS group |
| jakh.wbs / group_prelims_heading / 841 | Preliminaries heading | عنوان الأعمال التمهيدية | PASS group | PASS group |
| jakh.wbs / group_project_id / 841 | Project | المشروع | PASS group | PASS group |
| jakh.wbs / group_state / 841 | Status | الحالة | PASS group | PASS group |
| jakh.wbs / posting / 841 | Lines that carry cost | البنود التي تحمل التكلفة | PASS filter | PASS filter |
| jakh.wbs / prelims / 841 | Preliminaries | الأعمال التمهيدية | PASS filter | PASS filter |
| jakh.wbs / state_draft / 841 | Draft | مسودة | PASS filter | PASS filter |
| jakh.wbs / state_released / 841 | Released | مُفرج عنه | PASS filter | PASS filter |
| jakh.wbs / summary / 841 | Summary lines | البنود التجميعية | PASS filter | PASS filter |
| jakh.wbs.budget.line / group_product_id / 961 | Product | Product | PASS group | PASS group |
| jakh.wbs.budget.line / group_product_id / 980 | Product | Product | PASS group | PASS group |
| jakh.wbs.budget.line / group_project_id / 961 | Project | Project | PASS group | PASS group |
| jakh.wbs.budget.line / group_project_id / 980 | Project | Project | PASS group | PASS group |
| jakh.wbs.budget.line / linked / 961 | Linked to a product | مرتبطة بمنتج | PASS filter | PASS filter |
| jakh.wbs.budget.line / linked / 980 | Linked to a product | مرتبطة بمنتج | PASS filter | PASS filter |
| jakh.wbs.budget.line / unlinked / 961 | No product yet | بلا منتج بعد | PASS filter | PASS filter |
| jakh.wbs.budget.line / unlinked / 980 | No product yet | بلا منتج بعد | PASS filter | PASS filter |
| mail.activity / activities_overdue / 839 | Overdue | متأخر | PASS filter | PASS filter |
| mail.activity / activities_today / 839 | Today | اليوم | PASS filter | PASS filter |
| mail.activity / activities_upcoming_all / 839 | Future | المستقبل | PASS filter | PASS filter |
| mail.activity / activittype / 839 | Activity Type | نوع النشاط | PASS group | PASS group |
| mail.activity / createdby / 839 | Created By | أنشئ بواسطة | PASS group | PASS group |
| mail.activity / date_deadline / 839 | Deadline | الموعد النهائي | PASS group | PASS group |
| mail.activity / filter_activities_my / 839 | My Activities | أنشطتي | PASS filter | PASS filter |
| mail.activity / filter_archived / 839 | Done | منتهي | PASS filter | PASS filter |
| mail.activity / filter_date_deadline_tomorrow / 839 | Tomorrow | غدًا | PASS filter | PASS filter |
| mail.activity / filter_date_deadline_week / 839 | This week | هذا الأسبوع | PASS filter | PASS filter |
| mail.activity / filter_requests_my / 839 | My Requests | My Requests | PASS filter | PASS filter |
| mail.activity / filter_role_my / 839 | To Assign | To Assign | PASS filter | PASS filter |
| mail.activity / filter_user_id_no_user / 839 | Unassigned Activities | الأنشطة التي لم يتم إسنادها | PASS filter | PASS filter |
| mail.activity / group_by_res_model_id / 839 | Document Model | نموذج المستند | PASS group | PASS group |
| mail.activity / group_by_user_id / 839 | Assigned To | مُسنَد إلى | PASS group | PASS group |
| mail.activity.plan / filter_inactive / 395 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.plan / filter_inactive / 409 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.plan / filter_inactive / 476 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.plan / filter_inactive / 659 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.plan / group_by_model / 395 | Model | النموذج | PASS filter | PASS filter |
| mail.activity.plan / group_by_model / 409 | Model | النموذج | PASS filter | PASS filter |
| mail.activity.plan / group_by_model / 476 | Model | النموذج | PASS filter | PASS filter |
| mail.activity.plan / group_by_model / 659 | Model | النموذج | PASS filter | PASS filter |
| mail.activity.type / archived / 197 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.type / archived / 263 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.type / archived / 477 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.activity.type / archived / 658 | Archived | مؤرشف | PASS filter | PASS filter |
| mail.canned.response / filter_create_uid / 134 | Private | خاص | PASS filter | PASS filter |
| mail.canned.response / filter_is_shared / 134 | Shared | مشارك | PASS filter | PASS filter |
| mail.canned.response / group_by_group_ids / 134 | Authorized Groups | المجموعات المصرح لها | PASS group | PASS group |
| mail.message / account_account / 374 | Account | الحساب | PASS filter | PASS filter |
| mail.message / account_move / 374 | Journal Entry | قيد اليومية | PASS filter | PASS filter |
| mail.message / account_tax / 374 | Taxes | الضرائب | PASS filter | PASS filter |
| mail.message / date / 374 | Date | التاريخ | PASS month | PASS month |
| mail.message / group_by_date / 374 | Date | التاريخ | PASS filter | PASS filter |
| mail.message / group_by_res_id / 374 | Updated Data | البيانات التي تم تحديثها | PASS filter | PASS filter |
| mail.message / res_company / 374 | Company | الشركة | PASS filter | PASS filter |
| mail.message / res_partner / 374 | Partners | الشركاء | PASS filter | PASS filter |
| mail.message / restricted_by_audit_trail / 374 | Restricted | مقيد | PASS filter | PASS filter |
| maintenance.equipment / activities_overdue / 219 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| maintenance.equipment / activities_today / 219 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| maintenance.equipment / activities_upcoming_all / 219 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| maintenance.equipment / assigned / 219 | Assigned | تم إسنادها | PASS filter | PASS filter |
| maintenance.equipment / available / 219 | Unassigned | غير مسند | PASS filter | PASS filter |
| maintenance.equipment / category / 219 | Category | الفئة | PASS filter | PASS filter |
| maintenance.equipment / department / 219 | Department | القسم | PASS filter | PASS filter |
| maintenance.equipment / employee / 219 | Employee | الموظف | PASS filter | PASS filter |
| maintenance.equipment / filter_activities_my / 219 | My Activities | أنشطتي | PASS filter | PASS filter |
| maintenance.equipment / group_by_equipment_properties / 219 | Properties | الخصائص | OPEN | OPEN |
| maintenance.equipment / inactive / 219 | Archived | مؤرشف | PASS filter | PASS filter |
| maintenance.equipment / jakh_registered / 219 | In the plant register | في سجل الآليات | PASS filter | PASS filter |
| maintenance.equipment / my / 219 | My Equipment | معداتي | PASS filter | PASS filter |
| maintenance.equipment / owner / 219 | Owner | المالك | PASS filter | PASS filter |
| maintenance.equipment / technicians / 219 | Technician | الفني | PASS filter | PASS filter |
| maintenance.equipment / under_maintenance / 219 | Under Maintenance | قيد الصيانة | PASS filter | PASS filter |
| maintenance.equipment / vehicle / 219 | Vehicle | Vehicle | PASS group | PASS group |
| maintenance.equipment / vendor / 219 | Vendor | المورد | PASS filter | PASS filter |
| maintenance.equipment.category / jakh_by_parent / 221 | Belongs to | ضمن الفئة | PASS group | PASS group |
| maintenance.equipment.category / jakh_by_tracking / 221 | Site tracking | التتبع في الموقع | PASS group | PASS group |
| maintenance.equipment.category / jakh_categories / 221 | Categories | الفئات | PASS filter | PASS filter |
| maintenance.equipment.category / jakh_lifting / 221 | Lifting equipment | معدات رفع | PASS filter | PASS filter |
| maintenance.equipment.category / jakh_types / 221 | Types | الأنواع | PASS filter | PASS filter |
| maintenance.equipment.category / responsible / 221 | Responsible | المسؤول | PASS filter | PASS filter |
| maintenance.request / activities_overdue / 1054 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| maintenance.request / activities_overdue / 213 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| maintenance.request / activities_overdue / 218 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| maintenance.request / activities_today / 1054 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| maintenance.request / activities_today / 213 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| maintenance.request / activities_today / 218 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| maintenance.request / activities_upcoming_all / 1054 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| maintenance.request / activities_upcoming_all / 213 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| maintenance.request / activities_upcoming_all / 218 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| maintenance.request / approved / 1054 | Approved | Approved | PASS filter | PASS filter |
| maintenance.request / approved / 213 | Approved | Approved | PASS filter | PASS filter |
| maintenance.request / approved / 218 | Approved | Approved | PASS filter | PASS filter |
| maintenance.request / assigned / 1054 | Assigned to | تم إسنادها إلى | PASS filter | PASS filter |
| maintenance.request / assigned / 213 | Assigned to | تم إسنادها إلى | PASS filter | PASS filter |
| maintenance.request / assigned / 218 | Assigned to | تم إسنادها إلى | PASS filter | PASS filter |
| maintenance.request / cancelled / 1054 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| maintenance.request / cancelled / 213 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| maintenance.request / cancelled / 218 | Cancelled | تم الإلغاء | PASS filter | PASS filter |
| maintenance.request / category / 1054 | Category | الفئة | PASS filter | PASS filter |
| maintenance.request / category / 213 | Category | الفئة | PASS filter | PASS filter |
| maintenance.request / category / 218 | Category | الفئة | PASS filter | PASS filter |
| maintenance.request / changes_requested / 1054 | Changes Requested | Changes Requested | PASS filter | PASS filter |
| maintenance.request / changes_requested / 213 | Changes Requested | Changes Requested | PASS filter | PASS filter |
| maintenance.request / changes_requested / 218 | Changes Requested | Changes Requested | PASS filter | PASS filter |
| maintenance.request / created_by / 1054 | Created By | أنشئ بواسطة | PASS filter | PASS filter |
| maintenance.request / created_by / 213 | Created By | أنشئ بواسطة | PASS filter | PASS filter |
| maintenance.request / created_by / 218 | Created By | أنشئ بواسطة | PASS filter | PASS filter |
| maintenance.request / done / 1054 | Done | منتهي | PASS filter | PASS filter |
| maintenance.request / done / 213 | Done | منتهي | PASS filter | PASS filter |
| maintenance.request / done / 218 | Done | منتهي | PASS filter | PASS filter |
| maintenance.request / filter_activities_my / 1054 | My Activities | أنشطتي | PASS filter | PASS filter |
| maintenance.request / filter_activities_my / 213 | My Activities | أنشطتي | PASS filter | PASS filter |
| maintenance.request / filter_activities_my / 218 | My Activities | أنشطتي | PASS filter | PASS filter |
| maintenance.request / high_priority / 1054 | High-priority | أولوية عالية | PASS filter | PASS filter |
| maintenance.request / high_priority / 213 | High-priority | أولوية عالية | PASS filter | PASS filter |
| maintenance.request / high_priority / 218 | High-priority | أولوية عالية | PASS filter | PASS filter |
| maintenance.request / in_progress / 1054 | In Progress | قيد التنفيذ | PASS filter | PASS filter |
| maintenance.request / in_progress / 213 | In Progress | قيد التنفيذ | PASS filter | PASS filter |
| maintenance.request / in_progress / 218 | In Progress | قيد التنفيذ | PASS filter | PASS filter |
| maintenance.request / my_maintenances / 1054 | My Maintenances | عمليات الصيانة الخاصة بي | PASS filter | PASS filter |
| maintenance.request / my_maintenances / 213 | My Maintenances | عمليات الصيانة الخاصة بي | PASS filter | PASS filter |
| maintenance.request / my_maintenances / 218 | My Maintenances | عمليات الصيانة الخاصة بي | PASS filter | PASS filter |
| maintenance.request / stages / 1054 | Stage | المرحلة | PASS filter | PASS filter |
| maintenance.request / stages / 213 | Stage | المرحلة | PASS filter | PASS filter |
| maintenance.request / stages / 218 | Stage | المرحلة | PASS filter | PASS filter |
| maintenance.request / todo / 1054 | Open | Open | PASS filter | PASS filter |
| maintenance.request / todo / 213 | Open | Open | PASS filter | PASS filter |
| maintenance.request / todo / 218 | Open | Open | PASS filter | PASS filter |
| maintenance.request / unscheduled / 1054 | Unscheduled | غير مجدول | PASS filter | PASS filter |
| maintenance.request / unscheduled / 213 | Unscheduled | غير مجدول | PASS filter | PASS filter |
| maintenance.request / unscheduled / 218 | Unscheduled | غير مجدول | PASS filter | PASS filter |
| maintenance.team / inactive / 223 | Archived | مؤرشف | PASS filter | PASS filter |
| maintenance.team / inactive / 224 | Archived | مؤرشف | PASS filter | PASS filter |
| payment.provider / archived_provider / 285 | Archived | مؤرشف | PASS filter | PASS filter |
| payment.provider / code / 285 | Provider | المزود | PASS group | PASS group |
| payment.provider / provider_installed / 285 | Installed | تم التثبيت | PASS filter | PASS filter |
| product.product / activities_exception / 570 | Warnings | تحذيرات | PASS filter | PASS filter |
| product.product / activities_exception / 615 | Warnings | تحذيرات | PASS filter | PASS filter |
| product.product / activities_overdue / 570 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| product.product / activities_overdue / 615 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| product.product / activities_today / 570 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| product.product / activities_today / 615 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| product.product / activities_upcoming_all / 570 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| product.product / activities_upcoming_all / 615 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| product.product / combo / 570 | Combo | مجموعة | PASS filter | PASS filter |
| product.product / combo / 615 | Combo | مجموعة | PASS filter | PASS filter |
| product.product / favorites / 570 | Favorites | المفضلات | PASS filter | PASS filter |
| product.product / favorites / 615 | Favorites | المفضلات | PASS filter | PASS filter |
| product.product / filter_activities_my / 570 | My Activities | أنشطتي | PASS filter | PASS filter |
| product.product / filter_activities_my / 615 | My Activities | أنشطتي | PASS filter | PASS filter |
| product.product / filter_to_expense / 570 | Expenses | النفقات | PASS filter | PASS filter |
| product.product / filter_to_expense / 615 | Expenses | النفقات | PASS filter | PASS filter |
| product.product / filter_to_purchase / 570 | Purchase | الشراء | PASS filter | PASS filter |
| product.product / filter_to_purchase / 615 | Purchase | الشراء | PASS filter | PASS filter |
| product.product / filter_to_sell / 570 | Sales | المبيعات | PASS filter | PASS filter |
| product.product / filter_to_sell / 615 | Sales | المبيعات | PASS filter | PASS filter |
| product.product / goods / 570 | Goods | البضائع | PASS filter | PASS filter |
| product.product / goods / 615 | Goods | البضائع | PASS filter | PASS filter |
| product.product / group_by_categ_id / 570 | Product Category | فئة المنتج | PASS group | PASS group |
| product.product / group_by_categ_id / 615 | Product Category | فئة المنتج | PASS group | PASS group |
| product.product / group_by_product_properties / 570 | Product Properties | خصائص المنتج | OPEN | OPEN |
| product.product / group_by_product_properties / 615 | Product Properties | خصائص المنتج | OPEN | OPEN |
| product.product / group_by_product_tmpl_id / 570 | Product | المنتج | PASS group | PASS group |
| product.product / group_by_product_tmpl_id / 615 | Product | المنتج | PASS group | PASS group |
| product.product / group_by_type / 570 | Product Type | نوع المنتج | PASS group | PASS group |
| product.product / group_by_type / 615 | Product Type | نوع المنتج | PASS group | PASS group |
| product.product / inactive / 570 | Archived | مؤرشف | PASS filter | PASS filter |
| product.product / inactive / 615 | Archived | مؤرشف | PASS filter | PASS filter |
| product.product / is_storable / 570 | Tracked Stock | Tracked Stock | PASS filter | PASS filter |
| product.product / is_storable / 615 | Tracked Stock | Tracked Stock | PASS filter | PASS filter |
| product.product / real_stock_available / 570 | Available Products | المنتجات المتوفرة | PASS filter | PASS filter |
| product.product / real_stock_negative / 570 | Negative Forecasted Quantity | الكمية المتوقعة السالبة | PASS filter | PASS filter |
| product.product / services / 570 | Services | الخدمات | PASS filter | PASS filter |
| product.product / services / 615 | Services | الخدمات | PASS filter | PASS filter |
| product.supplierinfo / active / 248 | Active | نشط | PASS filter | PASS filter |
