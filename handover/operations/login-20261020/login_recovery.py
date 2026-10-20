"""Bounded login migration capture and row-only recovery.

Run as UID/GID101 in the pinned R4 image with the reviewed guard/config/facts,
worker and a dedicated mode0700 UID101 recovery directory mounted. The host
operator must stop every app/cron worker for this database before either action.
No original business database is replaced, and no native Registry is opened by
recovery. Receipts contain private view/configuration identity and never leave
this VM. Never print receipt bodies or private native exceptions.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import stat
import sys
import psycopg2
from psycopg2 import sql
from psycopg2.extras import Json

CONTROL=Path('/run/control')
RECOVERY=CONTROL/'recovery'
SHA=re.compile(r'[0-9a-f]{64}')


IDENT=re.compile(r'[a-z_][a-z0-9_]{0,62}')

MAX_TABLES=1000

MAX_TABLE_ROWS=1000000

MAX_TOTAL_ROWS=2000000

VIEW_MUTABLE=('arch_db','arch_prev','write_uid','write_date')

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

SCHEMA={
 'columns':"SELECT table_name,ordinal_position,column_name,column_default,is_nullable,data_type,character_maximum_length,numeric_precision,numeric_scale,datetime_precision,udt_schema,udt_name,collation_schema,collation_name,is_identity,identity_generation,identity_start,identity_increment,identity_maximum,identity_minimum,identity_cycle,is_generated,generation_expression FROM information_schema.columns WHERE table_schema='public'",
 'relations':"SELECT c.relname,c.relkind,pg_get_userbyid(c.relowner) AS owner,c.relpersistence,c.relrowsecurity,c.relforcerowsecurity,c.relreplident,c.reloptions,c.relacl,pg_get_partkeydef(c.oid) AS partition_key,pg_get_expr(c.relpartbound,c.oid) AS partition_bound FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')",
 'constraints':"SELECT c.relname AS table_name,k.conname,k.contype,k.condeferrable,k.condeferred,k.convalidated,pg_get_constraintdef(k.oid,true) AS definition FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'",
 'indexes':"SELECT c.relname AS table_name,i.relname AS index_name,pg_get_indexdef(i.oid) AS definition,x.indisvalid,x.indisready,x.indisreplident FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class c ON c.oid=x.indrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'",
 'views':"SELECT c.relname,c.relkind,pg_get_viewdef(c.oid,true) AS definition FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('v','m')",
 'triggers':"SELECT c.relname AS table_name,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid,true) AS definition FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal",
 'functions':"SELECT p.proname,pg_get_function_identity_arguments(p.oid) AS arguments,pg_get_userbyid(p.proowner) AS owner,p.proacl,pg_get_functiondef(p.oid) AS definition FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' AND p.prokind IN ('f','p','w')",
 'policies':"SELECT c.relname AS table_name,p.polname,p.polcmd,p.polpermissive,ARRAY(SELECT pg_get_userbyid(r) FROM unnest(p.polroles) r ORDER BY pg_get_userbyid(r)) AS roles,pg_get_expr(p.polqual,p.polrelid) AS qualifier,pg_get_expr(p.polwithcheck,p.polrelid) AS checker FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'",
 'types':"SELECT t.typname,t.typtype,t.typnotnull,t.typdefault,pg_get_userbyid(t.typowner) AS owner,format_type(t.typbasetype,t.typtypmod) AS base_type,ARRAY(SELECT e.enumlabel FROM pg_enum e WHERE e.enumtypid=t.oid ORDER BY e.enumsortorder) AS enum_labels FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname='public' AND t.typtype IN ('d','e')",
 'sequence_definitions':"SELECT sequencename,sequenceowner,data_type,start_value,min_value,max_value,increment_by,cycle,cache_size FROM pg_sequences WHERE schemaname='public'",
 'schema':"SELECT nspname,pg_get_userbyid(nspowner) AS owner,nspacl FROM pg_namespace WHERE nspname='public'",
 'extensions':"SELECT extname,pg_get_userbyid(extowner) AS owner,extnamespace::regnamespace::text AS namespace,extrelocatable,extversion,extconfig,extcondition FROM pg_extension",
}

def stable_session(cr):
    cr.execute("SET LOCAL TimeZone='UTC'; SET LOCAL DateStyle='ISO,YMD'; "
               "SET LOCAL IntervalStyle='iso_8601'; SET LOCAL extra_float_digits=3; "
               "SET LOCAL search_path=pg_catalog,public")

def select_digest(cr,select):
    cr.execute(sql.SQL("SELECT count(*),encode(sha256(convert_to("
        "coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex') FROM ("
        "SELECT encode(sha256(convert_to(row_to_json(r)::text,'UTF8')),'hex') AS h "
        "FROM ({}) r) hashes").format(sql.SQL(select)))
    return cr.fetchone()

def row_digest(cr,name,view_id,omit_signal_id=None):
    require(bool(IDENT.fullmatch(name)),'Unexpected public relation identifier')
    value=sql.SQL('to_jsonb(t)')
    if name=='ir_ui_view':
        value=sql.SQL("CASE WHEN t.id={} THEN to_jsonb(t)-{}::text[] ELSE to_jsonb(t) END").format(
            sql.Literal(view_id),sql.Literal(list(VIEW_MUTABLE)))
    where=sql.SQL('')
    if name=='orm_signaling_templates' and omit_signal_id is not None:
        where=sql.SQL('WHERE t.id<>{}').format(sql.Literal(omit_signal_id))
    cr.execute(sql.SQL("SELECT count(*),encode(sha256(convert_to("
        "coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex') FROM ("
        "SELECT encode(sha256(convert_to(({})::text,'UTF8')),'hex') AS h "
        "FROM {} AS t {}) hashes").format(value,sql.Identifier('public',name),where))
    return cr.fetchone()

def snapshot(cr,view_id,omit_signal_id=None):
    cr.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
               "WHERE n.nspname='public' AND c.relkind IN ('r','p') ORDER BY c.relname")
    tables=[v[0] for v in cr.fetchall()]
    require(0<len(tables)<=MAX_TABLES and len(tables)==len(set(tables)),
            'Public relation inventory exceeds reviewed bounds')
    require('ir_ui_view' in tables and 'orm_signaling_templates' in tables,
            'Expected native view/signaling tables are missing')
    counts={};total=0
    for name in tables:
        require(bool(IDENT.fullmatch(name)),'Unexpected public table identifier')
        cr.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier('public',name)))
        count=cr.fetchone()[0];total+=count
        require(0<=count<=MAX_TABLE_ROWS and total<=MAX_TOTAL_ROWS,'Public row inventory exceeds reviewed bounds')
        counts[name]=count
    rows={name:row_digest(cr,name,view_id,omit_signal_id) for name in tables}
    require(all(rows[name][0]==count-(1 if name=='orm_signaling_templates' and omit_signal_id is not None else 0)
                for name,count in counts.items()),'Public rows changed during fingerprinting')
    catalog={name:select_digest(cr,select) for name,select in SCHEMA.items()}
    cr.execute("SELECT c.relname,s.seqincrement,s.seqcache,s.seqcycle,s.seqmax "
               "FROM pg_sequence s JOIN pg_class c ON c.oid=s.seqrelid "
               "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' ORDER BY c.relname")
    specs=cr.fetchall()
    require(len(specs)<=10000 and len({row[0] for row in specs})==len(specs),'Sequence inventory exceeds reviewed bounds')
    sequences={}
    for name,increment,cache,cycle,maximum in specs:
        require(bool(IDENT.fullmatch(name)),'Unexpected public sequence identifier')
        cr.execute(sql.SQL('SELECT last_value,is_called FROM {}').format(sql.Identifier('public',name)))
        last_value,is_called=cr.fetchone()
        sequences[name]={'increment':increment,'cache':cache,'cycle':cycle,'maximum':maximum,
                         'last_value':last_value,'is_called':is_called}
    return {'tables':rows,'catalog':catalog,'sequences':sequences}

def view_row(cr,view_id):
    cr.execute('SELECT to_jsonb(t) FROM public.ir_ui_view t WHERE t.id=%s',[view_id])
    rows=cr.fetchall();require(len(rows)==1,'Exact retained login view row is required')
    return rows[0][0]


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def verify_directory():
    st=RECOVERY.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid==101 and st.st_gid==101
            and stat.S_IMODE(st.st_mode)==0o700,'Dedicated private UID101 recovery directory required')


def save(name,value):
    require(re.fullmatch(r'[a-z-]+\.private\.json',name),'Finite private recovery receipt name required')
    data=canonical(value)
    fd=os.open(RECOVERY/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
    with os.fdopen(fd,'wb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    directory_fd=os.open(RECOVERY,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    return digest(data)


def load(name,expected):
    require(bool(SHA.fullmatch(expected)),'Exact recovery receipt hash required')
    st=(RECOVERY/name).lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid==101 and st.st_gid==101
            and stat.S_IMODE(st.st_mode)==0o400 and st.st_size<=16*1024*1024,
            'Bounded private UID101 recovery receipt required')
    data=(RECOVERY/name).read_bytes()
    require(digest(data)==expected,'Pinned private recovery receipt changed')
    return json.loads(data)


def initialize(expected_facts):
    require(os.getuid()==101 and os.getgid()==101,'Application UID/GID101 required')
    require(bool(SHA.fullmatch(expected_facts)),'Pinned facts hash required')
    verify_directory()
    spec=importlib.util.spec_from_file_location('login_recovery_guard',CONTROL/'promoted_launcher.py')
    guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
    raw=guard.plain(CONTROL/'facts.json',private=True)
    require(digest(raw)==expected_facts,'Pinned launcher facts differ')
    facts=json.loads(raw);guard.validate_facts(facts);guard.guard(facts,CONTROL/'clone.conf')
    options=guard.parse_config(guard.plain(CONTROL/'clone.conf',private=True),facts)
    return facts,options


def connect(options):
    conn=psycopg2.connect(host='db',port=5432,dbname=options['db_name'],
        user=options['db_user'],password=options['db_password'],connect_timeout=10,
        options='-c statement_timeout=120000 -c lock_timeout=5000')
    conn.set_session(isolation_level='REPEATABLE READ',autocommit=False)
    return conn


def quiet_lock(cr):
    # A host stop is required too: locks cannot stop a blocked writer from
    # consuming a sequence before its INSERT acquires the relation lock.
    cr.execute("SELECT pg_stat_clear_snapshot()")
    cr.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
               "AND pid<>pg_backend_pid() AND (backend_type='client backend' OR backend_type IS NULL)")
    require(cr.fetchone()==(0,),'Every application and other database client must be stopped')
    cr.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
               "WHERE n.nspname='public' AND c.relkind IN ('r','p') ORDER BY c.relname")
    names=[r[0] for r in cr.fetchall()]
    require(0<len(names)<=MAX_TABLES and all(IDENT.fullmatch(n) for n in names),
            'Bounded public relation inventory required')
    cr.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(
        sql.SQL(',').join(sql.Identifier('public',name) for name in names)))
    cr.execute("SELECT pg_stat_clear_snapshot()")
    cr.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
               "AND pid<>pg_backend_pid() AND (backend_type='client backend' OR backend_type IS NULL)")
    require(cr.fetchone()==(0,),'A database client appeared while taking recovery locks')


def identity(cr,facts):
    cr.execute('SELECT current_database(),current_user,host(inet_server_addr())')
    require(cr.fetchone()==(facts['database'],facts['db_role'],facts['db_ip']),
            'Exact retained endpoint identity required')
    cr.execute("SELECT model,res_id FROM public.ir_model_data "
               "WHERE module='jakh_branding' AND name='login_brand'")
    values=cr.fetchall()
    require(len(values)==1 and values[0][0]=='ir.ui.view' and values[0][1]>0,
            'Exact retained login XML identity required')
    return values[0][1]


def metadata(facts,facts_sha,view_id):
    return {'schema':1,'release':facts['release'],'candidate_image_id':facts['candidate_image_id'],
            'source_manifest_sha256':facts['source_manifest_sha256'],
            'runtime_manifest_sha256':facts['runtime_manifest_sha256'],
            'config_sha256':facts['config_sha256'],'facts_sha256':facts_sha,
            'database':facts['database'],'db_role':facts['db_role'],'db_ip':facts['db_ip'],
            'view_id':view_id}


def immutable(row):
    return {key:value for key,value in row.items() if key not in VIEW_MUTABLE}


def signal_spec(cr,baseline):
    cr.execute("SELECT n.nspname,c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE c.oid=pg_get_serial_sequence('public.orm_signaling_templates','id')::regclass")
    rows=cr.fetchall();require(len(rows)==1 and rows[0][0]=='public','Public native template serial required')
    name=rows[0][1];require(name in baseline['sequences'],'Native serial absent from snapshot')
    state=baseline['sequences'][name]
    require(state['increment']==1 and state['cache']==1 and not state['cycle'],
            'Native increment-one uncached noncycling template serial required')
    next_value=state['last_value']+(1 if state['is_called'] else 0)
    cr.execute('SELECT coalesce(max(id),0) FROM public.orm_signaling_templates')
    require(cr.fetchone()[0]<next_value<=state['maximum'],'Native template high-water differs')
    return name,next_value


def after_signal(baseline,sequence,signal_id):
    expected=deepcopy(baseline)
    expected['sequences'][sequence]['last_value']=signal_id
    expected['sequences'][sequence]['is_called']=True
    return expected


def capture_and_migrate(facts,options,args):
    require(bool(SHA.fullmatch(args.worker_sha256 or '')),'Exact worker source hash required')
    worker=CONTROL/'migrate_login.py'
    require(digest(worker.read_bytes())==args.worker_sha256,'Reviewed native worker changed')
    require(not any(RECOVERY.iterdir()),'Fresh empty recovery directory required; never retry/adopt an attempt')
    conn=connect(options)
    try:
        with conn.cursor() as cr:
            stable_session(cr);quiet_lock(cr);view_id=identity(cr,facts)
            original=view_row(cr,view_id);before=snapshot(cr,view_id)
            sequence,signal_next=signal_spec(cr,before)
            saved={**metadata(facts,args.facts_sha256,view_id),'worker_sha256':args.worker_sha256,
                   'view':original,'view_sha256':digest(canonical(original)),'snapshot':before,
                   'template_sequence':sequence,'next_template_signal':signal_next}
            before_sha=save('before-migration.private.json',saved)
    finally:
        conn.rollback();conn.close()
    print('LOGIN_RECOVERY_CAPTURED '+json.dumps({'before_sha256':before_sha,'view_id':view_id}),flush=True)
    failure=None
    try:
        runpy.run_path(str(worker),run_name='__main__')
    except BaseException as error:
        failure=type(error).__name__
    finally:
        # Release this process's native idle pool before the independent SQL
        # observation. No serving process may run during this operation.
        db_module=sys.modules.get('jakh_erp.sql_db')
        if db_module is not None:db_module.close_db(facts['database'])
    conn=connect(options)
    try:
        with conn.cursor() as cr:
            stable_session(cr);quiet_lock(cr)
            require(identity(cr,facts)==view_id,'Login identity changed during migration')
            observed=view_row(cr,view_id)
            require(immutable(observed)==immutable(original),'Unexpected login metadata changed; held')
            unchanged=observed==original
            if unchanged:
                require(snapshot(cr,view_id)==before,'Failed migration changed another row/catalog/sequence; held')
                signal_appends=0
            else:
                cr.execute('SELECT count(*) FROM public.orm_signaling_templates WHERE id=%s',[signal_next])
                require(cr.fetchone()==(1,),'Expected migration cache signal absent; held')
                require(snapshot(cr,view_id,omit_signal_id=signal_next)==after_signal(before,sequence,signal_next),
                        'Migration changed another row/catalog/sequence; held')
                signal_appends=1
            record={**metadata(facts,args.facts_sha256,view_id),'before_sha256':before_sha,
                    'view':observed,'view_sha256':digest(canonical(observed)),
                    'worker_completed':failure is None,'worker_failure_type':failure,
                    'native_template_signal_appends':signal_appends,'bounded_recovery_permitted':True}
            after_sha=save('after-migration.private.json',record)
    finally:
        conn.rollback();conn.close()
    print('LOGIN_RECOVERY_AFTER_RECORDED '+json.dumps({'after_sha256':after_sha,
        'worker_completed':failure is None,'bounded_recovery_permitted':True}),flush=True)
    if failure:raise RuntimeError('Native worker failed; application must remain stopped and bounded recovery reviewed')



def capture_recovery_test(facts,options,args):
    # This action exists solely to exercise recovery on the already-migrated
    # private rehearsal. It may never manufacture a production preimage.
    require(facts['db_ip']=='10.64.16.18','Test capture is restricted to the private rehearsal endpoint')
    require(not any(RECOVERY.iterdir()),'Fresh empty test recovery directory required')
    require(bool(SHA.fullmatch(args.source_row_sha256 or '')),'Pinned original source-row hash required')
    source=CONTROL/'source-login-row.private.json';st=source.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid==101 and st.st_gid==101
            and stat.S_IMODE(st.st_mode)==0o400 and st.st_size<=1024*1024,
            'Private bounded UID101 source login row required')
    raw=source.read_bytes();require(digest(raw)==args.source_row_sha256,'Original source-row hash differs')
    row=json.loads(raw)
    require(isinstance(row,dict) and isinstance(row.get('id'),int)
            and row.get('key')=='jakh_branding.login_brand'
            and isinstance(row.get('arch_db'),dict) and isinstance(row['arch_db'].get('en_US'),str),
            'Complete bare original login row JSON required')
    conn=connect(options)
    try:
        with conn.cursor() as cr:
            stable_session(cr);quiet_lock(cr);view_id=identity(cr,facts)
            observed=view_row(cr,view_id)
            require(row['id']==view_id and immutable(row)==immutable(observed),
                    'Source/rehearsal immutable login columns differ')
            require(row!=observed,'Rehearsal must already contain the tested login migration')
            baseline=snapshot(cr,view_id)
            meta=metadata(facts,args.facts_sha256,view_id)
            before={**meta,'view':row,'view_sha256':digest(canonical(row)),
                    'source_row_sha256':args.source_row_sha256,'recovery_test_only':True,
                    'rehearsal_snapshot_sha256':digest(canonical(baseline))}
            before_sha=save('before-migration.private.json',before)
            after={**meta,'view':observed,'view_sha256':digest(canonical(observed)),
                   'before_sha256':before_sha,'bounded_recovery_permitted':True,
                   'recovery_test_only':True,'captured_existing_rehearsal_postmigration':True}
            after_sha=save('after-migration.private.json',after)
    finally:
        conn.rollback();conn.close()
    print('LOGIN_RECOVERY_TEST_CAPTURED '+json.dumps({'before_sha256':before_sha,
        'after_sha256':after_sha,'recovery_test_only':True}),flush=True)


def rollback(facts,options,args):
    original=load('before-migration.private.json',args.before_sha256 or '')
    retained=load('after-migration.private.json',args.after_sha256 or '')
    require(retained.get('before_sha256')==args.before_sha256 and retained.get('bounded_recovery_permitted') is True,
            'Paired bounded recovery receipts required')
    view_id=original['view_id'];expected_meta=metadata(facts,args.facts_sha256,view_id)
    require(all(original.get(k)==v and retained.get(k)==v for k,v in expected_meta.items()),
            'Recovery receipt endpoint/release/facts identity differs')
    require(digest(canonical(original['view']))==original['view_sha256']
            and digest(canonical(retained['view']))==retained['view_sha256'],
            'Stored complete login view digest differs')
    require(immutable(original['view'])==immutable(retained['view']),'Unexpected retained login metadata differs')
    conn=connect(options);committed=False
    try:
        with conn.cursor() as cr:
            stable_session(cr);quiet_lock(cr)
            require(identity(cr,facts)==view_id,'Retained login identity differs')
            require(view_row(cr,view_id)==retained['view'],
                    'Current complete login row differs from postmigration preimage; no rollback allowed')
            baseline=snapshot(cr,view_id)
            if retained['view']==original['view']:
                print('LOGIN_RECOVERY_UNNECESSARY '+json.dumps({'view_already_original':True}),flush=True)
                conn.rollback();return
            sequence,signal_next=signal_spec(cr,baseline)
            intent={**expected_meta,'before_sha256':args.before_sha256,'after_sha256':args.after_sha256,
                    'target_view_sha256':original['view_sha256'],'template_signal_id':signal_next,
                    'current_snapshot_sha256':digest(canonical(baseline))}
            intent_sha=save('rollback-intent.private.json',intent)
            row=original['view']
            cr.execute('UPDATE public.ir_ui_view AS t SET arch_db=%s::jsonb,arch_prev=%s,'
                'write_uid=%s,write_date=%s::timestamp without time zone '
                'WHERE t.id=%s AND to_jsonb(t)=%s::jsonb RETURNING to_jsonb(t)',
                [Json(row['arch_db']),row['arch_prev'],row['write_uid'],row['write_date'],
                 view_id,Json(retained['view'])])
            require(cr.fetchall()==[(row,)],'Exact four-column login restoration failed')
            require(snapshot(cr,view_id)==baseline,'Recovery changed another row/catalog/sequence before signal')
            # Exact storage action used by native Registry._signal_changes(cr,
            # {'templates'}); use DEFAULT VALUES so its SERIAL/default date apply.
            cr.execute('INSERT INTO public.orm_signaling_templates DEFAULT VALUES RETURNING id,date')
            signals=cr.fetchall()
            require(len(signals)==1 and signals[0][0]==signal_next,'Native cache signaling append differs')
            expected=after_signal(baseline,sequence,signal_next)
            require(snapshot(cr,view_id,omit_signal_id=signal_next)==expected,
                    'Recovery changed another row/catalog/sequence after signal')
            conn.commit();committed=True
            stable_session(cr)
            require(view_row(cr,view_id)==row,'Committed login restoration differs')
            require(snapshot(cr,view_id,omit_signal_id=signal_next)==expected,
                    'Postcommit recovery preservation check failed; held')
            result={**intent,'intent_sha256':intent_sha,'committed':True,
                    'restored_columns':list(VIEW_MUTABLE),'other_public_rows_schema_sequences_preserved':True,
                    'native_template_signal_appends':1}
            result_sha=save('rollback-result.private.json',result)
            print('LOGIN_BOUNDED_RECOVERY_VERIFIED '+json.dumps({'result_sha256':result_sha,
                'view_id':view_id,'restored_columns':list(VIEW_MUTABLE),
                'other_public_rows_schema_sequences_preserved':True,'native_template_signal_appends':1}),flush=True)
    except BaseException:
        print('LOGIN_BOUNDED_RECOVERY_HELD '+json.dumps({'committed':committed,
            'automatic_retry_permitted':False}),flush=True)
        raise
    finally:
        conn.rollback();conn.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('migrate','capture-test','rollback'))
    parser.add_argument('--facts-sha256',required=True)
    parser.add_argument('--worker-sha256')
    parser.add_argument('--source-row-sha256')
    parser.add_argument('--before-sha256');parser.add_argument('--after-sha256')
    args=parser.parse_args()
    try:
        facts,options=initialize(args.facts_sha256)
        if args.action=='migrate':capture_and_migrate(facts,options,args)
        elif args.action=='capture-test':capture_recovery_test(facts,options,args)
        else:rollback(facts,options,args)
    except BaseException as error:
        print('LOGIN_RECOVERY_REFUSED '+type(error).__name__+'; private receipts retained',flush=True)
        raise SystemExit(2)


if __name__=='__main__':main()
