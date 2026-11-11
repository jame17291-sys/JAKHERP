"""R26 shared text/header visibility correction on the exact completed R25."""
import json
import signal

import update_public_interior as I

VERSION_CHANGES = {'jakh_branding': '20.0.1.17.0'}


def configure():
    I.configure()
    M = I.M
    parent_versions = {**I.R24_VERSIONS, **I.VERSION_CHANGES}
    M.PARENT_APP = 'jakh-demo-r25-live'
    M.PARENT_IMAGE = 'sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'
    M.PARENT_SOURCE = '907265e1b1f37f6ab0d7122ccca6fd403b498ffb'
    M.PARENT_DIRECTORY = 'public-r25-live-fa9dde4515a2'
    M.PARENT_RELEASE = 'jakh-demo-20261111-r25'
    M.PARENT_VERSIONS = parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = ('addons/jakh_branding/__manifest__.py',
               'addons/jakh_branding/static/src/interior.scss')
    M.configure()
    M.U.ADDED_FILES = ()
    M.U.APP = 'jakh-demo-r26-live'
    M.U.RELEASE = 'jakh-demo-20261111-r26'
    M.U.RELEASE_DIR_PREFIX = 'public-r26-live-'
    M.U.CONTROL_ARCHIVE = 'r26-control.tar.gz'


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(I.M.U.R.failure_report(error), indent=2), flush=True)
        I.M.U.R.phase('TABLE VISIBILITY UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
