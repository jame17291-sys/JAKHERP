"""Public-only Docker context for the actual-code internal component test."""
import hashlib
import importlib.util
import json
from pathlib import Path
import secrets
import shutil

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from . import erp_vault,host_component_workload as workload,host_key_wrap as wrap
from .prepare_cloud_image import BASE
from .host_image_settings import ARGV, LABELS


def prepare(evaluation,*,ring):
    evaluation=Path(evaluation)
    package=evaluation/'operator-package'
    if not (package/'wrapped-key.json').is_file():raise ValueError('author_public_key_wrapping_required')
    version,provider=wrap.authority_for(ring)
    envelope=json.loads((package/'wrapped-key.json').read_text())
    if envelope.get('key_version')!=version or envelope.get('provider')!=provider:
        raise ValueError('wrapping_authority_does_not_match_image')
    bundle_raw=(package/'erp.bundle.json').read_bytes()
    manifest=json.loads((package/'expected-manifest.json').read_text())
    signer=Ed25519PublicKey.from_public_bytes((package/'release-public-key.bin').read_bytes())
    vault=erp_vault.unlock(json.loads(bundle_raw),(evaluation/'author-private/bundle-key.bin').read_bytes(),
                           signer,manifest,package/'public-addons')
    module=importlib.util.module_from_spec(vault.find_spec('jakh_estimate.services.costing'))
    vault.exec_module(module)
    expected=module.json_value(module.calculate_estimate(workload.INPUT))
    spec={'bundle_sha256':hashlib.sha256(bundle_raw).hexdigest(),
          'expected_result_sha256':hashlib.sha256(wrap.canonical(expected)).hexdigest(),
          'run_nonce':secrets.token_hex(32),'authority_ring':ring}
    here=Path(__file__).parent
    public=package/'jakh_eval';public.mkdir()
    (public/'__init__.py').write_text('"""Public internal evaluation bootstrap only."""\n')
    for name in ('erp_vault.py','distribution.py','host_key_wrap.py','host_component_workload.py','host_proof.py'):
        shutil.copyfile(here/name,public/name)
    shutil.copyfile(here/'requirements-prototype.lock.txt',package/'requirements.txt')
    (package/'spec.json').write_bytes(wrap.canonical(spec)+b'\n')
    (package/'launcher.py').write_text('import sys\nsys.path.insert(0,"/opt/jakh-eval")\n'
        'from jakh_eval.host_component_workload import main\nraise SystemExit(main())\n')
    docker=f'FROM {BASE}\nCOPY requirements.txt /tmp/requirements.txt\n'
    docker+='RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.txt\n'
    docker+='WORKDIR /opt/jakh-eval\nCOPY --chmod=0444 erp.bundle.json expected-manifest.json release-public-key.bin wrapped-key.json spec.json launcher.py /opt/jakh-eval/\n'
    docker+='COPY --chmod=0555 jakh_eval /opt/jakh-eval/jakh_eval\nUSER 65532:65532\n'
    docker+='ENTRYPOINT '+json.dumps(ARGV)+'\nCMD []\n'
    docker+=''.join('LABEL '+name+'='+json.dumps(value)+'\n' for name,value in LABELS.items())
    (package/'Dockerfile').write_text(docker)
    (package/'.dockerignore').write_text('*\n!Dockerfile\n!.dockerignore\n!requirements.txt\n'
        '!erp.bundle.json\n!expected-manifest.json\n!release-public-key.bin\n!wrapped-key.json\n!spec.json\n!launcher.py\n!jakh_eval/\n!jakh_eval/**\n')
    secret_files=list((evaluation/'author-private').iterdir())
    for path in package.rglob('*'):
        if path.is_symlink():raise ValueError('operator_context_symlink_refused')
        if path.is_file() and any(p.read_bytes() in path.read_bytes() for p in secret_files):
            raise ValueError('private_key_in_operator_context')
    return {'source_commit':manifest['source_commit'],'encrypted_python_files':manifest['module_count'],
        'public_only_context_prepared':True,'raw_author_keys_in_context':False,
        'container_built':False,'hardware_tested':False,'customer_erp_accepted':False,
        'expected_result_sha256':spec['expected_result_sha256']}
