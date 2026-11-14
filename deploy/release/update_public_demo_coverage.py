"""R31: fill the report gaps observed in R30 using additive demo-only examples.

The shared consultant status wording is also corrected. Exact R30 parent only;
all inherited isolated customer, preservation, PDF, timing and restore gates stay.
"""
import json
import signal
import update_public_demo_readiness as D

PARENT_APP = 'jakh-demo-r30-live'
PARENT_IMAGE = 'sha256:948df81fd23f49178d44c747f6af4bdd5c24fa18007b76142d0569681e5b44fb'
PARENT_SOURCE = '47a7c9edef7e3bbf359be5c18308b2a7182ad304'
PARENT_DIRECTORY = 'public-r30-live-0fc79938e308'
PARENT_RELEASE = 'jakh-demo-20261114-r30'
VERSION_CHANGES = {'jakh_portal':'20.0.3.0.2'}
FILES = ('addons/jakh_portal/__manifest__.py', 'addons/jakh_portal/controllers/supplier.py',
         'addons/jakh_portal/i18n/ar.po')
TOOL_FILES = D.TOOL_FILES + ('scripts/complete_demo_report_coverage.py', 'scripts/seed_sales_demo_plant.py')


def enrich_demo(db, user, config, data, **kwargs):
    U = D.B.I.M.U
    # R30 phases must replay unchanged; customer probes still initialize without demo.
    result = D.enrich_demo(db, user, config, data, **kwargs)
    U.R.phase('complete the sixteen observed empty demo reports through normal workflows')
    common = D.tool_verification_code()+"""
from jakh_erp import api
import complete_demo_report_coverage as coverage
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US'})
"""
    summary = U.C.marker_json(U.cli(U.R.IMAGE,config,data,common+"""
r=coverage.run(normal,commit=True)
print('COVERAGE_JSON:'+json.dumps({key:r[key] for key in ('stage','integrity','mail_queued','customer_seeding','original_labels_changed','existing_snapshots_reapproved')},sort_keys=True))
""",socket_dir=kwargs['socket_dir']),'COVERAGE_JSON:')
    verified = U.C.marker_json(U.cli(U.R.IMAGE,config,data,common+"""
print('COVERAGE_VERIFIED_JSON:'+json.dumps(coverage.verify(normal),sort_keys=True))
env.cr.rollback()
""",socket_dir=kwargs['socket_dir']),'COVERAGE_VERIFIED_JSON:')
    if len(verified['target_actions']) != 16 or verified['new_rows_created'] != 0:
        raise RuntimeError('All sixteen observed report gaps and read-only replay must pass')
    return {**result, 'report_coverage':summary, 'report_coverage_verification':verified}


def configure():
    D.configure()
    M, U = D.B.I.M, D.B.I.M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    M.configure()
    D.TOOL_FILES = TOOL_FILES
    U.TOOL_FILES, U.ADDED_FILES = TOOL_FILES, ()
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, enrich_demo
    U.APP, U.RELEASE = 'jakh-demo-r31-live', 'jakh-demo-20261114-r31'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r31-live-', 'r31-control.tar.gz'
    U.__doc__ = __doc__


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        D.B.I.M.U.main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(D.B.I.M.U.R.failure_report(error),indent=2),flush=True)
        D.B.I.M.U.R.phase('DEMO REPORT COVERAGE UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
