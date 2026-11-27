"""R41 replaces the exact live R40's image by a one-layer copy proved identical, with R40's gates."""
import datetime
import gzip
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
sys.path.insert(0, str(ROOT / 'tests'))
import update_public_flat_base as release  # noqa: E402

UPDATER = 'deploy/release/update_public_flat_base.py'
TRANSPORT = 'deploy/release/run_public_flat_base.sh'
R40_SOURCE = 'f777eca5cdcb3076399e9e612b22463ed102044c'
# Once committed, R41 is checked against its own release commit (the last one to change its
# controller), so later releases built in the same tree never alter its evidence.
R41_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER], cwd=ROOT, text=True).strip()
if R41_SOURCE and subprocess.run(['git', 'diff', '--quiet', R41_SOURCE, '--', UPDATER, TRANSPORT,
                                  'deploy/release/flatten_image.py'], cwd=ROOT).returncode:
    R41_SOURCE = ''  # Being edited: check the working tree until it is committed.


def r41_bytes(path):
    if R41_SOURCE:
        return subprocess.check_output(['git', 'show', R41_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_flat_base as r
r.configure();m=r.chain();u=m.U;d=r.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'d_tools':d.TOOL_FILES,
'versions':u.VERSIONS,'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'app_args':u.P.app_args.__module__+'.'+u.P.app_args.__name__,
'build':u.build_overlay.__module__+'.'+u.build_overlay.__name__,'compact':getattr(u.build_overlay,'compact_overlay',False),
'next_build':getattr(r.COMPACT_BUILD,'compact_overlay',False),
'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release');sys.path.insert(0,'tests')
import update_public_flat_base as r
import flatten_image as F
import test_flatten_image as T
r.configure()
U=r.U();L=U.R.legacy
work=Path(sys.argv[1]);case=sys.argv[2]
U.BASE=r.PARENT_IMAGE
NEW='sha256:'+'f'*64
layers=[[T.entry('opt','d'),T.entry('opt/jakh-runtime','d'),T.entry('opt/jakh-runtime/a.py',data=b'one')],
        [T.entry('opt/jakh-runtime/a.py',data=b'two',uid=101,gid=101)]]
calls=[];loaded={}
listing=lambda rows:(''.join(json.dumps([p,*v,1])+'\n' for p,v in rows.items())+'JAKH_FLAT_MANIFEST_END '+json.dumps({'rows':len(rows),'errors':0,'skipped':{'/proc':'proc'}})+'\n').encode()
rows={'/':['d',0o755,0,0,0,'',[]],'/opt/jakh-runtime/a.py':['f',0o644,101,101,3,'h',[]]}
def run(*args,input=None,timeout=900):
    args=tuple(str(a) for a in args);calls.append(args[:4])
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str({r.PARENT_IMAGE:(464 if case=='layers' else 465),NEW:1}[args[-1]]).encode()
    if args[:3]==('docker','image','save'):
        T.save(Path(args[4]),layers,compress={0});return b''
    if args[:4]==('docker','image','inspect','--format'):return NEW.encode()
    if args[:3]==('docker','image','inspect'):
        info={'Config':{'User':'101:101','Entrypoint':['python','/opt/jakh/deploy/container_entrypoint.py']},'Os':'linux'}
        return json.dumps([dict(info,RootFS={'Layers':[loaded.get('diff')] if args[3]==NEW else ['x']*465})]).encode()
    if args[:2]==('docker','run'):
        image=args[args.index('--entrypoint')+2]
        changed=dict(rows,**{'/opt/jakh-runtime/a.py':['f',0o644,101,101,3,'other',[]]})
        return listing(changed if case=='differs' and image==NEW else rows)
    raise AssertionError(args)
def load(layer,config,diff,tag,log,**kw):
    loaded.update(diff=diff,tag=tag,config=json.loads(config),bytes=layer.stat().st_size)
U.R.run=run;U.R.phase=lambda text:calls.append(('phase',text));U.R.digest=lambda p:'d'*64
F.load=load
r.shutil.disk_usage=lambda path:shutil._ntuple_diskusage(100,0,(2 if case=='disk' else 40)*1024**3)
container={'Image':r.PARENT_IMAGE,'Config':{'Entrypoint':['python'],'Cmd':['-B','/run/control/promoted_launcher.py','serve','--facts','/run/control/facts.json']},
           'HostConfig':{'ExtraHosts':['db:10.64.0.66']},'Mounts':[{'Type':'bind','Source':'/x/facts.json','Destination':'/run/control/facts.json'},
           {'Type':'volume','Name':'jakh-data','Destination':'/var/lib/jakh-odoo'}]}
L.inspect=lambda name:container
class Result:
    def __init__(self,code,text):self.returncode,self.stdout,self.stderr=code,text.encode(),b''
def guard(*args,check=True,timeout=0):
    calls.append(('guard',)+tuple(args))
    return Result(2,'PROMOTION_START_REFUSED Accepted clean manifest differs') if case=='guard' else Result(0,'JAKH_PROMOTION_START_GUARD {}')
L.run=guard
folder=work/'public-r41-live-0123456789ab';folder.mkdir()
try:
    image,hashes=U.build_overlay(Path('.').resolve(),folder,'c'*40)
    out={'image':image,'hashes':sorted(hashes),'flat':r.FLAT,'loaded':loaded}
except RuntimeError as error:
    out={'error':str(error)}
out.update(calls=[list(c) for c in calls],files=sorted(p.name for p in folder.iterdir()))
print(json.dumps(out))
'''


def build(case='good'):
    with tempfile.TemporaryDirectory() as directory:
        out = subprocess.check_output([sys.executable, '-B', '-c', BUILD, directory, case], cwd=ROOT, text=True)
        return json.loads(out.strip().splitlines()[-1])


class PublicFlatBase(unittest.TestCase):
    def test_exact_live_r40_parent_and_no_product_change(self):
        r = configured()
        live = json.loads((ROOT / 'handover/brand-grants-r40-2026-11-15/live-result-summary.json').read_text())
        text = json.dumps(live)
        for value in (release.PARENT_IMAGE, release.PARENT_DIRECTORY, release.PARENT_SOURCE, release.PARENT_RELEASE):
            self.assertIn(value, text, 'pinned from the owner-confirmed R40 result')
        self.assertEqual((r['parent'], r['image'], r['source'], r['directory'], r['release']),
                         ('jakh-demo-r40-live', release.PARENT_IMAGE, R40_SOURCE, 'public-r40-live-0fbf4490dff7', 'jakh-demo-20261115-r40'))
        self.assertEqual(r['rollback'], ['jakh-demo-r40-live'])
        self.assertEqual(r['select'], 'update_public_flat_base.select_parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r41-live', 'jakh-demo-20261116-r41', 'public-r41-live-', 'r41-control.tar.gz'))
        self.assertEqual((r['files'], r['added']), ([], []), 'R41 overlays no file')
        self.assertEqual(r['versions'], r['parent_versions'], 'R41 changes no addon version')
        self.assertEqual(r['versions']['jakh_core'], '20.0.2.30.4')
        self.assertEqual((r['build'], r['compact']), ('update_public_flat_base.build_flat', False))
        self.assertIs(r['next_build'], True, 'the next release can restore the two-layer build')
        r40_tools = subprocess.check_output([sys.executable, '-B', '-c', 'import json,update_public_brand_grants as r;r.configure();print(json.dumps(r.U().TOOL_FILES))'],
                                            cwd=ROOT / 'deploy/release', text=True)
        self.assertEqual(r['tools'], json.loads(r40_tools), 'the image keeps exactly R40\'s reviewed tools')
        self.assertEqual(r['d_tools'], r['tools'])
        self.assertEqual((r['enrich'], r['hook'], r['app_args']),
                         (True, 'update_public_flat_base.enrich_demo', 'update_public_speed_names.app_args'))
        changed = subprocess.check_output(['git', 'diff', '--name-only', R40_SOURCE, *([R41_SOURCE] if R41_SOURCE else []), '--',
                                           'addons', 'scripts', 'deploy/Dockerfile', 'deploy/container_entrypoint.py'], cwd=ROOT, text=True)
        self.assertEqual(changed.strip(), '', 'no product or tool file differs from what R40 shipped')

    def test_composed_acceptance_adds_only_the_read_only_runtime_check(self):
        checks = configured()['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R39_ACCEPTANCE_JSON:', 'R40_ACCEPTANCE_JSON:', "'brand':brand"):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        added = checks.split('R40_ACCEPTANCE_JSON:', 1)[1].split('\n', 1)[1]
        self.assertEqual(added, release.FLAT_CHECK)
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', '.commit(', 'env[', 'cr.'):
            self.assertNotIn(term, added)
        # Every name the R41 check reads is defined earlier in the composed acceptance (top level).
        import ast
        import builtins
        head = checks[:checks.index(added)]
        defined = set(dir(builtins)) | {'env'}
        for node in ast.walk(ast.parse(head)):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                defined.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                defined.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
        read = {node.id for node in ast.walk(ast.parse(added)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
        assigned = {node.id for node in ast.walk(ast.parse(added)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual(read - assigned - defined, set())
        self.assertLessEqual({'json', 'Path', 'brand', 'speed_review', 'recording_settings'}, defined)
        with tempfile.TemporaryDirectory() as directory:
            runtime, scripts = Path(directory) / 'runtime', Path(directory) / 'scripts'
            runtime.mkdir(); scripts.mkdir()
            for source, release_name, expected in ((R40_SOURCE, release.PARENT_RELEASE, True), ('a' * 40, 'jakh-demo-20261115-r40', False),
                                                   (R40_SOURCE, 'jakh-demo-20261115-r39', False)):
                (runtime / 'runtime-manifest.json').write_text(json.dumps({'files': [{}] * 3, 'sourceOverlays': [{'release': release_name, 'source_commit': source}]}))
                (scripts / 'tool-overlay-manifest.json').write_text(json.dumps({'source_commit': R40_SOURCE, 'files': {'a': {}}}))
                code = added.replace('/opt/jakh-runtime', str(runtime)).replace('/opt/jakh/scripts', str(scripts))
                names = {'json': json, 'Path': Path, **{k: k for k in ('recording_settings', 'apps_page', 'portal_views', 'portal_styles',
                                                                        'portal_members', 'ai_review', 'speed_review', 'brand')}}
                printed = []
                names['print'] = printed.append
                with self.subTest(source=source, release=release_name):
                    if expected:
                        exec(compile(code, 'r41-check', 'exec'), names)
                        result = json.loads(printed[-1].split(':', 1)[1])
                        self.assertEqual(result['flat_base'], {'runtime_release': release.PARENT_RELEASE, 'runtime_source': R40_SOURCE,
                                                               'runtime_files': 3, 'tools': 1})
                        self.assertEqual(result['brand'], 'brand')
                    else:
                        with self.assertRaisesRegex(AssertionError, 'R41 must carry the R40 runtime unchanged'):
                            exec(compile(code, 'r41-check', 'exec'), names)

    def test_build_saves_merges_loads_and_proves_before_anything_stops(self):
        out = build()
        self.assertNotIn('error', out, out)
        self.assertEqual(out['image'], 'sha256:' + 'f' * 64)
        self.assertEqual(out['hashes'], sorted(release.TOOLS))
        steps = [c[1] if c[0] == 'phase' else ' '.join(c[:3]) for c in out['calls']]
        order = [next(i for i, s in enumerate(steps) if needle in s) for needle in
                 ('docker image save', 'merge the 465 layers', 'load the one-layer image', 'prove the one-layer image',
                  "R40's own start guard")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(out['loaded']['tag'], 'jakh-flat-base:' + 'c' * 12)
        self.assertEqual(out['loaded']['config']['rootfs']['diff_ids'], [out['loaded']['diff']])
        flat = out['flat']
        self.assertTrue(flat['files_identical'] and flat['configuration_identical'])
        self.assertEqual((flat['layers'], flat['parent_layers'], flat['r40_start_guard_on_copy']['passed']), (1, 465, True))
        self.assertEqual(flat['merge']['parent_layers'], 2)
        self.assertEqual(out['files'], ['flat-base-copy-manifest.private.json.gz', 'flat-base.private.json'],
                         'the saved image and merged layer are removed; only private evidence stays')
        guard = next(c for c in out['calls'] if c[0] == 'guard')[1:]
        self.assertEqual(guard[:3], ['docker', 'run', '--rm'])
        self.assertEqual(guard[guard.index('--network') + 1], 'jakh-access-presets-r1-a4-working-net')
        self.assertIn('/x/facts.json:/run/control/facts.json:ro', guard)
        self.assertIn('jakh-data:/var/lib/jakh-odoo:ro', guard)
        self.assertEqual(guard[guard.index('--entrypoint') + 1:], ['python', 'sha256:' + 'f' * 64, '-B', '/run/control/promoted_launcher.py',
                                                                  'check', '--facts', '/run/control/facts.json'])

    def test_build_refusals_change_nothing_live(self):
        expected = {'layers': ('464 image layers', False), 'disk': ('Not enough free disk before saving', False),
                    'differs': ('1 paths differ', True), 'guard': ("does not pass R40's own start guard (Accepted clean manifest differs)", True)}
        for case, (message, saved) in expected.items():
            with self.subTest(case=case):
                out = build(case)
                self.assertIn(message, out.get('error', ''))
                self.assertEqual(any(c[:3] == ['docker', 'image', 'save'] for c in out['calls']), saved)
                self.assertFalse(any(c[:3] in (['docker', 'stop'], ['docker', 'update'], ['docker', 'rm']) for c in out['calls']))
                self.assertNotIn('flatten', out['files'], 'large temporary files removed')
                if case == 'differs':
                    self.assertIn('flat-base-differences.private.json.gz', out['files'])

    def test_parent_window_r39_and_company_names_are_checked_before_anything(self):
        M = release.chain()
        U = M.U
        evening = datetime.datetime(2026, 11, 16, 21, 30, tzinfo=datetime.timezone.utc)
        with mock.patch.object(release.datetime, 'datetime') as clock, mock.patch.object(U.P, 'exists') as exists:
            clock.now.return_value = evening
            with self.assertRaisesRegex(RuntimeError, 'outside 21:00-22:40 UTC'):
                release.select_parent(Path('/nonexistent'))
            exists.assert_not_called()
        for moment, refused in ((datetime.time(20, 59), False), (datetime.time(21, 0), True), (datetime.time(22, 40), True),
                                (datetime.time(22, 41), False), (datetime.time(6, 0), False)):
            with self.subTest(moment=moment):
                now = datetime.datetime.combine(datetime.date(2026, 11, 16), moment, datetime.timezone.utc)
                if refused:
                    self.assertRaises(RuntimeError, release.require_outside_reset_window, now)
                else:
                    release.require_outside_reset_window(now)
        with tempfile.TemporaryDirectory() as directory:
            facts_path = Path(directory) / 'facts.json'
            facts_path.write_text(json.dumps({'company_id': 1, 'company_name': 'Sandstone Fit-Out LLC'}))
            app = {'Image': release.PARENT_IMAGE, 'Mounts': [{'Type': 'bind', 'Source': str(facts_path), 'Destination': '/run/control/facts.json'}]}
            db = {'Config': {'Env': ['POSTGRES_USER=jakh_owner']}}
            manifest = json.dumps({'company_id': 2})

            def database(main, sales):
                def sql(container, user, query):
                    if 'ir_config_parameter' in query:
                        return manifest
                    if 'main_company' in query:
                        return main
                    return {'1': main, '2': sales}[re.search(r'id=(\d+)', query).group(1)]
                return sql
            r39_stopped = {'State': {'Running': False}, 'Image': release.R39_IMAGE}
            cases = [(('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC'), r39_stopped, None),
                     (('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC'), None, None),
                     (('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC'), {'State': {'Running': True}, 'Image': release.R39_IMAGE}, 'R39 must stay stopped'),
                     (('My Company', 'Sandstone Contracting LLC'), r39_stopped, "rename it back to exactly 'Sandstone Fit-Out LLC'"),
                     (('Sandstone Fit-Out LLC', 'JAKH Contracting LLC'), r39_stopped, 'R41 expects')]
            for (main, sales), r39, refusal in cases:
                def inspect(name):
                    return {U.R.DB: db, release.PARENT_APP: app, release.R39_APP: r39}[name]
                with self.subTest(main=main, sales=sales, r39=r39), \
                        mock.patch.object(release, 'require_outside_reset_window'), \
                        mock.patch.object(U.P, 'exists', side_effect=lambda name: name != release.R39_APP or r39 is not None), \
                        mock.patch.object(U.R, 'inspect', side_effect=inspect), \
                        mock.patch.object(U.R, 'sql', side_effect=database(main, sales)), mock.patch.object(U.R, 'phase'), \
                        mock.patch.object(M, 'select_parent', return_value=('jakh-demo-r40-live', release.PARENT_IMAGE, release.PARENT_RELEASE, {})) as exact:
                    if refusal:
                        with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                            release.select_parent(Path(directory))
                    else:
                        self.assertEqual(release.select_parent(Path(directory))[:2], ('jakh-demo-r40-live', release.PARENT_IMAGE))
                        exact.assert_called_once()

    def test_demo_phase_requires_the_r40_runtime_and_the_build_proof(self):
        good = {'acceptance': {'flat_base': {'runtime_release': release.PARENT_RELEASE, 'runtime_source': R40_SOURCE}}}
        proof = {'files_identical': True, 'configuration_identical': True, 'layers': 1}
        cases = [(good, proof, True), ({'acceptance': {'flat_base': {'runtime_release': 'jakh-demo-20261115-r39', 'runtime_source': R40_SOURCE}}}, proof, False),
                 (good, dict(proof, files_identical=False), False), (good, {}, False), (good, dict(proof, layers=2), False)]
        for result, flat, ok in cases:
            with self.subTest(result=result, flat=flat), mock.patch.object(release.R40, 'enrich_demo', return_value=dict(result)) as inherited, \
                    mock.patch.dict(release.FLAT, flat, clear=True):
                if ok:
                    out = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual(out['flat_base_image'], flat)
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    with self.assertRaises(RuntimeError):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})

    def test_transport_is_complete_hashed_and_sends_no_addon(self):
        script = r41_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r40 = subprocess.check_output(['git', 'show', R40_SOURCE + ':deploy/release/run_public_brand_grants.sh'], cwd=ROOT, text=True)
        r40_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r40, re.M))
        r40_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r40)}
        self.assertEqual(paths, {p for p in r40_paths if not p.startswith('addons/')} | set(release.TOOLS))
        for path in paths - set(release.TOOLS):
            self.assertEqual(hashes[path], r40_hashes[path], 'inherited tools are byte-identical to R40: ' + path)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r41_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-flat-base-', '--wait --collect', UPDATER + '" \\\n      --source',
                     'Flattened base update service:', 'Expected the full reviewed R41 flattened base image commit.',
                     'Run this in Google Cloud Shell, not on the VM.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in paths:
                p = target / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(r41_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('R41', r.stdout)

    def test_private_reports_are_owner_only(self):
        with tempfile.TemporaryDirectory() as directory:
            release.save_report(Path(directory), 'copy-manifest', {'/': ['d']})
            path = Path(directory) / 'flat-base-copy-manifest.private.json.gz'
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(gzip.decompress(path.read_bytes())), {'/': ['d']})


if __name__ == '__main__':
    unittest.main()
