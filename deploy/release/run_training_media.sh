#!/usr/bin/env bash
# Put the 68 training lessons on the demo server's media disk, from Cloud Shell. Owner-run.
#
#   bash deploy/release/run_training_media.sh fetch              get the locked package from its branch and open it (Cloud Shell only)
#   bash deploy/release/run_training_media.sh send PACKAGE.tar   copy the lessons to the disk (the live page is not touched)
#   bash deploy/release/run_training_media.sh check              are all lessons there? (read-only)
#   bash deploy/release/run_training_media.sh old                what the earlier library still occupies (read-only)
#   bash deploy/release/run_training_media.sh remove-old CODE    remove exactly the list that old printed
#
# Order: fetch, send and check, then the release that brings the new Training page, look at the page,
# then old and remove-old. The server is named in ~/.jakh-demo-release/server.env, as for
# run_demo_release.sh. The package goes through the backup bucket's training-stage/ folder.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd)
state="$HOME/.jakh-demo-release"
mode=${1:-}
listed() {
  python3 -I - "$here/training-media.json" "$1" <<'PY'
import json, sys
sys.exit(sys.argv[2] not in json.load(open(sys.argv[1]))['packages'])
PY
}
if [[ "$mode" == fetch ]]; then
  # The pieces are on a branch of their own, encrypted; the key is typed here and kept nowhere.
  url=$(git -C "$here" remote get-url origin)
  work=$(mktemp -d "${TMPDIR:-/tmp}/jakh-training.XXXXXXXX")
  trap 'rm -rf "$work/git"' EXIT
  read -r -s -p 'Key for the locked package: ' JAKH_KEY; echo
  [[ "$JAKH_KEY" =~ ^[0-9a-f]{64}$ ]] || { echo 'That is not the key.' >&2; exit 2; }
  git clone -q --bare --depth 1 --single-branch -b work/training-media-package "$url" "$work/git"
  git -C "$work/git" ls-tree --name-only HEAD | grep '^jakh-lessons\.locked\.' | sort \
    | while read -r piece; do git -C "$work/git" cat-file blob "HEAD:$piece"; done \
    | JAKH_KEY="$JAKH_KEY" openssl enc -d -aes-256-ctr -pbkdf2 -iter 600000 -pass env:JAKH_KEY -out "$work/jakh-lessons.tar"
  listed "$(sha256sum "$work/jakh-lessons.tar" | cut -d' ' -f1)" || { rm -rf "$work"; echo 'Wrong key, or not the package this commit lists.' >&2; exit 1; }
  echo "Opened and checked. Next: bash deploy/release/run_training_media.sh send $work/jakh-lessons.tar"
  exit 0
fi
env_file="$state/server.env"
test -f "$env_file" || { echo "Create $env_file first: see README-demo-release.md." >&2; exit 2; }
# shellcheck disable=SC1090
source "$env_file"
: "${JAKH_DEMO_VM:?}" "${JAKH_DEMO_ZONE:?}" "${JAKH_DEMO_PROJECT:?}"
ctl="$state/ssh"
alias_name=jakh-demo

connect() {
  if ! ssh -S "$ctl" -O check "$alias_name" 2>/dev/null; then
    rm -f "$ctl"
    gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT" \
      -- -fNM -S "$ctl" -o ControlPersist=3h -o ServerAliveInterval=30
  fi
  ssh -S "$ctl" -O check "$alias_name" 2>/dev/null
}
remote() { ssh -S "$ctl" -o BatchMode=yes -T "$alias_name" "$(printf '%q ' "$@")"; }
# The tool and its list travel in a folder of their own that goes again afterwards.
on_server() {
  tar -C "$here" -c training_media.py training-media.json | remote sudo -n sh -c 'set -e
    t=$(mktemp -d)
    trap "rm -rf \"$t\"" EXIT
    tar -x --no-same-owner -C "$t"
    python3 -IB "$t/training_media.py" "$@"' sh "$@"
}

case "$mode" in
  send)
    package=${2:-}
    test -f "$package" || { echo 'Give the package file.' >&2; exit 2; }
    sum=$(sha256sum "$package" | cut -d' ' -f1)
    listed "$sum" || { echo 'That is not the package this commit lists.' >&2; exit 2; }
    connect
    bucket=$(remote sudo -n python3 -IBc 'import json; print(json.load(open("/etc/jakh-backup/config.json"))["bucket"])')
    [[ "$bucket" =~ ^gs://[a-z0-9][a-z0-9._-]{1,220}$ ]] || { echo 'No backup bucket in the server settings.' >&2; exit 1; }
    object="$bucket/training-stage/$sum.tar"
    echo "Sending $(du -h "$package" | cut -f1) ..."
    gcloud storage cp --quiet "$package" "$object" --project "$JAKH_DEMO_PROJECT"
    file="/var/tmp/jakh-training-$sum.tar"
    result=0
    remote sudo -n sh -c "set -e
      gcloud storage cp --quiet $object $file >&2
      echo '$sum  $file' | sha256sum -c --quiet >&2" \
      && on_server install --package "$file" || result=$?
    remote sudo -n rm -f "$file" || true
    gcloud storage rm --quiet "$object" --project "$JAKH_DEMO_PROJECT" || echo "Could not remove $object: remove it later." >&2
    exit "$result"
    ;;
  check|old)
    connect
    on_server "$mode"
    ;;
  remove-old)
    code=${2:-}
    [[ "$code" =~ ^[0-9a-f]{12}$ ]] || { echo 'Give the code that old printed.' >&2; exit 2; }
    connect
    on_server old
    read -r -p 'This cannot be undone. Type REMOVE to remove these files: ' answer
    [[ "$answer" == REMOVE ]] || exit 1
    on_server remove-old --code "$code"
    ;;
  *)
    sed -n '2,15p' "$0"
    exit 2
    ;;
esac
