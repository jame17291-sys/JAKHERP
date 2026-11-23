"""Actual ORM/HTTP-stream extraction checks with owned synthetic files only.

Run inside internal_entry's signed-policy shell on the isolated rehearsal DB.
No HTTP listener, external endpoint or real secret is used. SQL changes roll
back with that shell; created canary files are removed by this context manager.
"""
import json
from pathlib import Path
import tempfile


def run(env, staging_root):
    from jakh_runtime_protection import require_active
    from jakh_runtime_protection.secure_files import Refused
    require_active()
    root=Path(staging_root).resolve(strict=True)
    marker=json.loads((root/'staging.json').read_text())
    if (marker.get('marker')!='jakh-isolated-native-staging-v1'
        or marker.get('root')!=str(root)
        or env.cr.dbname!=marker['customers']['a']['database']):
        raise ValueError('isolated_synthetic_database_required')
    model=env['ir.attachment'].sudo()
    store=Path(model._filestore()).resolve(strict=True)
    if not store.is_relative_to(root):
        raise ValueError('synthetic_filestore_required')
    checks={}
    with tempfile.TemporaryDirectory(prefix='owned-private-canary-',dir=root) as private:
        private_file=Path(private)/'canary'
        private_file.write_bytes(b'owned-synthetic-code-extraction-canary')
        with tempfile.TemporaryDirectory(prefix='owned-attachment-check-',dir=store) as public:
            public=Path(public)
            good=public/'normal';good.write_bytes(b'ordinary-customer-document')
            bad=public/'linked';bad.symlink_to(private_file)
            # Create only owned test records. Override the storage reference by
            # SQL, as an adversary with database administration could do.
            def record(path):
                row=model.create({'name':'Synthetic extraction check','type':'binary','mimetype':'text/plain'})
                row.flush_recordset()
                env.cr.execute('UPDATE ir_attachment SET store_fname=%s, file_size=%s WHERE id=%s',
                    (str(path.relative_to(store)),path.stat().st_size,row.id))
                row.invalidate_recordset()
                return row
            normal=record(good)
            checks['normal_attachment_orm_read_works']=normal.raw.content==good.read_bytes()
            checks['normal_native_http_stream_read_works']=normal._to_http_stream().read()==good.read_bytes()
            for name,operation in (
                ('sql_symlink_private_file_orm_read_refused',lambda:record(bad).raw.content),
                ('sql_symlink_private_file_http_stream_read_refused',lambda:record(bad)._to_http_stream().read()),
            ):
                try:
                    operation()
                except Refused:
                    checks[name]=True
                else:
                    checks[name]=False
    return {'schema':1,'synthetic_only':True,'checks':checks,
        'all_checks_passed':all(checks.values()),'real_secrets_used':False,
        'http_listener_started':False,'full_http_request_tested':False,
        'customer_host_hardware_tested':False}
