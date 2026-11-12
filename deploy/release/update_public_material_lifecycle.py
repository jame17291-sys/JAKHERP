"""R27: pending R26 visibility fix plus material lifecycle, exact accepted R25 only.

No demo reseeding. Reuses cold matched backups, original-role isolated rehearsal,
financial/Studio preservation, PDFs, timing, cloud readback and nightly reset gates.
"""
import json
import signal
from pathlib import Path

import update_public_table_visibility as T
import material_lifecycle_candidate as C

VERSION_CHANGES = dict(C.VERSION_CHANGES)
NEW_FILES = (
    'addons/jakh_operations/models/material_lifecycle.py',
    'addons/jakh_operations/static/src/material_lifecycle.scss',
    'addons/jakh_operations/views/material_lifecycle_views.xml',
)


def compare_material_menu_scopes(original_compare, observed, canonical, candidate, probe):
    """Admit only the exact two additive menu/action triples, for existing users."""
    if set(candidate) != set(canonical):
        raise RuntimeError('Existing internal-user menu inventory changed')
    allowed = set(C.NEW_MENU_ACTIONS)
    if any(tuple(row) in allowed for rows in canonical.values() for row in rows):
        raise RuntimeError('Exact R25 baseline must not already contain material lifecycle menus')
    stripped = {}
    for uid, rows in candidate.items():
        if len(rows) != len({tuple(row) for row in rows}):
            raise RuntimeError('Duplicate candidate menu/action identity')
        stripped[uid] = [row for row in rows if tuple(row) not in allowed]
    # The original comparison checks stale-path repair/rollback and exact equality
    # of every original menu/action triple. Never filter by a broad module prefix.
    return original_compare(observed, canonical, stripped, probe)


def configure():
    T.configure()
    M = T.I.M
    U = M.U
    M.VERSIONS = {**M.VERSIONS, **VERSION_CHANGES}
    M.FILES = tuple(sorted(set(M.FILES + C.FILES)))
    extra = (Path(__file__).resolve().parents[2] / 'scripts/verify_material_lifecycle_forms.py').read_text()
    M.ACCEPTANCE = M.ACCEPTANCE.replace("print('ERP_REVIEW_JSON:'", "print('PARENT_REVIEW_JSON:'")
    M.ACCEPTANCE += '\n' + extra.replace("if __name__ == '__main__':", 'if True:')
    M.ACCEPTANCE += "\nprint('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'material_lifecycle':material_result},sort_keys=True))\n"
    M.configure()
    U.ADDED_FILES = NEW_FILES
    U.APP = 'jakh-demo-r27-live'
    U.RELEASE = 'jakh-demo-20261112-r27'
    U.RELEASE_DIR_PREFIX = 'public-r27-live-'
    U.CONTROL_ARCHIVE = 'r27-control.tar.gz'
    original_compare = U.compare_menu_scopes
    U.compare_menu_scopes = lambda observed, canonical, candidate, probe: compare_material_menu_scopes(
        original_compare, observed, canonical, candidate, probe)


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        T.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(T.I.M.U.R.failure_report(error), indent=2), flush=True)
        T.I.M.U.R.phase('MATERIAL LIFECYCLE UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
