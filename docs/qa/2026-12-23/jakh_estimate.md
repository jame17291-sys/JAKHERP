# jakh_estimate native tests

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Native test method results on the isolated packaged runtime. These are not separate English and Arabic browser runs. The module and class identify the automated case to repeat.

| Suite | Test | Result |
| --- | --- | --- |
| test_boq_intake | TestReviewedBoqIntake.test_a_candy_csv_export_is_read_like_a_workbook | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_arabic_estimate_and_intake_use_native_catalogs | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_common_english_and_arabic_headings_are_found_without_mapping | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_finite_numeric_inputs_and_before_after_audit | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_intake_role_and_forged_provenance_are_denied | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_invalid_rows_formula_duplicates_and_no_partial_import | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_multifile_preview_review_atomic_commit_and_retry | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_named_mapping_and_total_reconciliation_errors | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_percentage_group_import_pricing_and_native_handover | PASS |
| test_boq_intake | TestReviewedBoqIntake.test_stale_estimate_and_file_evidence_locks | PASS |
| test_estimate | TestEstimateWorkflow.test_building_overrides_and_revision_remapping | PASS |
| test_estimate | TestEstimateWorkflow.test_costing_versions_and_approval_lock | PASS |
| test_estimate | TestEstimateWorkflow.test_dashboard_counts_and_opens_estimates_in_review | PASS |
| test_estimate | TestEstimateWorkflow.test_estimate_and_source_links_reject_context_owned_workflow_values | PASS |
| test_estimate | TestEstimateWorkflow.test_estimate_prerequisites_use_business_guidance | PASS |
| test_estimate | TestEstimateWorkflow.test_foreign_currency_handover_is_blocked_without_relabelling | PASS |
| test_estimate | TestEstimateWorkflow.test_handover_breaks_the_budget_down_by_resource_type | PASS |
| test_estimate | TestEstimateWorkflow.test_handover_is_native_draft_and_idempotent | PASS |
| test_estimate | TestEstimateWorkflow.test_native_crm_preserves_source_currency_and_fields | PASS |
| test_estimate | TestEstimateWorkflow.test_opportunity_form_hides_migration_metadata_but_keeps_estimating | PASS |
| test_estimate | TestEstimateWorkflow.test_opportunity_shortcuts_open_only_its_awarded_records | PASS |
| test_estimate | TestEstimateWorkflow.test_opportunity_shortcuts_preserve_source_read_access | PASS |
| test_estimate | TestEstimateWorkflow.test_permissions_and_financial_field_restrictions | PASS |
| test_excel_estimate | TestExcelTenderStudies.test_studies_are_created_as_drafts_and_found_again_by_reference | PASS |
| test_prelims | TestEstimatePrelims.test_preliminaries_are_audited_versioned_locked_and_revised | PASS |
| test_prelims | TestEstimatePrelims.test_preliminaries_make_the_pool_of_an_itemised_estimate | PASS |
| test_source_documents | TestBoqSourceDocuments.test_documents_change_review_fingerprint_and_freeze_with_preview | PASS |
| test_source_documents | TestBoqSourceDocuments.test_extraction_preserves_pages_and_does_not_create_estimate_lines | PASS |
| test_source_documents | TestBoqSourceDocuments.test_generated_excerpt_and_hash_cannot_be_spoofed | PASS |
| test_source_documents | TestBoqSourceDocuments.test_invalid_pdf_is_rejected_without_generated_evidence | PASS |
| test_tender | TestTenderRegister.test_bid_bond_must_cover_the_bid_validity | PASS |
| test_tender | TestTenderRegister.test_bid_decision_needs_reasons_and_records_who_decided | PASS |
| test_tender | TestTenderRegister.test_clarifications_are_open_until_answered | PASS |
| test_walkthrough_r43 | TestWalkthroughR43.test_a_tender_shows_its_tender_status_at_the_top | PASS |
| test_walkthrough_r43 | TestWalkthroughR43.test_markup_in_questions_and_answers_is_kept_as_text | PASS |
| test_walkthrough_r43 | TestWalkthroughR43.test_the_upgrade_step_cleans_rows_saved_before | PASS |
