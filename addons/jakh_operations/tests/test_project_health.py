"""R44 (18 November 2026): red problem numbers from one shared rule set, the Projects overview, the project page and
the project manager's dashboard sections. Synthetic records only; every figure is compared with the CVR /
construction-control calculation it comes from."""
from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..models import project_health
from ..models.project_health import evaluate, describe, status_of


@tagged('post_install', '-at_install', 'jakh')
class TestProjectHealthRules(TransactionCase):
    """The rules themselves: each rule, its threshold, and "Not enough data" never red."""

    def test_each_rule_and_its_figure(self):
        base = {'revised_budget': 1000.0, 'forecast_final_cost': 1000.0, 'actual_cost': 400.0, 'revised_revenue': 1500.0,
                'forecast_margin': 500.0, 'cost_performance_index': 1.0, 'schedule_performance_index': 1.0,
                'physical_percent': 40.0, 'financial_percent': 35.0}
        self.assertEqual(evaluate(base), {}, 'Healthy figures are no problem')
        self.assertEqual(status_of(base), 'on_track')
        cases = {
            'overrun': ({'forecast_final_cost': 1127.0}, 'forecast_final_cost'),
            'forecast_below_actual': ({'actual_cost': 1100.0, 'forecast_final_cost': 1000.0}, 'forecast_final_cost'),
            'margin': ({'forecast_margin': -1150.0}, 'forecast_margin'),
            'cpi': ({'cost_performance_index': 0.9289}, 'cost_performance_index'),
            'spi': ({'schedule_performance_index': 0.82}, 'schedule_performance_index'),
            'certification_lag': ({'physical_percent': 60.0, 'financial_percent': 49.9}, 'financial_percent'),
        }
        for rule, (change, figure) in cases.items():
            with self.subTest(rule=rule):
                found = evaluate({**base, **change})
                self.assertEqual(set(found), {rule})
                self.assertEqual(project_health.RULE_FIGURE[rule], figure)
                described = describe(self.env, {**base, **change}, self.env.company.currency_id)
                self.assertEqual(described['problems'][figure]['rule'], rule)
                self.assertTrue(described['problems'][figure]['reason'])
                self.assertEqual(described['status'], 'over_budget' if rule == 'overrun' else 'at_risk')
        self.assertEqual(evaluate({**base, 'forecast_final_cost': 1127.0})['overrun']['amount'], 127.0)
        reason = describe(self.env, {**base, 'forecast_final_cost': 1127.0}, self.env.company.currency_id)['problems']['forecast_final_cost']['reason']
        self.assertIn(('أعلى من الميزانية' if self.env.lang == 'ar_001' else 'above budget'), reason)
        self.assertIn('127', reason)

    def test_thresholds_and_rounding(self):
        # Certification lag: more than 10 percentage points; exactly 10 is not a problem.
        self.assertNotIn('certification_lag', evaluate({'physical_percent': 60.0, 'financial_percent': 50.0}))
        self.assertIn('certification_lag', evaluate({'physical_percent': 60.0, 'financial_percent': 49.0}))
        self.assertEqual(project_health.CERTIFICATION_LAG_POINTS, 10.0)
        # An index that shows 1.0000 is not below 1; CPI 0 with posted cost is.
        self.assertEqual(evaluate({'cost_performance_index': 0.99996}), {})
        self.assertIn('cpi', evaluate({'cost_performance_index': 0.0}))
        zero = describe(self.env, {'cost_performance_index': 0.0}, self.env.company.currency_id)
        self.assertIn(('لم تُكتسب أي قيمة' if self.env.lang == 'ar_001' else 'no value is earned'), zero['problems']['cost_performance_index']['reason'])
        # Amounts compare at currency precision.
        self.assertEqual(evaluate({'revised_budget': 100.0, 'forecast_final_cost': 100.004}), {})

    def test_not_enough_data_is_never_red(self):
        missing = {'revised_budget': 0.0, 'forecast_final_cost': 0.0, 'actual_cost': 0.0, 'revised_revenue': 0.0,
                   'forecast_margin': 0.0, 'cost_performance_index': None, 'schedule_performance_index': None,
                   'physical_percent': None, 'financial_percent': None}
        self.assertEqual(evaluate(missing), {}, 'No budget, no contract value, no index: nothing to judge, nothing red')
        self.assertEqual(evaluate({**missing, 'forecast_final_cost': 500.0}), {}, 'A forecast without a positive budget is not an overrun')
        self.assertEqual(status_of(missing), 'not_enough_data')
        self.assertEqual(describe(self.env, missing, self.env.company.currency_id)['problems'], {})
        self.assertEqual(evaluate({}), {})
        self.assertEqual(evaluate({'physical_percent': 80.0, 'financial_percent': None}), {})
        # A budget without any earned value is not "on track" either: nothing is judged yet.
        self.assertEqual(status_of({'revised_budget': 1000.0, 'forecast_final_cost': 1000.0}), 'not_enough_data')

    def test_cvr_row_indices_without_a_basis_are_not_zero(self):
        row = {'revised_budget': 100.0, 'forecast_final_cost': 100.0, 'actual_cost': 0.0, 'revised_revenue': 0.0,
               'forecast_margin': -100.0, 'earned_value': 0.0, 'planned_value': 0.0}
        figures = project_health.cvr_row_figures(row)
        self.assertIsNone(figures['cost_performance_index'])
        self.assertIsNone(figures['schedule_performance_index'])
        self.assertEqual(set(evaluate(figures)), {'margin'}, 'Its cost shows as a negative margin, red as since R24')
        row.update(actual_cost=50.0, planned_value=80.0, earned_value=0.0, revised_revenue=150.0, forecast_margin=50.0)
        self.assertEqual(set(evaluate(project_health.cvr_row_figures(row))), {'cpi', 'spi'})


@tagged('post_install', '-at_install', 'jakh')
class TestProjectHealthScreens(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.manager = new_test_user(cls.env, login='project.health.manager', groups='jakh_core.group_manager')
        cls.technical = new_test_user(cls.env, login='project.health.technical', groups='jakh_core.group_technical')
        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'Project health ' + kind, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        receivable, income = account('JPH9001', 'asset_receivable', True), account('JPH9002', 'income')
        journal = cls.env['account.journal'].create({'name': 'Project health sales', 'code': 'JPHS', 'type': 'sale',
                                                     'company_id': cls.company.id, 'default_account_id': income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Project health client', 'property_account_receivable_id': receivable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Project health warehouse', 'company_id': cls.company.id, 'user_id': cls.manager.id,
            'partner_id': cls.customer.id, 'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Structure', 'code': 'PH-01', 'project_id': cls.project.id,
                                                                   'budget_amount': 1000})
        cls.wbs.action_release()
        cls.wbs2 = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Finishes', 'code': 'PH-02', 'project_id': cls.project.id,
                                                                    'budget_amount': 500})
        cls.wbs2.action_release()
        uom = cls.env.ref('uom.product_uom_unit')
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Project health contract', 'project_id': cls.project.id, 'partner_id': cls.customer.id,
            'journal_id': journal.id, 'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'PH-BOQ-1', 'name': 'Structure works', 'wbs_id': cls.wbs.id, 'quantity': 10,
                                         'unit_price': 150, 'uom_id': uom.id}),
                         Command.create({'code': 'PH-BOQ-2', 'name': 'Finishes works', 'wbs_id': cls.wbs2.id, 'quantity': 5,
                                         'unit_price': 100, 'uom_id': uom.id})]})
        cls.contract.action_activate()
        today = fields.Date.context_today(cls.project)
        Entry = cls.env['jakh.project.control.entry'].with_user(cls.manager)

        def fact(kind, amount, key, wbs=None, line=None):
            return Entry._record(name='Project health ' + key, company=cls.company, project=cls.project, wbs=wbs or cls.wbs,
                                 entry_type=kind, amount=amount, source_model='jakh.wbs', source_id=(wbs or cls.wbs).id,
                                 source_key='project-health:' + key, entry_date=today,
                                 contract=cls.contract if line else False, contract_line=line or False)
        # Structure: forecast 1,300 against a budget of 1,000 (300 over), 600 posted, 150 certified on its BOQ line.
        fact('forecast_final_cost', 1300, 'forecast')
        fact('actual_cost', 600, 'actual')
        fact('commitment', 800, 'commitment')
        fact('certified_revenue', 150, 'certified', line=cls.contract.line_ids[0])
        fact('billed_revenue', 100, 'billed', line=cls.contract.line_ids[0])
        Progress = cls.env['jakh.project.schedule.progress'].with_user(cls.manager)
        for wbs, planned, earned, percent in ((cls.wbs, 600, 480, 60), (cls.wbs2, 100, 100, 40)):
            status = Progress.create({'project_id': cls.project.id, 'wbs_id': wbs.id, 'source_system': 'verified',
                                      'external_id': 'PH-progress-%s' % wbs.id, 'source_reference': 'Approved site measurement',
                                      'planned_value': planned, 'earned_value': earned, 'progress_percent': percent})
            status.action_submit()
            status.action_accept()
        cls.control = cls.env['jakh.construction.control'].with_user(cls.manager)

    def summary(self):
        return self.control._summary(self.project, fields.Date.context_today(self.project))

    def test_portfolio_rows_carry_the_shared_problems(self):
        summary = self.summary()
        sections = self.control.get_portfolio(project_limit=50)
        row = next(project for section in sections for project in section['projects'] if project['id'] == self.project.id)
        self.assertEqual(row['forecast_final_cost'], summary['forecast_final_cost'])
        problems = row['health']['problems']
        # 1,800 forecast (1,300 + 500 fallback) against 1,500 budget; CPI 580/600; SPI 580/700; physical 1/3 weighted
        # against 150/2,000 certified: every rule but the loss and posted-cost-above-forecast holds.
        self.assertEqual(set(problems), {'forecast_final_cost', 'cost_performance_index', 'schedule_performance_index', 'financial_percent'})
        self.assertEqual(problems['forecast_final_cost']['rule'], 'overrun')
        self.assertEqual(row['health']['status'], 'over_budget')
        self.assertEqual(set(row['health']['rules']), set(evaluate(summary)))
        self.assertNotIn('name', problems, 'The project name is never a problem cell')

    def test_red_numbers_open_what_explains_them(self):
        Control = self.control
        overrun = Control.action_open_problem(self.project.id, 'overrun')
        lines = self.env['jakh.project.control.report.line'].with_user(self.manager).search(overrun['domain'])
        self.assertEqual(lines.wbs_id, self.wbs, 'Only the WBS line over budget')
        self.assertTrue(all(line.jakh_problem_forecast for line in lines))
        cpi = Control.action_open_problem(self.project.id, 'cpi')
        self.assertEqual(self.env['jakh.project.control.report.line'].with_user(self.manager).search(cpi['domain']).wbs_id, self.wbs)
        spi = Control.action_open_problem(self.project.id, 'spi')
        self.assertEqual(self.env['jakh.project.control.report.line'].with_user(self.manager).search(spi['domain']).wbs_id, self.wbs)
        margin = Control.action_open_problem(self.project.id, 'margin')
        self.assertEqual(margin['res_model'], 'jakh.project.control.report')
        report = self.env['jakh.project.control.report'].browse(margin['res_id'])
        self.assertEqual(report.project_id, self.project)
        self.assertEqual(len(report.line_ids), 2)
        lag = Control.action_open_problem(self.project.id, 'certification_lag')
        self.assertEqual(lag['res_model'], 'jakh.payment.certificate')
        self.assertIn(('contract_id.project_id', '=', self.project.id), lag['domain'])
        with self.assertRaises(ValidationError):
            Control.action_open_problem(self.project.id, 'name')
        with self.assertRaises(ValidationError):
            Control.action_open_problem(str(self.project.id), 'overrun')

    def test_cvr_rows_flag_numbers_not_rows(self):
        report = self.control._jakh_cvr(self.project)
        structure = report.line_ids.filtered(lambda line: line.wbs_id == self.wbs)
        finishes = report.line_ids - structure
        self.assertTrue(structure.jakh_problem_forecast and structure.jakh_problem_cpi and structure.jakh_problem_spi)
        self.assertFalse(structure.jakh_problem_margin, 'Structure still earns 1,500 against a 1,300 forecast')
        self.assertIn(('أعلى من الميزانية' if self.env.lang == 'ar_001' else 'above budget'), structure.jakh_attention)
        self.assertFalse(finishes.jakh_problem_forecast or finishes.jakh_problem_cpi or finishes.jakh_problem_spi)
        self.assertFalse(finishes.jakh_attention)
        arch = self.env.ref('jakh_operations.control_report_line_list').arch
        self.assertNotIn('<list decoration-danger', arch, 'Whole rows are no longer red, only their numbers')
        self.assertIn('decoration-danger="jakh_problem_forecast"', arch)

    def test_overview_card_and_strip_match_the_control_figures(self):
        summary = self.summary()
        card = self.project.with_user(self.manager).jakh_overview_card
        self.assertTrue(card['figures'])
        for key, source in (('contract_value', 'revised_revenue'), ('forecast_margin', 'forecast_margin'),
                            ('forecast_final_cost', 'forecast_final_cost'), ('physical_percent', 'physical_percent'),
                            ('financial_percent', 'financial_percent'), ('billing_percent', 'billing_percent'),
                            ('cost_performance_index', 'cost_performance_index'), ('schedule_performance_index', 'schedule_performance_index')):
            self.assertEqual(card[key], summary[source], key)
        self.assertEqual(card['client'], 'Project health client')
        self.assertEqual(card['manager'], self.manager.name)
        self.assertEqual(card['health']['status'], 'over_budget')
        self.assertEqual(card['exceptions'], 0)
        strip = self.env['project.project'].with_user(self.manager).get_jakh_overview_summary([('id', '=', self.project.id)])
        tiles = {tile['key']: tile for tile in strip['currencies'][0]['tiles']}
        self.assertEqual(tiles['contract_value']['value'], summary['revised_revenue'])
        self.assertEqual(tiles['committed']['value'], summary['commitments'])
        self.assertEqual(tiles['billed']['value'], summary['billed_revenue'])
        self.assertEqual(tiles['at_risk']['value'], 1)
        self.assertEqual(tiles['at_risk']['action']['domain'], [('id', 'in', [self.project.id])])
        with self.assertRaises(ValidationError):
            self.env['project.project'].with_user(self.manager).get_jakh_overview_summary('[]')

    def test_templates_internal_and_demo_projects_are_hidden_by_default(self):
        Project = self.env['project.project'].with_user(self.manager)
        template = Project.create({'name': 'Health delivery template', 'is_template': True})
        demo = Project.create({'name': 'DEMO ONLY [PH] — sample villas'})
        hidden = Project.search([('jakh_overview_hidden', '=', True)])
        visible = Project.search([('jakh_overview_hidden', '=', False)])
        self.assertIn(template, hidden)
        self.assertIn(demo, hidden)
        self.assertIn(self.project, visible)
        self.assertNotIn(template, visible)
        internal = self.company.internal_project_id if 'internal_project_id' in self.company._fields else False
        if internal:
            self.assertIn(internal, hidden)
        self.assertEqual(template._jakh_hidden_kind(), 'template')
        self.assertEqual(demo._jakh_hidden_kind(), 'demo')
        action = self.env.ref('jakh_core.action_projects')
        self.assertEqual(action.context, "{'search_default_jakh_delivery': 1}")
        self.assertEqual(action.view_ids.view_id, self.env.ref('jakh_operations.project_overview_kanban'))

    def test_project_page_reuses_cvr_certificates_and_cost_analysis(self):
        summary = self.summary()
        page = self.project.with_user(self.manager).get_jakh_project_workspace()['page']
        tiles = {tile['key']: tile['value'] for tile in page['status_tiles']}
        self.assertEqual(tiles, {'original_revenue': summary['original_revenue'], 'variation_revenue': summary['variation_revenue'],
                                 'revised_revenue': summary['revised_revenue'], 'commitments': summary['commitments']})
        billing = {tile['key']: tile['value'] for tile in page['billing_tiles']}
        self.assertEqual(billing['remaining'], summary['revised_revenue'] - summary['billed_revenue'])
        self.assertEqual(page['headline']['cost'], 'over')
        self.assertEqual(page['headline']['schedule'], 'behind')
        self.assertAlmostEqual(page['headline']['overrun'], 300.0)
        self.assertEqual(page['cost_types']['total'], summary['actual_cost'], 'Cost types add up to the CVR actual cost')
        lines = {row['code']: row for row in page['progress_billing']}
        self.assertEqual(lines['PH-BOQ-1']['certified'], 150.0)
        self.assertEqual(lines['PH-BOQ-1']['percent'], 10.0)
        self.assertEqual(lines['PH-BOQ-2']['percent'], 0.0)
        wip = {row['id']: row for row in page['wip']}
        self.assertEqual(wip[self.wbs.id]['problems']['forecast_final_cost']['rule'], 'overrun')
        self.assertEqual(wip[self.wbs2.id]['problems'], {})
        self.assertEqual(sum(row['revised_budget'] for row in page['wip']), summary['revised_budget'])
        workspace = self.project.with_user(self.manager).get_jakh_project_workspace()
        cards = {card['key']: card for card in workspace['cards']}
        self.assertEqual(cards['forecast_final_cost']['problem']['rule'], 'overrun')
        self.assertIsNone(cards['forecast_margin']['problem'])
        self.assertTrue({link['key'] for link in page['links']} >= {'boq', 'wbs', 'variations', 'cvr', 'certificates'})

    def test_least_privilege(self):
        """A technical user (no prices) sees the card without figures or red numbers and cannot open a problem."""
        card = self.project.with_user(self.technical).jakh_overview_card
        self.assertFalse(card['figures'])
        self.assertNotIn('health', card)
        self.assertNotIn('contract_value', card)
        with self.assertRaises(AccessError):
            self.env['jakh.construction.control'].with_user(self.technical).action_open_problem(self.project.id, 'overrun')
        strip = self.env['project.project'].with_user(self.technical).get_jakh_overview_summary([])
        self.assertFalse(strip['figures'])
        self.assertEqual(strip['currencies'], [])
        page = self.project.with_user(self.technical).action_jakh_open_overview_page()
        self.assertEqual(page['res_model'], 'project.project', 'Without figure access a card opens the project form')
        self.assertEqual(self.project.with_user(self.manager).action_jakh_open_overview_page()['tag'], 'jakh_project_workspace')

    def test_project_manager_dashboard_sections_use_the_rules(self):
        setup = self.env['jakh.access.setup'].create({
            'name': 'Project health PM', 'login': 'project.health.pm', 'preset_id': self.env.ref('jakh_core.access_preset_project_manager').id,
            'project_scope': 'company', 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id})
        setup.action_preview()
        setup.action_apply()
        centre = self.env['jakh.dashboard'].with_user(setup.target_user_id).get_role_centre(period='twelve_months')
        self.assertEqual(centre['family'], 'projects')
        for key in ('attention', 'health', 'outlook'):
            self.assertIn(key, centre)
        listed = {project['id']: project for project in centre['attention']['projects']}
        self.assertIn(self.project.id, listed)
        self.assertEqual(listed[self.project.id]['status'], 'over_budget')
        health = {row['key']: row for row in centre['health']['rows']}
        self.assertGreaterEqual(health['over_budget']['count'], 1)
        self.assertEqual(sum(row['count'] for row in centre['health']['rows']), centre['health']['total'])
        self.assertEqual(len(centre['outlook']['months']), 12)
        self.assertTrue(self.env['jakh.dashboard'].with_user(setup.target_user_id).set_role_centre_layout(
            'projects', {'order': ['attention', 'reminders', 'kpis', 'health', 'outlook'], 'hidden': []}))
