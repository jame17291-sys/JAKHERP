"""Read the exact R28 isolated acceptance failure; do not retry maintenance."""
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess

FOLDER = 'public-r28-live-09a6c4d3c6d5'
LOG = 'operation-a19222ccc3a64da5b7f17fbd1598eede.private.log'
SOURCE = 'e5e505bb742188aeb7b08e61387c6de7c17bc691'
SAFE_MESSAGES = {
    'New material records must remain empty during this release',
    'New operational records must not be fabricated',
    'External account must not access implementation catalogue',
    'Broad native form coverage required',
    'Window action missing browser views',
    'Use the normal platform owner for the selected demo company.',
    'This completion applies only to the retained marked sales demo.',
    'Stop HTTP, cron and all other database clients first.',
    'Saved demo completion differs; inspect rather than recreate or overwrite it.',
    'Sample provenance differs; inspect instead of reseeding.',
    'Native activity completion produced no report evidence.',
    'Existing account identity, credentials or company access changed.',
    'Demo feature flags changed access to protected business models.',
    'Existing posted accounting or project-control facts changed.',
    'Offline preparation queued mail; transaction must roll back.',
}


def summarize(text):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line == 'Traceback (most recent call last):']
    tail = lines[starts[-1]:] if starts else lines[-80:]
    frames = []
    errors = []
    for line in tail:
        frame = re.match(r'^\s*File "([^"]+)", line (\d+), in ([A-Za-z_<>][A-Za-z0-9_<>.]*)$', line)
        if frame:
            frames.append({'file': Path(frame[1]).name, 'line': int(frame[2]), 'function': frame[3]})
        error = re.match(r'^([A-Za-z_][\w.]*(?:Error|Exception)|AssertionError|StopIteration)(?::\s*(.*))?$', line)
        if error:
            kind, message = error[1].rsplit('.', 1)[-1], error[2] or ''
            safe = None
            if message in SAFE_MESSAGES:
                safe = message
            elif re.fullmatch(r"No module named '[A-Za-z_][A-Za-z0-9_.]*'", message):
                safe = message
            elif match := re.match(r"cannot import name '([A-Za-z_][A-Za-z0-9_]*)' from '([A-Za-z_][A-Za-z0-9_.]*)'", message):
                safe = 'Cannot import software symbol %s from %s' % match.groups()
            elif re.fullmatch(r"'[A-Za-z_][A-Za-z0-9_.]*' object has no attribute '[A-Za-z_][A-Za-z0-9_]*'", message):
                safe = message
            errors.append({'type': kind, 'reason': safe or 'Message withheld; software frames reported without record values'})
    return {'traceback_found': bool(starts), 'exceptions': errors[-3:], 'software_frames': frames[-18:],
            'raw_log_or_record_values_printed': False}


def main():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / FOLDER
    if root.is_symlink() or root.resolve() != root or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private release folder required')
    state = json.loads((root / 'state.private.json').read_text())
    if (state.get('source') != SOURCE or state.get('committed') or state.get('database_changed')
            or state.get('original_stopped') or state.get('parent_app') not in ('jakh-demo-r25-live',)):
        raise RuntimeError('Recorded failure differs; inspect its existing job before any retry')
    path = root / LOG
    if path.is_symlink() or path.stat().st_size > 4_000_000:
        raise RuntimeError('Ordinary bounded diagnostic log required')
    result = summarize(path.read_text(errors='replace'))
    answer = subprocess.run(['docker', 'inspect', state['parent_app']], capture_output=True, text=True, timeout=30)
    if answer.returncode:
        raise RuntimeError('Could not read original parent status')
    parent = json.loads(answer.stdout)[0]
    result.update(stage='isolated-r28-acceptance-failure', source=SOURCE,
                  original_parent_running=bool(parent['State']['Running'] and parent['Image']==state['parent_image']),
                  public_services_changed=False, operation_retried=False,
                  root_free_bytes=shutil.disk_usage(root).free)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('ERP FAILURE REVIEW STOPPED: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
