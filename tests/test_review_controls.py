"""Exercise real workflow guards with adversarial inputs and mocked ORM boundaries.

Native access rules and complete transactions have separate tagged addon tests.
"""
import ast
import importlib.util
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workflow_checks', ROOT / 'addons/jakh_core/workflow.py')
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


class AccessError(Exception):
    pass


class ValidationError(Exception):
    pass


class Environment:
    def __init__(self, context=None, models=None):
        self.context = context or {}
        self.models = models or {}
        self.locked_ids = []
        self.cr = SimpleNamespace(execute=lambda query, args: self.locked_ids.extend(args[0]))

    def __getitem__(self, name):
        return self.models.get(name, SimpleNamespace(_check_editor=lambda: None))

    def _(self, value): return value


class Boundary:
    def create(self, values): return values
    def _read_group_select(self, table, spec):
        return 'AVG(cycle_days)' if spec == 'cycle_days:avg' else 'COUNT(*)'
    def _check_editor(self): pass
    def __iter__(self): return iter(self.rows)

    def write(self, values):
        self.forwarded_values = values
        return True


def load_guard(path, class_name, methods):
    """Compile repository methods with a controlled base, preserving super()."""
    tree = ast.parse((ROOT / 'addons' / path).read_text())
    node = next(item for item in tree.body if isinstance(item, ast.ClassDef) and item.name == class_name)
    node.bases = [ast.Name(id='Boundary', ctx=ast.Load())]
    node.body = [item for item in node.body if
                 (isinstance(item, ast.FunctionDef) and item.name in methods) or
                 (isinstance(item, ast.Assign) and any(isinstance(target, ast.Name) and target.id == '_server_fields' for target in item.targets))]
    for method in node.body:
        if isinstance(method, ast.FunctionDef): method.decorator_list = []
    namespace = {'Boundary': Boundary, 'AccessError': AccessError, 'ValidationError': ValidationError,
                 '_': lambda value: value, 'has_server_defaults': workflow.has_server_defaults,
                 'require_role': lambda *args: None, '_validate_numbers': lambda *args: None,
                 'SQL': lambda text, *args: text % args,
                 'MAX_AMOUNT': 10**12, 'MAX_QUANTITY': 10**12}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), path, 'exec'), namespace)
    return namespace[class_name]


class ReviewControls(unittest.TestCase):
    def test_false_zero_and_empty_defaults_are_protected_input(self):
        for value in (False, None, 0, '', [], {}):
            self.assertTrue(workflow.has_server_defaults(Environment({'default_state': value}), {'state'}))
        self.assertFalse(workflow.has_server_defaults(Environment({'default_title': 'Draft'}), {'state'}))

    def test_older_creation_guards_reject_context_defaults(self):
        cases = [
            ('jakh_assurance/models/documents.py', 'DocumentRevision', 'state'),
            ('jakh_assurance/models/assurance.py', 'AssuranceCase', 'verified_by_id'),
            ('jakh_estimate/models/estimate.py', 'JakhEstimate', 'approved_version_id'),
            ('jakh_estimate/models/estimate.py', 'JakhEstimateLine', 'import_row_id'),
            ('jakh_estimate/models/boq_intake.py', 'BoqImportBatch', 'reviewed_by'),
            ('jakh_operations/models/procurement.py', 'PurchaseRequest', 'reserved_amount'),
            ('jakh_operations/models/project_control.py', 'ProjectBudgetRevision', 'approved_delta'),
            ('jakh_operations/models/project_control.py', 'ProjectForecast', 'state'),
            ('jakh_operations/models/project_control.py', 'ProjectVariation', 'state'),
            ('jakh_operations/models/subcontract_workflow.py', 'SubcontractServiceReversal', 'state'),
            ('jakh_operations/models/subcontract_workflow.py', 'SubcontractAmendment', 'state'),
            ('jakh_operations/models/contract_revision.py', 'ContractBOQRevision', 'state'),
            ('jakh_operations/models/closeout_guards.py', 'ProjectCloseGuard', 'jakh_workflow_closed'),
            ('jakh_portal/models/parties.py', 'ProjectParty', 'state'),
            ('jakh_portal/models/parties.py', 'PartyMember', 'level'),
            ('jakh_portal/models/registers.py', 'PortalItem', 'court'),
        ]
        for path, name, field in cases:
            Guard = load_guard(path, name, {'create'})
            for value in (False, 0, 'approved'):
                instance = Guard(); instance.env = Environment({'default_' + field: value})
                with self.subTest(model=name, value=value), self.assertRaises(AccessError):
                    instance.create([{}])

    def test_attachment_relink_checks_both_ends_and_privatizes_uploads(self):
        Guard = load_guard('jakh_assurance/models/documents.py', 'Attachment', {
            '_jakh_controlled_attachment_states', '_jakh_lock_resource', '_jakh_check_attachment_targets', 'create', 'write'})

        class Resources(list):
            _table = 'jakh_document_revision'
            @property
            def ids(self): return [record.id for record in self]
            def exists(self): return self
            def check_access(self, operation): self.requested_access = operation
            def flush_recordset(self): pass
            def invalidate_recordset(self, names): pass

        records = {1: SimpleNamespace(id=1, state='draft'), 2: SimpleNamespace(id=2, state='approved')}
        model = SimpleNamespace(browse=lambda identifiers: Resources(records[i] for i in identifiers if i in records))
        attachment = Guard(); attachment.env = Environment(models={'jakh.document.revision': model})
        attachment.rows = [SimpleNamespace(res_model='jakh.document.revision', res_id=1)]
        with self.assertRaises(ValidationError): attachment.write({'res_id': 2})
        self.assertEqual(set(attachment.env.locked_ids), {1, 2})
        attachment.rows = [SimpleNamespace(res_model=False, res_id=False)]
        attachment.write({'res_model': 'jakh.document.revision', 'res_id': 1})
        self.assertFalse(attachment.forwarded_values['public'])
        with self.assertRaises(AccessError):
            attachment.write({'res_model': 'jakh.document.revision', 'res_id': 1, 'public': True})
        attachment.default_get = lambda names: {'res_model': 'jakh.document.revision', 'res_id': 2}
        with self.assertRaises(ValidationError): attachment.create([{'name': 'Default-linked upload'}])

    def test_turnaround_average_and_backlog_count_have_independent_denominators(self):
        Guard = load_guard('jakh_assurance/models/documents.py', 'DocumentRevision', {'_read_group_select'})
        table = {'submitted_at': 'submitted_at', 'completed_at': 'completed_at'}
        average = Guard()._read_group_select(table, 'cycle_days:avg')
        count = Guard()._read_group_select(table, '__count')
        with sqlite3.connect(':memory:') as database:
            database.execute('CREATE TABLE reviews (cycle_days REAL, submitted_at TEXT, completed_at TEXT)')
            database.executemany('INSERT INTO reviews VALUES (?, ?, ?)', [
                (5, '2026-10-01', '2026-10-06'), (0, '2026-10-03', None), (0, '2026-10-06', '2026-10-06')])
            self.assertEqual(database.execute('SELECT ' + average + ', ' + count + ' FROM reviews').fetchone(), (2.5, 3))

    def test_permit_window_is_checked_under_the_transition_lock(self):
        Guard = load_guard('jakh_assurance/models/assurance.py', 'AssuranceCase', {'_transition'})
        now = datetime(2026, 10, 16, 8)
        permit = Guard(); permit.id = 1; permit.kind = 'permit'; permit.state = 'submitted'
        permit.company_id = object()
        permit.env = Environment(models={'jakh.audit.event': SimpleNamespace(_append=lambda *args: None)})
        permit.env.cr.execute = lambda *args: None
        permit.ensure_one = lambda: None
        permit.check_access = lambda *args: None
        permit.invalidate_recordset = lambda *args: None
        Guard._transition.__globals__['fields'] = SimpleNamespace(Datetime=SimpleNamespace(now=lambda: now))
        for start, end in [(now + timedelta(hours=1), now + timedelta(hours=2)),
                           (now - timedelta(hours=1), now), (False, False)]:
            permit.permit_start, permit.permit_end = start, end
            with self.subTest(start=start, end=end), self.assertRaises(ValidationError):
                permit._transition(('submitted',), 'in_progress')
        permit.permit_start = now; permit.permit_end = now + timedelta(hours=1)
        permit._transition(('submitted',), 'in_progress')
        self.assertEqual(permit.forwarded_values['state'], 'in_progress')


if __name__ == '__main__':
    unittest.main()
