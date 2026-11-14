"""Offline source verification must not confuse filtered HR visibility with missing links."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]

class Source(SimpleNamespace):
    def __len__(self):return self.count

class TimesheetReconciliation(unittest.TestCase):
    def helper(self):
        path=ROOT/'scripts/demo_operational_examples.py'
        function=next(n for n in ast.parse(path.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='verify_timesheet_charge')
        ns={'UserError':ValueError}
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(path),'exec'),ns)
        return ns['verify_timesheet_charge']

    def fixture(self):
        env=SimpleNamespace(su=False,user=SimpleNamespace(has_group=lambda name:name=='jakh_core.group_platform_owner'))
        source=Source(count=1,timesheet_ids=SimpleNamespace(ids=[7]),amount=200,check_access=Mock())
        feed=SimpleNamespace(timesheet_ids=SimpleNamespace(ids=[]),with_env=Mock(return_value=source))
        return SimpleNamespace(env=env),SimpleNamespace(ids=[7]),feed,source

    def test_finance_filtered_view_does_not_hide_valid_owner_verified_source(self):
        coverage,line,feed,source=self.fixture()
        self.assertEqual(feed.timesheet_ids.ids,[])
        self.helper()(coverage,line,feed)
        feed.with_env.assert_called_once_with(coverage.env)
        source.check_access.assert_called_once_with('read')

    def test_missing_foreign_extra_and_wrong_amount_sources_still_fail(self):
        for ids,amount,count in [([],200,1),([8],200,1),([7,8],200,1),([7],199,1),([7],200,2)]:
            coverage,line,feed,source=self.fixture()
            source.timesheet_ids.ids=ids;source.amount=amount;source.count=count
            with self.assertRaises(ValueError):self.helper()(coverage,line,feed)

    def test_superuser_and_non_owner_verification_are_refused(self):
        for superuser,owner in [(True,True),(False,False)]:
            coverage,line,feed,source=self.fixture();coverage.env.su=superuser
            coverage.env.user.has_group=lambda name:owner
            with self.assertRaises(ValueError):self.helper()(coverage,line,feed)
            feed.with_env.assert_not_called()
