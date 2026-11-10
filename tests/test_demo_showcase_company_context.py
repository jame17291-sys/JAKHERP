"""Regress the company-context leak in the offline demo access audit."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[1]
source=ast.parse((ROOT/'scripts/complete_demo_showcase.py').read_text())
function=next(node for node in source.body if isinstance(node,ast.FunctionDef) and node.name=='protected_access_matrix')
ns={};exec(compile(ast.Module(body=[function],type_ignores=[]),'<reviewed-access-audit>','exec'),ns)

class Model:
    def __init__(self, model, user=None, companies=(3,)):
        self.model,self.user,self.companies=model,user,companies
    def with_user(self,user):return Model(self.model,user,self.companies)
    def with_context(self,**context):return Model(self.model,self.user,tuple(context['allowed_company_ids']))
    def has_access(self,operation):
        if not set(self.companies).issubset(self.user.company_ids.ids):
            raise PermissionError('Selected company is outside this identity')
        return self.model in self.user.readable

class Env:
    def __getitem__(self,model):return Model(model)

class CompanyContext(unittest.TestCase):
    def test_audit_uses_each_users_companies_and_preserves_denied_models(self):
        users=[SimpleNamespace(id=7,company_ids=SimpleNamespace(ids=[3]),readable={'project.project'}),
               SimpleNamespace(id=8,company_ids=SimpleNamespace(ids=[1]),readable={'crm.lead'})]
        env=Env()
        # Reproduce the original failure: with_user alone inherits owner's company.
        with self.assertRaises(PermissionError):env['crm.lead'].with_user(users[1]).has_access('read')
        result=ns['protected_access_matrix'](env,users)
        self.assertEqual(len(result),10)
        self.assertTrue(result[7,'project.project']);self.assertFalse(result[7,'account.move'])
        self.assertTrue(result[8,'crm.lead']);self.assertFalse(result[8,'project.project'])
        self.assertEqual(users[1].company_ids.ids,[1])
