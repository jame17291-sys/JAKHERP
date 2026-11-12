#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed material-lifecycle update commit." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  addons/jakh_branding/__manifest__.py \
  addons/jakh_branding/static/src/interior.scss \
  addons/jakh_branding/static/src/interior_navigation.js \
  addons/jakh_branding/static/src/readability.scss \
  addons/jakh_branding/static/src/sidebar.js \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/data/documentation/handbook.json \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/models/access_setup.py \
  addons/jakh_core/models/approvals.py \
  addons/jakh_core/models/excel_transfer.py \
  addons/jakh_core/models/foundation.py \
  addons/jakh_core/models/workspace.py \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/static/src/journey.js \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_core/views/core_views.xml \
  addons/jakh_estimate/__manifest__.py \
  addons/jakh_estimate/i18n/ar.po \
  addons/jakh_estimate/models/crm_lead.py \
  addons/jakh_estimate/models/estimate.py \
  addons/jakh_estimate/models/tender.py \
  addons/jakh_estimate/views/crm_views.xml \
  addons/jakh_estimate/views/estimate_views.xml \
  addons/jakh_estimate/views/interior_views.xml \
  addons/jakh_estimate/views/tender_views.xml \
  addons/jakh_meeting/__manifest__.py \
  addons/jakh_meeting/models/call_history.py \
  addons/jakh_migration/__manifest__.py \
  addons/jakh_migration/migration.py \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/i18n/ar.po \
  addons/jakh_operations/models/__init__.py \
  addons/jakh_operations/models/boq_location_budget.py \
  addons/jakh_operations/models/change_control.py \
  addons/jakh_operations/models/closeout_workflow.py \
  addons/jakh_operations/models/construction_reporting.py \
  addons/jakh_operations/models/contract_revision.py \
  addons/jakh_operations/models/cost_control.py \
  addons/jakh_operations/models/cost_snapshot.py \
  addons/jakh_operations/models/interior.py \
  addons/jakh_operations/models/material_lifecycle.py \
  addons/jakh_operations/models/material_workflow.py \
  addons/jakh_operations/models/process_navigation.py \
  addons/jakh_operations/models/project_control.py \
  addons/jakh_operations/models/report_distribution.py \
  addons/jakh_operations/models/schedule_import.py \
  addons/jakh_operations/models/stores.py \
  addons/jakh_operations/models/subcontract_cash_workflow.py \
  addons/jakh_operations/models/subcontract_workflow.py \
  addons/jakh_operations/security/ir.access.csv \
  addons/jakh_operations/static/src/construction_overview.js \
  addons/jakh_operations/static/src/construction_overview.scss \
  addons/jakh_operations/static/src/construction_overview.xml \
  addons/jakh_operations/static/src/material_lifecycle.scss \
  addons/jakh_operations/static/src/project_workspace.scss \
  addons/jakh_operations/views/certificate_completion_views.xml \
  addons/jakh_operations/views/construction_reporting_views.xml \
  addons/jakh_operations/views/cost_snapshot_views.xml \
  addons/jakh_operations/views/forecast_reconciliation_views.xml \
  addons/jakh_operations/views/interior_views.xml \
  addons/jakh_operations/views/material_lifecycle_views.xml \
  addons/jakh_operations/views/operations_views.xml \
  addons/jakh_operations/views/project_control_views.xml \
  addons/jakh_operations/views/report_dataset_views.xml \
  addons/jakh_operations/views/reporting_workflow_views.xml \
  addons/jakh_operations/wizard/financial_report.py \
  addons/jakh_portal/__manifest__.py \
  addons/jakh_portal/models/parties.py \
  addons/jakh_portal/models/portal.py \
  addons/jakh_portal/models/registers.py \
  addons/jakh_resources/__manifest__.py \
  addons/jakh_resources/i18n/ar.po \
  addons/jakh_resources/models/assets.py \
  addons/jakh_resources/models/labour_costing.py \
  addons/jakh_resources/models/menus.py \
  addons/jakh_resources/models/meters.py \
  addons/jakh_resources/static/src/employee_avatar.js \
  addons/jakh_resources/static/src/employee_avatar.xml \
  addons/jakh_resources/views/ecosystem_views.xml \
  addons/jakh_resources/views/interior_views.xml \
  addons/jakh_workflow/__manifest__.py \
  addons/jakh_workflow/i18n/ar.po \
  addons/jakh_workflow/journey.py \
  addons/jakh_workflow/onboarding.py \
  addons/jakh_workflow/views/journey_views.xml \
  deploy/offsite/jakh_backup.py \
  deploy/pdf/chromium-seccomp.json \
  deploy/release/cleanup_failed_r24_rehearsal.py \
  deploy/release/cleanup_public_history.py \
  deploy/release/demo_r19_rehearsal.py \
  deploy/release/demo_reset.py \
  deploy/release/inspect_public_r19_records.py \
  deploy/release/material_lifecycle_candidate.py \
  deploy/release/public_r19_launcher.py \
  deploy/release/publish_public_r19.py \
  deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/release.py \
  deploy/release/update_public_erp_review.py \
  deploy/release/update_public_form_navigation.py \
  deploy/release/update_public_interior.py \
  deploy/release/update_public_material_lifecycle.py \
  deploy/release/update_public_table_visibility.py \
  deploy/release/verify_public_r19_candidate.py \
  scripts/complete_demo_showcase.py \
  scripts/verify_interior_forms.py \
  scripts/verify_material_lifecycle_forms.py > "$JAKH_FORM_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/erp-review-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "d4adabfb186a941b9862a23fcb5cabea28b936e784399d698361906e5e5a9391" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "0dfa06a23219fc3db5a47052344879535002b099ea0d1fad82a98bf76a6e747e" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/interior.scss" \
      "233eadbad7e7748e3394dc1a95d9eb8f51e03d89e68a8327f0be24806a0e6b2d" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/interior_navigation.js" \
      "f95e02a88091983d4002d31d46ced19b2ac719c29069490b3db9d2d6a689681c" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/readability.scss" \
      "40457cf8ebaef04b5a3e0f3193b22249dbaabed52ab822e9f4f05709c05641a8" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/sidebar.js" \
      "b7b57435001342586b62c0054efe20d86e9cce9ea575e2f144444b9e2521986a" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "b7198d3d4ac47877210f4ac0b9181949590560d258eb0066f952104b6a42e735" "$JAKH_FORM_TOOLS/addons/jakh_core/data/documentation/handbook.json" \
      "ae0749cd061341e850ea83ed34fb31a9838d81f5a918e39358f6ef4999c64dc3" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "d924d3e431e0930993a8cd1bd44e2fb89a0e586fde5acf2d27db432aea07b8c5" "$JAKH_FORM_TOOLS/addons/jakh_core/models/access_setup.py" \
      "5282e6c931c107657c6239e9fc2f1caa55d7bb351ca6a81290eb2612c913ac2f" "$JAKH_FORM_TOOLS/addons/jakh_core/models/approvals.py" \
      "e14eda3e1b0cf4f03519cb10c8fca670177ba3e75662ad78075b23ae5ebf923b" "$JAKH_FORM_TOOLS/addons/jakh_core/models/excel_transfer.py" \
      "317f1091465e6232fbaaae484cf25945c9ef10f5bbb3c4c9b754f9c2ba9c3dae" "$JAKH_FORM_TOOLS/addons/jakh_core/models/foundation.py" \
      "067ab7234227bb1cbba51dfceb1bac88ad34b6cea52d596757b3347884bc56ec" "$JAKH_FORM_TOOLS/addons/jakh_core/models/workspace.py" \
      "3cfd485ea8ba9bb5f3fc3e1862abe2d0b8be7f0bcd70671c56eb0cf208296be1" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "2c0cacfaf3922fefb58ca2f1bed1701cf9c997336c422e7a930afae137ea2e06" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/journey.js" \
      "028722faa2248b076b93c79c01ad8b220023ecd35f29fbfeeb819de00a7e6a9a" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "952464d9d271f95c1af5f47a1cc7d036a9abea4b0b6c21476ad55a4785c3917f" "$JAKH_FORM_TOOLS/addons/jakh_core/views/core_views.xml" \
      "aa70b4937caa67da3c31c7d369715f1e0542521b73062868bba0934ba12f952b" "$JAKH_FORM_TOOLS/addons/jakh_estimate/__manifest__.py" \
      "9f7c9fc34c1c2f1e568b4b0f1b845d9bf3a9e788422f8214871cdd7218425c33" "$JAKH_FORM_TOOLS/addons/jakh_estimate/i18n/ar.po" \
      "65f5a295fdb2fac458f8793adfcb4b5eb603842dc3d592c09ea06001d7ceec68" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/crm_lead.py" \
      "5e262be782812eabce3d15425e39c50c4c73be2f858b789c86268657f3841023" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/estimate.py" \
      "a1c050167fe41e331a335938e2bea0da516327bd9ce2dfc12b00281abd756679" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/tender.py" \
      "d8a8ecbfb2e4dd23a50b1f6c9e8af8af81cc9884787e422cb24bb64c838e321f" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/crm_views.xml" \
      "1aab0b9146063323955e46eb4c38113bcf1cf3f55d59206efb990b3dcfc32a7f" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/estimate_views.xml" \
      "07d51f0355206549c44f158400d49b5a5db04739631ba08245c0cdd5727293bd" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/interior_views.xml" \
      "2f083fe1f32cf5e76a9ab5224cf3e01abde944bf4d5fb5e5d5f8a5fb115e7975" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/tender_views.xml" \
      "3136415353ddcdd5f3cddd3c4a5480325de7a93d0735009e222002438a310777" "$JAKH_FORM_TOOLS/addons/jakh_meeting/__manifest__.py" \
      "6f31471f59122531000fb43703e68efa10b063499e0ab3d2c3f1c11d2aa4a610" "$JAKH_FORM_TOOLS/addons/jakh_meeting/models/call_history.py" \
      "c0836b7ac3f606b0fd5e5b30e56980019f917fa78303fef400f203b350eed20f" "$JAKH_FORM_TOOLS/addons/jakh_migration/__manifest__.py" \
      "6dfe170ebc4643f4d93867cbb1af19d289fc7f305bef49c73e1e8d78a35f24ff" "$JAKH_FORM_TOOLS/addons/jakh_migration/migration.py" \
      "809383c236e364321d52f61e3f17460830ccc997e55015c8bd9df3d0e957a3f3" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "95bb020b12d8db47fa300ed1acc3228441881d3df07981badd5d045884eb2c00" "$JAKH_FORM_TOOLS/addons/jakh_operations/i18n/ar.po" \
      "d956573913aeae5fe18b801c48b32af670ac2ebb35994699dcebf30871edb6c8" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/__init__.py" \
      "a8d184f03c7fed0771a1f6b0d3e41a4ce7d0238ef5f70a85f4626ec92a04ea2c" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/boq_location_budget.py" \
      "fb93505e7e98c29a4fe31b075d0f4c2aea0f67cdca213bead7b08f1fae7e5bfd" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/change_control.py" \
      "c8a9d986f268f0098680f0141b5cc3f40151e7ff14204b8c37e78335340d485c" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/closeout_workflow.py" \
      "1e174c4c0d498f9abf7d24802c67a0ddfe3fc40c34ac0fa99e062a3bbbbbb6e8" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/construction_reporting.py" \
      "9b10e4d003a6a40a925667b1548b818ee6d39abe528b8b270eb24f6134a171ea" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/contract_revision.py" \
      "160a52377a4b10f301d3600ba90b5c79e3f3d7d77142071e3b9fabe4eb9bc46a" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/cost_control.py" \
      "d0f6b3a331d8ba5e263d2d853aca867c817d2c3039ec079765e61528dce5516b" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/cost_snapshot.py" \
      "d25ed34fd7e6f522ee14e308844493920ddf8a00ae9ed78783464f168bedd059" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/interior.py" \
      "4a7ed4f83bd24b43227504d8086f627a34cb647684487d768b8ef50157cde48f" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_lifecycle.py" \
      "3a1d4a9e8d927a6d687ca7ed32b8cd8450a609c547a392850ada8832c35d4880" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/material_workflow.py" \
      "35a6510979d3422471f27eefb32990fabc8d18f879f4a5614a31b6704dfc9953" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/process_navigation.py" \
      "94835fb9fe12469319af5ea192f1e8e574888a393ba491af7ec314fc0548b973" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/project_control.py" \
      "14931b375fa92d0762e68a57c69da7bd0766d70b4d0d73cfb968423e09938f9b" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/report_distribution.py" \
      "3db7a376ffbfb9095822941a9f6e2bf91a315e3d3fd7b1496df16e184871f12f" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/schedule_import.py" \
      "830413fdf760f7c220aaaf91a93a57ef21f73116b54a3ec2966a8aa83990632e" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/stores.py" \
      "3e45e2e5d7fe2e3b8cebd82727b1eee2e6cf44910a7c3a3f4237739e72057d19" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_cash_workflow.py" \
      "ee649e87bf67dd9d40823f19a83537a218e690e623bddb1f5a51bbbf73142d01" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/subcontract_workflow.py" \
      "06a4f763031934b26ab76023d8ff826afb0be76bc27b52faa931a04279eb0717" "$JAKH_FORM_TOOLS/addons/jakh_operations/security/ir.access.csv" \
      "253b16994c99b93048bf9919da54e4f521867226b6b5015fed21f3a49567a771" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/construction_overview.js" \
      "26070eb09634bcdef180583ae8ee70ea41463b6ff60479cd6243e44b884652ba" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/construction_overview.scss" \
      "99cacb1b39813bd97f2f734655b70466e336e56394fa27a08faf72e35017e631" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/construction_overview.xml" \
      "f097d19de697df57f0309cb46064dc044f33329159fd6e788239298661619042" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/material_lifecycle.scss" \
      "d98d4df61ef14442936a5b0e1b592a53c24ff18045fafc75b75cda79e3574bdb" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.scss" \
      "a422e442012c3b2551ea0852d089726b0588cbea9cdb9fcd8bfe68c54b5eee53" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/certificate_completion_views.xml" \
      "d486b45f5c24114402637472759285a9230a5cce91d64b1b9187572e66d39f9b" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/construction_reporting_views.xml" \
      "86f399b54371fc4a3e1b96364a1f02287819efcad523acd2514c884ec3500409" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/cost_snapshot_views.xml" \
      "7409f9634f32a371c80365aa4bf7e4c9adb4a5e53956d2dbb938d60b0cfdfa4e" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/forecast_reconciliation_views.xml" \
      "995edf0c457a7b383cc86b532c5149e540f5700e47ee22b77331778e4c7ed2ec" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/interior_views.xml" \
      "b5e3971654daae374f1bf078a7176d6de8bdd70ccbe961eddcf00a46aad18fae" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/material_lifecycle_views.xml" \
      "5899262d091e8c68f395c901a27ec30d35f4b814f1e956ff51bada2af97fbe56" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/operations_views.xml" \
      "fa30fe76ebe06b689db26ac56e203ba4389c9ae6fbf73e83ae13d4f513c62017" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/project_control_views.xml" \
      "2ff53186dcbf755d6ab6b9b13663e527bbcb7334df958dbcad0b07af42e2a786" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/report_dataset_views.xml" \
      "d411fe52aacae775d0aa23c98c2fb4edf52ffac0b03a126874fc02cf97f2e0c8" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/reporting_workflow_views.xml" \
      "87075d7085d37d018fa428059e578315f8e321fa50ce2fef1dc449054d57d8dc" "$JAKH_FORM_TOOLS/addons/jakh_operations/wizard/financial_report.py" \
      "9e66c2306091adfe2f0d0209b037989dcbd7325066d7e913ad374f4e1fbdb3ec" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "c639309034b13cdebd232b1f583be51a629b3c5f9d40b96c4c954c700a766e19" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/parties.py" \
      "7ff86e72f52e1551b6b3564622aac6e8e64cac07a77e0373c76bbcf37b790c81" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/portal.py" \
      "f2eb3d3ef787dd933cfefb2d6f4926d2fd98cc3d52d8f9c358ec7b8ce9bea573" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/registers.py" \
      "7cf0063b1551024a0f9dd94e84779587940518292b763e2a3ca1b79f6bfad26f" "$JAKH_FORM_TOOLS/addons/jakh_resources/__manifest__.py" \
      "82b763dba5d7de7ed6ea8f404cbc9182a5d492de5ec62a4450f1050079511a43" "$JAKH_FORM_TOOLS/addons/jakh_resources/i18n/ar.po" \
      "73e2c9ee45226c9f9f6bfa4ac095e6e68e966552d841f8f423c958b75c1e4371" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/assets.py" \
      "e9c12257f15746debd9459759f977b77f8d35faf385de7128137ca41f7551a57" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/labour_costing.py" \
      "f5a4957e1205a559d973e2868201c8b4861af435de1ad13638413e4e7e4302f3" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/menus.py" \
      "6756bf4822874e60550f84250e5a40442ad5f4d9d175559fba913656aead93fa" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/meters.py" \
      "86db490303563589403e237f9460fb8f4d25ae1f935dee9759b0d005d48d5134" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/employee_avatar.js" \
      "894f8812a09c63def8a68fa8fbb05761e8c24cb5b863944ede2fe2ac316c216d" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/employee_avatar.xml" \
      "5bcdae8c651c6b77fc4e0c5e07571b9971b93248c7024921b71650c39206182b" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/ecosystem_views.xml" \
      "82eac8e57b27a28ca08d907a12d841beba86a03fc194143fbcb90f479cdf28dd" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/interior_views.xml" \
      "938caaf33365e5b5dc112ce227ac86c259f662ff1169a353e4374b169f0b5fd3" "$JAKH_FORM_TOOLS/addons/jakh_workflow/__manifest__.py" \
      "b519dd660ce40e8a07d209ae493bb9079489981cec19804b4bca0c73fdb5c35e" "$JAKH_FORM_TOOLS/addons/jakh_workflow/i18n/ar.po" \
      "b34d793900739b89e5579c1b0f665283a84dc44159046b362a2df935002782ad" "$JAKH_FORM_TOOLS/addons/jakh_workflow/journey.py" \
      "a1a227bdc5dbbec0a43872bfeed92266b8167ee7c3d40f02f109cfaa0a5ca08f" "$JAKH_FORM_TOOLS/addons/jakh_workflow/onboarding.py" \
      "1f25e42b0c83f54bafc1d8a3f0bc3aafc5c55d622eb42c96bee32341bffe4f5a" "$JAKH_FORM_TOOLS/addons/jakh_workflow/views/journey_views.xml" \
      "665a9ff9c8c7d5a5f0b0813c7cd1c9ec0f4a3c143a5d066a85137dd4b8b6fbf6" "$JAKH_FORM_TOOLS/deploy/offsite/jakh_backup.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_FORM_TOOLS/deploy/pdf/chromium-seccomp.json" \
      "ffa8c1a4951b37ea3b8a9234c1532137d1a8be91c01fcc0c3571e09061f11d8b" "$JAKH_FORM_TOOLS/deploy/release/cleanup_failed_r24_rehearsal.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_FORM_TOOLS/deploy/release/cleanup_public_history.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_FORM_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "0cc793758b3895f2f91bcedd670a28845892da9a9290dd4e70bab38840a749bc" "$JAKH_FORM_TOOLS/deploy/release/demo_reset.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_FORM_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "b1be8b1efcb71d9351eb805c02b60ba239b707f5bc2c303201016c922f259e8e" "$JAKH_FORM_TOOLS/deploy/release/material_lifecycle_candidate.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_FORM_TOOLS/deploy/release/public_r19_launcher.py" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_FORM_TOOLS/deploy/release/publish_public_r19.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "7186d98e388bf4462055faac1ee2c3de9158965923af3acac94ca461d2e6e64e" "$JAKH_FORM_TOOLS/deploy/release/update_public_erp_review.py" \
      "c450e037592a85291899ed23fca812c153f730a63c198b69e6ee08a291c1795f" "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
      "09d3ef366340a134f1cde41476db5780084219b00a7ec59f4710316f52dfe267" "$JAKH_FORM_TOOLS/deploy/release/update_public_interior.py" \
      "fdf678829a87a922334667ec7ecfd3dedc3fed39ab81c7175681f1106752e01e" "$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py" \
      "9cb6a876d00a3ec91550dcf2f8da815f1729a77ed066e30cc2141a180094f0b3" "$JAKH_FORM_TOOLS/deploy/release/update_public_table_visibility.py" \
      "12257130c76bbe64555bb0ae483c6863a2c44c1c063c9d20ae54612e1b7dc451" "$JAKH_FORM_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "17c2ae4e759a6924588c900c1fa1b852a2fc2450af31c52110cf1d77e2727626" "$JAKH_FORM_TOOLS/scripts/complete_demo_showcase.py" \
      "4338d038bcf358360feda5bca9ffac5c79755101b3803fa661798a18825a5c7b" "$JAKH_FORM_TOOLS/scripts/verify_interior_forms.py" \
      "ef7a0c46dcb56b16b48144edf7056072b4e38291b468de7ebfb6f553eb5e9c00" "$JAKH_FORM_TOOLS/scripts/verify_material_lifecycle_forms.py" \
      | sha256sum --check -
    echo "Material lifecycle update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-material-lifecycle-$(date -u +%Y%m%dT%H%M%S)"
    echo "Material lifecycle update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py" \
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
