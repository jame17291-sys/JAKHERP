"""R28 combined product on exact accepted R25, with all existing recovery gates.

No demo reseeding or external grant backfill. Capacity must pass the unchanged
3 GiB guard. Retired-copy cleanup is a separate, evidence-reviewed operation.
"""
import json
from pathlib import Path
import signal

import update_public_table_visibility as T
import combined_product_candidate as C
import cleanup_combined_rehearsals as retired


def prepare_parent(original, home):
    parent = original(home)
    # The base controller already holds the maintenance lock and created its
    # private journal. This hook is forward-only: --help and --rollback never
    # archive or delete historical material, and parent validation runs first.
    print(json.dumps(retired.cleanup(home), indent=2), flush=True)
    return parent


def compare_combined_scopes(original, observed, canonical, candidate, probe):
    if set(candidate) != set(canonical):
        raise RuntimeError('Existing internal-user inventory changed')
    allowed = set(C.NEW_MENU_ACTIONS)
    if any(tuple(row) in allowed for rows in canonical.values() for row in rows):
        raise RuntimeError('Exact R25 must not already contain new product menus')
    stripped = {}
    for uid, rows in candidate.items():
        if len(rows) != len({tuple(row) for row in rows}):
            raise RuntimeError('Duplicate candidate menu/action identity')
        stripped[uid] = [row for row in rows if tuple(row) not in allowed]
    return original(observed, canonical, stripped, probe)


def configure():
    T.configure()
    M = T.I.M
    U = M.U
    M.VERSIONS = {**M.VERSIONS, **C.VERSION_CHANGES}
    M.FILES = tuple(sorted(set(M.FILES + C.FILES)))
    scripts = Path(__file__).resolve().parents[2] / 'scripts'
    M.ACCEPTANCE = M.ACCEPTANCE.replace("print('ERP_REVIEW_JSON:'", "print('PARENT_REVIEW_JSON:'")
    for name in ('verify_material_lifecycle_forms.py', 'verify_combined_product.py'):
        M.ACCEPTANCE += '\n' + (scripts / name).read_text().replace("if __name__ == '__main__':", 'if True:')
    M.ACCEPTANCE += "\nprint('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'material_lifecycle':material_result,'combined_product':combined_result},sort_keys=True))\n"
    M.configure()
    U.ADDED_FILES = C.NEW_FILES
    U.APP = 'jakh-demo-r28-live'
    U.RELEASE = 'jakh-demo-20261113-r28'
    U.RELEASE_DIR_PREFIX = 'public-r28-live-'
    U.CONTROL_ARCHIVE = 'r28-control.tar.gz'
    # Compare original grant values, identities and scope exactly through upgrade.
    U.R.TABLES = tuple(dict.fromkeys(U.R.TABLES + (
        'jakh_project_party', 'jakh_project_party_member', 'jakh_implementation_import')))
    original = U.compare_menu_scopes
    U.compare_menu_scopes = lambda observed, canonical, candidate, probe: compare_combined_scopes(
        original, observed, canonical, candidate, probe)
    original_parent = U.select_parent
    U.select_parent = lambda home: prepare_parent(original_parent, home)


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        T.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(T.I.M.U.R.failure_report(error), indent=2), flush=True)
        T.I.M.U.R.phase('COMBINED PRODUCT UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
