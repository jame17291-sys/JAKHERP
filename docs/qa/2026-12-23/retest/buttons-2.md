# Button execution · 2

[Retest summary](README.md) · [Original checklist](../README.md)

Server checks and actual browser clicks are separate. PASS destination means the method returned a window and the target view compiled. PASS target view means a referenced window could be loaded. PASS state change means a rollback-only call changed state. PASS in a click column requires a visible click with a verified destination, edit dialog, checked download or persisted transaction outcome. HIDDEN means unavailable on sampled records. OPEN, REVIEW and ERROR remain unresolved, including validation refusals or a browser timeout. No result here certifies every side effect or reversal.

| Model / kind / control | Server EN | Server AR | Click EN | Click AR |
| --- | --- | --- | --- | --- |
| jakh.cost.snapshot / object / action_prepare_wip_draft | OPEN | OPEN | REVIEW target | REVIEW target |
| jakh.cost.snapshot / object / action_print_pdf | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_print_wip_pdf | OPEN | OPEN | PASS | PASS |
| jakh.cost.snapshot / object / action_refresh | REVIEW return | REVIEW return | PASS | PASS |
| jakh.crm.import / object / action_import | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.crm.import / object / action_preview | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.data.quality.issue / object / action_open_record | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.demobilisation.line / object / action_charge_to_project | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.demobilisation.line / object / action_open | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.discipline / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.document.renewal / object / action_cancel | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.document.renewal / object / action_done | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.document.revision / object / action_approve | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.document.revision / object / action_reject | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.document.revision / object / action_submit | REVIEW ValidationError | REVIEW ValidationError | PASS | PASS |
| jakh.document.revision / object / action_view_drawing | REVIEW return | REVIEW return | PASS | PASS |
| jakh.emiratisation.check / object / action_open_nationals | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.emiratisation.check / object / action_open_unknown | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.employee.review / object / action_complete | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.employee.review / object / action_reopen | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.diary.hours / object / action_change_cause | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.equipment.diary.hours / object / action_confirm_cause | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.equipment.rate / object / action_approve | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.rate / object / action_reject | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.rate / object / action_retire | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.rate / object / action_return_to_draft | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.rate / object / action_submit | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.request / object / action_approve | OPEN no row | OPEN no row | REVIEW state | REVIEW state |
| jakh.equipment.request / object / action_cancel | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.request / object / action_fulfil | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.request / object / action_jakh_return | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.request / object / action_reject | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.request / object / action_submit | OPEN no row | OPEN no row | PASS | PASS |
| jakh.equipment.request.line / object / action_jakh_cancel | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.equipment.request.line / object / action_jakh_fulfil | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.equipment.request.line / object / action_jakh_open | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.equipment.transfer / object / action_accept | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_cancel | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_dispatch | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_plant_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_receive | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_release | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_return_to_draft | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.transfer / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.equipment.whereabouts / object / action_open_equipment | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.estimate / object / action_approve | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.estimate / object / action_boq_intake | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.estimate / object / action_handover | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_jakh_process_intakes | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_jakh_process_opportunity | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_new_revision | OPEN | OPEN | PASS | PASS |
| jakh.estimate / object / action_open_commercial_contract | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_open_project | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_open_quotation | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_open_versions | PASS destination | PASS destination | PASS | PASS |
| jakh.estimate / object / action_return_to_draft | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.estimate / object / action_save_version | OPEN | OPEN | PASS | PASS |
| jakh.estimate / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.final.settlement / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.final.settlement / object / action_post | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.final.settlement / object / action_prepare | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.final.settlement / object / action_print | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.final.settlement / object / action_record_payment | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.final.settlement / object / action_reset | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.financial.report / object / action_export_csv | REVIEW return | REVIEW return | PASS | PASS |
| jakh.financial.report / object / action_export_xlsx | REVIEW return | REVIEW return | PASS | PASS |
| jakh.financial.report / object / action_generate | PASS destination | PASS destination | PASS | PASS |
| jakh.financial.report / object / action_pivot | PASS destination | PASS destination | PASS | PASS |
| jakh.financial.report / object / action_print_pdf | REVIEW return | REVIEW return | PASS | PASS |
| jakh.financial.report.line / object / action_drill | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.fixed.asset / object / action_confirm | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.fixed.asset / object / action_open_disposal | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.fixed.asset / object / action_prepare_entries_button | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.fixed.asset / object / action_reset_draft | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.health.insurance / object / action_confirm | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.health.insurance / object / action_end | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.hire.order / object / action_close | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.hire.order / object / action_collect | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.hire.order / object / action_jakh_extend | OPEN | OPEN | REVIEW hire dates | REVIEW hire dates |
| jakh.hire.order / object / action_jakh_record_exposure | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.hire.order / object / action_on_hire | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.hire.order / object / action_request_off_hire | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.housing.recharge / object / action_recharge | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.implementation.import / object / action_download_template | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.implementation.import / object / action_import | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.implementation.import / object / action_preview | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.integration.binding / object / action_approve | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.integration.binding / object / action_new_revision | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.integration.binding / object / action_retire | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.integration.event / object / action_open_business_record | PASS destination | PASS destination | PASS | PASS |
| jakh.integration.event / object / action_retry | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.labour.charge / object / action_charge | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.labour.trueup / object / action_spread | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.landed.cost / object / action_cancel | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.landed.cost / object / action_compute | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.landed.cost / object / action_post | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.lock.dates / object / action_apply | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.installation / object / action_install | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.installation / object / action_record_inspection | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.installation / object / action_record_scrap_cost | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.installation / object / action_remove | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.plan / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.plan / object / action_open_installations | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.plan / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.request / object / action_approve | REVIEW return | REVIEW return | PASS | PASS |
| jakh.material.request / object / action_cancel | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.material.request / object / action_jakh_process_pickings | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_jakh_process_project | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_jakh_process_request | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_jakh_process_returns | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_prepare_issue | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_prepare_return | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_prepare_shortage | PASS destination | PASS destination | PASS | PASS |
| jakh.material.request / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.material.request.batch / object / action_open_requests | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.request.batch / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.material.return / object / action_approve | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.material.return / object / action_approve_salvage | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.material.return / object / action_prepare_picking | PASS destination | PASS destination | PASS | PASS |
| jakh.material.return / object / action_reject | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.material.return / object / action_reject_salvage | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.material.return / object / action_submit | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.mcp.grant / object / action_disconnect | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.mcp.implementation / object / action_revoke | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mcp.implementation / object / action_stage | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.midday.flag / object / action_exception | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.midday.flag / object / action_not_allowed | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.mobilisation.plan / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_cancel | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_create_requests | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_jakh_return | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_load_template | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_mark_demobilised | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_mark_mobilised | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_prepare_return_transfer | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_refresh_demobilisation | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_reject | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_start_demobilisation | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.plan / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.mobilisation.task / object / action_open | OPEN no row | OPEN no row | OPEN other view | OPEN other view |
| jakh.payment.certificate / object / action_approve | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.payment.certificate / object / action_confirm_reversal | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.payment.certificate / object / action_create_invoice | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.payment.certificate / object / action_jakh_process_contract | PASS destination | PASS destination | PASS | PASS |
| jakh.payment.certificate / object / action_jakh_process_invoice | PASS destination | PASS destination | PASS | PASS |
| jakh.payment.certificate / object / action_jakh_process_project | PASS destination | PASS destination | PASS | PASS |
| jakh.payment.certificate / object / action_prepare_lines | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.payment.certificate / object / action_propose_quantities | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.payment.certificate / object / action_register_payment | OPEN | OPEN | PASS | PASS |
| jakh.payment.certificate / object / action_return | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.payment.certificate / object / action_review_approve | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.payment.certificate / object / action_submit | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.payroll / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_payroll_settings | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_post | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_precheck | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_prepare | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_record_payment | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_reverse | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_wps_exports | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_wps_production | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_wps_settings | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll / object / action_wps_test | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll.labour.report / object / action_show | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll.provision / object / action_post | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll.provision / object / action_prepare | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll.slip / object / action_print | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.payroll.slip / object / action_project_timesheets | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.plant.fuel.issue / object / action_jakh_issue | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.prelims.recovery / object / action_export_xlsx | REVIEW return | REVIEW return | OPEN other view | OPEN other view |
| jakh.production.readiness / object / action_accept | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.production.readiness / object / action_mark_ready | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.production.readiness / object / action_reject | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.project.actual.feed / object / action_accept | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.actual.feed / object / action_open_journal | PASS destination | PASS destination | PASS | PASS |
| jakh.project.actual.feed / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.actual.feed / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.budget.revision / object / action_approve | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.budget.revision / object / action_reject | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.budget.revision / object / action_submit | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.cash.forecast / object / action_approve | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.cash.forecast / object / action_cancel | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.cash.forecast / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.cash.forecast / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.cashflow.report / object / action_export_xlsx | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.cashflow.report / object / action_generate | PASS destination | PASS destination | PASS | PASS |
| jakh.project.cashflow.report / object / action_print_pdf | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.contract / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.project.contract / object / action_activate | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.project.contract / object / action_current_boq | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_jakh_process_estimate | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_jakh_process_project | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_jakh_process_sale | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_jakh_process_variations | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_new_boq_revision | OPEN | OPEN | PASS | PASS |
| jakh.project.contract / object / action_open_cash_documents | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_open_certificates | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract / object / action_open_final_accounts | PASS destination | PASS destination | PASS | PASS |
| jakh.project.contract.line / object / action_open_drawings | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.project.contract.line / object / action_open_location_budgets | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.project.contract.line / object / action_open_measurement | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.project.control.entry / object / action_open_source | PASS destination | PASS destination | PASS | PASS |
| jakh.project.control.report / object / action_export_xlsx | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.control.report / object / action_generate | PASS destination | PASS destination | PASS | PASS |
| jakh.project.control.report / object / action_pivot | PASS destination | PASS destination | PASS | PASS |
| jakh.project.control.report / object / action_print_pdf | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.correspondence / object / action_new_reply | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.correspondence / object / action_open_approval_decision | OPEN no row | OPEN no row | HIDDEN | HIDDEN |
| jakh.project.correspondence / object / action_publish_transmittal | OPEN no row | OPEN no row | HIDDEN | HIDDEN |
| jakh.project.correspondence / object / action_read_email_evidence | OPEN no row | OPEN no row | HIDDEN | HIDDEN |
| jakh.project.correspondence / object / action_register | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.correspondence / object / action_request_approval | OPEN no row | OPEN no row | HIDDEN | HIDDEN |
| jakh.project.correspondence / object / action_withdraw_approval | OPEN no row | OPEN no row | HIDDEN | HIDDEN |
| jakh.project.final.account / object / action_approve | REVIEW UserError | REVIEW UserError | REVIEW state | REVIEW state |
| jakh.project.final.account / object / action_close | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.project.final.account / object / action_open_contract | PASS destination | PASS destination | PASS | PASS |
| jakh.project.final.account / object / action_open_project | PASS destination | PASS destination | PASS | PASS |
| jakh.project.final.account / object / action_reopen | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.final.account / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.forecast / object / action_approve | REVIEW return | REVIEW return | PASS | PASS |
| jakh.project.forecast / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.forecast / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.location / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.project.onboarding / object / action_apply_team | OPEN no row | OPEN no row | OPEN visible | OPEN visible |
| jakh.project.onboarding / object / action_mobilisation_not_needed | OPEN no row | OPEN no row | OPEN visible | OPEN visible |
| jakh.project.onboarding / object / action_step_activate | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.onboarding / object / action_step_boq | OPEN no row | OPEN no row | REVIEW target | REVIEW target |
| jakh.project.onboarding / object / action_step_budget | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.onboarding / object / action_step_mobilise | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.onboarding / object / action_step_project | OPEN no row | OPEN no row | PASS | PASS |
| jakh.project.party / object / action_activate | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.project.party / object / action_end | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.project.party / object / action_invite | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.project.portfolio.summary / object / action_refresh_now | OPEN | OPEN | OPEN other view | OPEN other view |
| jakh.project.schedule.progress / object / action_accept | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.schedule.progress / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.schedule.progress / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.threshold.alert / object / action_open_report | PASS destination | PASS destination | PASS | PASS |
| jakh.project.threshold.alert / object / action_recheck | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.project.threshold.policy / object / action_approve | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.project.threshold.policy / object / action_evaluate | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.project.threshold.policy / object / action_retire | OPEN | OPEN | PASS | PASS |
| jakh.project.variation / object / action_approve | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.variation / object / action_prepare_subcontract_amendment | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.project.variation / object / action_price | OPEN | OPEN | PASS | PASS |
| jakh.project.variation / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.project.variation / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.purchase.request / action / 860 | PASS target view | PASS target view | PASS | PASS |
| jakh.purchase.request / object / action_approve | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.purchase.request / object / action_cancel | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.purchase.request / object / action_jakh_process_materials | PASS destination | PASS destination | PASS | PASS |
| jakh.purchase.request / object / action_jakh_process_orders | PASS destination | PASS destination | PASS | PASS |
| jakh.purchase.request / object / action_jakh_process_project | PASS destination | PASS destination | PASS | PASS |
| jakh.purchase.request / object / action_release | PASS destination | PASS destination | PASS | PASS |
| jakh.purchase.request / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.report.delivery / object / action_download_csv | REVIEW return | REVIEW return | OPEN other view | OPEN other view |
| jakh.report.delivery / object / action_download_xlsx | REVIEW return | REVIEW return | OPEN other view | OPEN other view |
| jakh.report.delivery / object / action_open_report | PASS destination | PASS destination | OPEN other view | OPEN other view |
| jakh.report.delivery / object / action_retry | OPEN | OPEN | OPEN other view | OPEN other view |
| jakh.report.schedule / object / action_pause | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.report.schedule / object / action_resume | OPEN | OPEN | PASS | PASS |
| jakh.report.schedule / object / action_run_now | OPEN | OPEN | HIDDEN | HIDDEN |
| jakh.resource.assignment / object / action_approve | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.resource.assignment / object / action_cancel | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.resource.assignment / object / action_jakh_change_actual_cost | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.resource.assignment / object / action_jakh_return_early | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.resource.assignment / object / action_prepare_actual | PASS destination | PASS destination | PASS | PASS |
| jakh.resource.charge / object / action_jakh_prepare_again | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.resource.charge / object / action_jakh_prepare_charges | REVIEW return | REVIEW return | OPEN other view | OPEN other view |
| jakh.returnable.writedown / object / action_cancel | PASS state change | PASS state change | PASS | OPEN visible |
| jakh.returnable.writedown / object / action_jakh_prepare | OPEN | OPEN | OPEN other view | OPEN other view |
| jakh.returnable.writedown / object / action_post | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.returnable.writedown / object / action_prepare_again | OPEN | OPEN | OPEN visible | OPEN visible |
| jakh.returnable.writeoff / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.returnable.writeoff / object / action_confirm | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.returnable.writeoff / object / action_reject | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.returnable.writeoff / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.rfi / object / action_close | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.rfi / object / action_open_project_correspondence | OPEN no row | OPEN no row | REVIEW target | REVIEW target |
| jakh.rfi / object / action_raise_change_event | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.rfi / object / action_record_response | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.rfi / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.rfi / object / action_void | OPEN no row | OPEN no row | PASS | PASS |
| jakh.schedule.import / object / action_apply | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.schedule.import / object / action_check | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.schedule.import / object / action_open_activities | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.site.diary / object / action_approve | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.site.diary / object / action_jakh_request_equipment | OPEN | OPEN | PASS | PASS |
| jakh.site.diary / object / action_return | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.site.diary / object / action_submit | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.site.receipt / object / action_return_to_site | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.site.receipt / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.site.receipt / object / action_validate | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.subcontract.amendment / object / action_approve | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.subcontract.amendment / object / action_reject | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.subcontract.amendment / object / action_submit | OPEN no row | OPEN no row | OPEN fixture | OPEN fixture |
| jakh.subcontract.application / object / action_accept | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.application / object / action_reject | REVIEW UserError | REVIEW UserError | PASS | PASS |
| jakh.subcontract.cash.document / object / action_approve | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.subcontract.cash.document / object / action_cancel | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.subcontract.cash.document / object / action_create_bill | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.subcontract.cash.document / object / action_jakh_process_agreement | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.cash.document / object / action_jakh_process_invoice | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.cash.document / object / action_register_payment | OPEN | OPEN | PASS | PASS |
| jakh.subcontract.cash.document / object / action_submit | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.subcontract.finance.agreement / object / action_activate | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.subcontract.finance.agreement / object / action_close | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.subcontract.finance.agreement / object / action_jakh_process_cash | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.finance.agreement / object / action_jakh_process_certificates | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.finance.agreement / object / action_jakh_process_order | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.finance.agreement / object / action_prepare_advance | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.subcontract.finance.agreement / object / action_prepare_retention_release | REVIEW UserError | REVIEW UserError | HIDDEN | HIDDEN |
| jakh.subcontract.finance.agreement / object / action_reopen | PASS state change | PASS state change | PASS | PASS |
| jakh.subcontract.payment.certificate / object / action_approve | REVIEW return | REVIEW return | HIDDEN | HIDDEN |
| jakh.subcontract.payment.certificate / object / action_cancel | REVIEW UserError | REVIEW UserError | OPEN visible | OPEN visible |
| jakh.subcontract.payment.certificate / object / action_create_bill | PASS destination | PASS destination | HIDDEN | HIDDEN |
| jakh.subcontract.payment.certificate / object / action_jakh_process_agreement | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.payment.certificate / object / action_jakh_process_invoice | PASS destination | PASS destination | PASS | PASS |
| jakh.subcontract.payment.certificate / object / action_jakh_process_service | PASS destination | PASS destination | PASS | PASS |
