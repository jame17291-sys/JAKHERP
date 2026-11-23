"""Internal actual-ERP Python bundle and in-memory importer.

Does not reuse/relax the public-fixture gate. This internal format is not a
customer release or an authority to relicense. Hardware/key-release and the
application execution boundary are required separately: code already executing
inside this interpreter can inspect memory. No claim otherwise is made here.
"""
import base64
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import re
import warnings

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature, InvalidTag

from .distribution import module_name

MAX_BYTES = 32 * 1024 * 1024
PURPOSE = 'internal-real-erp-security-evaluation'
MIGRATION_PATH = re.compile(
    r'addons/jakh_\w+/migrations/\d+(?:\.\d+)*/(?:pre|post|end)-[A-Za-z0-9_][A-Za-z0-9_-]*\.py'
)


class Refused(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def seal(report, contents, signer, target, *, include_adapted=False):
    if report.get('purpose') != PURPOSE or report.get('customer_distribution_approved') is not False:
        raise Refused('internal_evaluation_only')
    if not isinstance(signer, Ed25519PrivateKey) or not re.fullmatch(r'[a-z0-9-]{1,63}', target):
        raise Refused('invalid_authority_or_target')
    if type(include_adapted) is not bool:
        raise Refused('invalid_internal_adapted_scope')
    lanes = ('backend_candidate', 'acceptance_only', 'upstream_adapted') if include_adapted else ('backend_candidate', 'acceptance_only')
    modules = {}
    for row in report['files']:
        if row['lane'] not in lanes or not row['path'].endswith('.py'):
            continue
        content = contents[row['path']]
        if hashlib.sha256(content).hexdigest() != row['sha256']:
            raise Refused('source_changed')
        if '/migrations/' in row['path']:
            if not MIGRATION_PATH.fullmatch(row['path']):
                raise Refused('migration_path_refused')
            name, package = '@file:'+row['path'], False
        else:
            name, package = module_name(row['path'])
        if name in modules:
            raise Refused('duplicate_module')
        modules[name] = {'package':package, 'source':base64.b64encode(content).decode(), 'sha256':row['sha256']}
    payload = canonical(modules)
    if not modules or len(payload) > MAX_BYTES:
        raise Refused('invalid_payload_size')
    manifest = {'schema':1, 'purpose':PURPOSE, 'customer_distribution_approved':False,
        'target':target, 'source_commit':report['source_commit'],
        'distribution_sha256':hashlib.sha256(canonical(report)).hexdigest(),
        'payload_sha256':hashlib.sha256(payload).hexdigest(), 'module_count':len(modules)}
    key, nonce = AESGCM.generate_key(bit_length=256), os.urandom(12)
    signed = {'manifest':manifest, 'nonce':base64.b64encode(nonce).decode(),
        'ciphertext':base64.b64encode(AESGCM(key).encrypt(nonce, payload, canonical(manifest))).decode()}
    return {**signed, 'signature':base64.b64encode(signer.sign(canonical(signed))).decode()}, key


def _compile_protected(source, filename):
    # Compile warnings and SyntaxError output can disclose original source lines.
    # The input is signed, so report invalid code without emitting its text.
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', SyntaxWarning)
        warnings.simplefilter('ignore', DeprecationWarning)
        try:
            return compile(source, filename, 'exec', dont_inherit=True)
        except (SyntaxError, ValueError):
            pass
    raise Refused('protected_source_compile_refused')


def unlock(bundle, key, trusted_signer, expected_manifest, public_addons):
    try:
        if set(bundle) != {'manifest', 'nonce', 'ciphertext', 'signature'} or len(canonical(bundle)) > MAX_BYTES*2:
            raise Refused('invalid_bundle')
        signed = {k:bundle[k] for k in ('manifest', 'nonce', 'ciphertext')}
        trusted_signer.verify(base64.b64decode(bundle['signature'], validate=True), canonical(signed))
        manifest = bundle['manifest']
        if (manifest != expected_manifest or manifest.get('purpose') != PURPOSE
                or manifest.get('customer_distribution_approved') is not False):
            raise Refused('bundle_target_refused')
        nonce = base64.b64decode(bundle['nonce'], validate=True)
        plain = AESGCM(key).decrypt(nonce, base64.b64decode(bundle['ciphertext'], validate=True), canonical(manifest))
        if len(plain) > MAX_BYTES or hashlib.sha256(plain).hexdigest() != manifest['payload_sha256']:
            raise Refused('payload_refused')
        modules = json.loads(plain)
        if not isinstance(modules, dict) or len(modules) != manifest['module_count']:
            raise Refused('module_inventory_refused')
        compiled = {}
        for name, value in modules.items():
            valid_name = re.fullmatch(r'jakh_\w+(?:\.\w+)*', name)
            if name.startswith('@file:'):
                valid_name = MIGRATION_PATH.fullmatch(name[6:])
            if (not valid_name or set(value) != {'package','source','sha256'}
                    or type(value['package']) is not bool):
                raise Refused('module_metadata_refused')
            source = base64.b64decode(value['source'], validate=True)
            if hashlib.sha256(source).hexdigest() != value['sha256']:
                raise Refused('module_hash_refused')
            filename = '<jakh-protected-migration>' if name.startswith('@file:') else '<jakh-protected:'+name+'>'
            compiled[name] = (value['package'], _compile_protected(source, filename))
        return Vault(compiled, public_addons)
    except Refused:
        raise
    except (InvalidSignature, InvalidTag, ValueError, TypeError, KeyError):
        raise Refused('bundle_authentication_refused') from None


class Vault(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, modules, public_addons):
        self.__modules = modules
        self.__root = Path(public_addons).resolve()

    def __repr__(self):
        return '<JAKH protected ERP importer>'

    def _name(self, fullname):
        for prefix in ('odoo.addons.', 'jakh_erp.addons.'):
            if fullname.startswith(prefix):
                return fullname[len(prefix):]
        return fullname

    def find_spec(self, fullname, path=None, target=None):
        name = self._name(fullname)
        value = self.__modules.get(name)
        if value is None:
            return None
        return importlib.util.spec_from_loader(fullname, self, is_package=value[0])

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = self._name(module.__name__)
        package, code = self.__modules[name]
        # Native resource helpers use __file__ to locate public XML/assets.
        # Keep that compatible path, whose Python file is only a public stub;
        # executable code retains a source-free pseudo filename.
        relative = name.split('.')
        module.__file__ = str(self.__root.joinpath(*relative, '__init__.py')) if package else str(self.__root.joinpath(*relative).with_suffix('.py'))
        module.__cached__ = None
        if package:
            module.__path__ = [str(self.__root.joinpath(*name.split('.')))]
        # A pseudo filename and no source-loader/cache API keep original
        # text out of ordinary introspection. In-process code remains trusted.
        exec(code, module.__dict__)

    def get_source(self, fullname):
        raise OSError('Protected application source is unavailable.')

    def get_data(self, path):
        raise OSError('Protected application source is unavailable.')

    def exec_migration(self, relative_path, namespace):
        # Native migration hooks must call this instead of loading a plaintext
        # file. The exact signed source is retained; no migration is discarded.
        value = self.__modules.get('@file:'+relative_path)
        if value is None or type(namespace) is not dict:
            raise Refused('migration_refused')
        exec(value[1], namespace)
