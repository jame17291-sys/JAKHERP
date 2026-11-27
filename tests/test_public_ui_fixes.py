"""R42 ships the R40 browser-check fixes and English day-first dates on the exact live R41, in two layers."""
import ast
import datetime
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
import update_public_ui_fixes as release  # noqa: E402

UPDATER = 'deploy/release/update_public_ui_fixes.py'
TRANSPORT = 'deploy/release/run_public_ui_fixes.sh'
R41_SOURCE = '907f5b8721954d150a52fd616da1e6acc309a8be'
R40_SOURCE = 'f777eca5cdcb3076399e9e612b22463ed102044c'
# Once committed, R42 is checked against its own release commit (the last one to change its
# controller), so later releases built in the same tree never alter its evidence.
R42_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER], cwd=ROOT, text=True).strip()
if R42_SOURCE and subprocess.run(['git', 'diff', '--quiet', R42_SOURCE, '--', UPDATER, TRANSPORT], cwd=ROOT).returncode:
    R42_SOURCE = ''  # Being edited: check the working tree until it is committed.


def r42_bytes(path):
    if R42_SOURCE:
        return subprocess.check_output(['git', 'show', R42_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_ui_fixes as r
r.configure();m=r.chain();u=m.U;d=r.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'d_tools':d.TOOL_FILES,
'versions':u.VERSIONS,'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'app_args':u.P.app_args.__module__+'.'+u.P.app_args.__name__,
'build_is_r41_compact':u.build_overlay is r.R41.COMPACT_BUILD,'compact':getattr(u.build_overlay,'compact_overlay',False),
'business':[u.P.business_columns.__module__,u.P.business_hashes.__module__],'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_ui_fixes as r
r.configure()
U=r.U()
work=Path(sys.argv[1])
U.BASE=r.PARENT_IMAGE
NEW='sha256:'+'a'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(1 if args[-1]==U.BASE else 3).encode()
    if args[:3]==('docker','image','inspect'):return NEW.encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
folder=work/'public-r42-live-0123456789ab';folder.mkdir()
image,hashes=U.build_overlay(Path('.').resolve(),folder,'c'*40)
print(json.dumps({'image':image,'hashes':sorted(hashes),'files':list(U.FILES),'added':list(U.ADDED_FILES),'tools':list(U.TOOL_FILES)}))
'''


class PublicUiFixes(unittest.TestCase):
    def test_exact_live_r41_parent_and_minimal_delta(self):
        r = configured()
        live = json.dumps(json.loads((ROOT / 'handover/flat-base-r41-2026-11-16/live-result-summary.json').read_text()))
        for value in (release.PARENT_IMAGE, release.PARENT_DIRECTORY, release.PARENT_SOURCE, release.PARENT_RELEASE, release.PARENT_APP):
            self.assertIn(value, live, 'pinned from the owner-confirmed R41 result')
        self.assertEqual((r['parent'], r['image'], r['source'], r['directory'], r['release']),
                         ('jakh-demo-r41-live', release.PARENT_IMAGE, R41_SOURCE, 'public-r41-live-e072c5b93d87', 'jakh-demo-20261116-r41'))
        self.assertEqual(r['rollback'], ['jakh-demo-r41-live'], 'R41 stays the rollback parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r42-live', 'jakh-demo-20261117-r42', 'public-r42-live-', 'r42-control.tar.gz'))
        self.assertEqual(r['select'], 'update_public_ui_fixes.select_parent')
        self.assertEqual((r['files'], r['added']), (list(release.FILES), list(release.NEW_FILES)))
        self.assertEqual({k: v for k, v in r['versions'].items() if r['parent_versions'][k] != v}, release.VERSION_CHANGES)
        self.assertEqual(r['parent_versions']['jakh_core'], '20.0.2.30.4', 'R41 carries R40\'s versions')
        for name, version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r42_bytes('addons/' + name + '/__manifest__.py').decode())['version'], version)
        # The source candidate the fixes branch left for this release, carried exactly.
        candidate = ast.parse((ROOT / 'deploy/release/r40_ui_findings_candidate.py').read_text())
        values = {node.targets[0].id: ast.literal_eval(node.value) for node in candidate.body if isinstance(node, ast.Assign)}
        self.assertEqual((values['VERSION_CHANGES'], values['FILES'], values['NEW_FILES']),
                         (release.VERSION_CHANGES, release.FILES, release.NEW_FILES))
        target = [R42_SOURCE] if R42_SOURCE else []
        paths = subprocess.check_output(['git', 'diff', '--name-only', R41_SOURCE, *target, '--', 'addons'], cwd=ROOT, text=True).splitlines()
        if not R42_SOURCE:
            paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p}, set(release.FILES), 'R42 ships every runtime change since R41, nothing else')
        for path in release.FILES:
            self.assertFalse(path.endswith('.csv') or '/security/' in path, 'R42 changes no access rule: ' + path)
        self.assertEqual([p for p in release.FILES if '/migrations/' in p], ['addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py'])

    def test_builds_in_two_layers_on_the_one_layer_parent(self):
        import compact_overlay
        r = configured()
        self.assertIs(r['compact'], True)
        self.assertIs(r['build_is_r41_compact'], True, 'R41 replaced the build only for its own run')
        r40_tools = subprocess.check_output([sys.executable, '-B', '-c', 'import json,update_public_brand_grants as r;r.configure();print(json.dumps(r.U().TOOL_FILES))'],
                                            cwd=ROOT / 'deploy/release', text=True)
        self.assertEqual(r['tools'], json.loads(r40_tools), 'the reviewed tools stay R40\'s')
        self.assertEqual(r['d_tools'], r['tools'])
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
            overlay = (work / 'context/overlay.py').read_text()
            self.assertIn(repr(release.NEW_FILES), overlay)
            self.assertIn(repr(release.RELEASE), overlay)
            self.assertIn(repr(release.PARENT_IMAGE), overlay)
            self.assertEqual(built['hashes'], sorted(set(release.FILES) | set(built['tools'])))
            self.assertEqual(built['image'], 'sha256:' + 'a' * 64)

    def test_parent_window_stopped_apps_layers_and_company_names(self):
        M = release.chain()
        U = M.U
        evening = datetime.datetime(2026, 11, 17, 21, 30, tzinfo=datetime.timezone.utc)
        with mock.patch.object(release.datetime, 'datetime') as clock, mock.patch.object(U.P, 'exists') as exists:
            clock.now.return_value = evening
            with self.assertRaisesRegex(RuntimeError, 'outside 21:00-22:40 UTC'):
                release.select_parent(Path('/nonexistent'))
            exists.assert_not_called()
        for moment, refused in ((datetime.time(20, 59), False), (datetime.time(21, 0), True), (datetime.time(22, 40), True),
                                (datetime.time(22, 41), False), (datetime.time(6, 0), False)):
            now = datetime.datetime.combine(datetime.date(2026, 11, 17), moment, datetime.timezone.utc)
            with self.subTest(moment=moment):
                if refused:
                    self.assertRaises(RuntimeError, release.require_outside_reset_window, now)
                else:
                    release.require_outside_reset_window(now)
        r40, r39 = release.R41.PARENT_APP, release.R41.R39_APP
        self.assertEqual(release.STOPPED, {r40: release.R41.PARENT_IMAGE, r39: release.R41.R39_IMAGE})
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
            stopped = {r40: {'State': {'Running': False}, 'Image': release.R41.PARENT_IMAGE},
                       r39: {'State': {'Running': False}, 'Image': release.R41.R39_IMAGE}}
            good = ('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC')
            cases = [(good, stopped, 1, None),
                     (good, {r40: stopped[r40]}, 1, None),
                     (good, {}, 1, None),
                     (good, dict(stopped, **{r40: {'State': {'Running': True}, 'Image': release.R41.PARENT_IMAGE}}), 1, 'jakh-demo-r40-live must stay stopped'),
                     (good, dict(stopped, **{r39: {'State': {'Running': False}, 'Image': 'sha256:' + '9' * 64}}), 1, 'jakh-demo-r39-live must stay stopped'),
                     (good, stopped, 3, 'R41 has 3 image layers'),
                     (('My Company', 'Sandstone Contracting LLC'), stopped, 1, "rename it back to exactly 'Sandstone Fit-Out LLC'"),
                     (('Sandstone Fit-Out LLC', 'JAKH Contracting LLC'), stopped, 1, 'R42 expects')]
            for (main, sales), present, layers, refusal in cases:
                def inspect(name, present=present):
                    return {U.R.DB: db, release.PARENT_APP: app, **present}[name]
                with self.subTest(main=main, present=sorted(present), layers=layers, refusal=refusal), \
                        mock.patch.object(release, 'require_outside_reset_window'), \
                        mock.patch.object(U.P, 'exists', side_effect=lambda name, present=present: name == release.PARENT_APP or name in present), \
                        mock.patch.object(U.R, 'inspect', side_effect=inspect), \
                        mock.patch.object(U.R, 'run', return_value=str(layers).encode()), \
                        mock.patch.object(U.R, 'sql', side_effect=database(main, sales)), mock.patch.object(U.R, 'phase') as phase, \
                        mock.patch.object(M, 'select_parent', return_value=(release.PARENT_APP, release.PARENT_IMAGE, release.PARENT_RELEASE, {})) as exact:
                    if refusal:
                        with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                            release.select_parent(Path(directory))
                    else:
                        self.assertEqual(release.select_parent(Path(directory))[:2], (release.PARENT_APP, release.PARENT_IMAGE))
                        exact.assert_called_once()
                        self.assertIn('exact live R41 (1 image layer)', phase.call_args[0][0])

    def test_composed_acceptance_expects_the_versions_r42_installs(self):
        """Every module-version statement of the full composed acceptance, run against R42's versions.

        R39's first hosted run stopped on an inherited pin. R42 bumps jakh_core, jakh_portal and jakh_branding,
        which R39's and R40's tables pin; R42 rewrites both, and the unrewritten composition must fail.
        """
        code = r"""import ast,json,update_public_ui_fixes as r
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
        if isinstance(node,ast.Assign) and ('ir.module.module' in segment and 'latest_version' in segment or r.R41.R40.R39.VERSION_LITERAL.search(segment)):
            body.append(node);seen|=targets
        elif isinstance(node,ast.Assert) and reads&seen and not reads&{'r42_runtime','r42_last'}:
            body.append(node);ran.append(segment)
    exec(compile(ast.Module(body=body,type_ignores=[]),'composed-acceptance','exec'),{'env':{'ir.module.module':Registry(versions)}})
    return ran
ran=run(u.AFTER_UPGRADE_CHECK,u.VERSIONS)
results={}
parent=r.chain().PARENT_VERSIONS
tables={'r39':({n:u.VERSIONS[n] for n in r.R39_ADDONS},{n:parent[n] for n in r.R39_ADDONS}),
        'r40':({n:u.VERSIONS[n] for n in r.R41.R40.VERSION_CHANGES},r.R41.R40.VERSION_CHANGES)}
for old,(current,inherited) in tables.items():
    new='%s_expected=%r'%(old,current)
    assert u.AFTER_UPGRADE_CHECK.count(new)==1
    original=u.AFTER_UPGRADE_CHECK.replace(new,'%s_expected=%r'%(old,inherited))
    try:run(original,u.VERSIONS);unfixed='passed'
    except AssertionError as error:unfixed=str(error)
    try:r.R41.R40.R39.require_current_pins(original,u.VERSIONS);guard='passed'
    except RuntimeError as error:guard=str(error)
    results[old]={'unfixed':unfixed,'guard':guard}
print(json.dumps({'ran':ran,'results':results,'versions':u.VERSIONS}))"""
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['versions']['jakh_core'], '20.0.2.31.0')
        for term in ("ai_version=='20.0.1.4.2'", 'r39_versions==r39_expected', 'r40_versions==r40_expected', 'r42_versions==r42_expected'):
            self.assertTrue(any(term in line for line in result['ran']), (term, result['ran']))
        self.assertTrue(result['results']['r39']['unfixed'].startswith('R39 addon versions not installed'), result['results'])
        self.assertTrue(result['results']['r40']['unfixed'].startswith('R40 addon versions not installed'), result['results'])
        self.assertIn("'jakh_core': '20.0.2.30.4'", result['results']['r39']['guard'])
        self.assertIn("'jakh_portal': '20.0.3.0.4'", result['results']['r40']['guard'])

    def test_inherited_runtime_check_reads_under_the_r42_overlay(self):
        checks = configured()['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R39_ACCEPTANCE_JSON:', 'R40_ACCEPTANCE_JSON:', 'R41_ACCEPTANCE_JSON:', "'flat_base':flat_base", "'ui_fixes':ui_fixes"):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        r41 = checks.split('R40_ACCEPTANCE_JSON:', 1)[1].split('\n', 1)[1].split("print('R41_ACCEPTANCE_JSON:'", 1)[0]
        self.assertIn(release.R41_RUNTIME_UNDER, r41)
        self.assertIn(release.R42_TOOLS, r41)
        self.assertNotIn(release.R41_RUNTIME_LAST, checks)
        self.assertNotIn(release.R41_TOOLS, checks)
        head_r42 = release.UI_CHECK.split('r42_owner=', 1)[0]
        code = r41 + head_r42.split('\nfrom jakh_erp.addons', 1)[0] + '\n' + '\n'.join(
            line for line in head_r42.splitlines() if line.startswith(('r42_last', 'r42_runtime', "             'files'", 'assert (r42_runtime')))
        with tempfile.TemporaryDirectory() as directory:
            runtime, scripts = Path(directory) / 'runtime', Path(directory) / 'scripts'
            runtime.mkdir(); scripts.mkdir()
            ref = 'c' * 40
            r40 = {'release': release.R41.PARENT_RELEASE, 'source_commit': R40_SOURCE, 'files': []}
            r42 = {'release': release.RELEASE, 'source_commit': ref, 'parent_image_id': release.PARENT_IMAGE, 'files': [{'path': p} for p in release.FILES]}
            cases = [([r40, r42], ref, None),
                     # The R41 image itself (no R42 overlay on top of R40's): refused.
                     ([dict(r40, release='jakh-demo-20261115-r39', source_commit='b' * 40), r40], R40_SOURCE, 'R41 must carry the R40 runtime unchanged'),
                     ([r40, r42], R40_SOURCE, 'R42 must carry the tools of its own release commit'),
                     ([dict(r40, release='jakh-demo-20261115-r39'), r42], ref, 'R41 must carry the R40 runtime unchanged'),
                     ([r40, dict(r42, parent_image_id='sha256:' + '0' * 64)], ref, 'R42 overlay differs'),
                     ([r40, dict(r42, files=r42['files'][:-1])], ref, 'R42 overlay differs')]
            for overlays, tool_source, refusal in cases:
                (runtime / 'runtime-manifest.json').write_text(json.dumps({'files': [{}] * 3, 'sourceOverlays': overlays}))
                (scripts / 'tool-overlay-manifest.json').write_text(json.dumps({'source_commit': tool_source, 'files': {'a': {}}}))
                program = code.replace('/opt/jakh-runtime', str(runtime)).replace('/opt/jakh/scripts', str(scripts))
                names = {'json': json, 'Path': Path, 'print': lambda *a: None,
                         **{k: k for k in ('recording_settings', 'apps_page', 'portal_views', 'portal_styles', 'portal_members', 'ai_review', 'speed_review', 'brand')}}
                with self.subTest(refusal=refusal):
                    if refusal:
                        with self.assertRaisesRegex(AssertionError, re.escape(refusal)):
                            exec(compile(program, 'r41-r42-runtime', 'exec'), names)
                    else:
                        exec(compile(program, 'r41-r42-runtime', 'exec'), names)
                        self.assertEqual(names['flat_base']['runtime_release'], release.R41.PARENT_RELEASE)
                        self.assertEqual(names['r42_runtime']['files'], sorted(release.FILES))

    def test_r42_check_is_read_only_and_reads_only_defined_names(self):
        checks = configured()['checks']
        added = checks.split("print('R41_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1]
        self.assertEqual(added, release.UI_CHECK)
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', '.commit(', 'update_field_translations', 'fill_all', '_take(', 'send_mail'):
            self.assertNotIn(term, added)
        self.assertLess(added.index('_render_field('), added.index('env.cr.rollback()'))
        self.assertLess(added.index('env.cr.rollback()'), added.index("print('ERP_REVIEW_JSON:'"))
        import builtins
        head = checks[:checks.index(added)]
        defined = set(dir(builtins)) | {'env'}
        for node in ast.walk(ast.parse(head)):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                defined.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                defined.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
        tree = ast.parse(added)
        read = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
        assigned = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        assigned |= {(alias.asname or alias.name).split('.')[0] for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
        self.assertEqual(read - assigned - defined, set())
        self.assertLessEqual({'json', 'api', 'r41_runtime', 'flat_base', 'brand'}, defined)
        for literal in ("'jakh_operations.cost_snapshot_document'", "'purchase.email_template_edi_purchase_done'", "'17/11/2026'",
                        "'%d/%m/%Y'", "'jakhDateLocale'", '\'"en-AE"\'', "'web.layout'", "[@dir='auto']", "'مهام'"):
            self.assertIn(literal, added)

    def test_task_label_exception_allows_only_the_default_wording_fill(self):
        old, new = '2026-11-16T19:30:00', '2026-11-17T10:00:00'
        before = {'1': [{'en_US': 'Tasks'}, 2, old], '2': [{'en_US': 'المهام', 'ar_001': 'المهام'}, 5, old],
                  '3': [{'en_US': 'Activities'}, 2, old], '4': [None, 2, old], '5': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 2, old]}
        after = dict(before, **{'1': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 1, new], '2': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 1, new]})
        summary = release.compare_task_labels(before, after)
        self.assertEqual((summary['projects'], summary['labels_filled'], summary['unchanged']), (5, 2, 3))
        refusals = {'typed label renamed': dict(after, **{'3': [{'en_US': 'Activities', 'ar_001': 'مهام'}, 1, new]}),
                    'partial fill': dict(after, **{'1': [{'en_US': 'Tasks', 'ar_001': 'المهام'}, 1, new]}),
                    'not the upgrade user': dict(after, **{'1': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 2, new]}),
                    'not later': dict(after, **{'1': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 1, old]}),
                    'other project touched': dict(after, **{'3': [{'en_US': 'Activities'}, 1, new]}),
                    'empty label filled': dict(after, **{'4': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 1, new]}),
                    'project removed': {k: v for k, v in after.items() if k != '5'},
                    'project added': dict(after, **{'6': [{'en_US': 'Tasks'}, 1, new]})}
        for name, rows in refusals.items():
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                release.compare_task_labels(before, rows)

    def test_business_comparison_wrappers(self):
        calls = []
        strict = {'project_project': ['id', 'name', 'label_tasks', 'write_uid', 'write_date', 'x_custom'], 'account_move': ['id', 'amount_total']}
        rows = iter([json.dumps({'1': [{'en_US': 'Tasks'}, 2, '2026-11-16T19:30:00']}),
                     json.dumps({'1': [{'en_US': 'Tasks', 'ar_001': 'مهام'}, 1, '2026-11-17T10:00:00']})])
        U = release.U()
        with mock.patch.dict(release._BUSINESS, {'columns': lambda db, user: json.loads(json.dumps(strict)),
                                                 'hashes': lambda db, user, columns: calls.append(columns) or {'project_project': 'same'}}), \
                mock.patch.object(U.R, 'sql', side_effect=lambda db, user, query: next(rows)), \
                mock.patch.dict(release.TASK_LABELS, clear=True), mock.patch.dict(release._TASK_LABEL_BEFORE, clear=True):
            columns = release.business_columns('clone-db', 'owner')
            self.assertEqual(columns['project_project'], ['id', 'name', 'x_custom'], 'only the three label columns leave the strict hash')
            self.assertEqual(columns['account_move'], strict['account_move'])
            self.assertEqual(release.business_hashes('clone-db', 'owner', columns), {'project_project': 'same'})
            self.assertNotIn('clone-db', release.TASK_LABELS)
            release.business_hashes('clone-db', 'owner', columns)
            self.assertEqual(release.TASK_LABELS['clone-db']['labels_filled'], 1)
            self.assertEqual(calls, [columns, columns])
        with mock.patch.dict(release._BUSINESS, {'columns': lambda db, user: {'project_project': ['id', 'name']}}):
            with self.assertRaisesRegex(RuntimeError, 'task label columns'):
                release.business_columns('clone-db', 'owner')
        r = configured()
        self.assertEqual(r['business'], ['update_public_ui_fixes', 'update_public_ui_fixes'])

    def test_demo_phase_requires_r42_acceptance_and_the_label_check(self):
        good = {'acceptance': {'flat_base': {'runtime_release': release.R41.PARENT_RELEASE, 'runtime_source': R40_SOURCE},
                               'ui_fixes': {'versions': release.VERSION_CHANGES, 'runtime': {'release': release.RELEASE},
                                            'english_dates': {'governed_pdf': {'period_end': '31/10/2026'}, 'mail': {'date': '23/11/2026'}}}}}
        labels = {'projects': 4, 'labels_filled': 2}
        bad_fixes = json.loads(json.dumps(good)); bad_fixes['acceptance']['ui_fixes']['versions'] = {'jakh_core': '20.0.2.30.4'}
        no_pdf = json.loads(json.dumps(good)); no_pdf['acceptance']['ui_fixes']['english_dates'].pop('governed_pdf')
        old_runtime = json.loads(json.dumps(good)); old_runtime['acceptance']['flat_base']['runtime_release'] = 'jakh-demo-20261115-r39'
        for result, label_check, ok in ((good, labels, True), (good, None, False), (bad_fixes, labels, False),
                                        (no_pdf, labels, False), (old_runtime, labels, False)):
            with self.subTest(ok=ok, labels=label_check), \
                    mock.patch.object(release.R41.R40, 'enrich_demo', return_value=json.loads(json.dumps(result))) as inherited, \
                    mock.patch.dict(release.TASK_LABELS, {'db': label_check} if label_check else {}, clear=True):
                if ok:
                    out = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual(out['task_label_upgrade'], labels)
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    with self.assertRaises(RuntimeError):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script = r42_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r41 = subprocess.check_output(['git', 'show', R41_SOURCE + ':deploy/release/run_public_flat_base.sh'], cwd=ROOT, text=True)
        r41_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r41, re.M))
        r41_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r41)}
        self.assertEqual(paths, r41_paths | set(release.FILES) | {UPDATER})
        for path in r41_paths:
            self.assertEqual(hashes[path], r41_hashes[path], 'inherited tools are byte-identical to R41: ' + path)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r42_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-ui-fixes-', '--wait --collect', UPDATER + '" \\\n      --source', 'UI fixes update service:',
                     'Expected the full reviewed R42 UI fixes commit.', 'Run this in Google Cloud Shell, not on the VM.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in paths:
                p = target / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(r42_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('R42', r.stdout)


if __name__ == '__main__':
    unittest.main()
