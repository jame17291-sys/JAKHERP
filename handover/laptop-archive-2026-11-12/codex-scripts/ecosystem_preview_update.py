"""Back up, update and compare original financial rows in the marked local demo."""
from pathlib import Path
import sys, subprocess, json, hashlib, os, socket, configparser, shutil
import psycopg2
from psycopg2 import sql
BASE = Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
ERP = BASE.parent / 'erp'
WORK = Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
sys.path.insert(0, str(BASE / 'scripts'))
import native_staging as s
cfg = s.settings(BASE / 'work/cup'); c = cfg['customers']['a']
assert c['initialized'] and c['httpPort'] == 10330
try:
    with socket.create_connection(('127.0.0.1', 10330), timeout=1):
        raise RuntimeError('Stop the preview before its consistent backup and update')
except ConnectionRefusedError:
    pass
p = configparser.ConfigParser(interpolation=None); p.read(c['config']); opts = p['options']
assert str(ERP / 'addons') in opts['addons_path']
conn = psycopg2.connect(host='127.0.0.1', port=opts['db_port'], user=opts['db_user'],
                       password=opts['db_password'], dbname=c['database'])
with conn.cursor() as cr:
    cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'")
    assert cr.fetchone() == ('True',)
conn.rollback()
backup = WORK / 'ecosystem-preview-backup'
backup.mkdir(mode=0o700, exist_ok=False)
env = s.environment(cfg); env['PGPASSWORD'] = opts['db_password']
subprocess.run([str(Path(cfg['postgres']) / 'bin/pg_dump'), '-h', '127.0.0.1', '-p', opts['db_port'],
                '-U', opts['db_user'], '-Fc', '-f', str(backup / 'database.dump'), c['database']], env=env, check=True)
os.chmod(backup / 'database.dump', 0o600)
filestore = Path(opts['data_dir']) / 'filestore' / c['database']
assert filestore.is_dir() and not filestore.is_symlink()
shutil.copytree(filestore, backup / 'filestore')
for path in (backup / 'filestore').rglob('*'):
    assert not path.is_symlink()
    os.chmod(path, 0o700 if path.is_dir() else 0o600)
def snapshot(columns=None):
    result = {}; definitions = {}
    with conn.cursor() as cr:
        for table in ['jakh_project_control_entry', 'account_move', 'account_move_line']:
            if columns is None:
                cr.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position", [table])
                names = [row[0] for row in cr.fetchall()]
            else:
                names = columns[table]
            definitions[table] = names
            cr.execute(sql.SQL('SELECT {} FROM {} ORDER BY id').format(sql.SQL(',').join(map(sql.Identifier, names)), sql.Identifier(table)))
            rows = cr.fetchall()
            result[table] = {'rows': len(rows), 'sha256': hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()}
    conn.rollback()
    return result, definitions
before, columns = snapshot()
(backup / 'before.json').write_text(json.dumps({'tables': before, 'columns': columns}, indent=2))
os.chmod(backup / 'before.json', 0o600)
s.offline_odoo(cfg, c, ['--addons-path', str(Path(cfg['source']) / 'odoo/addons') + ',' + str(ERP / 'addons'),
    '-i', 'board,hr_expense,survey,account_debit_note,l10n_account_withholding_tax,l10n_sa',
    '-u', 'jakh_core,jakh_operations,jakh_resources,jakh_workflow', '--i18n-overwrite'], 'ecosystem-upgrade-a')
after, _ = snapshot(columns)
assert before == after, 'Original accounting or project-control rows changed; keep preview stopped and investigate'
with conn.cursor() as cr:
    cr.execute("SELECT name FROM ir_module_module WHERE state='installed' ORDER BY name")
    installed = [row[0] for row in cr.fetchall()]
intended = json.loads((ERP / 'deploy/runtime-modules.json').read_text())['installedModules']
assert set(installed) == set(intended), {'missing': sorted(set(intended)-set(installed)), 'extra': sorted(set(installed)-set(intended))}
receipt = {'local_synthetic_only': True, 'backup_database_and_filestore': True,
           'original_financial_rows_unchanged': True, 'tables': after,
           'installed_module_count': len(installed), 'runtime_inventory_matches': True,
           'new_financial_entries': 0}
(WORK / 'ecosystem-preview-integrity.json').write_text(json.dumps(receipt, indent=2) + '\n')
s.update_customer_state(BASE / 'work/cup', 'a', modules=installed)
print(json.dumps(receipt, indent=2))
