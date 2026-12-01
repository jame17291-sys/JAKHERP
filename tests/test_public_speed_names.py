"""R39 carries the speed review, Arabic AI labels, PDF service code and permanent demo company names on the exact R38."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import update_public_demo_coverage as r31
import update_public_speed_names as release

UPDATER = 'deploy/release/update_public_speed_names.py'
TRANSPORT = 'deploy/release/run_public_speed_names.sh'
R38_SOURCE = '37d2e7b520b16fbd819258d19304c846a02e683b'
# Once committed, R39 is checked against its own release commit (the last one to change its
# controller), so later releases built in the same tree never alter its evidence.
R39_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER], cwd=ROOT, text=True).strip()
if R39_SOURCE and subprocess.run(['git', 'diff', '--quiet', R39_SOURCE, '--', UPDATER, TRANSPORT], cwd=ROOT).returncode:
    R39_SOURCE = ''  # The controller is being edited: check the working tree until it is committed.


def r39_bytes(path):
    if R39_SOURCE:
        return subprocess.check_output(['git', 'show', R39_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_speed_names as r
r.configure();m=r.R38.R37.R36.R35.R34.T.S.C.D.B.I.M;u=m.U;d=r.R38.R37.R36.R35.R34.T.S.C.D
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'d_tools':d.TOOL_FILES,
'versions':u.VERSIONS,'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'app_args':u.P.app_args.__module__+'.'+u.P.app_args.__name__,
'checks':u.AFTER_UPGRADE_CHECK,'compact':getattr(u.build_overlay,'compact_overlay',False)}))"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_speed_names as r
r.configure()
U=r.U()
work=Path(sys.argv[1])
U.BASE='sha256:'+'b'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(461 if args[-1]==U.BASE else 463).encode()
    if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64).encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
folder=work/'public-r39-live-0123456789ab';folder.mkdir()
U.build_overlay(Path('.').resolve(),folder,'c'*40)
print(json.dumps({'files':list(U.FILES),'tools':list(U.TOOL_FILES)}))
'''


class PublicSpeedNames(unittest.TestCase):
    def test_exact_r38_parent_and_minimal_delta(self):
        r = configured()
        self.assertEqual(subprocess.check_output(['git', 'log', '-1', '--format=%H', R38_SOURCE, '--',
                                                  'deploy/release/update_public_ai_checks.py'], cwd=ROOT, text=True).strip(), R38_SOURCE)
        self.assertEqual((r['parent'], r['image'], r['source'], r['directory'], r['release']),
                         ('jakh-demo-r38-live', 'sha256:e928ad9f2857c8296ddbf58215a64288055632b61823e4f47b726646675b1591',
                          R38_SOURCE, 'public-r38-live-69bfccb5b8a1', 'jakh-demo-20261115-r38'))
        self.assertEqual(r['rollback'], ['jakh-demo-r38-live'])
        self.assertEqual(r['select'], 'update_public_speed_names.select_parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r39-live', 'jakh-demo-20261115-r39', 'public-r39-live-', 'r39-control.tar.gz'))
        self.assertEqual(r['files'], list(release.FILES)); self.assertEqual(r['added'], [])
        self.assertEqual({k: v for k, v in r['versions'].items() if r['parent_versions'][k] != v}, release.VERSION_CHANGES)
        self.assertEqual(r['parent_versions']['jakh_ai'], '20.0.1.4.1')
        for name, version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r39_bytes('addons/' + name + '/__manifest__.py').decode())['version'], version)
        target = [R39_SOURCE] if R39_SOURCE else []
        paths = subprocess.check_output(['git', 'diff', '--name-only', R38_SOURCE, *target, '--', 'addons'], cwd=ROOT, text=True).splitlines()
        if not R39_SOURCE:
            paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p}, set(release.FILES), 'R39 ships every runtime change since R38, nothing else')
        for path in release.FILES:
            self.assertFalse(path.endswith('.csv') or '/migrations/' in path or '/security/' in path or '/views/' in path or '/data/' in path,
                             'R39 changes no view, access rule, data file or migration: ' + path)
        # The speed review, the Arabic labels and the PDF fix are byte-for-byte their reviewed commits.
        # The Arabic labels were reviewed as 05de186 on work/ai-arabic-labels-2026-11-15, which main
        # never merged; main carries them as its cherry-pick 4d8648d (same patch, same file bytes;
        # handover/speed-names-r39-2026-11-15/verification.json). Comparing with the commit on main
        # keeps this check independent of that side branch.
        for commit, files in (('3838e10', ('addons/jakh_ai/lib/provider.py', 'addons/jakh_core/models/dashboard.py',
                                           'addons/jakh_core/models/report_catalogue.py', 'addons/jakh_core/static/src/home.scss',
                                           'addons/jakh_designer/models/designer.py', 'addons/jakh_operations/models/role_centre.py',
                                           'addons/jakh_operations/static/src/project_workspace.scss')),
                              ('4d8648d', ('addons/jakh_ai/__manifest__.py', 'addons/jakh_ai/i18n/ar.po', 'addons/jakh_ai/lib/checks.py',
                                           'addons/jakh_ai/models/collect.py', 'addons/jakh_ai/models/review.py')),
                              ('a9fcf59', ('addons/jakh_operations/pdf_browser.py', 'addons/jakh_operations/pdf_service.py',
                                           'deploy/release/release.py', 'deploy/release/pdf_service_init.py'))):
            for path in files:
                with self.subTest(commit=commit, path=path):
                    self.assertEqual(r39_bytes(path), subprocess.check_output(['git', 'show', commit + ':' + path], cwd=ROOT))

    def test_builds_in_two_layers_with_the_names_tool(self):
        import compact_overlay
        self.assertIs(configured()['compact'], True)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            out = subprocess.check_output([sys.executable, '-B', '-c', BUILD, str(work)], cwd=ROOT, text=True)
            built = json.loads(out.strip().splitlines()[-1])
            dockerfile = (work / 'context/Dockerfile').read_text().splitlines()
            self.assertEqual(dockerfile[1:], ['USER root', 'COPY . /opt/jakh-overlay-stage/',
                                              'RUN python -B /opt/jakh-overlay-stage/compact_overlay_steps.py', 'USER 101:101'])
            _, steps = compact_overlay.parse((work / 'context/Dockerfile.per-file').read_text())
            self.assertEqual([s for s in steps if s[0] == 'copy' and s[2].startswith('/opt/jakh-runtime/')],
                             [['copy', n, '/opt/jakh-runtime/' + n, 101] for n in built['files']])
            self.assertEqual([s[1] for s in steps if s[0] == 'copy' and s[2].startswith('/opt/jakh/scripts/') and s[1].startswith('scripts/')],
                             built['tools'])
            self.assertEqual(built['tools'][-1], 'scripts/demo_company_names.py')

    def test_parent_selection_is_exact_then_checks_the_company_names(self):
        M = release.R38.R37.R36.R35.R34.T.S.C.D.B.I.M
        U = M.U
        with tempfile.TemporaryDirectory() as directory:
            facts_path = Path(directory) / 'facts.json'
            facts_path.write_text(json.dumps({'company_id': 1, 'company_name': 'My Company'}))
            app = {'Mounts': [{'Type': 'bind', 'Source': str(facts_path), 'Destination': '/run/control/facts.json'}]}
            db = {'Config': {'Env': ['POSTGRES_USER=jakh_owner', 'PATH=/bin']}}
            manifest = json.dumps({'scenario': 'jakh-sales-demo-v3', 'company_id': 2})

            def database(names):
                def sql(container, user, query):
                    self.assertEqual(user, 'jakh_owner')
                    if 'ir_config_parameter' in query:
                        return manifest
                    if 'main_company' in query:
                        return names['main']
                    return {'1': names['main'], '2': names['sales']}[re.search(r'id=(\d+)', query).group(1)]
                return sql

            cases = {
                ('My Company', 'JAKH Contracting LLC'): None,
                ('My Company', 'Sandstone Contracting LLC'): None,
                ('Sandstone Fit-Out LLC', 'JAKH Contracting LLC'): "rename it back to exactly 'My Company'",
                ('My Company', 'JAKH Demo Contracting LLC'): "accepts only 'JAKH Contracting LLC' or 'Sandstone Contracting LLC'",
            }
            for (main, sales), refusal in cases.items():
                with self.subTest(main=main, sales=sales), mock.patch.object(U.P, 'exists', return_value=True), \
                        mock.patch.object(U.R, 'inspect', side_effect=lambda name: db if name == U.R.DB else app), \
                        mock.patch.object(U.R, 'sql', side_effect=database({'main': main, 'sales': sales})), \
                        mock.patch.object(U.R, 'phase'), \
                        mock.patch.object(M, 'select_parent', return_value=('jakh-demo-r38-live', 'image', 'release', {})) as exact:
                    if refusal:
                        with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                            release.select_parent(Path(directory))
                    else:
                        self.assertEqual(release.select_parent(Path(directory))[0], 'jakh-demo-r38-live')
                    exact.assert_called_once()
            with mock.patch.object(U.P, 'exists', return_value=False), mock.patch.object(M, 'select_parent') as exact:
                with self.assertRaisesRegex(RuntimeError, 'Exact accepted R38 parent required'):
                    release.select_parent(Path(directory))
                exact.assert_not_called()

    def test_new_facts_follow_only_the_approved_rename(self):
        U = release.U()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for facts_name, database_name, outcome in (('My Company', 'Sandstone Fit-Out LLC', 'Sandstone Fit-Out LLC'),
                                                       ('My Company', 'My Company', 'My Company'),
                                                       ('JAKH Contracting LLC', 'Sandstone Contracting LLC', 'Sandstone Contracting LLC'),
                                                       ('My Company', 'Sandstone Contracting LLC', None),
                                                       ('My Company', 'Other LLC', None)):
                with self.subTest(facts=facts_name, database=database_name):
                    path = root / 'facts.json'
                    path.write_text(json.dumps({'company_id': 1, 'company_name': facts_name, 'currency': 'USD'}) + '\n')
                    with mock.patch.object(release, 'db_user', return_value='jakh_owner'), \
                            mock.patch.object(U.R, 'sql', return_value=database_name), mock.patch.object(release.os, 'chown'):
                        if outcome is None:
                            with self.assertRaisesRegex(RuntimeError, 'outside the approved demo company rename'):
                                release.write_new_facts_company(path)
                            self.assertEqual(json.loads(path.read_text())['company_name'], facts_name, 'refused: unchanged')
                        else:
                            record = release.write_new_facts_company(path)
                            facts = json.loads(path.read_text())
                            self.assertEqual((facts['company_name'], facts['currency'], record['changed']),
                                             (outcome, 'USD', facts_name != outcome))
                            if record['changed']:
                                self.assertEqual(oct(path.stat().st_mode & 0o777), '0o400', 'rewritten private and read-only')
                    path.chmod(0o600); path.unlink()
            # Only the new release's own facts are touched; the parent's are never rewritten.
            calls = []
            with mock.patch.object(release, '_PARENT_APP_ARGS', lambda *args: calls.append(args) or ['docker']), \
                    mock.patch.object(release, 'write_new_facts_company', return_value={'changed': True}) as rewrite, \
                    mock.patch.object(U.P, 'save') as save:
                release.app_args(root, root / 'serving.conf', root / 'parent-facts.json', 'data', 'net', '10.0.0.2', 'x', 0)
                rewrite.assert_not_called()
                release.app_args(root, root / 'serving.conf', root / 'facts.json', 'data', 'net', '10.0.0.2', 'x', 0)
                rewrite.assert_called_once_with(root / 'facts.json')
                save.assert_called_once()
            self.assertEqual(len(calls), 2)

    def test_inherited_gates_speed_check_and_names_step(self):
        r = configured()
        self.assertIs(r['enrich'], True)
        self.assertEqual(r['hook'], 'update_public_speed_names.enrich_demo')
        self.assertEqual(r['app_args'], 'update_public_speed_names.app_args')
        self.assertEqual(r['tools'], list(r31.TOOL_FILES) + ['scripts/demo_company_names.py'])
        self.assertEqual(r['d_tools'], r['tools'], 'the in-image tool verification expects the same list')
        checks = r['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R35_ACCEPTANCE_JSON:', 'R37_ACCEPTANCE_JSON:', 'R38_ACCEPTANCE_JSON:',
                     "('checks_only','provider_off')", 'Portal table cells still break inside words'):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        added = checks.split('R38_ACCEPTANCE_JSON:', 1)[1]
        for term in ("'jakh_core':'20.0.2.30.3'", "'jakh_ai':'20.0.1.4.2'", 'sql_log_count', 'r39_queries<r39_entries',
                     "get_translation('jakh_ai','ar_001'", 'def reap_orphans', 'os.killpg', "'speed_review':speed_review",
                     "'ai_review':ai_review", 'env.cr.rollback()'):
            self.assertIn(term, added)
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', 'commit'):
            self.assertNotIn(term, added.split('R39:', 1)[1])
        compile(added.split('\n', 1)[1], 'r39-check', 'exec')
        # The names step runs after the inherited replay, commits through the reviewed tool, then verifies read-only.
        source = Path(release.__file__).read_text()
        hook = source[source.index('def enrich_demo'):source.index('def configure')]
        self.assertLess(hook.index('C.enrich_demo('), hook.index('names.run(normal,commit=True)'))
        self.assertLess(hook.index('names.run(normal,commit=True)'), hook.index('names.verify(normal)'))
        self.assertIn('env.cr.rollback()', hook.split('names.verify(normal)', 1)[1])

    def test_composed_acceptance_expects_the_versions_r39_installs(self):
        """Run every module-version statement of the full composed acceptance against R39's versions.

        The first hosted R39 rehearsal stopped on R38's inherited 'jakh_ai 20.0.1.4.1 not installed'.
        A stand-in for the module registry reports exactly the versions R39 installs; the statements
        that read installed versions, the version tables they compare with and the assertions on
        them run as written. The unfixed composition must fail the same way the hosted copy did.
        """
        code = r"""import ast,json,update_public_speed_names as r
r.configure();u=r.U()

class Records(list):
    @property
    def latest_version(self):
        assert len(self)==1,'one module expected';return self[0].latest_version
class Module:
    def __init__(self,name,version):self.name,self.latest_version=name,version
class Registry:
    def __init__(self,versions):self.versions=versions
    def sudo(self):return self
    def search(self,domain,**_):
        names=set(self.versions)
        for field,op,value in domain:
            if field=='name':names&=set([value] if op=='=' else value)
        return Records(Module(n,self.versions[n]) for n in sorted(names))

def run(acceptance,versions):
    tree=ast.parse(acceptance);seen=set();body=[];ran=[]
    for node in tree.body:
        segment=ast.get_source_segment(acceptance,node) or ''
        targets={t.id for t in getattr(node,'targets',[]) if isinstance(t,ast.Name)}
        reads={n.id for n in ast.walk(node) if isinstance(n,ast.Name)}
        if isinstance(node,ast.Assign) and ('ir.module.module' in segment and 'latest_version' in segment or r.VERSION_LITERAL.search(segment)):
            body.append(node);seen|=targets
        elif isinstance(node,ast.Assert) and reads&seen:
            body.append(node);ran.append(segment)
    exec(compile(ast.Module(body=body,type_ignores=[]),'composed-acceptance','exec'),{'env':{'ir.module.module':Registry(versions)}})
    return ran

ran=run(u.AFTER_UPGRADE_CHECK,u.VERSIONS)
original=u.AFTER_UPGRADE_CHECK.replace("assert ai_version=='20.0.1.4.2', 'jakh_ai 20.0.1.4.2 not installed'",r.R38_AI_PIN)
try:run(original,u.VERSIONS);unfixed='passed'
except AssertionError as error:unfixed=str(error)
try:r.require_current_pins(original,u.VERSIONS);guard='passed'
except RuntimeError as error:guard=str(error)
print(json.dumps({'ran':ran,'unfixed':unfixed,'guard':guard,'versions':u.VERSIONS}))"""
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['versions']['jakh_ai'], '20.0.1.4.2')
        self.assertTrue(any("ai_version=='20.0.1.4.2'" in line for line in result['ran']), result['ran'])
        self.assertTrue(any('r39_versions==r39_expected' in line for line in result['ran']), result['ran'])
        self.assertEqual(result['unfixed'], 'jakh_ai 20.0.1.4.1 not installed', 'the hosted failure is reproduced')
        self.assertIn("'20.0.1.4.1'", result['guard'], 'configure() refuses an inherited older pin')

    def test_names_step_requires_both_names_and_verification(self):
        U = release.U()
        good_applied = {'financial_facts_unchanged': True, 'mail_queued': False}
        good_verified = {'names': {'sales_demo': 'Sandstone Contracting LLC', 'main_company': 'Sandstone Fit-Out LLC'},
                         'manifest_label': 'Sandstone Contracting LLC', 'new_rows_created': 0}
        C = release.R38.R37.R36.R35.R34.T.S.C
        for applied, verified, ok in ((good_applied, good_verified, True),
                                      (good_applied, dict(good_verified, names={'sales_demo': 'Sandstone Contracting LLC'}), False),
                                      (dict(good_applied, mail_queued=True), good_verified, False),
                                      (good_applied, dict(good_verified, new_rows_created=1), False)):
            with self.subTest(applied=applied, verified=verified), \
                    mock.patch.object(C, 'enrich_demo', return_value={'demo_enrichment_applied': True}) as inherited, \
                    mock.patch.object(U, 'cli', return_value=b''), mock.patch.object(U.R, 'phase'), \
                    mock.patch.object(U.C, 'marker_json', side_effect=[applied, verified]):
                if ok:
                    result = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual(result['company_names_verification'], verified)
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    with self.assertRaisesRegex(RuntimeError, 'not applied and verified exactly'):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script = r39_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r38 = subprocess.check_output(['git', 'show', R38_SOURCE + ':deploy/release/run_public_ai_checks.sh'], cwd=ROOT, text=True)
        r38_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r38, re.M))
        self.assertTrue(r38_paths <= paths, 'Nothing R38 ships is dropped')
        self.assertEqual(paths - r38_paths, (set(release.FILES) | {release.NAMES_TOOL, UPDATER}) - r38_paths)
        r38_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r38)}
        target = [R39_SOURCE] if R39_SOURCE else []
        changed = set(subprocess.check_output(['git', 'diff', '--name-only', R38_SOURCE, *target], cwd=ROOT, text=True).splitlines())
        if not R39_SOURCE:
            changed |= set(subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines())
        moved = {p for p in r38_paths if hashes[p] != r38_hashes[p]}
        self.assertTrue(moved <= changed, 'Only files changed since R38 carry new bytes')
        self.assertEqual(moved, {'addons/jakh_ai/__manifest__.py', 'addons/jakh_ai/i18n/ar.po', 'addons/jakh_core/__manifest__.py',
                                 'addons/jakh_core/static/src/home.scss', 'addons/jakh_operations/__manifest__.py',
                                 'deploy/release/release.py', 'scripts/seed_sales_demo_plant.py'})
        self.assertTrue(set(release.FILES) <= paths and set(configured()['tools']) <= paths)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r39_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-speed-names-', '--wait --collect', UPDATER + '" \\\n      --source',
                     'Speed and names update service:', 'Expected the full reviewed R39 speed and demo names update commit.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target_dir = Path(directory)
            for name in paths:
                p = target_dir / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(r39_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target_dir / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('R39', r.stdout)


if __name__ == '__main__':
    unittest.main()
