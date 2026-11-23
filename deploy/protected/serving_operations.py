"""Customer-side operations adapter for the protected serving rehearsal.

This process has customer data/control credentials, NEVER JAKH code keys or a
release-signing private key. All image choices and instance IDs are pinned in
its private enrollment. Serving independently verifies every order and signed
upgrade. This adapter operates only in the explicitly authorized test project.
"""
import ast
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import tarfile
import time
import types
import urllib.parse
import urllib.request
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .serving_workload import Storage, canonical, open_result, sealed

PROJECT = 'jakh-protection-test-261119'
ZONE = 'us-central1-c'


class Stop(RuntimeError):
    pass


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


class Operations:
    def __init__(self, enrollment, tenant):
        os.umask(0o077)
        self.enrollment = Path(enrollment)
        if self.enrollment.is_symlink() or self.enrollment.stat().st_mode & 0o077:
            raise Stop('private_serving_operations_enrollment_required')
        config = json.loads(self.enrollment.read_bytes())
        if (config['project'] != PROJECT or config['zone'] != ZONE or tenant not in {'pilot', 'second'}
                or datetime.now(timezone.utc) >= datetime.fromisoformat(config['expires'].replace('Z', '+00:00'))):
            raise Stop('serving_operations_scope_refused')
        self.config, self.tenant = config, tenant
        self.record = config['installations'][tenant]
        self.name, self.instance_id = self.record['name'], self.record['id']
        if (not re.fullmatch(r'jakh-erp-eval-[a-z0-9-]{1,35}', self.name)
                or not re.fullmatch(r'[1-9][0-9]{0,24}', self.instance_id)):
            raise Stop('serving_operations_identity_refused')
        self.storage = Storage(config['bucket'], self.name)
        self.ops_key = base64.b64decode(self.record['operations_data_key'], validate=True)
        self.ops_signer = Ed25519PrivateKey.from_private_bytes(base64.b64decode(self.record['operations_signer'], validate=True))
        self.root = self.enrollment.parent / tenant
        self.root.mkdir(mode=0o700, exist_ok=True)
        self.last_result = None
        self.selected = None

    def cloud(self, method, path, value=None):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *_):
                raise Stop('serving_cloud_redirect_refused')
        request = urllib.request.Request('https://compute.googleapis.com/compute/v1/projects/' + PROJECT + path,
            data=canonical(value) if value is not None else None, method=method,
            headers={'Authorization': 'Bearer ' + self.storage.token(), 'Content-Type': 'application/json'})
        try:
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
                raw = response.read(8 * 1024 * 1024)
                return json.loads(raw) if raw else None
        except Exception as error:
            if isinstance(error, Stop):
                raise
            raise Stop('serving_compute_operation_failed') from None

    @property
    def instance_path(self):
        return '/zones/' + ZONE + '/instances/' + self.name

    def vm(self):
        value = self.cloud('GET', self.instance_path)
        if str(value.get('id')) != self.instance_id or value.get('labels', {}).get('jakh-serving') != self.config['suffix']:
            raise Stop('serving_vm_identity_changed')
        return value

    def wait_status(self, expected):
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            value = self.vm()
            if value.get('status') == expected:
                return value
            time.sleep(3)
        raise Stop('serving_vm_status_timeout')

    def stop(self):
        value = self.vm()
        if value['status'] != 'TERMINATED':
            self.cloud('POST', self.instance_path + '/stop', {})
            self.wait_status('TERMINATED')

    def storage_write(self, name, raw):
        # Only the two control objects may be replaced. Results stay immutable.
        if name not in {'runtime.json', 'order.json'}:
            raise Stop('serving_control_object_refused')
        obj = urllib.parse.quote(self.name + '/' + name, safe='')
        token = self.storage.token()
        headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
        url = 'https://storage.googleapis.com/storage/v1/b/' + self.config['bucket'] + '/o/' + obj
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
                generation = json.load(response)['generation']
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise Stop('serving_object_generation_failed') from None
            generation = '0'
        upload = 'https://storage.googleapis.com/upload/storage/v1/b/' + self.config['bucket'] + '/o?uploadType=media&name=' + obj + '&ifGenerationMatch=' + generation
        with urllib.request.urlopen(urllib.request.Request(upload, data=raw, headers=headers, method='POST'), timeout=45) as response:
            if response.status not in (200, 201):
                raise Stop('serving_control_upload_failed')

    def scope(self, release):
        selected = self.config['releases'][release]
        return {'instance_id': self.instance_id, 'bundle_sha256': selected['bundle_sha256'],
                'release': selected['source_commit']}

    def current_release(self):
        vm = self.vm()
        metadata = {row['key']: row.get('value', '') for row in vm.get('metadata', {}).get('items', [])}
        matches = [name for name, row in self.config['releases'].items()
                   if row['image'] == metadata.get('tee-image-reference')]
        if len(matches) != 1:
            raise Stop('unselected_serving_image')
        return matches[0]

    def run_order(self, release, action='serve', payload=None):
        if release not in self.config['releases']:
            raise Stop('unselected_serving_release')
        self.stop()
        selected = self.config['releases'][release]
        vm = self.vm()
        metadata = vm['metadata']
        items = {row['key']: row.get('value', '') for row in metadata.get('items', [])}
        items.update({'tee-image-reference': selected['image'], 'tee-restart-policy': 'Never',
                      'tee-container-log-redirect': 'true'})
        self.cloud('POST', self.instance_path + '/setMetadata',
            {'fingerprint': metadata['fingerprint'], 'items': [{'key': k, 'value': v} for k, v in sorted(items.items())]})
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            observed = {r['key']: r.get('value', '') for r in self.vm().get('metadata', {}).get('items', [])}
            if all(observed.get(k) == v for k, v in items.items()):
                break
            time.sleep(2)
        else:
            raise Stop('serving_metadata_readback_failed')
        # Configuration is presealed by JAKH for this instance and release.
        # Customer operations may select it, but cannot change its DB or TLS key.
        runtime = canonical(self.storage.object('runtime-' + release + '.json'))
        self.storage_write('runtime.json', runtime)
        order = {'request_id': str(uuid.uuid4()), 'action': action, 'payload': payload or {},
                 'expires': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}
        self.storage_write('order.json', canonical(sealed(order, self.ops_key, self.ops_signer, self.scope(release), 'order')))
        (self.root / ('order-' + order['request_id'] + '.private.json')).write_bytes(canonical(order))
        self.cloud('POST', self.instance_path + '/start', {})
        self.wait_status('RUNNING')
        deadline = time.monotonic() + 1200
        result = None
        while time.monotonic() < deadline:
            try:
                encrypted = self.storage.object('result-' + order['request_id'] + '.json')
                result = open_result(encrypted, self.ops_key, self.scope(release))
                break
            except Exception:
                time.sleep(4)
        if result is None or result.get('request_id') != order['request_id'] or result.get('action') != action:
            raise Stop('serving_order_result_missing')
        (self.root / ('result-' + order['request_id'] + '.private.json')).write_text(json.dumps(result))
        self.selected, self.last_result = release, result
        self.health()
        # A successful maintenance request must never be replayed at reboot.
        # Replace it with a separately signed bounded serving request.
        if action != 'serve':
            next_order = {'request_id': str(uuid.uuid4()), 'action': 'serve', 'payload': {},
                          'expires': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}
            self.storage_write('order.json', canonical(sealed(next_order, self.ops_key, self.ops_signer,
                                                             self.scope(release), 'order')))
        return result

    def get(self, path, *, timeout=30):
        if not path.startswith('/') or path.startswith('//'):
            raise Stop('serving_http_path_refused')
        # Trust only the JAKH-provisioned staging CA; never verify=False.
        context = ssl.create_default_context(cafile=str(self.enrollment.parent / 'serving-ca.pem'))
        url = 'https://' + self.record['hostname'] + ':8443' + path
        class SameHost(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                if not newurl.startswith('https://' + self_host + ':8443/'):
                    raise Stop('serving_http_redirect_refused')
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        self_host = self.record['hostname']
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context), SameHost())
        with opener.open(url, timeout=timeout) as response:
            return response.status, response.read()

    def health(self):
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            try:
                status, body = self.get('/web/login')
                if status == 200 and b'jakh-login-shell' in body:
                    return
            except Exception:
                pass
            time.sleep(3)
        raise Stop('serving_https_login_not_ready')

    def database_command(self, *args, input=None):
        name = self.record['database_container']
        if not re.fullmatch(r'jakh-serving-[a-z0-9-]+-(pilot|second)-db', name):
            raise Stop('serving_database_container_refused')
        inspect = subprocess.run(['docker', 'inspect', name], capture_output=True, check=True)
        value = json.loads(inspect.stdout)[0]
        if value.get('Config', {}).get('Labels', {}).get('jakh-serving') != self.config['suffix']:
            raise Stop('serving_database_scope_changed')
        result = subprocess.run(['docker', 'exec', '-i', '-u', 'postgres', name, *args],
                                input=input, capture_output=True, timeout=240)
        if result.returncode:
            raise Stop('serving_database_operation_failed')
        return result.stdout

    def take_copy(self, cfg, folder):
        folder = Path(folder)
        if self.vm()['status'] != 'TERMINATED':
            raise Stop('stop_serving_before_matched_snapshot')
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        dump = self.database_command('pg_dump', '-U', 'postgres', '-Fc', '-Z0', '--no-owner', '--no-acl', cfg['database'])
        if len(dump) < 100000:
            raise Stop('serving_database_dump_incomplete')
        (folder / 'database.dump').write_bytes(dump)
        # Native db_datas attachments live in this very DB snapshot, not in a
        # pretend external filestore. Preserve this explicit backend descriptor.
        marker = canonical({'storage': 'native-postgresql-db_datas', 'database': cfg['database'],
                            'database_sha256': sha(folder / 'database.dump')})
        with tarfile.open(folder / 'filestore.tar', 'w') as archive:
            info = tarfile.TarInfo('storage.json')
            info.size = len(marker)
            archive.addfile(info, io.BytesIO(marker))
        manifest = {'database': cfg['database'], 'owner': self.record['database_role'],
                    'attachment_backend': 'native-postgresql-db_datas',
                    'files': {name: {'sha256': sha(folder / name), 'bytes': (folder / name).stat().st_size}
                              for name in ('database.dump', 'filestore.tar')}}
        (folder / 'manifest.json').write_text(json.dumps(manifest))
        return manifest

    def put_back(self, cfg, folder, manifest):
        if (self.vm()['status'] != 'TERMINATED' or manifest.get('database') != cfg['database']
                or manifest.get('owner') != self.record['database_role']
                or manifest.get('attachment_backend') != 'native-postgresql-db_datas'
                or set(manifest.get('files', {})) != {'database.dump', 'filestore.tar'}
                or any(sha(Path(folder) / n) != v['sha256'] for n, v in manifest['files'].items())):
            raise Stop('serving_restore_scope_or_snapshot_refused')
        with tarfile.open(Path(folder) / 'filestore.tar') as archive:
            if archive.getnames() != ['storage.json']:
                raise Stop('serving_storage_descriptor_refused')
            marker = json.load(archive.extractfile('storage.json'))
            if marker != {'storage': 'native-postgresql-db_datas', 'database': cfg['database'],
                          'database_sha256': sha(Path(folder) / 'database.dump')}:
                raise Stop('serving_storage_descriptor_mismatch')
        self.database_command('dropdb', '-U', 'postgres', '--force', cfg['database'])
        self.database_command('createdb', '-U', 'postgres', '-O', manifest['owner'], cfg['database'])
        self.database_command('pg_restore', '-U', 'postgres', '--no-owner', '--no-acl', '--role=' + manifest['owner'],
                              '--exit-on-error', '-d', cfg['database'], input=(Path(folder) / 'database.dump').read_bytes())

    def reset_controller(self, script):
        """Use the existing reset state machine; replace only its host adapter."""
        spec = importlib.util.spec_from_file_location('jakh_attested_demo_reset', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.STATE = self.root / 'reset'
        module.STATE.mkdir(mode=0o700, exist_ok=True)
        cfg = {'database': 'jakh_staging_a', 'hostname': self.record['hostname'] + ':8443'}
        module.demo_app = lambda _: self.name
        def identity(app):
            if app != self.name:
                raise Stop('serving_reset_app_scope_refused')
            release = self.current_release()
            return {'app': app, 'image': self.config['releases'][release]['image'].split('@', 1)[1], 'release': release}
        module.erp_identity = identity
        module.stop_app = lambda app: self.stop() if app == self.name else (_ for _ in ()).throw(Stop('Wrong app'))
        def start_app(_, app, release):
            if app != self.name:
                raise Stop('Wrong app')
            self.run_order(self.selected or self.current_release())
        module.start_app = start_app
        module.inspect = lambda app: {'State': {'Running': self.vm()['status'] == 'RUNNING'}} if app == self.name else None
        module.take_copy = self.take_copy
        module.put_back = self.put_back
        module.local_get = lambda _cfg, _release, path, timeout=60: self.get(path, timeout=timeout)
        def erp_shell(_cfg, app, code, marker):
            if app != self.name:
                raise Stop('Wrong app')
            selected = self.selected or self.current_release()
            if marker == 'JAKH_RESET_EXPORT' and code == module.EXPORT_SCRIPT:
                return self.run_order(selected, 'export_accounts')['state']
            # The reset controller supplies a literal serialized JSON state.
            # No caller's Python expression/script is ever executed here.
            tree = ast.parse(code)
            if marker != 'JAKH_RESET_APPLY':
                raise Stop('arbitrary_reset_shell_refused')
            assignments = [n for n in tree.body if isinstance(n, ast.Assign) and
                           len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'state']
            if len(assignments) != 1 or not isinstance(assignments[0].value, ast.Call):
                raise Stop('arbitrary_reset_state_refused')
            call = assignments[0].value
            if (not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name)
                    or call.func.value.id != 'json' or call.func.attr != 'loads' or len(call.args) != 1
                    or not isinstance(call.args[0], ast.Constant) or not isinstance(call.args[0].value, str)):
                raise Stop('arbitrary_reset_state_refused')
            state = json.loads(call.args[0].value)
            if code != module.APPLY_SCRIPT % (json.dumps(state),):
                raise Stop('modified_reset_program_refused')
            return self.run_order(selected, 'apply_accounts', {'state': state})['applied']
        module.erp_shell = erp_shell
        def restart_check(app):
            if app != self.name:
                return False, 'Wrong app'
            self.health()
            return (self.last_result is not None and self.last_result.get('backend_guarded') is True
                    and self.last_result.get('release') == self.config['releases'][self.current_release()]['source_commit']), 'exact attested serving image'
        release = types.SimpleNamespace(restart_check=restart_check)
        return module, cfg, release
