"""Start only the pinned public fixture controller as a detached process.

Does not fetch code or credentials. The child repeats preflight, holds the run
lock, checkpoints progress and requests the fixed VM deadline/cleanup. Cloud
Shell VM termination can still stop a detached process; --recover is available.
"""
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

EXPECTED = '9024149f08f9d581f68cef5c2a0f45efc8348461888f4fa9b2b79504c580ed2b'
ROOT = Path.home()/'jakh-protection-fixture-261119/author'


def main():
    if subprocess.check_output(['hostname'], text=True).strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    if datetime.now(timezone.utc)+timedelta(minutes=35) >= datetime(2026,11,20,10,30,tzinfo=timezone.utc):
        raise RuntimeError('Test window expired or too short; review cleanup first.')
    script = ROOT/'run-positive-v4-1.py'
    if script.is_symlink() or hashlib.sha256(script.read_bytes()).hexdigest() != EXPECTED:
        raise RuntimeError('Approved helper is missing or changed; nothing started.')
    starter = os.open(ROOT/'.durable-start.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
    with os.fdopen(starter, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another start command is already in progress.') from None
        active = os.open(ROOT/'.durable-test.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(active, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(active)
            raise RuntimeError('The test controller is already running; no second test started.') from None
        os.close(active)
        target = ROOT/'durable-controller-current.json'
        if target.is_symlink():
            raise RuntimeError('Unexpected receipt path; nothing started.')
        launch_id = str(time.time_ns())
        log = ROOT/('durable-controller-'+launch_id+'.log')
        with log.open('x') as output:
            log.chmod(0o600)
            process = subprocess.Popen(['nohup', sys.executable, '-u', str(script), '--start'],
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        receipt = {'controller_pid':process.pid,'launched_utc':datetime.now(timezone.utc).isoformat(),
            'script_sha256':EXPECTED,'controller_log':log.name,'synthetic_only':True}
        temporary = ROOT/('durable-controller-'+launch_id+'.json')
        with temporary.open('x') as stream:
            temporary.chmod(0o600)
            json.dump(receipt, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        # Hold the starter lock until the child owns the controller lock, or
        # exits, so a duplicate pasted start cannot race this startup gap.
        claimed = False
        for attempt in range(50):
            if process.poll() is not None:
                break
            active = os.open(ROOT/'.durable-test.lock', os.O_RDWR|os.O_NOFOLLOW)
            try:
                fcntl.flock(active, fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                claimed = True
            finally:
                os.close(active)
            if claimed:
                break
            time.sleep(0.1)
        print(json.dumps(receipt, indent=2), flush=True)
        if claimed:
            print('Background controller started. It repeats readiness checks before creating one test server.', flush=True)
        else:
            print('Startup needs checking. Do not assume a server was created or start another copy.', flush=True)
        print('Its server deadline is 30 minutes. The result and cleanup still need confirmation.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('STOP: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
