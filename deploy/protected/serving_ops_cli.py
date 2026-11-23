"""Fixed operator commands for the isolated serving-image acceptance host."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys

from .serving_operations import Operations, Stop


def timer_units(*, suffix, tenant, enrollment, launcher):
    if (not re.fullmatch(r'[a-z][a-z0-9]{2,12}', suffix) or tenant not in {'pilot', 'second'}
            or not str(enrollment).startswith('/var/lib/jakh-serving-')
            or not str(launcher).startswith('/opt/jakh-serving-ops/')):
        raise Stop('serving_timer_scope_refused')
    for path in (str(enrollment), str(launcher)):
        if not re.fullmatch(r'/[a-zA-Z0-9/_.-]+', path):
            raise Stop('serving_timer_path_refused')
    unit = 'jakh-serving-' + suffix + '-' + tenant + '-nightly'
    service = ('[Unit]\nDescription=Isolated protected JAKH nightly reset\nAfter=network-online.target docker.service\n'
        '[Service]\nType=oneshot\nUMask=0077\nTimeoutStartSec=3600\n'
        'ExecStart=/usr/bin/python3 -I ' + str(launcher) + ' --config ' + str(enrollment) +
        ' --tenant ' + tenant + ' reset\n')
    timer = ('[Unit]\nDescription=JAKH isolated reset at 02:00 UAE\n[Timer]\n'
             'OnCalendar=*-*-* 22:00:00 UTC\nPersistent=false\nUnit=' + unit + '.service\n'
             '[Install]\nWantedBy=timers.target\n')
    return {unit + '.service': service, unit + '.timer': timer}


def run_reset(op, script, *, inject_failure=False):
    module, cfg, release = op.reset_controller(script)
    op.run_order(op.current_release(), 'verify')
    folder = module.STATE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    if inject_failure:
        original = module.erp_shell
        def failing(cfg, app, code, marker):
            if marker == 'JAKH_RESET_APPLY':
                # Exercise native _apply_state's database binding after the
                # real controller has restored golden state. No arbitrary
                # program is accepted by the operations adapter.
                import ast
                tree = ast.parse(code)
                assignment = next(n for n in tree.body if isinstance(n, ast.Assign) and
                                  isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'state')
                state = json.loads(assignment.value.args[0].value)
                state['database'] = 'invalid-serving-recovery-test'
                code = module.APPLY_SCRIPT % (json.dumps(state),)
            return original(cfg, app, code, marker)
        module.erp_shell = failing
    try:
        result = module.reset(cfg, release, folder)
        if inject_failure:
            raise Stop('reset_fault_was_not_detected')
        result = {'passed': True, 'users': result['users'], 'created': result['created'],
                  'updated': result['updated'], 'assets': result['assets'],
                  'backend': 'actual attested serving image and external DB-backed attachments'}
        if result['assets']['errors']:
            raise Stop('reset_asset_warmup_failed')
    except module.Stop as error:
        if (not inject_failure or not str(error).endswith('; the database as it was before the reset is back')
                or not (folder / 'before/manifest.json').is_file()):
            raise
        module.checked_copy(folder / 'before')
        op.health()
        result = {'injected_fault_detected': True, 'safety_restore_completed': True,
                  'business_fact_comparison_required': True}
    (op.root / ('nightly-failure-result.json' if inject_failure else 'nightly-result.json')).write_text(json.dumps(result, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--tenant', choices=('pilot', 'second'), required=True)
    parser.add_argument('action', choices=('start', 'stop', 'verify', 'upgrade', 'golden', 'reset', 'reset-failure', 'install-timer'))
    parser.add_argument('--release', choices=('r46', 'r47'), default='r47')
    parser.add_argument('--job', type=Path)
    args = parser.parse_args()
    if socket.gethostname() == 'instance-20261015-185136':
        raise Stop('live_server_execution_refused')
    op = Operations(args.config, args.tenant)
    with (op.root / 'operations.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        script = Path(__file__).with_name('demo_reset.py')
        if args.action == 'stop':
            op.stop()
            result = {'stopped': True}
        elif args.action in {'start', 'verify', 'upgrade'}:
            if args.action == 'upgrade':
                if (args.release != 'r47' or args.job is None or args.job.is_symlink()
                        or not args.job.resolve().is_relative_to(args.config.parent.resolve())):
                    raise Stop('signed_serving_upgrade_job_required')
                receipt = op.run_order(args.release, 'upgrade', {'job': json.loads(args.job.read_bytes())})
            else:
                receipt = op.run_order(args.release, 'serve' if args.action == 'start' else 'verify')
            result = {k: receipt[k] for k in ('installed_modules', 'backend_guarded', 'database_attachments', 'release')}
        elif args.action == 'golden':
            module, cfg, _ = op.reset_controller(script)
            if op.current_release() != args.release:
                raise Stop('golden_release_must_match_running_serving_image')
            identity = module.erp_identity(op.name)
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            op.stop()
            folder = module.STATE / 'golden' / stamp
            op.take_copy(cfg, folder)
            module.checked_copy(folder)
            (module.STATE / 'golden.json').write_text(json.dumps({'stamp': stamp, 'erp': identity}))
            op.run_order(args.release)
            result = {'golden_saved': True, 'image': identity['image']}
        elif args.action in {'reset', 'reset-failure'}:
            result = run_reset(op, script, inject_failure=args.action == 'reset-failure')
        else:
            units = timer_units(suffix=op.config['suffix'], tenant=args.tenant, enrollment=args.config,
                                launcher=Path('/opt/jakh-serving-ops/operator.py'))
            paths = []
            for name, body in units.items():
                path = Path('/etc/systemd/system') / name
                if path.exists():
                    raise Stop('serving_timer_name_already_exists')
                path.write_text(body)
                paths.append(str(path))
            subprocess.run(['systemd-analyze', 'verify', *paths], check=True, capture_output=True)
            subprocess.run(['systemctl', 'daemon-reload'], check=True, capture_output=True)
            subprocess.run(['systemctl', 'enable', '--now', next(n for n in units if n.endswith('.timer'))],
                           check=True, capture_output=True)
            result = {'nightly_timer_installed': True, 'schedule_utc': '22:00', 'timezone_uae': '02:00'}
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'passed': False, 'stage': type(error).__name__}), flush=True)
        sys.exit(1)
