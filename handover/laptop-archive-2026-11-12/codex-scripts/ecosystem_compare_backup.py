"""Restore the backup to a separate disposable verification database and compare."""
from pathlib import Path
import sys, json, os, subprocess, configparser, hashlib
import psycopg2
from psycopg2 import sql
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work'); BACKUP=WORK/'ecosystem-preview-backup'
sys.path.insert(0,str(BASE/'scripts')); import native_staging as s
cfg=s.settings(BASE/'work/cup');c=cfg['customers']['a']
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
kw=dict(host='127.0.0.1',port=o['db_port'],user=o['db_user'],password=o['db_password'])
temp='jakh_ecosystem_backup_verify'
conn=psycopg2.connect(**kw,dbname=c['database']); conn.autocommit=True
admin=psycopg2.connect(host=kw['host'],port=kw['port'],user='jakh_staging_cluster',password=(Path(cfg['root'])/'secrets/cluster').read_text().strip(),dbname='postgres');admin.autocommit=True
with admin.cursor() as cr:
    cr.execute('SELECT 1 FROM pg_database WHERE datname=%s',[temp])
    exists=bool(cr.fetchone())
    if not exists:
        cr.execute(sql.SQL('CREATE DATABASE {} OWNER {} TEMPLATE template0').format(sql.Identifier(temp),sql.Identifier(kw['user'])))
        cr.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(temp)))
admin.close()
env=s.environment(cfg);env['PGPASSWORD']=o['db_password']
if not exists:
    subprocess.run([str(Path(cfg['postgres'])/'bin/pg_restore'),'-h','127.0.0.1','-p',o['db_port'],'-U',o['db_user'],
        '--no-owner','--no-acl','--exit-on-error','-d',temp,str(BACKUP/'database.dump')],env=env,check=True)
old=psycopg2.connect(**kw,dbname=temp)
columns=json.loads((BACKUP/'before.json').read_text())['columns']
differences={}
verified={}
for table,names in columns.items():
    def read(db):
        with db.cursor() as cr:
            cr.execute(sql.SQL('SELECT {} FROM {} ORDER BY id').format(sql.SQL(',').join(map(sql.Identifier,names)),sql.Identifier(table)))
            rows=cr.fetchall();ix=names.index('id');return {row[ix]:dict(zip(names,row)) for row in rows}
    before=read(old);after=read(conn);fields={};ids=[]
    for key,row in before.items():
        if key not in after:ids.append(key);continue
        for name,value in row.items():
            if after[key][name]!=value:fields[name]=fields.get(name,0)+1;ids.append(key)
    differences[table]={'before_rows':len(before),'after_rows':len(after),'new_rows':sorted(after.keys()-before.keys()),
        'changed_ids':sorted(set(ids)),'changed_field_counts':fields}
    permitted={'write_uid','write_date'} if table=='account_move' else set()
    assert not (set(fields)-permitted), 'A business field changed: '+table
    assert before.keys()==after.keys(), 'Accounting/ledger row set changed'
    original_values=[{k:v for k,v in row.items() if k not in permitted} for row in before.values()]
    current_values=[{k:v for k,v in row.items() if k not in permitted} for row in after.values()]
    assert original_values==current_values
    verified[table]={'rows':len(before),'business_values_unchanged':True,
        'business_sha256':hashlib.sha256(json.dumps(current_values,sort_keys=True,default=str).encode()).hexdigest(),
        'native_upgrade_audit_metadata_changes':fields}
(WORK/'ecosystem-backup-comparison.json').write_text(json.dumps(differences,indent=2)+'\n')
with conn.cursor() as cr:
    cr.execute("SELECT name FROM ir_module_module WHERE state='installed' ORDER BY name")
    installed=[row[0] for row in cr.fetchall()]
expected=json.loads((BASE.parent/'erp/deploy/runtime-modules.json').read_text())['installedModules']
assert set(installed)==set(expected), {'missing':sorted(set(expected)-set(installed)), 'extra':sorted(set(installed)-set(expected))}
s.update_customer_state(BASE/'work/cup','a',modules=installed)
receipt={'backup_restore_verified':True,'local_synthetic_only':True,'tables':verified,
    'financial_content_and_row_counts_unchanged':True,'native_upgrade_metadata_retained':True,
    'installed_module_count':len(installed),'runtime_inventory_matches':True,'new_financial_entries':0}
(WORK/'ecosystem-preview-integrity.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
