"""Scheduled snapshots use each recipient's rights and cannot be forged or shared across people."""
import json
from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestReportDistribution(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.director = new_test_user(cls.env, login='qa.distribute.director', groups='jakh_core.group_manager')
        cls.admin = new_test_user(cls.env, login='qa.distribute.admin', groups='base.group_system')
        cls.project = cls.env['project.project'].with_user(cls.director).create({'name': 'QA scheduled project', 'company_id': cls.company.id})
        wbs = cls.env['jakh.wbs'].with_user(cls.director).create({'project_id': cls.project.id, 'name': 'QA budget', 'code': 'QA-S17', 'budget_amount': 100})
        wbs.action_release()
        cls.env['jakh.project.portfolio.summary']._jakh_refresh()

    def recipient(self, suffix, preset='cfo'):
        wizard = self.env['jakh.access.setup'].with_user(self.admin).create({
            'name': 'QA recipient ' + suffix, 'login': 'qa.report.recipient.' + suffix, 'lang': 'en_US',
            'preset_id': self.env['jakh.access.preset'].search([('code', '=', preset)], limit=1).id,
            'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'project_scope': 'assigned', 'project_ids': [Command.set(self.project.ids)], 'reason': 'Synthetic report test'})
        wizard.action_preview(); wizard.action_apply()
        return self.env['res.users'].search([('login', '=', wizard.login)], limit=1)

    def test_designation_recipients_get_own_snapshot_once_and_cannot_read_each_others(self):
        first = self.recipient('one')
        second = self.recipient('two')
        schedule = self.env['jakh.report.schedule'].with_user(self.director).create({
            'name': 'QA portfolio schedule', 'project_id': self.project.id, 'owner_id': self.director.id,
            'report_type': 'portfolio', 'recipient_preset_ids': [Command.set(first.jakh_access_preset_id.ids)]})
        delivery = schedule._run_once(run_key='qa-once')
        self.assertEqual(delivery.state, 'generated', delivery.error_message)
        inbox = self.env['jakh.report.inbox'].search([('delivery_id', '=', delivery.id)])
        self.assertEqual(set(inbox.recipient_id.ids), set((first | second).ids))
        own = inbox.filtered(lambda row: row.recipient_id == first)
        data = json.loads(own.snapshot)
        self.assertEqual(data['generated_by'], first.id)
        self.assertEqual(data['totals']['revised_budget'], 100)
        self.assertEqual([row['project_id'][0] for row in data['rows']], self.project.ids)
        self.assertIn('100', own.with_user(first).report_html)
        with self.assertRaises(AccessError):
            own.with_user(second).read(['snapshot'])
        with self.assertRaises(AccessError):
            self.env['jakh.report.inbox'].with_user(first).create({'snapshot': '{}'})
        with self.assertRaises(AccessError):
            delivery.with_user(first).read(['snapshot'])
        schedule._run_once(run_key='qa-once')
        self.assertEqual(self.env['jakh.report.inbox'].search_count([('delivery_id', '=', delivery.id)]), 2)
        # Current project permissions remain a boundary even for a retained report.
        first.with_user(self.admin).write({'active': False})

    def test_financial_snapshot_does_not_go_to_plant_designation(self):
        plant = self.recipient('plant', 'plant_manager')
        schedule = self.env['jakh.report.schedule'].with_user(self.director).create({
            'name': 'QA wrong recipient role', 'project_id': self.project.id, 'owner_id': self.director.id,
            'report_type': 'portfolio', 'recipient_preset_ids': [Command.set(plant.jakh_access_preset_id.ids)]})
        delivery = schedule._run_once()
        self.assertEqual(delivery.state, 'generated', delivery.error_message)
        self.assertFalse(self.env['jakh.report.inbox'].search([('delivery_id', '=', delivery.id)]))

    def test_certified_spreadsheets_have_live_pivots_and_role_boundaries(self):
        plant = self.recipient('dashboardplant', 'plant_manager')
        Dashboard = self.env['spreadsheet.dashboard']
        executive = self.env.ref('jakh_operations.dashboard_d1')
        self.assertFalse(Dashboard.with_user(plant).search([('id', '=', executive.id)]))
        for module, code in [('jakh_operations', 'd1'), ('jakh_operations', 'd2'), ('jakh_resources', 'd3'),
                             ('jakh_operations', 'd4'), ('jakh_operations', 'd5'), ('jakh_operations', 'd6')]:
            dashboard = self.env.ref(module + '.dashboard_' + code)
            data = json.loads(dashboard.spreadsheet_data)
            self.assertEqual(next(sheet for sheet in data['sheets'] if sheet['name'] == 'Data')['cells']['B3'], '=NOW()')
            pivot = data['pivots']['1']
            self.env[pivot['model']]._read_group([], [row['fieldName'] for row in pivot['rows']],
                [measure['fieldName'] + ':sum' if measure['fieldName'] != '__count' else '__count' for measure in pivot['measures']])
        equipment = self.env.ref('jakh_resources.dashboard_d3')
        self.assertTrue(Dashboard.with_user(plant).search([('id', '=', equipment.id)]))
        self.assertNotIn('actual', {measure['fieldName'] for measure in json.loads(equipment.spreadsheet_data)['pivots']['1']['measures']})
        total = self.env['jakh.project.cost.analysis']._read_group([('project_id', '=', self.project.id)], [], ['budget:sum'])[0][0]
        self.assertEqual(total, 100)

    def test_dashboard_uses_selected_company_and_its_currency(self):
        other = self.env['res.company'].create({'name': 'QA dashboard EUR', 'currency_id': self.env.ref('base.EUR').id})
        self.director.company_ids = [Command.link(other.id)]
        dashboard = self.env.ref('jakh_operations.dashboard_d2')
        result = dashboard.with_user(self.director).with_context(allowed_company_ids=other.ids).get_jakh_dashboard_data(dashboard.id)
        self.assertEqual(result['default_currency']['code'], 'EUR')
        for pivot in result['snapshot']['pivots'].values():
            self.assertIn(('company_id', 'in', [other.id]), pivot['domain'])
        self.assertIn('EUR', result['snapshot']['formats']['10'])
        self.assertIn('EUR', result['snapshot']['sheets'][0]['cells']['B2'])

    def test_readable_overview_matches_dataset_and_current_company(self):
        Dashboard = self.env['spreadsheet.dashboard'].with_user(self.director)
        dashboard = self.env.ref('jakh_operations.dashboard_d2')
        result = Dashboard.get_jakh_construction_overview(dashboard.id, self.project.id)
        expected = self.env['jakh.project.cost.analysis'].with_user(self.director)._read_group(
            [('project_id', '=', self.project.id), ('company_id', '=', self.company.id)], [], ['budget:sum'])[0][0]
        self.assertEqual(result['totals']['budget'], expected)
        self.assertEqual(result['totals']['budget'], 100)
        self.assertEqual(result['company_id'], self.company.id)
        self.assertIn(('project_id', '=', self.project.id), result['rows'][0]['domain'])
        other = self.env['res.company'].create({'name': 'QA overview second company', 'currency_id': self.env.ref('base.EUR').id})
        self.director.company_ids = [Command.link(other.id)]
        # R45: with both companies switched on and the current one (EUR) holding no project figures, the dashboard
        # reports on the switched-on company that holds them, in that company's currency (never converted).
        second = Dashboard.with_context(allowed_company_ids=[other.id, self.company.id])
        result = second.get_jakh_construction_overview(dashboard.id)
        self.assertEqual(result['currency'], self.company.currency_id.name)
        self.assertEqual((result['company_id'], result['company']), (self.company.id, self.company.display_name))
        self.assertTrue(result['rows'])
        self.assertEqual(second.get_jakh_construction_overview(dashboard.id, self.project.id)['totals']['budget'], 100)
        # Only the EUR company switched on: its own (empty) figures, never another company's.
        alone = Dashboard.with_context(allowed_company_ids=[other.id])
        result = alone.get_jakh_construction_overview(dashboard.id)
        self.assertEqual((result['currency'], result['rows']), ('EUR', []))
        with self.assertRaises(AccessError):
            alone.get_jakh_construction_overview(dashboard.id, self.project.id)
        for invalid in [False, '7', 0, -1]:
            with self.assertRaises(AccessError):
                Dashboard.get_jakh_construction_overview(invalid)

    def test_readable_overview_respects_plant_designation(self):
        plant = self.recipient('overviewplant', 'plant_manager')
        Dashboard = self.env['spreadsheet.dashboard'].with_user(plant)
        with self.assertRaises(AccessError):
            Dashboard.get_jakh_construction_overview(self.env.ref('jakh_operations.dashboard_d1').id)
        data = Dashboard.get_jakh_construction_overview(self.env.ref('jakh_resources.dashboard_d3').id)
        self.assertFalse(data['monetary'])
        self.assertEqual({c['key'] for c in data['columns']}, {'worked_hours', 'idle_hours', 'recorded_hours'})
        self.assertNotIn('D1', {d['code'] for d in data['navigation']})
        self.assertTrue(data['empty_note'])

    def test_stock_overview_does_not_add_incompatible_units(self):
        location = self.env['stock.location'].create({'name': 'QA overview store', 'usage': 'internal', 'company_id': self.company.id})
        products = self.env['product.product'].create([
            {'name': 'QA overview pieces', 'is_storable': True},
            {'name': 'QA overview kilograms', 'is_storable': True, 'uom_id': self.env.ref('uom.product_uom_kgm').id},
        ])
        for product in products:
            self.env['stock.quant']._update_available_quantity(product, location, 7)
        data = self.env['spreadsheet.dashboard'].with_user(self.director).get_jakh_construction_overview(
            self.env.ref('jakh_operations.dashboard_d4').id)
        self.assertEqual(data['totals'], {})
        rows = [r for r in data['rows'] if r['name'] in products.mapped('display_name')]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r['unit'] for r in rows}), 2)
        self.assertEqual([r['values']['quantity'] for r in rows], [7, 7])
        self.assertNotEqual(rows[0]['domain'], rows[1]['domain'])

    def test_assurance_overdue_card_is_a_subset_of_open_actions(self):
        for delta in [-2, 2]:
            self.env['jakh.assurance.case'].with_user(self.director).create({
                'name': 'QA overview follow-up ' + str(delta), 'project_id': self.project.id,
                'due_date': fields.Date.today() + timedelta(days=delta), 'description': '<p>Synthetic follow-up</p>'})
        data = self.env['spreadsheet.dashboard'].with_user(self.director).get_jakh_construction_overview(
            self.env.ref('jakh_operations.dashboard_d6').id, self.project.id)
        cards = {k['key']: k for k in data['kpis']}
        self.assertEqual(cards['overdue']['value'], 1)
        self.assertEqual(cards['open']['value'], 2)
        self.assertIn(('state', 'not in', ['closed', 'cancelled']), cards['overdue']['domain'])
        self.assertTrue(any(term[0] == 'due_date' for term in cards['overdue']['domain']))
