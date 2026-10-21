"""Release overlay builder: exact delta, canonical rewrite and intact runtime manifest."""
import hashlib
import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_release_overlay', ROOT / 'deploy/release/build_overlay.py')
overlay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(overlay)
fork = overlay.load_fork(ROOT)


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
        self.parent = {'files': sorted(files, key=lambda entry: entry['path']), 'sourceOverlays': [{'release': 'parent'}]}
        self.put(self.runtime, 'runtime-manifest.json', json.dumps(self.parent))
        self.expected = self.temporary / 'expected.json'

    def put(self, base, name, content):
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)

    def run_build(self, delta, output_name='out'):
        self.expected.write_text(json.dumps({'source_commit': 'abc123', **delta}))
        output = self.temporary / output_name
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = overlay.build(self.repo, self.runtime, self.expected, output, 'jakh-test-release', 'sha256:' + 'a' * 64)
        return code, json.loads(stream.getvalue()), output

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


if __name__ == '__main__':
    unittest.main()
