"""Refuse live cutover with missing/stale acceptance and refuse a changed DB target."""
import ast,types,unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import Mock,patch
SOURCE=Path(__file__).resolve().parents[1]/'deploy/release/cutover_existing_r47.py'
class Held(RuntimeError):pass
def require(value,reason):
 if not value:raise Held(reason)
class Gates(unittest.TestCase):
 def setUp(self):
  tree=ast.parse(SOURCE.read_text());selected=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('preflight','sql_for')],type_ignores=[])
  self.cloud=Mock();self.db=Mock(return_value={'Id':'original-db'})
  self.ns={'require':require,'os':types.SimpleNamespace(geteuid=lambda:0),'socket':types.SimpleNamespace(gethostname=lambda:'expected-host'),'HOST':'expected-host','datetime':types.SimpleNamespace(now=lambda _:types.SimpleNamespace(hour=10)),'timezone':timezone,'REHEARSAL':Path('/synthetic-only'),'SOURCE':'accepted-source','m':types.SimpleNamespace(inspect=self.db,output=self.cloud)}
  exec(compile(selected,str(SOURCE),'exec'),self.ns)
  self.good={'passed':True,'production_wps_pending':True,'actual_normal_image':'image-a','matched_R43_rollback_R47_recovery':True}
  self.browser={'passed':True,'image':'image-a','source_commit':'accepted-source'}
 def execute(self,acceptance=None,browser=None):
  self.ns['read']=lambda p:(acceptance or self.good) if p.name=='acceptance-result.json' else (browser or self.browser)
  return self.ns['preflight']()
 def test_refuses_wrong_host_before_reading_acceptance(self):
  self.ns['socket']=types.SimpleNamespace(gethostname=lambda:'wrong-host')
  with self.assertRaisesRegex(Held,'existing_host_root_required'):self.execute()
  self.db.assert_not_called();self.cloud.assert_not_called()
 def test_refuses_incomplete_rehearsal(self):
  with self.assertRaisesRegex(Held,'final_rehearsal_and_browser_required'):self.execute(acceptance={**self.good,'passed':False})
  self.db.assert_not_called()
 def test_refuses_unreviewed_browser(self):
  with self.assertRaisesRegex(Held,'final_rehearsal_and_browser_required'):self.execute(browser={**self.browser,'passed':False})
  self.db.assert_not_called()
 def test_refuses_browser_for_another_image(self):
  with self.assertRaisesRegex(Held,'final_rehearsal_and_browser_required'):self.execute(browser={**self.browser,'image':'another-image'})
  self.db.assert_not_called()
 def test_refuses_missing_matched_rollback(self):
  with self.assertRaisesRegex(Held,'exact_R47_evidence_required'):self.execute(acceptance={**self.good,'matched_R43_rollback_R47_recovery':False})
  self.db.assert_not_called()
 def test_refuses_browser_for_another_source(self):
  with self.assertRaisesRegex(Held,'exact_R47_evidence_required'):self.execute(browser={**self.browser,'source_commit':'another-source'})
  self.db.assert_not_called()
 def test_refuses_enabled_production_wps(self):
  with self.assertRaisesRegex(Held,'final_rehearsal_and_browser_required'):self.execute(acceptance={**self.good,'production_wps_pending':False})
  self.db.assert_not_called()
 def test_refuses_changed_database_container(self):
  with self.assertRaisesRegex(Held,'live_sql_scope_changed'):self.ns['sql_for']({'db_container':'fixed-db'},'other-db','postgres','SELECT 1')
  self.cloud.assert_not_called()
 def test_refuses_other_database(self):
  with self.assertRaisesRegex(Held,'live_sql_scope_changed'):self.ns['sql_for']({'db_container':'fixed-db'},'original-db','postgres','SELECT 1','unrelated-database')
  self.cloud.assert_not_called()
class CutoverHTTP(unittest.TestCase):
 def setUp(self):
  tree=ast.parse(SOURCE.read_text())
  selected=ast.Module(body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.FunctionDef) and n.name in ('http','wait','gateway_port')],type_ignores=[])
  self.connection=Mock();self.response=Mock(status=200);self.response.read.return_value=b'<main class="jakh-login-shell"></main>'
  self.connection.getresponse.return_value=self.response
  self.factory=Mock(return_value=self.connection);self.inspect=Mock(return_value={'NetworkSettings':{'Ports':{'8080/tcp':[{'HostIp':'127.0.0.1','HostPort':'8810'}]}}})
  self.ns={'m':types.SimpleNamespace(Stop=Held,inspect=self.inspect),'require':require}
  # Execute the production imports and helper definitions together. This catches
  # a helper shadowing its imported HTTP module, including during rollback.
  with patch('http.client.HTTPConnection',self.factory):exec(compile(selected,str(SOURCE),'exec'),self.ns)
 def test_live_and_recovery_http_checks_use_the_real_import_binding(self):
  for port in (28249,8810):
   status,body=self.ns['http'](port)
   self.assertEqual(status,200);self.assertIn('jakh-login-shell',body)
   self.factory.assert_called_with('127.0.0.1',port,timeout=180)
  self.connection.request.assert_called_with('GET','/web/login',headers={'Host':'demo.jakh.net'})
  self.assertEqual(self.connection.close.call_count,2)
 def test_http_connection_closes_when_request_fails(self):
  self.connection.request.side_effect=OSError('synthetic connection failure')
  with self.assertRaises(OSError):self.ns['http'](8911)
  self.connection.close.assert_called_once()
 def test_startup_wait_retries_an_unready_response(self):
  self.connection.getresponse.side_effect=[Mock(status=503,read=lambda:b'not ready'),self.response]
  with patch.object(self.ns['time'],'sleep') as sleep:self.ns['wait'](8911)
  self.assertEqual(self.factory.call_count,2);sleep.assert_called_once_with(2)
 def test_discovers_actual_existing_gateway_port(self):
  self.assertEqual(self.ns['gateway_port']({'gateway':'original-gateway'}),8810)
  self.inspect.assert_called_once_with('original-gateway')
 def test_refuses_public_gateway_binding(self):
  self.inspect.return_value['NetworkSettings']['Ports']['8080/tcp'][0]['HostIp']='0.0.0.0'
  with self.assertRaisesRegex(Held,'single_loopback'):self.ns['gateway_port']({'gateway':'original-gateway'})
 def test_refuses_ambiguous_gateway_bindings(self):
  ports=self.inspect.return_value['NetworkSettings']['Ports']['8080/tcp'];ports.append(dict(ports[0]))
  with self.assertRaisesRegex(Held,'single_loopback'):self.ns['gateway_port']({'gateway':'original-gateway'})
class ServiceIdentity(unittest.TestCase):
 def setUp(self):
  tree=ast.parse(SOURCE.read_text());selected=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='immutable_services'],type_ignores=[])
  self.before={'original-ERP':{'id':'ERP-id','image':'R43','started':'before','running':True},'unrelated':{'id':'other-id','image':'other','started':'unchanged','running':True}}
  self.current={k:dict(v) for k,v in self.before.items()};self.current['original-ERP']['started']='after-authorized-rollback'
  self.ns={'read':lambda _:self.before,'REHEARSAL':Path('/synthetic'),'OLD':'original-ERP','require':require,'m':types.SimpleNamespace(inspect=lambda name:self.current[name],ident=lambda value:value)}
  exec(compile(selected,str(SOURCE),'exec'),self.ns)
 def test_accepts_controlled_restart_of_same_original_ERP(self):self.ns['immutable_services']()
 def test_refuses_replaced_original_ERP(self):
  self.current['original-ERP']['id']='replacement'
  with self.assertRaisesRegex(Held,'identity_changed'):self.ns['immutable_services'](True)
 def test_refuses_restart_of_unrelated_service(self):
  self.current['unrelated']['started']='unexpected-restart'
  with self.assertRaisesRegex(Held,'unrelated_service_changed'):self.ns['immutable_services'](True)
 def test_only_allows_stopped_original_ERP_during_cutover(self):
  self.current['original-ERP']['running']=False
  with self.assertRaisesRegex(Held,'not_running'):self.ns['immutable_services']()
  self.ns['immutable_services'](True)
if __name__=='__main__':unittest.main()
