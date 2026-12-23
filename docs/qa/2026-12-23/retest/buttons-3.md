# Button execution · 3

[Retest summary](README.md) · [Original checklist](../README.md)

Server checks and actual browser clicks are separate. PASS destination means the method returned a window and the target view compiled. PASS target view means a referenced window could be loaded. PASS state change means a rollback-only call changed state. PASS in a click column requires a visible click with a verified destination, edit dialog, checked download or persisted transaction outcome. HIDDEN means unavailable on sampled records. OPEN, REVIEW and ERROR remain unresolved, including validation refusals or a browser timeout. No result here certifies every side effect or reversal.

| Model / kind / control | Server EN | Server AR | Click EN | Click AR |
| --- | --- | --- | --- | --- |
| jakh.subcontract.payment.certificate / object / action_register_payment | OPEN | OPEN | OPEN | OPEN |
| jakh.subcontract.payment.certificate / object / action_submit | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.subcontract.service.entry / object / action_approve | REVIEW return | REVIEW return | OPEN | OPEN |
| jakh.subcontract.service.entry / object / action_create_bill | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.subcontract.service.entry / object / action_jakh_process_certificates | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.service.entry / object / action_jakh_process_invoice | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.service.entry / object / action_jakh_process_order | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.service.entry / object / action_prepare_reversal | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.subcontract.service.entry / object / action_reject | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.subcontract.service.entry / object / action_submit | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.subcontract.service.reversal / object / action_approve | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.subcontract.service.reversal / object / action_reject | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.subcontract.service.reversal / object / action_submit | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_acknowledge_conditions | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_apply_code | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_close | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_open_project_correspondence | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_print_mar | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_record_response | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_resubmit | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_submit | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.submittal / object / action_void | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.supplier.remittance / object / action_publish | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.supplier.submission / object / action_accept | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.supplier.submission / object / action_apply_quote | OPEN | OPEN | OPEN | OPEN |
| jakh.supplier.submission / object / action_prepare_bill | OPEN | OPEN | OPEN | OPEN |
| jakh.supplier.submission / object / action_reject | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| jakh.tender.clarification / action / 860 | PASS target view | PASS target view | OPEN | OPEN |
| jakh.training.assignment / object / action_start_assessment | OPEN | OPEN | OPEN | OPEN |
| jakh.unbilled.report.line / object / action_open_certificate | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.wbs / action / 860 | PASS target view | PASS target view | OPEN | OPEN |
| jakh.wbs / object / action_release | REVIEW return | REVIEW return | OPEN | OPEN |
| jakh.wbs.budget.line / object / action_open_material_plans | PASS destination | PASS destination | OPEN | OPEN |
| jakh.wip.policy / object / action_approve | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.wip.policy / object / action_retire | OPEN no row | OPEN no row | OPEN | OPEN |
| jakh.wps.company / object / action_accept_test | OPEN no row | OPEN no row | OPEN | OPEN |
| mail.activity / object / action_close_dialog | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_create_calendar_event | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_done | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_open_document | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_reschedule_nextweek | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_reschedule_today | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / action_reschedule_tomorrow | OPEN | OPEN | OPEN | OPEN |
| mail.activity / object / unlink | OPEN | OPEN | OPEN | OPEN |
| maintenance.equipment / action / 215 | PASS target view | PASS target view | PASS | PASS |
| maintenance.equipment / object / action_jakh_asset | PASS destination | PASS destination | HIDDEN | HIDDEN |
| maintenance.equipment / object / action_jakh_bookings | PASS destination | PASS destination | PASS | PASS |
| maintenance.equipment / object / action_jakh_parts | PASS destination | PASS destination | PASS | PASS |
| maintenance.equipment / object / action_jakh_record_reading | PASS destination | PASS destination | HIDDEN | HIDDEN |
| maintenance.equipment / object / action_open_matched_serial | PASS destination | PASS destination | HIDDEN | HIDDEN |
| maintenance.equipment.category / action / 214 | PASS target view | PASS target view | PASS | PASS |
| maintenance.equipment.category / action / 220 | PASS target view | PASS target view | PASS | PASS |
| maintenance.request / object / action_jakh_issue_parts | OPEN no row | OPEN no row | OPEN | OPEN |
| maintenance.request / object / action_jakh_return_parts | OPEN no row | OPEN no row | OPEN | OPEN |
| maintenance.request / object / cancel_equipment_request | OPEN no row | OPEN no row | PASS | PASS |
| maintenance.request / object / reset_equipment_request | OPEN no row | OPEN no row | PASS | PASS |
| maintenance.team / action / 216 | PASS target view | PASS target view | OPEN | OPEN |
| payment.provider / object / action_toggle_is_published | OPEN | OPEN | OPEN | OPEN |
| payment.provider / object / action_view_payment_tokens | OPEN | OPEN | OPEN | OPEN |
| payment.provider / object / action_view_payment_transactions | PASS destination | PASS destination | HIDDEN | HIDDEN |
| payment.provider / object / button_immediate_install | OPEN | OPEN | OPEN | OPEN |
| product.category / action / 239 | PASS target view | PASS target view | PASS | PASS |
| product.margin / object / action_open_window | OPEN no row | OPEN no row | OPEN | OPEN |
| product.product / action / 532 | PASS target view | PASS target view | OPEN | OPEN |
| product.product / action / 567 | OPEN | OPEN | OPEN | OPEN |
| product.product / object / action_open_documents | PASS destination | PASS destination | PASS | PASS |
| product.product / object / action_open_packaging_barcodes | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.product / object / action_open_product_lot | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.product / object / action_product_forecast_report | OPEN | OPEN | OPEN | OPEN |
| product.product / object / action_view_orderpoints | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.product / object / action_view_po | PASS destination | PASS destination | PASS | PASS |
| product.product / object / action_view_sales | PASS destination | PASS destination | PASS | PASS |
| product.product / object / action_view_stock_move_lines | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.template / action / 567 | OPEN | OPEN | OPEN | OPEN |
| product.template / object / action_open_documents | PASS destination | PASS destination | PASS | PASS |
| product.template / object / action_open_packaging_barcodes | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.template / object / action_open_product_lot | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.template / object / action_product_tmpl_forecast_report | OPEN | OPEN | OPEN | OPEN |
| product.template / object / action_view_orderpoints | PASS destination | PASS destination | HIDDEN | HIDDEN |
| product.template / object / action_view_po | PASS destination | PASS destination | PASS | PASS |
| product.template / object / action_view_sales | PASS destination | PASS destination | PASS | PASS |
| product.template / object / action_view_stock_move_lines | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / action / 443 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| project.project / object / action_customer_preview | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_estimated_margin | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_jakh_create_store | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_jakh_equipment_requests | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_export_wbs | REVIEW return | REVIEW return | OPEN | OPEN |
| project.project / object / action_jakh_import_schedule | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_jakh_mobilisation | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_onboarding | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_prepare_cost_centre | PASS destination | PASS destination | OPEN | OPEN |
| project.project / object / action_jakh_process_certificates | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_contracts | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_estimate | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_final_accounts | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_materials | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_requests | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_services | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_variations | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_process_wbs | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_project_workspace | REVIEW return | REVIEW return | OPEN | OPEN |
| project.project / object / action_jakh_schedule | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_jakh_store_stock | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| project.project / object / action_open_project_invoices | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_open_project_purchase_orders | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_open_project_vendor_bills | PASS destination | PASS destination | PASS | PASS |
| project.project / object / action_project_task_burndown_chart_report | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_project_timesheets | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_real_margin | OPEN | OPEN | OPEN | OPEN |
| project.project / object / action_view_all_rating | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_view_lead | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_view_sols | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_view_sos | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.project / object / action_view_tasks | PASS destination | PASS destination | PASS | PASS |
| project.project / object / project_update_all_action | OPEN | OPEN | OPEN | OPEN |
| project.task / object / action_open_parent_task | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.task / object / action_open_project_correspondence | PASS destination | PASS destination | PASS | PASS |
| project.task / object / action_open_ratings | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.task / object / action_open_subtasks | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.task / object / action_view_so | PASS destination | PASS destination | HIDDEN | HIDDEN |
| project.task / object / action_view_subtask_timesheet | PASS destination | PASS destination | HIDDEN | HIDDEN |
| purchase.order / action / 701 | OPEN | OPEN | OPEN | OPEN |
| purchase.order / action / 702 | OPEN | OPEN | OPEN | OPEN |
| purchase.order / action / 779 | PASS target view | PASS target view | PASS | PASS |
| purchase.order / object / action_acknowledge | OPEN | OPEN | OPEN | OPEN |
| purchase.order / object / action_bill_matching | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_create_invoice | PASS destination | PASS destination | OPEN | OPEN |
| purchase.order / object / action_jakh_hire_orders | PASS destination | PASS destination | HIDDEN | HIDDEN |
| purchase.order / object / action_jakh_process_agreements | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_jakh_process_request | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_jakh_process_services | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_purchase_comparison | OPEN | OPEN | OPEN | OPEN |
| purchase.order / object / action_receive | OPEN | OPEN | OPEN | OPEN |
| purchase.order / object / action_rfq_send | OPEN | OPEN | OPEN | OPEN |
| purchase.order / object / action_view_dropship | PASS destination | PASS destination | HIDDEN | HIDDEN |
| purchase.order / object / action_view_invoice | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_view_picking | PASS destination | PASS destination | PASS | PASS |
| purchase.order / object / action_view_sale_orders | PASS destination | PASS destination | HIDDEN | HIDDEN |
| purchase.order / object / button_approve | PASS state change | PASS state change | OPEN | OPEN |
| purchase.order / object / button_cancel | PASS state change | PASS state change | PASS | PASS |
| purchase.order / object / button_confirm | PASS state change | PASS state change | PASS | PASS |
| purchase.order / object / button_draft | PASS state change | PASS state change | PASS | PASS |
| purchase.order / object / button_lock | REVIEW return | REVIEW return | OPEN | OPEN |
| purchase.order / object / button_reset_date_order | OPEN | OPEN | OPEN | OPEN |
| purchase.order / object / button_unlock | REVIEW return | REVIEW return | OPEN | OPEN |
| purchase.order.line / object / action_add_from_catalog | REVIEW ValueError | REVIEW ValueError | OPEN | OPEN |
| purchase.order.line / object / action_product_forecast_report | OPEN | OPEN | OPEN | OPEN |
| purchase.requisition / action / 775 | PASS target view | PASS target view | PASS | PASS |
| purchase.requisition / action / 776 | PASS target view | PASS target view | PASS | PASS |
| purchase.requisition / object / action_cancel | OPEN no row | OPEN no row | PASS | PASS |
| purchase.requisition / object / action_confirm | OPEN no row | OPEN no row | PASS | PASS |
| purchase.requisition / object / action_done | OPEN no row | OPEN no row | PASS | PASS |
| purchase.requisition / object / action_draft | OPEN no row | OPEN no row | PASS | PASS |
| quotation.document / object / action_open_pdf_form_fields | OPEN no row | OPEN no row | OPEN | OPEN |
| res.company / object / action_all_company_branches | OPEN | OPEN | OPEN | OPEN |
| res.company / object / action_jakh_wps_settings | OPEN | OPEN | OPEN | OPEN |
| res.config.settings / action / 1017 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 115 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 124 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 135 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 136 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 141 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 17 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 221 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 222 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 223 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 243 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 278 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 285 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 359 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 360 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 381 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 41 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 51 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 52 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 527 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 574 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 584 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 63 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 67 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 70 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 79 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 81 | OPEN | OPEN | OPEN | OPEN |
| res.config.settings / action / 823 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / 868 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 901 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 905 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 906 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / 907 | PASS target view | PASS target view | PASS | PASS |
| res.config.settings / action / crm.crm_recurring_plan_action | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / action / iap.iap_account_action | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.config.settings / object / action_crm_assign_leads | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_eu_oss_tax_mapping | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_jakh_ai_remove_key | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_jakh_ai_set_key | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_jakh_ai_test_connection | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_open_sfu_client_source | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_open_template_user | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_sale_start_payment_onboarding | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_update_terms | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_view_delivery_methods | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / action_view_installed_provider | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / edit_external_header | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / open_company | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / open_email_layout | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / open_mail_templates | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / open_new_user_default_groups | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / regenerate_kiosk_key | OPEN no row | OPEN no row | OPEN | OPEN |
| res.config.settings / object / reload_template | OPEN no row | OPEN no row | OPEN | OPEN |
| res.country / action / 87 | PASS target view | PASS target view | PASS | PASS |
| res.partner / action / 289 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.partner / action / 363 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.partner / action / 716 | PASS target view | PASS target view | PASS | PASS |
| res.partner / action / 779 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.partner / action / sale.act_res_partner_2_sale_order | PASS target view | PASS target view | PASS | PASS |
| res.partner / edit / edit | OPEN | OPEN | PASS | PASS |
| res.partner / object / action_open_employees | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.partner / object / action_open_partner_cars | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.partner / object / action_schedule_meeting | OPEN | OPEN | OPEN | OPEN |
| res.partner / object / action_view_certifications | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.partner / object / action_view_opportunity | PASS destination | PASS destination | PASS | PASS |
| res.partner / object / action_view_partner_invoices | PASS destination | PASS destination | PASS | PASS |
| res.partner / object / action_view_stock_serial | PASS destination | PASS destination | PASS | PASS |
| res.partner / object / action_view_tasks | PASS destination | PASS destination | PASS | PASS |
| res.partner / object / geo_localize | OPEN | OPEN | OPEN | OPEN |
| res.partner / object / mail_action_blacklist_remove | OPEN | OPEN | OPEN | OPEN |
| res.partner / object / open_commercial_entity | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.partner / object / phone_action_blacklist_remove | OPEN | OPEN | OPEN | OPEN |
| res.session / object / revoke | OPEN | OPEN | OPEN | OPEN |
| res.users / action / 41 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| res.users / object / action_change_password_wizard | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_create_employee | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_create_passkey | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_jakh_access_setup | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_karma_report | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_open_employees | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.users / object / action_related_contact | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_reset_password | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_revoke_all_devices | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_show_accesses | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.users / object / action_show_groups | PASS destination | PASS destination | HIDDEN | HIDDEN |
| res.users / object / action_totp_disable | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_totp_enable_wizard | OPEN | OPEN | OPEN | OPEN |
| res.users / object / action_totp_invite | OPEN | OPEN | OPEN | OPEN |
| res.users / object / api_key_wizard | OPEN | OPEN | OPEN | OPEN |
| res.users / object / preference_change_password | OPEN | OPEN | OPEN | OPEN |
| res.users.apikeys / object / remove | OPEN no row | OPEN no row | OPEN | OPEN |
| resource.calendar / action / 95 | PASS target view | PASS target view | PASS | PASS |
| resource.calendar / action / 96 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| resource.calendar / action / 98 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| resource.calendar / object / action_duplicate_and_apply_to_employee | OPEN | OPEN | OPEN | OPEN |
| resource.calendar / object / action_open_public_holidays | PASS destination | PASS destination | PASS | PASS |
| resource.calendar / object / action_view_employees | PASS destination | PASS destination | PASS | PASS |
| resource.calendar.leaves / object / load_public_holidays | OPEN no row | OPEN no row | OPEN | OPEN |
| sale.order / action / 796 | PASS target view | PASS target view | PASS | PASS |
| sale.order / action / 864 | PASS target view | PASS target view | HIDDEN | HIDDEN |
| sale.order / action / sale.action_report_saleorder | OPEN | OPEN | OPEN | OPEN |
| sale.order / object / action_cancel | PASS state change | PASS state change | PASS | PASS |
| sale.order / object / action_confirm | REVIEW UserError | REVIEW UserError | PASS | PASS |
| sale.order / object / action_copy_reinvoiced_expense_receipts | OPEN | OPEN | OPEN | OPEN |
| sale.order / object / action_draft | REVIEW return | REVIEW return | PASS | PASS |
| sale.order / object / action_jakh_process_client_invoices | PASS destination | PASS destination | PASS | PASS |
| sale.order / object / action_jakh_process_contracts | PASS destination | PASS destination | PASS | PASS |
| sale.order / object / action_jakh_process_estimate | PASS destination | PASS destination | PASS | PASS |
| sale.order / object / action_jakh_process_project | PASS destination | PASS destination | PASS | PASS |
| sale.order / object / action_preview_sale_order | OPEN | OPEN | OPEN | OPEN |
| sale.order / object / action_quotation_send | OPEN | OPEN | OPEN | OPEN |
| sale.order / object / action_reopen_order | REVIEW return | REVIEW return | OPEN | OPEN |
| sale.order / object / action_unlock | REVIEW return | REVIEW return | OPEN | OPEN |
| sale.order / object / action_view_delivery | REVIEW IndexError | REVIEW IndexError | OPEN | OPEN |
| sale.order / object / action_view_dropship | REVIEW IndexError | REVIEW IndexError | OPEN | OPEN |
| sale.order / object / action_view_invoice | REVIEW return | REVIEW return | OPEN | OPEN |
| sale.order / object / action_view_payment_transaction | PASS destination | PASS destination | HIDDEN | HIDDEN |
| sale.order / object / action_view_project_ids | PASS destination | PASS destination | HIDDEN | HIDDEN |
| sale.order / object / action_view_purchase_orders | PASS destination | PASS destination | HIDDEN | HIDDEN |
| sale.order / object / action_view_timesheet | PASS destination | PASS destination | HIDDEN | HIDDEN |
| sale.order / object / payment_action_capture | OPEN | OPEN | OPEN | OPEN |
| sale.order / object / payment_action_void | OPEN | OPEN | OPEN | OPEN |
| sale.order.line / object / action_add_from_catalog | REVIEW ValueError | REVIEW ValueError | OPEN | OPEN |
| sale.order.template.line / object / action_add_from_catalog | OPEN no row | OPEN no row | OPEN | OPEN |
| spreadsheet.dashboard / object / action_open_dashboard | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.landed.cost / object / action_view_pickings | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.landed.cost / object / button_cancel | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.landed.cost / object / button_validate | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.landed.cost / object / compute_landed_cost | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.lot / action / 491 | OPEN | OPEN | OPEN | OPEN |
| stock.lot / object / action_lot_open_transfers | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.lot / object / action_open_scrap_moves | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.lot / object / action_view_po | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.lot / object / action_view_so | OPEN no row | OPEN no row | OPEN | OPEN |
| stock.move / object / action_scrap | PASS destination | PASS destination | OPEN | OPEN |
| stock.move / object / action_show_details | PASS destination | PASS destination | OPEN | OPEN |
| stock.picking / action / 491 | OPEN | OPEN | OPEN | OPEN |
| stock.picking / action / 493 | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_assign | REVIEW UserError | REVIEW UserError | OPEN | OPEN |
| stock.picking / object / action_cancel | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.picking / object / action_clear_return | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_confirm | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.picking / object / action_detailed_operations | PASS destination | PASS destination | PASS | PASS |
| stock.picking / object / action_exchange | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_jakh_process_material | PASS destination | PASS destination | PASS | PASS |
| stock.picking / object / action_next_transfer | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_picking_move_tree | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_return | PASS destination | PASS destination | PASS | PASS |
| stock.picking / object / action_return_all | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.picking / object / action_see_move_scrap | PASS destination | PASS destination | HIDDEN | HIDDEN |
| stock.picking / object / action_see_returns | PASS destination | PASS destination | PASS | PASS |
| stock.picking / object / action_toggle_is_locked | OPEN | OPEN | OPEN | OPEN |
| stock.picking / object / action_view_allocation_report | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.picking / object / button_validate | REVIEW return | REVIEW return | OPEN | OPEN |
| stock.picking / object / do_print_picking | OPEN | OPEN | OPEN | OPEN |
| stock.picking.type / object / get_action_picking_tree_ready | OPEN | OPEN | OPEN | OPEN |
| stock.warehouse / object / action_view_all_routes | PASS destination | PASS destination | PASS | PASS |
| uom.uom / object / action_open_packaging_barcodes | PASS destination | PASS destination | PASS | PASS |
