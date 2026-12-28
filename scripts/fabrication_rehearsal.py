"""Run the optional fabrication addon on disposable local clones only.

One guarded entry point for clone, test, upgrade, audit and shell. It refuses any
server except a marked private socket without a TCP listener, and it only ever writes
to databases named ``mfg_run_*``. Every other database is read as a clone source, so
earlier fixtures and restore evidence stay as they were.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = 'SYNTHETIC_ACCEPTANCE'
SOURCE_NAME = re.compile(r'mfg_[a-z0-9_]{1,40}\Z')
RUN_NAME = re.compile(r'mfg_run_[a-z0-9_]{1,32}\Z')
ADDON = 'jakh_manufacturing'
ROLE = 'mfg_user'
JAKH_MODULES = (
    'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance', 'jakh_migration', 'jakh_workflow',
    'jakh_branding', 'jakh_designer', 'jakh_resources', 'jakh_portal', 'jakh_mcp', 'jakh_meeting',
    'jakh_health', 'jakh_assistant', 'jakh_ai')
GROUPS = {
    'operations': ('jakh_operations',),
    'resources': ('jakh_resources', 'jakh_workflow'),
    'core': ('jakh_core', 'jakh_branding', 'jakh_designer', 'jakh_migration'),
    'fabrication': ('jakh_ai', 'jakh_assistant', 'jakh_assurance', 'jakh_estimate', 'jakh_health',
                    ADDON, 'jakh_mcp', 'jakh_meeting', 'jakh_portal'),
}
SUMMARY = re.compile(r"(\d+) failed, (\d+) error\(s\) of (\d+) tests when loading database '([^']+)'")


def group_tags(name):
    return ','.join(f'jakh/{module}' for module in GROUPS[name])


def writable(name):
    """Only a new-style rehearsal database may be changed."""
    if not RUN_NAME.match(name or ''):
        raise ValueError('Write only to a disposable mfg_run_* database')
    return name


def private_socket(environ=os.environ):
    host = Path(environ.get('PGHOST', ''))
    if (not host.is_absolute() or host.resolve() != host or host.parent != Path('/private/tmp')
            or not host.name.startswith('jakh-mfg.') or not (host / MARKER).is_file()):
        raise ValueError('Use the marked private synthetic socket')
    return host


class Rehearsal:
    def __init__(self, home, build, port):
        self.host = private_socket()
        self.pg_port = int(os.environ['PGPORT'])
        self.home = Path(home).resolve(strict=True)
        if self.home.is_relative_to(ROOT):
            raise ValueError('Keep databases, files and logs outside the checkout')
        self.runtime = ROOT / 'work' / build
        self.port = port
        with self.connect('postgres') as connection, connection.cursor() as cursor:
            cursor.execute('SHOW listen_addresses')
            if cursor.fetchone() != ('',):
                raise ValueError('The synthetic server must not listen on TCP')

    def connect(self, database):
        import psycopg2
        return psycopg2.connect(host=str(self.host), port=self.pg_port, dbname=database)

    def execute(self, statement, *names):
        from psycopg2 import sql
        connection = self.connect('postgres')
        connection.autocommit = True
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL(statement).format(*map(sql.Identifier, names)))
        finally:
            connection.close()

    def exists(self, name):
        with self.connect('postgres') as connection, connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_database WHERE datname=%s', [name])
            return bool(cursor.fetchone())

    def files(self, name):
        return self.home / name / 'filestore' / name

    def clone(self, source, name, source_files):
        writable(name)
        if not SOURCE_NAME.match(source):
            raise ValueError('Choose a synthetic source database')
        if self.exists(name) or (self.home / name).exists():
            raise ValueError('Choose a new rehearsal name')
        source_files = Path(source_files).resolve(strict=True)
        (self.home / name).mkdir(mode=0o700)
        self.execute(f'CREATE DATABASE {{}} OWNER {ROLE} TEMPLATE {{}}', name, source)
        shutil.copytree(source_files, self.files(name))

    def drop(self, name):
        writable(name)
        self.execute('DROP DATABASE IF EXISTS {}', name)
        shutil.rmtree(self.home / name, ignore_errors=True)

    def odoo(self, name, *arguments, extended=True, stdin=None, log=None):
        writable(name)
        sys.path.insert(0, str(ROOT / 'scripts'))
        from native_staging import snapshot_addons
        paths = snapshot_addons(self.runtime / 'vendor')
        if extended:
            paths.append(ROOT / 'scripts/pilot_addons')
        folder = self.home / name
        folder.mkdir(mode=0o700, exist_ok=True)
        shell = arguments and arguments[0] == 'shell'
        command = [sys.executable, '-B', '-m', 'odoo', *(['shell'] if shell else []),
                   '-d', name, '-r', ROLE, '--db_host', str(self.host), '--db_port', str(self.pg_port),
                   '--data-dir', str(folder), '--addons-path', ','.join(map(str, paths)), '--without-demo',
                   '--no-http', '--max-cron-threads=0', '--smtp=127.0.0.1', '--smtp-port=1',
                   *(() if shell else ('--stop-after-init',)), *arguments[1 if shell else 0:]]
        output = open(log, 'x') if log else None
        try:
            return subprocess.run(command, cwd=self.runtime / 'vendor', stdin=stdin, stdout=output,
                                  stderr=subprocess.STDOUT if output else None,
                                  env=dict(os.environ, HOME=str(folder), ODOO_RC=str(folder / 'empty.conf'))).returncode
        finally:
            if output:
                output.close()

    def audit(self, name, extended=True):
        expected = set(json.loads((self.runtime / 'runtime-manifest.json').read_text())['includedModules'])
        if extended:
            expected.add(ADDON)
        with self.connect(name) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT name FROM ir_module_module WHERE state='installed'")
            found = {row[0] for row in cursor.fetchall()}
            cursor.execute("SELECT count(*) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')")
            waiting = cursor.fetchone()[0]
            cursor.execute('SELECT code FROM res_lang WHERE active ORDER BY code')
            languages = [row[0] for row in cursor.fetchall()]
            cursor.execute("""SELECT d.json_value FROM ir_default d JOIN ir_model_fields f ON f.id=d.field_id
                               WHERE f.model='res.partner' AND f.name='lang'""")
            default = [json.loads(row[0]) for row in cursor.fetchall()]
        return {'database': name, 'installed': len(found), 'missing': sorted(expected - found),
                'unexpected': sorted(found - expected), 'waiting': waiting, 'languages': languages,
                'default_language': default}


def read_summary(text, name):
    """One completed run on the intended database. Anything else is a failure."""
    rows = SUMMARY.findall(text)
    if len(rows) != 1 or rows[0][3] != name:
        raise ValueError('Expected exactly one completed test summary for this database')
    failed, errors, total = map(int, rows[0][:3])
    return {'database': name, 'tests': total, 'failed': failed, 'errors': errors,
            'skipped': len(re.findall(r'(?m)^\S+ \S+ \d+ \w+ \S+ \S+: skipped ', text)),
            'catalog_errors': len(re.findall(r'(?i)(?:syntax error|error).{0,80}\.po\b', text))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--home', required=True, help='Private folder outside the checkout')
    parser.add_argument('--build', default='integrated', help='Runtime snapshot under work/')
    parser.add_argument('--port', type=int, default=19870, help='Loopback test port, one per process')
    actions = parser.add_subparsers(dest='action', required=True)
    clone = actions.add_parser('clone')
    clone.add_argument('source')
    clone.add_argument('name')
    clone.add_argument('--files', required=True, help='Filestore folder of the source database')
    for key in ('drop', 'audit', 'shell'):
        actions.add_parser(key).add_argument('name')
    upgrade = actions.add_parser('upgrade')
    upgrade.add_argument('name')
    upgrade.add_argument('--modules', default=ADDON)
    test = actions.add_parser('test')
    test.add_argument('name')
    test.add_argument('--log', required=True, type=Path)
    test.add_argument('--tags', default='/' + ADDON)
    test.add_argument('--modules', default=ADDON, help='Modules whose tests the tags select')
    test.add_argument('--group', choices=sorted(GROUPS))
    args = parser.parse_args()
    run = Rehearsal(args.home, args.build, args.port)
    if args.action == 'clone':
        run.clone(args.source, args.name, args.files)
    elif args.action == 'drop':
        run.drop(args.name)
    elif args.action == 'shell':
        return run.odoo(args.name, 'shell', stdin=sys.stdin)
    elif args.action == 'upgrade':
        if run.odoo(args.name, '-u', args.modules):
            return 1
    elif args.action == 'test':
        modules = ','.join((*JAKH_MODULES, ADDON)) if args.group else args.modules
        tags = group_tags(args.group) if args.group else args.tags
        code = run.odoo(args.name, '-u', modules, '--test-tags=' + tags, '--http-interface=127.0.0.1',
                        '--http-port=' + str(args.port), log=args.log)
        result = read_summary(args.log.read_text(errors='replace'), args.name)
        print(json.dumps(dict(result, exit=code, audit=run.audit(args.name)), sort_keys=True))
        return int(bool(code or result['failed'] or result['errors'] or result['catalog_errors']))
    if args.action != 'drop':
        report = run.audit(args.name)
        print(json.dumps(report, sort_keys=True))
        return int(bool(report['missing'] or report['unexpected'] or report['waiting']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
