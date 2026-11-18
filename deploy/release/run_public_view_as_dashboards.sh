#!/usr/bin/env bash
# R44 View-as dashboards (18 November 2026) on the exact live R43 (owner-run from Google Cloud Shell only).
# Sends the reviewed release tools, R43's files (byte-identical where R44 does not change them), R44's 20 addon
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
  addons/jakh_branding/__manifest__.py \
  addons/jakh_branding/controllers/view_as.py \
  addons/jakh_branding/i18n/ar.po \
  addons/jakh_branding/models/__init__.py \
  addons/jakh_branding/models/demo_calendar.py \
  addons/jakh_branding/models/demo_reset.py \
  addons/jakh_branding/models/view_as.py \
  addons/jakh_branding/static/src/backend_branding.xml \
  addons/jakh_branding/static/src/date_locale.js \
  addons/jakh_branding/static/src/form_visibility_guard.js \
  addons/jakh_branding/views/branding_templates.xml \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/data/date_format.xml \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py \
  addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py \
  addons/jakh_core/models/__init__.py \
  addons/jakh_core/models/access_setup.py \
  addons/jakh_core/models/budget_lines.py \
  addons/jakh_core/models/dashboard.py \
  addons/jakh_core/models/language.py \
  addons/jakh_core/models/project_language.py \
  addons/jakh_core/plural.py \
  addons/jakh_core/static/src/dashboard.js \
  addons/jakh_core/static/src/data_centre.xml \
  addons/jakh_core/static/src/guides.xml \
  addons/jakh_core/static/src/home.js \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/static/src/home.xml \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_core/views/access_setup_views.xml \
  addons/jakh_core/views/project_language_views.xml \
  addons/jakh_designer/__manifest__.py \
  addons/jakh_designer/i18n/ar.po \
  addons/jakh_designer/static/src/builders.xml \
  addons/jakh_designer/static/src/designer.xml \
  addons/jakh_designer/static/src/screens.xml \
  addons/jakh_estimate/__manifest__.py \
  addons/jakh_estimate/i18n/ar.po \
  addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py \
  addons/jakh_estimate/models/estimate.py \
  addons/jakh_estimate/models/tender.py \
  addons/jakh_estimate/views/estimate_views.xml \
  addons/jakh_estimate/views/tender_views.xml \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/i18n/ar.po \
  addons/jakh_operations/models/boq_location_budget.py \
  addons/jakh_operations/models/certificate_completion.py \
  addons/jakh_operations/models/closeout_workflow.py \
  addons/jakh_operations/models/commercial.py \
  addons/jakh_operations/models/construction_reporting.py \
  addons/jakh_operations/models/contract_measurement.py \
  addons/jakh_operations/models/contract_revision.py \
  addons/jakh_operations/models/execution_controls.py \
  addons/jakh_operations/models/landed_costs.py \
  addons/jakh_operations/models/material_lifecycle.py \
  addons/jakh_operations/models/material_workflow.py \
  addons/jakh_operations/models/month_end.py \
  addons/jakh_operations/models/procurement.py \
  addons/jakh_operations/models/project_control.py \
  addons/jakh_operations/models/reporting_workflow.py \
  addons/jakh_operations/models/subcontract_cash_workflow.py \
  addons/jakh_operations/models/subcontract_workflow.py \
  addons/jakh_operations/views/closeout_workflow_views.xml \
  addons/jakh_operations/views/execution_control_views.xml \
  addons/jakh_operations/views/interior_views.xml \
  addons/jakh_operations/views/material_return_views.xml \
  addons/jakh_operations/views/material_workflow_views.xml \
  addons/jakh_operations/views/operations_views.xml \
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
  addons/jakh_portal/views/party_views.xml \
  addons/jakh_portal/views/portal_consultant_templates.xml \
  addons/jakh_portal/views/portal_templates.xml \
  addons/jakh_portal/wizard/external_access.py \
  addons/jakh_resources/__manifest__.py \
  addons/jakh_resources/data/report_catalogue.xml \
  addons/jakh_resources/i18n/ar.po \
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
      "aa13885fb91151bcd34d391a1794c89a2fdce10c2b99bae428279918442a6c85" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "87dd6228969b740833ca98128dad267006bf290abdb96bcff0aafe45b5373402" "$JAKH_FORM_TOOLS/addons/jakh_branding/controllers/view_as.py" \
      "e965a1b40ce9c3be0664590bb85c675ba5bf166ffb77ff608ab2a301276bda4e" "$JAKH_FORM_TOOLS/addons/jakh_branding/i18n/ar.po" \
      "4f67c286de7a6af8f849fe76360ed6875c154727985e04997446bfd2adcae360" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/__init__.py" \
      "9b0fb6bd7809b11dd59c094ee992bdd8a17c42de1662abd9cd9e5a33f3d32f22" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/demo_calendar.py" \
      "3e30075d542fbcbaffe86b8e6181fcfb7ffa8db3b86056295beb3fc64fec3f49" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/demo_reset.py" \
      "442a2d932295e8f3d6db6b6978b3c2549ddb9f4b6f9899ea98586ede8c8cb266" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/view_as.py" \
      "727c45af35b1b9ac1bd4cf74526f39f34066367a0ce11d97a8630c658da54c18" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/backend_branding.xml" \
      "7a1662907e02b2cf52d4a1d8ab9c3590dde421408a262487dda7f49a0743e625" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/date_locale.js" \
      "07a0838594f0a2562a122a55383505c3fe5be85dc11239ab3642d5e2350f58a0" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/form_visibility_guard.js" \
      "bc52730ef2ff0d431277b3fa60c6ce6ba2694cc4b17f2e33b18ac89047ed6ce0" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/branding_templates.xml" \
      "2784834e42e6571bb8d37de322f7f2a74b0880f05f847a4ce9c7a103fadbeca3" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "9971d8f0d7c2e1b5bf9d100bcf437ed2600a295444404b47c4fc60ec039e7cf7" "$JAKH_FORM_TOOLS/addons/jakh_core/data/date_format.xml" \
      "4605d25609ea46ccaa91caf689aa36592a4079f22d3863f4c227058c7f528cb4" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "630564fd84de891d80280e8b96785acb46aeb3e2ed3567fa1bca119bc12691f9" "$JAKH_FORM_TOOLS/addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py" \
      "f60ca178bff11ca24986b54398b4ab18fe7bafef64b57f273f45dd3510698731" "$JAKH_FORM_TOOLS/addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py" \
      "cc8d84cdc5d61b5ed928539929f5d6e319c08c421b4804dd2cbaf6c12f59cf35" "$JAKH_FORM_TOOLS/addons/jakh_core/models/__init__.py" \
      "a76954159e9b7f2524331cbb208e66a3262bb3005ec05953d51236b9239c6113" "$JAKH_FORM_TOOLS/addons/jakh_core/models/access_setup.py" \
      "399cc5e7e4e8f761c23040afca5f1c41d8e22a29f26b0022fc5e1031f7497b99" "$JAKH_FORM_TOOLS/addons/jakh_core/models/budget_lines.py" \
      "ca5b527a064eb3d833732af1d2584b0f937b6aaa4653c5c69a9933b80ef9316e" "$JAKH_FORM_TOOLS/addons/jakh_core/models/dashboard.py" \
      "7bbebc28bd4e13fd36ed1fb0540ccebcd3859cc01d0f0c2476aa4d38c2234430" "$JAKH_FORM_TOOLS/addons/jakh_core/models/language.py" \
      "7006fbfb776b9fad41b75a5a6a082385351da0c98c2f0d52794e0b342aa5060e" "$JAKH_FORM_TOOLS/addons/jakh_core/models/project_language.py" \
      "8446069a96240e0b24e4aaae043a1fb9e0b8d735f8a24e3bef6ac1037c88119f" "$JAKH_FORM_TOOLS/addons/jakh_core/plural.py" \
      "4a12a613ae3f13e0a50856d2a9092c3520d9ed870e06c03474a0c9c067f3900c" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/dashboard.js" \
      "b359c58501c00e61931874859dcc6a5dc04682697833ece05dffd0fe156182de" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/data_centre.xml" \
      "6216a0cdd22979b31fc2c8f79deba4ab389cb1e570f419d572f92d7bb17964d5" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/guides.xml" \
      "b372ffd848b68b03f23c112462890e8bb04fa8ad8e5ae264769ba50c3dfb5042" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.js" \
      "4e95e67a1fb4430e9f1bbed50e1faaa88b93d52b414c658f214a86bc727611b9" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "d092a3d7ae1bb1f9ab82469d603807e754c54f42187fbf4e09f5e4daf107bfeb" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.xml" \
      "1ad87897163581577a7d289f1a6560f92d5b484317bc6970e54b452ee85c8f7e" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "425805cc5ca6e399f3dad164d5f3eb09ee3ef53c17dd51f12028f2030c97f863" "$JAKH_FORM_TOOLS/addons/jakh_core/views/access_setup_views.xml" \
      "b9f7beadd2022997201cfc751c987dc930a84b555aa0e32dff5cd5855f40ef64" "$JAKH_FORM_TOOLS/addons/jakh_core/views/project_language_views.xml" \
      "8dddef9a57b60dec461b95cf5970eb34fedf6783f5f05643c717e83e624b6c15" "$JAKH_FORM_TOOLS/addons/jakh_designer/__manifest__.py" \
      "49c38545ea1945861c7be580acb2b227bd26b9ce0fd473fd7656becb6d21442a" "$JAKH_FORM_TOOLS/addons/jakh_designer/i18n/ar.po" \
      "4d85ecb4caeb442122ac31cd6e93deea6c68cef36a733582f8b1cee5e6cb68af" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/builders.xml" \
      "a92c6948d24b484b04b11bcf332eb130cf253d4eef3b61c0bdd16ae6f8f47eb1" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/designer.xml" \
      "1ab94618c1285d72b90628b21697381a0f461ff13132f19d0383a706040590df" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/src/screens.xml" \
      "dd29d34d6478957c8f41bff231f41d504bafb4bec7e1d074ba956a5259ae7b27" "$JAKH_FORM_TOOLS/addons/jakh_estimate/__manifest__.py" \
      "a7fb49f3f831e0a7a40fca8ac51526b702e998c14de8e1a25a956b5623c600af" "$JAKH_FORM_TOOLS/addons/jakh_estimate/i18n/ar.po" \
      "849642dd21cbc35a181933cd7d035f83339db8df1c81b3fbd7701367deed060b" "$JAKH_FORM_TOOLS/addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py" \
      "c416a80d5a003c4b87e45832ca667ace68ef62870fa37c493a56fa4946cd672e" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/estimate.py" \
      "91b5c0d8a615fafd91a8d85ca4daf6ff101d9fff4d9a416ec3ab80654debf30d" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/tender.py" \
      "266f7b642b5ec1e39b69797cbf35dfe8470db1e7631b5f88a87b046ea565964e" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/estimate_views.xml" \
      "3b3dba770d25e480c9570fcad1863045034fadd78e75ce52aa02c622063dcd0a" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/tender_views.xml" \
      "05d3b82060dbe0fffe61bf1a20bb3f423db46bd6a7bc139d301044d9f3945ad1" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "6ddb9d396bd467d2f1d5df1283f1d426c00a56cfc750bacc2ababedd8a33ed82" "$JAKH_FORM_TOOLS/addons/jakh_operations/i18n/ar.po" \
      "d8b2d94d2d40a34b11e6652e2e53096458941b10d8f8ef6a8409161770cb2455" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/boq_location_budget.py" \
      "03671c312be4a12f5c1bfd147bab2f32bc1e7e770dcbb0f8050b81a1660b2f37" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/certificate_completion.py" \
      "63f2308db7860b2d4f72a471ef26585ea78f2083b1daa19ea7c8de83b8267451" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/closeout_workflow.py" \
      "c9005ffcc207bb02fe702ccdde2ef5fb1da8ad954eb914647a2bab879c78db30" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/commercial.py" \
      "7a8b99dd0501d463411ce622258de5267bd77eee5019b730eb6bd7b20d0a45cf" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/construction_reporting.py" \
      "a13c8d15f46c31b50796e827e9ae3820d790bf2a7edbaf7fc6d959772ad5309a" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/contract_measurement.py" \
      "1bdd1434ac77f646d3bddf02d95042caa816dafbcfdc98117c57577a01b1a87e" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/contract_revision.py" \
      "fd3411b6c9c918207c8c8b967550e687328b60d60409ade070c71cfa621c07ca" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/execution_controls.py" \
      "aaa868f94fb01f5dc361f0e3e2fcd752a4f7b8831482ac28fc282cfb45a50640" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/landed_costs.py" \
      "e5a3a9fe9e4a441ce3292dd8ce08d147d375ea84cd8bb4acf71a756c93f2c3fd" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_lifecycle.py" \
      "26555d638df4986bd00a844f37fa6fdf3d37a2faceb2b67a113d36d5612c68a4" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_workflow.py" \
      "2d12623b7c41a6cd5b586c927eada3ff0dfdcb7d73af8c7374bd25a4f3a4f3e3" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/month_end.py" \
      "d5e3e6b12193c83c5677c82c970a352623986bf2081bb8d328fa3f5f6c6f8926" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/procurement.py" \
      "000c05e1254856cdfa223bcbc14d296290282947f6cd5fca845073041afef959" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_control.py" \
      "0c32cb5c83b615078858fcad1e37a022f032d1f4f119c5c6c4a660cc06a4ba75" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/reporting_workflow.py" \
      "e208807ea7eb3334e9b1262df25d027ee52de4a4469685b8bb32496391e9cfaf" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_cash_workflow.py" \
      "64a16d91dd1e53c7e2e2587d2a5e44796a9d21fdde75d46a761459f673074028" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_workflow.py" \
      "a908b6499cdaaad7a77a5f8209e2f9b2bcb13c8667b6d28b1e8df807094f3080" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/closeout_workflow_views.xml" \
      "ab560da4ab6dff797487ae2fdd2a5aa4f12ebaac91bae544a8bd17ae5108c3fa" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/execution_control_views.xml" \
      "eff578015c44de0cd3278594ad7fe9e753a7162f4c64fad6f26e9115be9355c5" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/interior_views.xml" \
      "1ea4c303c22b280f34e4f9bb6fb1b877195012fcc8c418ad138588d74ffd01d3" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/material_return_views.xml" \
      "801190a7dff66f4f9d72ca5ff969193d5d5ad14ae1f2318efcba08b7fd11bfa2" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/material_workflow_views.xml" \
      "97f14f40a0c1b9ca9bc451fdb83693e3be33d03dca1baadc362ff676f8a1b2be" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/operations_views.xml" \
      "70941bc07173768719358a0c3d3e0691663e4ba93999ab6b4b58137a6edce314" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/wip_close_views.xml" \
      "4d2a31f1b135c64d4209418f57f0ac94ca911512aec2034b5a90ca7debdfe819" "$JAKH_FORM_TOOLS/addons/jakh_operations/wizard/financial_report.py" \
      "ec69f01d8f29ba0f095444041293cdebbb35a6060d738b25bf279514f1639543" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "07f3c3f93725d0b9519866c99741f81ce53aa521c17598c03a0ef4d9d86e8e64" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/consultant.py" \
      "6e916a27a22f5e33095a431ab507d825aea13ebc32b1f3ded68041560cdbd4fa" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/views.py" \
      "957cecc635ac6b2d3cd36907bc171c0507e18288ca0f307e9a7dcc8c44f85bf7" "$JAKH_FORM_TOOLS/addons/jakh_portal/i18n/ar.po" \
      "747cb3dfc6275d47a1ead1e3c0f4bcf8d09de1a3d574e3f3fa7bc4c8ac27a3c2" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/external_scope.py" \
      "6b9c84c26d505696adbcbb6d125856bb3dd5e67fe1f1fac7951213c152cd0260" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/parties.py" \
      "ca03e3979cb745980fb73ad819a6172420861841342136c52c0e53af405ac0ab" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/portal.py" \
      "4b506bb6372b62ad3b1b84bc952f9c06b6402c16dffac7e2bfc63bb9a3d161e2" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/supplier.py" \
      "e81ccbae0746d7816dc6426ffeebb0ea0de1c1e9d4ff2fe9fb92177983942f0d" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/party_views.xml" \
      "d03873ac2c28ec7259381426f121e20f5f3f3b09ecb7f4f8bf7f95f5ad416738" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_consultant_templates.xml" \
      "44a91f18a45dcdea459ad85840cb973d520d89b9a2db4f95cf319295e2eda595" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_templates.xml" \
      "6522d55de1e74cc3c4cf32990b6d40a4fa5d31b7c162cb5e619bec788b1dd2e7" "$JAKH_FORM_TOOLS/addons/jakh_portal/wizard/external_access.py" \
      "4e386faed91a0f1367fcf28bfdcaae4ae8b466c893ce3e04a34b6b5db93ebc6f" "$JAKH_FORM_TOOLS/addons/jakh_resources/__manifest__.py" \
      "e21d009875d3e141352d6908d3effff6435bdf7112f6c09baab92d6f7c930f54" "$JAKH_FORM_TOOLS/addons/jakh_resources/data/report_catalogue.xml" \
      "3f1d7221379562cfb8267fe0ae42f3b99f3028ce79e2052d58b8321c0456a86d" "$JAKH_FORM_TOOLS/addons/jakh_resources/i18n/ar.po" \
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
      "24f8b2a3b5eb139e852fd87eb89880d4bd105f6193b657d80532766c23fae046" "$JAKH_FORM_TOOLS/deploy/release/update_public_view_as_dashboards.py" \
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
      "3fc34807a5edb5f6c829e6c638b1d58bb9f5828090c468cbc8387e533f220f3d" "$JAKH_FORM_TOOLS/scripts/seed_connected_demo.py" \
      "f0981edd2697f813d314d365e203987f27519fd20589900c44f00d28d093903e" "$JAKH_FORM_TOOLS/scripts/seed_construction_demo.py" \
      "d027095ce9d754ddd0cff4084ff0e4619054a6bb36b10d643160a8a298437a4c" "$JAKH_FORM_TOOLS/scripts/seed_sales_demo_field.py" \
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
