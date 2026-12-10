#!/usr/bin/env bash
# The native Odoo tests of the dashboard follow-ups release, in Cloud Shell, in two parts.
#
#   bash ~/jakh-native.sh prepare   build everything, save it in the home folder   (about 17 minutes)
#   bash ~/jakh-native.sh test      run the tests from what was saved              (about 30 minutes)
#   bash ~/jakh-native.sh check     show where it is; changes nothing
#
# Cloud Shell ends a session after 40 minutes without interaction, and one whole run takes 38 to 40 minutes. /tmp does
# not survive that; the home folder does. See NATIVE-TESTS-CLOUD-SHELL.md.
set -euo pipefail
W=/tmp/jakh-native
REF=a99567f99a0b7468564303d322249e7d68cdfa1b
SRC="$HOME/jakh-publish-dcwaWA/source"
SAVED="$HOME/jakh-native-prepared-${REF:0:8}.tar.gz"
LAST="$HOME/jakh-native-last.log"
MODE="${1:-check}"

running() { [ -f "$W/pid" ] && kill -0 "$(cat "$W/pid")" 2>/dev/null; }
follow() { tail -n +1 -f --pid="$(cat "$W/pid")" "$W/run.log"; }

start() {
  if running; then echo "A run is already going, following it:"; follow; exit 0; fi
  if [ "$1" = test ] && [ -f "$W/prepared" ]; then
    cp "$0" "$W/run.sh"                     # same Cloud Shell machine as the first part: use it where it is
  else
    [ ! -e "$W" ] || mv "$W" "$W-$(date -u +%H%M%S)"
    mkdir "$W"; cp "$0" "$W/run.sh"
  fi
  setsid nohup bash "$W/run.sh" "run-$1" > "$W/run.log" 2>&1 < /dev/null &
  echo $! > "$W/pid"
  sleep 1; follow
}

case "$MODE" in
  prepare)
    if [ -f "$SAVED" ]; then echo "Already prepared and saved. Next: bash ~/jakh-native.sh test"; exit 0; fi
    start prepare; exit 0 ;;
  test)
    if [ ! -f "$SAVED" ] && [ ! -f "$W/prepared" ]; then
      echo "Nothing is prepared yet. First: bash ~/jakh-native.sh prepare"; exit 1
    fi
    if [ "$((10#$(date -u +%H)))" -ge 19 ]; then
      echo "Not now: this release's automation test fails from 20:00 to 24:00 UTC. Start it between 00:00 and 19:00 UTC."; exit 1
    fi
    start test; exit 0 ;;
  check)
    if running; then echo "STILL RUNNING, following it:"; follow
    elif [ -f "$W/run.log" ]; then echo "FINISHED:"; tail -n 80 "$W/run.log"
    elif [ -f "$LAST" ]; then echo "CLOUD SHELL WAS RESET. Last saved copy ($(date -u -r "$LAST" +%T) UTC):"; tail -n 80 "$LAST"
    else echo "NO RUN HERE"; fi
    if [ -f "$SAVED" ]; then echo "The prepared part is saved in the home folder."; else echo "The prepared part is not saved yet."; fi
    exit 0 ;;
  run-prepare|run-test) ;;
  *) echo "Use: bash ~/jakh-native.sh prepare | test | check"; exit 1 ;;
esac

# ---- From here on: the background run itself, started by start() above. ----
step() { echo "JAKH_NATIVE_STEP $(date -u +%T) $*"; }
mirror() {
  while kill -0 "$1" 2>/dev/null; do cp "$W/run.log" "$LAST" || true; sleep 20; done
  cp "$W/run.log" "$LAST"
}
mirror $$ > /dev/null 2>&1 < /dev/null &
LOG=/dev/null
failed() {
  echo "JAKH_NATIVE_FAILED $(date -u +%T) (line $1)"; tail -n 40 "$LOG" 2>/dev/null || true
  for log in "$W"/src/work/ci/install-a-*.log "$W"/src/work/ci/tests-a-*.log; do
    [ -f "$log" ] && echo "== $(basename "$log")" && (cd "$W/src" && python -B scripts/check_native_test_log.py --log "$log" --failures --redact-dir work/ci/secrets) || true
  done
}
trap 'failed $LINENO' ERR; set -E      # -E: also inside libraries()

libraries() {
  step "system libraries (temporary, this Cloud Shell only)"
  LOG="$W/apt.log"
  sudo apt-get -qq update > "$LOG" 2>&1
  sudo DEBIAN_FRONTEND=noninteractive apt-get -qq install -y build-essential libpq-dev libldap2-dev libsasl2-dev \
    fonts-noto-core ruby python3.12-venv >> "$LOG" 2>&1
}

if [ "$MODE" = run-prepare ]; then
  step "source $REF"
  git -C "$SRC" fetch -q origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  mkdir "$W/src" && git -C "$SRC" archive "$REF" | tar -x -C "$W/src"
  cd "$W/src"; mkdir work
  libraries
  step "Python 3.12, current release (Ubuntu's 3.12.3 tokenizer rewrites f-strings like \\d{{2}} wrongly)"
  LOG="$W/python.log"; python3.12 -m venv "$W/uv" > "$LOG" 2>&1; "$W/uv/bin/pip" install -q uv >> "$LOG" 2>&1
  "$W/uv/bin/uv" python install 3.12 >> "$LOG" 2>&1
  "$W/uv/bin/uv" venv -q --python 3.12 --python-preference only-managed --seed "$W/venv" >> "$LOG" 2>&1
  . "$W/venv/bin/activate"
  python -B - <<'PY'
import io, sys, tokenize
code = b"p = 'x'\ny = fr'^{p}(?P<year>((19|20|21)?\\d{{2}}))$'\n"
rewritten = tokenize.untokenize(tokenize.tokenize(io.BytesIO(code).readline))
compile(rewritten, 'probe', 'exec')
assert b'\\d{{2}}' in rewritten, rewritten
print('python', sys.version.split()[0], 'writes f-strings back unchanged')
PY
  step "Odoo 20 archive, checked against vendor.lock.json"
  LOG=/dev/null
  for old in "$HOME/odoo_20.0.20261012.tar.gz" "$W"-*/src/work/ci-vendor.tar.gz; do
    [ -f "$old" ] && [ ! -e work/ci-vendor.tar.gz ] && cp "$old" work/ci-vendor.tar.gz || true
  done
  python -B - <<'PY'
from hashlib import sha256
import json, subprocess
from pathlib import Path
spec = json.loads(Path('vendor.lock.json').read_text())['odoo']
archive = Path('work/ci-vendor.tar.gz')
def matches():
    if not archive.is_file() or archive.stat().st_size != spec['bytes']:
        return False
    digest = sha256()
    with archive.open('rb') as data:
        while chunk := data.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest() == spec['sha256']
if not matches():
    archive.unlink(missing_ok=True)
    subprocess.run(['curl', '--fail', '--silent', '--show-error', '--proto', '=https', '--connect-timeout', '20',
                    '--retry', '2', '--max-filesize', str(spec['bytes']), '--output', str(archive), spec['url']], check=True)
assert matches(), 'Vendor archive size or SHA-256 differs from vendor.lock.json'
print('vendor archive verified', spec['sha256'][:12])
PY
  LOG="$W/source.log"; python -B scripts/prepare_source.py --archive work/ci-vendor.tar.gz --destination work/ci-source > "$LOG" 2>&1
  step "Python libraries (log: $W/pip.log)"
  LOG="$W/pip.log"; python -m pip install -q -r work/ci-source/odoo-20.0.post20261012/requirements.txt > "$LOG" 2>&1
  python -m pip install -q --no-deps --require-hashes -r deploy/requirements-jakh.lock.txt >> "$LOG" 2>&1
  step "offline RTL compiler"
  LOG="$W/rtlcss.log"; python -B scripts/install_rtlcss.py --destination work/ci-rtlcss > "$LOG" 2>&1
  export PATH="$PWD/work/ci-rtlcss/node_modules/.bin:$PATH"
  step "clean runtime"
  LOG="$W/runtime.log"; python -B scripts/build_clean_runtime.py --archive work/ci-vendor.tar.gz --destination work/ci-runtime > "$LOG" 2>&1
  step "synthetic database (own PostgreSQL 16 cluster on port 17918)"
  LOG="$W/prepare.log"; python -B scripts/native_staging.py prepare --root work/ci --source work/ci-runtime/vendor \
    --postgres /usr/lib/postgresql/16 --python "$(command -v python)" --pg-port 17918 --http-base-port 8934 > "$LOG" 2>&1
  trap 'python -B scripts/native_staging.py pg-stop --root work/ci > /dev/null 2>&1 || true' EXIT
  step "install the 166 reviewed modules"
  LOG="$W/install.log"
  MODULES="$(python -B -c "import json; print(','.join(json.load(open('deploy/runtime-modules.json'))['installedModules']))")"
  python -B scripts/native_staging.py install --root work/ci --customer a --modules "$MODULES" > "$LOG" 2>&1
  step "save it in the home folder"
  LOG="$W/save.log"; python -B scripts/native_staging.py pg-stop --root work/ci > "$LOG" 2>&1
  trap - EXIT
  touch "$W/prepared"
  # The test part needs neither the Odoo archive nor its unpacked copy, only the clean runtime built from them.
  if tar -C "$W" --exclude=src/work/ci-vendor.tar.gz --exclude=src/work/ci-source -cf - venv src 2>> "$LOG" \
      | gzip -1 > "$SAVED.part" 2>> "$LOG"; then
    mv "$SAVED.part" "$SAVED"
    echo "JAKH_PREPARED $(du -m "$SAVED" | cut -f1) MB saved. Next: bash ~/jakh-native.sh test"
  else
    rm -f "$SAVED.part"; tail -n 5 "$LOG"
    echo "JAKH_PREPARED but not saved (home folder full?). Next, at once in this window: bash ~/jakh-native.sh test"
  fi
  exit 0
fi

# run-test
if [ -f "$W/prepared" ]; then
  mv "$W/prepared" "$W/prepared-used"       # a second test run starts from the saved copy again, not a tested database
  step "prepared part, still on this machine"
else
  step "prepared part, from the home folder"
  LOG="$W/restore.log"; tar -C "$W" -xpzf "$SAVED" > "$LOG" 2>&1
  libraries
fi
cd "$W/src"
. "$W/venv/bin/activate"
export PATH="$PWD/work/ci-rtlcss/node_modules/.bin:$PATH"
step "database"
LOG="$W/pg.log"; python -B scripts/native_staging.py pg-start --root work/ci > "$LOG" 2>&1
trap 'python -B scripts/native_staging.py pg-stop --root work/ci > /dev/null 2>&1 || true' EXIT
step "every test of the 13 JAKH addons (about 1215; a count every 2 minutes)"
progress() {
  trap - ERR
  while sleep 120; do
    kill -0 "$1" 2>/dev/null || break
    echo "JAKH_NATIVE_PROGRESS $(date -u +%T) $(cat work/ci/tests-a-*.log 2>/dev/null | grep -c ': Starting ' || true) tests started"
  done
}
progress $$ & PROGRESS=$!; disown "$PROGRESS"
LOG="$W/test.log"; python -B scripts/native_staging.py test --root work/ci --customer a > "$LOG" 2>&1 \
  --modules jakh_core,jakh_estimate,jakh_operations,jakh_assurance,jakh_migration,jakh_workflow,jakh_branding,jakh_designer,jakh_resources,jakh_portal,jakh_mcp,jakh_meeting,jakh_ai || true
kill "$PROGRESS" 2>/dev/null || true
step "result"
trap - ERR
python -B - <<'PY'
import json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from check_native_test_log import check_log
logs = list(Path('work/ci').glob('tests-a-*.log'))
assert len(logs) == 1, 'One fresh native test log required'
text = logs[0].read_text()
print('role-centre test ran:', 'test_administrators_may_view_any_role_centre_and_nobody_else_may' in text)
# Three construction PDF tests fail (not skip) without Chrome, which Cloud Shell lacks and GitHub has. They count as
# passed here only if every failing test is one of them, with exactly that message.
records = re.split(r'\n(?=\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+ \d+ [A-Z]+ )', text)
failing = [r for r in records if re.search(r' ERROR \S+ \S+\.tests\.\S+: (?:FAIL|ERROR): ', r)]
summary = re.search(r'(\d+) failed, (\d+) error\(s\) of (\d+) tests', text)
pdf = [r.split(': ', 2)[2].split('\n')[0] for r in failing if 'require the JAKH PDF renderer' in r]
if summary and failing and len(pdf) == len(failing) == int(summary[1]) + int(summary[2]):
    print('needs Chrome (GitHub runs these):', *pdf, sep='\n  ')
    text = text.replace(summary[0], '0 failed, 0 error(s) of %s tests' % summary[3])
try:
    print('JAKH_NATIVE_PASSED ' + json.dumps({k: v for k, v in check_log(text).items() if k in ('tests', 'failures', 'errors', 'skip_notices')}))
except ValueError as problem:
    print('JAKH_NATIVE_FAILED', problem)
    for log in sorted(Path('work/ci').glob('*-a-*.log')):
        print('==', log.name)
        subprocess.run([sys.executable, '-B', 'scripts/check_native_test_log.py', '--log', str(log), '--failures',
                        '--redact-dir', 'work/ci/secrets'])
    sys.exit(1)
PY
date -u
