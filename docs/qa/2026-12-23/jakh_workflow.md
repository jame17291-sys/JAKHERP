# jakh_workflow native tests

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Native test method results on the isolated packaged runtime. These are not separate English and Arabic browser runs. The module and class identify the automated case to repeat.

| Suite | Test | Result |
| --- | --- | --- |
| test_budget_migration | TestBudgetMigration.test_a_budget_changed_since_the_estimate_keeps_its_single_line | PASS |
| test_budget_migration | TestBudgetMigration.test_handed_over_lines_get_the_estimate_build_up_by_cost_type | PASS |
| test_demobilisation | TestDemobilisation.test_a_site_store_is_one_projects_own | PASS |
| test_demobilisation | TestDemobilisation.test_final_closure_waits_for_returnable_items_on_site | PASS |
| test_demobilisation | TestDemobilisation.test_labour_crews_are_named_only_to_their_readers | PASS |
| test_demobilisation | TestDemobilisation.test_mobilisation_reports_follow_the_plan_and_the_site | PASS |
| test_demobilisation | TestDemobilisation.test_removal_machines_are_requested_at_demobilisation | PASS |
| test_demobilisation | TestDemobilisation.test_site_stock_sent_to_yard_is_in_demobilisation_returns | PASS |
| test_demobilisation | TestDemobilisation.test_start_demobilisation_lists_every_open_item | PASS |
| test_demobilisation | TestDemobilisation.test_store_stock_and_allocated_bookings_are_named_at_closure | PASS |
| test_demobilisation | TestDemobilisation.test_the_return_transfer_lists_each_machine_once_in_the_plans_company | PASS |
| test_journey | TestProjectJourney.test_a_direct_award_project_shows_where_it_stands | PASS |
| test_mobilisation | TestMobilisation.test_a_plan_request_sent_back_is_reviewed_again | PASS |
| test_mobilisation | TestMobilisation.test_finance_reviews_a_plan_above_the_band | PASS |
| test_mobilisation | TestMobilisation.test_induction_records_connect_reviewed_training_to_the_mobilisation_task | PASS |
| test_mobilisation | TestMobilisation.test_menus_reach_their_designations | PASS |
| test_mobilisation | TestMobilisation.test_mobilise_follows_contract_activation | PASS |
| test_mobilisation | TestMobilisation.test_old_projects_keep_full_setup_progress | PASS |
| test_mobilisation | TestMobilisation.test_open_tasks_are_removed_with_their_evidence | PASS |
| test_mobilisation | TestMobilisation.test_plan_approval_then_its_request_skips_the_pm_step | PASS |
| test_mobilisation | TestMobilisation.test_tasks_complete_themselves_from_real_records | PASS |
| test_mobilisation | TestMobilisation.test_templates_are_seeded_with_permits_to_verify | PASS |
| test_onboarding | TestProjectOnboarding.test_direct_project_goes_through_the_steps | PASS |
| test_onboarding | TestProjectOnboarding.test_team_needs_one_project_manager_and_tender_needs_an_estimate | PASS |
| test_prelims_handover | TestPrelimsHandover.test_a_priced_item_whose_rate_does_not_divide_hands_over_and_activates | PASS |
| test_prelims_handover | TestPrelimsHandover.test_costs_on_preliminaries_lines_take_the_cost_types_they_budget | PASS |
| test_prelims_handover | TestPrelimsHandover.test_itemised_handover_creates_the_preliminaries_section | PASS |
| test_prelims_handover | TestPrelimsHandover.test_material_requests_on_preliminaries_need_no_boq_item_or_building | PASS |
| test_prelims_handover | TestPrelimsHandover.test_pool_handover_is_unchanged | PASS |
| test_prelims_handover | TestPrelimsHandover.test_summary_lines_take_no_cost_and_roll_up | PASS |
| test_setup_checklist | TestSetupChecklist.test_demo_phase_aligns_team_lines_with_the_named_colleagues | PASS |
| test_setup_checklist | TestSetupChecklist.test_form_compiles_in_both_languages_with_every_control | PASS |
| test_setup_checklist | TestSetupChecklist.test_summary_and_starting_point | PASS |
| test_setup_checklist | TestSetupChecklist.test_view_as_account_is_never_a_team_member | PASS |
