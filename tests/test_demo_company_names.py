"""The permanent demo company names (scripts/demo_company_names.py) change only the two companies' names.

Native ORM behaviour (rename, contacts, header texts, record, replay) is exercised on a synthetic
database for the R39 handover; these portable checks cover the pure comparison that refuses
anything else, and the tool's boundaries.
"""
import ast
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_company_names.py'
sys.path.insert(0, str(ROOT / 'deploy/release'))


class Refused(Exception):
    pass


def namespace():
    tree = ast.parse(SOURCE.read_text())
    keep = {'KEY', 'MANIFEST', 'SCENARIO', 'RENAMES', 'HISTORICAL', 'HEADER_FIELDS', 'WAREHOUSE_TABLES', 'FINANCIAL_TABLES', 'DISPLAY_COLUMNS'}
    selected = [node for node in tree.body
                if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets))
                or (isinstance(node, ast.FunctionDef) and node.name in {'renamed', 'compare'})]
    scope = {'json': json, 'UserError': Refused}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


def baseline():
    return {
        'account_move': {10: {'id': 10, 'amount_total': 525.0, 'state': 'posted', 'name': 'INV/2026/0001',
                              'invoice_partner_display_name': 'My Company, Site Office', 'write_date': 'a'}},
        'account_move_line': {11: {'id': 11, 'balance': 525.0, 'partner_id': 4}},
        'jakh_project_control_entry': {12: {'id': 12, 'amount': 250.0}},
        'res_company': {1: {'id': 1, 'name': 'My Company', 'report_footer': None, 'write_date': 'a'},
                        2: {'id': 2, 'name': 'JAKH Contracting LLC', 'report_footer': {'en_US': '<p>JAKH Contracting LLC, Dubai</p>'}},
                        3: {'id': 3, 'name': 'Falcon Holdings LLC', 'report_footer': None}},
        'res_partner': {1: {'id': 1, 'name': 'My Company', 'complete_name': 'My Company', 'commercial_company_name': 'My Company'},
                        2: {'id': 2, 'name': 'JAKH Contracting LLC', 'complete_name': 'JAKH Contracting LLC'},
                        4: {'id': 4, 'name': 'Site Office', 'complete_name': 'My Company, Site Office', 'commercial_company_name': 'My Company'},
                        5: {'id': 5, 'name': 'My Company', 'complete_name': 'My Company', 'parent_id': None}},
        'stock_warehouse': {20: {'id': 20, 'name': 'My Company', 'code': 'WH', 'company_id': 1},
                            21: {'id': 21, 'name': 'JAKH Demo Contracting LLC', 'code': 'JAKH ', 'company_id': 2}},
        'stock_route': {30: {'id': 30, 'name': {'en_US': 'My Company: Receive in 1 step (stock)'}, 'active': True}},
        'stock_rule': {40: {'id': 40, 'name': {'en_US': 'JAKH Demo Contracting LLC: Vendors → Stock'}, 'action': 'pull'}},
        'ir_sequence': {50: {'id': 50, 'name': 'My Company Sequence in', 'prefix': 'WH/IN/', 'padding': 5, 'number_next': 12}},
        'mail_mail': 40,
    }


ROWS = [{'role': 'sales_demo', 'company_id': 2, 'partner_id': 2}, {'role': 'main_company', 'company_id': 1, 'partner_id': 1}]


def renamed_state(before):
    after = copy.deepcopy(before)
    after['res_company'][1].update(name='Sandstone Fit-Out LLC', write_date='b')
    after['res_company'][2].update(name='Sandstone Contracting LLC', report_footer={'en_US': '<p>Sandstone Contracting LLC, Dubai</p>'})
    after['res_partner'][1].update(name='Sandstone Fit-Out LLC', complete_name='Sandstone Fit-Out LLC', commercial_company_name='Sandstone Fit-Out LLC')
    after['res_partner'][2].update(name='Sandstone Contracting LLC', complete_name='Sandstone Contracting LLC')
    after['res_partner'][4].update(complete_name='Sandstone Fit-Out LLC, Site Office', commercial_company_name='Sandstone Fit-Out LLC')
    after['account_move'][10].update(invoice_partner_display_name='Sandstone Fit-Out LLC, Site Office', write_date='b')
    return after


def warehouses_renamed(before):
    after = copy.deepcopy(before)
    after['stock_warehouse'][20].update(name='Sandstone Fit-Out LLC')
    after['stock_warehouse'][21].update(name='Sandstone Contracting LLC')
    after['stock_route'][30].update(name={'en_US': 'Sandstone Fit-Out LLC: Receive in 1 step (stock)'})
    after['stock_rule'][40].update(name={'en_US': 'Sandstone Contracting LLC: Vendors → Stock'})
    after['ir_sequence'][50].update(name='Sandstone Fit-Out LLC Sequence in')
    return after


class DemoCompanyNames(unittest.TestCase):
    def test_the_owner_decision_pairs_and_the_release_copy_agree(self):
        scope = namespace()
        self.assertEqual(scope['RENAMES'], (('sales_demo', 'JAKH Contracting LLC', 'Sandstone Contracting LLC'),
                                            ('main_company', 'My Company', 'Sandstone Fit-Out LLC')))
        import update_public_speed_names as release
        self.assertEqual(release.RENAMES, scope['RENAMES'])
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.company_names')
        self.assertEqual(scope['renamed']('My Company, Site Office'), 'Sandstone Fit-Out LLC, Site Office')
        self.assertEqual(scope['renamed']('Sandstone Fit-Out LLC'), 'Sandstone Fit-Out LLC', 'idempotent')

    def test_accepts_exactly_the_renamed_names_contacts_and_header_texts(self):
        scope = namespace()
        before = baseline()
        changed = scope['compare'](before, renamed_state(before), ROWS)
        self.assertEqual(changed, {'account_move': 1, 'res_company': 2, 'res_partner': 3})
        # R40: the warehouses' names (and only names) follow, including the sales company's first name.
        changed = scope['compare'](before, warehouses_renamed(renamed_state(before)), ROWS)
        self.assertEqual({k: changed[k] for k in scope['WAREHOUSE_TABLES']},
                         {'stock_warehouse': 2, 'stock_route': 1, 'stock_rule': 1, 'ir_sequence': 1})
        self.assertEqual(scope['renamed']('JAKH Demo Contracting LLC - warehouse # 2'), 'Sandstone Contracting LLC - warehouse # 2')
        self.assertEqual(scope['compare'](before, copy.deepcopy(before), ROWS), {}, 'a replay changes nothing')

    def test_refuses_anything_else(self):
        scope = namespace()
        before = baseline()
        cases = {
            'amount': lambda s: s['account_move'][10].update(amount_total=500.0),
            'state': lambda s: s['account_move'][10].update(state='draft'),
            'line balance': lambda s: s['account_move_line'][11].update(balance=1.0),
            'cost entry': lambda s: s['jakh_project_control_entry'][12].update(amount=1.0),
            'other company': lambda s: s['res_company'][3].update(name='Sandstone Holdings LLC'),
            'another contact named like a company': lambda s: s['res_partner'][5].update(name='Sandstone Fit-Out LLC',
                                                                                     complete_name='Sandstone Fit-Out LLC'),
            'a name beyond the pairs': lambda s: s['res_company'][1].update(name='Sandstone Interiors LLC'),
            'a removed row': lambda s: s['account_move_line'].pop(11),
            'an added row': lambda s: s['res_partner'].update({9: {'id': 9, 'name': 'New'}}),
            'mail': lambda s: s.update(mail_mail=41),
            'a document number': lambda s: s['account_move'][10].update(name='INV/2026/0099'),
            'a warehouse code': lambda s: s['stock_warehouse'][20].update(code='SFO'),
            'a sequence prefix': lambda s: s['ir_sequence'][50].update(prefix='SFO/IN/'),
            'a sequence padding': lambda s: s['ir_sequence'][50].update(padding=4),
            'a sequence counter': lambda s: s['ir_sequence'][50].update(number_next=1),
            'a route switched off': lambda s: s['stock_route'][30].update(active=False),
            'a warehouse name beyond the pairs': lambda s: s['stock_warehouse'][21].update(name='Sandstone Store'),
        }
        for name, change in cases.items():
            with self.subTest(case=name):
                after = warehouses_renamed(renamed_state(before))
                change(after)
                with self.assertRaises(Refused):
                    scope['compare'](before, after, ROWS)

    def test_tool_boundaries(self):
        source = SOURCE.read_text()
        for term in ("raise AccessError('Use the normal platform owner; the demo company rename never runs as superuser.')",
                     'if env.su or not', "params.get_bool(DEMONSTRATION)", "manifest.get('scenario') != SCENARIO",
                     "env.ref('base.main_company'", 'require_exclusive_database(env)', 'with offline_only(), env.cr.savepoint()',
                     "only %r or %r are accepted", "Another company is already named", 'already_present=True',
                     'env.cr.rollback()', "if commit:", 'replay = run(env)'):
            self.assertIn(term, source)
        tree = ast.parse(source)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertEqual([kw.arg for kw in run.args.kwonlyargs], ['commit'])
        self.assertIsInstance(run.args.kw_defaults[0], ast.Constant)
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        # It never writes warehouses, sequences, journals or other companies' records.
        for term in ("['account.journal']", '.unlink(', '.create(', 'sudo().write(', "'prefix'", "'padding'", 'SET code', 'SET prefix'):
            self.assertNotIn(term, source)
        # Warehouse names only, never through the native rename (it also rewrites sequence prefixes and padding).
        self.assertNotIn(".write({'name'", source.split('def rename_warehouse', 1)[1].split('def old_names_left', 1)[0])
        self.assertIn("UPDATE %s SET name = %s", source)
        run = source.split('def run(', 1)[1].split('def verify(', 1)[0]
        self.assertIn('for found in stale]', run)
        self.assertEqual(run.count('stale = '), 1, 'the warehouse list is not reused for anything else')
        verify = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verify')
        self.assertNotIn('commit=True', ast.unparse(verify))


if __name__ == '__main__':
    unittest.main()
