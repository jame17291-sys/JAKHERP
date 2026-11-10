#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed form-update commit." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  deploy/release/update_public_form_navigation.py \
  deploy/release/publish_public_r19.py \
  deploy/release/cleanup_public_history.py \
  deploy/release/verify_public_r19_candidate.py \
  deploy/release/inspect_public_r19_records.py \
  deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/public_r19_launcher.py \
  deploy/release/release.py \
  deploy/release/demo_r19_rehearsal.py \
  deploy/release/demo_reset.py \
  deploy/offsite/jakh_backup.py \
  deploy/pdf/chromium-seccomp.json \
  addons/jakh_operations/__manifest__.py \
  addons/jakh_operations/i18n/ar.po \
  addons/jakh_operations/views/operations_views.xml \
  addons/jakh_operations/views/certificate_completion_views.xml \
  addons/jakh_operations/static/src/project_workspace.scss \
  addons/jakh_estimate/__manifest__.py \
  addons/jakh_estimate/i18n/ar.po \
  addons/jakh_estimate/models/crm_lead.py \
  addons/jakh_estimate/views/crm_views.xml \
  addons/jakh_estimate/views/tender_views.xml \
  addons/jakh_workflow/__manifest__.py \
  addons/jakh_workflow/i18n/ar.po \
  addons/jakh_workflow/views/journey_views.xml \
  addons/jakh_core/__manifest__.py \
  addons/jakh_core/models/foundation.py \
  addons/jakh_core/models/workspace.py \
  addons/jakh_core/static/src/navigation.js \
  addons/jakh_core/static/src/home.scss \
  addons/jakh_core/views/core_views.xml \
  addons/jakh_core/i18n/ar.po \
  addons/jakh_core/data/documentation/handbook.json \
  addons/jakh_resources/__manifest__.py \
  addons/jakh_resources/models/menus.py \
  addons/jakh_resources/i18n/ar.po \
  addons/jakh_resources/views/ecosystem_views.xml \
  addons/jakh_estimate/views/estimate_views.xml > "$JAKH_FORM_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/form-navigation-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "3cfd485ea8ba9bb5f3fc3e1862abe2d0b8be7f0bcd70671c56eb0cf208296be1" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/home.scss" \
      "ebfa4b9c9f1fdb694ec9d54e976ce9b3ddaa72422c073f407a5fabfe76c8942d" "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_FORM_TOOLS/deploy/release/publish_public_r19.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_FORM_TOOLS/deploy/release/cleanup_public_history.py" \
      "12257130c76bbe64555bb0ae483c6863a2c44c1c063c9d20ae54612e1b7dc451" "$JAKH_FORM_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_FORM_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_FORM_TOOLS/deploy/release/public_r19_launcher.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_FORM_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "0cc793758b3895f2f91bcedd670a28845892da9a9290dd4e70bab38840a749bc" "$JAKH_FORM_TOOLS/deploy/release/demo_reset.py" \
      "665a9ff9c8c7d5a5f0b0813c7cd1c9ec0f4a3c143a5d066a85137dd4b8b6fbf6" "$JAKH_FORM_TOOLS/deploy/offsite/jakh_backup.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_FORM_TOOLS/deploy/pdf/chromium-seccomp.json" \
      "6fca2fa9717c88c64cc0376dfd7c426284cf91bf4344a3ec19ea17cba710acb1" "$JAKH_FORM_TOOLS/addons/jakh_operations/__manifest__.py" \
      "2b3772db5cd1f048955004b5dc7fdef9e8be7cb9f96ad8bf5d69e0dbcaddb0c1" "$JAKH_FORM_TOOLS/addons/jakh_operations/i18n/ar.po" \
      "5899262d091e8c68f395c901a27ec30d35f4b814f1e956ff51bada2af97fbe56" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/operations_views.xml" \
      "a422e442012c3b2551ea0852d089726b0588cbea9cdb9fcd8bfe68c54b5eee53" "$JAKH_FORM_TOOLS/addons/jakh_operations/views/certificate_completion_views.xml" \
      "d288d32207226ba3e0abbe99ad99df44ba6b1deaa075cddead4626d1476d27e3" "$JAKH_FORM_TOOLS/addons/jakh_operations/static/src/project_workspace.scss" \
      "748beaa1e308f171c927b762bc383781d27af9a69f0da0eb0051a5850f1125a3" "$JAKH_FORM_TOOLS/addons/jakh_estimate/__manifest__.py" \
      "6be4bbec516fa2a35c3cec82076c66bf3c6d0c406cb4de68d91fb99a7cea5409" "$JAKH_FORM_TOOLS/addons/jakh_estimate/i18n/ar.po" \
      "83add02c8018f9629da7da7f74adff6337a3e482f93d7cbded71f183496be69e" "$JAKH_FORM_TOOLS/addons/jakh_estimate/models/crm_lead.py" \
      "d8a8ecbfb2e4dd23a50b1f6c9e8af8af81cc9884787e422cb24bb64c838e321f" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/crm_views.xml" \
      "eee3de8d6cab1dcde55cca000b309ff8e3230eeeb0b4cc9a9638f3ef1c2d8374" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/tender_views.xml" \
      "c67c2125684fe5f10bdc47c40993510e3e3670d3a57b8edfd476a6bef3de5624" "$JAKH_FORM_TOOLS/addons/jakh_workflow/__manifest__.py" \
      "b519dd660ce40e8a07d209ae493bb9079489981cec19804b4bca0c73fdb5c35e" "$JAKH_FORM_TOOLS/addons/jakh_workflow/i18n/ar.po" \
      "1f25e42b0c83f54bafc1d8a3f0bc3aafc5c55d622eb42c96bee32341bffe4f5a" "$JAKH_FORM_TOOLS/addons/jakh_workflow/views/journey_views.xml" \
      "c48074fca875611bd0c1450fdd1fa4cd93019362e5862fe74efb6f5be67d8d1c" "$JAKH_FORM_TOOLS/addons/jakh_core/__manifest__.py" \
      "317f1091465e6232fbaaae484cf25945c9ef10f5bbb3c4c9b754f9c2ba9c3dae" "$JAKH_FORM_TOOLS/addons/jakh_core/models/foundation.py" \
      "067ab7234227bb1cbba51dfceb1bac88ad34b6cea52d596757b3347884bc56ec" "$JAKH_FORM_TOOLS/addons/jakh_core/models/workspace.py" \
      "028722faa2248b076b93c79c01ad8b220023ecd35f29fbfeeb819de00a7e6a9a" "$JAKH_FORM_TOOLS/addons/jakh_core/static/src/navigation.js" \
      "952464d9d271f95c1af5f47a1cc7d036a9abea4b0b6c21476ad55a4785c3917f" "$JAKH_FORM_TOOLS/addons/jakh_core/views/core_views.xml" \
      "56013e413bec2f565795bf5313429732237eef504ab627ef8791c5a1acb63848" "$JAKH_FORM_TOOLS/addons/jakh_core/i18n/ar.po" \
      "b7198d3d4ac47877210f4ac0b9181949590560d258eb0066f952104b6a42e735" "$JAKH_FORM_TOOLS/addons/jakh_core/data/documentation/handbook.json" \
      "d0f06b5b24df0e2df22f3c93a165de6c235ff93dfeabb503b104b1a44a3dc7f2" "$JAKH_FORM_TOOLS/addons/jakh_resources/__manifest__.py" \
      "f5a4957e1205a559d973e2868201c8b4861af435de1ad13638413e4e7e4302f3" "$JAKH_FORM_TOOLS/addons/jakh_resources/models/menus.py" \
      "82b763dba5d7de7ed6ea8f404cbc9182a5d492de5ec62a4450f1050079511a43" "$JAKH_FORM_TOOLS/addons/jakh_resources/i18n/ar.po" \
      "5bcdae8c651c6b77fc4e0c5e07571b9971b93248c7024921b71650c39206182b" "$JAKH_FORM_TOOLS/addons/jakh_resources/views/ecosystem_views.xml" \
      "1aab0b9146063323955e46eb4c38113bcf1cf3f55d59206efb990b3dcfc32a7f" "$JAKH_FORM_TOOLS/addons/jakh_estimate/views/estimate_views.xml" | sha256sum --check -
    echo "Form update tools: $JAKH_FORM_TOOLS"
    JAKH_FORM_UNIT="jakh-form-navigation-$(date -u +%Y%m%dT%H%M%S)"
    echo "Form update service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_form_navigation.py" \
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
