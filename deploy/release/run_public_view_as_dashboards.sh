#!/usr/bin/env bash
# R44 View-as dashboards (18 November 2026) on the exact live R43 (owner-run from Google Cloud Shell only).
# Sends the reviewed release tools, R43's files (byte-identical where R44 does not change them), R44's 144 addon
# files, its acceptance checks and demo phases, checks every file's SHA-256 on the VM, then runs update_public_view_as_dashboards.py
# as a systemd unit that survives a Cloud Shell disconnect.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed R44 View-as dashboards commit." >&2; exit 2
fi
if [ "$(hostname)" = instance-20261015-185136 ]; then
  echo "Run this in Google Cloud Shell, not on the VM." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  addons/jakh_assurance/__manifest__.py \
  addons/jakh_assurance/i18n/ar.po \
  addons/jakh_assurance/models/assurance.py \
  addons/jakh_assurance/models/documents.py \
  addons/jakh_assurance/static/src/locked_files.js \
  addons/jakh_branding/__manifest__.py \
  addons/jakh_branding/controllers/__init__.py \
  addons/jakh_branding/controllers/activity_clock.py \
  addons/jakh_branding/controllers/routes.py \
  addons/jakh_branding/controllers/view_as.py \
  addons/jakh_branding/i18n/ar.po \
  addons/jakh_branding/models/__init__.py \
  addons/jakh_branding/models/activity_clock.py \
  addons/jakh_branding/models/branding.py \
  addons/jakh_branding/models/demo_calendar.py \
  addons/jakh_branding/models/demo_reset.py \
  addons/jakh_branding/models/view_as.py \
  addons/jakh_branding/static/src/activity_clock.js \
  addons/jakh_branding/static/src/activity_clock.scss \
  addons/jakh_branding/static/src/activity_clock.xml \
  addons/jakh_branding/static/src/backend_branding.xml \
  addons/jakh_branding/static/src/date_locale.js \
  addons/jakh_branding/static/src/form_visibility_guard.js \
  addons/jakh_branding/static/src/frontend_cleanup.js \
  addons/jakh_branding/static/src/frontend_cleanup.xml \
  addons/jakh_branding/static/src/icon_names.scss \
  addons/jakh_branding/static/src/interior.scss \
  addons/jakh_branding/static/src/list_alignment.js \
  addons/jakh_branding/static/src/readability.scss \
  addons/jakh_branding/static/src/settings_page.scss \
  addons/jakh_branding/static/src/view_as.scss \
  addons/jakh_branding/static/src/view_as.xml \
  addons/jakh_branding/views/branding_templates.xml \
  addons/jakh_branding/views/settings_cleanup.xml \
  addons/jakh_branding/views/vendor_name_templates.xml \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/chatter_history.py \
  addons/jakh_core/controllers/__init__.py \
  addons/jakh_core/controllers/delete_guard.py \
  addons/jakh_core/data/date_format.xml \
  addons/jakh_core/data/documentation/handbook.json \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py \
  addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py \
  addons/jakh_core/models/__init__.py \
  addons/jakh_core/models/access_setup.py \
  addons/jakh_core/models/approvals.py \
  addons/jakh_core/models/budget_lines.py \
  addons/jakh_core/models/dashboard.py \
  addons/jakh_core/models/delete_guard.py \
  addons/jakh_core/models/foundation.py \
  addons/jakh_core/models/language.py \
  addons/jakh_core/models/project_language.py \
  addons/jakh_core/plural.py \
  addons/jakh_core/static/src/chart.js \
  addons/jakh_core/static/src/chart.xml \
  addons/jakh_core/static/src/dashboard.js \
  addons/jakh_core/static/src/dashboard.xml \
  addons/jakh_core/static/src/data_centre.xml \
  addons/jakh_core/static/src/delegations.js \
  addons/jakh_core/static/src/delegations.xml \
  addons/jakh_core/static/src/delete_guard.js \
  addons/jakh_core/static/src/guides.js \
  addons/jakh_core/static/src/guides.xml \
  addons/jakh_core/static/src/home.js \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/static/src/home.xml \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_core/static/src/problem_number.js \
  addons/jakh_core/static/src/problem_number.xml \
  addons/jakh_core/static/src/theme.scss \
  addons/jakh_core/views/access_setup_views.xml \
  addons/jakh_core/views/approval_views.xml \
  addons/jakh_core/views/project_language_views.xml \
  addons/jakh_designer/README.md \
  addons/jakh_designer/__manifest__.py \
  addons/jakh_designer/i18n/ar.po \
  addons/jakh_designer/migrations/20.0.1.3.0/post-automation.py \
  addons/jakh_designer/models/automation.py \
  addons/jakh_designer/models/designer.py \
  addons/jakh_designer/models/reporting.py \
  addons/jakh_designer/models/screens.py \
  addons/jakh_designer/schema.py \
  addons/jakh_designer/static/src/automation_history.js \
  addons/jakh_designer/static/src/automation_history.xml \
  addons/jakh_designer/static/src/builders.js \
  addons/jakh_designer/static/src/builders.scss \
  addons/jakh_designer/static/src/builders.xml \
  addons/jakh_designer/static/src/designer.js \
  addons/jakh_designer/static/src/designer.scss \
  addons/jakh_designer/static/src/designer.xml \
  addons/jakh_designer/static/src/layout.js \
  addons/jakh_designer/static/src/screens.js \
  addons/jakh_designer/static/src/screens.xml \
  addons/jakh_designer/static/src/studio_entry.js \
  addons/jakh_designer/static/src/studio_home.js \
  addons/jakh_designer/static/src/studio_home.xml \
  addons/jakh_designer/views/automation_views.xml \
  addons/jakh_designer/views/designer_views.xml \
  addons/jakh_estimate/__manifest__.py \
  addons/jakh_estimate/i18n/ar.po \
  addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py \
  addons/jakh_estimate/models/estimate.py \
  addons/jakh_estimate/models/tender.py \
  addons/jakh_estimate/views/estimate_views.xml \
  addons/jakh_estimate/views/tender_views.xml \
  addons/jakh_meeting/__manifest__.py \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/i18n/ar.po \
  addons/jakh_operations/models/__init__.py \
  addons/jakh_operations/models/boq_location_budget.py \
  addons/jakh_operations/models/certificate_completion.py \
  addons/jakh_operations/models/closeout_workflow.py \
  addons/jakh_operations/models/commercial.py \
  addons/jakh_operations/models/construction_reporting.py \
  addons/jakh_operations/models/contract_measurement.py \
  addons/jakh_operations/models/contract_revision.py \
  addons/jakh_operations/models/execution_controls.py \
  addons/jakh_operations/models/integration_mapping.py \
  addons/jakh_operations/models/integration_workflow.py \
  addons/jakh_operations/models/landed_costs.py \
  addons/jakh_operations/models/material_lifecycle.py \
  addons/jakh_operations/models/material_workflow.py \
  addons/jakh_operations/models/month_end.py \
  addons/jakh_operations/models/process_navigation.py \
  addons/jakh_operations/models/procurement.py \
  addons/jakh_operations/models/project_control.py \
  addons/jakh_operations/models/project_health.py \
  addons/jakh_operations/models/project_overview.py \
  addons/jakh_operations/models/project_workspace.py \
  addons/jakh_operations/models/purchase_report.py \
  addons/jakh_operations/models/reporting_workflow.py \
  addons/jakh_operations/models/resource_workflow.py \
  addons/jakh_operations/models/role_centre_delivery.py \
  addons/jakh_operations/models/role_centre_outlook.py \
  addons/jakh_operations/models/stores.py \
  addons/jakh_operations/models/subcontract_cash_workflow.py \
  addons/jakh_operations/models/subcontract_workflow.py \
  addons/jakh_operations/static/src/construction_overview.scss \
  addons/jakh_operations/static/src/project_overview.js \
  addons/jakh_operations/static/src/project_overview.scss \
  addons/jakh_operations/static/src/project_overview.xml \
  addons/jakh_operations/static/src/project_workspace.js \
  addons/jakh_operations/static/src/project_workspace.scss \
  addons/jakh_operations/static/src/project_workspace.xml \
  addons/jakh_operations/views/closeout_workflow_views.xml \
  addons/jakh_operations/views/execution_control_views.xml \
  addons/jakh_operations/views/interior_views.xml \
  addons/jakh_operations/views/material_return_views.xml \
  addons/jakh_operations/views/material_workflow_views.xml \
  addons/jakh_operations/views/operations_views.xml \
  addons/jakh_operations/views/project_control_views.xml \
  addons/jakh_operations/views/project_overview_views.xml \
  addons/jakh_operations/views/report_dataset_views.xml \
  addons/jakh_operations/views/reporting_workflow_views.xml \
  addons/jakh_operations/views/wip_close_views.xml \
  addons/jakh_operations/wizard/financial_report.py \
  addons/jakh_portal/__manifest__.py \
  addons/jakh_portal/controllers/consultant.py \
  addons/jakh_portal/controllers/views.py \
  addons/jakh_portal/i18n/ar.po \
  addons/jakh_portal/models/external_scope.py \
  addons/jakh_portal/models/parties.py \
  addons/jakh_portal/models/portal.py \
  addons/jakh_portal/models/supplier.py \
  addons/jakh_portal/static/src/portal.scss \
  addons/jakh_portal/views/party_views.xml \
  addons/jakh_portal/views/portal_consultant_templates.xml \
  addons/jakh_portal/views/portal_templates.xml \
  addons/jakh_portal/views/supplier_templates.xml \
  addons/jakh_portal/wizard/external_access.py \
  addons/jakh_resources/__manifest__.py \
  addons/jakh_resources/data/report_catalogue.xml \
  addons/jakh_resources/data/uae_leave_types.xml \
  addons/jakh_resources/i18n/ar.po \
  addons/jakh_resources/models/__init__.py \
  addons/jakh_resources/models/delete_guard.py \
  addons/jakh_resources/models/my_team.py \
  addons/jakh_resources/models/role_centre.py \
  addons/jakh_resources/models/time_off.py \
  addons/jakh_resources/models/training.py \
  addons/jakh_resources/static/src/my_team.js \
  addons/jakh_resources/static/src/my_team.scss \
  addons/jakh_resources/static/src/my_team.xml \
  addons/jakh_resources/views/maintenance_settings_views.xml \
  addons/jakh_resources/views/my_team_views.xml \
  addons/jakh_resources/views/time_off_views.xml \
  addons/jakh_workflow/__manifest__.py \
  addons/jakh_workflow/i18n/ar.po \
  addons/jakh_workflow/onboarding.py \
  addons/jakh_workflow/static/src/onboarding.scss \
  addons/jakh_workflow/views/onboarding_views.xml \
  deploy/offsite/jakh_backup.py \
  deploy/pdf/chromium-seccomp.json \
  deploy/release/cleanup_combined_rehearsals.py \
  deploy/release/cleanup_failed_r24_rehearsal.py \
  deploy/release/cleanup_public_history.py \
  deploy/release/combined_product_candidate.py \
  deploy/release/compact_overlay.py \
  deploy/release/demo_r19_rehearsal.py \
  deploy/release/demo_readiness_candidate.py \
  deploy/release/demo_reset.py \
  deploy/release/flatten_image.py \
  deploy/release/inspect_public_r19_records.py \
  deploy/release/material_lifecycle_candidate.py \
  deploy/release/public_r19_launcher.py \
  deploy/release/publish_public_r19.py \
  deploy/release/r44_checks/__init__.py \
  deploy/release/r44_checks/approvers.py \
  deploy/release/r44_checks/automation.py \
  deploy/release/r44_checks/budgets.py \
  deploy/release/r44_checks/clock.py \
  deploy/release/r44_checks/delegation.py \
  deploy/release/r44_checks/delete.py \
  deploy/release/r44_checks/expenses.py \
  deploy/release/r44_checks/history.py \
  deploy/release/r44_checks/leave.py \
  deploy/release/r44_checks/projects.py \
  deploy/release/r44_checks/settings.py \
  deploy/release/r44_checks/setup.py \
  deploy/release/r44_checks/studio.py \
  deploy/release/r44_checks/team.py \
  deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/release.py \
  deploy/release/update_public_ai_checks.py \
  deploy/release/update_public_app_icons.py \
  deploy/release/update_public_apps_cleanup.py \
  deploy/release/update_public_brand_grants.py \
  deploy/release/update_public_browser_review.py \
  deploy/release/update_public_combined_product.py \
  deploy/release/update_public_demo_coverage.py \
  deploy/release/update_public_demo_readiness.py \
  deploy/release/update_public_erp_review.py \
  deploy/release/update_public_flat_base.py \
  deploy/release/update_public_form_navigation.py \
  deploy/release/update_public_interior.py \
  deploy/release/update_public_material_lifecycle.py \
  deploy/release/update_public_module_icons.py \
  deploy/release/update_public_portals_review.py \
  deploy/release/update_public_recording_settings.py \
  deploy/release/update_public_search_icons.py \
  deploy/release/update_public_speed_names.py \
  deploy/release/update_public_table_visibility.py \
  deploy/release/update_public_ui_fixes.py \
  deploy/release/update_public_view_as_dashboards.py \
  deploy/release/update_public_walkthrough_fixes.py \
  deploy/release/verify_public_r19_candidate.py \
  scripts/audit_demo_readiness.py \
  scripts/complete_demo_report_coverage.py \
  scripts/complete_demo_showcase.py \
  scripts/customer_product.py \
  scripts/demo_company_names.py \
  scripts/demo_evidence.py \
  scripts/demo_feature_profile.py \
  scripts/demo_finance_examples.py \
  scripts/demo_material_walkthrough.py \
  scripts/demo_operational_examples.py \
  scripts/demo_portal_grants.py \
  scripts/demo_portal_walkthrough.py \
  scripts/demo_presentation_examples.py \
  scripts/demo_r44_approvers.py \
  scripts/demo_r44_automation.py \
  scripts/demo_r44_budgets.py \
  scripts/demo_r44_clock.py \
  scripts/demo_r44_delegation.py \
  scripts/demo_r44_expenses.py \
  scripts/demo_r44_history.py \
  scripts/demo_r44_leave.py \
  scripts/demo_r44_settings.py \
  scripts/demo_r44_setup.py \
  scripts/demo_r44_studio.py \
  scripts/demo_r44_team.py \
  scripts/demo_review_examples.py \
  scripts/demo_supporting_examples.py \
  scripts/demo_view_as_dashboards.py \
  scripts/demo_walkthrough_fixes.py \
  scripts/expand_sales_demo.py \
  scripts/extend_demo_readiness.py \
  scripts/native_recovery_drill.py \
  scripts/native_staging.py \
  scripts/runtime_bootstrap.py \
  scripts/runtime_config.py \
  scripts/seed_connected_demo.py \
  scripts/seed_construction_demo.py \
  scripts/seed_sales_demo_field.py \
  scripts/seed_sales_demo_plant.py \
  scripts/uae_calendar.py \
  scripts/verify_browser_bindings.py \
  scripts/verify_combined_product.py \
  scripts/verify_demo_readiness.py \
  scripts/verify_interior_forms.py \
  scripts/verify_material_lifecycle_forms.py > "$JAKH_FORM_BUNDLE"

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/view-as-dashboards-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "3ddcc61f58d140c20055694eed44eaff7fc88f57680c5395051ed66091b853d0" "$JAKH_FORM_TOOLS/addons/jakh_assurance/__manifest__.py" \
      "1f011bf1d71307024201bbb631c1e8857a924d74c13ceba46313d310a74bec5e" "$JAKH_FORM_TOOLS/addons/jakh_assurance/i18n/ar.po" \
      "2673b1cfe285719e1c546174ccf0c2a79309ff625638d260570184141ced53ba" "$JAKH_FORM_TOOLS/addons/jakh_assurance/models/assurance.py" \
      "ff725372cf07403747a7a733b47a5f8e8f390792a979e3ae440c67337f8a3593" "$JAKH_FORM_TOOLS/addons/jakh_assurance/models/documents.py" \
      "e46220680bf7745d78c75e380b4796968a68ac3613e31334ba767f70c9510807" "$JAKH_FORM_TOOLS/addons/jakh_assurance/static/src/locked_files.js" \
      "6914ff96981f0c0bf3558f113ea0aa15c85eec34d7fe37e1da7ca0e7498a661e" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "e8244532cef11d4bf1acf9308da6cdae68c7cc7a0e0f5f770f236e65136138e3" "$JAKH_FORM_TOOLS/addons/jakh_branding/controllers/__init__.py" \
      "e91c5b61d5fd9a9800e78ef0a0d0011aa373fa912450af2863ad914fcc4e0020" "$JAKH_FORM_TOOLS/addons/jakh_branding/controllers/activity_clock.py" \
      "629b053ba61aa1af000f20e1cb34ab9fafc3cbc1955eacb523dd7353c385894f" "$JAKH_FORM_TOOLS/addons/jakh_branding/controllers/routes.py" \
      "87dd6228969b740833ca98128dad267006bf290abdb96bcff0aafe45b5373402" "$JAKH_FORM_TOOLS/addons/jakh_branding/controllers/view_as.py" \
      "3059980387615406f957be9b385b5cb01de21b5f3097b030db7a5c6de967aedf" "$JAKH_FORM_TOOLS/addons/jakh_branding/i18n/ar.po" \
      "f90564942fefd01277054358cd15c08873320fc20fe6e28c3ea167412758788e" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/__init__.py" \
      "058f13ef57acbf6de49155e8f5a6af3555845a8bbb3f78f08db9e9d6c6258efe" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/activity_clock.py" \
      "be52b7b6ace7b927847902262999f6b0f5cf9801172087379cde8cd8614df8ab" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/branding.py" \
      "7d24bb4efe20d077083c52bb76b716af9cbe98bed7f861e33d2b69d19b591286" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/demo_calendar.py" \
      "3e30075d542fbcbaffe86b8e6181fcfb7ffa8db3b86056295beb3fc64fec3f49" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/demo_reset.py" \
      "442a2d932295e8f3d6db6b6978b3c2549ddb9f4b6f9899ea98586ede8c8cb266" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/view_as.py" \
      "373bcbbcf58c174eb414ac85bda36cb1cf8db4bad7557a7a45ad894ca296f9b6" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/activity_clock.js" \
      "02b292b2d542b9056eca1b25e100d5accc279b33ba61a20049b6b99f56a94d24" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/activity_clock.scss" \
      "3ce3f79788fb735d176ed61d49a821adfc4ab0e0c4fb7b90f7a82809c10d3b7d" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/activity_clock.xml" \
      "727c45af35b1b9ac1bd4cf74526f39f34066367a0ce11d97a8630c658da54c18" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/backend_branding.xml" \
      "7a1662907e02b2cf52d4a1d8ab9c3590dde421408a262487dda7f49a0743e625" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/date_locale.js" \
      "07a0838594f0a2562a122a55383505c3fe5be85dc11239ab3642d5e2350f58a0" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/form_visibility_guard.js" \
      "a7c3928a354ba9186c6947d5358b8941c99686a81f582c3edf00b4a6b9c47ab7" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/frontend_cleanup.js" \
      "38cde6f048ea9bf2490d395c6ea5d5c6c13829f89813e43b5cd9e72a2ab8da7c" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/frontend_cleanup.xml" \
      "ad731e301e62b2b9a65ae6a4d8fa849680f8249187b18a76d53bb608da426de7" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/icon_names.scss" \
      "7b14a1dd890fdf4966075c702c2c6ea3833ac7cc9dbe3bb9c6da5cf689714e5e" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/interior.scss" \
      "851345f157bdbd551ddd7854640106ec7dba888ae3dcec20d4a9b135a56195a6" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/list_alignment.js" \
      "63cabaefb3ab67f07e2385ba2cbd7e1af490d49ca35aa41902a9c88f9f9de4a4" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/readability.scss" \
      "8401c009f7cb9197e48a7b1e24ba8b3e2449e3c8380cfb6acd8ef004f8dedbb4" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/settings_page.scss" \
      "2ff83ae1ebf5730bcec243abbe6f691674e2694fc10eac221581cf4204f30ea7" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/view_as.scss" \
      "e8e2442da7021a7b82029cf2858bf3362b96c350d7b95ba6ff6b51559563cf52" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/view_as.xml" \
      "bc52730ef2ff0d431277b3fa60c6ce6ba2694cc4b17f2e33b18ac89047ed6ce0" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/branding_templates.xml" \
      "68d7a2afcc9a1b61f148787557c162c00296805d9e324e6feaa5a66deccf75b2" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/settings_cleanup.xml" \
      "bc4940f412b523d29fd46233865873504cbb85532ce95d2949ff5de406ce0617" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/vendor_name_templates.xml" \
      "34e75214d6f1a2e04092270cd0aab75bd8f3fe14ee913312fa08773d1b74ff51" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "897520166914ae59e3ba80c9ce2b2a84d2300e6283f45551e2f43317d33922ae" "$JAKH_FORM_TOOLS/addons/jakh_core/chatter_history.py" \
      "b7dd7814e524ffc8145e8fb5e973cf68b3d40345558710fd094cfd8bdb7cb90c" "$JAKH_FORM_TOOLS/addons/jakh_core/controllers/__init__.py" \
      "614cb630cb5f7a0d892f9d773b20f6ff1f95ef79b61402d09f9d2698d06aa517" "$JAKH_FORM_TOOLS/addons/jakh_core/controllers/delete_guard.py" \
      "9971d8f0d7c2e1b5bf9d100bcf437ed2600a295444404b47c4fc60ec039e7cf7" "$JAKH_FORM_TOOLS/addons/jakh_core/data/date_format.xml" \
      "7cda28308858fa9481290ec2691f9353e396af81f5e180668e8d36cb11b91d77" "$JAKH_FORM_TOOLS/addons/jakh_core/data/documentation/handbook.json" \
      "9e669822189acc8179ee3d46260b5fba6d05bc85a01354a4a5b7938623c9c751" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "630564fd84de891d80280e8b96785acb46aeb3e2ed3567fa1bca119bc12691f9" "$JAKH_FORM_TOOLS/addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py" \
      "f60ca178bff11ca24986b54398b4ab18fe7bafef64b57f273f45dd3510698731" "$JAKH_FORM_TOOLS/addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py" \
      "eb6868bae690e94e2e22a2087deb91e3d4ed1abb921f9c36c78c59b8b09efbf2" "$JAKH_FORM_TOOLS/addons/jakh_core/models/__init__.py" \
      "a76954159e9b7f2524331cbb208e66a3262bb3005ec05953d51236b9239c6113" "$JAKH_FORM_TOOLS/addons/jakh_core/models/access_setup.py" \
      "1d615ededca209d94ff864e717dc89a59d6ae056965ad0df0a88b48b69329ea4" "$JAKH_FORM_TOOLS/addons/jakh_core/models/approvals.py" \
      "399cc5e7e4e8f761c23040afca5f1c41d8e22a29f26b0022fc5e1031f7497b99" "$JAKH_FORM_TOOLS/addons/jakh_core/models/budget_lines.py" \
      "05c365173e75a2330411f682d678bfc036622919b0b9cb0fdca44064b4f15dcc" "$JAKH_FORM_TOOLS/addons/jakh_core/models/dashboard.py" \
      "caca96e998ee8ebbd0466ce8c1f88c4d9764bb78a7c0bf0e60e897e6049456b1" "$JAKH_FORM_TOOLS/addons/jakh_core/models/delete_guard.py" \
      "96a110fb6f5848f6b2d6f009c1a8ff561cf78c8d038c1966c2f4bca60162b738" "$JAKH_FORM_TOOLS/addons/jakh_core/models/foundation.py" \
      "e82064396e0b6196e91e9f118003470afdf9a4fc665020dd14c5888a4d4c551d" "$JAKH_FORM_TOOLS/addons/jakh_core/models/language.py" \
      "7006fbfb776b9fad41b75a5a6a082385351da0c98c2f0d52794e0b342aa5060e" "$JAKH_FORM_TOOLS/addons/jakh_core/models/project_language.py" \
      "8446069a96240e0b24e4aaae043a1fb9e0b8d735f8a24e3bef6ac1037c88119f" "$JAKH_FORM_TOOLS/addons/jakh_core/plural.py" \
      "1d3f9cdd2abce13019f3c771fba6e64f9f7e11bdbbc0a6b858d82a4f136d52e0" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/chart.js" \
      "fbfba0c4e40d69ad092130c0175f0083216f613c4413e4cd9ebae598e31a5d1a" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/chart.xml" \
      "f9f87ca23735c65c2aa22fa0e45f84205369844f524720abbb3c1dfe1d47810d" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/dashboard.js" \
      "5b28a6c2fae2ad2838c587ea40ad8ca0fad7358db167dd1ddcc2dbc006abd8ed" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/dashboard.xml" \
      "b359c58501c00e61931874859dcc6a5dc04682697833ece05dffd0fe156182de" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/data_centre.xml" \
      "9823c5be628be0aa26a9023e9af01f5605192d5fc589ec39b794524fbca88b74" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/delegations.js" \
      "147e8a3bc1add0d23a8de21df612f7dcb27ae4f3b58817e05393a3df1143ee91" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/delegations.xml" \
      "6d3659ac7979d428a0afda2888bdcde77827c292fba505dd607106f74c0a652d" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/delete_guard.js" \
      "e87e56d748c396b2cc591937ebf33f8e6a36685006a49371ff1c9cfef5a26df6" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/guides.js" \
      "6216a0cdd22979b31fc2c8f79deba4ab389cb1e570f419d572f92d7bb17964d5" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/guides.xml" \
      "b372ffd848b68b03f23c112462890e8bb04fa8ad8e5ae264769ba50c3dfb5042" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.js" \
      "6e312d1c276644e511558631458b5917cc97adfa81005bf667d210e7d5afb781" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "d092a3d7ae1bb1f9ab82469d603807e754c54f42187fbf4e09f5e4daf107bfeb" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.xml" \
      "1ad87897163581577a7d289f1a6560f92d5b484317bc6970e54b452ee85c8f7e" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "543ce20622789e7939d7ad99cdc57db92a862805da865eff13e4e96a0e8ba226" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/problem_number.js" \
      "af52d95003c1df61fd7933f57b36469f83604f587e438fc8329c64c7f6fd2746" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/problem_number.xml" \
      "794843eb31aa77fb27cc81a1e77ef1a3eb6d1d42f1981549184d8c3d5f3b74d2" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/theme.scss" \
      "425805cc5ca6e399f3dad164d5f3eb09ee3ef53c17dd51f12028f2030c97f863" "$JAKH_FORM_TOOLS/addons/jakh_core/views/access_setup_views.xml" \
      "96fe1ba82388b6e94ab44652d12168717de02182997792b875e37b66d4317c71" "$JAKH_FORM_TOOLS/addons/jakh_core/views/approval_views.xml" \
      "b9f7beadd2022997201cfc751c987dc930a84b555aa0e32dff5cd5855f40ef64" "$JAKH_FORM_TOOLS/addons/jakh_core/views/project_language_views.xml" \
      "f63982cdd5892ffe5aa1a2457e4895d0773c4f9838ec6cbd1cf6964df0014cb1" "$JAKH_FORM_TOOLS/addons/jakh_designer/README.md" \
      "0d7c74e86b263e1f184a175af4b31f888fe7bb08f17f4c70084c5ef1c24619d1" "$JAKH_FORM_TOOLS/addons/jakh_designer/__manifest__.py" \
      "3247eb14695ec7e0ceb0c9fb668687c178bdbdf66c4af02d334b87983f7e0e3f" "$JAKH_FORM_TOOLS/addons/jakh_designer/i18n/ar.po" \
      "e48cfd5affdcb7d48355363ba97839ab6b2bd5766e3425ed9a864253f5289735" "$JAKH_FORM_TOOLS/addons/jakh_designer/migrations/20.0.1.3.0/post-automation.py" \
      "cd2a54681899978e1c52356cbe2425c0d06dbe10e6ad6fc0e9ce4a2f3eb690ed" "$JAKH_FORM_TOOLS/addons/jakh_designer/models/automation.py" \
      "109b6fe69b039d2e8f9e0bf8807886b37566191fe5f6f1f733f7cd5a908deff8" "$JAKH_FORM_TOOLS/addons/jakh_designer/models/designer.py" \
      "e6bc8103bc10d317c6b3cf57c9c947639cdd40f74b88ec228d0db0d10416c768" "$JAKH_FORM_TOOLS/addons/jakh_designer/models/reporting.py" \
      "dd5e1cb6dc43382dcad5ef52b1b4b69260966d41515169ccfb6cec0c89e46343" "$JAKH_FORM_TOOLS/addons/jakh_designer/models/screens.py" \
      "21f7b50c675025dfb5d4dbb78240d38bd05e34d90c59b00a8d0e806a82a39ad3" "$JAKH_FORM_TOOLS/addons/jakh_designer/schema.py" \
      "a962fff7ed5521fcaca1d862a56818498e3d47db39398bf94a5971ecaf9761ea" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/automation_history.js" \
      "5f47dd642ddde2ae3941e8191aa8debfe67a4afb231f6e1fb71539dcebe0d120" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/automation_history.xml" \
      "a305ea81681679eecd222f58aefdced249148226fb731cf72b35ae37a5e79e7c" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/builders.js" \
      "f6ccaba12a8b5e87d0bb68bde01b234859444bbd997b632e0261233d588c796b" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/builders.scss" \
      "ceab836d6669e6ec09a7661bac33f29e0e00c83caa253be520ddd0af847d672c" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/builders.xml" \
      "029d860098a659d4e0cbb043ac0065d134740d6316be8aeccc64935e6c43e2e6" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/designer.js" \
      "fea6f40901a3ae98895794a0a5fd938669297d52d0fee43a2d91d5ce87e99719" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/designer.scss" \
      "8d3f110a5c7ee17051759be913395f1e7fc95cc6f1af6c64fbf666fe0b97bad8" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/designer.xml" \
      "bc8a48498b300991b218ddfee99be5d7f8c80f4e430f264278814f67a0cdc569" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/layout.js" \
      "bf89c336aa08b18c11fa50d8c19576669617a1cabe2b74aab495fe1e284e10ca" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/screens.js" \
      "fee0afcfefa09146f4c40df293c969bcca6319d0facfaa5563c79a36b495e4b8" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/screens.xml" \
      "027f027947af67150eac8aa7c27b37e4d37cc63f69077a9fc746fa10f390e373" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/studio_entry.js" \
      "fa8f6867aab3edc109f5cb489a46f2d6fb8339ee6e65b98e1eb7a005d64974ab" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/studio_home.js" \
      "a4d76f26badf70ccd836339eaebee28b3df2060edbeff7321c26052c35d561b7" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/studio_home.xml" \
      "e8f36bf94b514c31864bf179dce009c92c0e79cc4b1184e5b045d39f06bd3c9b" "$JAKH_FORM_TOOLS/addons/jakh_designer/views/automation_views.xml" \
      "5e868e8af6a574cf493295935d6d0c984b63c9b3c0cb93cbe7b3198dfb777689" "$JAKH_FORM_TOOLS/addons/jakh_designer/views/designer_views.xml" \
      "dd29d34d6478957c8f41bff231f41d504bafb4bec7e1d074ba956a5259ae7b27" "$JAKH_FORM_TOOLS/addons/jakh_estimate/__manifest__.py" \
      "a7fb49f3f831e0a7a40fca8ac51526b702e998c14de8e1a25a956b5623c600af" "$JAKH_FORM_TOOLS/addons/jakh_estimate/i18n/ar.po" \
      "849642dd21cbc35a181933cd7d035f83339db8df1c81b3fbd7701367deed060b" "$JAKH_FORM_TOOLS/addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py" \
      "c416a80d5a003c4b87e45832ca667ace68ef62870fa37c493a56fa4946cd672e" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/estimate.py" \
      "91b5c0d8a615fafd91a8d85ca4daf6ff101d9fff4d9a416ec3ab80654debf30d" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/tender.py" \
      "266f7b642b5ec1e39b69797cbf35dfe8470db1e7631b5f88a87b046ea565964e" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/estimate_views.xml" \
      "3b3dba770d25e480c9570fcad1863045034fadd78e75ce52aa02c622063dcd0a" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/tender_views.xml" \
      "3a7a9a6e0ef84481bca06c59692d18075a554d68a2b686ea1bc3004b8cb53b83" "$JAKH_FORM_TOOLS/addons/jakh_meeting/__manifest__.py" \
      "8d55e2fd5ea53c392750fab8ed934cbe25896905dbfdd205cfe9f4bba47f0b2a" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "2d4315092d383926134cd08b35eb543e55d00ce4d51e518a1bd5674dcfc53de7" "$JAKH_FORM_TOOLS/addons/jakh_operations/i18n/ar.po" \
      "1ed6b806e23d6eec289a215fcb05b45d80c521b61c7dd334367a529aeae2fc16" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/__init__.py" \
      "f529c465c9df3a09cfcc7bebc46812f1f4c52b21ca6874644e0e08562408c02b" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/boq_location_budget.py" \
      "03671c312be4a12f5c1bfd147bab2f32bc1e7e770dcbb0f8050b81a1660b2f37" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/certificate_completion.py" \
      "63f2308db7860b2d4f72a471ef26585ea78f2083b1daa19ea7c8de83b8267451" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/closeout_workflow.py" \
      "cfb0d4cf38b97435a48b65d19df2fecb0e515a9d557303d817f4560fed955e3d" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/commercial.py" \
      "94ff8be6ff86fce4c03cd501e9fea095c914bf44e71e01fe6e777d649cedd256" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/construction_reporting.py" \
      "a13c8d15f46c31b50796e827e9ae3820d790bf2a7edbaf7fc6d959772ad5309a" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/contract_measurement.py" \
      "95d3cd4e455f37106eb331ca038a433f97e0a50b6d22b769f55acc548b9361c7" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/contract_revision.py" \
      "6c87865faf422dc5c705e256cc93cef0ce5377475ef5cd4614a2cf07510c45c8" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/execution_controls.py" \
      "709085b654ea13584850c349277326dbb62cc201d8c0b2ead20cdffda690dd32" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/integration_mapping.py" \
      "f2ef537e8972060463cf753753f49a56b59044fc780f1405d0c2c62e2351d183" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/integration_workflow.py" \
      "aaa868f94fb01f5dc361f0e3e2fcd752a4f7b8831482ac28fc282cfb45a50640" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/landed_costs.py" \
      "e5a3a9fe9e4a441ce3292dd8ce08d147d375ea84cd8bb4acf71a756c93f2c3fd" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_lifecycle.py" \
      "cce2baef73a8e863b9755c002ee5d23f07b1754703a79d661d7290bb4e7d26f7" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_workflow.py" \
      "2d12623b7c41a6cd5b586c927eada3ff0dfdcb7d73af8c7374bd25a4f3a4f3e3" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/month_end.py" \
      "6b3a9374b657fa666b4508f781b09ba07c7b609339378f7ef72cd1d2496b8831" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/process_navigation.py" \
      "43ed82396e9daa59b0a20105f7d0309e1838ce6534ad4fb5625d6829dd5643d2" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/procurement.py" \
      "1c6a489e61fdc93ea9f1163330cb340839a0e875516cc595e7e2edbec755a947" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_control.py" \
      "8ed7e29dce07d135a36bb4f447a884d8128aa76fa1524b9cf2b122aa8cb46114" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_health.py" \
      "5a0ef49148a018c746b98990475a9490c9849447a1fed600d45c22a046975257" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_overview.py" \
      "2d2a3a6162894c3d0683577c2dd4e17ba12117a708ec59ad1e0194e4705f4c52" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_workspace.py" \
      "fd949f4a5dec6aa1b86e7a1402fe4734c81e65c7d350e802abaa3ba3ee102dec" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/purchase_report.py" \
      "68205f857a0486219cc39a3d6187837ea4f699fc1e904e2942ef9e0f2dccd4c6" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/reporting_workflow.py" \
      "cdb0170a55f8c8a458f8822c56359e01b9e26562e13ea474f245057a2b17226d" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/resource_workflow.py" \
      "3fff0420cb3a5ce5982a1ac017aaabda608c010a5c1296cb2bccd8cb65d0130a" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/role_centre_delivery.py" \
      "96f6f6e9476b8b17fa830cc7347fc513e90295f283612bca7e811020fd075c70" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/role_centre_outlook.py" \
      "f7fccf4128b08c37d27f26d35572b0b047db27cdebe6cb64738082d5aec8f8c1" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/stores.py" \
      "e208807ea7eb3334e9b1262df25d027ee52de4a4469685b8bb32496391e9cfaf" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_cash_workflow.py" \
      "64a16d91dd1e53c7e2e2587d2a5e44796a9d21fdde75d46a761459f673074028" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_workflow.py" \
      "7d5f5451dffa32e5a17976dd4f6e3792b4af294bc2ffd6a54d7300079ce20c18" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/construction_overview.scss" \
      "79148e3bc5a3b89af8e7c57810765c629f7f81bcf814985d75edbbdbf0f28ffd" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_overview.js" \
      "1bf1ba4c5c2662f2bdb79ecde88212ec1aefcca656bb7e10f1efc7596227bb7a" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_overview.scss" \
      "8850618e68e361a178e4c2670c045734c0c2f185eb03d22ea9889c60f5ec9027" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_overview.xml" \
      "386413bca62b08a36924ed45b22a910eaae8c20761593ff8b061dc5569457e3a" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.js" \
      "65b7ad283804b46909b5e112b2b1595bf75c15de04ca7bce906ccd0e19917b58" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.scss" \
      "32871173d75f5956a4ed86866e06b91b47de11ac7bcba4ce1135ca25ea0c4253" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.xml" \
      "a908b6499cdaaad7a77a5f8209e2f9b2bcb13c8667b6d28b1e8df807094f3080" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/closeout_workflow_views.xml" \
      "ab560da4ab6dff797487ae2fdd2a5aa4f12ebaac91bae544a8bd17ae5108c3fa" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/execution_control_views.xml" \
      "eff578015c44de0cd3278594ad7fe9e753a7162f4c64fad6f26e9115be9355c5" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/interior_views.xml" \
      "1ea4c303c22b280f34e4f9bb6fb1b877195012fcc8c418ad138588d74ffd01d3" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/material_return_views.xml" \
      "801190a7dff66f4f9d72ca5ff969193d5d5ad14ae1f2318efcba08b7fd11bfa2" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/material_workflow_views.xml" \
      "97f14f40a0c1b9ca9bc451fdb83693e3be33d03dca1baadc362ff676f8a1b2be" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/operations_views.xml" \
      "5f23f3e4eb1b19f335b620367dd490655c1829690d26a2783c6f0f39d5ec063a" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/project_control_views.xml" \
      "762b3891b83fa11622b98a71fd1e510f4df973a04a64da55b9fd3634adaa2b91" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/project_overview_views.xml" \
      "2c1c3e210d84f9b8f496725e7b3324717c8354113277b7bd2fd520e700e2ab87" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/report_dataset_views.xml" \
      "c431cc01a231caef6afd58164ee1d7cdc042e7b8fefa54ed20bf811a0c173866" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/reporting_workflow_views.xml" \
      "70941bc07173768719358a0c3d3e0691663e4ba93999ab6b4b58137a6edce314" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/wip_close_views.xml" \
      "4d2a31f1b135c64d4209418f57f0ac94ca911512aec2034b5a90ca7debdfe819" "$JAKH_FORM_TOOLS/addons/jakh_operations/wizard/financial_report.py" \
      "abc08cd5e583e9ec8ad63e60ca3f3ebb4cfccb609427dec9054199b720e47fb6" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "07f3c3f93725d0b9519866c99741f81ce53aa521c17598c03a0ef4d9d86e8e64" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/consultant.py" \
      "6e916a27a22f5e33095a431ab507d825aea13ebc32b1f3ded68041560cdbd4fa" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/views.py" \
      "957cecc635ac6b2d3cd36907bc171c0507e18288ca0f307e9a7dcc8c44f85bf7" "$JAKH_FORM_TOOLS/addons/jakh_portal/i18n/ar.po" \
      "747cb3dfc6275d47a1ead1e3c0f4bcf8d09de1a3d574e3f3fa7bc4c8ac27a3c2" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/external_scope.py" \
      "6b9c84c26d505696adbcbb6d125856bb3dd5e67fe1f1fac7951213c152cd0260" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/parties.py" \
      "ca03e3979cb745980fb73ad819a6172420861841342136c52c0e53af405ac0ab" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/portal.py" \
      "8d2b77e05d3d294ea97f2047d07a740d9ce2696d13132721b34e2c1b4d550a2a" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/supplier.py" \
      "1688f422e277109cd7cd21c243a2c64e917fbff70da6cce70b4084480558edae" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/src/portal.scss" \
      "e81ccbae0746d7816dc6426ffeebb0ea0de1c1e9d4ff2fe9fb92177983942f0d" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/party_views.xml" \
      "d03873ac2c28ec7259381426f121e20f5f3f3b09ecb7f4f8bf7f95f5ad416738" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_consultant_templates.xml" \
      "44a91f18a45dcdea459ad85840cb973d520d89b9a2db4f95cf319295e2eda595" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_templates.xml" \
      "ed026723a646f7b90904f14d967b71ed36b0a732cf0b9d734c5e8068aa701bb2" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/supplier_templates.xml" \
      "6522d55de1e74cc3c4cf32990b6d40a4fa5d31b7c162cb5e619bec788b1dd2e7" "$JAKH_FORM_TOOLS/addons/jakh_portal/wizard/external_access.py" \
      "f2b00a9d7d78bdbefef4a31f397daf13850e25784ebf94ff64e6aeb87be8ee4d" "$JAKH_FORM_TOOLS/addons/jakh_resources/__manifest__.py" \
      "e21d009875d3e141352d6908d3effff6435bdf7112f6c09baab92d6f7c930f54" "$JAKH_FORM_TOOLS/addons/jakh_resources/data/report_catalogue.xml" \
      "c8a66dd21bc5ee8660eb56792baafcb43b4357da91145df9c0976d9e178fcc1f" "$JAKH_FORM_TOOLS/addons/jakh_resources/data/uae_leave_types.xml" \
      "d664800fe26925b3e617e93ffe41cc11c4fe21e5f1f796137801b447d45abfa6" "$JAKH_FORM_TOOLS/addons/jakh_resources/i18n/ar.po" \
      "148cb26da035bc238efdc9e1424ebd89804b3cf19c0d995e4fff228e8ac9e1d9" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/__init__.py" \
      "a7f214876e73089d1a9a715574e0a47c6ab82310fd5bb11d3be670d3aade7010" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/delete_guard.py" \
      "8296667e87fc30a4131598a246700251e2a24a06be8dc825ae00a85562005638" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/my_team.py" \
      "259fe18fe482fe3d44b16cfd571015af43b8f1b0a628440959a8ec99a74a9d8f" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/role_centre.py" \
      "de7d7d7756c8dae516e8368ecda43248211d28069f939232a9ea814af941f6b9" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/time_off.py" \
      "a89f4d19d75c77ae695dee891b666c6ca8b457281d3227691a9957833591f14d" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/training.py" \
      "a7e3d07131da15ffa3993ac5b3a21553b1df92f67ad269b98afb5c8fc6573da0" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/my_team.js" \
      "8ca8787cc8c26109e41eb0c55332940fb5617a1cbd73ad97b9842015d2083381" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/my_team.scss" \
      "03f838c04365870effe5bcca2c7ada9e79f659089abace7647bfa13f8751aefe" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/my_team.xml" \
      "d9c53292557142fc7766df0afa0bb1d32d4b4540dfa253a34ae3a1d3ae700a89" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/maintenance_settings_views.xml" \
      "dd87566f95e859b5235134736264f738d67c443a4f603b92c0ff9a2512bd5ae3" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/my_team_views.xml" \
      "a44f6dcbc72b8f69e0960654bbfe19d21f392356079502971d35b3060bb4e232" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/time_off_views.xml" \
      "d86786793573c5afd57d1856fe2b19ac87b4c814cbd668b5803db31d214bd639" "$JAKH_FORM_TOOLS/addons/jakh_workflow/__manifest__.py" \
      "b26b6479c97bc56090a740832f5d4b03b7f94774f1b2f7685bce245f1bcc49a9" "$JAKH_FORM_TOOLS/addons/jakh_workflow/i18n/ar.po" \
      "aaed1746fc2906968c54f242eaaed9f5d1af4250dc5a7e89bcacc757ab5ed6a9" "$JAKH_FORM_TOOLS/addons/jakh_workflow/onboarding.py" \
      "2228e253205bee45136fbc5fd1265335befe8a55f967ec7c852d89632c03ebd8" "$JAKH_FORM_TOOLS/addons/jakh_workflow/static/src/onboarding.scss" \
      "e226f8976e9540adc154d3c87be8a4e788af0785f3c7952e1e33afea2e1575e4" "$JAKH_FORM_TOOLS/addons/jakh_workflow/views/onboarding_views.xml" \
      "665a9ff9c8c7d5a5f0b0813c7cd1c9ec0f4a3c143a5d066a85137dd4b8b6fbf6" "$JAKH_FORM_TOOLS/deploy/offsite/jakh_backup.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_FORM_TOOLS/deploy/pdf/chromium-seccomp.json" \
      "c1047ed4bf77fbe3920de91f980883934acfef64f559d93f06e14b61b208b893" "$JAKH_FORM_TOOLS/deploy/release/cleanup_combined_rehearsals.py" \
      "ffa8c1a4951b37ea3b8a9234c1532137d1a8be91c01fcc0c3571e09061f11d8b" "$JAKH_FORM_TOOLS/deploy/release/cleanup_failed_r24_rehearsal.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_FORM_TOOLS/deploy/release/cleanup_public_history.py" \
      "80be47be656b58075f4771f948b8975f969cb1e0cb89440c1ce489ce30688359" "$JAKH_FORM_TOOLS/deploy/release/combined_product_candidate.py" \
      "194b9fa23babd20ac7b3c44ea0cf236109a9ae5a8ee0635cf601d25900ea5805" "$JAKH_FORM_TOOLS/deploy/release/compact_overlay.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_FORM_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "e30f9188d94cabedddff0c04504f3365ac03e6b99809776cbc0ad3a58472f60c" "$JAKH_FORM_TOOLS/deploy/release/demo_readiness_candidate.py" \
      "0cc793758b3895f2f91bcedd670a28845892da9a9290dd4e70bab38840a749bc" "$JAKH_FORM_TOOLS/deploy/release/demo_reset.py" \
      "2a7f7a1f2506ce3f3eaa47d0f027d422cd7c0e493956c3dd0c32526f97794473" "$JAKH_FORM_TOOLS/deploy/release/flatten_image.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_FORM_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "b1be8b1efcb71d9351eb805c02b60ba239b707f5bc2c303201016c922f259e8e" "$JAKH_FORM_TOOLS/deploy/release/material_lifecycle_candidate.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_FORM_TOOLS/deploy/release/public_r19_launcher.py" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_FORM_TOOLS/deploy/release/publish_public_r19.py" \
      "9be244cc5606c7d20cff5ec1156e468ce74fdf4deea9229ccd1e2298f0a786f3" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/__init__.py" \
      "3a2de165e9cbd95630b7c7aef9f5ee06ecc45920d18e13e1b1fe926fd2d5cde7" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/approvers.py" \
      "52cb41b3cb382606c657ff50a6b4522626dea480d3d65b020f4dbfdb42171f75" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/automation.py" \
      "66745e4632cd8684fa71cd60052418716a528434cd52f42e93cd194dcb99402f" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/budgets.py" \
      "ef5ab1b46cedfca0e29a0355f14944fcf4c991eeaa7a15f5e81462fac9277baf" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/clock.py" \
      "6d8f915e957bd834f76f574359f50bfbcf19f801941c37614e25b02689872328" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/delegation.py" \
      "e83da9bfcafb4b1c9eec97cac5a9977c59064443c3ad031ab4acb6a2da7b6ea3" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/delete.py" \
      "48313023674e74f1f185f1fa538e3a1d84b437035156319367cec4f515e208c3" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/expenses.py" \
      "38bbea8c07f906396b45bdc0641bac39d066b7bce2994337054ebd64903f7dff" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/history.py" \
      "fba1bd8bb6da75f7f30cae4fa3585f5057c1239973a043ac8e4fb84355b78987" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/leave.py" \
      "6eeeb5efdc6517bf81e3b95951728ab5ccc1293dd01809b9e0e0d5764d225d72" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/projects.py" \
      "f4390ee3af149d1d35fc5a1ab99de577541b09699a90926e59c3fbd58adbf632" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/settings.py" \
      "de01f97df2f19c05a91b650bd1c0f129fde9a6d631390953f46a9597624cda8d" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/setup.py" \
      "2b551477846fd65f6dc914886b840930e111656e512eacb315d12e4d12d411a7" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/studio.py" \
      "67a7e0f1f7dd91cce06ecd4d8ac856e7a7be7b02ade2888f1315d1518d02b00a" "$JAKH_FORM_TOOLS/deploy/release/r44_checks/team.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "73bfe053a83f60afa2b28b8104cc3eb487114a7281110d3424b58bbc9d95519e" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "791a81ae2e5c4bf35cd15dffd078d2f38dc52910787fbcbb060731354b6f4e15" "$JAKH_FORM_TOOLS/deploy/release/update_public_ai_checks.py" \
      "727d0ef06e223c06d461f3f60ee725f0a757ef446d17a8b55767b7c061986f2d" "$JAKH_FORM_TOOLS/deploy/release/update_public_app_icons.py" \
      "f6def761e3ffe6ec8816e487cc223a8e1088e930fc2d58b674146b03285d510c" "$JAKH_FORM_TOOLS/deploy/release/update_public_apps_cleanup.py" \
      "6db22607b1850faabf1693bca5cc0b448aa61c50e3f15240f7d1358fd0730a14" "$JAKH_FORM_TOOLS/deploy/release/update_public_brand_grants.py" \
      "6a31e45a6df8aeb76d366fdf0034983e8bb2615df6279e0fcb14e7658fe64750" "$JAKH_FORM_TOOLS/deploy/release/update_public_browser_review.py" \
      "5d99b187ce09b2ee7469cccb139edc7a41b9fe91b25940d8244ceb72024e0d7d" "$JAKH_FORM_TOOLS/deploy/release/update_public_combined_product.py" \
      "0eabac9368bd926be8e1ae8404e2d536069d44c0c9e448e7f10b0dcb700247dd" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_coverage.py" \
      "0187caa1d034ed5f8e4f212e9143f37d6e4e41986aa8c04c02d84e10535f7fb4" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_readiness.py" \
      "7186d98e388bf4462055faac1ee2c3de9158965923af3acac94ca461d2e6e64e" "$JAKH_FORM_TOOLS/deploy/release/update_public_erp_review.py" \
      "b947023e0d1e0306c759631e049fafe088d016b01be738b4511086fd7df85406" "$JAKH_FORM_TOOLS/deploy/release/update_public_flat_base.py" \
      "94e4ccec8f18f17f39b79954d206621656d5cc3c8c92f4c581c7668aa028f2de" "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
      "09d3ef366340a134f1cde41476db5780084219b00a7ec59f4710316f52dfe267" "$JAKH_FORM_TOOLS/deploy/release/update_public_interior.py" \
      "fdf678829a87a922334667ec7ecfd3dedc3fed39ab81c7175681f1106752e01e" "$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py" \
      "9e0b3c3a2a32fb2ac266c1c22e3de0b1c60e464defc0aa8a8d983bb2447eeb51" "$JAKH_FORM_TOOLS/deploy/release/update_public_module_icons.py" \
      "7418627753348edc9e88db5cb5cd6ce89b380aeb36e3e6a3133524330516a4d7" "$JAKH_FORM_TOOLS/deploy/release/update_public_portals_review.py" \
      "da1e9b2ebf210d4b43b17c8a2a9d97b68809be036a99edd201db76757f8534cb" "$JAKH_FORM_TOOLS/deploy/release/update_public_recording_settings.py" \
      "d4bc5b993d272f863aec26b559fbcb6a4105428034b184ab9e5a5428063684ea" "$JAKH_FORM_TOOLS/deploy/release/update_public_search_icons.py" \
      "f7df452a60bf2007d8a1fb3bd1be705772db17a3e4f85cf15b54a51de53539b9" "$JAKH_FORM_TOOLS/deploy/release/update_public_speed_names.py" \
      "9cb6a876d00a3ec91550dcf2f8da815f1729a77ed066e30cc2141a180094f0b3" "$JAKH_FORM_TOOLS/deploy/release/update_public_table_visibility.py" \
      "e31ab070dd979b65587c6a168fc54605bb6813d8db387e03448679098cc81692" "$JAKH_FORM_TOOLS/deploy/release/update_public_ui_fixes.py" \
      "2d51b80eb4fb9c45934856e23fd90360fe20255a02a0d7aa6d700577cf998e6b" "$JAKH_FORM_TOOLS/deploy/release/update_public_view_as_dashboards.py" \
      "bde33c05d5acd6b5fc81a252e8f7b3e78d35c5dff0d5853ab2662c110f371d7f" "$JAKH_FORM_TOOLS/deploy/release/update_public_walkthrough_fixes.py" \
      "12257130c76bbe64555bb0ae483c6863a2c44c1c063c9d20ae54612e1b7dc451" "$JAKH_FORM_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "6d691e989cef3adb62a52aee16a65dcbc2c3f3a4da429b3a298fb885be14d9ad" "$JAKH_FORM_TOOLS/scripts/audit_demo_readiness.py" \
      "3b590d6994f307d0a7be4a18f9739b9dcaa3553844b2e133c3e1b358edd751b6" "$JAKH_FORM_TOOLS/scripts/complete_demo_report_coverage.py" \
      "17c2ae4e759a6924588c900c1fa1b852a2fc2450af31c52110cf1d77e2727626" "$JAKH_FORM_TOOLS/scripts/complete_demo_showcase.py" \
      "2aaa72b7993142e2ec8ea8edafcf8463e4b1ed9e15fcbff1887ec6e52c25ad03" "$JAKH_FORM_TOOLS/scripts/customer_product.py" \
      "04edb125df16885055d5e96c732c0f095bdbaf3776da0b2494b7a747de4e4162" "$JAKH_FORM_TOOLS/scripts/demo_company_names.py" \
      "83fe7895c5f009d4764b542aa15a96ddf8ba324d64decf787d4d848e737f7224" "$JAKH_FORM_TOOLS/scripts/demo_evidence.py" \
      "fcdaf9758129e7aafb454afdf6406b378b00ea284748e7da50341d8b53c0f1be" "$JAKH_FORM_TOOLS/scripts/demo_feature_profile.py" \
      "d8b22c17a8f41ae291fd9fbc3788b4015c94ceb3bc19a6aafd78899aca5ba080" "$JAKH_FORM_TOOLS/scripts/demo_finance_examples.py" \
      "6a606a5bc2e404cf47ccd2a8cf5eda26123ff75879bd54803c205211720dc4ca" "$JAKH_FORM_TOOLS/scripts/demo_material_walkthrough.py" \
      "dc05a8329efe6e0a72aa159ab30df1c6352af0fbb8c83dbbca2e9da2a65f84d8" "$JAKH_FORM_TOOLS/scripts/demo_operational_examples.py" \
      "9ec96c100309bb9711724a3b994ebff7ce4683666e5eaf64c14ed377c5a5a81a" "$JAKH_FORM_TOOLS/scripts/demo_portal_grants.py" \
      "2a2813bee63b405c658c6003716659aee913295f4ea213862d8890a1d1ea1eaa" "$JAKH_FORM_TOOLS/scripts/demo_portal_walkthrough.py" \
      "8b5598e352fd40b2a365e74cb9dc9dc533d786f89698389befbd84e725becd2e" "$JAKH_FORM_TOOLS/scripts/demo_presentation_examples.py" \
      "b9930898783c977cdd981abdcb5feb4ab1e54420a72e0f0f274d1212aee16546" "$JAKH_FORM_TOOLS/scripts/demo_r44_approvers.py" \
      "483edea6096e928e38edf8e5f8bf39734e5878734db1050580b7f5a7d8780865" "$JAKH_FORM_TOOLS/scripts/demo_r44_automation.py" \
      "d2bf78cc93c6b4141a3eb283e7b1a5c5651dbb9000f141d27b9b632b3c71cd0b" "$JAKH_FORM_TOOLS/scripts/demo_r44_budgets.py" \
      "e76ba6e79b2a6ef0bf7c399cdaeadaa5a845077543f68071eb8904cba19f5f98" "$JAKH_FORM_TOOLS/scripts/demo_r44_clock.py" \
      "b6347a460ac91fed117b7c6a36798d107c7450997e08dd174ab89d15659eea08" "$JAKH_FORM_TOOLS/scripts/demo_r44_delegation.py" \
      "77e5d78499299591abada910198698f244968cb0879297c1b59da766cffe6d45" "$JAKH_FORM_TOOLS/scripts/demo_r44_expenses.py" \
      "92fe56764c0d5a2a4860bde714b79592391275c0c5bc821a4bf6f8a5a2ee2916" "$JAKH_FORM_TOOLS/scripts/demo_r44_history.py" \
      "9ebe8541dd61be97bdbb0bec3a91d46e54dea9584329d12402979e0f3d4ce0a2" "$JAKH_FORM_TOOLS/scripts/demo_r44_leave.py" \
      "00f75f3668a2aaaf2af179a9fd305706f0ce3792228d04b515c792de03892880" "$JAKH_FORM_TOOLS/scripts/demo_r44_settings.py" \
      "8f22dbb2a8000b6f2dfb7a0e2d35e99d51b69518fe799412489bc403f96e9f5d" "$JAKH_FORM_TOOLS/scripts/demo_r44_setup.py" \
      "132e0105f8081fa7814b16b8e159050550b42741ec3c50f2ad005069c1cd1208" "$JAKH_FORM_TOOLS/scripts/demo_r44_studio.py" \
      "2d49be39552370a602419441834bcaab4008af98892e9bbfa649ad7905290169" "$JAKH_FORM_TOOLS/scripts/demo_r44_team.py" \
      "8826ba31d94e28ca0c4d8d259f42017a8d23763232a3d809c516b420f9dfb582" "$JAKH_FORM_TOOLS/scripts/demo_review_examples.py" \
      "3214034b96435fa3528d3bc2f517c696cf84d10f81cdea90369c267b0005651b" "$JAKH_FORM_TOOLS/scripts/demo_supporting_examples.py" \
      "e8f67118210e854fd422927f0b5bcc75cd836180d501113ed031b518025749e7" "$JAKH_FORM_TOOLS/scripts/demo_view_as_dashboards.py" \
      "225012af693baa3ff825c59fb18e0223e822b87bd5e53ec3ccbb4630caec5e01" "$JAKH_FORM_TOOLS/scripts/demo_walkthrough_fixes.py" \
      "164371480a1f585ae3b2ae360cc7b1e94006d6ac7ed504c0e1ae603ac282ad01" "$JAKH_FORM_TOOLS/scripts/expand_sales_demo.py" \
      "6fc04be6e13c7b849101d981a9c783d388ea6955498fd57266ca118e129129cf" "$JAKH_FORM_TOOLS/scripts/extend_demo_readiness.py" \
      "a42ecd59e0ec274c4457bd0ddf11aa4cd4f1e6af2bc1744dc4ce571801d8e513" "$JAKH_FORM_TOOLS/scripts/native_recovery_drill.py" \
      "04342cee329e8afb2c4c46c895df73434681b383036954aa5e69bda190d78aa1" "$JAKH_FORM_TOOLS/scripts/native_staging.py" \
      "148e828a4e82434300f8e43e7fee19ce7ebe25392dcddaee45a94482af503021" "$JAKH_FORM_TOOLS/scripts/runtime_bootstrap.py" \
      "d6a77bd19e20a9aef5ff931595e2564e5617f1d26cdbfc9622eb91e3841ee92d" "$JAKH_FORM_TOOLS/scripts/runtime_config.py" \
      "7e0f63376c34201708438084403b17ad7837a8e22ffd2996a6ca9cff48a55e07" "$JAKH_FORM_TOOLS/scripts/seed_connected_demo.py" \
      "399fbd6fb5e4a59207affb113e4e7a8f05410897d5ea53784e459645c4548417" "$JAKH_FORM_TOOLS/scripts/seed_construction_demo.py" \
      "a098f1da2d5be3978880b867fc1c2d343cbb0134a88297d938d996442cfc37e2" "$JAKH_FORM_TOOLS/scripts/seed_sales_demo_field.py" \
      "639d757b199091dfa66963f0c0fa817743c7eaf6b41f33afd4dba2eb18889740" "$JAKH_FORM_TOOLS/scripts/seed_sales_demo_plant.py" \
      "6aca4e14ed52a5a33c3862963c2822de5579519defe7a3121adb24a7fe248fce" "$JAKH_FORM_TOOLS/scripts/uae_calendar.py" \
      "6f6493f2b4d605db6e9f73739296555d9a2cdffd8aa9915b983bbc715237c277" "$JAKH_FORM_TOOLS/scripts/verify_browser_bindings.py" \
      "f899441bc6a18514ff5b7b0bfaad93fc3e48d17ab136e22bf34fb2ca20cb7e0e" "$JAKH_FORM_TOOLS/scripts/verify_combined_product.py" \
      "22cbe3e2bceb71e25a94dbd757fd24fce5a19eab692d32b570e63d043f26b210" "$JAKH_FORM_TOOLS/scripts/verify_demo_readiness.py" \
      "4338d038bcf358360feda5bca9ffac5c79755101b3803fa661798a18825a5c7b" "$JAKH_FORM_TOOLS/scripts/verify_interior_forms.py" \
      "ef7a0c46dcb56b16b48144edf7056072b4e38291b468de7ebfb6f553eb5e9c00" "$JAKH_FORM_TOOLS/scripts/verify_material_lifecycle_forms.py" \
      | sha256sum --check -
    echo "View-as dashboards update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-view-as-dashboards-$(date -u +%Y%m%dT%H%M%S)"
    echo "View-as dashboards update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_view_as_dashboards.py" \
      --source "'"$JAKH_FORM_REF"'" &
    JAKH_FORM_WAIT_PID=$!
    JAKH_FORM_CURSOR=
    while kill -0 "$JAKH_FORM_WAIT_PID" 2>/dev/null; do
      if [ -n "$JAKH_FORM_CURSOR" ]; then
        JAKH_FORM_LOG=$(sudo journalctl -u "$JAKH_FORM_UNIT" --after-cursor "$JAKH_FORM_CURSOR" --show-cursor --no-pager -o cat) || JAKH_FORM_LOG=
      else
        JAKH_FORM_LOG=$(sudo journalctl -u "$JAKH_FORM_UNIT" --show-cursor --no-pager -o cat) || JAKH_FORM_LOG=
      fi
      if [ -n "$JAKH_FORM_LOG" ]; then
        printf "%s\n" "$JAKH_FORM_LOG" | sed "/^-- cursor: /d"
        JAKH_FORM_CURSOR=$(printf "%s\n" "$JAKH_FORM_LOG" | sed -n "s/^-- cursor: //p" | tail -n 1)
      fi
      sleep 10
    done
    if wait "$JAKH_FORM_WAIT_PID"; then
      JAKH_FORM_STATUS=0
    else
      JAKH_FORM_STATUS=$?
    fi
    sudo journalctl -u "$JAKH_FORM_UNIT" -n 120 --no-pager -o cat
    exit "$JAKH_FORM_STATUS"
  ' < "$JAKH_FORM_BUNDLE"
