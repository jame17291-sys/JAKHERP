#!/usr/bin/env bash
# R42 browser-check fixes and English day-first dates on the exact live R41 (owner-run from Google Cloud
# Shell only). Sends the reviewed release tools and R42's 18 addon files, checks every file's SHA-256 on
# the VM, then runs update_public_ui_fixes.py as a systemd unit that survives a Cloud Shell disconnect.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed R42 UI fixes commit." >&2; exit 2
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
  addons/jakh_branding/static/src/date_locale.js \
  addons/jakh_branding/views/branding_templates.xml \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/data/date_format.xml \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py \
  addons/jakh_core/models/__init__.py \
  addons/jakh_core/models/language.py \
  addons/jakh_core/models/project_language.py \
  addons/jakh_core/plural.py \
  addons/jakh_core/views/project_language_views.xml \
  addons/jakh_portal/__manifest__.py \
  addons/jakh_portal/controllers/consultant.py \
  addons/jakh_portal/controllers/views.py \
  addons/jakh_portal/i18n/ar.po \
  addons/jakh_portal/views/portal_consultant_templates.xml \
  addons/jakh_portal/views/portal_templates.xml \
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
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/ui-fixes-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "3a1dc423ff6a04fd4a39e7a48bd5712047922b9467cf713222fd5bca58ddc69d" "$JAKH_FORM_TOOLS/addons/jakh_branding/__manifest__.py" \
      "ad2e8be718dbccdfa08d2d36eaf589d6adcbfd44e550f38a7d4a6ec7a3df5055" "$JAKH_FORM_TOOLS/addons/jakh_branding/static/src/date_locale.js" \
      "328695c7549dd08d1accd174b23a18fc9652d9e5fb16ae3e36a8ded2f799474d" "$JAKH_FORM_TOOLS/addons/jakh_branding/views/branding_templates.xml" \
      "d8fedf9242b042f2ae4ed02209943f5227a94aa32b68193a8f35317936629ab6" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "9971d8f0d7c2e1b5bf9d100bcf437ed2600a295444404b47c4fc60ec039e7cf7" "$JAKH_FORM_TOOLS/addons/jakh_core/data/date_format.xml" \
      "244237ff488b2d9d49f447b0d0abf476c5052d2b4e4a448977863b16e89107a0" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "630564fd84de891d80280e8b96785acb46aeb3e2ed3567fa1bca119bc12691f9" "$JAKH_FORM_TOOLS/addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py" \
      "cc8d84cdc5d61b5ed928539929f5d6e319c08c421b4804dd2cbaf6c12f59cf35" "$JAKH_FORM_TOOLS/addons/jakh_core/models/__init__.py" \
      "7bbebc28bd4e13fd36ed1fb0540ccebcd3859cc01d0f0c2476aa4d38c2234430" "$JAKH_FORM_TOOLS/addons/jakh_core/models/language.py" \
      "27937567587bb7369b93fc92bd5d24b6c75b826eeb635f5b83f0971a24a32b13" "$JAKH_FORM_TOOLS/addons/jakh_core/models/project_language.py" \
      "8446069a96240e0b24e4aaae043a1fb9e0b8d735f8a24e3bef6ac1037c88119f" "$JAKH_FORM_TOOLS/addons/jakh_core/plural.py" \
      "63abf8ceee166cf2fbfccfa330837f6749ab860e2e7d1572b03c389c0c4a7d29" "$JAKH_FORM_TOOLS/addons/jakh_core/views/project_language_views.xml" \
      "eb03b6a0711bb56ebece9902ea3f10e6fc2f3bb74536dff83e749ffa2f39b45e" "$JAKH_FORM_TOOLS/addons/jakh_portal/__manifest__.py" \
      "07f3c3f93725d0b9519866c99741f81ce53aa521c17598c03a0ef4d9d86e8e64" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/consultant.py" \
      "6e916a27a22f5e33095a431ab507d825aea13ebc32b1f3ded68041560cdbd4fa" "$JAKH_FORM_TOOLS/addons/jakh_portal/controllers/views.py" \
      "9bfab0e5dd9da8cca539b0fe814478ed30de9b1aec3c209a77acdf39ab9b88c1" "$JAKH_FORM_TOOLS/addons/jakh_portal/i18n/ar.po" \
      "d03873ac2c28ec7259381426f121e20f5f3f3b09ecb7f4f8bf7f95f5ad416738" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_consultant_templates.xml" \
      "44a91f18a45dcdea459ad85840cb973d520d89b9a2db4f95cf319295e2eda595" "$JAKH_FORM_TOOLS/addons/jakh_portal/views/portal_templates.xml" \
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
    echo "UI fixes update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-ui-fixes-$(date -u +%Y%m%dT%H%M%S)"
    echo "UI fixes update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_ui_fixes.py" \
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
