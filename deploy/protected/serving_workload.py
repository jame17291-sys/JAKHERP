"""Measured, continuous ERP serving workload; no local-key or command fallback.

Durable business state lives in the selected external PostgreSQL database,
including native database-backed attachments. Container disk is disposable.
Only signed, instance-bound configuration and bounded maintenance orders are
accepted. This module is infrastructure, not a customer-distribution approval.
"""
import base64
from datetime import datetime, timezone
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import resource
import secrets
import signal
import subprocess
import sys
import time
import urllib.parse
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .attested_release import open_release_key
from .host_component_workload import Refused, TOKEN, read
from . import host_proof


DOMAIN = b'JAKH-SERVING-CONTROL-V1\x00'
ACTIONS = {'serve', 'verify', 'export_accounts', 'apply_accounts', 'upgrade'}
MAX_OBJECT = 8 * 1024 * 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()


def sealed(value, key, signer, scope, kind):
    """Author-side helper. Only its encrypted signed result may be uploaded."""
    nonce = os.urandom(12)
    head = {'schema': 1, 'scope': scope, 'kind': kind}
    head.update(nonce=base64.b64encode(nonce).decode(),
                ciphertext=base64.b64encode(AESGCM(key).encrypt(nonce, canonical(value),
                    DOMAIN + canonical(head))).decode())
    return dict(head, signature=base64.b64encode(signer.sign(DOMAIN + canonical(head))).decode())


def unseal(envelope, key, public, scope, kind):
    try:
        if (set(envelope) != {'schema', 'scope', 'kind', 'nonce', 'ciphertext', 'signature'}
                or envelope['schema'] != 1 or envelope['scope'] != scope or envelope['kind'] != kind):
            raise ValueError()
        head = {k: v for k, v in envelope.items() if k != 'signature'}
        public.verify(base64.b64decode(envelope['signature'], validate=True), DOMAIN + canonical(head))
        aad = {k: head[k] for k in ('schema', 'scope', 'kind')}
        raw = AESGCM(key).decrypt(base64.b64decode(head['nonce'], validate=True),
            base64.b64decode(head['ciphertext'], validate=True), DOMAIN + canonical(aad))
        return json.loads(raw)
    except Exception:
        raise Refused('serving_control_refused') from None


def open_result(envelope, key, scope):
    """Author-side result check. AEAD result objects are never control objects."""
    try:
        head = {k: envelope[k] for k in ('schema', 'scope', 'kind')}
        if head != {'schema': 1, 'scope': scope, 'kind': 'result'} or envelope['signature'] != '':
            raise ValueError()
        return json.loads(AESGCM(key).decrypt(base64.b64decode(envelope['nonce'], validate=True),
            base64.b64decode(envelope['ciphertext'], validate=True), DOMAIN + canonical(head)))
    except Exception:
        raise Refused('serving_result_refused') from None


class Storage:
    """Metadata OAuth is for customer storage only; never for code-key release."""
    def __init__(self, bucket, prefix):
        if (not re.fullmatch(r'[a-z0-9][a-z0-9.-]{2,61}[a-z0-9]', bucket)
                or not re.fullmatch(r'[a-z0-9-]{1,63}', prefix)):
            raise Refused('serving_storage_scope_refused')
        self.bucket, self.prefix = bucket, prefix

    def token(self):
        c = http.client.HTTPConnection('metadata.google.internal', timeout=10)
        try:
            c.request('GET', '/computeMetadata/v1/instance/service-accounts/default/token',
                      headers={'Metadata-Flavor': 'Google'})
            r = c.getresponse()
            if r.status != 200:
                raise Refused('serving_storage_identity_refused')
            token = json.loads(r.read(65537))['access_token']
            if not isinstance(token, str) or not re.fullmatch(r'[!-~]{1,16384}', token):
                raise Refused('serving_storage_identity_refused')
            return token
        finally:
            c.close()

    def object(self, name, value=None):
        if not re.fullmatch(r'[a-z0-9-]+\.json', name):
            raise Refused('serving_object_name_refused')
        obj = urllib.parse.quote(self.prefix + '/' + name, safe='')
        path = ('/storage/v1/b/' + self.bucket + '/o/' + obj + '?alt=media' if value is None else
                '/upload/storage/v1/b/' + self.bucket + '/o?uploadType=media&ifGenerationMatch=0&name=' + obj)
        c = http.client.HTTPSConnection('storage.googleapis.com', timeout=45)
        try:
            raw = canonical(value) if value is not None else None
            if raw is not None and len(raw) > MAX_OBJECT:
                raise Refused('serving_object_too_large')
            c.request('GET' if value is None else 'POST', path, body=raw,
                headers={'Authorization': 'Bearer ' + self.token(), 'Content-Type': 'application/json'})
            r = c.getresponse()
            body = r.read(MAX_OBJECT + 1)
            if r.status not in (200, 201) or len(body) > MAX_OBJECT:
                raise Refused('serving_storage_refused', r.status)
            return json.loads(body)
        finally:
            c.close()


def validate_order(order):
    try:
        if (set(order) != {'action', 'request_id', 'expires', 'payload'} or order['action'] not in ACTIONS
                or str(uuid.UUID(order['request_id'])) != order['request_id']
                or not isinstance(order['payload'], dict)
                or datetime.fromisoformat(order['expires'].replace('Z', '+00:00')) <= datetime.now(timezone.utc)):
            raise ValueError()
        required = {'state'} if order['action'] == 'apply_accounts' else {'job'} if order['action'] == 'upgrade' else set()
        if set(order['payload']) != required:
            raise ValueError()
        return order
    except Exception:
        raise Refused('serving_order_refused') from None


def private_file(root, name, raw):
    path = root / name
    with path.open('xb') as stream:
        path.chmod(0o600)
        stream.write(raw.encode())
    return path


def configure(root, candidate, values):
    required = {'database', 'db_host', 'db_port', 'db_user', 'db_password', 'db_ca',
                'tls_certificate', 'tls_private_key', 'hostname', 'public_port', 'module_versions', 'demo_reset_enabled'}
    if (set(values) != required or not re.fullmatch(r'[a-z][a-z0-9_]{1,62}', values['database'])
            or not re.fullmatch(r'[a-z][a-z0-9_]{1,62}', values['db_user'])
            or not re.fullmatch(r'[a-zA-Z0-9.-]{1,253}', values['db_host'])
            or not re.fullmatch(r'[a-zA-Z0-9.-]{1,253}', values['hostname'])
            or type(values['public_port']) is not int or values['public_port'] not in {443, 8443}
            or type(values['db_port']) is not int or not 1 <= values['db_port'] <= 65535
            or not re.fullmatch(r'[a-zA-Z0-9_-]{32,128}', values['db_password'])
            or type(values['demo_reset_enabled']) is not bool):
        raise Refused('serving_configuration_refused')
    root.mkdir(mode=0o700, exist_ok=False)
    ca = private_file(root, 'database-ca.pem', values['db_ca'])
    cert = private_file(root, 'server.pem', values['tls_certificate'])
    private = private_file(root, 'server-key.pem', values['tls_private_key'])
    os.environ['PGSSLROOTCERT'] = str(ca)
    # No key, password or user input goes into process arguments or logs.
    content = ('[options]\nadmin_passwd = ' + secrets.token_urlsafe(64) + '\n'
        'db_host = {db_host}\ndb_port = {db_port}\ndb_user = {db_user}\n'
        'db_password = {db_password}\ndb_name = {database}\ndb_system = {database}\ndbfilter = ^{database}$\n'
        'db_sslmode = verify-full\nlist_db = False\nproxy_mode = True\n'
        'http_interface = 127.0.0.1\nhttp_port = 8069\ngevent_port = 8072\n'
        'workers = 0\nhttp_enable = True\nmax_cron_threads = 1\nwithout_demo = all\n'
        'log_level = warn\ndata_dir = ' + str(root / 'data') + '\naddons_path = ' +
        ','.join(str(candidate / p) for p in ('runtime/jakh_erp/addons', 'addons')) + '\n').format(**values)
    config = private_file(root, 'erp.conf', content)
    nginx = '''pid ROOT/nginx.pid;
error_log stderr warn;
events { worker_connections 512; }
http {
 access_log off;
 server_tokens off;
 server_names_hash_bucket_size 512;
 client_body_temp_path ROOT/body;
 proxy_temp_path ROOT/proxy;
 fastcgi_temp_path ROOT/fastcgi;
 uwsgi_temp_path ROOT/uwsgi;
 scgi_temp_path ROOT/scgi;
 map $http_upgrade $connection_upgrade { default upgrade; '' close; }
 server {
  listen 8443 ssl;
  server_name HOST;
  ssl_certificate CERT;
  ssl_certificate_key KEY;
  ssl_protocols TLSv1.2 TLSv1.3;
  client_max_body_size 64m;
  proxy_read_timeout 300s;
  location / {
   proxy_set_header Host AUTHORITY;
   proxy_set_header X-Forwarded-Host AUTHORITY;
   proxy_set_header X-Forwarded-Proto https;
   proxy_set_header X-Forwarded-For $remote_addr;
   proxy_set_header Connection close;
   proxy_pass http://127.0.0.1:8069;
  }
  location /websocket {
   proxy_http_version 1.1;
   proxy_set_header Host AUTHORITY;
   proxy_set_header X-Forwarded-Host AUTHORITY;
   proxy_set_header X-Forwarded-Proto https;
   proxy_set_header X-Forwarded-For $remote_addr;
   proxy_set_header Upgrade $http_upgrade;
   proxy_set_header Connection $connection_upgrade;
   proxy_pass http://127.0.0.1:8072;
  }
 }
}
'''
    authority = values['hostname'] + (':' + str(values['public_port']) if values['public_port'] != 443 else '')
    for old, new in (('ROOT', str(root)), ('AUTHORITY', authority), ('HOST', values['hostname']),
                     ('CERT', str(cert)), ('KEY', str(private))):
        nginx = nginx.replace(old, new)
    nginx_path = private_file(root, 'nginx.conf', nginx)
    return config, nginx_path


def registry_state(values, order, guard, spec, manifest, digest, policy):
    from jakh_erp import api, SUPERUSER_ID
    from jakh_erp.orm.registry import Registry
    database = values['database']
    action = order['action']
    if action == 'upgrade':
        scope = {'release': manifest['source_commit'], 'bundle_sha256': digest,
                 'policy_sha256': hashlib.sha256(canonical(policy)).hexdigest(), 'database': database,
                 'workload': 'serving:' + spec['instance_name']}
        guard.run_signed_upgrade(order['payload']['job'], scope)
    with Registry(database).cursor() as cursor:
        env = api.Environment(cursor, SUPERUSER_ID, {})
        versions = {r.name: r.latest_version for r in env['ir.module.module'].search([('state', '=', 'installed')])}
        if (versions != values['module_versions']
                or env['ir.config_parameter'].sudo().get_str('ir_attachment.location') != 'db'
                or env['ir.attachment'].sudo().search_count([('store_fname', '!=', False)])):
            raise Refused('serving_durable_state_refused')
        from jakh_erp.addons.jakh_estimate.services.costing import calculate_estimate
        if not calculate_estimate.__code__.co_filename.startswith('<jakh-protected:'):
            raise Refused('serving_backend_guard_refused')
        result = {'installed_modules': len(versions), 'backend_guarded': True, 'database_attachments': True,
                  'release': manifest['source_commit']}
        if action in {'export_accounts', 'apply_accounts'}:
            if not values['demo_reset_enabled']:
                raise Refused('serving_customer_reset_refused')
            if action == 'export_accounts':
                result['state'] = env['jakh.demo.reset']._export_state()
            else:
                # This transaction and its request receipt commit together. A
                # reboot must not reapply an old signed account snapshot.
                cursor.execute('''CREATE TABLE IF NOT EXISTS jakh_runtime_workorders (
                    request_id uuid PRIMARY KEY, payload_sha256 varchar(64) NOT NULL,
                    result jsonb NOT NULL)''')
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', (479133001,))
                payload_sha = hashlib.sha256(canonical(order)).hexdigest()
                cursor.execute('SELECT payload_sha256,result FROM jakh_runtime_workorders WHERE request_id=%s',
                               (order['request_id'],))
                previous = cursor.fetchone()
                if previous:
                    if previous[0] != payload_sha:
                        raise Refused('serving_order_replay_refused')
                    result['applied'] = previous[1]
                else:
                    result['applied'] = env['jakh.demo.reset']._apply_state(order['payload']['state'])
                    if result['applied']['unmatched']:
                        raise Refused('serving_reset_account_merge_refused')
                    cursor.execute('INSERT INTO jakh_runtime_workorders VALUES (%s,%s,%s::jsonb)',
                        (order['request_id'], payload_sha, canonical(result['applied']).decode()))
                    cursor.commit()
        else:
            cursor.rollback()
        return result


def guarded_runtime(candidate, key, manifest, digest, policy):
    """Install the verified vault independently in each fresh interpreter."""
    sys.path.insert(0, str(candidate / 'runtime'))
    import jakh_runtime_protection as guard
    from jakh_runtime_protection import erp_vault
    public = Ed25519PublicKey.from_public_bytes((candidate / 'release-public-key.bin').read_bytes())
    encrypted = json.loads((candidate / 'erp.bundle.json').read_bytes())
    vault = erp_vault.unlock(encrypted, key, public, manifest, candidate / 'addons')
    sys.meta_path.insert(0, vault)
    guard.configure(policy, public, manifest['source_commit'], vault, bundle_sha256=digest)
    os.environ['JAKH_PROTECTED_REQUIRED'] = '1'
    return guard


# The only child bootstrap is static, measured infrastructure. The anonymous
# pipe exists solely between processes inside the same attested container.
# No unlock key enters disk, argv, environment, or the customer operations host.
WORKER_BOOT = """import os,sys,json,base64,resource
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
role=sys.argv[1]
if role not in ('http','evented'): raise SystemExit(1)
if role=='evented':
 import gevent.monkey
 gevent.monkey.patch_all()
with os.fdopen(int(sys.argv[2]),'rb') as stream:
 raw=stream.read(1048577)
if len(raw)>1048576: raise SystemExit(1)
value=json.loads(raw)
del raw
sys.path.insert(0,'/opt/jakh-serving')
from pathlib import Path
from jakh_eval.serving_workload import guarded_runtime
candidate=Path('/opt/jakh-serving/release')
key=base64.b64decode(value.pop('key'),validate=True)
guarded_runtime(candidate,key,value['manifest'],value['digest'],value['policy'])
del key,value
sys.argv=['jakh-erp']+(['gevent'] if role=='evented' else [])+['-c','/tmp/jakh-serving/erp.conf']
import jakh_erp.cli
jakh_erp.cli.main()
"""


def supervise(config, nginx, key, manifest, digest, policy):
    """Fresh interpreters initialize gevent before SSL or framework imports.

    A child exit ends the entire workload; reboot requires fresh STS/KMS.
    """
    children = []
    stopping = False
    def stop(*_):
        nonlocal stopping
        stopping = True
        for child in children:
            if child.poll() is None:
                child.terminate()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        for role in ('http', 'evented'):
            reader, writer = os.pipe()
            try:
                child = subprocess.Popen([sys.executable, '-I', '-B', '-c', WORKER_BOOT, role, str(reader)],
                    pass_fds=(reader,), close_fds=True)
                children.append(child)
                os.close(reader)
                reader = None
                with os.fdopen(writer, 'wb') as stream:
                    writer = None
                    stream.write(canonical({'key': base64.b64encode(key).decode(),
                        'manifest': manifest, 'digest': digest, 'policy': policy}))
            finally:
                for fd in (reader, writer):
                    if fd is not None:
                        os.close(fd)
        children.append(subprocess.Popen(['/usr/sbin/nginx', '-c', str(nginx), '-g', 'daemon off;'], close_fds=True))
        del key
        while not stopping:
            if any(child.poll() is not None for child in children):
                raise Refused('serving_child_failed')
            time.sleep(.2)
    finally:
        stop()
        for child in children:
            try:
                child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def main(directory='/opt/jakh-serving'):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    root = Path(directory)
    spec = json.loads((root / 'spec.json').read_bytes())
    candidate = root / 'release'
    manifest = json.loads((candidate / 'expected-manifest.json').read_bytes())
    encrypted = (candidate / 'erp.bundle.json').read_bytes()
    digest = hashlib.sha256(encrypted).hexdigest()
    if digest != spec['bundle_sha256']:
        raise Refused('serving_bundle_digest_refused')
    # The unsigned hint selects only among names already pinned in this image.
    # It grants nothing: STS/KMS subsequently verify identity and independent
    # author policy, and open_release_key checks the same name and project.
    # New author IAM enrollments can take several minutes to propagate.
    # Retry the same strict attestation checks; never fall back to a local key.
    deadline = time.monotonic() + 900
    while True:
        try:
            hint = read(TOKEN, 32768).decode().strip().split('.')[1]
            name = json.loads(base64.urlsafe_b64decode(hint + '=' * (-len(hint) % 4)))['submods']['gce']['instance_name']
            if name not in spec['instance_names']:
                raise Refused('serving_instance_not_selected')
            key, instance_id = open_release_key(encrypted, json.loads((root / 'wrapped-key.json').read_bytes()),
                spec['authority_ring'], instance_name=name)
            spec = dict(spec, instance_name=name)
            break
        except (OSError, ValueError, KeyError, IndexError):
            if time.monotonic() >= deadline:
                raise Refused('launcher_token_unavailable') from None
            time.sleep(5)
        except Refused as error:
            if (error.stage not in {'federation_refused', 'key_decryption_refused', 'launcher_token_unavailable'}
                    or time.monotonic() >= deadline):
                raise
            time.sleep(5)
    public = Ed25519PublicKey.from_public_bytes((candidate / 'release-public-key.bin').read_bytes())
    scope = {'instance_id': instance_id, 'bundle_sha256': digest, 'release': manifest['source_commit']}
    storage = Storage(spec['bucket'], spec['instance_name'])
    values = unseal(storage.object('runtime.json'), key, public, scope, 'runtime')
    # Customer operations has separate, narrowly scoped data/control keys. It
    # never receives the release key or JAKH's release-signing private key.
    try:
        ops_key = base64.b64decode(values.pop('operations_data_key'), validate=True)
        ops_public = Ed25519PublicKey.from_public_bytes(base64.b64decode(values.pop('operations_public_key'), validate=True))
        if len(ops_key) != 32:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise Refused('serving_operations_identity_refused') from None
    order = validate_order(unseal(storage.object('order.json'), ops_key, ops_public, scope, 'order'))
    config, nginx = configure(Path('/tmp/jakh-serving'), candidate, values)
    policy = json.loads((candidate / 'policy.json').read_bytes())
    guard = guarded_runtime(candidate, key, manifest, digest, policy)
    from jakh_erp.tools import config as native_config
    native_config.parse_config(['-c', str(config), '--no-http', '--max-cron-threads=0'], setup_logging=True)
    result = registry_state(values, order, guard, spec, manifest, digest, policy)
    # Never fork inherited PostgreSQL sockets or a preflight-only registry.
    from jakh_erp import sql_db
    from jakh_erp.orm.registry import Registry
    Registry.delete_all()
    sql_db.close_all()
    result.update(request_id=order['request_id'], action=order['action'], instance_id=instance_id)
    proof_scope = host_proof.fields(instance_id=instance_id,
        run_nonce=hashlib.sha256(canonical(order)).hexdigest(), bundle_sha256=digest,
        source_commit=manifest['source_commit'], result_sha256=hashlib.sha256(canonical(result)).hexdigest(),
        encrypted_python_files=manifest['module_count'])
    result['author_proof'] = {'fields': proof_scope, 'hmac_sha256': host_proof.make(key, proof_scope)}
    result_name = 'result-' + order['request_id'] + '.json'
    try:
        storage.object(result_name, sealed(result, ops_key, _NoSigner(), scope, 'result'))
    except Refused as error:
        if error.stage != 'serving_storage_refused' or error.status != 412:
            raise
        previous = open_result(storage.object(result_name), ops_key, scope)
        if previous != result:
            raise Refused('serving_result_collision_refused') from None
    del ops_key
    # Bounded maintenance returns to serving too. Exporting reset accounts must
    # not leave an apparently running VM without its ERP service.
    # CLI reparses the fixed configuration in each child, re-enabling HTTP and
    # the configured scheduler. No --no-http flags leak from preflight.
    supervise(config, nginx, key, manifest, digest, policy)


class _NoSigner:
    """Result authenticity uses AEAD; only the authorized author can decrypt it.

    Control objects always require Ed25519 signatures; results are never fed
    back into the workload as a configuration or command.
    """
    def sign(self, _):
        return b''
