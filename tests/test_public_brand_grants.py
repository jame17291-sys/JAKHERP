"""R40 carries "no Odoo in what people see", the demo warehouses' names and the portal demo grants on the exact R39."""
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
import update_public_brand_grants as release

UPDATER = 'deploy/release/update_public_brand_grants.py'
TRANSPORT = 'deploy/release/run_public_brand_grants.sh'
R39_SOURCE = 'a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0'
# Once committed, R40 is checked against its own release commit (the last one to change its
# controller), so later releases built in the same tree never alter its evidence.
R40_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER], cwd=ROOT, text=True).strip()
if R40_SOURCE and subprocess.run(['git', 'diff', '--quiet', R40_SOURCE, '--', UPDATER, TRANSPORT], cwd=ROOT).returncode:
    R40_SOURCE = ''  # The controller is being edited: check the working tree until it is committed.


def r40_bytes(path):
    if R40_SOURCE:
        return subprocess.check_output(['git', 'show', R40_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_brand_grants as r
r.configure();m=r.R39.R38.R37.R36.R35.R34.T.S.C.D.B.I.M;u=m.U;d=r.R39.R38.R37.R36.R35.R34.T.S.C.D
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
import update_public_brand_grants as r
r.configure()
U=r.U()
work=Path(sys.argv[1])
U.BASE='sha256:'+'b'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(463 if args[-1]==U.BASE else 465).encode()
    if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64).encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
folder=work/'public-r40-live-0123456789ab';folder.mkdir()
U.build_overlay(Path('.').resolve(),folder,'c'*40)
print(json.dumps({'files':list(U.FILES),'added':list(U.ADDED_FILES),'tools':list(U.TOOL_FILES)}))
'''


class PublicBrandGrants(unittest.TestCase):
    def test_exact_r39_parent_and_minimal_delta(self):
        r = configured()
        self.assertEqual(subprocess.check_output(['git', 'log', '-1', '--format=%H', R39_SOURCE, '--', 'deploy/release/update_public_speed_names.py'],
                                                 cwd=ROOT, text=True).strip(), R39_SOURCE)
        self.assertEqual((r['parent'], r['source'], r['release']), ('jakh-demo-r39-live', R39_SOURCE, 'jakh-demo-20261115-r39'))
        self.assertIsNone(r['image']); self.assertIsNone(r['directory'])  # adopted from the running R39, then compared exactly
        self.assertEqual(r['rollback'], ['jakh-demo-r39-live'])
        self.assertEqual(r['select'], 'update_public_brand_grants.select_parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r40-live', 'jakh-demo-20261115-r40', 'public-r40-live-', 'r40-control.tar.gz'))
        self.assertEqual(r['files'], list(release.FILES)); self.assertEqual(r['added'], list(release.NEW_FILES))
        self.assertTrue(set(release.NEW_FILES) <= set(release.FILES))
        self.assertEqual({k: v for k, v in r['versions'].items() if r['parent_versions'][k] != v}, release.VERSION_CHANGES)
        self.assertEqual(r['parent_versions']['jakh_ai'], '20.0.1.4.2')
        for name, version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r40_bytes('addons/' + name + '/__manifest__.py').decode())['version'], version)
        for module in {path.split('/')[1] for path in release.FILES}:
            self.assertIn(module, release.VERSION_CHANGES, 'every changed addon is versioned: ' + module)
        target = [R40_SOURCE] if R40_SOURCE else []
        paths = subprocess.check_output(['git', 'diff', '--name-only', R39_SOURCE, *target, '--', 'addons'], cwd=ROOT, text=True).splitlines()
        if not R40_SOURCE:
            paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p}, set(release.FILES), 'R40 ships every runtime change since R39, nothing else')
        for path in release.FILES:
            self.assertFalse(path.endswith('.csv') or '/migrations/' in path or '/security/' in path,
                             'R40 changes no access rule or migration: ' + path)

    def test_builds_in_two_layers_with_the_grants_tool(self):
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
            self.assertEqual(built['tools'][-2:], ['scripts/demo_company_names.py', 'scripts/demo_portal_grants.py'])
            self.assertEqual(built['added'], list(release.NEW_FILES))

    def test_parent_is_adopted_only_to_compare_then_company_names_checked(self):
        M = release.R39.R38.R37.R36.R35.R34.T.S.C.D.B.I.M
        U = M.U
        good = {'Image': 'sha256:' + '4' * 64, 'Config': {'Labels': {'jakh.public-release': 'public-r39-live-0123456789ab'}}}
        for info in ({'Image': good['Image'], 'Config': {'Labels': {'jakh.public-release': 'public-r38-live-0123456789ab'}}},
                     {'Image': 'sha256:short', 'Config': good['Config']}):
            with self.subTest(info=info), mock.patch.object(M, 'PARENT_IMAGE', None), mock.patch.object(M, 'PARENT_DIRECTORY', None), \
                    mock.patch.object(U.P, 'exists', return_value=True), mock.patch.object(U.R, 'inspect', return_value=info), \
                    mock.patch.object(M, 'select_parent') as inherited:
                with self.assertRaisesRegex(RuntimeError, 'Exact accepted R39 parent'):
                    release.select_parent(Path('/nonexistent'))
                inherited.assert_not_called()
        with tempfile.TemporaryDirectory() as directory:
            facts_path = Path(directory) / 'facts.json'
            facts_path.write_text(json.dumps({'company_id': 1, 'company_name': 'Sandstone Fit-Out LLC'}))
            app = dict(good, Mounts=[{'Type': 'bind', 'Source': str(facts_path), 'Destination': '/run/control/facts.json'}])
            db = {'Config': {'Env': ['POSTGRES_USER=jakh_owner']}}
            manifest = json.dumps({'scenario': 'jakh-sales-demo-v3', 'company_id': 2})

            def database(main, sales):
                def sql(container, user, query):
                    if 'ir_config_parameter' in query:
                        return manifest
                    if 'main_company' in query:
                        return main
                    return {'1': main, '2': sales}[re.search(r'id=(\d+)', query).group(1)]
                return sql
            for (main, sales), refusal in {('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC'): None,
                                           ('My Company', 'Sandstone Contracting LLC'): "rename it back to exactly 'Sandstone Fit-Out LLC'",
                                           ('Sandstone Fit-Out LLC', 'Other LLC'): 'R40 accepts only'}.items():
                with self.subTest(main=main, sales=sales), mock.patch.object(M, 'PARENT_IMAGE', None), \
                        mock.patch.object(M, 'PARENT_DIRECTORY', None), mock.patch.object(U.P, 'exists', return_value=True), \
                        mock.patch.object(U.R, 'inspect', side_effect=lambda name: db if name == U.R.DB else app), \
                        mock.patch.object(U.R, 'sql', side_effect=database(main, sales)), mock.patch.object(U.R, 'phase'), \
                        mock.patch.object(M, 'select_parent', side_effect=lambda home: (M.PARENT_APP, M.PARENT_IMAGE, M.PARENT_DIRECTORY, {})) as exact:
                    if refusal:
                        with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                            release.select_parent(Path(directory))
                    else:
                        self.assertEqual(release.select_parent(Path(directory))[1:3], (good['Image'], 'public-r39-live-0123456789ab'))
                    exact.assert_called_once()

    def test_inherited_gates_brand_check_and_demo_steps(self):
        r = configured()
        self.assertIs(r['enrich'], True)
        self.assertEqual(r['hook'], 'update_public_brand_grants.enrich_demo')
        self.assertEqual(r['app_args'], 'update_public_speed_names.app_args', 'R39 startup facts follower stays')
        self.assertEqual(r['tools'], list(r31.TOOL_FILES) + ['scripts/demo_company_names.py', 'scripts/demo_portal_grants.py'])
        self.assertEqual(r['d_tools'], r['tools'])
        checks = r['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R37_ACCEPTANCE_JSON:', 'R38_ACCEPTANCE_JSON:', 'R39_ACCEPTANCE_JSON:', "'speed_review':speed_review"):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        added = checks.split('R39_ACCEPTANCE_JSON:', 1)[1]
        self.assertIn("'brand':brand", added)
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', 'commit'):
            self.assertNotIn(term, added.split('R40:', 1)[1])
        compile(added.split('\n', 1)[1], 'r40-check', 'exec')
        source = Path(release.__file__).read_text()
        hook = source[source.index('def enrich_demo'):source.index('def configure')]
        self.assertLess(hook.index('R39.enrich_demo('), hook.index('grants.run(normal,commit=True)'))
        self.assertLess(hook.index('grants.run(normal,commit=True)'), hook.index('grants.verify(normal)'))
        self.assertIn('env.cr.rollback()', hook.split('grants.verify(normal)', 1)[1])

    def test_composed_acceptance_expects_the_versions_r40_installs(self):
        """Run every module-version statement of the full composed acceptance against R40's versions.

        R39's first hosted run stopped on an inherited pin (R38's jakh_ai). R40 bumps jakh_core, which
        R39's own check pins; R40 rewrites that table, and the unrewritten composition must fail.
        """
        code = r"""import ast,json,update_public_brand_grants as r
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
        if isinstance(node,ast.Assign) and ('ir.module.module' in segment and 'latest_version' in segment or r.R39.VERSION_LITERAL.search(segment)):
            body.append(node);seen|=targets
        elif isinstance(node,ast.Assert) and reads&seen:
            body.append(node);ran.append(segment)
    exec(compile(ast.Module(body=body,type_ignores=[]),'composed-acceptance','exec'),{'env':{'ir.module.module':Registry(versions)}})
    return ran

ran=run(u.AFTER_UPGRADE_CHECK,u.VERSIONS)
rewritten='r39_expected=%r'%{n:u.VERSIONS[n] for n in ('jakh_ai','jakh_core','jakh_designer','jakh_operations')}
assert u.AFTER_UPGRADE_CHECK.count(rewritten)==1
original=u.AFTER_UPGRADE_CHECK.replace(rewritten,r.R39_PINS)
try:run(original,u.VERSIONS);unfixed='passed'
except AssertionError as error:unfixed=str(error)
try:r.R39.require_current_pins(original,u.VERSIONS);guard='passed'
except RuntimeError as error:guard=str(error)
print(json.dumps({'ran':ran,'unfixed':unfixed,'guard':guard,'versions':u.VERSIONS}))"""
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['versions']['jakh_core'], '20.0.2.30.4')
        for term in ("ai_version=='20.0.1.4.2'", 'r39_versions==r39_expected', 'r40_versions==r40_expected'):
            self.assertTrue(any(term in line for line in result['ran']), (term, result['ran']))
        self.assertTrue(result['unfixed'].startswith('R39 addon versions not installed'), result['unfixed'])
        self.assertIn("'jakh_core':'20.0.2.30.3'", result['guard'], 'configure() refuses the inherited older pin')

    def test_demo_steps_require_exact_verification(self):
        U = release.U()
        names = {'company_names_verification': {'left_unchanged': {'warehouses': 0}}}
        applied = {'mail_queued': False, 'invitations_sent': False, 'integrity': {'accounting_and_project_facts_unchanged': True}}
        verified = {'new_rows_created': 0, 'subcontract_orders_listed': 1, 'consultant_court': {'rfi': 2, 'submittal': 1, 'ncr': 1},
                    'personas': {'client': {'until': '2027-02-12'}, 'subcontractor': {'until': '2027-02-12'}}}
        cases = [(names, applied, verified, True),
                 ({'company_names_verification': {'left_unchanged': {'warehouses': 1}}}, applied, verified, False),
                 (names, dict(applied, invitations_sent=True), verified, False),
                 (names, applied, dict(verified, consultant_court={'rfi': 2, 'submittal': 0, 'ncr': 1}), False),
                 (names, applied, dict(verified, subcontract_orders_listed=0), False),
                 (names, applied, dict(verified, personas={'client': {'until': '2027-10-06'}, 'subcontractor': {'until': '2027-02-12'}}), False)]
        for result, step, check, ok in cases:
            with self.subTest(ok=ok, step=step, check=check), \
                    mock.patch.object(release.R39, 'enrich_demo', return_value=dict(result)) as inherited, \
                    mock.patch.object(U, 'cli', return_value=b''), mock.patch.object(U.R, 'phase'), \
                    mock.patch.object(U.C, 'marker_json', side_effect=[step, check]):
                if ok:
                    out = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual(out['portal_grants_verification'], check)
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    with self.assertRaises(RuntimeError):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script = r40_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r39 = subprocess.check_output(['git', 'show', R39_SOURCE + ':deploy/release/run_public_speed_names.sh'], cwd=ROOT, text=True)
        r39_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r39, re.M))
        self.assertTrue(r39_paths <= paths, 'Nothing R39 ships is dropped')
        self.assertEqual(paths - r39_paths, (set(release.FILES) | {release.GRANTS_TOOL, UPDATER}) - r39_paths)
        r39_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r39)}
        target = [R40_SOURCE] if R40_SOURCE else []
        changed = set(subprocess.check_output(['git', 'diff', '--name-only', R39_SOURCE, *target], cwd=ROOT, text=True).splitlines())
        if not R40_SOURCE:
            changed |= set(subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines())
        moved = {p for p in r39_paths if hashes[p] != r39_hashes[p]}
        self.assertTrue(moved <= changed, 'Only files changed since R39 carry new bytes')
        self.assertIn('scripts/demo_company_names.py', moved)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r40_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-brand-grants-', '--wait --collect', UPDATER + '" \\\n      --source',
                     'Brand and grants update service:', 'Expected the full reviewed R40 brand and demo grants update commit.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target_dir = Path(directory)
            for name in paths:
                p = target_dir / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(r40_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target_dir / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('R40', r.stdout)


if __name__ == '__main__':
    unittest.main()
