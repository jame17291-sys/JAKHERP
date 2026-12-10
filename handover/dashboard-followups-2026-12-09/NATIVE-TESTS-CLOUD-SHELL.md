# Native Odoo tests in Cloud Shell (when GitHub Actions cannot run)

**Use these two parts (10 December).** Runs of the one-piece command below started at 09:39 and 10:25 UTC both stopped
39 and a half minutes later, in the last minutes of the tests. Google's limits page says "Non-interactive sessions are
ended automatically after 40 minutes" (<https://docs.cloud.google.com/shell/docs/quotas-limits>), and a whole run takes
38 to 40. `native-tests.sh` does the same steps and the same result check in two parts, each well inside 40 minutes;
the first is saved in the home folder, which survives a reset.

Part 1, about 17 minutes, until `JAKH_PREPARED … saved`:

```bash
git -C ~/jakh-publish-dcwaWA/source fetch -q origin main && git -C ~/jakh-publish-dcwaWA/source show FETCH_HEAD:handover/dashboard-followups-2026-12-09/native-tests.sh > ~/jakh-native.sh && echo "a323771dd2400b0a8eb75804737e8522e9f4278c888ec559af74b4ecfbae608e  $HOME/jakh-native.sh" | sha256sum -c && bash ~/jakh-native.sh prepare
```

Part 2, about 30 minutes, in a new Cloud Shell tab (close the first one), started between 00:00 and 19:00 UTC. If it is
lost, run only this part again:

```bash
bash ~/jakh-native.sh test
```

Where it is, at any time (read-only): `bash ~/jakh-native.sh check`.

Good: `JAKH_NATIVE_PASSED {"tests": 1215, …}` with only the three construction PDF tests under "needs Chrome". After
that, `~/jakh-native.sh` and `~/jakh-native-prepared-a99567f9.tar.gz` can go.

## The one-piece command, and what happened before

On 9 December 2026 GitHub refused every job of the run for `c9123435` ("recent account payments have failed or your
spending limit needs to be increased"), so the native tests did not run there. This command does what GitHub's
`native-regression` job does, in Cloud Shell's temporary disk (`/tmp`, wiped when Cloud Shell restarts; the 5 GB home
folder is not used except to read the release source):

- the exact source of `a99567f9`, the dashboard follow-ups release files (source `32be5ddc`),
  taken from `~/jakh-publish-dcwaWA/source`;
- the pinned Odoo 20 archive, checked against `vendor.lock.json` (size and SHA-256), reused from `~/` if it is there;
- a private Python 3.12 environment, the reviewed libraries, the offline RTL compiler and the clean runtime;
- a new synthetic database on its own PostgreSQL 16 cluster, the 166 reviewed modules installed, then every test of
  the 13 JAKH addons, and the same completeness check as GitHub (at least 520 tests, no failures or errors, every addon
  loaded and every test package started).

Not covered: the PDF rendering tests need Chrome, which Cloud Shell lacks; GitHub runs them. Most skip themselves;
three construction PDF tests fail instead, and the result lists them under "needs Chrome" and passes only if they are
the only failures. Nothing touches the
VM, the demo, the bucket or any customer data. About 40–60 minutes; start it between 00:00 and 19:00 UTC (third
try below). Keep the Cloud Shell tab open; if it disconnects,
the run carries on, and the last command below shows how it ended.

```bash
! pgrep -f /tmp/jakh-native/run.sh > /dev/null && { [ ! -e /tmp/jakh-native ] || mv /tmp/jakh-native "/tmp/jakh-native-$(date -u +%H%M%S)"; } && mkdir /tmp/jakh-native && cat > /tmp/jakh-native/run.sh <<'RUN' && (setsid nohup bash /tmp/jakh-native/run.sh > /tmp/jakh-native/run.log 2>&1 < /dev/null & echo $! > /tmp/jakh-native/pid) && sleep 1 && tail -n +1 -f --pid="$(cat /tmp/jakh-native/pid)" /tmp/jakh-native/run.log
set -euo pipefail
W=/tmp/jakh-native; REF=a99567f99a0b7468564303d322249e7d68cdfa1b; SRC="$HOME/jakh-publish-dcwaWA/source"
step() { echo "JAKH_NATIVE_STEP $(date -u +%T) $*"; }
LOG=/dev/null
failed() {
  echo "JAKH_NATIVE_FAILED $(date -u +%T) (line $1)"; tail -n 40 "$LOG" 2>/dev/null || true
  for log in "$W"/src/work/ci/install-a-*.log "$W"/src/work/ci/tests-a-*.log; do
    [ -f "$log" ] && echo "== $(basename "$log")" && (cd "$W/src" && python -B scripts/check_native_test_log.py --log "$log" --failures --redact-dir work/ci/secrets) || true
  done
}
trap 'failed $LINENO' ERR
step "source $REF"
git -C "$SRC" fetch -q origin main
git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
mkdir "$W/src" && git -C "$SRC" archive "$REF" | tar -x -C "$W/src"
cd "$W/src"; mkdir work
step "system libraries (temporary, this Cloud Shell only)"
LOG="$W/apt.log"; sudo apt-get -qq update > "$LOG" 2>&1
sudo DEBIAN_FRONTEND=noninteractive apt-get -qq install -y build-essential libpq-dev libldap2-dev libsasl2-dev \
  fonts-noto-core ruby python3.12-venv >> "$W/apt.log" 2>&1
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
for old in "$HOME/odoo_20.0.20261012.tar.gz" /tmp/jakh-native-*/src/work/ci-vendor.tar.gz; do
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
export JAKH_NATIVE_SOURCE="$PWD/work/ci-source/odoo-20.0.post20261012"
step "Python libraries (log: $W/pip.log)"
LOG="$W/pip.log"; python -m pip install -q -r "$JAKH_NATIVE_SOURCE/requirements.txt" > "$LOG" 2>&1
python -m pip install -q --no-deps --require-hashes -r deploy/requirements-jakh.lock.txt >> "$W/pip.log" 2>&1
step "offline RTL compiler"
LOG="$W/rtlcss.log"; python -B scripts/install_rtlcss.py --destination work/ci-rtlcss > "$LOG" 2>&1
export JAKH_RTLCSS="$PWD/work/ci-rtlcss/node_modules/.bin/rtlcss"; export PATH="$(dirname "$JAKH_RTLCSS"):$PATH"
step "clean runtime"
LOG="$W/runtime.log"; python -B scripts/build_clean_runtime.py --archive work/ci-vendor.tar.gz --destination work/ci-runtime > "$LOG" 2>&1
step "synthetic database (own PostgreSQL 16 cluster on port 17918)"
LOG="$W/prepare.log"; python -B scripts/native_staging.py prepare --root work/ci --source work/ci-runtime/vendor \
  --postgres /usr/lib/postgresql/16 --python "$(command -v python)" --pg-port 17918 --http-base-port 8934 > "$LOG" 2>&1
trap 'python -B scripts/native_staging.py pg-stop --root work/ci > /dev/null 2>&1 || true' EXIT
step "install the 166 reviewed modules"
LOG="$W/install.log"
python -B - <<'PY'
import json, subprocess, sys
from pathlib import Path
modules = ','.join(json.loads(Path('deploy/runtime-modules.json').read_text())['installedModules'])
subprocess.run([sys.executable, '-B', 'scripts/native_staging.py', 'install', '--root', 'work/ci', '--customer', 'a',
                '--modules', modules], check=True, stdout=open('/tmp/jakh-native/install.log', 'w'), stderr=subprocess.STDOUT)
PY
step "every test of the 13 JAKH addons"
LOG="$W/test.log"; python -B scripts/native_staging.py test --root work/ci --customer a > "$LOG" 2>&1 \
  --modules jakh_core,jakh_estimate,jakh_operations,jakh_assurance,jakh_migration,jakh_workflow,jakh_branding,jakh_designer,jakh_resources,jakh_portal,jakh_mcp,jakh_meeting,jakh_ai || true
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
RUN
```

Short form, the same command: it reads the block above from `f78497e6` (on GitHub), checks its SHA-256 and runs it.

```bash
git -C ~/jakh-publish-dcwaWA/source fetch -q origin main && git -C ~/jakh-publish-dcwaWA/source show f78497e6a5965eb5e539c3ed7d64d61cf7f49487:handover/dashboard-followups-2026-12-09/NATIVE-TESTS-CLOUD-SHELL.md | awk '/^! pgrep -f \/tmp\/jakh-native\/run.sh/{p=1} p{print} p && /^RUN$/{exit}' > /tmp/jakh-launch.sh && echo "4788c1df6da16b1863f87890c83e3091d60e8df03dcb43ec9e440a28489ad27b  /tmp/jakh-launch.sh" | sha256sum -c && bash /tmp/jakh-launch.sh
```

Good: `JAKH_NATIVE_STEP` lines with the time, `vendor archive verified 53b2b33a58b9`, then `role-centre test ran: True`
and `JAKH_NATIVE_PASSED {"tests": …, "failures": 0, "errors": 0, …}`. `JAKH_NATIVE_FAILED`, a `Traceback`, or the
output stopping without `JAKH_NATIVE_PASSED`: paste everything. A run still in progress makes the command do nothing
(use the check below); an earlier, finished run's folder is moved aside to `/tmp/jakh-native-<time>` and its verified
Odoo archive reused.

9 December, first try: stopped at "clean runtime" with `SyntaxError: f-string: single '}' is not allowed` in Odoo's
`account/models/sequence_mixin.py`. Cause: Ubuntu 24.04's Python 3.12.3 `tokenize.untokenize` writes f-strings with
doubled braces back wrongly (fixed in later 3.12 releases; the ERP image uses 3.12.14, GitHub the newest 3.12). The
command now installs a current 3.12 with `uv` in `/tmp` and checks that exact pattern first.

10 December, second try (`c9123435`): 1215 tests, 4 failed. Three were the construction PDF tests (no Chrome). One was
real: `TestRoleCentre.test_users_without_a_finance_designation_get_the_shared_overview_only`: the follow-ups had given
an administrator without a designation the leadership role centre by default, against that existing rule. Fixed: the
shared overview stays the default and the picker offers "Shared overview" plus every role centre.

9 December 23:15 UTC, third try (`a99567f9`): 1215 tests, 4 failed. The role-centre fix passed. Three failures were the
PDF tests; the result correctly refused to pass because the fourth was not:
`TestAutomationR44.test_conditions_on_linked_fields_and_assignees_from_the_record` (deadline 12 December, expected 11).
That R44 test, outside this release, compared the rule's deadline, set in its owner's zone (Asia/Dubai), with UTC's
date, so it failed whenever it ran between 20:00 and 24:00 UTC; this run reached it at 23:35. The test is fixed on
`main`. This command still tests the release's own source, `a99567f9`, which has the old test: **start it between
00:00 and 19:00 UTC.**

If Cloud Shell disconnected, or to see how it ended (read-only):

```bash
tail -n 40 /tmp/jakh-native/run.log; pgrep -f /tmp/jakh-native/run.sh > /dev/null && echo "still running" || echo "finished"
```

10 December, after midnight UTC: two starts were lost when the Cloud Shell tab closed and Cloud Shell gave a new
machine (empty `/tmp`). This start command is the short form plus a copy of the log in the home folder
(`~/jakh-native-last.log`, every 20 seconds and at the end), which survives a reset. `uptime -p` shows whether the
machine is new. Use Cloud Shell in its own tab (<https://shell.cloud.google.com>) and keep it open.

```bash
uptime -p; git -C ~/jakh-publish-dcwaWA/source fetch -q origin main && git -C ~/jakh-publish-dcwaWA/source show f78497e6a5965eb5e539c3ed7d64d61cf7f49487:handover/dashboard-followups-2026-12-09/NATIVE-TESTS-CLOUD-SHELL.md | awk '/^! pgrep -f \/tmp\/jakh-native\/run.sh/{p=1} p{print} p && /^RUN$/{exit}' > /tmp/jakh-launch.sh && echo "4788c1df6da16b1863f87890c83e3091d60e8df03dcb43ec9e440a28489ad27b  /tmp/jakh-launch.sh" | sha256sum -c && (setsid nohup bash -c 'sleep 15; P=$(cat /tmp/jakh-native/pid) || exit; while kill -0 "$P" 2>/dev/null; do cp /tmp/jakh-native/run.log "$HOME/jakh-native-last.log"; sleep 20; done; cp /tmp/jakh-native/run.log "$HOME/jakh-native-last.log"' > /dev/null 2>&1 < /dev/null &) && bash /tmp/jakh-launch.sh
```

Check (read-only): follows a run in progress, shows a finished one, or, after a reset, the last saved copy.

```bash
if [ -f /tmp/jakh-native/run.log ] && pgrep -f /tmp/jakh-native/run.sh > /dev/null; then echo "STILL RUNNING, following it:"; tail -n +1 -f --pid="$(cat /tmp/jakh-native/pid)" /tmp/jakh-native/run.log; elif [ -f /tmp/jakh-native/run.log ]; then echo "FINISHED:"; tail -n 80 /tmp/jakh-native/run.log; elif [ -f ~/jakh-native-last.log ]; then echo "CLOUD SHELL WAS RESET. Last saved copy ($(date -u -r ~/jakh-native-last.log +%T) UTC):"; tail -n 80 ~/jakh-native-last.log; else echo "NO RUN HERE"; fi
```

Afterwards `/tmp` is cleared when Cloud Shell restarts.
