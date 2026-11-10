"""Read saved R22 menu mismatch and resolve source XMLIDs; never rerun a release."""
import hashlib
import json
import os
import pwd
from pathlib import Path
import re
import socket
import subprocess

RELEASE_FOLDER = 'public-r22-live-b2d28c152157'
SOURCE = '8fc10b686beb309e5ca7504f0efc4e5e76bf049a'
DB = 'jakh-access-presets-r1-a4-working-db'


def rows(value):
    if not isinstance(value, dict) or len(value) > 100:
        raise RuntimeError('Unexpected saved comparison size')
    result = {}
    for user, entries in value.items():
        if not str(user).isdigit() or not isinstance(entries, list) or len(entries) > 2000:
            raise RuntimeError('Unexpected saved menu entries')
        checked = set()
        for row in entries:
            if (not isinstance(row, list) or len(row) != 3 or type(row[0]) is not int
                    or type(row[2]) is not int or min(row[0], row[2]) <= 0
                    or row[1] not in ('ir.actions.act_window', 'ir.actions.client', 'ir.actions.server',
                                      'ir.actions.report', 'ir.actions.act_url')):
                raise RuntimeError('Unexpected saved action identity')
            checked.add(tuple(row))
        result[user] = checked
    return result


def summarize(before, after, labels):
    counts = {}
    affected = 0
    for user in before.keys() | after.keys():
        old, new = before.get(user, set()), after.get(user, set())
        if old == new:
            continue
        affected += 1
        for change, entries in (('removed', old - new), ('added', new - old)):
            for menu, model, action in entries:
                key = (change, labels.get(('ir.ui.menu', menu), '<unmapped menu>'), model,
                       labels.get((model, action), '<unmapped action>'))
                counts[key] = counts.get(key, 0) + 1
    return {'users_checked': len(before.keys() | after.keys()), 'affected_users': affected,
            'changes': [dict(change=key[0], menu=key[1], action_model=key[2], action=key[3], users=count)
                        for key, count in sorted(counts.items())],
            'user_identifiers_or_record_values_printed': False}


def run(*args, input=None):
    answer = subprocess.run(args, input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
    if answer.returncode:
        raise RuntimeError('Read-only inspection failed; no service restart was attempted')
    return answer.stdout.decode().strip()


def main():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / RELEASE_FOLDER
    if root.is_symlink() or root.resolve() != root or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private saved rehearsal required')
    state = json.loads((root / 'state.private.json').read_text())
    if (state.get('source') != SOURCE or state.get('committed') or state.get('database_changed')
            or state.get('original_stopped') or state.get('parent_app') not in ('jakh-demo-r19-live', 'jakh-demo-r20-live', 'jakh-demo-r21-live')):
        raise RuntimeError('Saved state differs from the reported preflight failure')
    files = list(root.glob('menu-mismatch-*.private.json'))
    if len(files) != 1 or files[0].is_symlink() or files[0].stat().st_size > 4_000_000:
        raise RuntimeError('Expected one bounded saved mismatch')
    raw = files[0].read_bytes()
    saved = json.loads(raw)
    before, after = rows(saved['before']), rows(saved['after'])
    changed = {row for user in before.keys() | after.keys()
               for row in before.get(user, set()) ^ after.get(user, set())}
    menu_ids = sorted({row[0] for row in changed}) or [0]
    action_ids = sorted({row[2] for row in changed}) or [0]
    user = state.get('bootstrap_user', '')
    if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]{0,62}', user):
        raise RuntimeError('Unexpected recorded SQL role')
    parent = json.loads(run('docker', 'inspect', state['parent_app']))[0]
    if not parent['State']['Running'] or parent['Image'] != state['parent_image']:
        raise RuntimeError('Original parent is not running on its recorded image')
    # Only source XMLIDs are read. No customer names, credentials, menu writes,
    # new containers, physical copies or service state changes.
    query = """SELECT coalesce(json_agg(json_build_array(model,res_id,module||'.'||name)), '[]')
 FROM ir_model_data WHERE (model='ir.ui.menu' AND res_id IN (%s))
 OR (model IN ('ir.actions.act_window','ir.actions.client','ir.actions.server','ir.actions.report','ir.actions.act_url')
 AND res_id IN (%s))""" % (','.join(map(str, menu_ids)), ','.join(map(str, action_ids)))
    result = json.loads(run('docker', 'exec', '-i', DB, 'psql', '-XqAt', '-v', 'ON_ERROR_STOP=1',
                            '-U', user, '-d', 'jakh_prod',
                            input=('BEGIN READ ONLY;\n' + query + ';\nROLLBACK;\n').encode()))
    labels = {(model, ident): label for model, ident, label in result}
    output = summarize(before, after, labels)
    output.update(stage='saved-r22-menu-mismatch', saved_comparison_sha256=hashlib.sha256(raw).hexdigest(),
                  original_parent_running=True, public_services_changed=False,
                  diagnostic_rerun=False, scope='Saved comparison plus read-only source XMLID lookup')
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('SAVED MENU REVIEW STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
