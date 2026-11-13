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


def named_menu_snapshot(source):
    """Compare source XML identities on both sides, retaining unowned native IDs.

    The shared snapshot records numeric database IDs. Our exact additive policy
    uses XML IDs. Normalize actual ORM metadata before either snapshot leaves its
    database, without changing visibility, groups, records or hierarchy.
    """
    marker = "print('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True))"
    if source.count(marker) != 1:
        raise RuntimeError('Exact reviewed menu snapshot output required')
    normalize = r'''
menu_ids = sorted({row[0] for rows in result.values() for row in rows})
menu_names = env['ir.ui.menu'].browse(menu_ids).get_external_id()
action_names = {}
for model in sorted({row[1] for rows in result.values() for row in rows}):
    ids = sorted({row[2] for rows in result.values() for row in rows if row[1] == model})
    action_names[model] = env[model].browse(ids).get_external_id()
result = {uid: sorted([
    menu_names.get(row[0]) or 'native-menu:%s' % row[0], row[1],
    action_names[row[1]].get(row[2]) or 'native-action:%s:%s' % (row[1], row[2])
] for row in rows) for uid, rows in result.items()}
'''
    return source.replace(marker, normalize + '\n' + marker)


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
        old = {tuple(row) for row in canonical[uid]}
        current = {tuple(row) for row in rows}
        additions = set(allowed)
        for landing, children in C.CONDITIONAL_LANDINGS.items():
            if landing in current and landing not in old:
                if not (set(children) <= allowed and current.intersection(children)):
                    raise RuntimeError('Newly visible section requires its exact approved child')
                additions.add(landing)
        stripped[uid] = [row for row in rows if tuple(row) not in additions]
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
    U.MENU_SNAPSHOT = named_menu_snapshot(U.MENU_SNAPSHOT)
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
