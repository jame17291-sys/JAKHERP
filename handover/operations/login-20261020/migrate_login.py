"""Targeted login-view migration on a stopped isolated clone.

A failure after native Registry startup rejects this clone. In particular,
post-commit verification failures do not undo the committed view or sequence;
the controller must quarantine the clone and must never retry/adopt/promote it.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
from copy import deepcopy
import re
from lxml import etree
from babel.messages.pofile import read_po
import psycopg2
from psycopg2 import sql

CONTROL=Path('/run/control')
spec=importlib.util.spec_from_file_location('login_guard',CONTROL/'promoted_launcher.py')
guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
facts=json.loads(guard.plain(CONTROL/'facts.json',private=True))
guard.validate_facts(facts);guard.guard(facts,CONTROL/'clone.conf')
import jakh_erp.init
from jakh_erp import api,SUPERUSER_ID
from jakh_erp.tools import config
from jakh_erp.modules.registry import Registry
config.parse_config(['-c',str(CONTROL/'clone.conf'),'--no-http','--max-cron-threads','0'])

IDENT=re.compile(r'[a-z_][a-z0-9_]{0,62}')
MAX_TABLES=1000
MAX_TABLE_ROWS=1000000
MAX_TOTAL_ROWS=2000000
VIEW_MUTABLE=('arch_db','arch_prev','write_uid','write_date')


def require(condition,message):
    if not condition:
        raise RuntimeError(message)


def architecture(data):
    nodes=etree.fromstring(data).xpath("./template[@id='login_brand']")
    require(len(nodes)==1,'Exactly one source login template is required')
    node=deepcopy(nodes[0])
    require(node.attrib.get('inherit_id')=='web.login_layout','Source login parent differs')
    node.tag='data';node.attrib.pop('id');node.attrib.pop('inherit_id')
    return etree.tostring(node,encoding='unicode')


def meaningful(text):
    return text if text and text.strip() else ''


def shape(node):
    # Ignore indentation only; preserve every nonblank text/tail character.
    return (node.tag,sorted(node.attrib.items()),meaningful(node.text),
            [shape(c) for c in node if isinstance(c.tag,str)],meaningful(node.tail))


TERMS=['JAKH ERP platform overview','PROJECT COMMAND CENTRE',
'Build with<br/><span>greater</span> control.',
'Plan, deliver and manage construction work with one connected platform for commercial, quality and site teams.',
'<strong>Projects</strong><span>Plan and track progress</span>',
'<strong>Costs</strong><span>Control budgets and forecast</span>',
'<strong>Quality &amp; HSE</strong><span>Deliver work with confidence</span>',
'<span class="jakh-login-footer">JAKH Contracting Platform</span>']
with open('/opt/jakh-runtime/addons/jakh_branding/i18n/ar.po','rb') as po:
    catalog=read_po(po)
require(all(catalog.get(term) is not None for term in TERMS),'Arabic source terms are missing')
translations={term:catalog.get(term).string for term in TERMS}
require(len(translations)==8 and all(isinstance(s,str) and s for s in translations.values()),
        'Eight nonempty source-bound Arabic translations are required')
new_arch=architecture(Path('/opt/jakh-runtime/addons/jakh_branding/views/branding_templates.xml').read_bytes())
old_arch=architecture((CONTROL/'parent-template.xml').read_bytes())

# Semantic schema fingerprints avoid physical OIDs/storage counters. All SQL is
# fixed SELECT-only source; customer values are hashed inside PostgreSQL.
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


# Independent SELECT-only baseline exists before native Registry startup. Never
# log credential values, raw company rows, view translations or private config.
connection=psycopg2.connect(host=config['db_host'],port=config['db_port'],
    dbname=facts['database'],user=facts['db_role'],password=config['db_password'],
    connect_timeout=10,options='-c statement_timeout=120000')
try:
    connection.set_session(readonly=True,autocommit=False,isolation_level='REPEATABLE READ')
    with connection.cursor() as baseline_cr:
        stable_session(baseline_cr)
        baseline_cr.execute('SELECT current_database(),current_user,host(inet_server_addr())')
        require(baseline_cr.fetchone()==(facts['database'],facts['db_role'],facts['db_ip']),
                'Independent baseline endpoint identity differs')
        baseline_cr.execute("SELECT model,res_id FROM public.ir_model_data WHERE module='jakh_branding' AND name='login_brand'")
        identities=baseline_cr.fetchall()
        require(len(identities)==1 and identities[0][0]=='ir.ui.view' and identities[0][1]>0,
                'Exact existing source login XML identity is required')
        view_id=identities[0][1]
        original_view=view_row(baseline_cr,view_id)
        baseline=snapshot(baseline_cr,view_id)
        baseline_cr.execute("SELECT n.nspname,c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE c.oid=pg_get_serial_sequence('public.orm_signaling_templates','id')::regclass")
        seq_rows=baseline_cr.fetchall()
        require(len(seq_rows)==1 and seq_rows[0][0]=='public','Native public templates serial sequence is required')
        signal_sequence=seq_rows[0][1]
        require(signal_sequence in baseline['sequences'],'Template serial sequence missing from baseline')
        signal_state=baseline['sequences'][signal_sequence]
        require(signal_state['increment']==1 and signal_state['cache']==1 and not signal_state['cycle'],
                'Only increment-one uncached noncycling native template signaling is accepted')
        signal_next=signal_state['last_value']+(1 if signal_state['is_called'] else 0)
        baseline_cr.execute('SELECT coalesce(max(id),0) FROM public.orm_signaling_templates')
        require(baseline_cr.fetchone()[0]<signal_next<=signal_state['maximum'],
                'Native template serial high-water is inconsistent with retained signals')
finally:
    connection.rollback();connection.close()

committed=False
try:
    registry=Registry(facts['database'])
    with registry.cursor() as cr:
        stable_session(cr)
        env=api.Environment(cr,SUPERUSER_ID,{'lang':'en_US'})
        view=env.ref('jakh_branding.login_brand')
        require(view.id==view_id and view.get_external_id()[view.id]=='jakh_branding.login_brand',
                'Retained native login identity differs')
        require(view.key=='jakh_branding.login_brand' and view.type=='qweb' and view.mode=='extension' and view.active,
                'Retained native login metadata differs')
        require(view.inherit_id==env.ref('web.login_layout'),'Retained native login parent differs')
        require(env['ir.ui.view.custom'].search_count([('ref_id','=',view.id)])==0,
                'Existing native view customizations must be preserved; migration refused')
        require(env['res.lang'].search_count([('code','=','ar_001'),('active','=',True)])==1,
                'Previously active Arabic language is required')
        require(shape(etree.fromstring(view.arch_db))==shape(etree.fromstring(old_arch)),
                'Login view source preimage differs')
        env.flush_all()
        require(view_row(cr,view_id)==original_view and snapshot(cr,view_id)==baseline,
                'Native registry startup changed the independent baseline; clone rejected before migration')
        previous=view.arch_db
        cr.execute("SELECT transaction_timestamp() AT TIME ZONE 'UTC'");signal_time=cr.fetchone()[0]
        view.write({'arch_db':new_arch})
        extracted,_=view.get_field_translations('arch_db',['ar_001'])
        require(set(translations)<={row['source'] for row in extracted},'Native Arabic source terms differ')
        view.update_field_translations('arch_db',{'ar_001':translations},source_lang='en_US')
        view.with_context(lang='en_US')._check_xml();view.with_context(lang='ar_001')._check_xml()
        extracted,_=view.get_field_translations('arch_db',['ar_001'])
        observed={row['source']:row['value'] for row in extracted if row['lang']=='ar_001'}
        require(all(observed.get(k)==v for k,v in translations.items()),'Arabic term acceptance failed')
        require(shape(etree.fromstring(view.arch_db))==shape(etree.fromstring(new_arch)),
                'Stored English login architecture differs from selected source')
        require(view.arch_prev==previous,'Native previous login architecture was not preserved')
        env.flush_all()
        require(snapshot(cr,view_id)==baseline,'Pre-commit table/catalog/sequence preservation check failed')
        cr.commit();committed=True
        stable_session(cr)
        cr.execute('SELECT id,date FROM public.orm_signaling_templates WHERE id=%s',[signal_next])
        require(cr.fetchall()==[(signal_next,signal_time)],'Exact native template signal append differs')
        cr.execute('SELECT count(*) FROM public.orm_signaling_templates')
        require(cr.fetchone()[0]==baseline['tables']['orm_signaling_templates'][0]+1,
                'Native template signaling append count differs')
        expected=deepcopy(baseline)
        expected['sequences'][signal_sequence]['last_value']=signal_next
        expected['sequences'][signal_sequence]['is_called']=True
        require(snapshot(cr,view_id,omit_signal_id=signal_next)==expected,
                'Post-commit table/catalog/sequence preservation check failed; clone must be quarantined')
        digest=hashlib.sha256(json.dumps(baseline,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        print('LOGIN_VIEW_MIGRATION_VERIFIED '+json.dumps({'view_id':view.id,'arabic_terms':8,
            'other_tables_preserved':len(baseline['tables'])-1,'catalog_sections_preserved':len(baseline['catalog']),
            'sequences_verified':len(baseline['sequences']),'native_template_signal_appends':1,
            'independent_pre_registry_baseline_sha256':digest,'no_module_defaults_replayed':True}),flush=True)
except BaseException:
    print('LOGIN_VIEW_MIGRATION_REJECTED '+json.dumps({'committed':committed,
        'clone_must_be_quarantined':True,'retry_or_promotion_permitted':False}),flush=True)
    raise
