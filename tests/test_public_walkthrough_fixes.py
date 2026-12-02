"""R43 ships the demo walkthrough fixes of 17 November 2026 on the exact live R42, in two more layers."""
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
import update_public_walkthrough_fixes as release  # noqa: E402

UPDATER = 'deploy/release/update_public_walkthrough_fixes.py'
TRANSPORT = 'deploy/release/run_public_walkthrough_fixes.sh'
R42_SOURCE = '41b7ccd300143a0777cb1c79aceb266a9f39bcfd'
R40_SOURCE = 'f777eca5cdcb3076399e9e612b22463ed102044c'
# Once committed, R43 is checked against its own release commit (the last one to change its controller or
# transport), so later releases built in the same tree never alter its evidence.
R43_SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', UPDATER, TRANSPORT], cwd=ROOT, text=True).strip()
if R43_SOURCE and subprocess.run(['git', 'diff', '--quiet', R43_SOURCE, '--', UPDATER, TRANSPORT], cwd=ROOT).returncode:
    R43_SOURCE = ''  # Being edited: check the working tree until it is committed.


def r43_bytes(path):
    if R43_SOURCE:
        return subprocess.check_output(['git', 'show', R43_SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def configured():
    code = """import json,update_public_walkthrough_fixes as r
r.configure();m=r.chain();u=m.U;d=r.R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'d_tools':d.TOOL_FILES,
'versions':u.VERSIONS,'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'app_args':u.P.app_args.__module__+'.'+u.P.app_args.__name__,
'build_is_compact':u.build_overlay is r.R42.R41.COMPACT_BUILD,'compact':getattr(u.build_overlay,'compact_overlay',False),
'business':[u.P.business_columns.__module__,u.P.business_hashes.__module__],'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_walkthrough_fixes as r
r.configure()
U=r.U()
work=Path(sys.argv[1])
U.BASE=r.PARENT_IMAGE
NEW='sha256:'+'a'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(3 if args[-1]==U.BASE else 5).encode()
    if args[:3]==('docker','image','inspect'):return NEW.encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
folder=work/'public-r43-live-0123456789ab';folder.mkdir()
image,hashes=U.build_overlay(Path('.').resolve(),folder,'c'*40)
print(json.dumps({'image':image,'hashes':sorted(hashes),'files':list(U.FILES),'added':list(U.ADDED_FILES),'tools':list(U.TOOL_FILES)}))
'''


class PublicWalkthroughFixes(unittest.TestCase):
    def test_exact_live_r42_parent_and_minimal_delta(self):
        r = configured()
        live = json.dumps(json.loads((ROOT / 'handover/ui-fixes-r42-2026-11-17/live-result-summary.json').read_text()))
        for value in (release.PARENT_IMAGE, release.PARENT_DIRECTORY, release.PARENT_SOURCE, release.PARENT_RELEASE, release.PARENT_APP):
            self.assertIn(value, live, 'pinned from the owner-confirmed R42 result')
        self.assertEqual((r['parent'], r['image'], r['source'], r['directory'], r['release']),
                         ('jakh-demo-r42-live', release.PARENT_IMAGE, R42_SOURCE, 'public-r42-live-f378214334b9', 'jakh-demo-20261117-r42'))
        self.assertEqual(r['rollback'], ['jakh-demo-r42-live'], 'R42 stays the rollback parent')
        self.assertEqual((r['app'], r['target'], r['prefix'], r['archive']),
                         ('jakh-demo-r43-live', 'jakh-demo-20261117-r43', 'public-r43-live-', 'r43-control.tar.gz'))
        self.assertEqual(r['select'], 'update_public_walkthrough_fixes.select_parent')
        self.assertEqual(r['hook'], 'update_public_walkthrough_fixes.enrich_demo')
        self.assertEqual((r['files'], r['added']), (list(release.FILES), list(release.NEW_FILES)))
        self.assertEqual({k: v for k, v in r['versions'].items() if r['parent_versions'][k] != v}, release.VERSION_CHANGES)
        self.assertEqual(r['parent_versions']['jakh_core'], '20.0.2.31.0', 'R42 is the parent')
        for name, version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r43_bytes('addons/' + name + '/__manifest__.py').decode())['version'], version)
        target = [R43_SOURCE] if R43_SOURCE else []
        paths = subprocess.check_output(['git', 'diff', '--name-only', R42_SOURCE, *target, '--', 'addons'], cwd=ROOT, text=True).splitlines()
        if not R43_SOURCE:
            paths += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p}, set(release.FILES), 'R43 ships every runtime change since R42, nothing else')
        for path in release.FILES:
            self.assertFalse(path.endswith('.csv') or '/security/' in path, 'R43 changes no access rule: ' + path)
        self.assertEqual([p for p in release.FILES if '/migrations/' in p], ['addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py'])
        self.assertTrue(set(release.NEW_FILES) <= set(release.FILES))

    def test_builds_in_two_layers_on_the_three_layer_parent(self):
        import compact_overlay
        r = configured()
        self.assertIs(r['compact'], True)
        self.assertIs(r['build_is_compact'], True)
        r42_tools = subprocess.check_output([sys.executable, '-B', '-c', 'import json,update_public_ui_fixes as r;r.configure();print(json.dumps(r.U().TOOL_FILES))'],
                                            cwd=ROOT / 'deploy/release', text=True)
        self.assertEqual(r['tools'], json.loads(r42_tools) + [release.FIXES_TOOL], "R42's tools and R43's demo phase")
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
            self.assertIn(release.FIXES_TOOL, built['hashes'])

    def test_parent_window_stopped_apps_layers_and_company_names(self):
        M = release.chain()
        U = M.U
        evening = datetime.datetime(2026, 11, 18, 21, 30, tzinfo=datetime.timezone.utc)
        with mock.patch.object(release.datetime, 'datetime') as clock, mock.patch.object(U.P, 'exists') as exists:
            clock.now.return_value = evening
            with self.assertRaisesRegex(RuntimeError, 'outside 21:00-22:40 UTC'):
                release.select_parent(Path('/nonexistent'))
            exists.assert_not_called()
        for moment, refused in ((datetime.time(20, 59), False), (datetime.time(21, 0), True), (datetime.time(22, 40), True),
                                (datetime.time(22, 41), False), (datetime.time(6, 0), False)):
            now = datetime.datetime.combine(datetime.date(2026, 11, 18), moment, datetime.timezone.utc)
            with self.subTest(moment=moment):
                if refused:
                    self.assertRaises(RuntimeError, release.require_outside_reset_window, now)
                else:
                    release.require_outside_reset_window(now)
        r41, r40, r39 = 'jakh-demo-r41-live', 'jakh-demo-r40-live', 'jakh-demo-r39-live'
        self.assertEqual(release.STOPPED, {r41: release.R42.PARENT_IMAGE, r40: release.R42.R41.PARENT_IMAGE, r39: release.R42.R41.R39_IMAGE})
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
            cases = [(good, stopped, 3, None),
                     (good, {r41: stopped[r41]}, 3, None),
                     (good, {}, 3, None),
                     (good, dict(stopped, **{r41: {'State': {'Running': True}, 'Image': release.R42.PARENT_IMAGE}}), 3, 'jakh-demo-r41-live must stay stopped'),
                     (good, dict(stopped, **{r40: {'State': {'Running': False}, 'Image': 'sha256:' + '9' * 64}}), 3, 'jakh-demo-r40-live must stay stopped'),
                     (good, stopped, 1, 'R42 has 1 image layers'),
                     (('My Company', 'Sandstone Contracting LLC'), stopped, 3, "rename it back to exactly 'Sandstone Fit-Out LLC'"),
                     (('Sandstone Fit-Out LLC', 'JAKH Contracting LLC'), stopped, 3, 'R43 expects')]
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
                        self.assertIn('exact live R42 (3 image layers)', phase.call_args[0][0])

    def test_composed_acceptance_expects_the_versions_r43_installs(self):
        """Every module-version statement of the composed acceptance, run against R43's versions; the inherited
        R39, R40 and R42 tables rewritten, and the unrewritten composition refused by the run and by the guard."""
        code = r"""import ast,json,update_public_walkthrough_fixes as r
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
        if isinstance(node,ast.Assign) and ('ir.module.module' in segment and 'latest_version' in segment or r.R42.R41.R40.R39.VERSION_LITERAL.search(segment)):
            body.append(node);seen|=targets
        elif isinstance(node,ast.Assert) and reads&seen and not reads&{'r42_runtime','r42_last','r43_runtime','r43_last'}:
            body.append(node);ran.append(segment)
    exec(compile(ast.Module(body=body,type_ignores=[]),'composed-acceptance','exec'),{'env':{'ir.module.module':Registry(versions)}})
    return ran
ran=run(u.AFTER_UPGRADE_CHECK,u.VERSIONS)
results={}
parent=r.chain().PARENT_VERSIONS
tables={'r39':r.R39_ADDONS,'r40':tuple(r.R42.R41.R40.VERSION_CHANGES),'r42':tuple(r.R42.VERSION_CHANGES)}
for old,names in tables.items():
    new='%s_expected=%r'%(old,{n:u.VERSIONS[n] for n in names})
    assert u.AFTER_UPGRADE_CHECK.count(new)==1,new
    original=u.AFTER_UPGRADE_CHECK.replace(new,'%s_expected=%r'%(old,{n:parent[n] for n in names}))
    try:run(original,u.VERSIONS);unfixed='passed'
    except AssertionError as error:unfixed=str(error)
    try:r.R42.R41.R40.R39.require_current_pins(original,u.VERSIONS);guard='passed'
    except RuntimeError as error:guard=str(error)
    results[old]={'unfixed':unfixed,'guard':guard}
print(json.dumps({'ran':ran,'results':results,'versions':u.VERSIONS}))"""
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['versions']['jakh_core'], '20.0.2.32.0')
        for term in ("ai_version=='20.0.1.4.2'", 'r39_versions==r39_expected', 'r40_versions==r40_expected', 'r42_versions==r42_expected',
                     'r43_versions==r43_expected'):
            self.assertTrue(any(term in line for line in result['ran']), (term, result['ran']))
        for old, label in (('r39', 'R39'), ('r40', 'R40'), ('r42', 'R42')):
            self.assertTrue(result['results'][old]['unfixed'].startswith(label + ' addon versions not installed'), result['results'])
            self.assertIn("'jakh_core': '20.0.2.31.0'", result['results'][old]['guard'])

    def test_inherited_runtime_checks_read_under_the_r43_overlay(self):
        checks = configured()['checks']
        for term in ('R31_ACCEPTANCE_JSON:', 'R39_ACCEPTANCE_JSON:', 'R40_ACCEPTANCE_JSON:', 'R41_ACCEPTANCE_JSON:', 'R42_ACCEPTANCE_JSON:',
                     "'flat_base':flat_base", "'ui_fixes':ui_fixes", "'walkthrough_fixes':walkthrough_fixes"):
            self.assertIn(term, checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"), 1)
        for statement in (release.R42_RUNTIME_UNDER, release.R41_RUNTIME_UNDER_R43, release.R42.R42_TOOLS):
            self.assertEqual(checks.count(statement), 1, statement)
        for statement in (release.R42_RUNTIME_LAST, release.R41_RUNTIME_UNDER_R42, release.R42.R41_TOOLS, release.R42.R41_RUNTIME_LAST):
            self.assertNotIn(statement, checks)
        r41 = checks.split('R40_ACCEPTANCE_JSON:', 1)[1].split('\n', 1)[1].split("print('R41_ACCEPTANCE_JSON:'", 1)[0]
        r42 = checks.split("print('R41_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1]
        head_r42 = r42.split('r42_owner=', 1)[0]
        head_r43 = release.WALKTHROUGH_CHECK.split('r43_owner=', 1)[0]

        def runtime_lines(text, prefix):
            return '\n'.join(line for line in text.splitlines() if line.startswith((prefix + '_last', prefix + '_runtime', "             'files'", 'assert (%s_runtime' % prefix)))
        code = r41 + '\n' + runtime_lines(head_r42, 'r42') + '\n' + runtime_lines(head_r43, 'r43')
        with tempfile.TemporaryDirectory() as directory:
            runtime, scripts = Path(directory) / 'runtime', Path(directory) / 'scripts'
            runtime.mkdir(); scripts.mkdir()
            ref = 'c' * 40
            r40 = {'release': release.R42.R41.PARENT_RELEASE, 'source_commit': R40_SOURCE, 'files': []}
            r42o = {'release': release.R42.RELEASE, 'source_commit': R42_SOURCE, 'parent_image_id': release.R42.PARENT_IMAGE,
                    'files': [{'path': p} for p in release.R42.FILES]}
            r43o = {'release': release.RELEASE, 'source_commit': ref, 'parent_image_id': release.PARENT_IMAGE, 'files': [{'path': p} for p in release.FILES]}
            cases = [([r40, r42o, r43o], ref, None),
                     # The R42 image itself (no R43 overlay on top): refused.
                     ([dict(r40, release='x'), r40, r42o], R42_SOURCE, 'R41 must carry the R40 runtime unchanged'),
                     ([r40, r42o, r43o], R42_SOURCE, 'R42 must carry the tools of its own release commit'),
                     ([r40, dict(r42o, files=r42o['files'][:-1]), r43o], ref, 'R42 overlay differs'),
                     ([r40, r42o, dict(r43o, parent_image_id='sha256:' + '0' * 64)], ref, 'R43 overlay differs'),
                     ([r40, r42o, dict(r43o, files=r43o['files'][:-1])], ref, 'R43 overlay differs')]
            for overlays, tool_source, refusal in cases:
                (runtime / 'runtime-manifest.json').write_text(json.dumps({'files': [{}] * 3, 'sourceOverlays': overlays}))
                (scripts / 'tool-overlay-manifest.json').write_text(json.dumps({'source_commit': tool_source, 'files': {'a': {}}}))
                program = code.replace('/opt/jakh-runtime', str(runtime)).replace('/opt/jakh/scripts', str(scripts))
                names = {'json': json, 'Path': Path, 'print': lambda *a: None,
                         **{k: k for k in ('recording_settings', 'apps_page', 'portal_views', 'portal_styles', 'portal_members', 'ai_review', 'speed_review', 'brand')}}
                with self.subTest(refusal=refusal):
                    if refusal:
                        with self.assertRaisesRegex(AssertionError, re.escape(refusal)):
                            exec(compile(program, 'r41-r43-runtime', 'exec'), names)
                    else:
                        exec(compile(program, 'r41-r43-runtime', 'exec'), names)
                        self.assertEqual(names['flat_base']['runtime_release'], release.R42.R41.PARENT_RELEASE)
                        self.assertEqual(names['r43_runtime']['files'], sorted(release.FILES))

    def test_r43_check_is_read_only_and_reads_only_defined_names(self):
        checks = configured()['checks']
        added = checks.split("print('R42_ACCEPTANCE_JSON:'", 1)[1].split('\n', 1)[1]
        self.assertEqual(added, release.WALKTHROUGH_CHECK)
        for term in ('set_bool', 'set_str', '.write(', '.create(', '.unlink(', '.commit(', '_start(', '_keep_current(', '_move(', '_apply_state(',
                     'action_generate', 'send_mail', 'fixes.run'):
            self.assertNotIn(term, added)
        self.assertLess(added.index('_onchange_jakh_preview()'), added.index('env.cr.rollback()'))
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
        self.assertEqual(read - assigned - defined, set())
        self.assertLessEqual({'json', 'api', 'r41_runtime', 'flat_base', 'brand', 'ui_fixes'}, defined)
        for literal in ("'Invoiced'", "'مفوترة'", "'Acknowledge credit note'", "'مهمة واحدة'", "'مهمتان'", "'hasLoadedRecord'",
                        "'withDateLocale'", "'getAreaLinks'", "'jakh_branding.ErrorDialogBody'", "'08:00'", "'Undefined'"):
            self.assertIn(literal, added)

    def test_demo_phase_requires_every_acceptance_the_label_check_and_its_verification(self):
        versions = configured()['versions']
        good = {'acceptance': {'flat_base': {'runtime_release': release.R42.R41.PARENT_RELEASE, 'runtime_source': R40_SOURCE},
                               'ui_fixes': {'versions': {n: versions[n] for n in release.R42.VERSION_CHANGES}, 'runtime': {'release': release.R42.RELEASE},
                                            'english_dates': {'governed_pdf': {'period_end': '31/10/2026'}, 'mail': {'date': '23/11/2026'}}},
                               'walkthrough_fixes': {'versions': release.VERSION_CHANGES, 'runtime': {'release': release.RELEASE},
                                                     'cvr': {'lines': 3}, 'native_wording': False}}}
        applied = {'mail_queued': False, 'invitations_sent': False, 'accounting_and_project_facts_unchanged': True, 'calendar': {'anchor': '2026-11-17'}}
        verified = {'new_rows_created': 0, 'view_as_assignments_left': 0, 'show_codes_left': 0, 'unbilled_lines_without_vat': 0, 'calendar_anchor': '2026-11-17'}

        def changed(path, value, base=good):
            result = json.loads(json.dumps(base))
            target = result
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            return result
        cases = [(good, {'labels_filled': 0}, applied, verified, None),
                 (good, None, applied, verified, 'task label comparison'),
                 (good, {'labels_filled': 2}, applied, verified, 'task label comparison'),
                 (changed(('acceptance', 'ui_fixes', 'versions'), release.R42.VERSION_CHANGES), {'labels_filled': 0}, applied, verified, 'R42 acceptance'),
                 (changed(('acceptance', 'walkthrough_fixes', 'cvr'), {}), {'labels_filled': 0}, applied, verified, 'R43 acceptance'),
                 (changed(('acceptance', 'flat_base', 'runtime_release'), 'x'), {'labels_filled': 0}, applied, verified, 'R40 runtime'),
                 (good, {'labels_filled': 0}, dict(applied, mail_queued=True), verified, 'not applied and verified'),
                 (good, {'labels_filled': 0}, dict(applied, accounting_and_project_facts_unchanged=False), verified, 'not applied and verified'),
                 (good, {'labels_filled': 0}, applied, dict(verified, view_as_assignments_left=1), 'not applied and verified'),
                 (good, {'labels_filled': 0}, applied, dict(verified, new_rows_created=3), 'not applied and verified')]
        U = release.U()
        for result, labels, applied_result, verified_result, refusal in cases:
            answers = iter([applied_result, verified_result])
            with self.subTest(refusal=refusal), \
                    mock.patch.object(release.R42.R41.R40, 'enrich_demo', return_value=json.loads(json.dumps(result))) as inherited, \
                    mock.patch.dict(release.R42.TASK_LABELS, {'db': labels} if labels else {}, clear=True), \
                    mock.patch.object(U, 'cli', return_value='output') as cli, mock.patch.object(U.R, 'phase'), \
                    mock.patch.object(release.chain().U, 'VERSIONS', versions), \
                    mock.patch.object(U.C, 'marker_json', side_effect=lambda output, marker: next(answers)):
                if refusal:
                    with self.assertRaisesRegex(RuntimeError, re.escape(refusal)):
                        release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                else:
                    out = release.enrich_demo('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    inherited.assert_called_once_with('db', 'user', 'conf', 'data', socket_dir=None, forms={})
                    self.assertEqual((out['walkthrough_demo'], out['walkthrough_demo_verification']), (applied, verified))
                    codes = [call.args[3] for call in cli.call_args_list]
                    self.assertIn('fixes.run(normal,commit=True)', codes[0])
                    self.assertIn('fixes.verify(normal)', codes[1])
                    self.assertIn('env.cr.rollback()', codes[1])
                    self.assertNotIn('commit=True', codes[1])

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script = r43_bytes(TRANSPORT).decode()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)}
        self.assertEqual(paths, set(hashes))
        r42 = subprocess.check_output(['git', 'show', R42_SOURCE + ':deploy/release/run_public_ui_fixes.sh'], cwd=ROOT, text=True)
        r42_paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', r42, re.M))
        r42_hashes = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', r42)}
        self.assertEqual(paths, r42_paths | set(release.FILES) | {UPDATER, release.FIXES_TOOL})
        for path in r42_paths - set(release.FILES):
            self.assertEqual(hashes[path], r42_hashes[path], 'inherited files are byte-identical to R42: ' + path)
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(r43_bytes(path)).hexdigest(), sha, path)
        for term in ('JAKH_FORM_UNIT="jakh-walkthrough-fixes-', '--wait --collect', UPDATER + '" \\\n      --source', 'Walkthrough fixes update service:',
                     'Expected the full reviewed R43 walkthrough fixes commit.', 'Run this in Google Cloud Shell, not on the VM.'):
            self.assertIn(term, script)
        self.assertNotIn('/Users/', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in paths:
                p = target / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(r43_bytes(name))
            r = subprocess.run([sys.executable, '-B', str(target / UPDATER), '--help'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('R43', r.stdout)


if __name__ == '__main__':
    unittest.main()
