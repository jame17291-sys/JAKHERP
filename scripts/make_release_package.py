"""Make a guarded demo ERP release package from Git, on top of the live release package.

    python3 -B scripts/make_release_package.py handover/<folder>/release.json

release.json (written by hand, beside the package) names the release and its parent:

    {"slug": "dashboard-followups", "date": "20261209", "title": "Role view, side menu order and touch grips",
     "label": "dashboard follow-ups", "source_commit": "<full SHA>",
     "parent_package": "handover/dashboard-box-order-2026-12-09", "parent_label": "dashboard-order",
     "notes": ["one line per change, for the controller's docstring"]}

and feature.py beside it holds the release's read-only check after the upgrade (run with `jakh_erp shell`; it may use
%(versions)s, must end with env.cr.rollback() and print '<PREFIX>_FEATURE {json}').

What it does, refusing at the first doubt:
- verifies the source commit against a fresh fetch of the canonical GitHub main branch;
- the live runtime is, for every addon file, what the runtime build makes from the parent package's source commit
  (each package ships every non-test addon change since its parent), so the files to ship are exactly the non-test
  addon files changed from that commit to source_commit: changed or added only (a removal or rename is refused);
- each shipped file is the Git blob at source_commit, Python rewritten as the runtime build does
  (scripts/build_framework_fork.py transform_python: odoo becomes jakh_erp); a replaced file's parent is the same
  build of the parent commit, and where the parent package shipped that file the two must be byte for byte equal;
- every module with a shipped file must have a new version in its manifest; those are the modules upgraded;
- it writes release-controls/ (payload/, payload.json, Dockerfile, .dockerignore, erp-overlay.py, erp-rollout.py)
  from scripts/release_templates/, which are the controller and overlay that ran the 9 December dashboard-order
  release with its release-specific values replaced (tests/test_release_package.py rebuilds that package from Git
  with this script and compares it), and RUNBOOK.md with the owner's commands and the files' SHA-256.
The server is not named here or in anything this writes (the repository is public). RUNBOOK.md reads it in Cloud
Shell from ~/.jakh-demo-release/server.env (deploy/release/server.env.example.sh shows the three lines, also used by
run_demo_release.sh), refuses when a value is missing or malformed, and passes the instance name to erp-rollout.py,
which runs only on the machine of that name.
Names follow the slug and date: release jakh-demo-<date>-<slug>, app jakh-demo-r47-<slug>-live, package folder
/opt/jakh-<slug>-<date>, state /var/lib/jakh-<slug>-<date>.
"""
import argparse
import ast
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tokenize

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = Path(__file__).resolve().parent / 'release_templates'
GITHUB_REPO = 'jame17291-sys/JAKHERP.git'
sys.path.insert(0, str(ROOT / 'scripts'))
from build_framework_fork import transform_python  # noqa: E402

ROOTS = ['api', 'exceptions', 'fields', 'http', 'models', 'tools']
WORDS = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'}
# The server, read in Cloud Shell from a private file that is never in Git (deploy/release/server.env.example.sh).
SERVER_ENV = '~/.jakh-demo-release/server.env'
SERVER = ('. ' + SERVER_ENV + ' && : "${JAKH_DEMO_VM:?}" "${JAKH_DEMO_ZONE:?}" "${JAKH_DEMO_PROJECT:?}" &&\n'
          '{ [[ "$JAKH_DEMO_VM" =~ ^[a-z_][a-z0-9_.-]*@[a-z][a-z0-9-]{0,62}$ ]] ||\n'
          '  { echo "JAKH_DEMO_VM in ' + SERVER_ENV + ' must be <account>@<instance>" >&2; false; }; } &&\n'
          '[ "$(hostname)" != "${JAKH_DEMO_VM#*@}" ] &&')
GCLOUD_SSH = 'gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT"'
MEDIA_LIST_SHA256 = 'aa84c515ec5af1f6ff163e57e114e0aafb3e6d98b7ad9cb579af65169d42f6d2'
MEDIA_LIST_HOME = '/var/lib/jakh-workspace-order-20261208/media-manifest-20261209.json'


def fail(message):
    raise SystemExit('make_release_package: ' + message)


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=True, capture_output=True).stdout


def verify_published_source(source):
    """Require the exact source commit to be reachable from GitHub main now."""
    try:
        remote = git('remote', 'get-url', 'origin').decode().strip()
        if remote.lower() not in {
            f'https://github.com/{GITHUB_REPO}'.lower(),
            f'git@github.com:{GITHUB_REPO}'.lower(),
            f'ssh://git@github.com/{GITHUB_REPO}'.lower(),
        }:
            fail('origin must point to github.com/' + GITHUB_REPO)
        # Keep this fetch's result independent of other fetches in the same checkout.
        remote_main = git('ls-remote', '--exit-code', remote, 'refs/heads/main').decode().split()[0]
        git('fetch', '--no-tags', '--no-write-fetch-head', remote, remote_main)
    except subprocess.CalledProcessError:
        fail('could not verify GitHub main; check repository access and retry')
    result = subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', source, remote_main])
    if result.returncode == 1:
        fail(f'source commit {source} is not on GitHub main; publish it before building the release')
    if result.returncode:
        fail('could not verify source ancestry; use a complete checkout and retry')


def runtime(path, data):
    """The runtime bytes of a source file, as the runtime build makes them."""
    if not path.endswith('.py'):
        return data
    # The rewrite's package roots only matter for "odoo." inside strings; refuse a file that has any.
    if [t for t in tokenize.tokenize(io.BytesIO(data).readline) if t.type == tokenize.STRING and 'odoo' in t.string]:
        fail(f'{path} has "odoo" inside a string; review how the runtime build rewrites it')
    return transform_python(data, path, ROOTS)[0]


def shown(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def joined(items):
    items = list(items)
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def literal_set(items):
    return '{' + ', '.join(repr(item) for item in sorted(items)) + '}' if items else 'set()'


def names(slug, date):
    return {'RELEASE': f'jakh-demo-{date}-{slug}', 'APP': f'jakh-demo-r47-{slug}-live',
            'STATE': f'/var/lib/jakh-{slug}-{date}', 'PACKAGE': f'/opt/jakh-{slug}-{date}',
            'CLONE': f'jakh-{slug}-rehearsal-db', 'CLONE_NET': f'jakh-{slug}-isolated',
            'TAG': f'jakh-demo:{slug}-{date}', 'PIN': f'jakh-demo:{slug}-parent-{date}',
            'PREFIX': 'JAKH_' + slug.upper().replace('-', '_'), 'SLUG': slug, 'UNIT': f'jakh-{slug}'}


def parent_facts(folder):
    """Release, source commit, payload digest and app of the parent package (made by hand or by this script)."""
    folder = ROOT / folder
    raw = (folder / 'release-controls/payload.json').read_bytes()
    payload = json.loads(raw)
    spec = folder / 'release.json'
    if spec.exists():
        parent = json.loads(spec.read_text())
        app = names(parent['slug'], parent['date'])['APP']
    else:
        found = re.findall(r"^r\.APP = '([^']+)'$", (folder / 'release-controls/erp-rollout.py').read_text(), re.M)
        if len(found) != 1:
            fail('cannot read the parent app from ' + str(folder))
        app = found[0]
    commit = payload['source_commit']
    equivalent = folder / 'source-equivalent.json'
    if equivalent.exists():
        commit = equivalent_commit(payload, json.loads(equivalent.read_text())['commit'])
    return {'release': payload['release'], 'commit': commit, 'source': sha256(raw).hexdigest(),
            'files': payload['files'], 'module_versions': payload['module_versions'], 'app': app}


def equivalent_commit(payload, commit):
    """A Git commit that builds the parent package's runtime exactly, for a parent whose own source commit is not in
    Git (the 10 December role-centre fix: its commit was never pushed, its source was recovered from the payload).

    Refused unless: the commit is a full SHA in Git; the parent payload's own parent commit is in Git and an ancestor;
    the non-test addon files changed between those two commits are exactly the payload's files, each changed or added
    as the payload says; each builds byte for byte to the payload's sha256; and every upgraded module's manifest has
    the payload's new version. The runtime of the parent's parent is that commit's build (its own package checked it),
    so the live runtime is then exactly this commit's build for every addon file."""
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or git('rev-parse', commit + '^{commit}').decode().strip() != commit:
        fail('source-equivalent.json needs a full commit SHA that is in Git')
    base = payload['parent_commit']
    if subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', base, commit]).returncode:
        fail(f'the equivalent commit does not contain the parent package\'s own parent {base}')
    changes = {}
    for line in git('diff', '--name-status', '--no-renames', base, commit, '--', 'addons').decode().splitlines():
        status, path = line.split('\t')
        if '/tests/' not in path:
            changes[path] = status
    expected = {path: 'A' if entry['parent_sha256'] is None else 'M' for path, entry in payload['files'].items()}
    if changes != expected:
        fail(f'the equivalent commit changes {sorted(changes.items())} since {base}, the package {sorted(expected.items())}')
    for path, entry in payload['files'].items():
        if sha256(runtime(path, git('show', f'{commit}:{path}'))).hexdigest() != entry['sha256']:
            fail(f'{path}: the equivalent commit does not build the file the parent package shipped')
    for module, (_old, new) in payload['module_versions'].items():
        version = ast.literal_eval(git('show', f'{commit}:addons/{module}/__manifest__.py').decode())['version']
        if version != new:
            fail(f'{module}: the equivalent commit has version {version}, the package {new}')
    return commit


def render(template, values):
    text = (TEMPLATES / template).read_text()
    for key, value in values.items():
        text = text.replace('@@' + key + '@@', value)
    left = re.findall(r'@@[A-Z_]+@@', text)
    if left:
        fail(f'{template}: no value for {sorted(set(left))}')
    return text


def build(spec_path, out=None):
    spec_path = Path(spec_path).resolve()
    spec = json.loads(spec_path.read_text())
    for key in ('slug', 'date', 'title', 'label', 'source_commit', 'parent_package', 'parent_label'):
        if not isinstance(spec.get(key), str) or not spec[key]:
            fail('release.json needs ' + key)
    if not re.fullmatch(r'[a-z][a-z0-9]*(-[a-z0-9]+)*', spec['slug']) or not re.fullmatch(r'20\d{6}', spec['date']):
        fail('slug must be lower-case words joined by hyphens and date YYYYMMDD')
    n = names(spec['slug'], spec['date'])
    parent = parent_facts(spec['parent_package'])
    source = git('rev-parse', spec['source_commit'] + '^{commit}').decode().strip()
    if source != spec['source_commit']:
        fail('source_commit must be a full commit SHA')
    verify_published_source(source)
    if subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', parent['commit'], source]).returncode:
        fail('the source commit does not contain the parent release')

    # The files to ship: every non-test addon change since the parent's source commit.
    changes = [line.split('\t') for line in git('diff', '--name-status', '--no-renames', parent['commit'], source,
                                                '--', 'addons').decode().splitlines()]
    if any(status not in ('A', 'M') for status, *_ in changes):
        fail('removed or renamed addon files cannot be shipped by an overlay: ' + str([c for c in changes if c[0] not in 'AM']))
    tests = sorted(path for _status, path in changes if '/tests/' in path)
    shipped = sorted(path for _status, path in changes if '/tests/' not in path)
    added = sorted(path for status, path in changes if status == 'A' and '/tests/' not in path)
    if not shipped:
        fail('nothing to ship')
    for path in shipped:
        if not re.fullmatch(r'addons/jakh_[a-z_]+/[A-Za-z0-9_./-]+', path) or '..' in path:
            fail('unexpected path ' + path)

    modules = sorted({path.split('/')[1] for path in shipped})
    versions = {}
    for module in modules:
        manifest = f'addons/{module}/__manifest__.py'
        old = ast.literal_eval(git('show', f"{parent['commit']}:{manifest}").decode())['version']
        new = ast.literal_eval(git('show', f'{source}:{manifest}').decode())['version']
        if old == new:
            fail(f'{module} ships changed files but its version is still {old}')
        versions[module] = [old, new]

    controls = Path(out).resolve() if out else spec_path.parent / 'release-controls'
    if controls.exists():
        shutil.rmtree(controls)
    (controls / 'payload').mkdir(parents=True)
    entries = {}
    for path in shipped:
        before = None if path in added else runtime(path, git('show', f"{parent['commit']}:{path}"))
        after = runtime(path, git('show', f'{source}:{path}'))
        if path in parent['files'] and sha256(before).hexdigest() != parent['files'][path]['sha256']:
            fail(f'{path}: the parent commit does not build the file the parent package shipped')
        if path.endswith('.py'):
            compile(after, path, 'exec')
        digest = sha256(after).hexdigest()
        (controls / 'payload' / (digest + Path(path).suffix)).write_bytes(after)
        entries[path] = {'parent_sha256': before and sha256(before).hexdigest(), 'sha256': digest, 'bytes': len(after)}
    document = {'release': n['RELEASE'], 'parent_release': parent['release'], 'parent_commit': parent['commit'],
                'source_commit': source, 'module_versions': versions, 'files': entries,
                'test_files_not_shipped': tests, 'build_metadata_not_shipped': []}
    (controls / 'payload.json').write_text(json.dumps(document, indent=1, sort_keys=True) + '\n')

    feature = (spec_path.parent / spec.get('feature_file', 'feature.py')).read_text()
    if "print('%s_FEATURE " % n['PREFIX'] not in feature or '%(versions)s' not in feature or 'env.cr.rollback()' not in feature:
        fail(f"feature.py must use %(versions)s, roll back and print '{n['PREFIX']}_FEATURE ...'")
    replaced = len(shipped) - len(added)
    file_words = f"{replaced} file{'s' if replaced != 1 else ''} this release replaces {'are' if replaced != 1 else 'is'}"
    values = dict(n, PARENT_APP=parent['app'], PARENT_RELEASE=parent['release'], PARENT_SOURCE=parent['source'],
                  PARENT_LABEL=spec['parent_label'], PARENT_PACKAGE=spec['parent_package'], FEATURE=feature,
                  MODULE_WORDS=joined(modules), FILE_COUNT=str(len(shipped)), MODULE_SET=literal_set(modules),
                  ADDED=literal_set(added), MODULE_PREFIXES=repr(tuple(f'addons/{module}/' for module in modules)),
                  VERSION_WORDS=f"{WORDS.get(len(modules), len(modules))} module version{'s' if len(modules) > 1 else ''} is",
                  ADDED_WORDS=(f"exactly the {WORDS.get(len(added), len(added))} added file{'s' if len(added) > 1 else ''}"
                               if added else 'this release adds no file'),
                  PARENT_RUNTIME_DOC=(f'The {file_words} exactly the reviewed live parent'
                                      f" file{'s' if replaced != 1 else ''}"
                                      + (f'; the {len(added)} it adds are absent.' if added else '.')),
                  OVERLAY_INDENT=' ' * len(f"print('{n['PREFIX']}_OVERLAY ' + json.dumps(" ))
    notes = ''.join(f'- {line}\n' for line in spec.get('notes', []))
    upgrade = joined(f'{module} {old} -> {new}' for module, (old, new) in versions.items())
    values['DOCSTRING'] = (
        f"{spec['title']}, for the JAKH public demo: rehearsal, backed-up promotion, rollback.\n\n"
        f"Made by scripts/make_release_package.py from {shown(spec_path)} on top of {parent['release']}\n"
        f"({spec['parent_label']}; the reviewed controller /opt/jakh-designer-renderer-20261125/rollout.py, the same reset\n"
        "helpers, parent checks, PDF service and media mount as every release since 26 November). The image writes the\n"
        f"{len(shipped)} runtime files of payload.json ({replaced} replaced, {len(added)} added); the upgrade ({upgrade}) runs\n"
        "first on an isolated copy, then on the live database after a checked rollback copy; the read-only snapshot\n"
        "before and after each upgrade must be identical apart from those versions, and feature.py must pass.\n"
        + (f'\nChanges:\n{notes}' if notes else '') +
        "\nSteps, as root on the VM: inspect (read-only), then rehearse (inspect, off-server backup with a restore\n"
        "check, rehearsal on an isolated copy), then promote; backup and prepare also run alone. Each prints\n"
        f"timestamped {n['PREFIX']}_STEP lines as it goes.\n"
        f"'rollback' returns to the kept {spec['parent_label']} app and the pre-upgrade database after a promotion.\n")
    overlay_doc = (f"{spec['title']}: the image overlay of {n['RELEASE']}.\n\n"
                   "Runs inside the image build (Dockerfile beside this file). Writes exactly the runtime files listed in\n"
                   "payload.json from the reviewed copies under payload/ (named by SHA-256); each file it replaces must\n"
                   "still be byte for byte its reviewed parent and each added file must not exist yet. It refuses unless the\n"
                   f"runtime is {parent['release']} (its receipt names that release's payload digest) and the modules are\n"
                   "at their live versions. Made by scripts/make_release_package.py.\n")
    (controls / 'erp-rollout.py').write_text(render('erp-rollout.py.txt', values))
    (controls / 'erp-overlay.py').write_text(render('erp-overlay.py.txt', dict(values, DOCSTRING=overlay_doc)))
    (controls / 'Dockerfile').write_text(render('Dockerfile.txt', values))
    (controls / '.dockerignore').write_text((TEMPLATES / '.dockerignore').read_text())
    for name in ('erp-rollout.py', 'erp-overlay.py'):
        compile((controls / name).read_text(), name, 'exec')
    return {'controls': controls, 'names': n, 'parent': parent, 'spec': spec, 'versions': versions,
            'shipped': shipped, 'added': added, 'tests': tests}


def runbook(result, ref):
    """The owner's Cloud Shell commands: send and rehearse (one run, the live demo unchanged), go live, roll back."""
    n, spec, parent = result['names'], result['spec'], result['parent']
    controls = result['controls']
    folder = controls.parent.relative_to(ROOT).as_posix()
    hashes = '\n'.join(f'      "{sha256((controls / name).read_bytes()).hexdigest()}  {name}" \\'
                       for name in ('.dockerignore', 'Dockerfile', 'erp-overlay.py', 'erp-rollout.py', 'payload.json'))
    ssh = f'{SERVER}\n{GCLOUD_SSH} --command'
    def follow(command, unit):
        # Starts the step as its own service (it carries on if Cloud Shell disconnects) and prints its new log lines
        # every 5 seconds until it ends; nothing is left running. The instance name comes from Cloud Shell (the remote
        # command is in single quotes, closed around it); erp-rollout.py refuses any other machine.
        return (f"    U={unit}; T=$(date -u \"+%F %T\"); N=0\n"
                f"    sudo systemd-run --unit=$U --collect --working-directory={n['PACKAGE']} \\\n"
                "      --setenv=JAKH_DEMO_INSTANCE='\"${JAKH_DEMO_VM#*@}\"' \\\n"
                f"      /usr/bin/python3 -B erp-rollout.py {command}\n"
                "    while :; do\n"
                "      sleep 5; S=$(systemctl is-active $U)\n"
                "      L=$(sudo journalctl -u $U --since \"$T\" -o cat --no-pager -q | wc -l)\n"
                "      [ \"$L\" -gt \"$N\" ] && sudo journalctl -u $U --since \"$T\" -o cat --no-pager -q | tail -n +$((N+1)) | head -n $((L-N))\n"
                "      N=$L\n"
                "      case \"$S\" in active|activating|deactivating|reloading) ;; *) break;; esac\n"
                "    done; date -u\n")
    upgrade = ', '.join(f'`{module}` {old} → {new}' for module, (old, new) in result['versions'].items())
    return f"""# Owner runbook — {spec['title']}

Made by `scripts/make_release_package.py` from `{folder}/release.json`. Release `{n['RELEASE']}` (app `{n['APP']}`) on
top of the live `{parent['release']}` (app `{parent['app']}`, kept for rollback). Release files: commit `{ref}`.
Source commit: `{spec['source_commit']}`. Step 1 checks both commits against GitHub `main` before upload.
Upgrades {upgrade}. {len(result['shipped'])} files ({len(result['added'])} added); not shipped: {', '.join(f'`{t}`' for t in result['tests']) or 'none'}.

**Before Step 1:** the GitHub checks for the release-files commit must be green, the native Odoo tests
(`native-regression`) included: <https://github.com/jame17291-sys/JAKHERP/commit/{ref}/checks>. Claude checks this
and says so; do not run Step 1 on a red or unfinished run.

Run in Cloud Shell, outside 20:30–22:45 UTC (nightly reset) and not on Sunday 05:30–06:30 UTC (weekly clean-up).
Each command first reads the server from `{SERVER_ENV}`, which stays in Cloud Shell and never in Git
(`JAKH_DEMO_VM=<account>@<instance>`, `JAKH_DEMO_ZONE=<zone>`, `JAKH_DEMO_PROJECT=<project>`; see
`deploy/release/server.env.example.sh`), and stops if it is missing. Each command shows its progress live (`{n['PREFIX']}_STEP` lines with the UTC time). If Cloud Shell disconnects, the
step carries on on the server: use the status command, never start it again.

**Once per Cloud Shell session (optional):** unlock your SSH key, so the commands below do not ask for its passphrase.

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/google_compute_engine
```

## Step 1 — send the release, check, back up and rehearse (about 25–45 minutes; the live demo is not changed)

```bash
{SERVER} (
  set -euo pipefail
  REF={ref}
  SOURCE={spec['source_commit']}
  SRC="$HOME/jakh-publish-dcwaWA/source"
  ORIGIN=$(git -C "$SRC" remote get-url origin)
  case "$(printf '%s' "$ORIGIN" | tr '[:upper:]' '[:lower:]')" in
    https://github.com/{GITHUB_REPO.lower()}|git@github.com:{GITHUB_REPO.lower()}|ssh://git@github.com/{GITHUB_REPO.lower()}) ;;
    *) echo 'Use a checkout of github.com/{GITHUB_REPO}.' >&2; exit 1 ;;
  esac
  MAIN=$(git -C "$SRC" ls-remote --exit-code "$ORIGIN" refs/heads/main | cut -f1)
  git -C "$SRC" fetch --no-tags --no-write-fetch-head "$ORIGIN" "$MAIN"
  for COMMIT in "$REF" "$SOURCE"; do
    git -C "$SRC" merge-base --is-ancestor "$COMMIT" "$MAIN" || {{
      echo "Release stopped: $COMMIT is not reachable from GitHub main." >&2
      exit 1
    }}
  done
  git -C "$SRC" archive --format=tar.gz "$REF:{folder}/release-controls" > "$HOME/{n['SLUG']}-{spec['date']}.tgz"
  {GCLOUD_SSH} --command '
    set -e
    cat > /tmp/{n['SLUG']}-{spec['date']}.tgz
    D={n['PACKAGE']}
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/{n['SLUG']}-{spec['date']}.tgz -C $D
    printf "%s\\n" \\
{hashes}
      | sudo sh -c "cd $D && sha256sum -c"
    S={n['STATE']}
    sudo install -d -m 700 $S
    sudo test -e $S/media-manifest-20261209.json || sudo install -m 600 {MEDIA_LIST_HOME} $S/
    echo "{MEDIA_LIST_SHA256}  $S/media-manifest-20261209.json" | sudo sha256sum -c
    set +e
{follow('rehearse', n['UNIT'] + '-rehearse')}  ' < "$HOME/{n['SLUG']}-{spec['date']}.tgz"
)
```

Good: six `: OK` lines, then `{n['PREFIX']}_PREFLIGHT`, `{n['PREFIX']}_BACKUP_VERIFIED` and `{n['PREFIX']}_REHEARSAL`
lines, with `"unchanged": {{...}}`, and no `Traceback`. Anything else: nothing live has changed; paste the output.

## Step 2 — go live (about 10–15 minutes; the demo is unavailable for about 5–10 of them)

```bash
{ssh} '
{follow('promote', n['UNIT'] + '-promote')}  '
```

Good: `{n['PREFIX']}_LIVE {{"release": "{n['RELEASE']}", "app": "{n['APP']}", "pdf_service": {{"ok": true, "browser": true}}, ...}}`.
If a check fails it puts back the database and restarts `{parent['app']}` by itself; paste the output.

## Only if needed — return to the previous version (about 5 minutes)

```bash
{ssh} '
{follow('rollback', n['UNIT'] + '-rollback')}  '
```

It puts back the database copy taken just before the upgrade and restarts `{parent['app']}`. Anything entered on the
demo after Step 2 is lost (the nightly reset would replace it anyway).

## Status, if Cloud Shell disconnected (read-only)

```bash
{ssh} '
    systemctl list-units --all --no-legend "{n['UNIT']}-*"
    sudo journalctl -u "{n['UNIT']}-*" --no-pager -n 30 -o cat; date -u
  '
```
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('spec', help='handover/<folder>/release.json')
    parser.add_argument('--ref', help='the commit that will hold these release files (for RUNBOOK.md); '
                                      'run again with it after committing')
    args = parser.parse_args()
    result = build(args.spec)
    (result['controls'].parent / 'RUNBOOK.md').write_text(runbook(result, args.ref or 'COMMIT-THESE-FILES-THEN-RERUN-WITH---ref'))
    hashes = {name: sha256((result['controls'] / name).read_bytes()).hexdigest()
              for name in ('.dockerignore', 'Dockerfile', 'erp-overlay.py', 'erp-rollout.py', 'payload.json')}
    print(json.dumps({'release': result['names']['RELEASE'], 'shipped': len(result['shipped']), 'added': result['added'],
                      'tests_not_shipped': result['tests'], 'module_versions': result['versions'], 'sha256': hashes},
                     indent=1))


if __name__ == '__main__':
    main()
