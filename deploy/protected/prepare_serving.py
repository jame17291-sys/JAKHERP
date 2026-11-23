"""Prepare source-separated serving image inputs; never embed author secrets."""
import base64
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import io
import tarfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .execution_policy import Policy
from .host_key_wrap import authority_for, make_envelope
from .host_image_settings import LABELS
from .prepare_cloud_upgrade import PYTHON_IMAGE, REHEARSAL_PYOPENSSL
from .internal_build import STUB


ARGV = ['/usr/local/bin/python3', '-I', '-B', '/opt/jakh-serving/launcher.py']


def validate_serving_backend(build, audit):
    """Do not trust a summary flag to hide a readable maintained controller."""
    root = Path(build)/'public/addons'
    if root.is_symlink() or not root.is_dir():
        raise ValueError('serving_addon_directory_refused')
    count = 0
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('serving_addon_symlink_refused')
        if path.is_file() and path.suffix == '.py' and path.name != '__manifest__.py':
            if path.read_bytes() != STUB:
                raise ValueError('readable_backend_in_serving_input')
            count += 1
    if not count or count != audit.get('encrypted_python_files'):
        raise ValueError('serving_backend_inventory_mismatch')
    return count


def database_attachment_stream(source):
    """Prefer actual DB bytes to an attachment's identifying asset URL."""
    tree = ast.parse(source)
    owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'IrAttachment')
    method = next(n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name == '_to_http_stream')
    original = ast.dump(ast.parse('self.url', mode='eval').body)
    fixed = ast.dump(ast.parse('self.url and not self.db_datas', mode='eval').body)
    branches = [n for n in ast.walk(method) if isinstance(n, ast.If)
                and ast.dump(n.test) in {original, fixed}]
    if len(branches) != 1:
        raise ValueError('native_database_attachment_branch_mismatch')
    branch = branches[0]
    if ast.dump(branch.test) == fixed:
        return source
    lines = source.splitlines(keepends=True)
    line = lines[branch.lineno - 1]
    if line.strip() != 'elif self.url:':
        raise ValueError('native_database_attachment_shape_mismatch')
    lines[branch.lineno - 1] = line.replace('elif self.url:', 'elif self.url and not self.db_datas:')
    return ''.join(lines)


def prepare_database_attachment_stream(runtime):
    """Keep the LGPL original and update its matching modification receipt."""
    relative = 'addons/base/models/ir_attachment.py'
    path = runtime / relative
    receipt_path = runtime / 'jakh-protection-source-offer/modifications.json'
    receipt = json.loads(receipt_path.read_bytes())
    row = next(r for r in receipt['files'] if r['path'] == relative)
    source = path.read_text()
    if hashlib.sha256(source.encode()).hexdigest() != row['modified_sha256']:
        raise ValueError('native_attachment_provenance_mismatch')
    updated = database_attachment_stream(source)
    path.write_text(updated)
    row['modified_sha256'] = hashlib.sha256(updated.encode()).hexdigest()
    hook = 'database-bytes-before-asset-url'
    if hook not in row['hooks']:
        row['hooks'].append(hook)
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')


def prepare(build, policy, author_public, destination, *, ring, bucket, instances, source, native_requirements):
    build, destination, source = Path(build), Path(destination), Path(source)
    if (destination.exists() or destination.is_symlink() or len(instances) != 2
            or len(set(instances)) != 2 or any(not re.fullmatch(r'jakh-erp-eval-[a-z0-9-]{1,35}', n) for n in instances)):
        raise ValueError('new_two_installation_serving_context_required')
    audit = json.loads((build / 'build-receipt.json').read_bytes())
    if not audit['public_tree_private_source_hashes_absent'] or audit['customer_distribution_approved']:
        raise ValueError('unverified_protected_serving_input')
    if (audit.get('source_boundary',{}).get('upstream_adapted',0)
            and not audit.get('adapted_backend_encrypted_for_internal_evaluation_only')):
        raise ValueError('readable_adapted_backend_in_serving_input')
    validate_serving_backend(build, audit)
    authority = json.loads(Path(author_public).read_bytes())
    version, _ = authority_for(ring)
    if authority['name'] != version or authority['algorithm'] != 'RSA_DECRYPT_OAEP_3072_SHA256':
        raise ValueError('wrong_serving_key_authority')
    destination.mkdir(mode=0o700)
    target = destination / 'release'
    shutil.copytree(build / 'public', target)
    prepare_database_attachment_stream(target / 'runtime/jakh_erp')
    for name in ('expected-manifest.json', 'release-public-key.bin'):
        shutil.copyfile(build / 'authority' / name, target / name)
    shutil.copyfile(policy, target / 'policy.json')
    manifest = json.loads((target / 'expected-manifest.json').read_bytes())
    public = Ed25519PublicKey.from_public_bytes((target / 'release-public-key.bin').read_bytes())
    Policy.verified(json.loads((target / 'policy.json').read_bytes()), public, manifest['source_commit'])
    encrypted = (target / 'erp.bundle.json').read_bytes()
    key = (build / 'private/bundle-key.bin').read_bytes()
    wrapped = make_envelope(key, encrypted, serialization.load_pem_public_key(authority['pem'].encode()), ring=ring)
    (destination / 'wrapped-key.json').write_text(json.dumps(wrapped, sort_keys=True))
    spec = {'schema': 1, 'authority_ring': ring, 'bucket': bucket, 'instance_names': instances,
            'bundle_sha256': hashlib.sha256(encrypted).hexdigest()}
    (destination / 'spec.json').write_text(json.dumps(spec, sort_keys=True))
    here = Path(__file__).parent
    helper = destination / 'jakh_eval'
    helper.mkdir()
    (helper / '__init__.py').write_text('"""Measured protected serving infrastructure."""\n')
    for name in ('serving_workload.py', 'attested_release.py', 'host_component_workload.py',
                 'host_key_wrap.py', 'host_proof.py', 'erp_vault.py', 'distribution.py'):
        shutil.copyfile(here / name, helper / name)
    (destination / 'launcher.py').write_text('''import json,sys
sys.path.insert(0,"/opt/jakh-serving")
from jakh_eval.serving_workload import main
from jakh_eval.host_component_workload import Refused
try:
    main()
except Exception as error:
    print(json.dumps({'event':'protected_serving_refused','stage':error.stage if isinstance(error,Refused) else type(error).__name__}),flush=True)
    raise SystemExit(1) from None
''')
    # Do not fetch a different upstream source to make a build pass.
    shutil.copyfile(native_requirements, destination / 'native-requirements.txt')
    tracked = subprocess.check_output(['git', '-C', str(source), 'archive', '--format=tar',
        manifest['source_commit'], 'deploy/rtlcss', 'scripts/install_rtlcss.py', 'deploy/requirements-jakh.lock.txt'])
    with tarfile.open(fileobj=io.BytesIO(tracked)) as archive:
        for entry in archive:
            if entry.isdir():
                continue
            if not entry.isfile() or '..' in Path(entry.name).parts:
                raise ValueError('untracked_or_nonregular_serving_compiler_input')
            if entry.name.startswith('deploy/rtlcss/'):
                relative = Path('rtlcss') / Path(entry.name).relative_to('deploy/rtlcss')
            elif entry.name == 'scripts/install_rtlcss.py':
                relative = Path('install_rtlcss.py')
            elif entry.name == 'deploy/requirements-jakh.lock.txt':
                relative = Path('product-requirements.txt')
            else:
                raise ValueError('unexpected_serving_compiler_input')
            output = destination / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(archive.extractfile(entry).read())
    (destination / 'protection-requirements.txt').write_text(
        (here / 'requirements-prototype.lock.txt').read_text().rstrip() + '\n' + REHEARSAL_PYOPENSSL + '\n')
    dockerfile = f'''FROM {PYTHON_IMAGE} AS deps
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev libldap2-dev libsasl2-dev libssl-dev nodejs npm
COPY native-requirements.txt product-requirements.txt protection-requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/native-requirements.txt \\
 && pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /tmp/product-requirements.txt \\
 && pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /tmp/protection-requirements.txt
COPY rtlcss /opt/jakh-rtlcss
COPY install_rtlcss.py /tmp/install_rtlcss.py
RUN python /tmp/install_rtlcss.py --bundle /opt/jakh-rtlcss --verify-only \\
 && npm ci --prefix /opt/jakh-rtlcss --offline --ignore-scripts --omit=dev --no-audit --no-fund
FROM {PYTHON_IMAGE}
RUN groupadd --gid 65532 jakh && useradd --uid 65532 --gid 65532 --home-dir /tmp --no-create-home jakh \\
 && apt-get update && apt-get install -y --no-install-recommends libpq5 libldap-2.5-0 libsasl2-2 libssl3 libmagic1 \\
 chromium chromium-sandbox fonts-dejavu-core fonts-noto-core fonts-noto-extra nodejs nginx-light ca-certificates \\
 && rm -rf /var/lib/apt/lists/*
COPY --from=deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=deps /opt/jakh-rtlcss /opt/jakh-rtlcss
ENV PATH="/opt/jakh-rtlcss/node_modules/.bin:$PATH"
WORKDIR /opt/jakh-serving
COPY release release
COPY jakh_eval jakh_eval
COPY launcher.py wrapped-key.json spec.json ./
RUN chmod -R a+rX /opt/jakh-serving /opt/jakh-rtlcss && python -m pip check
USER 65532:65532
EXPOSE 8443/tcp
'''
    dockerfile += ''.join(f'LABEL {k}={json.dumps(v)}\n' for k, v in LABELS.items())
    (destination / 'Dockerfile').write_text(dockerfile + 'ENTRYPOINT ' + json.dumps(ARGV) + '\n')
    names = ('release', 'jakh_eval', 'launcher.py', 'wrapped-key.json', 'spec.json', 'rtlcss', 'install_rtlcss.py',
             'native-requirements.txt', 'product-requirements.txt', 'protection-requirements.txt', 'Dockerfile')
    (destination / '.dockerignore').write_text('*\n' + ''.join('!' + n + '\n!' + n + '/**\n' for n in names))
    private = [form for secret in (key, (build / 'private/release-signer.bin').read_bytes())
               for form in (secret, base64.b64encode(secret), secret.hex().encode())]
    for path in destination.rglob('*'):
        if path.is_symlink() or (path.is_file() and any(k in path.read_bytes() for k in private)):
            raise ValueError('serving_context_private_material_refused')
    return spec
