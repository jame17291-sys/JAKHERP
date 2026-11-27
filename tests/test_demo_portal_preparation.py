"""Demo consultant preparation must never take over existing or revoked accounts."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]


class PortalPreparation(unittest.TestCase):
    def helper(self):
        source = ROOT / 'scripts/demo_portal_walkthrough.py'
        function = next(n for n in ast.parse(source.read_text()).body
                        if isinstance(n, ast.FunctionDef) and n.name == 'consultant_persona')
        namespace = {'UserError': ValueError}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
        return namespace['consultant_persona']

    def fixture(self, found):
        users, partners, view_as = Mock(), Mock(), Mock()
        users.with_context.return_value = users
        users.search.return_value = found
        portal_group = object()
        contact = object()
        partners.create.return_value = contact
        new_user = SimpleNamespace(active=True, share=True, jakh_view_as_demo=True,
                                   partner_id=contact, group_ids=portal_group)
        view_as._prepare_portal_persona.return_value = new_user
        class Env(dict):
            company = SimpleNamespace(id=42)
            def ref(self, key):
                assert key == 'base.group_portal'
                return portal_group
        coverage = SimpleNamespace(env=Env({'res.users': users, 'res.partner': partners,
                                           'jakh.view.as': view_as}), save=Mock(side_effect=lambda key, row: row))
        return coverage, partners, view_as, new_user

    def test_missing_persona_is_prepared_with_native_portal_only_helper(self):
        coverage, partners, helper, new_user = self.fixture([])
        self.assertIs(self.helper()(coverage), new_user)
        values = partners.create.call_args.args[0]
        self.assertEqual(values['company_id'], 42)
        helper._prepare_portal_persona.assert_called_once_with('portal.consultant', partners.create.return_value)

    def test_existing_active_marked_persona_is_preserved(self):
        class User:
            active = share = jakh_view_as_demo = True
            def __len__(self): return 1
        existing = User()
        coverage, partners, helper, _ = self.fixture(existing)
        self.assertIs(self.helper()(coverage), existing)
        partners.create.assert_not_called()
        helper._prepare_portal_persona.assert_not_called()

    def test_revoked_unmarked_and_internal_accounts_are_refused(self):
        for field in ('active', 'share', 'jakh_view_as_demo'):
            class User:
                active = share = jakh_view_as_demo = True
                def __len__(self): return 1
            existing = User()
            setattr(existing, field, False)
            coverage, partners, helper, _ = self.fixture(existing)
            with self.assertRaises(ValueError): self.helper()(coverage)
            self.assertFalse(getattr(existing, field))
            partners.create.assert_not_called()
            helper._prepare_portal_persona.assert_not_called()

    def test_unexpected_new_permissions_fail_closed(self):
        coverage, _, _, new_user = self.fixture([])
        new_user.group_ids = object()
        with self.assertRaises(ValueError): self.helper()(coverage)
