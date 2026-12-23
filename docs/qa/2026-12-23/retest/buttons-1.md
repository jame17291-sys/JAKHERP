# Button execution · 1

[Retest summary](README.md) · [Original checklist](../README.md)

Server checks and actual browser clicks are separate. PASS destination means the method returned a window and the target view compiled. PASS target view means a referenced window could be loaded. PASS state change means a rollback-only call changed state. PASS in a click column requires a visible click with a verified destination, edit dialog, checked download or persisted transaction outcome. HIDDEN means unavailable on sampled records. OPEN, REVIEW and ERROR remain unresolved, including validation refusals or a browser timeout. No result here certifies every side effect or reversal.

| Model / kind / control | Server EN | Server AR | Click EN | Click AR |
| --- | --- | --- | --- | --- |
| account.account / action / account.action_move_line_select | PASS target view | PASS target view | PASS | PASS |
| account.account / object / action_open_related_taxes | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.analytic.line / object / action_invoice_from_timesheet | OPEN | OPEN | HIDDEN | HIDDEN |
| account.analytic.line / object / action_sale_order_from_timesheet | OPEN | OPEN | HIDDEN | HIDDEN |
| account.fiscal.position / object / action_create_foreign_taxes | OPEN | OPEN | HIDDEN | HIDDEN |
| account.fiscal.position / object / action_open_related_taxes | PASS destination | PASS destination | PASS | PASS |
| account.journal / action / 314 | PASS target view | PASS target view | PASS | PASS |
| account.journal / object / action_configure_bank_journal | OPEN | OPEN | OPEN other view | OPEN other view |
| account.journal / object / action_create_new | OPEN | OPEN | OPEN other view | OPEN other view |
| account.journal / object / open_action | PASS destination | PASS destination | PASS | PASS |
| account.move / action / 1016 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| account.move / action / 309 | PASS target view | PASS target view | PASS | PASS |
| account.move / edit / edit_move | OPEN | OPEN | PASS | PASS |
| account.move / object / action_activate_currency | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / action_debit_note | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_delete_duplicates | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / action_force_register_payment | OPEN | OPEN | OPEN other view | OPEN other view |
| account.move / object / action_invoice_sent | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / action_jakh_process_cash | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / action_jakh_process_certificate | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / action_jakh_process_service | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / action_jakh_process_supplier_cash | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / action_jakh_process_supplier_certificate | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / action_move_download_all | OPEN | OPEN | OPEN other view | OPEN other view |
| account.move / object / action_open_business_doc | PASS destination | PASS destination | PASS | PASS |
| account.move / object / action_open_debit_note_origin_entry | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_open_expense | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_open_reversal_moves | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_open_reversed_entry | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_post | REVIEW AccessError | REVIEW AccessError | PASS | PASS |
| account.move / object / action_print_pdf | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_purchase_matching | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_register_payment | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / action_reload_imported_data | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / action_reverse | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_send_and_print | OPEN | OPEN | OPEN other view | OPEN other view |
| account.move / object / action_show_product_value | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_show_services | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_update_fpos_values | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| account.move / object / action_view_debit_notes | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_view_landed_costs | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_view_payment_transactions | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / action_view_source_purchase_orders | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| account.move / object / action_view_source_sale_orders | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| account.move / object / button_cancel | REVIEW UserError | REVIEW UserError | PASS | PASS |
| account.move / object / button_create_landed_costs | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / button_draft | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| account.move / object / button_hash | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / button_request_cancel | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / open_adjusting_entries | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / open_adjusting_entry_origin_moves | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / open_created_caba_entries | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / open_journal_items | PASS destination | PASS destination | PASS | PASS |
| account.move / object / open_payments | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.move / object / open_reconcile_view | PASS destination | PASS destination | PASS | PASS |
| account.move / object / payment_action_capture | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / payment_action_void | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / preview_invoice | OPEN | OPEN | HIDDEN | HIDDEN |
| account.move / object / set_moves_checked | OPEN | OPEN | OPEN other view | OPEN other view |
| account.move.line / object / action_add_from_catalog | REVIEW ValueError | REVIEW ValueError | OPEN other view | OPEN other view |
| account.payment / object / action_cancel | PASS state change | PASS state change | HIDDEN | HIDDEN |
| account.payment / object / action_draft | PASS state change | PASS state change | OPEN visible | OPEN visible |
| account.payment / object / action_open_expense | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.payment / object / action_post | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| account.payment / object / action_refund_wizard | OPEN | OPEN | HIDDEN | HIDDEN |
| account.payment / object / action_reject | PASS state change | PASS state change | HIDDEN | HIDDEN |
| account.payment / object / action_view_refunds | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.payment / object / button_open_bills | PASS destination | PASS destination | PASS | PASS |
| account.payment / object / button_open_invoices | PASS destination | PASS destination | PASS | PASS |
| account.payment / object / button_open_journal_entry | PASS destination | PASS destination | PASS | PASS |
| account.payment / object / button_open_statement_lines | PASS destination | PASS destination | HIDDEN | HIDDEN |
| account.payment / object / button_request_cancel | OPEN | OPEN | HIDDEN | HIDDEN |
| account.payment / object / mark_as_sent | OPEN | OPEN | OPEN visible | OPEN visible |
| account.payment / object / unmark_as_sent | OPEN | OPEN | HIDDEN | HIDDEN |
| account.payment.method.line / object / action_open_provider_form | PASS destination | PASS destination | OPEN other view | OPEN other view |
| calendar.attendee / object / do_accept | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| calendar.attendee / object / do_decline | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| calendar.attendee / object / do_tentative | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| calendar.event / object / action_confirm | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / action_join_video_call | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / action_open_composer | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / action_send_sms | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / action_sendmail | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / clear_videocall_location | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| calendar.event / object / set_discuss_videocall_location | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| crm.lead / action / 378 | PASS target view | PASS target view | PASS | PASS |
| crm.lead / action / 379 | PASS target view | PASS target view | PASS | PASS |
| crm.lead / action / 386 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| crm.lead / action / 387 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| crm.lead / action / 610 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| crm.lead / action / 611 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| crm.lead / object / action_convert_to_opportunity | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| crm.lead / object / action_jakh_bid | REVIEW UserError | REVIEW UserError | PASS | PASS |
| crm.lead / object / action_jakh_estimates | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_jakh_linked_contracts | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_jakh_linked_projects | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_jakh_new_estimate | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_jakh_no_bid | REVIEW UserError | REVIEW UserError | PASS | PASS |
| crm.lead / object / action_jakh_tender_lost | REVIEW return | REVIEW return | PASS | PASS |
| crm.lead / object / action_jakh_tender_submitted | REVIEW return | REVIEW return | PASS | PASS |
| crm.lead / object / action_jakh_tender_won | REVIEW return | REVIEW return | PASS | PASS |
| crm.lead / object / action_restore | OPEN | OPEN | HIDDEN | HIDDEN |
| crm.lead / object / action_sale_quotations_new | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_schedule_meeting | OPEN | OPEN | PASS | PASS |
| crm.lead / object / action_set_won_rainbowman | REVIEW return | REVIEW return | PASS | PASS |
| crm.lead / object / action_show_potential_duplicates | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_view_project_ids | PASS destination | PASS destination | HIDDEN | HIDDEN |
| crm.lead / object / action_view_sale_order | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / action_view_sale_quotation | PASS destination | PASS destination | PASS | PASS |
| crm.lead / object / iap_enrich | OPEN | OPEN | HIDDEN | HIDDEN |
| crm.lead / object / mail_action_blacklist_remove | OPEN | OPEN | HIDDEN | HIDDEN |
| crm.lead / object / phone_action_blacklist_remove | OPEN | OPEN | HIDDEN | HIDDEN |
| crm.lost.reason / object / action_lost_leads | OPEN | OPEN | PASS | PASS |
| crm.team / button / crm_team_activate_multi_membership | OPEN | OPEN | PASS | PASS |
| crm.team / object / action_assign_leads | OPEN | OPEN | HIDDEN | HIDDEN |
| crm.team / object / action_open_opportunities | PASS destination | PASS destination | PASS | PASS |
| discuss.channel / object / action_unfollow | OPEN | OPEN | OPEN visible | OPEN visible |
| discuss.channel / object / channel_join | OPEN | OPEN | OPEN visible | OPEN visible |
| discuss.channel / object / open_chat_window_action | REVIEW return | REVIEW return | REVIEW target | REVIEW target |
| fleet.vehicle / action / 219 | PASS target view | PASS target view | PASS | PASS |
| fleet.vehicle / object / action_accept_driver_change | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle / object / action_jakh_open_accidents | OPEN no row | OPEN no row | PASS | PASS |
| fleet.vehicle / object / action_jakh_open_fines | OPEN no row | OPEN no row | PASS | PASS |
| fleet.vehicle / object / action_jakh_open_fuel | OPEN no row | OPEN no row | PASS | PASS |
| fleet.vehicle / object / action_open_employee | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle / object / action_open_odometer_report | OPEN no row | OPEN no row | PASS | PASS |
| fleet.vehicle / object / action_view_bills | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle / object / open_assignation_logs | OPEN no row | OPEN no row | PASS | PASS |
| fleet.vehicle / object / return_action_to_open | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.contract / object / action_close | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.contract / object / action_done | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.contract / object / action_open_employee | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.contract / object / action_reactivate | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.services / object / action_create_account_move | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.log.services / object / action_open_account_move | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.model / object / action_model_vehicle | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| fleet.vehicle.model.brand / object / action_brand_model | OPEN | OPEN | HIDDEN | HIDDEN |
| gamification.badge / action / 201 | PASS target view | PASS target view | PASS | PASS |
| gamification.badge / object / get_granted_employees | OPEN | OPEN | HIDDEN | HIDDEN |
| gamification.challenge / action / 208 | PASS target view | PASS target view | PASS | PASS |
| gamification.challenge / object / action_check | REVIEW return | REVIEW return | OPEN visible | OPEN visible |
| gamification.challenge / object / action_report_progress | OPEN | OPEN | HIDDEN | HIDDEN |
| gamification.challenge / object / action_start | REVIEW return | PASS state change | PASS | PASS |
| gamification.challenge / object / action_view_users | PASS destination | PASS destination | PASS | PASS |
| hr.applicant / object / action_create_meeting | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_job_add_applicants | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_open_applications | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_open_employee | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_talent_pool_add_applicants | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_talent_pool_stat_button | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / action_unarchive | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / archive_applicant | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.applicant / object / create_employee_from_applicant | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.attendance / object / action_in_attendance_maps | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.attendance / object / action_mark_reviewed | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.attendance / object / action_out_attendance_maps | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.attendance / object / action_refuse | OPEN | OPEN | OPEN visible | OPEN visible |
| hr.attendance / object / action_reset_to_draft | PASS state change | PASS state change | HIDDEN | HIDDEN |
| hr.attendance / object / action_validate | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| hr.department / object / action_employee_from_department | PASS destination | PASS destination | PASS | PASS |
| hr.department / object / action_plan_from_department | PASS destination | PASS destination | PASS | PASS |
| hr.employee / action / 410 | PASS target view | PASS target view | PASS | PASS |
| hr.employee / action / 420 | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.employee / action / 626 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| hr.employee / action / 629 | PASS target view | PASS target view | PASS | PASS |
| hr.employee / object / action_cancel_departure | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_end_phone_access | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_insurance | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_jakh_open_accidents | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_open_contract | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_jakh_open_equipment | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_open_expenses | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_open_fines | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_open_recharges | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_open_training | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_jakh_open_waiting | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| hr.employee / object / action_jakh_phone_access | OPEN | OPEN | PASS | PASS |
| hr.employee / object / action_jakh_reviews | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_open_allocation_wizard | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_open_applicant | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_open_employee_cars | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_open_last_month_attendances | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_open_versions | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_related_contacts | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.employee / object / action_send_invitation | OPEN | OPEN | OPEN visible | OPEN visible |
| hr.employee / object / action_time_off_dashboard | PASS destination | PASS destination | PASS | PASS |
| hr.employee / object / action_timesheet_from_employee | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee / object / action_toggle_primary_bank_account_trust | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.employee / object / generate_random_barcode | OPEN | OPEN | OPEN visible | OPEN visible |
| hr.employee / object / open_barcode_scanner | REVIEW return | REVIEW return | OPEN visible | OPEN visible |
| hr.employee.public / action / 219 | PASS target view | PASS target view | PASS | PASS |
| hr.employee.public / action / 626 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| hr.employee.public / action / 753 | PASS target view | PASS target view | PASS | PASS |
| hr.employee.public / object / action_jakh_open_expenses | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee.public / object / action_jakh_show_in_company | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| hr.employee.public / object / action_open_employee_cars | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee.public / object / action_open_last_month_attendances | PASS destination | PASS destination | PASS | PASS |
| hr.employee.public / object / action_open_time_off_calendar | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.employee.public / object / action_timesheet_from_employee | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| hr.employee.type / object / action_open_employees | PASS destination | PASS destination | OPEN other view | OPEN other view |
| hr.expense / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_cap_reimbursement_to_policy | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_open_account_move | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_open_account_payment | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_open_sale_order | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_open_split_expense | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_refuse | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_reset | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_split_wizard | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.expense / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.job / action / 636 | PASS target view | PASS target view | PASS | PASS |
| hr.job / object / action_job_add_applicants | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.job / object / action_open_activities | PASS destination | PASS destination | OPEN other view | OPEN other view |
| hr.job / object / action_open_attachments | PASS destination | PASS destination | OPEN fixture | OPEN fixture |
| hr.job / object / action_open_employees | PASS destination | PASS destination | OPEN fixture | OPEN fixture |
| hr.leave / action / 749 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| hr.leave / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave / object / action_back_to_approval | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave / object / action_cancel | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave / object / action_documents | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| hr.leave / object / action_open_employee_calendar | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave / object / action_refuse | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave.accrual.plan / object / action_create_accrual_plan_level | OPEN | OPEN | HIDDEN | HIDDEN |
| hr.leave.accrual.plan / object / action_open_accrual_plan_employees | PASS destination | PASS destination | HIDDEN | HIDDEN |
| hr.leave.allocation / action / 750 | PASS target view | PASS target view | OPEN other view | OPEN other view |
| hr.leave.allocation / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.leave.allocation / object / action_refuse | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| hr.talent.pool / object / action_talent_pool_add_talents | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| hr.version / object / action_jakh_print_contract_ar | REVIEW return | REVIEW return | PASS | PASS |
| hr.version / object / action_jakh_print_contract_en | REVIEW return | REVIEW return | PASS | PASS |
| hr.work.entry.type / object / action_see_days_allocated | PASS destination | PASS destination | PASS | PASS |
| hr.work.entry.type / object / action_see_group_leaves | PASS destination | PASS destination | PASS | PASS |
| jakh.access.setup / object / action_apply | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.access.setup / object / action_edit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.access.setup / object / action_preview | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.assistant.audit / object / action_undo | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.fact / object / action_forget | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.fact / object / action_restore | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.job.version / action / 1147 | PASS target view | PASS target view | PASS | PASS |
| jakh.assistant.job.version / object / action_allow | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.assistant.job.version / object / action_retire | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.assistant.message / object / action_audit_correct | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.message / object / action_audit_mistake | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.notice.clause / object / action_confirm | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.assistant.proposal / object / action_open_record | REVIEW UserError | REVIEW UserError | REVIEW target | REVIEW target |
| jakh.assistant.proposal / object / action_reject | REVIEW return | REVIEW return | OPEN visible | OPEN visible |
| jakh.assistant.proposal / object / action_review | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.assistant.proposal / object / action_undo | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.assistant.proposal / object / action_undo_anyway | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_apply_portal_inspection | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_cancel | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.assurance.case / object / action_close | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.assurance.case / object / action_print_mir | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.assurance.case / object / action_print_wir | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.assurance.case / object / action_record_response | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_request_portal_inspection | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_request_verification | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_resolve | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.assurance.case / object / action_resubmit_portal_inspection | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.assurance.case / object / action_start | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.assurance.case / object / action_submit | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.attendance.booking / object / action_book | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.ball.in.court / object / action_open | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.bank.guarantee / object / action_activate | OPEN no row | OPEN no row | PASS | PASS |
| jakh.bank.guarantee / object / action_cancel | OPEN no row | OPEN no row | PASS | PASS |
| jakh.bank.guarantee / object / action_claimed | OPEN no row | OPEN no row | PASS | PASS |
| jakh.bank.guarantee / object / action_release | OPEN no row | OPEN no row | PASS | PASS |
| jakh.boq.import.batch / object / action_commit | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.boq.import.batch / object / action_download_template | REVIEW return | REVIEW return | PASS | PASS |
| jakh.boq.import.batch / object / action_jakh_process_estimate | PASS destination | PASS destination | PASS | PASS |
| jakh.boq.import.batch / object / action_preview | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.boq.import.batch / object / action_reset | PASS destination | PASS destination | PASS | PASS |
| jakh.boq.import.batch / object / action_review | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.boq.location.budget / object / action_approve | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.boq.location.budget / object / action_reject | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.boq.location.budget / object / action_submit | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.boq.source.document / object / action_extract_text | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.cashflow.policy / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.cashflow.policy / object / action_retire | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.change.event / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.change.event / object / action_client_approved | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_client_rejected | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_close | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_new_owner_variation | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.change.event / object / action_new_subcontract_variation | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.change.event / object / action_open_project_correspondence | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_open_variations | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_priced | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_reopen | OPEN no row | OPEN no row | PASS | PASS |
| jakh.change.event / object / action_submit_to_client | OPEN no row | OPEN no row | PASS | PASS |
| jakh.claim / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.construction.report / object / action_export_xlsx | REVIEW return | REVIEW return | PASS | PASS |
| jakh.construction.report / object / action_generate | PASS destination | PASS destination | PASS | PASS |
| jakh.construction.report / object / action_open_detail | PASS destination | PASS destination | PASS | PASS |
| jakh.construction.report / object / action_open_receipts | PASS destination | PASS destination | PASS | PASS |
| jakh.construction.report / object / action_print_pdf | REVIEW return | REVIEW return | PASS | PASS |
| jakh.construction.report.line / object / action_open_sources | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.contract.boq.revision / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.contract.boq.revision / object / action_reject | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.contract.boq.revision / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.contract.cash.document / object / action_approve | REVIEW UserError | REVIEW UserError | REVIEW state | REVIEW state |
| jakh.contract.cash.document / object / action_cancel | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.contract.cash.document / object / action_create_invoice | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.contract.cash.document / object / action_jakh_process_contract | PASS destination | PASS destination | PASS | PASS |
| jakh.contract.cash.document / object / action_jakh_process_invoice | PASS destination | PASS destination | PASS | PASS |
| jakh.contract.cash.document / object / action_register_payment | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.contract.cash.document / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.cost.allocation / object / action_compute | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.cost.allocation / object / action_post | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.cost.allocation / object / action_reverse | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.cost.code / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.cost.snapshot / action / 965 | PASS target view | PASS target view | PASS | PASS |
| jakh.cost.snapshot / object / action_approve | PASS state change | PASS state change | PASS | PASS |
| jakh.cost.snapshot / object / action_download_pack_pdf | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_download_pack_xlsx | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_export_wip_xlsx | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_export_xlsx | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_open_type_movement | PASS destination | PASS destination | PASS | PASS |
| jakh.cost.snapshot / object / action_open_wbs_movement | PASS destination | PASS destination | PASS | PASS |
| jakh.cost.snapshot / object / action_prepare_pack | OPEN | OPEN | PASS | PASS |
