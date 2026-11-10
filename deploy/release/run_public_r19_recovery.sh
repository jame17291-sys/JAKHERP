#!/usr/bin/env bash
# Owner-run transport. Disconnecting this SSH session does not stop the systemd job.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo 'Expected one full reviewed Git commit.' >&2
  exit 2
fi
JAKH_RECOVERY_REF="$1"
JAKH_RECOVERY_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_RECOVERY_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_RECOVERY_BUNDLE"' EXIT
git -C "$JAKH_RECOVERY_CHECKOUT" archive "$JAKH_RECOVERY_REF" \
  deploy/release/rehearse_public_r19_recovery.py deploy/release/release.py \
  deploy/release/demo_r19_rehearsal.py > "$JAKH_RECOVERY_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_RECOVERY_TOOLS=$(mktemp -d "$HOME/.jakh-releases/public-r19-tools-XXXXXX")
    tar -C "$JAKH_RECOVERY_TOOLS" -xf -
    printf "%s  %s\n" \
      "131346a8a32cab1ac09d76b0ac4684bfda147241c1482f231f37828d220f97d5" "$JAKH_RECOVERY_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_RECOVERY_TOOLS/deploy/release/release.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_RECOVERY_TOOLS/deploy/release/demo_r19_rehearsal.py" | sha256sum --check -
    JAKH_RECOVERY_UNIT="jakh-r19-recovery-$(date -u +%Y%m%dT%H%M%S)"
    echo "Recovery service: $JAKH_RECOVERY_UNIT"
    sudo systemd-run --wait --pipe --collect --unit "$JAKH_RECOVERY_UNIT" \
      /usr/bin/python3 -B "$JAKH_RECOVERY_TOOLS/deploy/release/rehearse_public_r19_recovery.py"
  ' < "$JAKH_RECOVERY_BUNDLE"
