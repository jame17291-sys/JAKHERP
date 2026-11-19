"""Trace fixed public readiness command names; never display command output.

Loads the exact installed v4 source and chooses --check only. Source and
timeouts stay unchanged. Captured OAuth output remains private to its caller.
"""
import hashlib
from pathlib import Path
import subprocess
import sys
import time
import types

EXPECTED = '825a86a00d21e7251cd2673a27d830b0a3d28d3229943c8605945c11f3bf76b0'


def trace_commands(base, emit=print):
    original = base.gcloud
    count = 0

    def traced(*args, **kwargs):
        nonlocal count
        count += 1
        # Fixed command family only: no metadata, IAM expressions, arguments,
        # tokens, OAuth output, logs, error response or arbitrary project names.
        family = ' '.join(args[:2])
        project = next((a.split('=', 1)[1] for a in args if a.startswith('--project=')), '')
        scope = {'jakh-protection-test-261119': 'test project',
                 'jakh-protection-keys-261119': 'key project',
                 'confidential-space-images': 'public OS images'}.get(project, 'local account')
        label = 'Check '+str(count)+': '+family+' / '+scope
        emit(label, flush=True)
        started = time.monotonic()
        try:
            result = original(*args, **kwargs)
        except subprocess.TimeoutExpired:
            raise RuntimeError(label+' timed out; no server started.') from None
        emit('Completed in '+str(round(time.monotonic()-started, 1))+' seconds.', flush=True)
        return result

    base.gcloud = traced
    return base


def main():
    if subprocess.check_output(['hostname'], text=True).strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    path = Path.home()/'jakh-protection-fixture-261119/author/run-positive-v4.py'
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED:
        raise RuntimeError('Installed v4 helper fingerprint mismatch.')
    module = types.ModuleType('verified_durable_fixture')
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    load = module.load_base
    module.load_base = lambda: trace_commands(load())
    sys.argv = [str(path), '--check']
    return module.main()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print('STOP: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
