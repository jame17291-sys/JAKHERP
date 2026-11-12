import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'scripts'))
import native_staging as s
cfg=s.settings(Path('work/c17'));customer=cfg['customers']['a']
s.offline_odoo(cfg,customer,['-u','jakh_core,jakh_operations,jakh_resources,jakh_workflow','--test-enable','--test-tags','/jakh_operations:TestAdvanceRecovery,/jakh_operations:TestReportDistribution,/jakh_operations:TestReportCatalogue,/jakh_operations:TestPrelimsRecovery,/jakh_workflow:TestDemobilisation,/jakh_core:TestExcelCoverage','--http-port','20320'],'focused-a')
