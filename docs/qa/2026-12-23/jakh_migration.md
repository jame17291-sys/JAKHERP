# jakh_migration native tests

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Native test method results on the isolated packaged runtime. These are not separate English and Arabic browser runs. The module and class identify the automated case to repeat.

| Suite | Test | Result |
| --- | --- | --- |
| test_implementation | TestImplementationWorkbook.test_data_centre_setup_selection_invalidates_and_refuses_other_sheets | PASS |
| test_implementation | TestImplementationWorkbook.test_data_centre_setup_subset_and_history | PASS |
| test_implementation | TestImplementationWorkbook.test_row_errors_formulas_and_permissions | PASS |
| test_implementation | TestImplementationWorkbook.test_template_preview_import_and_reimport | PASS |
| test_migration | TestJakhMigration.test_clear_import_labels_preserve_original_source_identity | PASS |
| test_migration | TestJakhMigration.test_original_currency_and_idempotency | PASS |
| test_migration | TestJakhMigration.test_technical_cannot_import_or_read_source_money | PASS |
| test_migration | TestJakhMigration.test_unknown_currency_error_is_platform_neutral | PASS |
| test_migration | TestJakhMigration.test_validation_before_any_import | PASS |
