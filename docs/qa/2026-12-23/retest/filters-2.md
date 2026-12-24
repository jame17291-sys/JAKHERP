# Filter execution · 2

[Retest summary](README.md) · [Original checklist](../README.md)

Each domain, grouping or monthly date range was queried with a synthetic owner. Property checks use a temporary character property on the relevant container. Forecast also passed the web-client domain check. The result measures query execution. Full record-by-record result reconciliation remains outside this check.

| Model / filter / action | English | العربية | EN | AR |
| --- | --- | --- | --- | --- |
| crm.lead / date_closed / 392 | Closed Date | التاريخ المقفل | PASS group | PASS group |
| crm.lead / date_closed_filter / 399 | Date Closed | تاريخ الإغلاق | PASS month | PASS month |
| crm.lead / date_closed_filter / 400 | Date Closed | تاريخ الإغلاق | PASS month | PASS month |
| crm.lead / date_closed_groupby / 399 | Closed Date | التاريخ المقفل | PASS group | PASS group |
| crm.lead / date_closed_groupby / 400 | Closed Date | التاريخ المقفل | PASS group | PASS group |
| crm.lead / date_deadline / 391 | Expected Closing | إقفال متوقع | PASS group | PASS group |
| crm.lead / date_deadline / 392 | Expected Closing | إقفال متوقع | PASS group | PASS group |
| crm.lead / date_deadline / 399 | Expected Closing | إقفال متوقع | PASS group | PASS group |
| crm.lead / date_deadline / 400 | Expected Closing | إقفال متوقع | PASS group | PASS group |
| crm.lead / due_soon / 894 | Due in 14 days | تستحق خلال 14 يوماً | PASS filter | PASS filter |
| crm.lead / filter_active / 399 | Active | نشط | PASS filter | PASS filter |
| crm.lead / filter_active / 400 | Active | نشط | PASS filter | PASS filter |
| crm.lead / filter_activities_my / 389 | My Activities | أنشطتي | PASS filter | PASS filter |
| crm.lead / filter_create_date / 399 |  |  | PASS month | PASS month |
| crm.lead / filter_create_date / 400 |  |  | PASS month | PASS month |
| crm.lead / filter_creation_date / 389 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| crm.lead / filter_date_closed / 389 |  |  | PASS month | PASS month |
| crm.lead / filter_date_deadline / 399 | Expected Closing | إقفال متوقع | PASS month | PASS month |
| crm.lead / filter_date_deadline / 400 | Expected Closing | إقفال متوقع | PASS month | PASS month |
| crm.lead / filter_inactive / 399 | Inactive | غير نشط | PASS filter | PASS filter |
| crm.lead / filter_inactive / 400 | Inactive | غير نشط | PASS filter | PASS filter |
| crm.lead / filter_rotting / 391 | Rotting | قيد الانتظار لفترة طويلة | PASS filter | PASS filter |
| crm.lead / filter_rotting / 392 | Rotting | قيد الانتظار لفترة طويلة | PASS filter | PASS filter |
| crm.lead / filter_won_status_lost / 391 | Lost | ضائع | PASS filter | PASS filter |
| crm.lead / filter_won_status_lost / 392 | Lost | ضائع | PASS filter | PASS filter |
| crm.lead / filter_won_status_lost / 399 | Lost | ضائع | PASS filter | PASS filter |
| crm.lead / filter_won_status_lost / 400 | Lost | ضائع | PASS filter | PASS filter |
| crm.lead / filter_won_status_pending / 391 | Ongoing | جاري | PASS filter | PASS filter |
| crm.lead / filter_won_status_pending / 392 | Ongoing | جاري | PASS filter | PASS filter |
| crm.lead / filter_won_status_won / 391 | Won | تم الفوز بها | PASS filter | PASS filter |
| crm.lead / filter_won_status_won / 392 | Won | تم الفوز بها | PASS filter | PASS filter |
| crm.lead / filter_won_status_won / 399 | Won | تم الفوز بها | PASS filter | PASS filter |
| crm.lead / filter_won_status_won / 400 | Won | تم الفوز بها | PASS filter | PASS filter |
| crm.lead / forecast / 392 | Upcoming Closings | الإقفالات المقبلة | PASS context | PASS context |
| crm.lead / group_by_create_date_day / 391 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / group_by_create_date_day / 392 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / group_by_lead_properties / 389 | Properties | الخصائص | PASS property | PASS property |
| crm.lead / group_by_lead_properties / 391 | Properties | الخصائص | PASS property | PASS property |
| crm.lead / group_by_lead_properties / 392 | Properties | الخصائص | PASS property | PASS property |
| crm.lead / group_client / 894 | Client | العميل | PASS group | PASS group |
| crm.lead / group_estimator / 894 | Estimator | مهندس التكاليف والتقدير | PASS group | PASS group |
| crm.lead / group_status / 894 | Tender status | حالة المناقصة | PASS group | PASS group |
| crm.lead / inactive / 399 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.lead / inactive / 400 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.lead / lost / 389 | Lost | ضائع | PASS filter | PASS filter |
| crm.lead / lost / 894 | Lost | خاسرة | PASS filter | PASS filter |
| crm.lead / lostreason / 391 | Lost Reason | سبب الضياع | PASS group | PASS group |
| crm.lead / lostreason / 392 | Lost Reason | سبب الضياع | PASS group | PASS group |
| crm.lead / lostreason / 399 | Lost Reason | سبب الضياع | PASS group | PASS group |
| crm.lead / lostreason / 400 | Lost Reason | سبب الضياع | PASS group | PASS group |
| crm.lead / medium / 389 | Medium | متوسط | PASS filter | PASS filter |
| crm.lead / medium / 391 | Medium | متوسط | PASS filter | PASS filter |
| crm.lead / medium / 392 | Medium | متوسط | PASS filter | PASS filter |
| crm.lead / medium / 399 | Medium | متوسط | PASS filter | PASS filter |
| crm.lead / medium / 400 | Medium | متوسط | PASS filter | PASS filter |
| crm.lead / month / 389 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / month / 391 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / month / 392 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / month / 399 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / month / 400 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| crm.lead / my / 399 | My Pipeline | مخطط سير عملي | PASS filter | PASS filter |
| crm.lead / my / 400 | My Pipeline | مخطط سير عملي | PASS filter | PASS filter |
| crm.lead / open_opportunities / 391 | Open Opportunities | فرص مفتوحة | PASS filter | PASS filter |
| crm.lead / open_opportunities / 392 | Open Opportunities | فرص مفتوحة | PASS filter | PASS filter |
| crm.lead / overdue_opp / 391 | Overdue Opportunities | الفرص المتأخرة | PASS filter | PASS filter |
| crm.lead / overdue_opp / 392 | Overdue Opportunities | الفرص المتأخرة | PASS filter | PASS filter |
| crm.lead / saleschannel / 389 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.lead / saleschannel / 391 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.lead / saleschannel / 392 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.lead / saleschannel / 399 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.lead / saleschannel / 400 | Sales Team | فريق المبيعات | PASS group | PASS group |
| crm.lead / salesperson / 389 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.lead / salesperson / 391 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.lead / salesperson / 392 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.lead / salesperson / 399 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.lead / salesperson / 400 | Salesperson | مندوب المبيعات | PASS group | PASS group |
| crm.lead / source / 389 | Source | المصدر | PASS filter | PASS filter |
| crm.lead / source / 391 | Source | المصدر | PASS filter | PASS filter |
| crm.lead / source / 392 | Source | المصدر | PASS filter | PASS filter |
| crm.lead / source / 399 | Source | المصدر | PASS filter | PASS filter |
| crm.lead / source / 400 | Source | المصدر | PASS filter | PASS filter |
| crm.lead / stage / 391 | Stage | المرحلة | PASS group | PASS group |
| crm.lead / stage / 392 | Stage | المرحلة | PASS group | PASS group |
| crm.lead / stage / 399 | Stage | المرحلة | PASS group | PASS group |
| crm.lead / stage / 400 | Stage | المرحلة | PASS group | PASS group |
| crm.lead / unassigned / 391 | Unassigned | غير مسند | PASS filter | PASS filter |
| crm.lead / unassigned / 392 | Unassigned | غير مسند | PASS filter | PASS filter |
| crm.lead / unassigned_leads / 389 | Unassigned | غير مسند | PASS filter | PASS filter |
| crm.lead / undecided / 894 | Bid decision pending | قرار التقديم معلّق | PASS filter | PASS filter |
| crm.lead / won / 894 | Won | فائزة | PASS filter | PASS filter |
| crm.lost.reason / filter_active / 383 | Active | نشط | PASS filter | PASS filter |
| crm.lost.reason / inactive / 383 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.team / inactive / 260 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.team / inactive / 261 | Archived | مؤرشف | PASS filter | PASS filter |
| crm.team / team_leader / 260 | Team Leader | قائد الفريق | PASS filter | PASS filter |
| crm.team / team_leader / 261 | Team Leader | قائد الفريق | PASS filter | PASS filter |
| discuss.call.history / expiring_soon / 165 | Deleted within 7 days | يُحذف خلال 7 أيام | PASS filter | PASS filter |
| discuss.call.history / group_project / 165 | Project | المشروع | PASS group | PASS group |
| discuss.call.history / with_recordings / 165 | With recordings | مع تسجيلات | PASS filter | PASS filter |
| discuss.channel / filter_archived / 131 | Archived | مؤرشف | PASS filter | PASS filter |
| discuss.channel / filter_joined / 131 | My Channels | قنواتي | PASS filter | PASS filter |
| discuss.channel / filter_not_joined / 131 | Not Joined | لم ينضم | PASS filter | PASS filter |
| fleet.service.type / groupby_category / 189 |  |  | PASS group | PASS group |
| fleet.service.type / groupby_category / 190 |  |  | PASS group | PASS group |
| fleet.vehicle / activities_overdue / 187 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| fleet.vehicle / activities_today / 187 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| fleet.vehicle / activities_upcoming_all / 187 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| fleet.vehicle / alert_true / 187 | Need Action | يتطلب اتخاذ إجراء | PASS filter | PASS filter |
| fleet.vehicle / available / 187 | Available | متاح | PASS filter | PASS filter |
| fleet.vehicle / bikes / 187 | Bikes | الدراجات | PASS filter | PASS filter |
| fleet.vehicle / cars / 187 | Cars | السيارات | PASS filter | PASS filter |
| fleet.vehicle / filter_activities_my / 187 | My Activities | أنشطتي | PASS filter | PASS filter |
| fleet.vehicle / group_by_vehicle_properties / 187 | Properties | الخصائص | PASS property | PASS property |
| fleet.vehicle / groupby_fueltype / 187 | Fuel Type | نوع الوقود | PASS group | PASS group |
| fleet.vehicle / groupby_make / 187 | Brand | العلامة التجارية | PASS group | PASS group |
| fleet.vehicle / groupby_model / 187 | Model | النموذج | PASS group | PASS group |
| fleet.vehicle / groupby_status / 187 | Status | الحالة | PASS group | PASS group |
| fleet.vehicle / inactive / 187 | Archived | مؤرشف | PASS filter | PASS filter |
| fleet.vehicle / planned / 187 | Planned for Change | مخطط للتغيير | PASS filter | PASS filter |
| fleet.vehicle / trailer_hook / 187 | Trailer Hook | خُطّاف المقطورة | PASS filter | PASS filter |
| fleet.vehicle.cost.report / contract / 196 | Contract | العقد | PASS filter | PASS filter |
| fleet.vehicle.cost.report / cost_type / 196 | Cost Type | نوع التكلفة | PASS group | PASS group |
| fleet.vehicle.cost.report / driver / 196 | Driver | السائق | PASS group | PASS group |
| fleet.vehicle.cost.report / filter_date_start / 196 |  |  | PASS month | PASS month |
| fleet.vehicle.cost.report / service / 196 | Service | الخدمة | PASS filter | PASS filter |
| fleet.vehicle.cost.report / service_type / 196 | Service Type | نوع الخدمة | PASS group | PASS group |
| fleet.vehicle.cost.report / vehicle / 196 | Vehicle | المركبة | PASS group | PASS group |
| fleet.vehicle.log.contract / activities_overdue / 194 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| fleet.vehicle.log.contract / activities_today / 194 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| fleet.vehicle.log.contract / activities_upcoming_all / 194 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| fleet.vehicle.log.contract / done / 194 | Done | منتهي | PASS filter | PASS filter |
| fleet.vehicle.log.contract / expiration_date / 194 | Expiration Date | تاريخ انتهاء الصلاحية | PASS month | PASS month |
| fleet.vehicle.log.contract / expired / 194 | Expired | منتهي الصلاحية | PASS filter | PASS filter |
| fleet.vehicle.log.contract / filter_activities_my / 194 | My Activities | أنشطتي | PASS filter | PASS filter |
| fleet.vehicle.log.contract / inactive / 194 | Archived | مؤرشف | PASS filter | PASS filter |
| fleet.vehicle.log.contract / open / 194 | In Progress | قيد التنفيذ | PASS filter | PASS filter |
| fleet.vehicle.log.contract / start_date / 194 | Start Date | تاريخ البدء | PASS month | PASS month |
| fleet.vehicle.log.contract / vehicle / 194 | Vehicle | المركبة | PASS group | PASS group |
| fleet.vehicle.log.services / groupby_brand_id / 195 | Manufacturer | مصنِّع | PASS group | PASS group |
| fleet.vehicle.log.services / groupby_manager_id / 195 | Fleet Manager | مدير الأسطول | PASS group | PASS group |
| fleet.vehicle.log.services / groupby_model_id / 195 | Model | النموذج | PASS group | PASS group |
| fleet.vehicle.log.services / groupby_service_type_id / 195 | Service Type | نوع الخدمة | PASS group | PASS group |
| fleet.vehicle.log.services / inactive / 195 | Archived | مؤرشف | PASS filter | PASS filter |
| fleet.vehicle.model / contains_vehicle / 184 | Contains Vehicle | يحتوي على مركبة | PASS filter | PASS filter |
| fleet.vehicle.model / groupby_brand / 184 | Manufacturers | المصنّعين | PASS group | PASS group |
| fleet.vehicle.model / groupby_category / 184 | Category | الفئة | PASS group | PASS group |
| fleet.vehicle.model / groupby_vehicle_type / 184 | Vehicle Type | نوع المركبة | PASS group | PASS group |
| fleet.vehicle.model / inactive / 184 | Archived | مؤرشف | PASS filter | PASS filter |
| fleet.vehicle.model.brand / active / 185 | Archived | مؤرشف | PASS filter | PASS filter |
| fleet.vehicle.model.brand / with_models / 185 | With Models | مع موديلات | PASS filter | PASS filter |
| fleet.vehicle.odometer / groupby_date / 188 | Date | التاريخ | PASS group | PASS group |
| fleet.vehicle.odometer / groupby_vehicle / 188 | Vehicle | المركبة | PASS group | PASS group |
| fleet.vehicle.odometer.report / groupby_category / 199 | Category | الفئة | PASS group | PASS group |
| fleet.vehicle.odometer.report / groupby_date / 199 | Date | التاريخ | PASS group | PASS group |
| fleet.vehicle.odometer.report / groupby_fuel_type / 199 | Fuel Type | نوع الوقود | PASS group | PASS group |
| fleet.vehicle.odometer.report / groupby_model / 199 | Model | النموذج | PASS group | PASS group |
| fleet.vehicle.odometer.report / groupby_vehicle / 199 | Vehicle | المركبة | PASS group | PASS group |
| gamification.badge / inactive / 206 | Archived | مؤرشف | PASS filter | PASS filter |
| gamification.challenge / hr_challenges / 628 | HR Challenges | تحديات الموارد البشرية | PASS filter | PASS filter |
| gamification.challenge / inprogress / 628 | Running Challenges | التحديات الجارية | PASS filter | PASS filter |
| gamification.challenge / period / 628 | Period | الفترة | PASS filter | PASS filter |
| gamification.challenge / state / 628 | State | الحالة | PASS filter | PASS filter |
| gamification.goal / closed / 627 | Done | منتهي | PASS filter | PASS filter |
| gamification.goal / draft / 627 | Draft | مسودة | PASS filter | PASS filter |
| gamification.goal / enddate / 627 | End Date | تاريخ الانتهاء | PASS filter | PASS filter |
| gamification.goal / group_by_definition / 627 | Goal Definition | تحديد الهدف | PASS filter | PASS filter |
| gamification.goal / group_by_user / 627 | User | المستخدم | PASS filter | PASS filter |
| gamification.goal / inprogress / 627 | Running | جاري | PASS filter | PASS filter |
| gamification.goal / my / 627 | My Goals | أهدافي | PASS filter | PASS filter |
| gamification.goal / state / 627 | State | الحالة | PASS filter | PASS filter |
| hr.applicant / Recruiter / 641 | Responsible | المسؤول | PASS group | PASS group |
| hr.applicant / activities_overdue / 639 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.applicant / activities_today / 639 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.applicant / activities_upcoming_all / 639 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| hr.applicant / applicant_availability / 639 | Directly Available | متاح مباشرة | PASS filter | PASS filter |
| hr.applicant / applicants / 639 | Applicants | المتقدمين للوظيفة | PASS filter | PASS filter |
| hr.applicant / archived / 641 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.applicant / blocked / 639 | Blocked | محجوب | PASS filter | PASS filter |
| hr.applicant / creation_date / 639 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| hr.applicant / creation_month / 641 | Creation Date | تاريخ الإنشاء | PASS group | PASS group |
| hr.applicant / department / 641 | Department | القسم | PASS group | PASS group |
| hr.applicant / done / 639 | Ready for Next Stage | جاهز للمرحلة التالية | PASS filter | PASS filter |
| hr.applicant / filter_activities_my / 639 | My Activities | أنشطتي | PASS filter | PASS filter |
| hr.applicant / filter_create / 639 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| hr.applicant / filter_date_last_stage_update / 639 | Last Stage Update | آخر تحديث للمرحلة | PASS month | PASS month |
| hr.applicant / filter_score_50 / 639 | ≥ 50% | ≥ 50% | PASS filter | PASS filter |
| hr.applicant / filter_score_60 / 639 | ≥ 60% | ≥ 60% | PASS filter | PASS filter |
| hr.applicant / filter_score_70 / 639 | ≥ 70% | ≥ 70% | PASS filter | PASS filter |
| hr.applicant / filter_score_80 / 639 | ≥ 80% | ≥ 80% | PASS filter | PASS filter |
| hr.applicant / group_by_applicant_properties / 639 | Properties | الخصائص | PASS property | PASS property |
| hr.applicant / group_by_categ_ids / 641 | Tags | علامات التصنيف | PASS group | PASS group |
| hr.applicant / groupby_skills / 641 | Skills | المهارات | PASS group | PASS group |
| hr.applicant / hired / 639 | Hired | تم التعيين | PASS filter | PASS filter |
| hr.applicant / job / 639 | Job | الوظيفة | PASS filter | PASS filter |
| hr.applicant / job / 641 | Jobs | الوظائف | PASS group | PASS group |
| hr.applicant / last_stage_update / 639 | Last Stage Update | آخر تحديث للمرحلة | PASS group | PASS group |
| hr.applicant / my_applications / 639 | My Applications | طلبات تعييني | PASS filter | PASS filter |
| hr.applicant / new / 641 | New | جديد | PASS filter | PASS filter |
| hr.applicant / non_linked_talents / 639 | Non-Linked Talents | المواهب غير المرتبطة | PASS filter | PASS filter |
| hr.applicant / ongoing / 639 | In Progress | قيد التنفيذ | PASS filter | PASS filter |
| hr.applicant / ongoing / 641 | Ongoing | جاري | PASS filter | PASS filter |
| hr.applicant / refuse_reason_id / 639 | Refuse Reason | سبب الرفض | PASS filter | PASS filter |
| hr.applicant / refused / 639 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.applicant / refused / 641 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.applicant / responsible / 639 | Responsible | المسؤول | PASS filter | PASS filter |
| hr.applicant / running_applicant_activities / 639 | Running Applicants | المتقدمون للوظائف الحاليون | PASS filter | PASS filter |
| hr.applicant / skill_ids / 639 | Skills | المهارات | PASS group | PASS group |
| hr.applicant / stage / 639 | Stage | المرحلة | PASS filter | PASS filter |
| hr.applicant / stage / 641 | Stage | المرحلة | PASS group | PASS group |
| hr.applicant / talent_pool / 639 | Talent Pool | مجموعة المواهب | PASS filter | PASS filter |
| hr.applicant / talents / 639 | Talents | المواهب | PASS filter | PASS filter |
| hr.applicant / unassigned / 639 | Unassigned | غير مسند | PASS filter | PASS filter |
| hr.applicant / unassigned / 641 | Unassigned | غير مسند | PASS filter | PASS filter |
| hr.applicant / waiting / 639 | Waiting | قيد الانتظار | PASS filter | PASS filter |
| hr.applicant / year / 641 | Creation Date | تاريخ الإنشاء | PASS month | PASS month |
| hr.attendance / activeemployees / 733 | Active Employees | الموظفين النشطين | PASS filter | PASS filter |
| hr.attendance / activeemployees / 734 | Active Employees | الموظفين النشطين | PASS filter | PASS filter |
| hr.attendance / activeemployees / 735 | Active Employees | الموظفين النشطين | PASS filter | PASS filter |
| hr.attendance / activeemployees / 736 | Active Employees | الموظفين النشطين | PASS filter | PASS filter |
| hr.attendance / archivedemployees / 733 | Archived Employees | الموظفون المؤرشفون | PASS filter | PASS filter |
| hr.attendance / archivedemployees / 734 | Archived Employees | الموظفون المؤرشفون | PASS filter | PASS filter |
| hr.attendance / archivedemployees / 735 | Archived Employees | الموظفون المؤرشفون | PASS filter | PASS filter |
| hr.attendance / archivedemployees / 736 | Archived Employees | الموظفون المؤرشفون | PASS filter | PASS filter |
| hr.attendance / auto_check / 733 | Automatically Checked-Out | تم تسجيل الخروج تلقائياً | PASS filter | PASS filter |
| hr.attendance / auto_check / 734 | Automatically Checked-Out | تم تسجيل الخروج تلقائياً | PASS filter | PASS filter |
| hr.attendance / auto_check / 735 | Automatically Checked-Out | تم تسجيل الخروج تلقائياً | PASS filter | PASS filter |
| hr.attendance / check_in_filter / 733 | Date | التاريخ | PASS month | PASS month |
| hr.attendance / check_in_filter / 734 | Date | التاريخ | PASS month | PASS month |
| hr.attendance / check_in_filter / 735 | Date | التاريخ | PASS month | PASS month |
| hr.attendance / check_in_filter / 736 | Date | التاريخ | PASS month | PASS month |
| hr.attendance / department / 733 | Department | القسم | PASS group | PASS group |
| hr.attendance / department / 734 | Department | القسم | PASS group | PASS group |
| hr.attendance / department / 735 | Department | القسم | PASS group | PASS group |
| hr.attendance / employee / 733 | Employee | الموظف | PASS group | PASS group |
| hr.attendance / employee / 734 | Employee | الموظف | PASS group | PASS group |
| hr.attendance / employee / 735 | Employee | الموظف | PASS group | PASS group |
| hr.attendance / employee / 736 | Employee | الموظف | PASS group | PASS group |
| hr.attendance / errors / 733 | Errors | الأخطاء | PASS filter | PASS filter |
| hr.attendance / errors / 734 | Errors | الأخطاء | PASS filter | PASS filter |
| hr.attendance / errors / 735 | Errors | الأخطاء | PASS filter | PASS filter |
| hr.attendance / groupby_date / 736 | Date | التاريخ | PASS group | PASS group |
| hr.attendance / groupby_mode_in / 733 | Method | الطريقة | PASS group | PASS group |
| hr.attendance / groupby_mode_in / 734 | Method | الطريقة | PASS group | PASS group |
| hr.attendance / groupby_mode_in / 735 | Method | الطريقة | PASS group | PASS group |
| hr.attendance / groupby_month / 733 | Date | التاريخ | PASS group | PASS group |
| hr.attendance / groupby_month / 734 | Date | التاريخ | PASS group | PASS group |
| hr.attendance / groupby_month / 735 | Date | التاريخ | PASS group | PASS group |
| hr.attendance / is_time_rule_output / 733 | Overtime Entries | قيود العمل الإضافي | PASS filter | PASS filter |
| hr.attendance / is_time_rule_output / 734 | Overtime Entries | قيود العمل الإضافي | PASS filter | PASS filter |
| hr.attendance / is_time_rule_output / 735 | Overtime Entries | قيود العمل الإضافي | PASS filter | PASS filter |
| hr.attendance / last_three_months / 733 | Last 3 Months | آخر 3 أشهر | PASS filter | PASS filter |
| hr.attendance / last_three_months / 734 | Last 3 Months | آخر 3 أشهر | PASS filter | PASS filter |
| hr.attendance / last_three_months / 735 | Last 3 Months | آخر 3 أشهر | PASS filter | PASS filter |
| hr.attendance / manager / 733 | Manager | المدير | PASS group | PASS group |
| hr.attendance / manager / 734 | Manager | المدير | PASS group | PASS group |
| hr.attendance / manager / 735 | Manager | المدير | PASS group | PASS group |
| hr.attendance / myattendances / 733 | My Attendances | حضوري | PASS filter | PASS filter |
| hr.attendance / myattendances / 734 | My Attendances | حضوري | PASS filter | PASS filter |
| hr.attendance / myattendances / 735 | My Attendances | حضوري | PASS filter | PASS filter |
| hr.attendance / myattendances / 736 | My Attendances | حضوري | PASS filter | PASS filter |
| hr.attendance / myteam / 733 | My Team | فريقي | PASS filter | PASS filter |
| hr.attendance / myteam / 734 | My Team | فريقي | PASS filter | PASS filter |
| hr.attendance / myteam / 735 | My Team | فريقي | PASS filter | PASS filter |
| hr.attendance / myteam / 736 | My Team | فريقي | PASS filter | PASS filter |
| hr.attendance / nocheckout / 733 | At Work | في العمل | PASS filter | PASS filter |
| hr.attendance / nocheckout / 734 | At Work | في العمل | PASS filter | PASS filter |
| hr.attendance / nocheckout / 735 | At Work | في العمل | PASS filter | PASS filter |
| hr.attendance / source_attendances / 733 | Source Attendances | سجلات الحضور الأصلية | PASS filter | PASS filter |
| hr.attendance / source_attendances / 734 | Source Attendances | سجلات الحضور الأصلية | PASS filter | PASS filter |
| hr.attendance / source_attendances / 735 | Source Attendances | سجلات الحضور الأصلية | PASS filter | PASS filter |
| hr.attendance / state_draft / 733 | Draft | مسودة | PASS filter | PASS filter |
| hr.attendance / state_draft / 734 | Draft | مسودة | PASS filter | PASS filter |
| hr.attendance / state_draft / 735 | Draft | مسودة | PASS filter | PASS filter |
| hr.attendance / state_refused / 733 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.attendance / state_refused / 734 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.attendance / state_refused / 735 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.attendance / state_refused / 736 | Refused | تم الرفض | PASS filter | PASS filter |
| hr.attendance / state_validated / 733 | Validated | تم التحقق | PASS filter | PASS filter |
| hr.attendance / state_validated / 734 | Validated | تم التحقق | PASS filter | PASS filter |
| hr.attendance / state_validated / 735 | Validated | تم التحقق | PASS filter | PASS filter |
| hr.attendance / state_validated / 736 | Validated | تم التحقق | PASS filter | PASS filter |
| hr.attendance / to_approve / 736 | To Validate | بانتظار التحقق | PASS filter | PASS filter |
| hr.department / inactive / 429 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.department / inactive / 649 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.employee / _search_today_location / 422 | Work location | موقع العمل | PASS filter | PASS filter |
| hr.employee / activities_overdue / 422 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.employee / activities_today / 422 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.employee / activities_upcoming_all / 422 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| hr.employee / at_work / 422 | Present | حاضر | PASS filter | PASS filter |
| hr.employee / contract_date_end / 422 | Contract End | نهاية العقد | PASS month | PASS month |
| hr.employee / contract_date_start / 422 | Contract Start | بداية العقد | PASS month | PASS month |
| hr.employee / filter_activities_my / 422 | My Activities | أنشطتي | PASS filter | PASS filter |
| hr.employee / fixed_term_contract / 422 | Fixed-term Contract | عقد محدد المدة | PASS filter | PASS filter |
| hr.employee / group_birthday / 422 |  |  | PASS filter | PASS filter |
| hr.employee / group_by_employee_properties / 422 | Properties | الخصائص | PASS property | PASS property |
| hr.employee / group_category_ids / 422 | Tags | علامات التصنيف | PASS filter | PASS filter |
| hr.employee / group_department / 422 | Department | القسم | PASS filter | PASS filter |
| hr.employee / group_departure_date / 422 | Departure Date | تاريخ المغادرة | PASS filter | PASS filter |
| hr.employee / group_employee_type / 422 | Employee Type | نوع الموظف | PASS filter | PASS filter |
| hr.employee / group_job / 422 | Job Position | المنصب الوظيفي | PASS filter | PASS filter |
| hr.employee / group_manager / 422 | Manager | المدير | PASS filter | PASS filter |
| hr.employee / group_start / 422 | Contract Start | بداية العقد | PASS filter | PASS filter |
| hr.employee / inactive / 422 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.employee / notice_period / 422 | Notice Period | فترة الإشعار | PASS filter | PASS filter |
| hr.employee / out_of_contract / 422 | Out of Contract | خارج العقد | PASS filter | PASS filter |
| hr.employee / permanent_contract / 422 | Permanent Contract | عقد دائم | PASS filter | PASS filter |
| hr.employee.public / archived / 419 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.employee.public / archived / 741 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.employee.public / group_company / 419 | Company | الشركة | PASS filter | PASS filter |
| hr.employee.public / group_company / 741 | Company | الشركة | PASS filter | PASS filter |
| hr.employee.public / group_department / 419 | Department | القسم | PASS filter | PASS filter |
| hr.employee.public / group_department / 741 | Department | القسم | PASS filter | PASS filter |
| hr.employee.public / group_job / 419 | Job | الوظيفة | PASS filter | PASS filter |
| hr.employee.public / group_job / 741 | Job | الوظيفة | PASS filter | PASS filter |
| hr.employee.public / group_manager / 419 | Manager | المدير | PASS filter | PASS filter |
| hr.employee.public / group_manager / 741 | Manager | المدير | PASS filter | PASS filter |
| hr.expense / action_required / 616 | Action Required | مطلوب إجراء | PASS filter | PASS filter |
| hr.expense / action_required / 617 | Action Required | مطلوب إجراء | PASS filter | PASS filter |
| hr.expense / action_required / 618 | Action Required | مطلوب إجراء | PASS filter | PASS filter |
| hr.expense / activities_overdue / 616 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.expense / activities_overdue / 617 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.expense / activities_overdue / 618 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.expense / activities_today / 616 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.expense / activities_today / 617 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.expense / activities_today / 618 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.expense / activities_upcoming_all / 616 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| hr.expense / activities_upcoming_all / 617 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| hr.expense / activities_upcoming_all / 618 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
| hr.expense / all_approved / 616 | All to Post | كافة الفواتير المراد ترحيلها | PASS filter | PASS filter |
| hr.expense / all_approved / 617 | All to Post | كافة الفواتير المراد ترحيلها | PASS filter | PASS filter |
| hr.expense / all_approved / 618 | All to Post | كافة الفواتير المراد ترحيلها | PASS filter | PASS filter |
| hr.expense / all_paid / 616 | All Paid | تم دفع الكل | PASS filter | PASS filter |
| hr.expense / all_paid / 617 | All Paid | تم دفع الكل | PASS filter | PASS filter |
| hr.expense / all_paid / 618 | All Paid | تم دفع الكل | PASS filter | PASS filter |
| hr.expense / all_to_pay / 616 | All to Pay | كافة الفواتير المراد دفعها | PASS filter | PASS filter |
| hr.expense / all_to_pay / 617 | All to Pay | كافة الفواتير المراد دفعها | PASS filter | PASS filter |
| hr.expense / all_to_pay / 618 | All to Pay | كافة الفواتير المراد دفعها | PASS filter | PASS filter |
| hr.expense / approved / 616 | To Post | بانتظار الترحيل | PASS filter | PASS filter |
| hr.expense / approved / 617 | To Post | بانتظار الترحيل | PASS filter | PASS filter |
| hr.expense / approved / 618 | To Post | بانتظار الترحيل | PASS filter | PASS filter |
| hr.expense / by_company / 616 | Paid by Company | تُدفَع من قِبَل الشركة | PASS filter | PASS filter |
| hr.expense / by_company / 617 | Paid by Company | تُدفَع من قِبَل الشركة | PASS filter | PASS filter |
| hr.expense / by_company / 618 | Paid by Company | تُدفَع من قِبَل الشركة | PASS filter | PASS filter |
| hr.expense / by_employee / 616 | Paid by Employee | تُدفَع من قِبَل الموظف | PASS filter | PASS filter |
| hr.expense / by_employee / 617 | Paid by Employee | تُدفَع من قِبَل الموظف | PASS filter | PASS filter |
| hr.expense / by_employee / 618 | Paid by Employee | تُدفَع من قِبَل الموظف | PASS filter | PASS filter |
| hr.expense / date / 616 | Expense Date | تاريخ النفقات | PASS month | PASS month |
| hr.expense / date / 617 | Expense Date | تاريخ النفقات | PASS month | PASS month |
| hr.expense / date / 618 | Expense Date | تاريخ النفقات | PASS month | PASS month |
| hr.expense / department / 616 | Department | القسم | PASS filter | PASS filter |
| hr.expense / department / 617 | Department | القسم | PASS filter | PASS filter |
| hr.expense / department / 618 | Department | القسم | PASS filter | PASS filter |
| hr.expense / draft / 616 | To Submit | للإرسال | PASS filter | PASS filter |
| hr.expense / draft / 617 | To Submit | للإرسال | PASS filter | PASS filter |
| hr.expense / draft / 618 | To Submit | للإرسال | PASS filter | PASS filter |
| hr.expense / employee / 616 | Employee | الموظف | PASS filter | PASS filter |
| hr.expense / employee / 617 | Employee | الموظف | PASS filter | PASS filter |
| hr.expense / employee / 618 | Employee | الموظف | PASS filter | PASS filter |
| hr.expense / expensesmonth / 616 | Expense Date | تاريخ النفقات | PASS filter | PASS filter |
| hr.expense / expensesmonth / 617 | Expense Date | تاريخ النفقات | PASS filter | PASS filter |
| hr.expense / expensesmonth / 618 | Expense Date | تاريخ النفقات | PASS filter | PASS filter |
| hr.expense / filter_activities_my / 616 | My Activities | أنشطتي | PASS filter | PASS filter |
| hr.expense / filter_activities_my / 617 | My Activities | أنشطتي | PASS filter | PASS filter |
| hr.expense / filter_activities_my / 618 | My Activities | أنشطتي | PASS filter | PASS filter |
| hr.expense / my_open_expenses / 616 | My Expenses | نفقاتي | PASS filter | PASS filter |
| hr.expense / my_open_expenses / 617 | My Expenses | نفقاتي | PASS filter | PASS filter |
| hr.expense / my_open_expenses / 618 | My Expenses | نفقاتي | PASS filter | PASS filter |
| hr.expense / my_team_expenses / 616 | My Team | فريقي | PASS filter | PASS filter |
| hr.expense / my_team_expenses / 617 | My Team | فريقي | PASS filter | PASS filter |
| hr.expense / my_team_expenses / 618 | My Team | فريقي | PASS filter | PASS filter |
| hr.expense / product / 616 | Product | المنتج | PASS filter | PASS filter |
| hr.expense / product / 617 | Product | المنتج | PASS filter | PASS filter |
| hr.expense / product / 618 | Product | المنتج | PASS filter | PASS filter |
| hr.expense / reimbursement / 616 | Reimbursement | رد المصروفات | PASS filter | PASS filter |
| hr.expense / reimbursement / 617 | Reimbursement | رد المصروفات | PASS filter | PASS filter |
| hr.expense / reimbursement / 618 | Reimbursement | رد المصروفات | PASS filter | PASS filter |
| hr.expense / status / 616 | Status | الحالة | PASS filter | PASS filter |
| hr.expense / status / 617 | Status | الحالة | PASS filter | PASS filter |
| hr.expense / status / 618 | Status | الحالة | PASS filter | PASS filter |
| hr.expense / submitted / 616 | Waiting Approval | بانتظار الموافقة | PASS filter | PASS filter |
| hr.expense / submitted / 617 | Waiting Approval | بانتظار الموافقة | PASS filter | PASS filter |
| hr.expense / submitted / 618 | Waiting Approval | بانتظار الموافقة | PASS filter | PASS filter |
| hr.expense / to_pay / 616 | Waiting Reimbursement | بانتظار التعويض | PASS filter | PASS filter |
| hr.expense / to_pay / 617 | Waiting Reimbursement | بانتظار التعويض | PASS filter | PASS filter |
| hr.expense / to_pay / 618 | Waiting Reimbursement | بانتظار التعويض | PASS filter | PASS filter |
| hr.job / archived / 416 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.job / archived / 654 | Archived | مؤرشف | PASS filter | PASS filter |
| hr.job / contract_type / 416 | Employee Type | نوع الموظف | PASS filter | PASS filter |
| hr.job / contract_type / 654 | Employee Type | نوع الموظف | PASS filter | PASS filter |
| hr.job / department / 416 | Department | القسم | PASS filter | PASS filter |
| hr.job / department / 654 | Department | القسم | PASS filter | PASS filter |
| hr.job / my_favorite_jobs / 416 | My Favorites | مفضلاتي | PASS filter | PASS filter |
| hr.job / my_favorite_jobs / 654 | My Favorites | مفضلاتي | PASS filter | PASS filter |
| hr.job / my_positions / 416 | My Job Positions | مناصب عملي | PASS filter | PASS filter |
| hr.job / my_positions / 654 | My Job Positions | مناصب عملي | PASS filter | PASS filter |
| hr.leave / activities_overdue / 753 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.leave / activities_overdue / 756 | Late Activities | الأنشطة المتأخرة | PASS filter | PASS filter |
| hr.leave / activities_today / 753 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.leave / activities_today / 756 | Today Activities | أنشطة اليوم | PASS filter | PASS filter |
| hr.leave / activities_upcoming_all / 753 | Future Activities | الأنشطة المستقبلية | PASS filter | PASS filter |
