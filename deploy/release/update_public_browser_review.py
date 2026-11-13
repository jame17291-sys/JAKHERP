"""R29 browser-audit corrections on the exact accepted R28.

Only the two shared addon fixes are overlaid. Existing R28 operational records,
grants and import histories are preserved, rather than reseeded or re-granted.
"""
import json
from pathlib import Path
import signal

import update_public_interior as I
import combined_product_candidate as product

PARENT_APP = 'jakh-demo-r28-live'
PARENT_IMAGE = 'sha256:a77ef04db8d2d213de18e7a511ec941d0f7265247b1e6f4dcb5ea0ad6583f9e5'
PARENT_SOURCE = '36e156ac9feb4495b92d63942079be89209be8a5'
PARENT_DIRECTORY = 'public-r28-live-d58d8dc10816'
PARENT_RELEASE = 'jakh-demo-20261113-r28'
FILES = ('addons/jakh_ai/__manifest__.py', 'addons/jakh_ai/models/settings.py',
         'addons/jakh_resources/__manifest__.py', 'addons/jakh_resources/models/timesheet.py')
VERSION_CHANGES = {'jakh_ai': '20.0.1.4.0', 'jakh_resources': '20.0.1.21.0'}
PRESERVED_TABLES = (
    'jakh_project_party', 'jakh_project_party_member', 'jakh_implementation_import',
    'jakh_data_import_job', 'jakh_client_response', 'jakh_assurance_case',
    'jakh_material_plan', 'jakh_material_plan_allocation', 'jakh_material_batch_release',
    'jakh_material_installation', 'jakh_material_installation_decision',
    'jakh_supplier_submission', 'jakh_supplier_submission_line', 'jakh_supplier_remittance',
)


def configure():
    # Keep the established form, action, budget-alert, RTL and interior checks.
    # R28's new-table-empty acceptance belongs to its first introduction; R29
    # instead fingerprints those now-existing business tables on both sides.
    I.configure()
    M, U = I.M, I.M.U
    parent_versions = {**U.P.guard.VERSIONS, **I.R24_VERSIONS,
                       **I.VERSION_CHANGES, **product.VERSION_CHANGES}
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    extra = (Path(__file__).resolve().parents[2] / 'scripts/verify_browser_bindings.py').read_text()
    M.ACCEPTANCE = M.ACCEPTANCE.replace("print('ERP_REVIEW_JSON:'", "print('INTERIOR_PARENT_JSON:'")
    M.ACCEPTANCE += '\n' + extra.replace("if __name__ == '__main__':", 'if True:')
    M.ACCEPTANCE += "\nprint('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'browser_bindings':browser_binding_result},sort_keys=True))\n"
    M.configure()
    U.ADDED_FILES = ()
    U.APP, U.RELEASE = 'jakh-demo-r29-live', 'jakh-demo-20261113-r29'
    U.__doc__ = __doc__
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r29-live-', 'r29-control.tar.gz'
    U.R.TABLES = tuple(dict.fromkeys(U.R.TABLES + PRESERVED_TABLES))
    # No new menus, grants or grouping exceptions in this correction.
    assert U.ENRICH_DEMO is False


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(I.M.U.R.failure_report(error), indent=2), flush=True)
        I.M.U.R.phase('BROWSER REVIEW UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
