"""Install the server package from its own files and prove it, on the private local database server only.

    python3 -B scripts/check_fabrication_package.py PACKAGE.tar.gz VERIFIED_SOURCE_DIR --home PRIVATE_FOLDER

It unpacks the archive, checks every file, builds the server runtime with the package's own scripts and then makes:
- mfg_run_pack   a new customer with fabrication, installed in one pass as the container's ``init`` does;
- mfg_run_plain  a new standard customer on the same build, which must contain nothing of fabrication;
- mfg_run_opt    a copy of that standard customer where fabrication is switched on afterwards.
Each one is served over HTTP on this computer only, and the owner signs in. It reports what it did not cover: the image
itself is not built here (no Docker), and the engine source is the extracted copy, not the downloaded archive.
"""
import argparse
import http.cookiejar
import importlib.util
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from fabrication_rehearsal import ROLE, Rehearsal  # noqa: E402
from package_fabrication import ADDON, verify  # noqa: E402

LOGIN = 'owner@example.test'
BUILD = """
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import build_clean_runtime as builder
builder.extract_verified = lambda archive, destination, spec: Path(sys.argv[1])  # Extracted and checked before.
receipt = builder.build_clean_runtime(None, sys.argv[2])
print(len(receipt['includedModules']))
"""


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Tenant:
    """One customer: its own database, files, settings and port."""

    def __init__(self, check, name, port):
        self.check, self.name, self.port = check, name, port
        self.home = check.run.home / name
        self.log = check.run.home / 'logs' / f'package_{name}.log'
        self.log.unlink(missing_ok=True)

    def configure(self):
        self.password = secrets.token_urlsafe(36)
        self.conf = self.home / 'server.conf'
        text = self.check.config.config_text(
            database=self.name, db_user=ROLE, db_password=secrets.token_urlsafe(36), master_password=secrets.token_urlsafe(36),
            addons=self.check.entry.application_addons('serve', self.check.runtime), data_dir=self.home, db_host=str(self.check.run.host),
            db_port=self.check.run.pg_port, http_port=self.port, max_cron_threads=0)
        self.check.config.write_private(self.conf, text + 'smtp_server = 127.0.0.1\nsmtp_port = 1\n')
        self.check.config.write_private(self.home / 'owner', self.password + '\n')

    def command(self, *arguments, module=('-m', 'jakh_erp'), addons='serve'):
        paths = ','.join(map(str, self.check.entry.application_addons(addons, self.check.runtime)))
        return [sys.executable, '-B', *module, '--config', str(self.conf), *(('--addons-path', paths) if module[0] == '-m' else ()), *arguments]

    def execute(self, *arguments, **options):
        with self.log.open('a') as log:
            done = subprocess.run(self.command(*arguments, **options), cwd=self.check.runtime / 'vendor', stdout=log, stderr=log, env=self.check.environment)
        if done.returncode:
            raise RuntimeError(f'{self.name}: {arguments[:1]} failed, see {self.log}')

    def create(self, modules):
        """What the container's ``init`` does: every module in one pass, both languages, then the owner."""
        if self.check.run.exists(self.name) or self.home.exists():
            raise ValueError(f'{self.name} exists already')
        self.home.mkdir(mode=0o700)
        self.check.run.execute(f'CREATE DATABASE {{}} OWNER {ROLE} TEMPLATE template0', self.name)
        self.configure()
        self.execute('-i', ','.join(modules), '--without-demo', '--load-language=en_US,ar_001', '--no-http', '--stop-after-init', addons='init')
        # Without the product defaults: they switch the AI assistant on, which stays off in every local check.
        self.execute('--database', self.name, '--login', LOGIN, '--password-file', str(self.home / 'owner'), '--runtime', str(self.check.runtime),
                     module=(str(self.check.folder / 'scripts/bootstrap_owner.py'),))

    def copy(self, source):
        self.check.run.clone(source.name, self.name, source.home / 'filestore' / source.name)
        self.configure()
        self.password = source.password

    def switch_on(self):
        self.execute('-i', ADDON, '--no-http', '--stop-after-init')

    def rows(self, query):
        with self.check.run.connect(self.name) as connection, connection.cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchall()

    def installed(self):
        return {row[0] for row in self.rows("SELECT name FROM ir_module_module WHERE state='installed'")}

    def business(self):
        """Every business table with its row count and content, over the columns that exist in the standard edition."""
        columns = {}
        for table, column in self.rows("""SELECT c.table_name, c.column_name FROM information_schema.columns c JOIN information_schema.tables t
                USING (table_schema, table_name) WHERE c.table_schema='public' AND t.table_type='BASE TABLE' ORDER BY 1, 2"""):
            if re.match(r'(account_move|account_payment|account_analytic_line|project_|stock_move|stock_quant|purchase_order|sale_order|res_partner|'
                        r'product_template|product_product|hr_employee|jakh_)', table) and column not in ('write_date', 'write_uid'):
                columns.setdefault(table, []).append(column)
        return columns

    def content(self, columns):
        found = {}
        for table, names in columns.items():
            listed = ', '.join(f'"{name}"' for name in names)
            found[table] = self.rows(f'SELECT count(*), md5(COALESCE(string_agg(md5(ROW({listed})::text), \'\' ORDER BY md5(ROW({listed})::text)), \'\')) FROM "{table}"')[0]
        return found

    def serve(self):
        """Start the web service, sign in as the owner in both languages and open the screens a first visit opens."""
        with self.log.open('a') as log:
            server = subprocess.Popen(self.command(), cwd=self.check.runtime / 'vendor', stdout=log, stderr=log, env=self.check.environment)
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            base = f'http://127.0.0.1:{self.port}'
            for _attempt in range(120):
                try:
                    page = opener.open(base + '/web/login', timeout=30).read().decode()
                    break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError(f'{self.name}: the service stopped, see {self.log}') from None
                    time.sleep(0.5)

            def ask(path, **params):
                request = urllib.request.Request(base + path, json.dumps(dict(jsonrpc='2.0', method='call', params=params)).encode(),
                                                 {'Content-Type': 'application/json'})
                answer = json.loads(opener.open(request, timeout=120).read())
                if 'error' in answer:
                    raise RuntimeError(f"{self.name}: {answer['error']['data']['message'][:300]}")
                return answer['result']

            def call(model, method, *arguments, **context):
                return ask(f'/web/dataset/call_kw/{model}/{method}', model=model, method=method, args=list(arguments),
                           kwargs=dict(context=dict(context)))
            found = {'login page': '/web/login' in page or 'login' in page}
            found['user'] = bool(ask('/web/session/authenticate', db=self.name, login=LOGIN, password=self.password)['uid'])
            labels = {}
            for lang in ('en_US', 'ar_001'):
                choices = call('jakh.dashboard', 'get_data', lang=lang)['role_choices']
                labels[lang] = {row['family']: row['label'] for row in choices}
            found['workshop dashboard'] = [labels[lang].get('production') for lang in labels]
            found['roles'] = len(labels['en_US'])
            menus = call('ir.ui.menu', 'load_menus', False)
            found['fabrication menus'] = sum(1 for row in menus.values() if (row.get('xmlid') or '').startswith(ADDON + '.'))
            shell = opener.open(base + '/odoo', timeout=120).read().decode()
            assets = re.findall(r'(?:href|src)="(/web/assets/[^"]+)"', shell)
            found['assets'] = sum(bool(opener.open(base + path.replace('&amp;', '&'), timeout=240).read()) for path in assets)
            return found
        finally:
            server.terminate()
            server.wait(timeout=60)


class Check:
    def __init__(self, package, source, home):
        self.run = Rehearsal(home, 'none', 0)
        self.folder = self.run.home / 'package_check'
        if self.folder.exists():
            raise ValueError(f'Remove the earlier {self.folder} first')
        self.folder.mkdir(mode=0o700)
        with tarfile.open(package) as bundle:
            bundle.extractall(self.folder, filter='data')
        [self.folder] = self.folder.iterdir()
        self.about = json.loads((self.folder / 'PACKAGE.json').read_text())
        self.files = verify(self.folder)
        self.runtime = self.folder.parent / 'runtime'
        subprocess.run([sys.executable, '-B', '-c', BUILD, str(Path(source).resolve(strict=True)), str(self.runtime)], cwd=self.folder, check=True)
        self.config = load('package_config', self.folder / 'scripts/runtime_config.py')
        self.entry = load('package_entry', self.folder / 'deploy/container_entrypoint.py')
        clean = {key: value for key, value in os.environ.items() if not key.startswith(('ODOO', 'PYTHON', 'JAKH_SOURCE', 'JAKH_NATIVE'))}
        self.environment = dict(clean, PYTHONPATH=str(self.runtime / 'vendor'), PYTHONDONTWRITEBYTECODE='1', HOME=str(self.folder.parent))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('package', type=Path)
    parser.add_argument('source', type=Path)
    parser.add_argument('--home', type=Path, required=True)
    args = parser.parse_args()
    began = time.monotonic()
    check = Check(args.package, args.source, args.home)
    print(json.dumps({'files': check.files, 'version': check.about['version'], 'built': round(time.monotonic() - began)}), flush=True)
    modules = check.entry.initialization_modules(check.runtime)
    assert modules == check.about['modules'], 'The runtime differs from the package inventory'
    standard = sorted(set(modules) - set(check.about['addedToStandard']))
    new, plain, later = (Tenant(check, 'mfg_run_' + name, port) for name, port in (('pack', 19951), ('plain', 19952), ('opt', 19953)))
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda row: row[0].create(row[1]), ((new, modules), (plain, standard))))
    print(json.dumps({'installed': round(time.monotonic() - began)}), flush=True)
    assert new.installed() == set(modules), sorted(new.installed() ^ set(modules))
    assert plain.installed() == set(standard), sorted(plain.installed() ^ set(standard))
    left = plain.rows("SELECT count(*) FROM information_schema.tables WHERE table_name ~ '^(jakh_fabrication|mrp_)'")[0][0]
    assert left == 0, 'The standard customer contains fabrication tables'
    later.copy(plain)
    columns = plain.business()
    before = later.content(columns)
    later.switch_on()
    after = later.content(columns)
    changed = sorted(table for table in columns if before[table] != after[table])
    assert later.installed() == set(modules), sorted(later.installed() ^ set(modules))
    assert plain.content(columns) == before, 'The neighbour changed'
    for tenant in (new, plain, later):
        found = tenant.serve()
        text = tenant.log.read_text(errors='replace')
        problems = [line for line in text.splitlines() if re.match(r'\S+ \S+ \d+ (ERROR|CRITICAL) ', line)]
        print(json.dumps({'tenant': tenant.name, 'modules': len(tenant.installed()), **found, 'errors': problems[:5]}, ensure_ascii=False), flush=True)
        extended = tenant is not plain
        assert not problems and found['user'] and found['assets'] and bool(found['fabrication menus']) == extended
        assert found['workshop dashboard'] == (['Fabrication workshop', 'ورشة التصنيع'] if extended else [None, None])
    print(json.dumps({'tables compared': len(columns), 'tables that gained content when switched on': changed, 'seconds': round(time.monotonic() - began), 'passed': True}))


if __name__ == '__main__':
    main()
