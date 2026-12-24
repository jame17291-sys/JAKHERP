"""Guard isolated fork packaging without building a runtime or opening a DB."""
import importlib.util
import json
import os
import shutil
import subprocess
import types
from unittest.mock import patch
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('build_framework_fork', ROOT / 'scripts/build_framework_fork.py')
fork = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fork)


class TestForkInputIntegrity(unittest.TestCase):
    def runtime(self, root):
        root.mkdir()
        source = root / 'source.py'
        content = b'# source fixture\nvalue = 1\n'
        source.write_bytes(content)
        doc = {'files': [{'path': 'source.py', 'bytes': len(content),
                          'sha256': fork.sha256(content)}]}
        (root / fork.MANIFEST).write_text(json.dumps(doc))
        return source, doc

    def test_every_recorded_byte_is_verified_without_rewriting_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'runtime'
            source, expected = self.runtime(root)
            original = source.read_bytes()
            self.assertEqual(fork.verify_runtime(root)[0], expected)
            source.write_bytes(original + b'# tampered\n')
            with self.assertRaisesRegex(ValueError, 'integrity failure'):
                fork.verify_runtime(root)
            self.assertEqual(source.read_bytes(), original + b'# tampered\n')

    def test_unlisted_application_code_is_rejected_but_generated_cache_is_excluded(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'runtime'
            self.runtime(root)
            cache = root / '__pycache__'
            cache.mkdir()
            (cache / 'source.cpython-312.pyc').write_bytes(b'generated cache')
            fork.verify_runtime(root)
            (root / 'unreviewed.py').write_text('unreviewed = True\n')
            with self.assertRaisesRegex(ValueError, 'closure mismatch'):
                fork.verify_runtime(root)

    def test_linked_payload_is_rejected_even_when_bytes_match(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'runtime'
            source, _ = self.runtime(root)
            outside = Path(temporary) / 'outside.py'
            outside.write_bytes(source.read_bytes())
            source.unlink()
            source.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'Missing/nonregular'):
                fork.verify_runtime(root)
            self.assertEqual(outside.read_bytes(), b'# source fixture\nvalue = 1\n')

    def test_duplicate_and_traversal_manifest_paths_fail(self):
        for name in ('../outside.py', '/outside.py', 'folder/../source.py'):
            with self.subTest(path=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / 'runtime'
                _, document = self.runtime(root)
                document['files'][0]['path'] = name
                (root / fork.MANIFEST).write_text(json.dumps(document))
                with self.assertRaisesRegex(ValueError, 'Invalid or duplicate'):
                    fork.verify_runtime(root)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'runtime'
            _, document = self.runtime(root)
            document['files'] *= 2
            (root / fork.MANIFEST).write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, 'Invalid or duplicate'):
                fork.verify_runtime(root)

    @unittest.skipUnless(sys.version_info >= (3, 12), 'Native fork builder requires Python 3.12+')
    def test_existing_or_overlapping_output_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'input'
            self.runtime(source)
            destination = root / 'retained'
            destination.mkdir()
            marker = destination / 'keep.txt'
            marker.write_text('retained state')
            with self.assertRaisesRegex(ValueError, 'Destination must be NEW'):
                fork.build_framework_fork(source, destination)
            self.assertEqual(marker.read_text(), 'retained state')
            with self.assertRaisesRegex(ValueError, 'must not overlap'):
                fork.build_framework_fork(source, source / 'new-child')
            self.assertFalse((source / 'new-child').exists())


class TestPdfPreview(unittest.TestCase):
    def test_only_disable_scripting_when_the_sandbox_is_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            pdfjs = Path(directory)
            viewer = pdfjs / 'web/viewer.js'
            sandbox = pdfjs / 'build/pdf.sandbox.js'
            viewer.parent.mkdir()
            sandbox.parent.mkdir()
            original = 'scriptingManager: AppOptions.get("enableScripting") && pdfScriptingManager,'
            viewer.write_text(original)
            sandbox.touch()
            fork.configure_pdf_preview(pdfjs)
            self.assertEqual(viewer.read_text(), original)
            sandbox.unlink()
            fork.configure_pdf_preview(pdfjs)
            self.assertIn('scriptingManager: null,', viewer.read_text())
            viewer.write_text('changed upstream implementation')
            with self.assertRaisesRegex(ValueError, 'PDF preview'):
                fork.configure_pdf_preview(pdfjs)


class TestNamespaceTransformation(unittest.TestCase):
    def test_actual_root_prefixes_only_and_provider_urls_comments_docs_are_preserved(self):
        source = b'''# Copyright upstream; documented odoo.tools remains verbatim.
"""Documentation mentions odoo.tools and https://odoo.sh without being code."""
from odoo.tools import misc
url = "https://odoo.sh/project"
url2 = "https://odoo.tools/provider"
email = "help@odoo.tools"
provider = "odoo.sh"
other_domain = "odoo.com"
unknown = "odoo.not_a_python_root"
namespace = "odoo.tools.misc"
pattern = r"^odoo\\.addons\\.base"
data_root = "odoo"
'''
        result, counts = fork.transform_python(source, 'vendor/odoo/probe.py', ['tools', 'addons'])
        text = result.decode()
        for preserved in (
            '# Copyright upstream; documented odoo.tools remains verbatim.',
            'Documentation mentions odoo.tools and https://odoo.sh',
            'https://odoo.sh/project', 'https://odoo.tools/provider', 'help@odoo.tools',
            'provider = "odoo.sh"', 'other_domain = "odoo.com"',
            'unknown = "odoo.not_a_python_root"', 'data_root = "odoo"',
        ):
            self.assertIn(preserved, text)
        self.assertIn('from jakh_erp.tools import misc', text)
        self.assertIn('namespace = "jakh_erp.tools.misc"', text)
        self.assertIn(r'^jakh_erp\.addons\.base', text)
        self.assertEqual(counts['namespaceStrings'], 2)
        compile(result, 'probe.py', 'exec')

    @unittest.skipUnless(sys.version_info >= (3, 12), 'Requires real f-string token support')
    def test_fstring_code_expressions_are_transformed(self):
        result, _ = fork.transform_python(b'x = f"{odoo.tools.misc!s}"\n', 'probe.py', ['tools'])
        self.assertIn(b'{jakh_erp.tools.misc!s}', result)

    def test_generated_javascript_loader_transform_is_limited_to_its_emitter(self):
        source = b'"""Documented odoo.define stays."""\nbody = "odoo.define(42)"\n'
        general, _ = fork.transform_python(source, 'vendor/odoo/other.py', ['tools'])
        emitter, _ = fork.transform_python(source, 'vendor/odoo/tools/js_transpiler.py', ['tools'])
        self.assertIn(b'body = "odoo.define(42)"', general)
        self.assertIn(b'body = "jakh_erp.define(42)"', emitter)
        self.assertIn(b'Documented odoo.define stays.', emitter)

    def test_changed_pinned_overlay_signatures_fail_closed(self):
        self.assertEqual(fork.replace_exact('before value after', 'value', 'new', 1, 'probe'),
                         'before new after')
        for content in ('value value', 'upstream changed'):
            with self.subTest(content=content):
                with self.assertRaisesRegex(ValueError, 'Pinned-source compatibility requires review'):
                    fork.replace_exact(content, 'value', 'new', 1, 'probe')


@unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'), 'Requires pinned native asset compiler')
class TestBrowserBootstrapCompilation(unittest.TestCase):
    def test_actual_native_asset_pipeline_keeps_loader_raw_and_boots_compiled_bundle(self):
        native = Path(os.environ['JAKH_NATIVE_SOURCE']).resolve()
        sys.path.insert(0, str(native))
        import odoo.init
        import odoo.tools.misc as native_misc
        import odoo.tools.js_transpiler as native_transpiler
        from odoo.addons.base.models.assetsbundle import JavascriptAsset
        self.assertEqual(Path(native_transpiler.__file__).resolve(),
                         native / 'odoo/tools/js_transpiler.py')
        # Execute the real pinned compiler after the maintained namespace/emitter
        # transformation. Its sole imported utility remains the actual native one.
        transformed, _ = fork.transform_python(
            (native / 'odoo/tools/js_transpiler.py').read_bytes(),
            'vendor/odoo/tools/js_transpiler.py', ['tools'])
        compiler = types.ModuleType('jakh_fork_transpiler_probe')
        with patch.dict(sys.modules, {'jakh_erp.tools.misc': native_misc}):
            exec(compile(transformed, str(native / 'odoo/tools/js_transpiler.py'), 'exec'), compiler.__dict__)
        original = (native / 'odoo/addons/web/static/src/module_loader.js').read_text()
        loader = fork.browser_loader_source(original)
        self.assertEqual(loader.splitlines()[0], '// @odoo-module ignore')
        self.assertFalse(compiler.is_odoo_module('/web/static/src/module_loader.js', loader))
        bundle = types.SimpleNamespace(env=types.SimpleNamespace(cr=types.SimpleNamespace(cache={})))
        # Use JavascriptAsset's actual detection/content/minification path, rather
        # than feeding the uncompiled loader directly to Node as the old proof did.
        with patch.object(native_transpiler, 'is_odoo_module', compiler.is_odoo_module), \
             patch.object(native_transpiler, 'transpile_javascript', compiler.transpile_javascript):
            asset = JavascriptAsset(bundle, inline=loader, url='/web/static/src/module_loader.js')
            self.assertFalse(asset.is_transpiled)
            self.assertEqual(asset.content, loader)
            self.assertTrue(asset.content.startswith('// @odoo-module ignore\n'))
            self.assertFalse(asset.content.startswith('jakh_erp.define('))
            compiled_loader = asset.minify()
            module = JavascriptAsset(bundle, inline='export const value = 42;',
                                     url='/jakh_probe/static/src/probe.js')
            self.assertTrue(module.is_transpiled)
            self.assertTrue(module.content.startswith("jakh_erp.define('@jakh_probe/probe'"))
            compiled_module = module.minify()
            # Reproduce the prior marker-displacement failure through the same
            # real parser to ensure this regression test detects that condition.
            lines = loader.splitlines(keepends=True)
            displaced = ''.join(lines[1:4]) + lines[0] + ''.join(lines[4:])
            self.assertEqual(displaced.splitlines()[3], '// @odoo-module ignore')
            broken = JavascriptAsset(bundle, inline=displaced, url='/web/static/src/module_loader.js')
            self.assertTrue(broken.is_transpiled)
            self.assertTrue(broken.content.startswith("jakh_erp.define('@web/module_loader'"))
        self.assertIsNotNone(shutil.which('node'), 'Node is required for compiled bootstrap acceptance')
        smoke = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
class ProbeEvent extends Event { constructor(name, options) { super(name); this.detail = options?.detail; } }
const initial = { csrf_token: 'synthetic-only', debug: '' };
const context = vm.createContext({ odoo: initial, location: { search: '' }, URLSearchParams,
    EventTarget, CustomEvent: ProbeEvent, console, document: { readyState: 'complete' } });
vm.runInContext(data.loader + '\n' + data.module, context);
assert.equal(context.jakh_erp, initial);
assert.equal(context.odoo, initial);
assert.equal(context.jakh_erp.define, context.odoo.define);
assert.equal(context.jakh_erp.loader.require('@jakh_probe/probe').value, 42);
context.odoo.define('legacy.namespace.probe', [], () => ({ value: 7 }));
assert.equal(context.jakh_erp.loader.require('legacy.namespace.probe').value, 7);
const previous = context.jakh_erp.loader;
vm.runInContext(data.loader, context);
assert.equal(context.jakh_erp.loader, previous);
console.log('NATIVE_COMPILED_LOADER_AND_MODULE_BOOT_PASSED');
"""
        result = subprocess.run(['node', '-e', smoke],
                                input=json.dumps({'loader': compiled_loader, 'module': compiled_module}),
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('NATIVE_COMPILED_LOADER_AND_MODULE_BOOT_PASSED', result.stdout)

    def test_missing_or_displaced_native_ignore_directive_fails_closed(self):
        native = Path(os.environ['JAKH_NATIVE_SOURCE'])
        source = (native / 'odoo/addons/web/static/src/module_loader.js').read_text()
        for changed in (source.replace('// @odoo-module ignore\n', '', 1), '// injected before marker\n' + source):
            with self.subTest(source=changed[:40]), self.assertRaisesRegex(ValueError, 'first-line ignore directive'):
                fork.browser_loader_source(changed)


if __name__ == '__main__':
    unittest.main()
