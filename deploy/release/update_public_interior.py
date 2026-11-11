"""R25 interior update from the exact completed R24, with original release gates."""
from pathlib import Path
import json
import signal

import update_public_erp_review as M

NEW_FILES = (
    'addons/jakh_branding/static/src/interior.scss',
    'addons/jakh_branding/static/src/interior_navigation.js',
    'addons/jakh_estimate/views/interior_views.xml',
    'addons/jakh_operations/models/interior.py',
    'addons/jakh_operations/views/interior_views.xml',
    'addons/jakh_resources/static/src/employee_avatar.js',
    'addons/jakh_resources/static/src/employee_avatar.xml',
    'addons/jakh_resources/views/interior_views.xml',
)
CHANGED_FILES = (
    'addons/jakh_branding/__manifest__.py', 'addons/jakh_estimate/__manifest__.py',
    'addons/jakh_branding/static/src/sidebar.js',
    'addons/jakh_estimate/i18n/ar.po', 'addons/jakh_operations/__manifest__.py',
    'addons/jakh_operations/i18n/ar.po', 'addons/jakh_operations/models/__init__.py',
    'addons/jakh_resources/__manifest__.py',
)
VERSION_CHANGES = {'jakh_branding': '20.0.1.16.0', 'jakh_estimate': '20.0.2.8.0',
                   'jakh_operations': '20.0.6.23.0', 'jakh_resources': '20.0.1.20.0'}
R24_VERSIONS = dict(M.VERSIONS)


def configure():
    M.PARENT_APP = 'jakh-demo-r24-live'
    M.PARENT_IMAGE = 'sha256:6fc3254a438a3de78b067faeb1cd025f26a18a873756ef8039298cd1d68f5c3d'
    M.PARENT_SOURCE = 'a3ca92a997a5081d2c1efdc8ae36a3bb8e0fbea8'
    M.PARENT_DIRECTORY = 'public-r24-live-a14dde2933bd'
    M.PARENT_RELEASE = 'jakh-demo-20261111-r24'
    M.PARENT_VERSIONS = dict(R24_VERSIONS)
    M.VERSIONS = {**R24_VERSIONS, **VERSION_CHANGES}
    # R24 is already the complete parent. Copy only this reviewed child patch.
    M.FILES = tuple(sorted(set(NEW_FILES + CHANGED_FILES)))
    extra = (Path(__file__).resolve().parents[2] / 'scripts/verify_interior_forms.py').read_text()
    # Keep the R24 action, alert and rollback acceptance; add the broader inventory.
    M.ACCEPTANCE = M.ACCEPTANCE.replace("print('ERP_REVIEW_JSON:'", "print('R24_REVIEW_JSON:'") + '\n' + extra.replace("if __name__ == '__main__':", 'if True:')
    M.ACCEPTANCE += "\nprint('ERP_REVIEW_JSON:'+json.dumps(result,sort_keys=True))\n"
    M.configure()
    M.U.ADDED_FILES = NEW_FILES
    M.U.APP = 'jakh-demo-r25-live'
    M.U.RELEASE = 'jakh-demo-20261111-r25'
    M.U.RELEASE_DIR_PREFIX = 'public-r25-live-'
    M.U.CONTROL_ARCHIVE = 'r25-control.tar.gz'


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(M.U.R.failure_report(error), indent=2), flush=True)
        M.U.R.phase('INTERIOR UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
