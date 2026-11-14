"""Demonstration prerequisites preserve existing users and inactive employees."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]


class Row(SimpleNamespace):
    def __len__(self): return 1


class TrainingPreparation(unittest.TestCase):
    def helper(self,name):
        source=ROOT/'scripts/demo_presentation_examples.py'
        function=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name==name)
        namespace={'UserError':ValueError,'Command':SimpleNamespace(set=lambda ids:('set',ids))}
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
        return namespace[name]

    def test_presenter_existing_employee_is_never_recreated(self):
        employee=Row(active=True)
        model=Mock();model.with_context.return_value=model;model.search.return_value=employee
        env=SimpleNamespace(company=SimpleNamespace(id=42),uid=9)
        coverage=SimpleNamespace(env=env,actor=lambda role:{'hr.employee':model},save=lambda key,row:row)
        self.assertIs(self.helper('presenter_employee')(coverage),employee)
        model.create.assert_not_called()
        employee.active=False
        with self.assertRaises(ValueError):self.helper('presenter_employee')(coverage)
        self.assertFalse(employee.active)
        model.create.assert_not_called()

    def test_missing_presenter_employee_is_linked_only_to_demo_company_and_presenter(self):
        model=Mock();model.with_context.return_value=model;model.search.return_value=[]
        coverage=SimpleNamespace(env=SimpleNamespace(company=SimpleNamespace(id=42),uid=9),
                                 actor=lambda role:{'hr.employee':model},save=lambda key,row:row)
        self.helper('presenter_employee')(coverage)
        self.assertEqual(model.create.call_args.args[0],{'name':'Fictional demonstration presenter','company_id':42,'user_id':9})

    def reviewer_fixture(self,occupied=False):
        company=Row(id=42,ids=[42]);project=Row(id=73,ids=[73]);preset=Row(id=6,available=True)
        reviewer=Row(active=True,share=False,company_ids=company,jakh_access_managed=True,
                     jakh_project_scope='assigned',jakh_allowed_project_ids=project)
        reviewer.has_group=lambda key:key in {'jakh_resources.group_training_manager','survey.group_survey_user'}
        users=Mock();users.with_context.return_value=users;users.search_count.return_value=int(occupied)
        presets=Mock();presets.search.return_value=preset
        setup=Mock(target_user_id=reviewer);setups=Mock();setups.create.return_value=setup
        class Env(dict):
            def ref(self,key):
                assert key=='jakh_resources.group_training_manager'
                return Row(ids=[19])
            def __call__(self,*,user):return user
        env=Env({'res.users':users,'jakh.access.preset':presets,'jakh.access.setup':setups});env.company=company
        reviewer.id=88
        return SimpleNamespace(env=env,save=lambda key,row:row),project,setup,setups,reviewer

    def test_new_reviewer_uses_access_review_and_exact_project_scope(self):
        coverage,project,setup,setups,reviewer=self.reviewer_fixture()
        self.assertEqual(self.helper('training_reviewer')(coverage,project),reviewer.id)
        setup.action_preview.assert_called_once_with();setup.action_apply.assert_called_once_with()
        values=setups.create.call_args.args[0]
        self.assertNotIn('target_user_id',values)
        self.assertEqual(values['company_ids'],[('set',[42])])
        self.assertEqual(values['project_ids'],[('set',[73])])
        self.assertEqual(values['project_scope'],'assigned')
        self.assertFalse(values['email'])
        self.assertNotIn('password',values)

    def test_preexisting_reviewer_login_is_refused_without_access_review(self):
        coverage,project,setup,setups,_=self.reviewer_fixture(occupied=True)
        with self.assertRaises(ValueError):self.helper('training_reviewer')(coverage,project)
        setups.create.assert_not_called();setup.action_apply.assert_not_called()

    def test_unexpected_privileged_reviewer_is_refused(self):
        coverage,project,_,_,reviewer=self.reviewer_fixture()
        reviewer.has_group=lambda key:True
        with self.assertRaises(ValueError):self.helper('training_reviewer')(coverage,project)
