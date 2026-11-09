import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('public_readiness',ROOT/'deploy/release/inspect_public_upgrade_readiness.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class TestReadiness(unittest.TestCase):
    def test_container_summary_never_exposes_environment_or_commands(self):
        secret='synthetic-'+'x'*24
        info={'Image':'sha256:'+'a'*64,'State':{'Running':True,'Status':'running'},'Config':{'Env':['SECRET='+secret],'Cmd':['--workers','3','--password',secret]},'HostConfig':{'Memory':1,'NanoCpus':1000000000},'Mounts':[]}
        result=M.container_summary(info)
        self.assertNotIn(secret,str(result));self.assertEqual(result['cli_workers'],'3')
    def test_wrong_host_refused_before_any_command(self):
        with patch.object(M.os,'getuid',return_value=0),patch.object(M.socket,'gethostname',return_value='other'),patch.object(M,'run') as command:
            with self.assertRaises(RuntimeError):M.main()
            command.assert_not_called()
    def test_database_queries_read_only_and_no_customer_tables(self):
        self.assertTrue(M.SQL.startswith('BEGIN READ ONLY;'))
        self.assertNotIn('account_move',M.SQL)
        compile(M.HTTP_PROBE,'<http-probe>','exec')
        self.assertNotIn('POST',M.HTTP_PROBE)
if __name__=='__main__':unittest.main()
