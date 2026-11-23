"""Author-side package for the synthetic attested R45/R46/R47 rehearsals."""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import shutil

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .cloud_upgrade_workload import INSTALLATIONS, RESULT, sha
from .execution_policy import Policy
from .host_key_wrap import authority_for, canonical, make_envelope
from .host_image_settings import ARGV, LABELS
from .upgrade_plan import SIGNING_DOMAIN, UpgradePlan


POSTGRES_IMAGE = ('postgres:16.15-bookworm@sha256:'
                  '0ea6700a3b4f0ae6ce746519073558aed4d88a79d8d07622a9a644946c7319c4')
PYTHON_IMAGE = ('python:3.12.14-slim-bookworm@sha256:'
                '392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e')
REHEARSAL_PYOPENSSL = (
    'pyOpenSSL==26.4.0 '
    '--hash=sha256:f0eb0cb2d581d3ad2b9c489468485e7f2ab6727d08401bcf9d824c3caddf3c1c'
)


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, value):
    with path.open('xb') as stream:
        stream.write(canonical(value) + b'\n')


def prepare(*, base, target, base_policy, target_policy, authority_public, fixtures,
            native_requirements, product_requirements, suffix, expires, destination, base_name="r45", target_name="r46", before_count=160, fixture_hashes=None):
    if (not re.fullmatch(r'[a-z][a-z0-9]{2,12}', suffix)
            or expires <= datetime.now(timezone.utc) or destination.exists()):
        raise ValueError('invalid_new_cloud_upgrade_preparation_scope')
    if (base_name, target_name, before_count) not in {('r45', 'r46', 160), ('r46', 'r47', 166)}:
        raise ValueError('unsupported_rehearsal_release_path')
    ring = 'jakh-erp-host-eval-' + suffix
    instance = 'jakh-erp-eval-' + suffix
    bucket = 'jakh-quarterly-sim-261121-' + suffix + '-973623904233'
    public = read_json(authority_public)
    key_version, _ = authority_for(ring)
    if (public.get('name') != key_version or public.get('algorithm') != 'RSA_DECRYPT_OAEP_3072_SHA256'
            or public.get('protectionLevel') != 'SOFTWARE'):
        raise ValueError('unexpected_cloud_author_public_key')
    author_rsa = serialization.load_pem_public_key(public['pem'].encode())
    inventories = read_json(fixtures/'inventories.json')
    if not (len(inventories['pilot']) == len(inventories['second']) == before_count
            and len(inventories['r46-reference']) == 166):
        raise ValueError('unexpected_synthetic_rehearsal_inventory')
    destination.mkdir(mode=0o700)
    private = []
    manifests = {}
    for label, build, policy_path in ((base_name, base, base_policy), (target_name, target, target_policy)):
        output = destination/label
        audit = read_json(build/'build-receipt.json')
        if not audit['public_tree_private_source_hashes_absent'] or audit['customer_distribution_approved']:
            raise ValueError('unverified_encrypted_input')
        shutil.copytree(build/'public', output, symlinks=True)
        for name in ('expected-manifest.json', 'release-public-key.bin'):
            shutil.copyfile(build/'authority'/name, output/name)
        shutil.copyfile(policy_path, output/'policy.json')
        manifest = read_json(output/'expected-manifest.json')
        policy = read_json(output/'policy.json')
        verify = Ed25519PublicKey.from_public_bytes((output/'release-public-key.bin').read_bytes())
        Policy.verified(policy, verify, manifest['source_commit'])
        private.extend((build/'private'/name).read_bytes() for name in ('bundle-key.bin','release-signer.bin'))
        manifests[label] = manifest

    r45_bytes = (destination/base_name/'erp.bundle.json').read_bytes()
    r46_bytes = (destination/target_name/'erp.bundle.json').read_bytes()
    digest = hashlib.sha256(r46_bytes).hexdigest()
    nonce = secrets.token_bytes(12)
    wrapped_base = nonce + AESGCM(private[2]).encrypt(nonce, private[0], hashlib.sha256(r45_bytes).digest())
    write_json(destination/'wrapped-key.json', make_envelope(private[2], r46_bytes, author_rsa, ring=ring))
    spec = {'authority_ring':ring,'instance_name':instance,'bucket':bucket,'run_nonce':secrets.token_hex(32),
            'bundle_sha256':digest,'wrapped_r45':base64.b64encode(wrapped_base).decode(),
            'expected_result_sha256':hashlib.sha256(canonical(RESULT)).hexdigest(),
            'base_release':base_name,'target_release':target_name,'before_modules':before_count,'after_modules':166,
            'fixtures':fixture_hashes or {tenant:{'db.dump':sha(fixtures/tenant/'reviewed.dump'),
                'filestore.tar.gz':sha(fixtures/tenant/'filestore.tar.gz')} for tenant in INSTALLATIONS}}
    if fixture_hashes is not None:
        if (set(fixture_hashes) != set(INSTALLATIONS) or any(
                set(files) != {'db.dump','filestore.tar.gz'} or any(
                not re.fullmatch(r'[0-9a-f]{64}', value) for value in files.values())
                for files in fixture_hashes.values())):
            raise ValueError('invalid_author_verified_cloud_fixture_hashes')
        spec['fixtures'] = fixture_hashes
    if target_name == 'r47':
        result = dict(RESULT, payroll_workflows_verified=2, payslip_pdfs_verified=2, wps_agent_pending=True)
        spec['expected_result_sha256'] = hashlib.sha256(canonical(result)).hexdigest()
    write_json(destination/'spec.json', spec)
    for tenant in INSTALLATIONS:
        path = destination/'jobs'/tenant
        path.mkdir(parents=True)
        scope = {'release':manifests[target_name]['source_commit'],'bundle_sha256':digest,
            'policy_sha256':hashlib.sha256(canonical(read_json(destination/target_name/'policy.json'))).hexdigest(),
            'workload':f'cloud:{instance}:{tenant}','database':'jakh_staging_a'}
        plan = {'scope':scope,'before':inventories[tenant],'after':inventories['r46-reference'],
            'upgrade':sorted(name for name in inventories[tenant] if name.startswith('jakh_')),
            'expires':expires.isoformat()}
        signer = Ed25519PrivateKey.from_private_bytes(private[3])
        envelope = {'plan':plan,'signature':base64.b64encode(signer.sign(SIGNING_DOMAIN+canonical(plan))).decode()}
        UpgradePlan.verified(envelope,signer.public_key(),scope)
        write_json(path/'upgrade.json', envelope)
    here = Path(__file__).resolve().parent
    if target_name == 'r47':
        shutil.copyfile(here/'cloud_payroll_acceptance.py', destination/'payroll_acceptance.py')
    helper = destination/'jakh_eval'
    helper.mkdir()
    (helper/'__init__.py').write_text('"""Measured public rehearsal bootstrap."""\n')
    for name in ('attested_release.py','cloud_upgrade_workload.py','host_component_workload.py',
                 'host_key_wrap.py','host_proof.py','erp_vault.py','distribution.py'):
        shutil.copyfile(here/name, helper/name)
    shutil.copyfile(here/'cloud_upgrade_registry_job.py',destination/'registry_job.py')
    protection = (here/'requirements-prototype.lock.txt').read_text()
    # The pinned framework wheel requires a matching OpenSSL binding when the
    # protection layer upgrades cryptography. Keep pip's dependency check active.
    (destination/'protection-requirements.txt').write_text(
        protection.rstrip() + '\n' + REHEARSAL_PYOPENSSL + '\n')
    shutil.copyfile(native_requirements,destination/'native-requirements.txt')
    shutil.copyfile(product_requirements,destination/'product-requirements.txt')
    (destination/'launcher.py').write_text(
        'import json,sys\nsys.path.insert(0,"/opt/jakh-eval")\n'
        'from jakh_eval.cloud_upgrade_workload import main, Refused\n'
        'try:\n    main()\n'
        'except Exception as e:\n'
        '    print(json.dumps({"event":"protected_erp_upgrade_refused",'
        '"stage":e.stage if isinstance(e,Refused) else type(e).__name__}),flush=True)\n'
        '    raise SystemExit(1) from None\n')
    # Native code and packages come from pinned source releases. No decrypted
    # addon or raw key is copied into a Docker stage.
    dockerfile = f"""FROM {POSTGRES_IMAGE} AS pg
FROM {PYTHON_IMAGE} AS deps
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev libldap2-dev libsasl2-dev libssl-dev
COPY native-requirements.txt product-requirements.txt protection-requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/native-requirements.txt \\
 && pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /tmp/product-requirements.txt \\
 && pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /tmp/protection-requirements.txt
FROM {PYTHON_IMAGE}
RUN groupadd --gid 65532 jakh && useradd --uid 65532 --gid 65532 --home-dir /tmp --no-create-home jakh \\
 && apt-get update && apt-get install -y --no-install-recommends libpq5 libldap-2.5-0 libsasl2-2 libssl3 libmagic1 \\
 {"chromium chromium-sandbox fonts-noto-core fonts-noto-extra " if target_name == "r47" else ""}libicu72 libxml2 libxslt1.1 liblz4-1 libzstd1 zlib1g libreadline8 libkrb5-3 \\
 && rm -rf /var/lib/apt/lists/*
COPY --from=deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=pg /usr/lib/postgresql/16 /usr/lib/postgresql/16
COPY --from=pg /usr/share/postgresql /usr/share/postgresql
WORKDIR /opt/jakh-eval
COPY {base_name} {base_name}
COPY {target_name} {target_name}
COPY jobs jobs
COPY jakh_eval jakh_eval
COPY launcher.py registry_job.py wrapped-key.json spec.json {"payroll_acceptance.py" if target_name == "r47" else ""} ./
RUN chmod -R a+rX /opt/jakh-eval && python -m pip check
USER 65532:65532
RUN /usr/lib/postgresql/16/bin/initdb -D /tmp/jakh-build-pg-check -U quarterly \\
 --auth=trust --no-locale -E UTF8 --no-sync && rm -r /tmp/jakh-build-pg-check
""" + ''.join(f'LABEL {key}={json.dumps(value)}\n' for key, value in LABELS.items())
    (destination/'Dockerfile').write_text(dockerfile + 'ENTRYPOINT ' + json.dumps(ARGV) + '\n')
    names = (base_name,target_name,'payroll_acceptance.py','jobs','jakh_eval','launcher.py','registry_job.py','wrapped-key.json','spec.json',
             'Dockerfile','native-requirements.txt','product-requirements.txt','protection-requirements.txt')
    (destination/'.dockerignore').write_text('*\n' + ''.join(f'!{item}\n!{item}/**\n' for item in names))
    for path in destination.rglob('*'):
        if path.is_symlink() or (path.is_file() and any(key in path.read_bytes() for key in private)):
            raise ValueError('public_upgrade_context_leak_check_refused')
    return spec, manifests[target_name]
