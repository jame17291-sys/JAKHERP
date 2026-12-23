"""Build a NEW canonical JAKH runtime with explicit legacy compatibility.

The input is a manifest-verified lean runtime from build_lean_runtime.py. This
tool never imports the framework, opens a database, edits its input or activates
the output. It preserves upstream notices, XML IDs/data roots, URLs and protocol
identifiers. A successful build is packaging evidence, not runtime acceptance.
"""
import argparse
import ast
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tokenize

CANONICAL = 'jakh_erp'
LEGACY = 'odoo'
MANIFEST = 'runtime-manifest.json'
UPSTREAM_MANIFEST = 'upstream-runtime-manifest.json'
RECEIPT = 'framework-fork-receipt.json'

COMPAT = '''"""Canonical JAKH implementation with same-object legacy imports."""
import importlib
import importlib.abc
import importlib.util
import sys

class _LegacyLoader(importlib.abc.Loader):
    def __init__(self, canonical):
        self.canonical = canonical

    def create_module(self, spec):
        module = importlib.import_module(self.canonical)
        self.original_spec = module.__spec__
        return module

    def exec_module(self, module):
        module.__spec__ = self.original_spec

    def _native_spec(self):
        spec = importlib.util.find_spec(self.canonical)
        if spec is None:
            raise ImportError(self.canonical)
        return spec

    def get_code(self, fullname):
        spec = self._native_spec()
        return spec.loader.get_code(self.canonical)

    def get_source(self, fullname):
        spec = self._native_spec()
        return spec.loader.get_source(self.canonical)

    def get_filename(self, fullname):
        spec = self._native_spec()
        if spec.origin is None:
            raise ImportError('Legacy CLI requires a source-file origin: ' + fullname)
        return spec.origin

class _LegacyFinder(importlib.abc.MetaPathFinder):
    _jakh_legacy_alias = True

    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith('odoo.'):
            return None
        canonical = 'jakh_erp' + fullname[len('odoo'):]
        try:
            native = importlib.util.find_spec(canonical)
        except ModuleNotFoundError as error:
            if error.name and (error.name == canonical or canonical.startswith(error.name + '.')):
                return None
            raise
        if native is None:
            return None
        return importlib.util.spec_from_loader(
            fullname, _LegacyLoader(canonical),
            is_package=native.submodule_search_locations is not None,
        )

if not any(getattr(finder, '_jakh_legacy_alias', False) for finder in sys.meta_path):
    sys.meta_path.insert(0, _LegacyFinder())
sys.modules.setdefault('odoo', sys.modules[__name__])
'''
LEGACY_ENTRY = '''"""Legacy import entry point; implementation resides in jakh_erp."""
import importlib
import sys
sys.modules[__name__] = importlib.import_module('jakh_erp')
'''
CANONICAL_EXECUTABLE = '''#!/usr/bin/env python3
"""JAKH ERP runtime entry point; engine version/provenance remain unchanged."""
from jakh_erp.cli.command import main
if __name__ == '__main__':
    main()
'''
LEGACY_EXECUTABLE = '''#!/usr/bin/env python3
"""Legacy command compatibility for the canonical JAKH implementation."""
from jakh_erp.cli.command import main
if __name__ == '__main__':
    main()
'''


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def payload_files(root):
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Symlink is not permitted in runtime input/output: ' + str(path))
        if '__pycache__' in path.parts or path.suffix in ('.pyc', '.pyo'):
            continue
        if path.is_file() and path != root / MANIFEST:
            yield path


def verify_runtime(root):
    """Validate every recorded byte and reject unlisted application files."""
    manifest_path = root / MANIFEST
    if manifest_path.is_symlink():
        raise ValueError('Runtime manifest must be a regular file')
    raw = manifest_path.read_bytes()
    document = json.loads(raw)
    recorded = set()
    for entry in document['files']:
        name = entry['path']
        relative = PurePosixPath(name)
        if (not isinstance(name, str) or relative.is_absolute() or '..' in relative.parts
                or relative.as_posix() != name or name == MANIFEST or name in recorded):
            raise ValueError('Invalid or duplicate runtime manifest path')
        path = root.joinpath(*relative.parts)
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing/nonregular runtime file: ' + name)
        content = path.read_bytes()
        if len(content) != entry['bytes'] or sha256(content) != entry['sha256']:
            raise ValueError('Runtime manifest integrity failure: ' + name)
        recorded.add(name)
    actual = {path.relative_to(root).as_posix() for path in payload_files(root)}
    if recorded != actual:
        raise ValueError('Runtime manifest file closure mismatch; unlisted/missing files require review')
    return document, raw


def docstring_ranges(tree):
    ranges = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                value = node.body[0].value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    ranges.append(((value.lineno, value.col_offset), (value.end_lineno, value.end_col_offset)))
    return ranges


def root_module_names(package):
    return sorted({path.stem for path in package.glob('*.py')}
                  | {path.name for path in package.iterdir()
                     if path.is_dir() and path.name != '__pycache__' and path.name.isidentifier()})


def transform_python(content, filename, roots):
    """Rewrite code tokens and actual dotted package roots, preserving docs.

    In particular odoo.sh/com/org and URL/email strings are not namespace
    imports. Only roots actually present in this package qualify. JS compiler
    output gets a separate, file-specific emitted-loader transform below.
    """
    tree = ast.parse(content, filename=filename)
    docs = sorted(docstring_ranges(tree))
    doc_index = 0
    prefixes = '|'.join(re.escape(root) for root in roots)
    dotted = re.compile(r'(?<![\w./@:-])odoo(?P<separator>\\*\.)(?=(?:' + prefixes + r')(?:\\*\.|\b))')
    urls = re.compile(r'''(?:https?|ftp)://[^\s<>"']+|mailto:[^\s<>"']+|[\w.+%\-]+@[\w.\-]+\.[A-Za-z]{2,}''')
    changed_tokens = Counter()
    result = []
    for token in tokenize.tokenize(io.BytesIO(content).readline):
        text = token.string
        while doc_index < len(docs) and docs[doc_index][1] < token.start:
            doc_index += 1
        is_doc = (doc_index < len(docs) and docs[doc_index][0] <= token.start
                  and token.end <= docs[doc_index][1])
        if token.type == tokenize.NAME and text == LEGACY:
            text = CANONICAL
            changed_tokens['codeNames'] += 1
        elif token.type in (tokenize.STRING, getattr(tokenize, 'FSTRING_MIDDLE', -1)) and not is_doc:
            protected = [(match.start(), match.end()) for match in urls.finditer(text)]
            def replacement(match):
                if any(start <= match.start() < end for start, end in protected):
                    return match.group(0)
                changed_tokens['namespaceStrings'] += 1
                return CANONICAL + match['separator']
            text = dotted.sub(replacement, text)
            if filename == 'vendor/odoo/tools/js_transpiler.py':
                count = text.count('odoo.define(')
                text = text.replace('odoo.define(', 'jakh_erp.define(')
                changed_tokens['compilerLoaderCalls'] += count
        result.append(token._replace(string=text))
    updated = tokenize.untokenize(result)
    compile(updated, filename, 'exec')
    # Original comment tokens include upstream copyright/license statements.
    original_comments = [token.string for token in tokenize.tokenize(io.BytesIO(content).readline)
                         if token.type == tokenize.COMMENT]
    new_comments = [token.string for token in tokenize.tokenize(io.BytesIO(updated).readline)
                    if token.type == tokenize.COMMENT]
    if original_comments != new_comments:
        raise ValueError('Python comments changed unexpectedly: ' + filename)
    return updated, dict(changed_tokens)


def replace_exact(content, old, new, count, description):
    if content.count(old) != count:
        raise ValueError('Pinned-source compatibility requires review: ' + description)
    return content.replace(old, new)


def browser_loader_source(content):
    """Keep the native ignore directive first so the asset compiler runs raw bootstrap."""
    marker = '// @odoo-module ignore\n'
    if not content.startswith(marker):
        raise ValueError('Pinned-source compatibility requires review: browser loader first-line ignore directive')
    for old, new in (
        ('(function (odoo) {', '(function (jakh_erp) {'),
        ('if (odoo.loader)', 'if (jakh_erp.loader)'),
        ('odoo.define =', 'jakh_erp.define ='),
        ('odoo.loader =', 'jakh_erp.loader ='),
        ('if (odoo.debug &&', 'if (jakh_erp.debug &&'),
        ('odoo.debug = "";', 'jakh_erp.debug = "";'),
        ('})((globalThis.odoo ||= {}));', '})((globalThis.jakh_erp ||= {}));'),
    ):
        content = replace_exact(content, old, new, 1, 'browser loader ' + old)
    bridge = ('// Canonical and legacy browser APIs intentionally share one bootstrap object.\n'
              'globalThis.jakh_erp ||= globalThis.odoo || {};\n'
              'globalThis.odoo = globalThis.jakh_erp;\n')
    return marker + bridge + content[len(marker):]


def configure_pdf_preview(pdfjs):
    """Keep form rendering without requesting a missing PDF scripting sandbox."""
    if (pdfjs / 'build/pdf.sandbox.js').is_file():
        return
    viewer = pdfjs / 'web/viewer.js'
    viewer.write_text(replace_exact(
        viewer.read_text(),
        'scriptingManager: AppOptions.get("enableScripting") && pdfScriptingManager,',
        'scriptingManager: null, // No PDF scripting sandbox in this distribution.',
        1, 'PDF preview without the optional scripting sandbox',
    ))


def reviewed_overlays(package):
    """Small explicit contracts that cannot be inferred from dotted names."""
    configure_pdf_preview(package / 'addons/web/static/lib/pdfjs')
    menu_service = package / 'addons/web/static/src/webclient/menus/menu_service.js'
    menu_service.write_text(replace_exact(
        menu_service.read_text(),
        'const key = JSON.stringify({ debug: debugMode.isActive() });',
        'const key = JSON.stringify({ debug: debugMode.isActive(), lang: session.user_context?.lang });',
        1, 'web client menu cache must follow the signed-in language',
    ))
    routing = package / 'http/routing_map.py'
    routing.write_text(replace_exact(
        routing.read_text(), "path[:2] == ['odoo', 'addons']",
        "path[:2] in (['jakh_erp', 'addons'], ['odoo', 'addons'])", 2,
        'controller addon ownership checks',
    ))
    diagnostics = package / 'netsvc.py'
    diagnostics.write_text(replace_exact(
        diagnostics.read_text(), "frame.filename.endswith('/odoo/http/router.py')",
        "frame.filename.endswith(('/jakh_erp/http/router.py', '/odoo/http/router.py'))", 1,
        'diagnostic traceback router suffix',
    ))
    test_helpers = package / 'tests/common.py'
    test_helpers.write_text(replace_exact(
        test_helpers.read_text(), 'filename.rsplit("/odoo/addons/", 1)[1]',
        'filename.replace("/jakh_erp/addons/", "/odoo/addons/").rsplit("/odoo/addons/", 1)[1]', 1,
        'native test helper addon source path',
    ))
    dispatcher = package / 'http/dispatcher.py'
    needle = '    module = type(exception).__module__\n'
    dispatcher.write_text(replace_exact(
        dispatcher.read_text(), needle,
        needle + "    # Preserve established RPC/browser exception keys at the wire boundary.\n"
        "    if module == 'jakh_erp' or module.startswith('jakh_erp.'):\n"
        "        module = 'odoo' + module[len('jakh_erp'):]\n", 1,
        'exception serialization boundary',
    ))
    transport = package / 'http/server.py'
    transport.write_text(replace_exact(
        transport.read_text(), "f'odoo/{jakh_erp.release.series}'",
        "f'JAKH-ERP/{jakh_erp.release.version}'", 1,
        'HTTP product token with truthful engine version',
    ))
    startup = package / 'cli/server.py'
    startup.write_text(replace_exact(
        startup.read_text(), '"Odoo version %s"', '"JAKH ERP engine version %s"', 1,
        'operator startup banner',
    ))
    help_page = package / 'cli/help.py'
    help_page.write_text(replace_exact(
        help_page.read_text(), '        Odoo {version}\n',
        '        JAKH ERP (engine {version})\n', 1,
        'operator CLI help heading',
    ))
    loader = package / 'addons/web/static/src/module_loader.js'
    loader.write_text(browser_loader_source(loader.read_text()))
    for path in (routing, diagnostics, test_helpers, dispatcher, transport, startup, help_page):
        compile(path.read_bytes(), str(path), 'exec')


def build_framework_fork(source, destination):
    if sys.version_info < (3, 12):
        raise ValueError('Use Python 3.12+ for native source and f-string token support')
    builder_digest = sha256(Path(__file__).read_bytes())
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('Destination must be NEW; existing runtimes are never overwritten')
    destination = destination.parent.resolve(strict=True) / destination.name
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError('Input and output runtimes must not overlap')
    original, original_raw = verify_runtime(source)
    if 'frameworkFork' in original or (source / 'vendor/jakh_erp').exists():
        raise ValueError('Input must be the original lean runtime, not a previously transformed fork')
    package_source = source / 'vendor/odoo'
    if not (package_source / '__main__.py').is_file() or (package_source / '__init__.py').exists():
        raise ValueError('Expected the pinned upstream namespace-package layout')
    if not (source / 'vendor/LICENSE').is_file():
        raise ValueError('Upstream license must be present in the runtime')
    roots = root_module_names(package_source)
    changes, updates, token_totals = [], {}, Counter()
    bare_literals = []
    for base in (package_source, source / 'addons'):
        for path in sorted(base.rglob('*.py')):
            name = path.relative_to(source).as_posix()
            content = path.read_bytes()
            updated, counts = transform_python(content, name, roots)
            token_totals.update(counts)
            for node in ast.walk(ast.parse(content, filename=name)):
                if isinstance(node, ast.Constant) and node.value == 'odoo':
                    bare_literals.append({'path': name, 'line': node.lineno,
                                          'policy': 'preserve; only reviewed routing ownership checks are expanded'})
            if updated != content:
                updates[name] = updated
    # All source integrity and transformation validation precedes output creation.
    shutil.copytree(source, destination,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
    verify_runtime(destination)
    package = destination / 'vendor/jakh_erp'
    (destination / 'vendor/odoo').rename(package)
    for name, content in updates.items():
        target_name = name.replace('vendor/odoo/', 'vendor/jakh_erp/', 1)
        (destination / target_name).write_bytes(content)
    (package / '__init__.py').write_text(COMPAT)
    legacy = destination / 'vendor/odoo'
    legacy.mkdir()
    (legacy / '__init__.py').write_text(LEGACY_ENTRY)
    (destination / 'vendor/jakh-erp').write_text(CANONICAL_EXECUTABLE)
    (destination / 'vendor/jakh-erp').chmod(0o755)
    legacy_executable = destination / 'vendor/odoo-bin'
    if not legacy_executable.exists():
        legacy_executable.write_text(LEGACY_EXECUTABLE)
    legacy_executable.chmod(0o755)
    reviewed_overlays(package)
    # The saved source manifest retains original paths, hashes and provenance.
    (destination / UPSTREAM_MANIFEST).write_bytes(original_raw)
    for entry in original['files']:
        old_name = entry['path']
        new_name = old_name.replace('vendor/odoo/', 'vendor/jakh_erp/', 1)
        target = destination / new_name
        digest = sha256(target.read_bytes())
        if digest != entry['sha256']:
            changes.append({'sourcePath': old_name, 'path': new_name,
                            'beforeSha256': entry['sha256'], 'afterSha256': digest})
    receipt = {
        'schema': 1, 'status': 'built isolated candidate; not runtime accepted or activated',
        'canonicalPythonPackage': CANONICAL, 'legacyPythonAlias': LEGACY,
        'canonicalBrowserGlobal': CANONICAL, 'legacyBrowserAlias': LEGACY,
        'sourceManifestSha256': sha256(original_raw),
        'builderSha256': builder_digest,
        'inputFilesVerified': len(original['files']), 'pythonFilesRewritten': len(updates),
        'tokenChanges': dict(token_totals), 'actualPythonRootPrefixes': roots,
        'bareOdooLiteralsReviewedByPolicy': bare_literals,
        'explicitOverlays': ['same-object import loader with runpy source/code/origin',
                             'dual-prefix controller addon ownership',
                             'dual-path diagnostic and native test helper matching',
                             'legacy exception names at serialization boundary',
                             'shared canonical/legacy browser loader',
                             'JAKH HTTP product token and startup/help banners with real engine version',
                             'canonical executable and legacy command compatibility',
                             'canonical operational bootstrap XML reference paths'],
        'preserved': ['input runtime', 'Python comments and docstrings',
                      'upstream/third-party notices and licenses', 'provider URLs and domains',
                      'XML roots and XML IDs', 'model/table names and accounting/reference literals',
                      'upstream release metadata and real versions', 'existing APIs and routes'],
        'changedFiles': changes,
        'unverified': ['registry/schema installation', 'full browser and EN/AR/RTL assets',
                       'business workflows and security', 'customer migration and external clients',
                       'deployment/cutover/recovery', 'distribution wheel/installer metadata'],
    }
    (destination / RECEIPT).write_text(json.dumps(receipt, indent=2) + '\n')
    document = json.loads(original_raw)
    for fixture in document.get('testSupport', []):
        fixture['path'] = fixture['path'].replace('vendor/odoo/', 'vendor/jakh_erp/', 1)
        fixture['namespaceInitializers'] = [name.replace('vendor/odoo/', 'vendor/jakh_erp/', 1)
                                           for name in fixture['namespaceInitializers']]
    for asset in document.get('bootstrapMetadata', {}).get('assets', []):
        asset['references'] = [name.replace('vendor/odoo/', 'vendor/jakh_erp/', 1)
                               for name in asset['references']]
    document['files'] = [{'path': path.relative_to(destination).as_posix(),
                          'bytes': path.stat().st_size, 'sha256': sha256(path.read_bytes())}
                         for path in payload_files(destination)]
    document['runtimePayloadBytes'] = sum(entry['bytes'] for entry in document['files'])
    document['savedBytes'] = document['sourceBytes'] - document['runtimePayloadBytes']
    document['frameworkFork'] = {key: receipt[key] for key in (
        'status', 'canonicalPythonPackage', 'legacyPythonAlias', 'canonicalBrowserGlobal',
        'legacyBrowserAlias', 'sourceManifestSha256', 'builderSha256')}
    document['frameworkFork'].update(receiptPath=RECEIPT, upstreamManifestPath=UPSTREAM_MANIFEST)
    (destination / MANIFEST).write_text(json.dumps(document, indent=2) + '\n')
    # All application source is readable by the unprivileged runtime user.
    # Preserve executable source scripts; never modify external private state.
    for path in [destination, *destination.rglob('*')]:
        path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o111 else 0o644)
    verify_runtime(destination)
    _, after_raw = verify_runtime(source)
    if after_raw != original_raw:
        raise ValueError('Input runtime manifest changed during the build')
    if sha256(Path(__file__).read_bytes()) != builder_digest:
        raise ValueError('Builder source changed during the build; discard this unaccepted output')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True, help='Original manifest-verified lean runtime')
    parser.add_argument('--destination', type=Path, required=True, help='NEW isolated output directory')
    args = parser.parse_args()
    receipt = build_framework_fork(args.runtime, args.destination)
    print(json.dumps({key: receipt[key] for key in (
        'status', 'inputFilesVerified', 'pythonFilesRewritten', 'sourceManifestSha256', 'builderSha256')}, indent=2))


if __name__ == '__main__':
    main()
