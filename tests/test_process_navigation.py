"""Portable security contracts for read-only process-link helpers.

The database tests cover native ACLs, views and the complete posted journey.
These tests exercise the helpers without requiring an Odoo runtime.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Denied(Exception):
    pass


class Target:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.domains = []
        self.reads = []

    def has_access(self, operation):
        return self.allowed

    def check_access(self, operation):
        self.reads.append(operation)
        if not self.allowed:
            raise Denied()

    def search_count(self, domain):
        self.domains.append(domain)
        return 2


class Source:
    id = 17

    def __init__(self, allowed=True, financial=True):
        self.allowed = allowed
        self.checked = []
        self.company_id = type('Company', (), {'id': 5})()
        user = type('User', (), {'has_group': lambda user, group: financial})()
        self.target = Target()
        self.env = type('Environment', (), {
            'user': user, '_': lambda env, value: value, '__getitem__': lambda env, model: self.target})()

    def ensure_one(self):
        pass

    def check_access(self, operation):
        self.checked.append(operation)
        if not self.allowed:
            raise Denied()


class TestNavigationHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree = ast.parse((ROOT / 'addons/jakh_operations/models/process_navigation.py').read_text())
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        cls.namespace = {'AccessError': Denied, 'UserError': Denied, '_': lambda value: value,
                         'FINANCIAL': 'jakh_core.group_financial',
                         'form_action': lambda record: {'res_id': record.id}}
        exec(compile(ast.Module(body=functions, type_ignores=[]), '<navigation helpers>', 'exec'), cls.namespace)

    def test_source_and_company_are_checked_before_action(self):
        source = Source()
        domain = [('project_id', '=', source.id)]
        action = self.namespace['_action'](source, 'target', 'Linked records', domain)
        self.assertEqual(source.checked, ['read'])
        self.assertEqual(source.target.reads, ['read'])
        self.assertEqual(action['domain'], domain + [('company_id', '=', 5)])
        self.assertEqual(domain, [('project_id', '=', 17)], 'Caller domains must not be mutated')
        self.assertEqual(action['context'], {'create': False})
        with self.assertRaises(Denied):
            self.namespace['_action'](Source(allowed=False), 'target', 'Denied', domain)

    def test_counts_use_visible_records_without_elevation(self):
        source = Source()
        self.assertEqual(self.namespace['_count'](source, 'target', [('request_id', '=', 17)]), 2)
        self.assertEqual(source.target.domains, [[('request_id', '=', 17), ('company_id', '=', 5)]])
        source.target.allowed = False
        self.assertEqual(self.namespace['_count'](source, 'target', []), 0)
        self.assertEqual(len(source.target.domains), 1)

    def test_financial_actions_cannot_be_invoked_through_quantity_role(self):
        source = Source(financial=False)
        self.assertEqual(self.namespace['_count'](source, 'target', [], financial=True), 0)
        self.assertEqual(source.target.domains, [])
        with self.assertRaises(Denied):
            self.namespace['_action'](source, 'target', 'Financial', [], financial=True)

    def test_links_cannot_cross_company_or_skip_target_read(self):
        source = Source()
        record = Source()
        record.id = 29
        record.company_id = source.company_id
        self.assertEqual(self.namespace['_record'](source, record), {'res_id': 29})
        self.assertEqual(record.checked, ['read'])
        record.company_id = type('Company', (), {'id': 6})()
        with self.assertRaises(Denied):
            self.namespace['_record'](source, record)
        record.allowed = False
        with self.assertRaises(Denied):
            self.namespace['_record'](source, record)


if __name__ == '__main__':
    unittest.main()
