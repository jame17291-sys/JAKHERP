#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed R40 brand and demo grants update commit." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  addons/jakh_ai/__manifest__.py \
  addons/jakh_ai/access.py \
  addons/jakh_ai/i18n/ar.po \
  addons/jakh_ai/lib/checks.py \
  addons/jakh_ai/lib/provider.py \
  addons/jakh_ai/models/collect.py \
  addons/jakh_ai/models/review.py \
  addons/jakh_ai/static/description/icon.png \
  addons/jakh_ai/static/src/ai_panel.js \
  addons/jakh_ai/static/src/ai_panel.scss \
  addons/jakh_ai/static/src/ai_panel.xml \
  addons/jakh_assurance/static/description/icon.png \
  addons/jakh_branding/__manifest__.py \
  addons/jakh_branding/app_icons.py \
  addons/jakh_branding/data/branding_defaults.xml \
  addons/jakh_branding/i18n/ar.po \
  addons/jakh_branding/models/__init__.py \
  addons/jakh_branding/models/module_icons.py \
  addons/jakh_branding/models/vendor_name.py \
  addons/jakh_branding/models/view_as.py \
  addons/jakh_branding/static/description/icon.png \
  addons/jakh_branding/static/img/app_icons/account_balance.png \
  addons/jakh_branding/static/img/app_icons/article.png \
  addons/jakh_branding/static/img/app_icons/assignment.png \
  addons/jakh_branding/static/img/app_icons/autorenew.png \
  addons/jakh_branding/static/img/app_icons/badge.png \
  addons/jakh_branding/static/img/app_icons/balance.png \
  addons/jakh_branding/static/img/app_icons/bar_chart.png \
  addons/jakh_branding/static/img/app_icons/barcode.png \
  addons/jakh_branding/static/img/app_icons/book.png \
  addons/jakh_branding/static/img/app_icons/build.png \
  addons/jakh_branding/static/img/app_icons/calendar_today.png \
  addons/jakh_branding/static/img/app_icons/campaign.png \
  addons/jakh_branding/static/img/app_icons/card_giftcard.png \
  addons/jakh_branding/static/img/app_icons/checklist.png \
  addons/jakh_branding/static/img/app_icons/cloud.png \
  addons/jakh_branding/static/img/app_icons/code.png \
  addons/jakh_branding/static/img/app_icons/contact_page.png \
  addons/jakh_branding/static/img/app_icons/design_services.png \
  addons/jakh_branding/static/img/app_icons/dns.png \
  addons/jakh_branding/static/img/app_icons/event_available.png \
  addons/jakh_branding/static/img/app_icons/event_busy.png \
  addons/jakh_branding/static/img/app_icons/extension.png \
  addons/jakh_branding/static/img/app_icons/flag.png \
  addons/jakh_branding/static/img/app_icons/forum.png \
  addons/jakh_branding/static/img/app_icons/group.png \
  addons/jakh_branding/static/img/app_icons/handshake.png \
  addons/jakh_branding/static/img/app_icons/label.png \
  addons/jakh_branding/static/img/app_icons/local_shipping.png \
  addons/jakh_branding/static/img/app_icons/lock.png \
  addons/jakh_branding/static/img/app_icons/mail.png \
  addons/jakh_branding/static/img/app_icons/manufacturing.png \
  addons/jakh_branding/static/img/app_icons/package_2.png \
  addons/jakh_branding/static/img/app_icons/palette.png \
  addons/jakh_branding/static/img/app_icons/payments.png \
  addons/jakh_branding/static/img/app_icons/pie_chart.png \
  addons/jakh_branding/static/img/app_icons/public.png \
  addons/jakh_branding/static/img/app_icons/receipt_long.png \
  addons/jakh_branding/static/img/app_icons/recycling.png \
  addons/jakh_branding/static/img/app_icons/restaurant.png \
  addons/jakh_branding/static/img/app_icons/rocket_launch.png \
  addons/jakh_branding/static/img/app_icons/schedule.png \
  addons/jakh_branding/static/img/app_icons/school.png \
  addons/jakh_branding/static/img/app_icons/security.png \
  addons/jakh_branding/static/img/app_icons/sell.png \
  addons/jakh_branding/static/img/app_icons/settings.png \
  addons/jakh_branding/static/img/app_icons/share.png \
  addons/jakh_branding/static/img/app_icons/shopping_bag.png \
  addons/jakh_branding/static/img/app_icons/smartphone.png \
  addons/jakh_branding/static/img/app_icons/star.png \
  addons/jakh_branding/static/img/app_icons/storefront.png \
  addons/jakh_branding/static/img/app_icons/task.png \
  addons/jakh_branding/static/img/app_icons/timer.png \
  addons/jakh_branding/static/img/app_icons/verified.png \
  addons/jakh_branding/static/src/app_icons.js \
  addons/jakh_branding/static/src/module_icons.js \
  addons/jakh_branding/static/src/readability.scss \
  addons/jakh_branding/static/src/sidebar.scss \
  addons/jakh_branding/static/src/vendor_name.js \
  addons/jakh_branding/static/src/view_as.scss \
  addons/jakh_branding/views/apps_cleanup_views.xml \
  addons/jakh_branding/views/module_icon_views.xml \
  addons/jakh_branding/views/vendor_name_templates.xml \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/data/documentation/handbook.json \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/models/__init__.py \
  addons/jakh_core/models/dashboard.py \
  addons/jakh_core/models/report_catalogue.py \
  addons/jakh_core/models/ui_views.py \
  addons/jakh_core/static/description/icon.png \
  addons/jakh_core/static/src/home.js \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_core/views/report_catalogue_views.xml \
  addons/jakh_designer/__manifest__.py \
  addons/jakh_designer/models/designer.py \
  addons/jakh_designer/static/description/icon.png \
  addons/jakh_estimate/static/description/icon.png \
  addons/jakh_mcp/static/description/icon.png \
  addons/jakh_meeting/__manifest__.py \
  addons/jakh_meeting/i18n/ar.po \
  addons/jakh_meeting/models/res_config_settings.py \
  addons/jakh_meeting/static/description/icon.png \
  addons/jakh_meeting/static/src/settings.scss \
  addons/jakh_meeting/views/settings_views.xml \
  addons/jakh_migration/static/description/icon.png \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/models/construction_reporting.py \
  addons/jakh_operations/models/role_centre.py \
  addons/jakh_operations/pdf_browser.py \
  addons/jakh_operations/pdf_service.py \
  addons/jakh_operations/static/description/icon.png \
  addons/jakh_operations/static/src/project_workspace.scss \
  addons/jakh_portal/__manifest__.py \
  addons/jakh_portal/controllers/consultant.py \
  addons/jakh_portal/controllers/portal.py \
  addons/jakh_portal/controllers/supplier.py \
  addons/jakh_portal/i18n/ar.po \
  addons/jakh_portal/models/parties.py \
  addons/jakh_portal/models/portal.py \
  addons/jakh_portal/static/description/icon.png \
  addons/jakh_portal/static/src/portal.scss \
  addons/jakh_portal/static/src/supplier_response.js \
  addons/jakh_portal/views/portal_templates.xml \
  addons/jakh_portal/views/supplier_templates.xml \
  addons/jakh_resources/__manifest__.py \
  addons/jakh_resources/data/access_presets.xml \
  addons/jakh_resources/i18n/ar.po \
  addons/jakh_resources/static/description/icon.png \
  addons/jakh_resources/static/src/kiosk_identity.xml \
  addons/jakh_resources/views/vendor_name_views.xml \
  addons/jakh_workflow/static/description/icon.png \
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
  deploy/release/inspect_public_r19_records.py \
  deploy/release/material_lifecycle_candidate.py \
  deploy/release/public_r19_launcher.py \
  deploy/release/publish_public_r19.py \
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
  deploy/release/update_public_form_navigation.py \
  deploy/release/update_public_interior.py \
  deploy/release/update_public_material_lifecycle.py \
  deploy/release/update_public_module_icons.py \
  deploy/release/update_public_portals_review.py \
  deploy/release/update_public_recording_settings.py \
  deploy/release/update_public_search_icons.py \
  deploy/release/update_public_speed_names.py \
  deploy/release/update_public_table_visibility.py \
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
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/erp-review-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "973b67248cf7d604935dc3459cb329140dd32df9b374df1d9b31b69132ebbec2" "$JAKH_FORM_TOOLS/addons/jakh_ai/__manifest__.py" \
      "f33569e7c7436bce4fa90db4832c36c5d167dc59042103d62b8e553a3bd636ee" "$JAKH_FORM_TOOLS/addons/jakh_ai/access.py" \
      "d5c105dbc73b573613a4a0c5e427bd2734fabed6433873a5b9fc28aedc6e5845" "$JAKH_FORM_TOOLS/addons/jakh_ai/i18n/ar.po" \
      "a3edc2a3e9f846d15a41392a55b857d9111dd08aab6851efdb3ccd330e8a80b2" "$JAKH_FORM_TOOLS/addons/jakh_ai/lib/checks.py" \
      "3df4633b60c824d28755bf68e32da6e188146931d35d76138c1a4e06aaf4527b" "$JAKH_FORM_TOOLS/addons/jakh_ai/lib/provider.py" \
      "65ce467b04dcb46a3fbfc268e8e731d07b0954637a01abd2df7fbcc421eedbc5" "$JAKH_FORM_TOOLS/addons/jakh_ai/models/collect.py" \
      "3efec5aeff9f499cb87889ce6ac3a03c4c09ba4136420f83797098fbb331ccb5" "$JAKH_FORM_TOOLS/addons/jakh_ai/models/review.py" \
      "fd105b1c61ef13ea3fd84eec10c5900a551cc9334561574ca09691c2dda1c2ab" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/description/icon.png" \
      "7ccb53311fe4e6bfba02d2bd4e6e793ce058594a26d9ebb4b9e47894d6939ba3" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/src/ai_panel.js" \
      "8d6d263675d0d8da10b617af3cf15e13307ed2bc7a70112f18abf5508dfc054a" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/src/ai_panel.scss" \
      "caab948ca26215330c4ee6e39f0ad4783fb947fce88dc83caea6a65c4c310663" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/src/ai_panel.xml" \
      "5e0536fbc52dbf0669539fbdb8426eefde1fe8f87c8209ae53560f55515de09b" "$JAKH_FORM_TOOLS/addons/jakh_assurance/static/description/icon.png" \
      "4368265bd71b9ea9c5b14364270fe6baf94fdd8ba4beb6b90fec21d87fc778a0" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "62c0a4ad49edf1f40c5417055e150006942364680cadec3dc761033acb84af8b" "$JAKH_FORM_TOOLS/addons/jakh_branding/app_icons.py" \
      "f19d9df5c60b85317f9f600af00adf733178fdc5b98586c3efd2d563f8fcf6d9" "$JAKH_FORM_TOOLS/addons/jakh_branding/data/branding_defaults.xml" \
      "3716476176f6004a6dcc2080565e9317ed86978d4c0571fea096b96a6248a7c8" "$JAKH_FORM_TOOLS/addons/jakh_branding/i18n/ar.po" \
      "10548bcc271e4963a4f674b80288e0f722fd1e5f50b4681a1882b11fc6f2de9f" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/__init__.py" \
      "f8143568defdc925ccd1511853076b4cba0cc7b47154b308ae975b325f98a8fd" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/module_icons.py" \
      "7db41a34d25787123eecb62e2126aa2730b1fa85066b97f9d82be6506b39fe5c" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/vendor_name.py" \
      "1d763eab583df00c9d6d47d8e9c83b25155d24492fcc3c4b3e6eb234718fa7f7" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/view_as.py" \
      "506466549a5e1407fbb07164611069c543f8790a7b79102501202fa97ee43c4a" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/description/icon.png" \
      "bcc022509a8fd088ccbe3b79a539db08ee9b86c87958d499106efbf0ce855f4d" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/account_balance.png" \
      "cb209f67d8e4fe48c3b32418b89698a614842236b378e7813ca8100732371fa5" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/article.png" \
      "9698a8ec4af74195cf41907bc361c2b290a4acc9f767910caceca78eb144ddf2" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/assignment.png" \
      "706479eafd5d03227e1975ad6e3783b26f0963b12b885cf7992bc3134141a594" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/autorenew.png" \
      "0f16a0f249563ed682add53fb3b9a398af77b1483fe0eb6e885e2f6f1d2a721a" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/badge.png" \
      "746f41799308bfa5b1243a4c5bae30a997aa4e80b34f38725e70cb35e9735b00" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/balance.png" \
      "3b3633c6847c3b8d7dc351a77d9becfcfe4e3506dada84afbc684f51868c3e4e" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/bar_chart.png" \
      "60f08205242075728851aabcaea67539ee7bff453377efbba7ba3c656872a761" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/barcode.png" \
      "3993cfdd5b2738f16e7106b25201a57b304221f472d7ea286632c41873eee376" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/book.png" \
      "641e11e654c481740749788e9df831297d1e40bccf6cfc6aee7e807704bc24c0" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/build.png" \
      "35b15bfa4350fe2329d461f7927f23893330f4e8bc791ab592faf2d32c7d4915" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/calendar_today.png" \
      "cac50e05bc5f288c025d591eb7d542d5720b9fca82b6070ef5e0283713d365ff" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/campaign.png" \
      "dc5ec85d6ef8fdd255ba62690ada9ca4db5332459a97602349a25fd4b2233c43" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/card_giftcard.png" \
      "5e0536fbc52dbf0669539fbdb8426eefde1fe8f87c8209ae53560f55515de09b" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/checklist.png" \
      "aac595f856c0f1abd599139ebe533ecb044dd084cfb72dcf1c5476bfaf81c8db" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/cloud.png" \
      "09901aa643e9454a13aaf3be09f279ff7576627adbf78c7f8373aee85d16c2e9" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/code.png" \
      "5d12679fa91ff0302071a0ae563fa7809d1f1563aefe3f2494832aa52123bdd3" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/contact_page.png" \
      "9d0cc4ded3614bb77742ee88664157284e3db8ef043378c9bc8bc51e312387ba" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/design_services.png" \
      "97fcc667f13501984441a29fc5cec1df261516530f955c914edb49926aeab4da" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/dns.png" \
      "8d8d898807ac6799ce068fb0a21c271a6081e18bc11f5390966142f0da9721e8" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/event_available.png" \
      "c1031bd4e7b2a89a3f81dcfb57974f316c3acfb3aab79720e347615678d8a0fa" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/event_busy.png" \
      "274b9b30639053dc3b65af30be8f3528742ed876a99f28ca36183329626720db" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/extension.png" \
      "cbd61777a9f2634817656ef538f0f561dc63ef9b26014e7520ce09da25b733eb" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/flag.png" \
      "4d44c0d7ea2f3474a8b75d9b889679ce98a6b9a86e1d28c1cf3e4f93223a6b16" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/forum.png" \
      "a84f73229c56e8d899911a95b3f022fc3980caf10373a16b76452334588b4e2d" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/group.png" \
      "5133b150b1236740dd4aab20ecfd0b53087368f07849ddb645922f3e0f52abcb" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/handshake.png" \
      "5cc029fe1a9854b07a68ff648f19c2948ae23098ccc58dd07ecfa77e517409dc" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/label.png" \
      "6f71e612e2b0adf7584bef0c151e56335af8a1599a939bd1e1402310008ed3b1" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/local_shipping.png" \
      "3a8ade74221de92bee401a02256f967e7fcea81aae0e8a4dd15b8f5174d73a91" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/lock.png" \
      "ce06d4764e63fe5b911def34aafa406467539112ac82ede0a0b8f680a2f538d2" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/mail.png" \
      "c54a2724c82d9f26d1800769cb1857d9ef02d005cc26b585d4398ca88c0ba281" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/manufacturing.png" \
      "0a82abb1ffa742099d393191cfb2c5b9bf30626971388b926ac20e22e9ae7e78" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/package_2.png" \
      "506466549a5e1407fbb07164611069c543f8790a7b79102501202fa97ee43c4a" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/palette.png" \
      "34ba4ff34b37c92c0c8085a58aa6b3e613dbdb7c62672ff5d25db6c54c2911ae" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/payments.png" \
      "53ce6225d85a20764bd624ebe63acbfb2b0a94c3a32ef5bbc1bb121b1fa0a587" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/pie_chart.png" \
      "ba2d3fadab8112bc3828c18d6e5733ba48d71f529df1107e4c87a1025dab3767" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/public.png" \
      "051b4c5d9c2d704dbd730c22d16f1fea23779d943fbd9581f4d55b7bdb7180c6" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/receipt_long.png" \
      "224c5e56ff3215d3dd2bda290dea33dd6ecfda804d32b893fa978e64ac4906cc" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/recycling.png" \
      "75e7b5d02706ea94b1e959cec5463f3593b0ce5ed10ff69fadc8d4ecddfc593f" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/restaurant.png" \
      "8b13732ae84eb1235bd1c9884af7fceccbfc5b223aeb4e4da31f6f53ed84f96f" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/rocket_launch.png" \
      "1215a31b50ab878a73a211af64e828546b891e8708b4561eef7029792aec8011" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/schedule.png" \
      "cfd71556a6f05092d5eaa8f770fec2692c7628ff430539d3b4d950afe4d1aeda" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/school.png" \
      "61beac6a987afbfd2b7d887f5762aafa2ed55e39435a5b3bbb5ca8369b1761e8" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/security.png" \
      "87606db704e5435442a8fe26c1799f05efe49dada519631d0761e9cfd258a4bd" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/sell.png" \
      "891a286776e6031cc6333c45299e6f81f6b2fab3bcf7ea90f8127dae546be27e" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/settings.png" \
      "bd722598e516d780e679470b02b10e176a2f634942c9af23f044725ffe0877b9" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/share.png" \
      "8867c4c9043838bc0774730c44a91a09736d3bd3233bd1b464559cf729e4d377" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/shopping_bag.png" \
      "0e6af1c1d6132a0aee2edf1368c7ecb05b38c2f8ca0f7daa642d528cd5fda79c" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/smartphone.png" \
      "03182b8ed64f135027486b8e98d9c3a8e30ab7128a1ecfa9c9a0ac1997884964" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/star.png" \
      "27f845b175e774112bbaa3f31fe6578f6f16db2a069c9107882364df9cbfbc05" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/storefront.png" \
      "230c196d2b8ee29e31d6273f9d47384757e148fbdac90f3e963f46bc9b0f5f6c" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/task.png" \
      "f609d1d46313d8dc667f81bcc5b9066cc91d0f30e6a06ccb6696f2032b5713ab" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/timer.png" \
      "909b383c81041a7040d76e8ea6fee9f4ca3590ff2fc3ea469da0cb14e1908d6e" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/img/app_icons/verified.png" \
      "124341ebf0449d360e32fff313ca064baba4e3252d0ec309f3c37016335db882" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/app_icons.js" \
      "8b57f310c97bc79717dd9afa1f1d84b71c0490b729445f88d0316d61c6e7ec10" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/module_icons.js" \
      "2eb62d653ffafa672ba00583122332e7f1b135c287c27aaa4e0bc0e7244018f8" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/readability.scss" \
      "976408845783d1d7e671af7ed04cc6342683c0ff53b1f5d4ac29eed6e6ee3835" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/sidebar.scss" \
      "6285c5838f3847f6cdaba82e217e798d85d072ad704c0a8c33d6dabb8f51e53f" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/vendor_name.js" \
      "1256a9e7fb7db55cc2b661b668e2223460f466ddf75209f2e6accc229cc938e9" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/view_as.scss" \
      "4ce0ba4e8823e1093dd6d7cc5e0f07998ec913842f4c2770870d2bb2cc1cbfc3" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/apps_cleanup_views.xml" \
      "4bbac1a7875f7598c153328cbb4f536920aca94a8daf5132a1e0ba15bfe8db5e" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/module_icon_views.xml" \
      "79c3722e8a815559324aba37fbc6f1c274118143e8a3d07685aa9e9108989181" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/vendor_name_templates.xml" \
      "eac2d1a04509a6535c622f9b854c35df5676448039037a2d4da5beaf0e8f7b19" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "fa8b5fca9e02cf852351330b3d8a6d36af59c74806bbc04d981600487b17e32b" "$JAKH_FORM_TOOLS/addons/jakh_core/data/documentation/handbook.json" \
      "d87370224c3ac27d9befa9ab483458090faa2b99bf4e7d9f6c87b9e257ad1497" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "569af8abb5b72ad3b8e31d06f4dc8ba9dd1dc04e55ba9b51fca2e3a68629f046" "$JAKH_FORM_TOOLS/addons/jakh_core/models/__init__.py" \
      "6ed176c4ba3dfffaac1e9abc7497d23a6fbd0db3d938eacd52acc0d935cf3618" "$JAKH_FORM_TOOLS/addons/jakh_core/models/dashboard.py" \
      "2820026d386040d4f24bfc8f6bee365e3e952bd385dbe6884906ae6b6345f610" "$JAKH_FORM_TOOLS/addons/jakh_core/models/report_catalogue.py" \
      "25fba29c48f2b9beb89cf6b5a1c9907041ace6f31544c84b2d84e91832ae5e1b" "$JAKH_FORM_TOOLS/addons/jakh_core/models/ui_views.py" \
      "9b2050c85938ec51afc65c55c6f78c94ecbefe7bf0324da7c6af0a431ce7c599" "$JAKH_FORM_TOOLS/addons/jakh_core/static/description/icon.png" \
      "7109537210f8850300a9e3cb7a8ef1fb468dc0905febcb507a8f528f6de964ce" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.js" \
      "2da2a5e63c2cf7bbbed699d3e80925faf73c34c1416eee26c48afd5161205d09" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "a380409142e665427df20849f3da9ec3e95358d11106feec43560114bd4f614c" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "6ab198635b63ecd019c2854f02521173afd86ecfae29768c4086faefc1c81ae5" "$JAKH_FORM_TOOLS/addons/jakh_core/views/report_catalogue_views.xml" \
      "55540385ae3197a3dac51d2026658a7b0030ed19f8d0757a953ae66d2e1f705d" "$JAKH_FORM_TOOLS/addons/jakh_designer/__manifest__.py" \
      "511801cd6c50c45e5e795aa4990f8e2c6d0d323b9c72a63f35321280f1e74c5c" "$JAKH_FORM_TOOLS/addons/jakh_designer/models/designer.py" \
      "9d0cc4ded3614bb77742ee88664157284e3db8ef043378c9bc8bc51e312387ba" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/description/icon.png" \
      "eded0f5368127a10c94cd7783e856637fec98ba32c15c6f5ede846026f2cef85" "$JAKH_FORM_TOOLS/addons/jakh_estimate/static/description/icon.png" \
      "173a6eb33272e668a17b49262d64e1403bba2f2fbb4bff05eca9e92aa3aff285" "$JAKH_FORM_TOOLS/addons/jakh_mcp/static/description/icon.png" \
      "9ca0640b62d37b622fea8741d1aa56f753e77422157156763bdc4352db42517e" "$JAKH_FORM_TOOLS/addons/jakh_meeting/__manifest__.py" \
      "c3ba21ff957f27c3e6beeb0713219dad38cfd9733331167df15902d54ef49440" "$JAKH_FORM_TOOLS/addons/jakh_meeting/i18n/ar.po" \
      "042799c39f90b6991a9b6789ef5e13912499f7a57fff576fe371921b37a7c681" "$JAKH_FORM_TOOLS/addons/jakh_meeting/models/res_config_settings.py" \
      "2987dcb46bef7ab32aec9037ae08583018a20f0199bbc6828a0c845a02e12d01" "$JAKH_FORM_TOOLS/addons/jakh_meeting/static/description/icon.png" \
      "7961ba1e7b9a3bf3a677f0036c1a2ed7340af84e87884be32ffe0ac2d2b11a65" "$JAKH_FORM_TOOLS/addons/jakh_meeting/static/src/settings.scss" \
      "e023730f02315e0b209152508c52ea83209d808e3d19b7b0a2ef1334d4e5681a" "$JAKH_FORM_TOOLS/addons/jakh_meeting/views/settings_views.xml" \
      "936622588f79a40b36f14dc29e3a7237553d4a291515feb0936a53afcfd80eca" "$JAKH_FORM_TOOLS/addons/jakh_migration/static/description/icon.png" \
      "4ae49fbdd278604f260f2ca6dac67b5fec939f281dea7f5504181499ee79b542" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "abbba4c0d9427f292e7f2aeb28b39d536a12bf8e6a85059e141880c83aa04a8b" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/construction_reporting.py" \
      "3cf5ee98f29257ecaeaa4b8f2ef490a8d4597b7b604c1a0111f2bac1c33a4966" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/role_centre.py" \
      "fa4cbe28955db782dfb3466aff5627ac58fe859970f2f4a18a7098428c39bb0f" "$JAKH_FORM_TOOLS/addons/jakh_operations/pdf_browser.py" \
      "662396824fd1cb6c0cf4c8281aa1755b83bb09720bfe0a381a5473b099118167" "$JAKH_FORM_TOOLS/addons/jakh_operations/pdf_service.py" \
      "94cd5bb8c2d3ae9726a46f6d28c60e220e2f1508705a6d609ccc4c2e4fe6b894" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/description/icon.png" \
      "3697c5d788a6df11e05d3b3abeda67f8c24eea21920711eedd36b2e2dfb9c64a" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.scss" \
      "405fa057a7c13a4665efc556b7f11b9b99660cc3cd80e7eda53116c7ebcb3cae" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "06a6c9ac90bdfd73b9e6e023357d58672ce64412a5ce685b6ba54108c4b2cf49" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/consultant.py" \
      "8a8612269f53b94ef951fe67620f5ac94e2f08315cb02a705c351b98de5d5709" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/portal.py" \
      "674e832a46f4a4747fba0c823d249e47cb97df81c094d866a8c13d014b2d2c72" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/supplier.py" \
      "dea16dbd57b3b68c1231eeb0f82f7830e47599f19f94d63696c2dc2d9af65991" "$JAKH_FORM_TOOLS/addons/jakh_portal/i18n/ar.po" \
      "656c83078d8bd6100cda026e91da4a8b34a785b0f78d17e89971e46ca6ac19b8" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/parties.py" \
      "4586656f1c51f44969e4987ecda7b1c2a7a4cb7e8751289e077e7ae8fff3a13d" "$JAKH_FORM_TOOLS/addons/jakh_portal/models/portal.py" \
      "4d44c0d7ea2f3474a8b75d9b889679ce98a6b9a86e1d28c1cf3e4f93223a6b16" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/description/icon.png" \
      "922f4c36cbe6fb9d44514b0817788c6679190aec68b0bd90f45d0c2795e25eb1" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/src/portal.scss" \
      "d1a6fb64852c6c61b105dd9f94b85a8d28bc57aff68c0e064981b07e7fd1113a" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/src/supplier_response.js" \
      "7b046784b9d3c0a91e3a95ca66a80fe1cdd3d87cf643a9477d8f9408895b685b" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_templates.xml" \
      "cb2cefe4fe13dbf80e14f738d3d72f9cec0e68b26dba96a7b0ce2668f5e5e1ab" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/supplier_templates.xml" \
      "e8b03f7da4b2cbfdc85bfca94953ae27509dfa31cfa994f364ca318e210ee375" "$JAKH_FORM_TOOLS/addons/jakh_resources/__manifest__.py" \
      "4e8b3660791cbc551b9b5323529c86efa0018c2272a9c31b58f7ae96321ba2be" "$JAKH_FORM_TOOLS/addons/jakh_resources/data/access_presets.xml" \
      "e1cc08a2b6f3ef8281f24f46a6ae2acd3d1a351f17a53241584a7c7e710acb06" "$JAKH_FORM_TOOLS/addons/jakh_resources/i18n/ar.po" \
      "0f16a0f249563ed682add53fb3b9a398af77b1483fe0eb6e885e2f6f1d2a721a" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/description/icon.png" \
      "2be22f9d2dec18bc8a1d448a16ce7024b68a0997a7086cc1790625597d7a1335" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/src/kiosk_identity.xml" \
      "ddee62aa397dbb1feb68a472604bbf42bd85be9f2ff88267779ac6bd2657a783" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/vendor_name_views.xml" \
      "8b13732ae84eb1235bd1c9884af7fceccbfc5b223aeb4e4da31f6f53ed84f96f" "$JAKH_FORM_TOOLS/addons/jakh_workflow/static/description/icon.png" \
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
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_FORM_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "b1be8b1efcb71d9351eb805c02b60ba239b707f5bc2c303201016c922f259e8e" "$JAKH_FORM_TOOLS/deploy/release/material_lifecycle_candidate.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_FORM_TOOLS/deploy/release/public_r19_launcher.py" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_FORM_TOOLS/deploy/release/publish_public_r19.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "73bfe053a83f60afa2b28b8104cc3eb487114a7281110d3424b58bbc9d95519e" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "791a81ae2e5c4bf35cd15dffd078d2f38dc52910787fbcbb060731354b6f4e15" "$JAKH_FORM_TOOLS/deploy/release/update_public_ai_checks.py" \
      "727d0ef06e223c06d461f3f60ee725f0a757ef446d17a8b55767b7c061986f2d" "$JAKH_FORM_TOOLS/deploy/release/update_public_app_icons.py" \
      "f6def761e3ffe6ec8816e487cc223a8e1088e930fc2d58b674146b03285d510c" "$JAKH_FORM_TOOLS/deploy/release/update_public_apps_cleanup.py" \
      "38000978f88fc2ee1f6b973398e84039f664e034c38c4f6c65cc55f40e9d9e50" "$JAKH_FORM_TOOLS/deploy/release/update_public_brand_grants.py" \
      "6a31e45a6df8aeb76d366fdf0034983e8bb2615df6279e0fcb14e7658fe64750" "$JAKH_FORM_TOOLS/deploy/release/update_public_browser_review.py" \
      "5d99b187ce09b2ee7469cccb139edc7a41b9fe91b25940d8244ceb72024e0d7d" "$JAKH_FORM_TOOLS/deploy/release/update_public_combined_product.py" \
      "0eabac9368bd926be8e1ae8404e2d536069d44c0c9e448e7f10b0dcb700247dd" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_coverage.py" \
      "0187caa1d034ed5f8e4f212e9143f37d6e4e41986aa8c04c02d84e10535f7fb4" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_readiness.py" \
      "7186d98e388bf4462055faac1ee2c3de9158965923af3acac94ca461d2e6e64e" "$JAKH_FORM_TOOLS/deploy/release/update_public_erp_review.py" \
      "94e4ccec8f18f17f39b79954d206621656d5cc3c8c92f4c581c7668aa028f2de" "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
      "09d3ef366340a134f1cde41476db5780084219b00a7ec59f4710316f52dfe267" "$JAKH_FORM_TOOLS/deploy/release/update_public_interior.py" \
      "fdf678829a87a922334667ec7ecfd3dedc3fed39ab81c7175681f1106752e01e" "$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py" \
      "9e0b3c3a2a32fb2ac266c1c22e3de0b1c60e464defc0aa8a8d983bb2447eeb51" "$JAKH_FORM_TOOLS/deploy/release/update_public_module_icons.py" \
      "7418627753348edc9e88db5cb5cd6ce89b380aeb36e3e6a3133524330516a4d7" "$JAKH_FORM_TOOLS/deploy/release/update_public_portals_review.py" \
      "da1e9b2ebf210d4b43b17c8a2a9d97b68809be036a99edd201db76757f8534cb" "$JAKH_FORM_TOOLS/deploy/release/update_public_recording_settings.py" \
      "d4bc5b993d272f863aec26b559fbcb6a4105428034b184ab9e5a5428063684ea" "$JAKH_FORM_TOOLS/deploy/release/update_public_search_icons.py" \
      "78617f13f8699b8a092dbdc51e189bb224d350d8535c142bd07273f3ac507784" "$JAKH_FORM_TOOLS/deploy/release/update_public_speed_names.py" \
      "9cb6a876d00a3ec91550dcf2f8da815f1729a77ed066e30cc2141a180094f0b3" "$JAKH_FORM_TOOLS/deploy/release/update_public_table_visibility.py" \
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
    echo "Brand and grants update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-brand-grants-$(date -u +%Y%m%dT%H%M%S)"
    echo "Brand and grants update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_brand_grants.py" \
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
