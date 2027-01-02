#!/usr/bin/env bash
# Release one commit of main to the demo ERP, from Cloud Shell. Owner-run; see
# deploy/release/README-demo-release.md for the order and what each step changes.
#
#   bash deploy/release/run_demo_release.sh ship IMAGE_ID   source + image to the server (no change to the demo)
#   bash deploy/release/run_demo_release.sh check N         read-only readiness of attempt N (1, 2, ...)
#   bash deploy/release/run_demo_release.sh rehearse N      upgrade the golden copy on a copy (no change to the demo)
#   bash deploy/release/run_demo_release.sh start RUN       the switch-over, in a 55-minute window
#   bash deploy/release/run_demo_release.sh preview RUN     open the private preview (keep the tab open)
#   bash deploy/release/run_demo_release.sh accept RUN      your answers from the preview: go live
#   bash deploy/release/run_demo_release.sh reject RUN      put everything back now
#   bash deploy/release/run_demo_release.sh status RUN
#   bash deploy/release/run_demo_release.sh leftovers       what earlier releases left on the server (read-only)
#   bash deploy/release/run_demo_release.sh clean CODE      remove exactly the list that leftovers printed
#
# The server is named in ~/.jakh-demo-release/server.env, which stays in Cloud Shell and never
# in Git:  JAKH_DEMO_VM=<account>@<instance>  JAKH_DEMO_ZONE=<zone>  JAKH_DEMO_PROJECT=<project>
# Run from a clean checkout of the commit to release. Your SSH passphrase is typed into the
# prompt as usual, never into this chat.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd)
checkout=$(cd -- "$here/../.." && pwd)
state="$HOME/.jakh-demo-release"
mkdir -p "$state"
env_file="$state/server.env"
test -f "$env_file" || { echo "Create $env_file with JAKH_DEMO_VM, JAKH_DEMO_ZONE and JAKH_DEMO_PROJECT first." >&2; exit 2; }
# shellcheck disable=SC1090
source "$env_file"
: "${JAKH_DEMO_VM:?}" "${JAKH_DEMO_ZONE:?}" "${JAKH_DEMO_PROJECT:?}"
ctl="$state/ssh"
alias_name=jakh-demo
run_re='^[0-9]{6}-[0-9a-f]{7}-r[0-9]{1,2}$'

commit=$(git -C "$checkout" rev-parse HEAD)
[[ -z "$(git -C "$checkout" status --porcelain)" ]] || { echo 'The checkout has local changes: release only a clean commit.' >&2; exit 2; }
tool="/opt/jakh-demo-release/$commit/deploy/release/demo_release.py"

connect() {
  if ! ssh -S "$ctl" -O check "$alias_name" 2>/dev/null; then
    rm -f "$ctl"
    gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT" \
      -- -fNM -S "$ctl" -o ControlPersist=3h -o ServerAliveInterval=30
  fi
  ssh -S "$ctl" -O check "$alias_name" 2>/dev/null
}
remote() { ssh -S "$ctl" -o BatchMode=yes -T "$alias_name" "$(printf '%q ' "$@")"; }
# Carry $tarball to the server as $1, check it there, run the commands $2 on it as root (it is "$f") and remove $1.
through_bucket() {
  local sum code=0
  sum=$(sha256sum "$tarball" | cut -d' ' -f1)
  gcloud storage cp --quiet "$tarball" "$1" --project "$JAKH_DEMO_PROJECT" >&2 || return 1
  rm -f "$tarball"
  remote sudo -n sh -c "set -e
        f=\$(mktemp /var/tmp/jakh-ship.XXXXXXXX)
        trap 'rm -f \"\$f\"' EXIT
        gcloud storage cp --quiet $1 \"\$f\" >&2
        echo '$sum  '\"\$f\" | sha256sum -c --quiet >&2
        $2" || code=$?
  gcloud storage rm --quiet "$1" --project "$JAKH_DEMO_PROJECT" >&2 || echo "Could not remove $1: remove it later." >&2
  return "$code"
}
on_server() { remote sudo -n python3 -IB "$tool" "$@"; }
need_run() { [[ "${1:-}" =~ $run_re && "${1:7:7}" == "${commit:0:7}" ]] || { echo "Give the run name rehearse printed (it must match this checkout's commit)." >&2; exit 2; }; }
current_image() {
  test -f "$state/$commit.image" || { echo 'Run ship first.' >&2; exit 2; }
  cat "$state/$commit.image"
}
run_for() { [[ "${1:-}" =~ ^[0-9]{1,2}$ ]] || { echo 'Give the attempt number: 1, 2, ...' >&2; exit 2; }; echo "$(date -u +%y%m%d)-${commit:0:7}-r$1"; }

mode=${1:-}
case "$mode" in
  ship)
    image=${2:-}
    [[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo 'Give the image ID customer_image.py build printed.' >&2; exit 2; }
    [[ "$(docker image inspect --format '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{.Architecture}}' "$image")" == "$image $commit amd64" ]] \
      || { echo 'That image is not the amd64 build of this commit.' >&2; exit 2; }
    # What makes it the same build in any Docker image store: its layers and its configuration.
    same_build='{{json .RootFS.Layers}} {{json .Config.Labels}} {{json .Config.Entrypoint}} {{json .Config.Cmd}} {{json .Config.Env}} {{.Config.User}} {{.Architecture}} {{.Os}}'
    want=$(docker image inspect --format "$same_build" "$image")
    connect
    # Source and image go through the backup bucket's release-images/ folder (backups use only daily/):
    # SSH from Cloud Shell carried about 160 KB/s, Cloud Storage is far faster on both sides.
    bucket=$(remote sudo -n python3 -IBc 'import json; print(json.load(open("/etc/jakh-backup/config.json"))["bucket"])')
    [[ "$bucket" =~ ^gs://[a-z0-9][a-z0-9._-]{1,220}$ ]] || { echo 'No backup bucket in the server settings.' >&2; exit 1; }
    tarball=$(mktemp -p "${TMPDIR:-/tmp}" jakh-ship.XXXXXXXX)
    trap 'rm -f "$tarball"' EXIT
    src=/opt/jakh-demo-release/$commit
    echo "Sending the source of $commit ..."
    git -C "$checkout" archive --format=tar "$commit" > "$tarball"
    # Unpacked beside the target first: a folder already there must be byte-identical, so ship can be run again.
    through_bucket "$bucket/release-images/$commit.source.tar" "
      install -d -m 0755 -o root -g root /opt/jakh-demo-release
      t=\$(mktemp -d /opt/jakh-demo-release/.incoming.XXXXXX)
      trap 'rm -rf \"\$f\" \"\$t\"' EXIT
      tar -x --no-same-owner -C \"\$t\" -f \"\$f\"
      chmod 0755 \"\$t\"
      if test -d $src; then
        diff -r -q \"\$t\" $src >/dev/null || { echo 'A different source is already at $src' >&2; exit 1; }
      else
        mv \"\$t\" $src
      fi"
    server_image=''
    if [[ -f "$state/$commit.image" ]]; then
      server_image=$(cat "$state/$commit.image")
      [[ "$(remote sudo -n docker image inspect --format "$same_build" "$server_image" 2>/dev/null)" == "$want" ]] || server_image=''
    fi
    if [[ -z "$server_image" ]]; then
      echo "Saving the image ..."
      docker save "$image" -o "$tarball"
      echo "Sending the image ($(du -h "$tarball" | cut -f1)) and loading it on the server ..."
      loaded=$(through_bucket "$bucket/release-images/$commit.tar" 'docker load -i "$f"')
      if remote sudo -n docker image inspect "$image" >/dev/null 2>&1; then
        server_image=$image
      else
        server_image=$(grep -oE 'sha256:[0-9a-f]{64}' <<<"$loaded" | tail -1 || true)
      fi
      [[ "$server_image" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo "The server did not report the loaded image: $loaded" >&2; exit 1; }
      [[ "$(remote sudo -n docker image inspect --format "$same_build" "$server_image")" == "$want" ]] \
        || { echo 'The image on the server is not the same build.' >&2; exit 1; }
      printf '%s\n' "$server_image" > "$state/$commit.image"
    fi
    [[ "$server_image" == "$image" ]] || echo "The server's Docker names this build $server_image; the next steps use that name."
    echo "SHIPPED $commit and $server_image. Next: check 1"
    ;;
  check|rehearse)
    run=$(run_for "${2:-}")
    connect
    # The rehearsal runs on the server by itself: after a lost connection the same command finds it again.
    on_server "${mode/rehearse/start-rehearsal}" --run "$run" --image "$(current_image)" --commit "$commit"
    if [[ "$mode" == rehearse ]]; then echo "Rehearsed run $run. When you are ready: start $run"; fi
    ;;
  leftovers|clean)
    code=${2:-}
    [[ "$mode" == leftovers || "$code" =~ ^[0-9a-f]{12}$ ]] || { echo 'Give the code that leftovers printed.' >&2; exit 2; }
    connect
    # Only the two files it needs, in a folder of their own that goes again: no release has to be shipped.
    git -C "$checkout" archive --format=tar "$commit" deploy/release/demo_release.py deploy/cleanup/demo_leftovers.py \
      | remote sudo -n sh -c 'set -e
        t=$(mktemp -d)
        trap "rm -rf \"$t\"" EXIT
        tar -x --no-same-owner -C "$t"
        python3 -IB "$t/deploy/cleanup/demo_leftovers.py" "$@"' sh "$mode" ${code:+"$code"}
    ;;
  start)
    need_run "${2:-}"; run=$2
    hm=$(date -u +%H%M)
    [[ "$hm" > "2259" || "$hm" < "1905" ]] || { echo 'Start only between 03:00 and 23:05 Dubai time.' >&2; exit 1; }
    deadline=$(date -u -d '+55 minutes' +%Y-%m-%dT%H:%M:00Z)
    echo "The demo goes to its maintenance page until you accept, or until $deadline (Dubai $(TZ=Asia/Dubai date -d "$deadline" +%H:%M))."
    read -r -p "Type the run name to start the switch-over: " typed
    [[ "$typed" == "$run" ]] || exit 1
    connect
    on_server start --run "$run" --deadline-utc "$deadline" --approval "I authorize demo release $run"
    echo "Follow it with: bash $0 status $run   (preview opens when it prints PRIVATE READY)"
    ;;
  status)
    need_run "${2:-}"; connect; on_server status --run "$2"
    ;;
  preview)
    need_run "${2:-}"; connect
    cd "$here/demo_preview"
    exec python3 -EBs open_preview.py --control-socket "$ctl" --vm "$alias_name" --run "$2" --tool "$tool"
    ;;
  accept)
    need_run "${2:-}"; run=$2
    note="$state/preview.json"
    test -f "$note" || { echo 'Run preview first.' >&2; exit 1; }
    proof=$(mktemp "$state/proof.XXXXXXXX")
    trap 'rm -f "$proof"' EXIT
    python3 -I /dev/fd/3 "$note" "$proof" "$run" 3<<'PYACCEPT'
import datetime, json, sys
n = json.load(open(sys.argv[1]))
assert n['run'] == sys.argv[3], 'The open preview is for another run'
assert datetime.datetime.now(datetime.timezone.utc) < datetime.datetime.fromisoformat(n['ends']), 'The preview window has ended'
def ask(q):
    while True:
        a = input(q + ' (yes/no): ').strip().lower()
        if a in ('yes', 'no'):
            return a == 'yes'
print('Answer from what you see in the preview tab: ' + n['origin'])
english = ask('1. After signing in, does the English home screen show the app tiles?')
arabic = ask('2. After switching your user to Arabic and reloading, does the page read right to left?')
script = ask('3. In DevTools > Network, row ' + n['asset'].rsplit('/', 1)[1] + ': not from disk cache, Content-Encoding gzip, '
             'and X-JAKH-Upstream reads ' + str(n['bytes']) + ' bytes ' + n['sha256'][:12] + '...?')
raw = input('4. How many red errors does DevTools > Console show? Type a number: ').strip()
if not (english and arabic and script and raw == '0'):
    print('Not accepted. Nothing was recorded. Check again and rerun accept, or run reject to put everything back now.')
    sys.exit(3)
proof = {'run': n['run'], 'candidate': n['candidate'], 'origin': n['origin'], 'asset': n['asset'], 'bytes': n['bytes'],
         'sha256': n['sha256'], 'gzip': True, 'disk_cache': False, 'english_home': True, 'arabic_rtl': True,
         'syntax_errors': 0}
open(sys.argv[2], 'w').write(json.dumps(proof, sort_keys=True))
PYACCEPT
    connect
    on_server decide --run "$run" < "$proof"
    echo "Recorded. The switch-over now finishes on its own. Follow it with: bash $0 status $run"
    ;;
  reject)
    need_run "${2:-}"; run=$2
    read -r -p 'Type FAIL to stop the switch-over and put everything back: ' answer
    [[ "$answer" == FAIL ]] || exit 1
    connect
    printf 'FAIL\n' | on_server decide --run "$run"
    ;;
  *)
    sed -n '2,15p' "$0"
    exit 2
    ;;
esac
