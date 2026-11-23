"""Read a 32-byte release key on a pipe inside the attested rehearsal."""
import hashlib
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def main():
    candidate, config_path, job_directory = map(Path, sys.argv[1:4])
    stage = sys.argv[4]
    tenant = job_directory.name
    if tenant not in {'pilot', 'second'} or stage not in {'baseline', 'upgrade', 'restart', 'payroll'}:
        raise ValueError('invalid_rehearsal_registry_job')
    db = 'jakh_staging_a'
    manifest = json.loads((candidate/'expected-manifest.json').read_bytes())
    public_key = Ed25519PublicKey.from_public_bytes((candidate/'release-public-key.bin').read_bytes())
    encrypted = (candidate/'erp.bundle.json').read_bytes()
    key = sys.stdin.buffer.read(33)
    if len(key) != 32:
        raise ValueError('missing_private_release_pipe')
    sys.path.insert(0, str(candidate/'runtime'))
    import jakh_runtime_protection as guard
    from jakh_runtime_protection import erp_vault
    from jakh_runtime_protection.execution_policy import canonical

    vault = erp_vault.unlock(json.loads(encrypted), key, public_key, manifest, candidate/'addons')
    del key
    sys.meta_path.insert(0, vault)
    policy = json.loads((candidate/'policy.json').read_bytes())
    digest = hashlib.sha256(encrypted).hexdigest()
    spec = json.loads((candidate.parent/'spec.json').read_bytes())
    if stage == 'baseline':
        guard.configure(policy, public_key, manifest['source_commit'], vault)
    else:
        guard.configure(policy, public_key, manifest['source_commit'], vault, bundle_sha256=digest)
    os.environ['JAKH_PROTECTED_REQUIRED'] = '1'
    from jakh_erp import api, SUPERUSER_ID
    from jakh_erp.orm.registry import Registry
    from jakh_erp.tools import config

    config.parse_config(['-c', str(config_path), '-d', db, '--no-http', '--max-cron-threads=0',
        '--without-demo', '--addons-path', ','.join(str(candidate/path) for path in
        ('runtime/jakh_erp/addons', 'addons'))], setup_logging=True)
    if config['db_host'] != str(config_path.parent/'socket'):
        raise ValueError('unexpected_synthetic_database_socket')
    if stage == 'upgrade':
        job = json.loads((job_directory/'upgrade.json').read_bytes())
        spec = json.loads((candidate.parent/'spec.json').read_bytes())
        scope = {'release':manifest['source_commit'], 'bundle_sha256':digest,
                 'policy_sha256':hashlib.sha256(canonical(policy)).hexdigest(), 'database':db,
                 'workload':'cloud:' + spec['instance_name'] + ':' + tenant}
        result = guard.run_signed_upgrade(job, scope)
        if result != {'before':spec.get('before_modules',160),'after':spec.get('after_modules',166)}:
            raise ValueError('unexpected_protected_upgrade_inventory')
    else:
        guard.require_active()
        with Registry(db).cursor() as cursor:
            from jakh_erp.addons.jakh_estimate.services.costing import calculate_estimate

            if not calculate_estimate.__code__.co_filename.startswith('<jakh-protected:'):
                raise ValueError('unexpected_protected_backend')
            env = api.Environment(cursor, SUPERUSER_ID, {})
            expected = spec.get('before_modules',160) if stage == 'baseline' else spec.get('after_modules',166)
            installed = env['ir.module.module'].search_count([('state','=','installed')])
            tag = 'quarterly-' + tenant
            partner = env['res.partner'].search([('name','=','Quarterly synthetic ' + tag)])
            partner.ensure_one()
            attachment = env['ir.attachment'].search([('name','=','Quarterly test.txt'),
                ('res_model','=','res.partner'), ('res_id','=',partner.id)])
            attachment.ensure_one()
            if (installed != expected or not attachment.store_fname
                    or bytes(attachment.raw) != ('Independent synthetic attachment for ' + tag).encode()):
                raise ValueError('synthetic_registry_or_attachment_mismatch')
    if stage == 'payroll':
        import runpy
        with Registry(db).cursor() as cursor:
            env = api.Environment(cursor, SUPERUSER_ID, {})
            runpy.run_path(str(candidate.parent/'payroll_acceptance.py'), init_globals={'env':env})
    print('JAKH_REGISTRY_VERIFIED',flush=True)


if __name__ == '__main__':
    main()
