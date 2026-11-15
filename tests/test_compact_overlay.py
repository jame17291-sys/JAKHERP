"""Compact overlay builds keep the reviewed per-file overlay but add only two layers.

R35's per-file build failed on the VM because live R34 already has 453 image layers.
These tests run the real R35 ``build_overlay`` with Docker stubbed, then execute the
generated two-layer step program against a synthetic runtime so the inherited check,
apply and tool programs really run in their original order.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import compact_overlay  # noqa: E402

BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_recording_settings as r
r.configure();r.configure()
U=r.R34.T.S.C.D.B.I.M.U
work=Path(sys.argv[1]);parent_layers=int(sys.argv[2])
U.BASE='sha256:'+'b'*64
calls=[]
def run(*args,**kwargs):
    args=tuple(str(a) for a in args);calls.append(args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(parent_layers if args[-1]==U.BASE else parent_layers+2).encode()
    if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64).encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
release=work/'public-r35-live-0123456789ab';release.mkdir()
try:
    image,hashes=U.build_overlay(Path('.').resolve(),release,'c'*40)
    print(json.dumps({'image':image,'files':list(U.FILES),'tools':list(U.TOOL_FILES),'added':list(U.ADDED_FILES),
                      'calls':[list(c[:3]) for c in calls],'restored':U.R.run is run}))
except RuntimeError as error:
    print(json.dumps({'error':str(error),'calls':[list(c[:3]) for c in calls]}))
'''


def build(work, parent_layers=453):
    out = subprocess.check_output([sys.executable, '-B', '-c', BUILD, str(work), str(parent_layers)], cwd=ROOT, text=True)
    return json.loads(out.strip().splitlines()[-1])


def entry(root, path):
    raw = (root / path).read_bytes()
    return {'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


class CompactOverlay(unittest.TestCase):
    def test_r35_build_writes_two_layer_dockerfile_with_original_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            result = build(work)
            self.assertTrue(result['restored'], 'Docker runner restored after the build')
            context = work / 'context'
            dockerfile = (context / 'Dockerfile').read_text().splitlines()
            self.assertRegex(dockerfile[0], r'^FROM jakh-form-navigation-base:[a-f0-9]{12}$')
            self.assertEqual(dockerfile[1:], ['USER root', 'COPY . /opt/jakh-overlay-stage/',
                                              'RUN python -B /opt/jakh-overlay-stage/compact_overlay_steps.py', 'USER 101:101'])
            self.assertEqual(sum(line.split(' ', 1)[0] in ('COPY', 'RUN', 'ADD') for line in dockerfile), 2)
            per_file = (context / 'Dockerfile.per-file').read_text()
            _, steps = compact_overlay.parse(per_file)
            files, tools = result['files'], result['tools']
            self.assertEqual(steps[0], ['copy', 'overlay.py', '/opt/jakh/scripts/form_navigation_overlay.py', 0])
            self.assertEqual(steps[1], ['run', ['python', '-B', '/opt/jakh/scripts/form_navigation_overlay.py', 'check']])
            self.assertEqual(steps[2:2 + len(files)], [['copy', n, '/opt/jakh-runtime/' + n, 101] for n in files])
            self.assertEqual(steps[2 + len(files)], ['run', ['python', '-B', '/opt/jakh/scripts/form_navigation_overlay.py', 'apply']])
            tail = steps[3 + len(files):]
            self.assertEqual(tail[:len(tools)], [['copy', n, '/opt/jakh/' + n, 101] for n in tools])
            self.assertEqual(tail[len(tools):], [['copy', 'tools_overlay.py', '/opt/jakh/scripts/tools_overlay.py', 0],
                                                 ['run', ['python', '-B', '/opt/jakh/scripts/tools_overlay.py']]])
            self.assertEqual(len(per_file.splitlines()) - 3, len(steps), 'Every per-file instruction is preserved')
            self.assertEqual(result['added'], ['addons/jakh_meeting/static/src/settings.scss'])
            inspections = [c for c in result['calls'] if c[:3] == ['docker', 'image', 'inspect']]
            self.assertEqual(len(inspections), 3, 'Parent layers, image id and result layers are inspected')

    def test_steps_program_runs_reviewed_overlay_on_synthetic_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            result = build(work)
            fake = work / 'fs'
            runtime, scripts = fake / 'opt/jakh-runtime', fake / 'opt/jakh/scripts'
            vendor = runtime / 'vendor/jakh_erp'
            (vendor / 'addons').mkdir(parents=True)
            for name in ('__init__.py', 'api.py', 'fields.py', 'models.py', 'release.py'):
                (vendor / name).write_text('# synthetic\n')
            (vendor / 'tools').mkdir()
            (vendor / 'tools/__init__.py').write_text('# synthetic\n')
            existing = [n for n in result['files'] if n not in result['added']]
            existing.append('addons/jakh_meeting/static/src/consent_dialog.js')
            for name in existing:
                target = runtime / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(['git', 'show', '1f44955818ba21a70afeee5123b52171a2691c46:' + name], cwd=ROOT))
            payload = sorted(p.relative_to(runtime).as_posix() for p in runtime.rglob('*') if p.is_file())
            (runtime / 'runtime-manifest.json').write_text(json.dumps({'files': [entry(runtime, p) for p in payload]}))
            scripts.mkdir(parents=True)
            shutil.copyfile(ROOT / 'scripts/build_framework_fork.py', scripts / 'build_framework_fork.py')
            for name in result['tools']:
                (fake / 'opt/jakh' / name).write_text('# previous tool\n')
            stage = fake / 'opt/jakh-overlay-stage'
            shutil.copytree(work / 'context', stage)  # COPY . /opt/jakh-overlay-stage/
            prefix = str(fake) + '/opt/'
            for name in ('overlay.py', 'tools_overlay.py', 'compact_overlay_steps.py'):
                text = (stage / name).read_text().replace('/opt/', prefix)
                if name == 'compact_overlay_steps.py':
                    text = text.replace('"python"', json.dumps(sys.executable))
                    text = text.replace('import json,os,shutil,subprocess\n', 'import json,os,shutil,subprocess\n'
                                        'OWN={}\nos.chown=lambda p,u,g:OWN.__setitem__(str(p),(u,g))\n')
                    text += '\nPath(%r).write_text(json.dumps(OWN))\n' % str(work / 'owners.json')
                (stage / name).write_text(text)
            os.chmod(stage / 'addons/jakh_meeting/i18n/ar.po', 0o600)
            subprocess.run([sys.executable, '-B', str(stage / 'compact_overlay_steps.py')], check=True, cwd=work)
            self.assertFalse(stage.exists(), 'Staged copy removed in the same layer')
            recorded = json.loads((work / 'owners.json').read_text())
            # Ownership is set on the temporary file that then atomically replaces the target.
            owners = {str(Path(k).with_name(Path(k).name[1:-len('.jakh-overlay')])): v for k, v in recorded.items()}
            for name in result['files']:
                self.assertEqual(owners[str(runtime / name)], [101, 101], name)
                if not name.endswith('.py'):
                    self.assertEqual((runtime / name).read_bytes(), (ROOT / name).read_bytes(), name)
            self.assertEqual((runtime / 'addons/jakh_meeting/i18n/ar.po').stat().st_mode & 0o777, 0o600, 'File mode preserved')
            for name in result['tools']:
                self.assertEqual(owners[str(fake / 'opt/jakh' / name)], [101, 101], name)
            self.assertEqual(owners[str(scripts / 'form_navigation_overlay.py')], [0, 0])
            self.assertEqual(owners[str(scripts / 'tools_overlay.py')], [0, 0])
            manifest = json.loads((runtime / 'runtime-manifest.json').read_text())
            overlay = manifest['sourceOverlays'][-1]
            self.assertEqual(overlay['release'], 'jakh-demo-20261115-r35')
            self.assertEqual({row['path'] for row in overlay['files']}, set(result['files']))
            tool_manifest = json.loads((scripts / 'tool-overlay-manifest.json').read_text())
            self.assertEqual(set(tool_manifest['files']), set(result['tools']))
            sys.path.insert(0, str(scripts))
            try:
                from build_framework_fork import verify_runtime
                verify_runtime(runtime)
            finally:
                sys.path.remove(str(scripts))

    def test_refuses_parent_without_layer_headroom(self):
        with tempfile.TemporaryDirectory() as directory:
            result = build(Path(directory), parent_layers=compact_overlay.MAX_RESULT_LAYERS - 1)
            self.assertIn('flattened base image is required', result['error'])
            self.assertNotIn(['docker', 'build', '--network'], result['calls'])
            self.assertFalse(any(c[:2] == ['docker', 'build'] for c in result['calls']))

    def test_parse_refuses_unreviewed_instructions(self):
        good = ['FROM jakh-form-navigation-base:0123456789ab', 'USER root',
                'COPY overlay.py /opt/jakh/scripts/form_navigation_overlay.py',
                'RUN python -B /opt/jakh/scripts/form_navigation_overlay.py check',
                'RUN python -B /opt/jakh/scripts/form_navigation_overlay.py apply', 'USER 101:101']
        self.assertEqual(len(compact_overlay.parse('\n'.join(good))[1]), 3)
        for bad in ('RUN rm -rf /opt/jakh-runtime', 'COPY ../secret /opt/jakh/x', 'ADD x /opt/jakh/x',
                    'COPY --chown=0:0 x /opt/jakh/x', 'COPY x /etc/passwd'):
            with self.assertRaises(RuntimeError, msg=bad):
                compact_overlay.parse('\n'.join(good[:4] + [bad] + good[4:]))


if __name__ == '__main__':
    unittest.main()
