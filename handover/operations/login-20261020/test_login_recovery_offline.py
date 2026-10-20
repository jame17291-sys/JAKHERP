"""Offline control-flow tests; no database, Docker, network or secrets."""
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest

SOURCE=Path(__file__).with_name('login_recovery.py')


def namespace():
    tree=ast.parse(SOURCE.read_text())
    tree.body=[n for n in tree.body if not isinstance(n,ast.If)
               and not (isinstance(n,ast.Import) and any(a.name.startswith('psycopg2') for a in n.names))
               and not (isinstance(n,ast.ImportFrom) and (n.module or '').startswith('psycopg2'))]
    ns={'__name__':'offline_only'}
    exec(compile(tree,str(SOURCE),'exec'),ns)
    return ns


class RecoveryTests(unittest.TestCase):
    def setup_case(self):
        ns=namespace()
        old={'id':42,'key':'jakh_branding.login_brand','name':'Login','type':'qweb',
             'arch_db':{'en_US':'<data>old</data>','ar_001':'<data>قديم</data>'},
             'arch_prev':'prior original architecture','write_uid':2,
             'write_date':'2026-10-19T12:10:09.123456','active':True}
        retained={**deepcopy(old),'arch_db':{'en_US':'<data>new</data>','ar_001':'<data>جديد</data>'},
                  'arch_prev':old['arch_db']['en_US'],'write_uid':1,
                  'write_date':'2026-10-20T14:11:15.987654'}
        facts={'release':'r4','candidate_image_id':'image','source_manifest_sha256':'source',
               'runtime_manifest_sha256':'runtime','config_sha256':'config',
               'database':'erp','db_role':'app','db_ip':'10.64.16.2'}
        args=SimpleNamespace(facts_sha256='f'*64,before_sha256='b'*64,after_sha256='a'*64)
        meta=ns['metadata'](facts,args.facts_sha256,42)
        before={**meta,'view':deepcopy(old),'view_sha256':ns['digest'](ns['canonical'](old))}
        after={**meta,'view':deepcopy(retained),'view_sha256':ns['digest'](ns['canonical'](retained)),
               'before_sha256':args.before_sha256,'bounded_recovery_permitted':True}
        baseline={'tables':{'ir_ui_view':(1,'constant'),'orm_signaling_templates':(4,'old-signals'),
                            'project_cost':(3,'preserved-current-business')},'catalog':{'columns':(10,'same')},
                  'sequences':{'orm_signaling_templates_id_seq':{'increment':1,'cache':1,
                     'cycle':False,'maximum':2147483647,'last_value':6,'is_called':True}}}
        state={'row':deepcopy(retained),'signal':False,'updates':0,'commits':0,'saved':{},'quiet_calls':0}
        class Cursor:
            def __enter__(self):return self
            def __exit__(self,*_):return False
            def execute(self,query,values=None):
                if query.startswith('UPDATE public.ir_ui_view AS t SET'):
                    expected='UPDATE public.ir_ui_view AS t SET arch_db=%s::jsonb,arch_prev=%s,write_uid=%s,write_date=%s::timestamp without time zone WHERE t.id=%s AND to_jsonb(t)=%s::jsonb RETURNING to_jsonb(t)'
                    self_test.assertEqual(query,expected)
                    self_test.assertEqual(values,[old['arch_db'],old['arch_prev'],old['write_uid'],old['write_date'],42,retained])
                    self_test.assertEqual(state['row'],retained)
                    state['updates']+=1;state['row']=deepcopy(old);self.rows=[(deepcopy(old),)]
                elif query=='INSERT INTO public.orm_signaling_templates DEFAULT VALUES RETURNING id,date':
                    self_test.assertFalse(state['signal']);state['signal']=True;self.rows=[(7,'native-date')]
                elif query=='SELECT count(*) FROM public.orm_signaling_templates WHERE id=%s':
                    self.rows=[(1 if state['signal'] and values==[7] else 0,)]
                else:raise AssertionError('Unexpected test query: '+query)
            def fetchall(self):return self.rows
            def fetchone(self):return self.rows[0]
        class Connection:
            def cursor(self):return Cursor()
            def rollback(self):pass
            def commit(self):state['commits']+=1
            def close(self):pass
        self_test=self
        def load(name,expected):
            if name.startswith('before'):
                self.assertEqual(expected,args.before_sha256);return deepcopy(before)
            self.assertEqual(expected,args.after_sha256);return deepcopy(after)
        def snapshot(cr,view_id,omit_signal_id=None):
            self.assertEqual(view_id,42)
            result=deepcopy(baseline)
            if state['signal']:
                result=ns['after_signal'](result,'orm_signaling_templates_id_seq',7)
                if omit_signal_id is None:result['tables']['orm_signaling_templates']=(5,'new-signals')
                else:self.assertEqual(omit_signal_id,7)
            return result
        def quiet(cr):state['quiet_calls']+=1
        def save(name,value):state['saved'][name]=deepcopy(value);return ns['digest'](ns['canonical'](value))
        ns.update(connect=lambda options:Connection(),load=load,snapshot=snapshot,quiet_lock=quiet,
                  identity=lambda cr,facts:42,view_row=lambda cr,view_id:deepcopy(state['row']),
                  stable_session=lambda cr:None,signal_spec=lambda cr,b:('orm_signaling_templates_id_seq',7),
                  save=save,Json=lambda obj:deepcopy(obj))
        return ns,old,retained,facts,args,before,after,baseline,state

    def test_canonical_json_and_nonmutating_expected_signal(self):
        ns=namespace();value={'b':'العربية','a':1}
        self.assertTrue(ns['canonical'](value).endswith(b'\n'))
        self.assertEqual(ns['json'].loads(ns['canonical'](value)),value)
        baseline={'sequences':{'s':{'last_value':5,'is_called':False}}}
        expected=ns['after_signal'](baseline,'s',5)
        self.assertFalse(baseline['sequences']['s']['is_called'])
        self.assertTrue(expected['sequences']['s']['is_called'])

    def test_exact_four_column_restore_preserves_current_business(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        ns['rollback'](facts,{},args)
        self.assertEqual(state['row'],old);self.assertEqual(state['updates'],1)
        self.assertEqual(state['commits'],1);self.assertTrue(state['signal'])
        self.assertEqual(state['quiet_calls'],1)
        self.assertEqual(set(state['saved']),{'rollback-intent.private.json','rollback-result.private.json'})
        self.assertEqual(state['saved']['rollback-result.private.json']['restored_columns'],
                         ['arch_db','arch_prev','write_uid','write_date'])
        self.assertEqual(baseline['tables']['project_cost'],(3,'preserved-current-business'))

    def test_concurrent_login_edit_refused_without_update(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        state['row']['write_date']='2026-10-20T15:01:00'
        with self.assertRaisesRegex(RuntimeError,'Current complete login row differs'):
            ns['rollback'](facts,{},args)
        self.assertEqual(state['updates'],0);self.assertEqual(state['commits'],0)
        self.assertFalse(state['signal'])

    def test_receipt_immutable_mismatch_refused(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        after['view']['name']='Some other editor changed this'
        after['view_sha256']=ns['digest'](ns['canonical'](after['view']))
        with self.assertRaisesRegex(RuntimeError,'Unexpected retained login metadata differs'):
            ns['rollback'](facts,{},args)
        self.assertEqual(state['updates'],0);self.assertFalse(state['signal'])

    def test_endpoint_or_facts_mismatch_refused(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        after['db_ip']='10.64.0.66'
        with self.assertRaisesRegex(RuntimeError,'endpoint/release/facts'):
            ns['rollback'](facts,{},args)
        self.assertEqual(state['updates'],0);self.assertEqual(state['quiet_calls'],0)

    def test_already_original_needs_no_signal(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        after['view']=deepcopy(old);after['view_sha256']=before['view_sha256'];state['row']=deepcopy(old)
        ns['rollback'](facts,{},args)
        self.assertEqual(state['updates'],0);self.assertEqual(state['commits'],0)
        self.assertFalse(state['signal']);self.assertFalse(state['saved'])

    def test_other_row_change_before_signal_refuses_commit(self):
        ns,old,retained,facts,args,before,after,baseline,state=self.setup_case()
        original_snapshot=ns['snapshot'];calls=0
        def changed_snapshot(*a,**kw):
            nonlocal calls
            calls+=1;value=original_snapshot(*a,**kw)
            if calls>1:value['tables']['project_cost']=(3,'unexpected-change')
            return value
        ns['snapshot']=changed_snapshot
        with self.assertRaisesRegex(RuntimeError,'another row/catalog/sequence before signal'):
            ns['rollback'](facts,{},args)
        self.assertEqual(state['commits'],0);self.assertFalse(state['signal'])


if __name__=='__main__':unittest.main()
