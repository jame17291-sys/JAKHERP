#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed R33 module icon and top bar update commit." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  addons/jakh_ai/static/description/icon.png \
  addons/jakh_ai/static/src/ai_panel.scss \
  addons/jakh_assurance/static/description/icon.png \
  addons/jakh_branding/__manifest__.py \
  addons/jakh_branding/i18n/ar.po \
  addons/jakh_branding/models/view_as.py \
  addons/jakh_branding/static/description/icon.png \
  addons/jakh_branding/static/src/readability.scss \
  addons/jakh_branding/static/src/sidebar.scss \
  addons/jakh_branding/static/src/view_as.scss \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/data/documentation/handbook.json \
  addons/jakh_core/models/__init__.py \
  addons/jakh_core/models/ui_views.py \
  addons/jakh_core/static/description/icon.png \
  addons/jakh_core/static/src/home.js \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_designer/static/description/icon.png \
  addons/jakh_estimate/static/description/icon.png \
  addons/jakh_mcp/static/description/icon.png \
  addons/jakh_meeting/static/description/icon.png \
  addons/jakh_migration/static/description/icon.png \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/models/construction_reporting.py \
  addons/jakh_operations/static/description/icon.png \
  addons/jakh_portal/__manifest__.py \
  addons/jakh_portal/controllers/consultant.py \
  addons/jakh_portal/controllers/portal.py \
  addons/jakh_portal/controllers/supplier.py \
  addons/jakh_portal/i18n/ar.po \
  addons/jakh_portal/static/description/icon.png \
  addons/jakh_portal/static/src/portal.scss \
  addons/jakh_portal/static/src/supplier_response.js \
  addons/jakh_portal/views/supplier_templates.xml \
  addons/jakh_resources/static/description/icon.png \
  addons/jakh_workflow/static/description/icon.png \
  deploy/offsite/jakh_backup.py \
  deploy/pdf/chromium-seccomp.json \
  deploy/release/cleanup_combined_rehearsals.py \
  deploy/release/cleanup_failed_r24_rehearsal.py \
  deploy/release/cleanup_public_history.py \
  deploy/release/combined_product_candidate.py \
  deploy/release/demo_r19_rehearsal.py \
  deploy/release/demo_readiness_candidate.py \
  deploy/release/demo_reset.py \
  deploy/release/inspect_public_r19_records.py \
  deploy/release/material_lifecycle_candidate.py \
  deploy/release/public_r19_launcher.py \
  deploy/release/publish_public_r19.py \
  deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/release.py \
  deploy/release/update_public_browser_review.py \
  deploy/release/update_public_combined_product.py \
  deploy/release/update_public_demo_coverage.py \
  deploy/release/update_public_demo_readiness.py \
  deploy/release/update_public_erp_review.py \
  deploy/release/update_public_form_navigation.py \
  deploy/release/update_public_interior.py \
  deploy/release/update_public_material_lifecycle.py \
  deploy/release/update_public_module_icons.py \
  deploy/release/update_public_search_icons.py \
  deploy/release/update_public_table_visibility.py \
  deploy/release/verify_public_r19_candidate.py \
  scripts/audit_demo_readiness.py \
  scripts/complete_demo_report_coverage.py \
  scripts/complete_demo_showcase.py \
  scripts/customer_product.py \
  scripts/demo_evidence.py \
  scripts/demo_feature_profile.py \
  scripts/demo_finance_examples.py \
  scripts/demo_material_walkthrough.py \
  scripts/demo_operational_examples.py \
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
      "fd105b1c61ef13ea3fd84eec10c5900a551cc9334561574ca09691c2dda1c2ab" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/description/icon.png" \
      "8d6d263675d0d8da10b617af3cf15e13307ed2bc7a70112f18abf5508dfc054a" "$JAKH_FORM_TOOLS/addons/jakh_ai/static/src/ai_panel.scss" \
      "5e0536fbc52dbf0669539fbdb8426eefde1fe8f87c8209ae53560f55515de09b" "$JAKH_FORM_TOOLS/addons/jakh_assurance/static/description/icon.png" \
      "213e6c5de37cb9faa30896a930025ce408b97fe79c66a58241a707935cd36944" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "5d4f6855130790e2f935204a3193258142e5522e703a8e9cc40641d0d5812a09" "$JAKH_FORM_TOOLS/addons/jakh_branding/i18n/ar.po" \
      "1d763eab583df00c9d6d47d8e9c83b25155d24492fcc3c4b3e6eb234718fa7f7" "$JAKH_FORM_TOOLS/addons/jakh_branding/models/view_as.py" \
      "506466549a5e1407fbb07164611069c543f8790a7b79102501202fa97ee43c4a" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/description/icon.png" \
      "2eb62d653ffafa672ba00583122332e7f1b135c287c27aaa4e0bc0e7244018f8" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/readability.scss" \
      "976408845783d1d7e671af7ed04cc6342683c0ff53b1f5d4ac29eed6e6ee3835" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/sidebar.scss" \
      "1256a9e7fb7db55cc2b661b668e2223460f466ddf75209f2e6accc229cc938e9" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/view_as.scss" \
      "7ae7254d51f020bb55f53d46a56166390d6edf915ff4fe024692e380d00adbf2" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "fa8b5fca9e02cf852351330b3d8a6d36af59c74806bbc04d981600487b17e32b" "$JAKH_FORM_TOOLS/addons/jakh_core/data/documentation/handbook.json" \
      "569af8abb5b72ad3b8e31d06f4dc8ba9dd1dc04e55ba9b51fca2e3a68629f046" "$JAKH_FORM_TOOLS/addons/jakh_core/models/__init__.py" \
      "25fba29c48f2b9beb89cf6b5a1c9907041ace6f31544c84b2d84e91832ae5e1b" "$JAKH_FORM_TOOLS/addons/jakh_core/models/ui_views.py" \
      "9b2050c85938ec51afc65c55c6f78c94ecbefe7bf0324da7c6af0a431ce7c599" "$JAKH_FORM_TOOLS/addons/jakh_core/static/description/icon.png" \
      "7109537210f8850300a9e3cb7a8ef1fb468dc0905febcb507a8f528f6de964ce" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.js" \
      "da5d1b88e169c72c98c8fadc781ac94739e9e8e34ffbe7596be4130930d8940c" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "a380409142e665427df20849f3da9ec3e95358d11106feec43560114bd4f614c" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "9d0cc4ded3614bb77742ee88664157284e3db8ef043378c9bc8bc51e312387ba" "$JAKH_FORM_TOOLS/addons/jakh_designer/static/description/icon.png" \
      "eded0f5368127a10c94cd7783e856637fec98ba32c15c6f5ede846026f2cef85" "$JAKH_FORM_TOOLS/addons/jakh_estimate/static/description/icon.png" \
      "173a6eb33272e668a17b49262d64e1403bba2f2fbb4bff05eca9e92aa3aff285" "$JAKH_FORM_TOOLS/addons/jakh_mcp/static/description/icon.png" \
      "2987dcb46bef7ab32aec9037ae08583018a20f0199bbc6828a0c845a02e12d01" "$JAKH_FORM_TOOLS/addons/jakh_meeting/static/description/icon.png" \
      "936622588f79a40b36f14dc29e3a7237553d4a291515feb0936a53afcfd80eca" "$JAKH_FORM_TOOLS/addons/jakh_migration/static/description/icon.png" \
      "c6cc50f94be529c2ade7e8318c3cc9a888a87c2aa8b799c3492407aaae7da6df" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "abbba4c0d9427f292e7f2aeb28b39d536a12bf8e6a85059e141880c83aa04a8b" "$JAKH_FORM_TOOLS/addons/jakh_operations/models/construction_reporting.py" \
      "94cd5bb8c2d3ae9726a46f6d28c60e220e2f1508705a6d609ccc4c2e4fe6b894" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/description/icon.png" \
      "6926a12c8e28328a052313e445336d53ca5dc8a6a933db2a832d37b1197ad2d3" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "06a6c9ac90bdfd73b9e6e023357d58672ce64412a5ce685b6ba54108c4b2cf49" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/consultant.py" \
      "a1a16bc7344386fd4f561f63980db8e05050b54b1c90506a999d6a98a24cc50d" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/portal.py" \
      "38c57b80c0e3782ae0d00d82f2ab499f50fff2fc944d309f6040be18af604903" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/supplier.py" \
      "63660f2e5026b135a32be0eea1e5ba5488f2c8c4c92b7b281ddc2c57293ce526" "$JAKH_FORM_TOOLS/addons/jakh_portal/i18n/ar.po" \
      "4d44c0d7ea2f3474a8b75d9b889679ce98a6b9a86e1d28c1cf3e4f93223a6b16" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/description/icon.png" \
      "627ccd7eac74a5b3570df9f13989b264dcbff02594e29cd07edebb68c203b95e" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/src/portal.scss" \
      "d1a6fb64852c6c61b105dd9f94b85a8d28bc57aff68c0e064981b07e7fd1113a" "$JAKH_FORM_TOOLS/addons/jakh_portal/static/src/supplier_response.js" \
      "09e54455a37dd4783f6fdd30f96cf15dacbf66da35cbe9e944d864b662a9d9ac" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/supplier_templates.xml" \
      "0f16a0f249563ed682add53fb3b9a398af77b1483fe0eb6e885e2f6f1d2a721a" "$JAKH_FORM_TOOLS/addons/jakh_resources/static/description/icon.png" \
      "8b13732ae84eb1235bd1c9884af7fceccbfc5b223aeb4e4da31f6f53ed84f96f" "$JAKH_FORM_TOOLS/addons/jakh_workflow/static/description/icon.png" \
      "665a9ff9c8c7d5a5f0b0813c7cd1c9ec0f4a3c143a5d066a85137dd4b8b6fbf6" "$JAKH_FORM_TOOLS/deploy/offsite/jakh_backup.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_FORM_TOOLS/deploy/pdf/chromium-seccomp.json" \
      "c1047ed4bf77fbe3920de91f980883934acfef64f559d93f06e14b61b208b893" "$JAKH_FORM_TOOLS/deploy/release/cleanup_combined_rehearsals.py" \
      "ffa8c1a4951b37ea3b8a9234c1532137d1a8be91c01fcc0c3571e09061f11d8b" "$JAKH_FORM_TOOLS/deploy/release/cleanup_failed_r24_rehearsal.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_FORM_TOOLS/deploy/release/cleanup_public_history.py" \
      "80be47be656b58075f4771f948b8975f969cb1e0cb89440c1ce489ce30688359" "$JAKH_FORM_TOOLS/deploy/release/combined_product_candidate.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_FORM_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "e30f9188d94cabedddff0c04504f3365ac03e6b99809776cbc0ad3a58472f60c" "$JAKH_FORM_TOOLS/deploy/release/demo_readiness_candidate.py" \
      "0cc793758b3895f2f91bcedd670a28845892da9a9290dd4e70bab38840a749bc" "$JAKH_FORM_TOOLS/deploy/release/demo_reset.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_FORM_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "b1be8b1efcb71d9351eb805c02b60ba239b707f5bc2c303201016c922f259e8e" "$JAKH_FORM_TOOLS/deploy/release/material_lifecycle_candidate.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_FORM_TOOLS/deploy/release/public_r19_launcher.py" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_FORM_TOOLS/deploy/release/publish_public_r19.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "6a31e45a6df8aeb76d366fdf0034983e8bb2615df6279e0fcb14e7658fe64750" "$JAKH_FORM_TOOLS/deploy/release/update_public_browser_review.py" \
      "5d99b187ce09b2ee7469cccb139edc7a41b9fe91b25940d8244ceb72024e0d7d" "$JAKH_FORM_TOOLS/deploy/release/update_public_combined_product.py" \
      "0eabac9368bd926be8e1ae8404e2d536069d44c0c9e448e7f10b0dcb700247dd" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_coverage.py" \
      "0187caa1d034ed5f8e4f212e9143f37d6e4e41986aa8c04c02d84e10535f7fb4" "$JAKH_FORM_TOOLS/deploy/release/update_public_demo_readiness.py" \
      "7186d98e388bf4462055faac1ee2c3de9158965923af3acac94ca461d2e6e64e" "$JAKH_FORM_TOOLS/deploy/release/update_public_erp_review.py" \
      "94e4ccec8f18f17f39b79954d206621656d5cc3c8c92f4c581c7668aa028f2de" "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
      "09d3ef366340a134f1cde41476db5780084219b00a7ec59f4710316f52dfe267" "$JAKH_FORM_TOOLS/deploy/release/update_public_interior.py" \
      "fdf678829a87a922334667ec7ecfd3dedc3fed39ab81c7175681f1106752e01e" "$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py" \
      "9e0b3c3a2a32fb2ac266c1c22e3de0b1c60e464defc0aa8a8d983bb2447eeb51" "$JAKH_FORM_TOOLS/deploy/release/update_public_module_icons.py" \
      "d4bc5b993d272f863aec26b559fbcb6a4105428034b184ab9e5a5428063684ea" "$JAKH_FORM_TOOLS/deploy/release/update_public_search_icons.py" \
      "9cb6a876d00a3ec91550dcf2f8da815f1729a77ed066e30cc2141a180094f0b3" "$JAKH_FORM_TOOLS/deploy/release/update_public_table_visibility.py" \
      "12257130c76bbe64555bb0ae483c6863a2c44c1c063c9d20ae54612e1b7dc451" "$JAKH_FORM_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "6d691e989cef3adb62a52aee16a65dcbc2c3f3a4da429b3a298fb885be14d9ad" "$JAKH_FORM_TOOLS/scripts/audit_demo_readiness.py" \
      "3b590d6994f307d0a7be4a18f9739b9dcaa3553844b2e133c3e1b358edd751b6" "$JAKH_FORM_TOOLS/scripts/complete_demo_report_coverage.py" \
      "17c2ae4e759a6924588c900c1fa1b852a2fc2450af31c52110cf1d77e2727626" "$JAKH_FORM_TOOLS/scripts/complete_demo_showcase.py" \
      "2aaa72b7993142e2ec8ea8edafcf8463e4b1ed9e15fcbff1887ec6e52c25ad03" "$JAKH_FORM_TOOLS/scripts/customer_product.py" \
      "83fe7895c5f009d4764b542aa15a96ddf8ba324d64decf787d4d848e737f7224" "$JAKH_FORM_TOOLS/scripts/demo_evidence.py" \
      "fcdaf9758129e7aafb454afdf6406b378b00ea284748e7da50341d8b53c0f1be" "$JAKH_FORM_TOOLS/scripts/demo_feature_profile.py" \
      "d8b22c17a8f41ae291fd9fbc3788b4015c94ceb3bc19a6aafd78899aca5ba080" "$JAKH_FORM_TOOLS/scripts/demo_finance_examples.py" \
      "6a606a5bc2e404cf47ccd2a8cf5eda26123ff75879bd54803c205211720dc4ca" "$JAKH_FORM_TOOLS/scripts/demo_material_walkthrough.py" \
      "dc05a8329efe6e0a72aa159ab30df1c6352af0fbb8c83dbbca2e9da2a65f84d8" "$JAKH_FORM_TOOLS/scripts/demo_operational_examples.py" \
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
      "8d50da33d9bcb84ffdf1bd67881acee2931f0fcc81846f0b8c45ebf4ee22d3de" "$JAKH_FORM_TOOLS/scripts/seed_sales_demo_plant.py" \
      "6aca4e14ed52a5a33c3862963c2822de5579519defe7a3121adb24a7fe248fce" "$JAKH_FORM_TOOLS/scripts/uae_calendar.py" \
      "6f6493f2b4d605db6e9f73739296555d9a2cdffd8aa9915b983bbc715237c277" "$JAKH_FORM_TOOLS/scripts/verify_browser_bindings.py" \
      "f899441bc6a18514ff5b7b0bfaad93fc3e48d17ab136e22bf34fb2ca20cb7e0e" "$JAKH_FORM_TOOLS/scripts/verify_combined_product.py" \
      "22cbe3e2bceb71e25a94dbd757fd24fce5a19eab692d32b570e63d043f26b210" "$JAKH_FORM_TOOLS/scripts/verify_demo_readiness.py" \
      "4338d038bcf358360feda5bca9ffac5c79755101b3803fa661798a18825a5c7b" "$JAKH_FORM_TOOLS/scripts/verify_interior_forms.py" \
      "ef7a0c46dcb56b16b48144edf7056072b4e38291b468de7ebfb6f553eb5e9c00" "$JAKH_FORM_TOOLS/scripts/verify_material_lifecycle_forms.py" \
      | sha256sum --check -
    echo "Module icon update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-module-icons-$(date -u +%Y%m%dT%H%M%S)"
    echo "Module icon update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_module_icons.py" \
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
