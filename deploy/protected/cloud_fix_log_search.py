"""Correct only the installed public fixture log-search ordering/time bounds.

Retain v4, write SHA-pinned v4.1 and run --check only. No VM starts. Source
reconstruction is exact; all evidence, identity, hardware and cleanup guards stay.
"""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

OLD_SHA = '825a86a00d21e7251cd2673a27d830b0a3d28d3229943c8605945c11f3bf76b0'
NEW_SHA = '9024149f08f9d581f68cef5c2a0f45efc8348461888f4fa9b2b79504c580ed2b'
CHANGES = [('V4 public-dummy controller:', 'V4.1 public-dummy controller:'), ("def logs(project, query, limit=100):\n    rows = base.resource('logging', 'read', query, '--project='+project,\n                         '--order=asc', '--limit='+str(limit), '--freshness=2h', timeout=40)\n    if not isinstance(rows, list):\n        raise RuntimeError('Invalid logging response.')\n    return rows", 'def logs(project, query, limit=100):\n    # gcloud --freshness is ignored with ASC ordering. The original readiness\n    # query therefore had no time bound. Keep a literal lower bound for empty\n    # readiness searches, preserve the run\'s bound during execution/recovery,\n    # and read newest first. No timeouts or evidence requirements are relaxed.\n    if \'timestamp>=\' not in query:\n        since = (utcnow()-timedelta(minutes=5)).isoformat().replace(\'+00:00\', \'Z\')\n        query += \' AND timestamp>="\'+since+\'"\'\n    rows = base.resource(\'logging\', \'read\', query, \'--project=\'+project,\n                         \'--order=desc\', \'--limit=\'+str(limit), timeout=40)\n    if not isinstance(rows, list):\n        raise RuntimeError(\'Invalid logging response.\')\n    return rows'), ('    for project in (PROJECT, AUTHOR):\n        logs(project,', "    for project in (PROJECT, AUTHOR):\n        print('Checking recent log access: '+project, flush=True)\n        logs(project,")]


def prepare(root):
    original = root/'run-positive-v4.py'
    if original.is_symlink() or hashlib.sha256(original.read_bytes()).hexdigest() != OLD_SHA:
        raise RuntimeError('Installed v4 helper is missing or changed.')
    updated = original.read_text()
    for before, after in CHANGES:
        if updated.count(before) != 1:
            raise RuntimeError('Unexpected log-search source; nothing overwritten.')
        updated = updated.replace(before, after)
    if hashlib.sha256(updated.encode()).hexdigest() != NEW_SHA:
        raise RuntimeError('Corrected helper fingerprint mismatch.')
    target = root/'run-positive-v4-1.py'
    if target.is_symlink() or (target.exists() and target.read_text() != updated):
        raise RuntimeError('Existing correction differs; nothing overwritten.')
    compile(updated, str(target), 'exec')
    target.write_text(updated)
    target.chmod(0o600)
    return target


def main():
    if subprocess.check_output(['hostname'], text=True).strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    target = prepare(Path.home()/'jakh-protection-fixture-261119/author')
    print('Log-search correction verified. Checking readiness; no server starts.', flush=True)
    sys.argv = [str(target), '--check']
    runpy.run_path(str(target), run_name='__main__')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('STOP: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
