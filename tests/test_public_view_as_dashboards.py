"""R44 shows every View-as position's data on its dashboard, on the exact live R43, in two more layers."""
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
import update_public_view_as_dashboards as release  # noqa: E402

UPDATER = 'deploy/release/update_public_view_as_dashboards.py'
TRANSPORT = 'deploy/release/run_public_view_as_dashboards.sh'
R43_SOURCE = '213a3960bb338705d7cac0815c340190ee105593'
R42_SOURCE = '41b7ccd300143a0777cb1c79aceb266a9f39bcfd'
R40_SOURCE = 'f777eca5cdcb3076399e9e612b22463ed102044c'
# Once committed, R44 is checked against its own release commit (the last one to change its controller or
# transport), so later releases built in the same tree never alter its evidence.
R44_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER, TRANSPORT], cwd=ROOT, text=True).strip()
if R44_SOURCE and subprocess.run(['git', 'diff', '--quiet', R44_SOURCE, '--', UPDATER, TRANSPORT], cwd=ROOT).returncode:
    R44_SOURCE = ''  # Being edited: check the working tree until it is committed.


def r44_bytes(path):
    if R44_SOURCE:
        return subprocess.check_output(['git', 'show', R44_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_view_as_dashboards as r
r.configure();m=r.chain();u=m.U;d=r.R43.R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'d_tools':d.TOOL_FILES,
'versions':u.VERSIONS,'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'app_args':u.P.app_args.__module__+'.'+u.P.app_args.__name__,
'build_is_compact':u.build_overlay is r.R43.R42.R41.COMPACT_BUILD,'compact':getattr(u.build_overlay,'compact_overlay',False),
'business':[u.P.business_columns.__module__,u.P.business_hashes.__module__],'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_view_as_dashboards as r
r.configure()
U=r.U()
work=Path(sys.argv[1])
U.BASE=r.PARENT_IMAGE
NEW='sha256:'+'a'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(5 if args[-1]==U.BASE else 7).encode()
    if args[:3]==('docker','image','inspect'):return NEW.encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
folder=work/'public-r44-live-0123456789ab';folder.mkdir()
image,hashes=U.build_overlay(Path('.').resolve(),folder,'c'*40)
print(json.dumps({'image':image,'hashes':sorted(hashes),'files':list(U.FILES),'added':list(U.ADDED_FILES),'tools':list(U.TOOL_FILES)}))
'''


class PublicViewAsDashboards(unittest.TestCase):
    def test_exact_live_r43_parent_and_minimal_delta(self):
        r = configured()
        self.assertEqual((r['parent'], r['image'], r['source'], r['directory'], r['release']),
                         ('jakh-demo-r43-live', 'sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c',
                          R43_SOURCE, 'public-r43-live-5f788cf5b093', 'jakh-demo-20261117-r43'))
        r43_commit = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', 'deploy/release/update_public_walkthrough_fixes.py',
                                              'deploy/release/run_public_walkthrough_fixes.sh'], cwd=ROOT, text=True).strip()
        self.assertEqual(r43_commit, R43_SOURCE, "the parent is R43's own release commit")
        self.assertEqual(r['rollback'], ['jakh-demo-r43-live'], 'R43 stays the rollback parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r44-live', 'jakh-demo-20261118-r44', 'public-r44-live-', 'r44-control.tar.gz'))
        self.assertEqual(r['select'], 'update_public_view_as_dashboards.select_parent')
        self.assertEqual(r['hook'], 'update_public_view_as_dashboards.enrich_demo')
        self.assertEqual((r['files'], r['added']), (list(release.FILES), list(release.NEW_FILES)))
        self.assertEqual({k: v for k, v in r['versions'].items() if r['parent_versions'][k] != v}, release.VERSION_CHANGES)
        self.assertEqual(r['parent_versions']['jakh_core'], '20.0.2.32.0', 'R43 is the parent')
        for name, version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r44_bytes('addons/' + name + '/__manifest__.py').decode())['version'], version)
        target = [R44_SOURCE] if R44_SOURCE else []
        paths = subprocess.check_output(['git', 'diff', '--name-only', R43_SOURCE, *target, '--', 'addons'], cwd=ROOT, text=True).splitlines()
        if not R44_SOURCE:
            paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p}, set(release.FILES), 'R44 ships every runtime change since R43, nothing else')
        for path in release.FILES:
            self.assertFalse(path.endswith('.csv') or '/security/' in path, 'R44 changes no access rule: ' + path)
            # Data files: only the owner-approved Documentation articles and the UAE leave types (18 November 2026).
            if '/data/' in path:
                self.assertIn(path, ('addons/jakh_core/data/documentation/handbook.json', 'addons/jakh_resources/data/uae_leave_types.xml'))
        # The only upgrade step fills task stage names (project_task_type, not a protected table), never a project's label.
        # Upgrade steps: the task-stage wording (core) and switching off the schedules of disabled automation rules (designer).
        self.assertEqual(sorted(p for p in release.FILES if '/migrations/' in p),
                         ['addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py', 'addons/jakh_designer/migrations/20.0.1.3.0/post-automation.py'])
        # New files are exactly the runtime files R43 did not have (the features' new models, views and assets).
        absent = tuple(p for p in release.FILES if subprocess.run(['git', 'cat-file', '-e', R43_SOURCE + ':' + p], cwd=ROOT,
                                                                  capture_output=True).returncode)
        self.assertEqual(release.NEW_FILES, absent)
        self.assertIn('addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py', release.NEW_FILES)
        step = r44_bytes('addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py').decode()
        self.assertIn('fill_stages(', step)
        self.assertNotIn('fill_all(', step)
        protected = subprocess.check_output([sys.executable, '-B', '-c', 'import update_public_view_as_dashboards as r;r.configure();print(" ".join(r.U().R.TABLES))'],
                                            cwd=ROOT / 'deploy/release', text=True).split()
        self.assertIn('project_project', protected)
        self.assertNotIn('project_task_type', protected)

    def test_builds_in_two_layers_on_the_five_layer_parent(self):
        import compact_overlay
        r = configured()
        self.assertIs(r['compact'], True)
        self.assertIs(r['build_is_compact'], True)
        r43_tools = subprocess.check_output([sys.executable, '-B', '-c', 'import json,update_public_walkthrough_fixes as r;r.configure();print(json.dumps(r.U().TOOL_FILES))'],
                                            cwd=ROOT / 'deploy/release', text=True)
        self.assertEqual(r['tools'], json.loads(r43_tools) + [release.DASHBOARDS_TOOL] + [release.FEATURE_TOOLS[f] for f in release.FEATURES
                                                                                          if f in release.FEATURE_TOOLS], "R43's tools and R44's demo phases")
        self.assertEqual(r['d_tools'], r['tools'], 'the tool check inside the image expects the same list')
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
            for value in (release.NEW_FILES, release.RELEASE, release.PARENT_IMAGE):
                self.assertIn(repr(value), overlay)
            self.assertEqual(built['hashes'], sorted(set(release.FILES) | set(built['tools'])))
            self.assertIn(release.DASHBOARDS_TOOL, built['hashes'])

    def test_parent_window_stopped_apps_layers_and_company_names(self):
        M = release.chain()
        U = M.U
        evening = datetime.datetime(2026, 11, 19, 21, 30, tzinfo=datetime.timezone.utc)
        with mock.patch.object(release.datetime, 'datetime') as clock, mock.patch.object(U.P, 'exists') as exists:
            clock.now.return_value = evening
            with self.assertRaisesRegex(RuntimeError, 'outside 21:00-22:40 UTC'):
                release.select_parent(Path('/nonexistent'))
            exists.assert_not_called()
        for moment, refused in ((datetime.time(20, 59), False), (datetime.time(21, 0), True), (datetime.time(22, 40), True),
                                (datetime.time(22, 41), False), (datetime.time(6, 0), False)):
            now = datetime.datetime.combine(datetime.date(2026, 11, 19), moment, datetime.timezone.utc)
            with self.subTest(moment=moment):
                if refused:
                    self.assertRaises(RuntimeError, release.require_outside_reset_window, now)
                else:
                    release.require_outside_reset_window(now)
        r42, r41, r40, r39 = 'jakh-demo-r42-live', 'jakh-demo-r41-live', 'jakh-demo-r40-live', 'jakh-demo-r39-live'
        self.assertEqual(release.STOPPED, {r42: release.R43.PARENT_IMAGE, r41: release.R43.R42.PARENT_IMAGE,
                                           r40: release.R43.R42.R41.PARENT_IMAGE, r39: release.R43.R42.R41.R39_IMAGE})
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
            stopped = {name: {'State': {'Running': False}, 'Image': image} for name, image in release.STOPPED.items()}
            good = ('Sandstone Fit-Out LLC', 'Sandstone Contracting LLC')
            cases = [(good, stopped, 5, None),
                     (good, {r42: stopped[r42]}, 5, None),
                     (good, {}, 5, None),
                     (good, dict(stopped, **{r42: {'State': {'Running': True}, 'Image': release.R43.PARENT_IMAGE}}), 5, 'jakh-demo-r42-live must stay stopped'),
                     (good, dict(stopped, **{r41: {'State': {'Running': False}, 'Image': 'sha256:' + '9' * 64}}), 5, 'jakh-demo-r41-live must stay stopped'),
                     (good, stopped, 3, 'R43 has 3 image layers'),
                     (('My Company', 'Sandstone Contracting LLC'), stopped, 5, "rename it back to exactly 'Sandstone Fit-Out LLC'"),
                     (('Sandstone Fit-Out LLC', 'JAKH Contracting LLC'), stopped, 5, 'R44 expects')]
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
                        self.assertIn('exact live R43 (5 image layers)', phase.call_args[0][0])

    def test_composed_acceptance_expects_the_versions_r44_installs(self):
        """Every module-version statement of the composed acceptance, run against R44's versions; the inherited
        R39, R40, R42 and R43 tables rewritten, and the unrewritten composition refused by the run and by the guard."""
        code = r"""import ast,json,update_public_view_as_dashboards as r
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
        if isinstance(node,ast.Assign) and ('ir.module.module' in segment and 'latest_version' in segment or r.R43.R42.R41.R40.R39.VERSION_LITERAL.search(segment)):
            body.append(node);seen|=targets
        elif isinstance(node,ast.Assert) and reads&seen and not reads&{'r42_runtime','r42_last','r43_runtime','r43_last','r44_runtime','r44_last','r44_period','r44_demo'}:
            body.append(node);ran.append(segment)
    exec(compile(ast.Module(body=body,type_ignores=[]),'composed-acceptance','exec'),{'env':{'ir.module.module':Registry(versions)}})
    return ran
ran=run(u.AFTER_UPGRADE_CHECK,u.VERSIONS)
results={}
parent=r.chain().PARENT_VERSIONS
tables={'r39':r.R39_ADDONS,'r40':tuple(r.R43.R42.R41.R40.VERSION_CHANGES),'r42':tuple(r.R43.R42.VERSION_CHANGES),'r43':tuple(r.R43.VERSION_CHANGES)}
for old,names in tables.items():
    new='%s_expected=%r'%(old,{n:u.VERSIONS[n] for n in names})
    assert u.AFTER_UPGRADE_CHECK.count(new)==1,new
    original=u.AFTER_UPGRADE_CHECK.replace(new,'%s_expected=%r'%(old,{n:parent[n] for n in names}))
    try:run(original,u.VERSIONS);unfixed='passed'
    except AssertionError as error:unfixed=str(error)
    try:r.R43.R42.R41.R40.R39.require_current_pins(original,u.VERSIONS);guard='passed'
    except RuntimeError as error:guard=str(error)
    results[old]={'unfixed':unfixed,'guard':guard}
print(json.dumps({'ran':ran,'results':results,'versions':u.VERSIONS}))"""
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['versions']['jakh_core'], '20.0.2.33.0')
        for term in ("ai_version=='20.0.1.4.2'", 'r39_versions==r39_expected', 'r40_versions==r40_expected', 'r42_versions==r42_expected',
                     'r43_versions==r43_expected', 'r44_versions==r44_expected'):
            self.assertTrue(any(term in line for line in result['ran']), (term, result['ran']))
        for old, label in (('r39', 'R39'), ('r40', 'R40'), ('r42', 'R42'), ('r43', 'R43')):
            self.assertTrue(result['results'][old]['unfixed'].startswith(label + ' addon versions not installed'), result['results'])
            self.assertIn("'jakh_core': '20.0.2.32.0'", result['results'][old]['guard'])

    def test_inherited_runtime_checks_read_under_the_r44_overlay(self):
        checks = configured()['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R39_ACCEPTANCE_JSON:', 'R40_ACCEPTANCE_JSON:', 'R41_ACCEPTANCE_JSON:', 'R42_ACCEPTANCE_JSON:',
                     'R43_ACCEPTANCE_JSON:', "'flat_base':flat_base", "'ui_fixes':ui_fixes", "'walkthrough_fixes':walkthrough_fixes",
                     "'view_as_dashboards':view_as_dashboards"):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        for statement in (release.R43_RUNTIME_UNDER, release.R42_RUNTIME_UNDER_R44, release.R41_RUNTIME_UNDER_R44, release.R43.R42.R42_TOOLS):
            self.assertEqual(checks.count(statement), 1, statement)
        for statement in (release.R43_RUNTIME_LAST, release.R42_RUNTIME_UNDER_R43, release.R41_RUNTIME_UNDER_R43, release.R43.R42.R41_TOOLS):
            self.assertNotIn(statement, checks)
        r41 = checks.split('R40_ACCEPTANCE_JSON:', 1)[1].split('\n', 1)[1].split("print('R41_ACCEPTANCE_JSON:'", 1)[0]
        r42 = checks.split("print('R41_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1].split("print('R42_ACCEPTANCE_JSON:'", 1)[0]
        r43 = checks.split("print('R42_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1].split("print('R43_ACCEPTANCE_JSON:'", 1)[0]
        head_r42 = r42.split('r42_owner=', 1)[0]
        head_r43 = r43.split('r43_owner=', 1)[0]
        head_r44 = release.DASHBOARD_CHECK.split('# The twelve-month period', 1)[0]

        def runtime_lines(text, prefix):
            return '\n'.join(line for line in text.splitlines() if line.startswith((prefix + '_last', prefix + '_runtime', "             'files'", 'assert (%s_runtime' % prefix)))
        code = r41 + '\n' + runtime_lines(head_r42, 'r42') + '\n' + runtime_lines(head_r43, 'r43') + '\n' + runtime_lines(head_r44, 'r44')
        with tempfile.TemporaryDirectory() as directory:
            runtime, scripts = Path(directory) / 'runtime', Path(directory) / 'scripts'
            runtime.mkdir(); scripts.mkdir()
            ref = 'c' * 40
            r40 = {'release': release.R43.R42.R41.PARENT_RELEASE, 'source_commit': R40_SOURCE, 'files': []}
            r42o = {'release': release.R43.R42.RELEASE, 'source_commit': R42_SOURCE, 'parent_image_id': release.R43.R42.PARENT_IMAGE,
                    'files': [{'path': p} for p in release.R43.R42.FILES]}
            r43o = {'release': release.R43.RELEASE, 'source_commit': R43_SOURCE, 'parent_image_id': release.R43.PARENT_IMAGE,
                    'files': [{'path': p} for p in release.R43.FILES]}
            r44o = {'release': release.RELEASE, 'source_commit': ref, 'parent_image_id': release.PARENT_IMAGE, 'files': [{'path': p} for p in release.FILES]}
            cases = [([r40, r42o, r43o, r44o], ref, None),
                     # The R43 image itself (no R44 overlay on top): refused.
                     ([dict(r40, release='x'), r40, r42o, r43o], R43_SOURCE, 'R41 must carry the R40 runtime unchanged'),
                     ([r40, r42o, r43o, r44o], R43_SOURCE, 'R42 must carry the tools of its own release commit'),
                     ([r40, dict(r42o, files=r42o['files'][:-1]), r43o, r44o], ref, 'R42 overlay differs'),
                     ([r40, r42o, dict(r43o, files=r43o['files'][:-1]), r44o], ref, 'R43 overlay differs'),
                     ([r40, r42o, r43o, dict(r44o, parent_image_id='sha256:' + '0' * 64)], ref, 'R44 overlay differs'),
                     ([r40, r42o, r43o, dict(r44o, files=r44o['files'][:-1])], ref, 'R44 overlay differs')]
            for overlays, tool_source, refusal in cases:
                (runtime / 'runtime-manifest.json').write_text(json.dumps({'files': [{}] * 3, 'sourceOverlays': overlays}))
                (scripts / 'tool-overlay-manifest.json').write_text(json.dumps({'source_commit': tool_source, 'files': {'a': {}}}))
                program = code.replace('/opt/jakh-runtime', str(runtime)).replace('/opt/jakh/scripts', str(scripts))
                names = {'json': json, 'Path': Path, 'print': lambda *a: None,
                         **{k: k for k in ('recording_settings', 'apps_page', 'portal_views', 'portal_styles', 'portal_members', 'ai_review', 'speed_review', 'brand')}}
                with self.subTest(refusal=refusal):
                    if refusal:
                        with self.assertRaisesRegex(AssertionError, re.escape(refusal)):
                            exec(compile(program, 'r41-r44-runtime', 'exec'), names)
                    else:
                        exec(compile(program, 'r41-r44-runtime', 'exec'), names)
                        self.assertEqual(names['flat_base']['runtime_release'], release.R43.R42.R41.PARENT_RELEASE)
                        self.assertEqual(names['r43_runtime']['files'], sorted(release.R43.FILES))
                        self.assertEqual(names['r44_runtime']['files'], sorted(release.FILES))

    def test_r44_check_is_read_only_and_reads_only_defined_names(self):
        checks = configured()['checks']
        added = checks.split("print('R43_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1]
        self.assertEqual(added, release.r44_check())
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', '.commit(', '_demonstration_user(', '_apply_access(',
                     'action_apply', 'send_mail', 'fixes.run', 'get_param('):
            self.assertNotIn(term, release.DASHBOARD_CHECK)
        # Every feature's check is its own read-only block: it never commits and ends by rolling back; a check that must
        # try a refused action (admin-only delete, the View-as refusal) does so inside savepoints only.
        for feature in release.FEATURES:
            block = release.feature_check(feature)
            self.assertIn(block, added)
            self.assertNotIn('.commit(', block, feature)
            self.assertNotIn('fixes.run', block, feature)
            # Its last top-level rollback is followed by nothing but its result, r44_<feature> = {...}.
            statements = ast.parse(block).body
            rollbacks = [index for index, node in enumerate(statements) if isinstance(node, ast.Expr)
                         and ast.unparse(node.value) == 'env.cr.rollback()']
            self.assertTrue(rollbacks, feature)
            for node in statements[rollbacks[-1] + 1:]:
                self.assertTrue(isinstance(node, ast.Assign) and [ast.unparse(t) for t in node.targets] == ['r44_%s' % feature],
                                (feature, ast.unparse(node)[:80]))
            self.assertIn('r44_%s' % feature, block)
            for term in ('.write(', '.create(', '.unlink('):
                if term in block:
                    self.assertIn('savepoint', block, (feature, term))
        self.assertEqual(added.count("print('ERP_REVIEW_JSON:'"), 1)
        self.assertLess(added.index("get_data()"), added.index('env.cr.rollback()'))
        self.assertLess(added.rindex('env.cr.rollback()'), added.index("print('ERP_REVIEW_JSON:'"))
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
        assigned |= {arg.arg for node in ast.walk(tree) if isinstance(node, (ast.Lambda, ast.comprehension)) for arg in getattr(getattr(node, 'args', None), 'args', [])}
        assigned |= {target.id for node in ast.walk(tree) if isinstance(node, ast.comprehension) for target in ast.walk(node.target) if isinstance(target, ast.Name)}
        # A feature check may define a helper function (its name and parameters) and name a caught exception.
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        assigned |= {node.name for node in functions}
        assigned |= {arg.arg for node in functions for arg in node.args.args + node.args.kwonlyargs + node.args.posonlyargs}
        assigned |= {node.name for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler) and node.name}
        for node in functions:
            self.assertTrue(node.name.startswith('r44'), 'feature helpers carry the r44 prefix: ' + node.name)
        self.assertEqual(read - assigned - defined, set())
        self.assertLessEqual({'json', 'r41_runtime', 'flat_base', 'brand', 'ui_fixes', 'walkthrough_fixes'}, defined)
        for literal in ("'twelve_months'", "'12 months'", "'أساس الاحتساب'", "'Calculation basis'", "'cids'", "'commercial_manager'",
                        "session.pop('portal_counters', None)", "_open_companies(str(demo.company_id.id))", "'ar_001'"):
            self.assertIn(literal, added)
        # The switch's source holds what the acceptance looks for.
        switch = (ROOT / 'addons/jakh_branding/controllers/view_as.py').read_text()
        for literal in ("session.pop('portal_counters', None)", "_open_companies(str(demo.company_id.id))", "COMPANIES_COOKIE = 'cids'"):
            self.assertIn(literal, switch)

    def test_demo_phase_requires_every_acceptance_the_label_check_r43_replay_and_its_verification(self):
        versions = configured()['versions']
        good = {'acceptance': {'flat_base': {'runtime_release': release.R43.R42.R41.PARENT_RELEASE, 'runtime_source': R40_SOURCE},
                               'ui_fixes': {'versions': {n: versions[n] for n in release.R43.R42.VERSION_CHANGES}, 'runtime': {'release': release.R43.R42.RELEASE},
                                            'english_dates': {'governed_pdf': {'period_end': '31/10/2026'}, 'mail': {'date': '23/11/2026'}}},
                               'walkthrough_fixes': {'versions': {n: versions[n] for n in release.R43.VERSION_CHANGES}, 'runtime': {'release': release.R43.RELEASE},
                                                     'cvr': {'lines': 3}, 'native_wording': False},
                               'view_as_dashboards': {'versions': release.VERSION_CHANGES, 'runtime': {'release': release.RELEASE},
                                                      'default_period': 'twelve_months', 'commercial_readers': {'staff.commercial_manager': [4803700.0]},
                                                      'dashboards_loaded': {'cfo': 'view-as.cfo'}, 'cvr_tab_arabic': True},
                               'r44_features': {feature: {'checked': True} for feature in release.FEATURES}}}
        replayed = {'already_present': True, 'mail_queued': False}
        replay_verified = {'new_rows_created': 0, 'view_as_assignments_left': 0, 'show_codes_left': 0}
        applied = {'mail_queued': False, 'invitations_sent': False, 'accounting_and_project_facts_unchanged': True, 'colleagues': {'cfo': 77}}
        verified = {'new_rows_created': 0, 'dashboards_without_figures': 0, 'dashboards': {'cfo': {}}, 'show_order_lines_left': 0,
                    'portals': {'portal.client': 1, 'portal.consultant': 1, 'portal.subcontractor': 1, 'portal.supplier': 2}}

        def changed(path, value, base=good):
            result = json.loads(json.dumps(base))
            target = result
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            return result
        ok = {'labels_filled': 0}
        cases = [(good, ok, replayed, replay_verified, applied, verified, None),
                 (good, None, replayed, replay_verified, applied, verified, 'task label comparison'),
                 (good, {'labels_filled': 2}, replayed, replay_verified, applied, verified, 'task label comparison'),
                 (changed(('acceptance', 'ui_fixes', 'versions'), release.R43.R42.VERSION_CHANGES), ok, replayed, replay_verified, applied, verified, 'R42 acceptance'),
                 (changed(('acceptance', 'walkthrough_fixes', 'versions'), release.R43.VERSION_CHANGES), ok, replayed, replay_verified, applied, verified, 'R43 acceptance'),
                 (changed(('acceptance', 'view_as_dashboards', 'default_period'), 'month'), ok, replayed, replay_verified, applied, verified, 'R44 acceptance'),
                 (changed(('acceptance', 'view_as_dashboards', 'commercial_readers'), {}), ok, replayed, replay_verified, applied, verified, 'R44 acceptance'),
                 (changed(('acceptance', 'flat_base', 'runtime_release'), 'x'), ok, replayed, replay_verified, applied, verified, 'R40 runtime'),
                 (good, ok, dict(replayed, already_present=False), replay_verified, applied, verified, 'did not replay unchanged'),
                 (good, ok, replayed, dict(replay_verified, view_as_assignments_left=2), applied, verified, 'did not replay unchanged'),
                 (good, ok, replayed, replay_verified, dict(applied, mail_queued=True), verified, 'not applied and verified'),
                 (good, ok, replayed, replay_verified, dict(applied, accounting_and_project_facts_unchanged=False), verified, 'not applied and verified'),
                 (good, ok, replayed, replay_verified, dict(applied, colleagues={}), verified, 'not applied and verified'),
                 (good, ok, replayed, replay_verified, applied, dict(verified, dashboards_without_figures=1), 'not applied and verified'),
                 (good, ok, replayed, replay_verified, applied, dict(verified, portals={'portal.client': 0}), 'not applied and verified'),
                 (good, ok, replayed, replay_verified, applied, dict(verified, new_rows_created=3), 'not applied and verified')]
        # Every feature's acceptance, demo phase and verification, then every phase verified again after the last one.
        tools = [feature for feature in release.FEATURES if feature in release.FEATURE_TOOLS]
        done = {'mail_queued': False, 'invitations_sent': False, 'accounting_and_project_facts_unchanged': True}
        # The expense phase reports its own accounting (R44's one reviewed exception).
        ledger = dict(done, accounting_and_project_facts_unchanged=False, existing_accounting_unchanged=True,
                      project_control_unchanged=True, accounting_created={'entries': 2})
        checked = {'new_rows_created': 0, 'read_only_transaction': True}
        everything = (good, ok, replayed, replay_verified, applied, verified)
        cases += [(changed(('acceptance', 'r44_features'), {}), *everything[1:], 'did not verify these features'),
                  (changed(('acceptance', 'r44_features', release.FEATURES[0]), {}), *everything[1:], 'did not verify these features: ' + release.FEATURES[0]),
                  (*everything, 'demo phase was not applied and verified exactly', {'done': dict(done, mail_queued=True)}),
                  (*everything, 'demo phase was not applied and verified exactly', {'done': dict(done, accounting_and_project_facts_unchanged=False)}),
                  (*everything, 'demo phase was not applied and verified exactly', {'checked': dict(checked, read_only_transaction=False)}),
                  (*everything, 'demo phase was not applied and verified exactly', {'checked': dict(checked, new_rows_created=1)}),
                  (*everything, 'no longer verifies after the later phases', {'final': dict(checked, new_rows_created=1)}),
                  (*everything, 'view_as_dashboards demo phase no longer verifies', {'final_dashboards': dict(verified, dashboards_without_figures=2)})]
        U = release.U()
        for result, labels, replay_result, replay_check, applied_result, verified_result, refusal, *extra in cases:
            extra = extra[0] if extra else {}
            sequence = [replay_result, replay_check, applied_result, verified_result]
            for _feature in tools:
                sequence += [extra.get('done', ledger if _feature in release.ACCOUNTING_PHASES else done), extra.get('checked', checked)]
            sequence += [extra.get('final_dashboards', verified_result)] + [extra.get('final', checked) for _feature in tools]
            answers = iter(sequence)
            with self.subTest(refusal=refusal), \
                    mock.patch.object(release.R43.R42.R41.R40, 'enrich_demo', return_value=json.loads(json.dumps(result))) as inherited, \
                    mock.patch.dict(release.R43.R42.TASK_LABELS, {'db': labels} if labels else {}, clear=True), \
                    mock.patch.object(U, 'cli', return_value='output') as cli, mock.patch.object(U.R, 'phase'), \
                    mock.patch.object(release.chain().U, 'VERSIONS', versions), \
                    mock.patch.object(U.C, 'marker_json', side_effect=lambda output, marker: next(answers)):
                if refusal:
                    with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    out = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual((out['view_as_demo'], out['view_as_demo_verification']), (applied, verified))
                    codes = [call.args[3] for call in cli.call_args_list]
                    self.assertIn('import demo_walkthrough_fixes as fixes', codes[0])
                    self.assertIn('fixes.run(normal,commit=True)', codes[0])
                    self.assertIn('fixes.verify(normal)', codes[1])
                    self.assertIn('import demo_view_as_dashboards as fixes', codes[2])
                    self.assertIn('fixes.run(normal,commit=True)', codes[2])
                    self.assertIn('fixes.verify(normal)', codes[3])
                    for verification in (codes[1], codes[3]):
                        self.assertIn('env.cr.rollback()', verification)
                        self.assertNotIn('commit=True', verification)
                    self.assertEqual(len(codes), 4 + 3 * len(tools) + 1)
                    for index, feature in enumerate(tools):
                        run, check = codes[4 + 2 * index], codes[5 + 2 * index]
                        self.assertIn('import demo_r44_%s as fixes' % feature, run)
                        self.assertIn('fixes.run(normal,commit=True)', run)
                        self.assertIn('import demo_r44_%s as fixes' % feature, check)
                        self.assertIn('fixes.verify(normal)', check)
                        self.assertIn('env.cr.rollback()', check)
                        self.assertNotIn('commit=True', check)
                    finals = codes[4 + 2 * len(tools):]
                    self.assertIn('import demo_view_as_dashboards as fixes', finals[0])
                    for code, feature in zip(finals[1:], tools):
                        self.assertIn('import demo_r44_%s as fixes' % feature, code)
                    for code in finals:
                        self.assertIn('fixes.verify(normal)', code)
                        self.assertIn('_FINAL_JSON:', code)
                        self.assertIn('env.cr.rollback()', code)
                        self.assertNotIn('commit=True', code)
                    self.assertEqual(list(out['r44_feature_demo']), tools)
                    self.assertEqual(list(out['r44_final_verification']), ['view_as_dashboards'] + tools)

    def test_every_feature_demo_phase_reports_what_the_controller_requires(self):
        # require_feature_phase reads these from run() and verify(); a phase that never reports one stops the release.
        for feature, tool in release.FEATURE_TOOLS.items():
            source = r44_bytes(tool).decode()
            tree = ast.parse(source)
            functions = {node.name: ast.unparse(node) for node in tree.body if isinstance(node, ast.FunctionDef)}
            self.assertIn('run', functions, feature)
            self.assertIn('verify', functions, feature)
            for key in ("'mail_queued'", "'invitations_sent'", "'accounting_and_project_facts_unchanged'"):
                self.assertIn(key, functions['run'], (feature, key))
            for key in ("'new_rows_created'", "'read_only_transaction'"):
                self.assertIn(key, functions['verify'], (feature, key))
            self.assertIn("KEY = 'jakh.sales_demo.r44_", source, feature)
            if feature in release.ACCOUNTING_PHASES:
                for key in ("'existing_accounting_unchanged'", "'project_control_unchanged'", "'accounting_created'"):
                    self.assertIn(key, functions['run'], (feature, key))

    def test_only_the_expense_phase_may_create_accounting(self):
        # Owner, 18 November 2026: twelve months of expense history, posted and paid. Only that phase may report new
        # accounting, and only with existing accounting and project control unchanged.
        self.assertEqual(release.ACCOUNTING_PHASES, ('expenses',))
        self.assertIn('expenses', release.FEATURE_TOOLS)
        self.assertLess(release.FEATURES.index('settings'), release.FEATURES.index('expenses'))
        checked = {'new_rows_created': 0, 'read_only_transaction': True}
        plain = {'mail_queued': False, 'invitations_sent': False, 'accounting_and_project_facts_unchanged': True}
        ledger = dict(plain, accounting_and_project_facts_unchanged=False, existing_accounting_unchanged=True,
                      project_control_unchanged=True, accounting_created={'entries': 367, 'lines': 913})
        release.require_feature_phase('expenses', ledger, checked)
        release.require_feature_phase('settings', plain, checked)
        for feature, done in (('settings', ledger), ('budgets', ledger), ('expenses', plain),
                              ('expenses', dict(ledger, existing_accounting_unchanged=False)),
                              ('expenses', dict(ledger, project_control_unchanged=None)),
                              ('expenses', dict(ledger, accounting_created={})),
                              ('expenses', dict(ledger, mail_queued=True))):
            with self.subTest(feature=feature, done=done), \
                    self.assertRaisesRegex(RuntimeError, 'R44 %s demo phase was not applied and verified exactly' % feature):
                release.require_feature_phase(feature, done, checked)

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script = r44_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r43 = subprocess.check_output(['git', 'show', R43_SOURCE + ':deploy/release/run_public_walkthrough_fixes.sh'], cwd=ROOT, text=True)
        r43_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r43, re.M))
        r43_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r43)}
        checks = {'deploy/release/r44_checks/__init__.py'} | {'deploy/release/r44_checks/%s.py' % f for f in release.FEATURES}
        self.assertEqual(paths, r43_paths | set(release.FILES) | {UPDATER, release.DASHBOARDS_TOOL} | checks | set(release.FEATURE_TOOLS.values()))
        for path in r43_paths - set(release.FILES) - set(release.CHANGED_TOOLS):
            self.assertEqual(hashes[path], r43_hashes[path], 'inherited files are byte-identical to R43: ' + path)
        for path in release.CHANGED_TOOLS:
            self.assertIn(path, r43_paths, 'a changed tool is one R43 already carried: ' + path)
            self.assertNotEqual(hashes[path], r43_hashes[path], 'listed as changed but unchanged: ' + path)
            self.assertEqual(hashes[path], hashlib.sha256(r44_bytes(path)).hexdigest(), path)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r44_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-view-as-dashboards-', '--wait --collect', UPDATER + '" \\\n      --source', 'View-as dashboards update service:',
                     'Expected the full reviewed R44 View-as dashboards commit.', 'Run this in Google Cloud Shell, not on the VM.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in paths:
                p = target / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(r44_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('R44', r.stdout)


if __name__ == '__main__':
    unittest.main()
