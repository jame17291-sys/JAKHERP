"""Refuse live cutover with missing/stale acceptance and refuse a changed DB target."""
import ast,types,unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import Mock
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
if __name__=='__main__':unittest.main()
