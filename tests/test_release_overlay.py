"""Release overlay builder: exact delta, canonical rewrite and intact runtime manifest."""
import hashlib
import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_release_overlay', ROOT / 'deploy/release/build_overlay.py')
overlay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(overlay)
fork = overlay.load_fork(ROOT)
spec = importlib.util.spec_from_file_location('jakh_fetch_upstream', ROOT / 'deploy/release/fetch_upstream.py')
fetch_upstream = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch_upstream)


BASE_MANIFEST = "{'name': 'Base', 'depends': []}\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ReleaseOverlay(unittest.TestCase):
    def setUp(self):
        self.temporary = Path(tempfile.mkdtemp(prefix='jakh-release-overlay-'))
        self.addCleanup(shutil.rmtree, self.temporary)
        self.repo = self.temporary / 'repo'
        self.runtime = self.temporary / 'runtime'
        shutil.copytree(ROOT / 'scripts', self.repo / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        package = self.runtime / 'vendor/jakh_erp'
        (package / 'tools').mkdir(parents=True)
        (package / 'api.py').write_text('')
        (package / '__init__.py').write_text('')
        self.put(package, 'addons/base/__manifest__.py', BASE_MANIFEST)
        self.roots = overlay.package_roots(fork, self.runtime)
        # Source tree: one unchanged, one changed and one new file.
        self.put(self.repo, 'addons/jakh_core/models/same.py', 'from odoo import models\nfrom odoo.tools import SQL\n')
        self.put(self.repo, 'addons/jakh_core/models/changed.py', 'from odoo import api\nVALUE = 2\n')
        self.put(self.repo, 'addons/jakh_core/views/new.xml', '<odoo/>\n')
        files = []
        for name, text in [('addons/jakh_core/models/same.py', 'from odoo import models\nfrom odoo.tools import SQL\n'),
                           ('addons/jakh_core/models/changed.py', 'from odoo import api\nVALUE = 1\n')]:
            content, _ = fork.transform_python(text.encode(), name, self.roots)
            self.put(self.runtime, name, content)
            files.append({'path': name, 'bytes': len(content), 'sha256': sha(content)})
        for name in ('vendor/jakh_erp/api.py', 'vendor/jakh_erp/__init__.py'):
            files.append({'path': name, 'bytes': 0, 'sha256': sha(b'')})
        files.append({'path': 'vendor/jakh_erp/addons/base/__manifest__.py', 'bytes': len(BASE_MANIFEST),
                      'sha256': sha(BASE_MANIFEST.encode())})
        self.parent = {'files': sorted(files, key=lambda entry: entry['path']), 'sourceOverlays': [{'release': 'parent'}]}
        self.put(self.runtime, 'runtime-manifest.json', json.dumps(self.parent))
        self.expected = self.temporary / 'expected.json'
        # Pinned upstream tree: base (already live), a new app and auto-install glue.
        self.upstream = self.temporary / 'upstream'
        self.put(self.upstream, 'odoo/addons/base/__manifest__.py', BASE_MANIFEST)
        self.put(self.upstream, 'odoo/addons/newapp/__manifest__.py', "{'name': 'New app', 'depends': ['base']}\n")
        self.put(self.upstream, 'odoo/addons/newapp/models/thing.py', '# Part of Odoo.\nfrom odoo import models\nPATH = "odoo.tools.misc"\n')
        self.put(self.upstream, 'odoo/addons/newapp/i18n/ar.po', 'msgid ""\n')
        self.put(self.upstream, 'odoo/addons/newapp/i18n/fr.po', 'msgid ""\n')
        self.put(self.upstream, 'odoo/addons/newapp/static/src/app.js', 'export const app = 1;\n')
        self.put(self.upstream, 'odoo/addons/newapp/__pycache__/thing.cpython-312.pyc', b'cache')
        self.put(self.upstream, 'odoo/addons/unrelated/__manifest__.py', "{'name': 'Unrelated', 'depends': ['base']}\n")
        self.put(self.repo, 'vendor.lock.json', json.dumps({'odoo': {
            'version': '20.0.test', 'url': 'https://example.test/odoo.tar.gz', 'sha256': 'f' * 64, 'bytes': 1}}))

    def put(self, base, name, content):
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)

    def run_build(self, delta, output_name='out', upstream=None):
        self.expected.write_text(json.dumps({'source_commit': 'abc123', **delta}))
        output = self.temporary / output_name
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = overlay.build(self.repo, self.runtime, self.expected, output, 'jakh-test-release', 'sha256:' + 'a' * 64,
                                 upstream)
        return code, json.loads(stream.getvalue()), output

    def jakh_delta(self, **extra):
        return {'changed': ['addons/jakh_core/models/changed.py'], 'new': ['addons/jakh_core/views/new.xml'],
                'removed': [], **extra}

    def vendor_delta(self, names=('newapp',), **extra):
        trees = {name: overlay.vendor_tree(self.upstream, name)[1] for name in names}
        return self.jakh_delta(vendor_new=list(names), vendor_tree=trees, **extra)

    def merged(self, output):
        merged = self.temporary / 'merged'
        shutil.copytree(self.runtime, merged)
        shutil.copytree(output / 'overlay', merged, dirs_exist_ok=True)
        return fork.verify_runtime(merged)

    def test_exact_delta_builds_rewritten_overlay_and_a_verifiable_runtime(self):
        code, result, output = self.run_build({'changed': ['addons/jakh_core/models/changed.py'],
                                               'new': ['addons/jakh_core/views/new.xml'], 'removed': []})
        self.assertEqual(code, 0, result)
        written = sorted(path.relative_to(output / 'overlay').as_posix()
                         for path in (output / 'overlay').rglob('*') if path.is_file())
        self.assertEqual(written, ['addons/jakh_core/models/changed.py', 'addons/jakh_core/views/new.xml', 'runtime-manifest.json'])
        self.assertIn(b'from jakh_erp import api', (output / 'overlay/addons/jakh_core/models/changed.py').read_bytes())
        manifest = json.loads((output / 'source-review-manifest.json').read_text())
        self.assertEqual(set(manifest['files']), {'addons/jakh_core/models/changed.py', 'addons/jakh_core/views/new.xml'})
        self.assertEqual(manifest['parent_runtime_manifest_sha256'], sha((self.runtime / 'runtime-manifest.json').read_bytes()))
        merged = self.temporary / 'merged'
        shutil.copytree(self.runtime, merged)
        shutil.copytree(output / 'overlay', merged, dirs_exist_ok=True)
        document, raw = fork.verify_runtime(merged)
        self.assertEqual(sha(raw), result['runtime_manifest_sha256'])
        self.assertEqual(document['sourceOverlays'][:-1], self.parent['sourceOverlays'])
        self.assertEqual(document['sourceOverlays'][-1]['manifest_sha256'], result['manifest_sha256'])

    def test_a_live_file_without_the_import_rename_counts_as_unchanged(self):
        # Later releases copied some files verbatim; the alias makes both forms equivalent.
        self.put(self.runtime, 'addons/jakh_core/models/same.py', 'from odoo import models\nfrom odoo.tools import SQL\n')
        code, result, _ = self.run_build({'changed': ['addons/jakh_core/models/changed.py'],
                                          'new': ['addons/jakh_core/views/new.xml'], 'removed': []})
        self.assertEqual(code, 0, result)

    def test_any_unexpected_difference_stops_before_writing(self):
        code, result, output = self.run_build({'changed': [], 'new': ['addons/jakh_core/views/new.xml'], 'removed': []})
        self.assertEqual(code, 1)
        self.assertEqual(result['report']['changed']['unexpected'], ['addons/jakh_core/models/changed.py'])
        self.assertFalse(output.exists())

    def test_files_missing_from_source_are_reported_as_removed(self):
        self.put(self.runtime, 'addons/jakh_core/models/old.py', 'X = 1\n')
        code, result, _ = self.run_build({'changed': ['addons/jakh_core/models/changed.py'],
                                          'new': ['addons/jakh_core/views/new.xml'], 'removed': []})
        self.assertEqual(code, 1)
        self.assertEqual(result['report']['removed']['unexpected'], ['addons/jakh_core/models/old.py'])

    def test_vendor_new_adds_the_rewritten_upstream_addon_and_keeps_every_vendor_file(self):
        code, result, output = self.run_build(self.vendor_delta(), upstream=self.upstream)
        self.assertEqual(code, 0, result)
        base = output / 'overlay/vendor/jakh_erp/addons/newapp'
        written = sorted(path.relative_to(base).as_posix() for path in base.rglob('*') if path.is_file())
        # Lean-runtime selection: no caches, Arabic/English catalogs only.
        self.assertEqual(written, ['__manifest__.py', 'i18n/ar.po', 'models/thing.py', 'static/src/app.js'])
        self.assertEqual(result['vendor_files'], 4)
        thing = (base / 'models/thing.py').read_bytes()
        self.assertIn(b'# Part of Odoo.\nfrom jakh_erp import models', thing)
        self.assertEqual(thing, fork.transform_python((self.upstream / 'odoo/addons/newapp/models/thing.py').read_bytes(),
                                                      'vendor/jakh_erp/addons/newapp/models/thing.py', self.roots)[0])
        self.assertEqual((base / 'static/src/app.js').read_bytes(), b'export const app = 1;\n')
        manifest = json.loads((output / 'source-review-manifest.json').read_text())
        self.assertEqual(len(manifest['files']), 6)
        self.assertEqual(manifest['vendor_new'], {'newapp': self.vendor_delta()['vendor_tree']['newapp']})
        self.assertEqual(manifest['upstream']['sha256'], 'f' * 64)
        document, raw = self.merged(output)
        self.assertEqual(sha(raw), result['runtime_manifest_sha256'])
        entries = {entry['path']: entry for entry in document['files']}
        for entry in self.parent['files']:
            if entry['path'].startswith('vendor/'):
                self.assertEqual(entries[entry['path']], entry)
        self.assertIn('vendor/jakh_erp/addons/newapp/models/thing.py', entries)
        self.assertEqual(document['sourceOverlays'][-1]['files'], manifest['files'])

    def test_a_changed_missing_or_unlisted_live_vendor_file_stops_before_writing(self):
        self.put(self.runtime, 'vendor/jakh_erp/api.py', 'X = 1\n')
        self.put(self.runtime, 'vendor/jakh_erp/extra.py', '')
        (self.runtime / 'vendor/jakh_erp/__init__.py').unlink()
        for delta, upstream in ((self.jakh_delta(), None), (self.vendor_delta(), self.upstream)):
            with self.subTest(vendor_new=bool(upstream)):
                code, result, output = self.run_build(delta, upstream=upstream)
                self.assertEqual(code, 1)
                self.assertEqual(result['report']['vendor'], {'changed': ['vendor/jakh_erp/api.py'],
                                                              'missing': ['vendor/jakh_erp/__init__.py'],
                                                              'unlisted': ['vendor/jakh_erp/extra.py']})
                self.assertFalse(output.exists())

    def test_an_upstream_addon_already_in_the_runtime_stops(self):
        code, result, output = self.run_build(self.vendor_delta(('base', 'newapp')), upstream=self.upstream)
        self.assertEqual(code, 1)
        self.assertEqual(result['report']['vendor_new']['already_present'], ['base'])
        self.assertFalse(output.exists())

    def test_upstream_files_must_match_the_reviewed_digest(self):
        delta = self.vendor_delta()
        self.put(self.upstream, 'odoo/addons/newapp/static/src/app.js', 'export const app = 2;\n')
        code, result, output = self.run_build(delta, upstream=self.upstream)
        self.assertEqual(code, 1)
        self.assertEqual([entry.split(' ')[0] for entry in result['report']['vendor_new']['tree_differs']], ['newapp'])
        self.assertFalse(output.exists())
        with self.assertRaises(SystemExit):
            self.run_build(delta)  # vendor_new without the upstream tree

    def test_missing_dependencies_and_unreviewed_auto_install_glue_stop(self):
        self.put(self.upstream, 'odoo/addons/newapp/__manifest__.py', "{'name': 'New app', 'depends': ['base', 'absent']}\n")
        self.put(self.upstream, 'odoo/addons/newapp_glue/__manifest__.py',
                 "{'name': 'Glue', 'depends': ['base', 'newapp'], 'auto_install': True}\n")
        self.put(self.upstream, 'odoo/addons/old_glue/__manifest__.py',
                 "{'name': 'Untriggered', 'depends': ['base'], 'auto_install': True}\n")
        code, result, _ = self.run_build(self.vendor_delta(), upstream=self.upstream)
        self.assertEqual(code, 1)
        report = result['report']['vendor_new']
        self.assertEqual(report['missing_dependencies'], ['newapp needs absent'])
        # Only glue this release triggers; base alone was already installed.
        self.assertEqual(report['auto_install_not_added'], ['newapp_glue'])
        self.put(self.upstream, 'odoo/addons/newapp/__manifest__.py', "{'name': 'New app', 'depends': ['base']}\n")
        code, result, _ = self.run_build(self.vendor_delta(vendor_auto_install_skipped=['newapp_glue']),
                                         upstream=self.upstream, output_name='skipped')
        self.assertEqual(code, 0, result)

    def test_a_new_jakh_addon_ships_only_when_the_delta_lists_it(self):
        files = ['addons/jakh_resources/__manifest__.py', 'addons/jakh_resources/models/resource.py']
        self.put(self.repo, files[0], "{'name': 'JAKH Resources', 'depends': ['jakh_core']}\n")
        self.put(self.repo, files[1], 'from odoo import models\n')
        code, result, output = self.run_build(self.jakh_delta(), output_name='not-listed')
        self.assertEqual(code, 0, result)
        self.assertFalse((output / 'overlay/addons/jakh_resources').exists())
        code, result, _ = self.run_build(self.jakh_delta(new=['addons/jakh_core/views/new.xml', files[0]]), output_name='partial')
        self.assertEqual((code, result['report']['new']['unexpected']), (1, [files[1]]))
        code, result, output = self.run_build(self.jakh_delta(new=['addons/jakh_core/views/new.xml', *files]), output_name='listed')
        self.assertEqual(code, 0, result)
        self.assertIn(b'from jakh_erp import models', (output / 'overlay' / files[1]).read_bytes())
        # Once live, the addon is always compared, listed or not.
        shutil.copytree(self.repo / 'addons/jakh_resources', self.runtime / 'addons/jakh_resources')
        self.put(self.repo, files[1], 'from odoo import api\n')
        code, result, _ = self.run_build(self.jakh_delta(), output_name='live')
        self.assertEqual((code, result['report']['changed']['unexpected']), (1, [files[1]]))

    def test_upstream_selection_matches_the_lean_runtime_builder(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        from build_lean_runtime import exclusion
        for name in ('models/x.py', 'i18n/ar.po', 'i18n/ar_001.po', 'i18n/en_GB.po', 'i18n/fr.po', 'i18n/zh_CN.mo',
                     'i18n_extra/de.po', 'i18n/newapp.pot', 'static/i18n/fr.json', '__pycache__/x.pyc', 'x.pyo',
                     '.DS_Store', 'static/description/icon.png'):
            relative = PurePosixPath('newapp') / name
            with self.subTest(name=name):
                self.assertEqual(overlay.upstream_file_kept(PurePosixPath(name)),
                                 exclusion(Path('odoo/addons') / relative, {'newapp'}, vendor=True) is None)


class FetchUpstream(unittest.TestCase):
    """Cloud Shell helper: verified archive in, reviewed addons and the clean checkout out (no network)."""

    def setUp(self):
        self.temporary = Path(tempfile.mkdtemp(prefix='jakh-fetch-upstream-'))
        self.addCleanup(shutil.rmtree, self.temporary)
        tree = self.temporary / 'src/odoo-test'
        for name, text in {'LICENSE': 'LGPL\n', 'odoo/addons/newapp/__manifest__.py': "{'name': 'New', 'depends': ['base']}\n",
                           'odoo/addons/newapp/models/thing.py': 'from odoo import models\n',
                           'odoo/addons/newapp/i18n/fr.po': 'msgid ""\n',
                           'odoo/addons/other/__manifest__.py': "{'name': 'Other', 'depends': ['base']}\n",
                           'odoo/addons/other/models/x.py': 'X = 1\n'}.items():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text(text)
        self.archive = self.temporary / 'odoo-test.tar.gz'
        with tarfile.open(self.archive, 'w:gz') as out:
            out.add(tree, arcname='odoo-test')
        self.tree = overlay.vendor_tree(tree, 'newapp')[1]
        self.checkout = self.temporary / 'clone'
        for name in ('deploy/release/build_overlay.py', 'deploy/release/release.py', 'scripts/prepare_source.py'):
            (self.checkout / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, self.checkout / name)
        (self.checkout / 'vendor.lock.json').write_text(json.dumps({'odoo': {
            'version': 'test', 'url': 'https://example.test/odoo-test.tar.gz', 'archiveRoot': 'odoo-test',
            'sha256': sha(self.archive.read_bytes()), 'bytes': self.archive.stat().st_size}}))
        self.git('init', '-q')
        self.commit_delta({'newapp': self.tree})

    def git(self, *args):
        return subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.test', '-c', 'commit.gpgsign=false',
                               '-C', str(self.checkout), *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit_delta(self, trees):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'source', '--allow-empty')
        delta = {'source_commit': self.git('rev-parse', 'HEAD'), 'changed': [], 'new': [], 'removed': [],
                 'vendor_new': sorted(trees), 'vendor_tree': trees}
        (self.checkout / 'deploy/release/expected-delta.json').write_text(json.dumps(delta))
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'delta')

    def fetch(self, work='work', archive=None):
        stream = io.StringIO()
        with redirect_stdout(stream):
            fetch_upstream.fetch(SimpleNamespace(checkout=self.checkout, work=self.temporary / work, archive=archive or self.archive))
        return stream.getvalue()

    def test_fetch_packs_only_the_reviewed_addons_with_the_clean_checkout(self):
        printed = self.fetch()
        with tarfile.open(self.temporary / 'work/ship.tar.gz') as shipped:
            names = set(shipped.getnames())
            receipt = json.loads(shipped.extractfile('upstream/upstream-receipt.json').read())
        addons = 'upstream/odoo-test/odoo/addons/'
        self.assertLessEqual({'source/.git/HEAD', 'source/vendor.lock.json', 'source/deploy/release/expected-delta.json',
                              addons + 'newapp/models/thing.py', addons + 'newapp/i18n/fr.po', addons + 'other/__manifest__.py'}, names)
        self.assertNotIn(addons + 'other/models/x.py', names)
        self.assertNotIn('upstream/odoo-test/LICENSE', names)
        self.assertEqual(receipt['vendor_tree'], {'newapp': self.tree})
        self.assertEqual(receipt['archive']['sha256'], sha(self.archive.read_bytes()))
        folder = fetch_upstream.load('jakh_release_controller_folder', ROOT / 'deploy/release/release.py').RELEASE_FOLDER
        self.assertIn("mkdir ~/.jakh-releases/%s && tar -C ~/.jakh-releases/%s -xzf -" % (folder, folder), printed)

    def test_a_release_without_upstream_apps_ships_the_clean_checkout_only(self):
        self.commit_delta({})
        printed = self.fetch('work-source', archive=self.temporary / 'never-read.tar.gz')
        with tarfile.open(self.temporary / 'work-source/ship.tar.gz') as shipped:
            names = set(shipped.getnames())
        self.assertLessEqual({'source/.git/HEAD', 'source/deploy/release/expected-delta.json'}, names)
        self.assertFalse(any(name.startswith('upstream') for name in names))
        self.assertIn('"vendor_new": 0', printed)
        self.assertIn('tar -C ~/.jakh-releases/', printed)
        (self.checkout / 'stray.txt').write_text('x')
        with self.assertRaisesRegex(SystemExit, 'local changes'):
            self.fetch('work-source-dirty')

    def test_fetch_refuses_an_unverified_archive_dirty_checkout_or_other_addons(self):
        other = self.temporary / 'other.tar.gz'
        other.write_bytes(self.archive.read_bytes() + b'x')
        with self.assertRaisesRegex(SystemExit, 'does not match vendor.lock.json'):
            self.fetch('work-archive', archive=other)
        (self.checkout / 'stray.txt').write_text('x')
        with self.assertRaisesRegex(SystemExit, 'local changes'):
            self.fetch('work-dirty')
        (self.checkout / 'stray.txt').unlink()
        self.git('remote', 'add', 'origin', 'https://user:token@github.com/example/repo')
        with self.assertRaisesRegex(SystemExit, 'credentials'):
            self.fetch('work-credentials')
        self.git('remote', 'remove', 'origin')
        self.commit_delta({'newapp': {**self.tree, 'sha256': '0' * 64}})
        with self.assertRaisesRegex(SystemExit, 'differ from the reviewed vendor_tree: newapp'):
            self.fetch('work-tree')
        self.assertFalse((self.temporary / 'work-tree/ship.tar.gz').exists())


if __name__ == '__main__':
    unittest.main()
