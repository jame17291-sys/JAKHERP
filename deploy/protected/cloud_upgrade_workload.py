"""Two synthetic installations in a hardware-attested internal rehearsal."""
import base64
import configparser
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import quote

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .attested_release import open_release_key
from .host_component_workload import Refused, read
from .host_key_wrap import canonical
from . import host_proof


DB = 'jakh_staging_a'
PG = Path('/usr/lib/postgresql/16/bin')
INSTALLATIONS = ('pilot', 'second')
RESULT = {'installations_upgraded': 2, 'signed_registry_verified': True,
          'matched_databases_and_attachments_persisted': True}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def json_file(path, maximum=262144):
    return json.loads(read(path, maximum))


class RehearsalStorage:
    """The VM account accesses only synthetic data. KMS uses separate attestation."""

    def __init__(self, bucket):
        if not re.fullmatch(r'jakh-quarterly-sim-[a-z0-9-]{5,35}', bucket):
            raise Refused('test_storage_bucket_refused')
        self.bucket = bucket

    def access(self):
        connection = http.client.HTTPConnection('metadata.google.internal', timeout=10)
        try:
            connection.request('GET', '/computeMetadata/v1/instance/service-accounts/default/token',
                               headers={'Metadata-Flavor': 'Google'})
            response = connection.getresponse()
            if response.status != 200 or response.getheader('Metadata-Flavor') != 'Google':
                raise Refused('synthetic_storage_identity_refused')
            payload = json.loads(response.read(16384))
        finally:
            connection.close()
        value = payload.get('access_token')
        if not isinstance(value, str) or not re.fullmatch(r'[!-~]{1,16384}', value):
            raise Refused('synthetic_storage_identity_refused')
        return {'Authorization': 'Bearer ' + value}

    def download(self, object_name, target, expected):
        connection = http.client.HTTPSConnection('storage.googleapis.com', timeout=60)
        try:
            location = '/storage/v1/b/' + self.bucket + '/o/' + quote(object_name, safe='') + '?alt=media'
            connection.request('GET', location, headers=self.access())
            response = connection.getresponse()
            if response.status != 200:
                raise Refused('synthetic_fixture_download_refused')
            remaining = 512 * 1024 * 1024
            with target.open('xb') as output:
                while chunk := response.read(1024 * 1024):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise Refused('synthetic_fixture_size_refused')
                    output.write(chunk)
            if sha(target) != expected:
                raise Refused('synthetic_fixture_hash_refused')
        finally:
            connection.close()

    def upload(self, object_name, path):
        connection = http.client.HTTPSConnection('storage.googleapis.com', timeout=60)
        try:
            location = ('/upload/storage/v1/b/' + self.bucket + '/o?uploadType=media'
                        '&ifGenerationMatch=0&name=' + quote(object_name, safe=''))
            headers = {**self.access(), 'Content-Length': str(path.stat().st_size),
                       'Content-Type': 'application/octet-stream'}
            with path.open('rb') as content:
                connection.request('POST', location, body=content, headers=headers)
            response = connection.getresponse()
            if response.status != 200:
                raise Refused('synthetic_output_upload_refused')
            result = json.loads(response.read(16384))
            if (result.get('bucket') != self.bucket or result.get('name') != object_name
                    or int(result.get('size', 0)) != path.stat().st_size or not result.get('generation')):
                raise Refused('synthetic_output_readback_refused')
        finally:
            connection.close()


def checked(arguments, label, *, stdin=None, timeout=240):
    result = subprocess.run([str(arg) for arg in arguments], input=stdin, timeout=timeout,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode or (label in {'baseline', 'upgrade', 'restart'}
                             and re.search(rb'\s(?:ERROR|CRITICAL)\s', result.stderr)):
        raise Refused(label + '_failed')
    return result.stdout


def safely_extract(source, files):
    with tarfile.open(source, 'r:gz') as archive:
        for entry in archive:
            relative = Path(entry.name)
            if (relative.is_absolute() or '..' in relative.parts or not relative.parts
                    or relative.parts[0] != DB or not (entry.isfile() or entry.isdir())):
                raise Refused('synthetic_attachment_archive_refused')
        archive.extractall(files, filter='data')


def rehearse(root, bundle_root, spec, tenant, base_key, target_key, storage):
    files, sock, data = (root / part for part in ('files', 'socket', 'pgdata'))
    root.mkdir()
    sock.mkdir()
    files.mkdir()
    original, attachments = (root / name for name in ('initial.dump', 'initial.tar.gz'))
    for kind, file in (('db.dump', original), ('filestore.tar.gz', attachments)):
        storage.download('before/' + tenant + '/' + kind, file, spec['fixtures'][tenant][kind])
    safely_extract(attachments, files)
    checked([PG/'initdb', '-D', data, '-U', 'quarterly', '--auth=trust', '--no-locale', '-E', 'UTF8'], 'database_init')
    checked([PG/'pg_ctl', '-D', data, '-l', root/'postgres.log', '-o', f"-k {sock} -c listen_addresses=''",
             '-w', 'start'], 'database_start')
    try:
        conn = ['-h', sock, '-U', 'quarterly']
        checked([PG/'createdb', *conn, DB], 'database_create')
        checked([PG/'pg_restore', *conn, '-d', DB, '--no-owner', '--no-privileges', '--exit-on-error', original],
                'database_restore')
        config = configparser.ConfigParser(interpolation=None)
        config['options'] = {
            'db_host': str(sock), 'db_user': 'quarterly', 'db_name': DB,
            'data_dir': str(root), 'list_db': 'False', 'workers': '0', 'max_cron_threads': '0',
        }
        settings = root/'erp.conf'
        with settings.open('x') as stream:
            config.write(stream)
        # The protected ERP searches the standard filestore under data_dir.
        files.rename(root/'filestore')
        for stage, release, key in (('baseline',spec.get('base_release','r45'),base_key),
                                    ('upgrade',spec.get('target_release','r46'),target_key),
                                    ('restart',spec.get('target_release','r46'),target_key)):
            result = checked([sys.executable, '-I', '-B', bundle_root/'registry_job.py',
                              bundle_root/release, settings, bundle_root/'jobs'/tenant, stage],
                             stage, stdin=key)
            if b'JAKH_REGISTRY_VERIFIED' not in result:
                raise Refused(stage + '_verification_missing')
        if spec.get('target_release') == 'r47':
            result = checked([sys.executable, '-I', '-B', bundle_root/'registry_job.py',
                bundle_root/'r47', settings, bundle_root/'jobs'/tenant, 'payroll'],
                'payroll', stdin=target_key, timeout=300)
            if b'R47_WORKFLOW_PASSED' not in result:
                raise Refused('payroll_acceptance_missing')
        final_db, final_files = root/'r46.dump', root/'r46.tar.gz'
        checked([PG/'pg_dump', *conn, '--no-acl', '--no-owner', '-Fc', '-f', final_db, DB], 'database_export')
        with tarfile.open(final_files, 'w:gz') as archive:
            archive.add(root/'filestore'/DB, arcname=DB)
        for kind, path in (('db.dump', final_db), ('filestore.tar.gz', final_files)):
            storage.upload('after/' + tenant + '/' + kind, path)
            retrieved = root / ('readback-' + path.name)
            storage.download('after/' + tenant + '/' + kind, retrieved, sha(path))
    finally:
        checked([PG/'pg_ctl', '-D', data, '-w', '-m', 'fast', 'stop'], 'database_stop')


def main(directory='/opt/jakh-eval'):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    root = Path(directory)
    spec = json_file(root/'spec.json', 8192)
    r46 = read(root/spec.get('target_release','r46')/'erp.bundle.json', 64 * 1024 * 1024)
    r45 = read(root/spec.get('base_release','r45')/'erp.bundle.json', 64 * 1024 * 1024)
    if hashlib.sha256(r46).hexdigest() != spec['bundle_sha256']:
        raise Refused('r46_bundle_digest_mismatch')
    envelope = json_file(root/'wrapped-key.json', 8192)
    deadline = time.monotonic() + 180
    while True:
        try:
            target_key, instance_id = open_release_key(r46, envelope, spec['authority_ring'],
                                                       instance_name=spec['instance_name'])
            break
        except Refused as error:
            if error.stage not in {'federation_refused','key_decryption_refused','launcher_token_unavailable'} or (
                    time.monotonic() >= deadline):
                raise
            time.sleep(5)
    wrapped_base = base64.b64decode(spec['wrapped_r45'], validate=True)
    base_key = AESGCM(target_key).decrypt(wrapped_base[:12], wrapped_base[12:], hashlib.sha256(r45).digest())
    if len(base_key) != 32:
        raise Refused('r45_key_refused')
    storage = RehearsalStorage(spec['bucket'])
    with tempfile.TemporaryDirectory(prefix='jakh-erp-upgrade-') as directory:
        for tenant in INSTALLATIONS:
            rehearse(Path(directory)/tenant, root, spec, tenant, base_key, target_key, storage)
    result = dict(RESULT)
    if spec.get('target_release') == 'r47':
        result.update(payroll_workflows_verified=2, payslip_pdfs_verified=2, wps_agent_pending=True)
    digest = hashlib.sha256(canonical(result)).hexdigest()
    manifest = json_file(root/spec.get('target_release','r46')/'expected-manifest.json', 8192)
    scope = host_proof.fields(instance_id=instance_id,run_nonce=spec['run_nonce'],bundle_sha256=spec['bundle_sha256'],
        source_commit=manifest['source_commit'],result_sha256=digest,encrypted_python_files=manifest['module_count'])
    proof = {key: scope[key] for key in ('instance_id', 'run_nonce', 'bundle_sha256')}
    proof['hmac_sha256'] = host_proof.make(target_key, scope)
    print(json.dumps({'event':'protected_erp_upgrade_verified','source_commit':scope['source_commit'],
        'encrypted_python_files':scope['encrypted_python_files'],'result_sha256':digest,'result_proof':proof,
        'full_erp_runtime_tested':False,'customer_erp_accepted':False},sort_keys=True),flush=True)
