#!/usr/bin/env python3
"""Read only one owned rehearsal log; emit source locations and allowlisted codes.

Never prints raw log lines, SQL statements/parameters, XML record values,
credentials, exception arguments, full container environment or customer rows.
"""
import argparse
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess

EXCEPTIONS = ('ParseError', 'ValidationError', 'UserError', 'AccessError', 'KeyError',
              'ValueError', 'TypeError', 'AttributeError', 'ImportError', 'ModuleNotFoundError',
              'FileNotFoundError', 'PermissionError', 'MemoryError', 'RuntimeError',
              'SyntaxError', 'AssertionError', 'OperationalError', 'IntegrityError',
              'UndefinedColumn', 'UndefinedTable', 'NotNullViolation', 'UniqueViolation',
              'ForeignKeyViolation', 'CheckViolation', 'InvalidColumnReference',
              'InsufficientPrivilege', 'InvalidTextRepresentation', 'StopIteration', 'NameError')
IDENTIFIER = r'[a-zA-Z_][a-zA-Z_0-9.]*'
SOURCE_PREFIXES = ('/opt/jakh-runtime/', '/opt/jakh/scripts/', '/usr/local/lib/python3.12/')
LOG_KINDS = ('upgrade', 'rehearsal-error', 'forms', 'worker-startup')


def source_path(value):
    if (not value.startswith(SOURCE_PREFIXES) or not re.fullmatch(r'[a-zA-Z0-9_./-]+', value)
            or '..' in Path(value).parts):
        return None
    return value


def summarize(raw):
    """Only construct output from bounded source/code tokens, never raw messages."""
    frames = []
    for filename, line, function in re.findall(r'File "([^"\n]+)", line ([0-9]+), in ([a-zA-Z_][a-zA-Z_0-9]*)', raw):
        path = source_path(filename)
        if path:
            item = {'file': path, 'line': int(line), 'function': function}
            if item not in frames:
                frames.append(item)
    xml = []
    for filename, line in re.findall(r'while parsing (?:file:)?([^\s:]+):([0-9]+)', raw):
        path = source_path(filename)
        if path:
            item = {'file': path, 'line': int(line)}
            if item not in xml:
                xml.append(item)
    xmlids = sorted(set(re.findall(r"(?:xmlid['\"]?\s*:\s*['\"]|External ID not found in the system:\s*)(" + IDENTIFIER + ')', raw)))
    identifiers = {}
    for kind in ('column', 'relation', 'constraint', 'field', 'model'):
        values = re.findall(r'\b' + kind + r'\s+[\"\'](' + IDENTIFIER + r')[\"\']', raw, flags=re.IGNORECASE)
        identifiers[kind] = sorted(set(values))[:20]
    lowered = raw.lower()
    return {'exception_classes': [name for name in EXCEPTIONS if re.search(r'\b' + name + r'(?:[ \t]*:|[ \t]*$)', raw, re.MULTILINE)],
            'source_frames': frames[-18:], 'xml_sources': xml[-8:], 'xmlids': xmlids[-12:],
            'identifiers': identifiers,
            'signals': {'registry_load_failed': 'failed to load registry' in lowered,
                        'xpath_target_missing': 'cannot be located in parent view' in lowered,
                        'view_validation_failed': 'error while validating view' in lowered,
                        'read_only_filesystem': 'read-only file system' in lowered,
                        'permission_denied': 'permission denied' in lowered,
                        'evented_listener_announced': 'evented/websocket service running on' in lowered,
                        'unknown_gevent_command': "unknown command 'gevent'" in lowered,
                        'memory_error_mentioned': 'out of memory' in lowered or 'memoryerror:' in lowered}}


def inspect(token, kind='upgrade'):
    if os.getuid() != 0 or socket.gethostname().split('.')[0] != 'instance-20261015-185136':
        raise RuntimeError('Run with sudo only on the recorded VM')
    if not re.fullmatch(r'[a-f0-9]{32}', token):
        raise RuntimeError('Expected the exact 32-character rehearsal token')
    if kind not in LOG_KINDS:
        raise RuntimeError('Unknown rehearsal log kind')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases/demo-20261109-r19-preparation'
    path = root / (kind + '-' + token + '.private.log')
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077
            or root.is_symlink() or not root.is_dir()):
        raise RuntimeError('Expected the private root-owned rehearsal log')
    with path.open('rb') as stream:
        stream.seek(max(0, info.st_size - 2 * 1024**2))
        raw = stream.read().decode(errors='replace')
    live = {}
    for name in ('jakh-maintenance-r14-live', 'jakh-crm-live', 'jakh-public-website-1', 'jakh-public-gateway-1'):
        value = subprocess.run(['docker', 'inspect', '--format',
            '{"image":{{json .Image}},"running":{{json .State.Running}},"status":{{json .State.Status}}}', name],
            capture_output=True, timeout=30)
        live[name] = json.loads(value.stdout) if value.returncode == 0 else {'inspection_failed': True}
    return {'stage': 'r19-upgrade-log-diagnostic', 'read_only': True, 'token': token, 'log_kind': kind,
            'log_bytes': info.st_size, 'log_tail_bytes_inspected': min(info.st_size, 2 * 1024**2),
            'diagnostic': summarize(raw), 'live_containers': live, 'live_services_changed': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--token', required=True)
    parser.add_argument('--kind', choices=LOG_KINDS, default='upgrade')
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.token, args.kind), indent=2))
    except Exception as error:
        raise SystemExit('DIAGNOSTIC STOPPED: ' + str(error))
