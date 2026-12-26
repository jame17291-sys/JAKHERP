"""Role centres: figures follow posted documents and the user's own access, for every designation."""
from dateutil.relativedelta import relativedelta
from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestRoleCentre(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        preset = cls.env.ref('jakh_core.access_preset_cfo')
        setup = cls.env['jakh.access.setup'].create({
            'name': 'Role Centre CFO', 'login': 'role.centre.cfo', 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set(company.ids)], 'company_id': company.id})
        setup.action_preview()
        setup.action_apply()
        cls.controller = setup.target_user_id
        cls.staff = new_test_user(cls.env, login='role.centre.staff', groups='base.group_user')

        def account(code, name, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(company.ids)]})

        cls.receivable = account('JRC9001', 'Role centre receivables', 'asset_receivable', True)
        cls.income = account('JRC9002', 'Role centre revenue', 'income')
        cls.journal = cls.env['account.journal'].create({'name': 'Role centre sales', 'code': 'JRCS', 'type': 'sale',
                                                         'company_id': company.id, 'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Role centre customer',
                                                      'property_account_receivable_id': cls.receivable.id})

    def centre(self, user, period='month'):
        return self.env['jakh.dashboard'].with_user(user).get_data(period=period)['role_centre']

    def designated(self, preset):
        setup = self.env['jakh.access.setup'].create({
            'name': 'Role centre ' + preset.name, 'login': 'role.centre.' + preset.code, 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set(self.env.company.ids)], 'company_id': self.env.company.id})
        setup.action_preview()
        setup.action_apply()
        return setup.target_user_id

    def kpi(self, centre, key):
        return next(item for item in centre['kpis'] if item['key'] == key)

    def invoice(self, date, amount):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'company_id': self.env.company.id, 'journal_id': self.journal.id,
            'partner_id': self.customer.id, 'invoice_date': date, 'date': date, 'invoice_date_due': date,
            'invoice_line_ids': [Command.create({'name': 'Certified work', 'quantity': 1, 'price_unit': amount,
                                                'account_id': self.income.id, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def test_controller_sees_month_to_date_comparison_balances_and_reminders(self):
        before = self.centre(self.controller)
        self.assertEqual((before['family'], before['title']), ('finance_exec', ('المدير المالي' if self.env.lang == 'ar_001' else 'Chief Financial Officer (CFO)')))
        self.assertFalse([kpi['key'] for kpi in before['kpis'] if str(kpi['value']) == '-0.0'], 'No negative zero amounts')
        today = fields.Date.context_today(self.env['jakh.dashboard'])
        previous_start = today.replace(day=1) - relativedelta(months=1)
        self.invoice(today, 1000)
        self.invoice(previous_start, 400)
        after = self.centre(self.controller)
        invoiced_before, invoiced = self.kpi(before, 'invoiced'), self.kpi(after, 'invoiced')
        self.assertEqual(invoiced['value'] - invoiced_before['value'], 1000)
        self.assertEqual(invoiced['previous'] - invoiced_before['previous'], 400)
        self.assertEqual(len(invoiced['trend']), 6)
        self.assertEqual(invoiced['trend'][-1]['month'], today.strftime('%Y-%m'))
        receivable_before, receivable = self.kpi(before, 'receivable'), self.kpi(after, 'receivable')
        self.assertEqual(receivable['value'] - receivable_before['value'], 1400)
        self.assertEqual(receivable['overdue'] - receivable_before['overdue'], 400, 'Due today is not overdue')
        overdue = {item['label']: item['count'] for item in after['reminders']}[(
            'فواتير عملاء متأخرة السداد'
            if self.env.lang == 'ar_001' else
            'Overdue customer invoices')]
        self.assertEqual(overdue - {item['label']: item['count'] for item in before['reminders']}[(
            'فواتير عملاء متأخرة السداد'
            if self.env.lang == 'ar_001' else
            'Overdue customer invoices')], 1)
        self.assertTrue(after['reports'])
        self.assertEqual(after['currency'], self.env.company.currency_id.name)

    def test_users_without_a_finance_designation_get_the_shared_overview_only(self):
        self.assertFalse(self.centre(self.staff))
        self.assertFalse(self.centre(self.env.ref('base.user_admin')))

    def test_period_switch_returns_the_same_role_centre_without_the_full_dashboard(self):
        Dashboard = self.env['jakh.dashboard'].with_user(self.controller)
        for period in ('month', 'quarter', 'year', 'twelve_months'):
            # Frozen clock: some gauges filter on "now minus a period".
            with self.subTest(period=period), freeze_time(fields.Datetime.now()):
                self.assertEqual(Dashboard.get_role_centre(period=period), self.centre(self.controller, period))
        portal = new_test_user(self.env, login='role.centre.portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            self.env['jakh.dashboard'].with_user(portal).get_role_centre(period='month')

    def test_every_available_designation_gets_a_well_formed_role_centre(self):
        from odoo.addons.jakh_core.models.dashboard import ROLE_FAMILIES
        units = {'currency', 'count', 'percent', 'index', 'days'}
        presets = self.env['jakh.access.preset'].search([('available', '=', True), ('code', 'in', list(ROLE_FAMILIES))])
        self.assertGreaterEqual(len(presets), 20)
        for preset in presets:
            user = self.controller if preset.code == 'cfo' else self.designated(preset)
            for period in ('month', 'quarter', 'year', 'twelve_months'):
                with self.subTest(designation=preset.code, period=period):
                    centre = self.centre(user, period)
                    self.assertTrue(centre, 'Every designation has its own dashboard')
                    self.assertEqual(centre['family'], ROLE_FAMILIES[preset.code])
                    self.assertEqual(centre['period']['key'], period)
                    self.assertTrue(centre['kpis'] or centre['reminders'])
                    for kpi in centre['kpis']:
                        self.assertTrue({'key', 'label', 'kind', 'value', 'action', 'domain'} <= set(kpi), kpi)
                        self.assertIn(kpi.get('unit', 'currency'), units)
                        self.assertNotEqual(str(kpi['value']), '-0.0')
                        if kpi['kind'] == 'flow':
                            self.assertEqual(len(kpi['trend']), 6 if period == 'month' else 12)
                    for gauge in centre['gauges']:
                        self.assertIn(gauge['unit'], units)
                        self.assertTrue(gauge['value'] is None or isinstance(gauge['value'], (int, float)))
                    for reminder in centre['reminders']:
                        self.assertIsInstance(reminder['count'], int)
                    if centre['chart']:
                        self.assertIn(centre['chart']['kind'], ('bars', 'line'))
                        self.assertTrue(all(point.keys() == {'label', 'value'} for series in centre['chart']['series'] for point in series['points']))

    def test_new_tenders_count_by_received_date_not_entry_time(self):
        tendering = self.designated(self.env.ref('jakh_core.access_preset_tendering_manager'))
        before = self.kpi(self.centre(tendering), 'new_tenders')['value']
        today = fields.Date.context_today(self.env['jakh.dashboard'])
        Leads = self.env['crm.lead'].with_user(tendering)
        fresh, imported = Leads.create([{'name': 'Role centre tender A', 'type': 'opportunity'},
                                        {'name': 'Role centre tender B', 'type': 'opportunity',
                                         'jakh_received_on': today - relativedelta(months=2)}])
        self.assertEqual(fresh.jakh_received_on, today)
        self.assertEqual(self.kpi(self.centre(tendering), 'new_tenders')['value'] - before, 1,
                         'A tender received two months ago and entered today belongs to its received month')

    def test_earned_value_reads_the_latest_cumulative_progress_per_wbs(self):
        """Progress updates are cumulative status observations (P6): a later one replaces the earlier one."""
        planner = self.designated(self.env.ref('jakh_core.access_preset_planner'))
        director = self.designated(self.env.ref('jakh_core.access_preset_director'))
        before = self.centre(planner)
        project = self.env['project.project'].with_user(director).create({'name': 'Role centre EV project', 'company_id': self.env.company.id})
        wbs = self.env['jakh.wbs'].with_user(director).create({'name': 'Frame', 'code': 'RC-EV-01', 'project_id': project.id,
                                                                'budget_amount': 1000})
        wbs.action_release()
        today = fields.Date.context_today(self.env['jakh.dashboard'])
        for index, (planned, earned) in enumerate(((200, 150), (400, 300))):
            progress = self.env['jakh.project.schedule.progress'].with_user(director).create({
                'name': 'Status %d' % index, 'source_system': 'verified', 'external_id': 'RC-EV-%d' % index,
                'source_reference': 'Planner review', 'project_id': project.id, 'wbs_id': wbs.id, 'as_of_date': today,
                'planned_value': planned, 'earned_value': earned, 'progress_percent': earned / 10})
            progress.action_submit()
            progress.action_accept()
        after = self.centre(planner)
        self.assertEqual(self.kpi(after, 'earned')['value'] - self.kpi(before, 'earned')['value'], 300, 'not 150 + 300')
        self.assertEqual(self.kpi(after, 'planned')['value'] - self.kpi(before, 'planned')['value'], 400)
        earned_series = next(series for series in after['chart']['series'] if series['label'] == ('القيمة المكتسبة' if self.env.lang == 'ar_001' else 'Earned value'))
        before_series = next(series for series in before['chart']['series'] if series['label'] == ('القيمة المكتسبة' if self.env.lang == 'ar_001' else 'Earned value'))
        self.assertEqual(earned_series['points'][-1]['value'] - before_series['points'][-1]['value'], 300)

    def test_quarter_and_year_compare_with_the_same_span_last_time(self):
        Dashboard = self.env['jakh.dashboard']
        today = fields.Date.context_today(Dashboard)
        _today, (start, end), (previous_start, previous_end) = Dashboard._jakh_periods('year')
        self.assertEqual((start, end), (today.replace(month=1, day=1), today))
        self.assertEqual(previous_start, start - relativedelta(years=1))
        self.assertLess(previous_end, start)
        _today, (start, _end), (previous_start, _previous_end) = Dashboard._jakh_periods('quarter')
        self.assertEqual(start.month % 3, 1)
        self.assertEqual(previous_start, start - relativedelta(months=3))

    def test_twelve_months_compare_with_the_twelve_before_and_month_to_date_stays_the_default(self):
        """18 November 2026: the last twelve months to today against the twelve months before them; a database
        that is not a demonstration database still opens on the month to date."""
        Dashboard = self.env['jakh.dashboard']
        for today, start, previous_start, previous_end in (
                ('2026-11-18', '2025-11-19', '2024-11-19', '2025-11-18'),
                ('2028-02-29', '2027-03-01', '2026-03-01', '2027-02-28')):
            with self.subTest(today=today), freeze_time(today + ' 12:00:00'):
                _today, (first, last), (before_first, before_last) = Dashboard._jakh_periods('twelve_months')
                self.assertEqual(tuple(map(fields.Date.to_string, (first, last, before_first, before_last))),
                                 (start, today, previous_start, previous_end))
        self.env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database', False)
        self.assertEqual(Dashboard._jakh_default_period(), 'month')
        for missing in (None, False, 'week'):
            with self.subTest(period=missing):
                centre = self.env['jakh.dashboard'].with_user(self.controller).get_data(period=missing)['role_centre']
                self.assertEqual(centre['period']['key'], 'month')
        today = fields.Date.context_today(Dashboard)
        self.invoice(today - relativedelta(months=11), 700)
        centre = self.centre(self.controller, 'twelve_months')
        before = self.centre(self.controller, 'month')
        self.assertEqual(len(self.kpi(centre, 'invoiced')['trend']), 12)
        self.assertGreaterEqual(self.kpi(centre, 'invoiced')['value'] - self.kpi(before, 'invoiced')['value'], 700,
                                'an invoice eleven months ago counts in the last twelve months')

    def test_cash_projection_places_open_invoices_in_their_due_week(self):
        """Performance review, 15 November 2026: two grouped reads replace 26 weekly sums. Week n
        holds documents due from today + 7n; overdue ones fall in the first week, and documents due
        after the thirteenth week are left out."""
        today = fields.Date.context_today(self.env['jakh.dashboard'])

        def projection():
            chart = self.centre(self.controller)['chart']
            self.assertEqual(chart['key'], 'cash_projection')
            points = chart['series'][0]['points']
            self.assertEqual([point['label'] for point in points],
                             [fields.Date.to_string(today + relativedelta(days=7 * week)) for week in range(13)])
            return [point['value'] for point in points]

        before = projection()
        for days, amount in ((-3, 100.0), (7, 7.0), (15, 40.0), (7 * 13 + 5, 5000.0)):
            move = self.env['account.move'].create({
                'move_type': 'out_invoice', 'company_id': self.env.company.id, 'journal_id': self.journal.id,
                'partner_id': self.customer.id, 'invoice_date': today, 'date': today,
                'invoice_date_due': today + relativedelta(days=days),
                'invoice_line_ids': [Command.create({'name': 'Certified work', 'quantity': 1, 'price_unit': amount,
                                                    'account_id': self.income.id, 'tax_ids': [Command.clear()]})]})
            move.action_post()
            self.assertEqual(move.invoice_date_due, today + relativedelta(days=days))
        added = [after - previous for after, previous in zip(projection(), before)]
        for week, expected in enumerate([100.0, 107.0] + [147.0] * 11):
            with self.subTest(week=week):
                self.assertAlmostEqual(added[week], expected, places=2)

    def test_users_save_only_known_layouts_for_themselves(self):
        Dashboard = self.env['jakh.dashboard'].with_user(self.controller)
        Dashboard.set_role_centre_layout('finance_exec', {'order': ['reminders', 'kpis'], 'hidden': ['chart']})
        layout = self.centre(self.controller)['layout']
        self.assertEqual(layout, {'order': ['reminders', 'kpis'], 'hidden': ['chart']})
        self.assertFalse(self.staff.jakh_role_centre_layout)
        for family, value in (('unknown', {}), ('finance_exec', {'order': ['<script>']}), ('finance_exec', {'hidden': 'chart'}),
                              ('finance_exec', {'order': ['kpis'] * 100})):
            with self.subTest(family=family, value=value), self.assertRaises(ValidationError):
                Dashboard.set_role_centre_layout(family, value)

    def test_administrators_may_view_any_role_centre_and_nobody_else_may(self):
        """9 December 2026: a system administrator without a designation keeps the shared overview (as above) and may
        pick any role centre to view; the pick is ignored for everyone else."""
        admin = new_test_user(self.env, login='role.centre.admin', groups='base.group_user,base.group_system')
        Dashboard = self.env['jakh.dashboard'].with_user(admin)
        data = Dashboard.get_data(period='month')
        families = [choice['family'] for choice in data['role_choices']]
        self.assertIn('leadership', families)
        self.assertIn('procurement', families)
        self.assertFalse(data['role_centre'])
        centre = Dashboard.get_role_centre(period='month', role_family='procurement')
        self.assertEqual(centre['family'], 'procurement')
        self.assertEqual(centre['title'], ('المشتريات' if self.env.lang == 'ar_001' else 'Procurement'))
        self.assertFalse(Dashboard.get_role_centre(period='month', role_family='nonsense'))
        self.assertEqual(Dashboard.get_role_centre(period='month', role_family='leadership')['family'], 'leadership')
        # Everyone else: no choices, and a requested role changes nothing.
        controller = self.env['jakh.dashboard'].with_user(self.controller)
        self.assertEqual(controller.get_data(period='month')['role_choices'], [])
        self.assertEqual(controller.get_role_centre(period='month', role_family='procurement')['family'], 'finance_exec')
        staff = self.env['jakh.dashboard'].with_user(self.staff)
        self.assertFalse(staff.get_role_centre(period='month', role_family='leadership'))

    def test_site_role_centre_opens_for_a_user_who_reads_material_requests(self):
        """10 December 2026 (live role-centre fix): the site centre counted material requests by an approval date they
        do not have, so it failed for anyone who may read them, such as an administrator picking it, and the dashboard
        with it. It counts approved requests on the day the site needs them."""
        admin = new_test_user(self.env, login='role.centre.site.admin',
                              groups='base.group_user,base.group_system,jakh_core.group_project_manager')
        Dashboard = self.env['jakh.dashboard'].with_user(admin)
        self.assertTrue(Dashboard.env['jakh.material.request'].has_access('read'))
        for period in ('month', 'quarter', 'year', 'twelve_months'):
            with self.subTest(period=period):
                centre = Dashboard.get_role_centre(period=period, role_family='site')
                self.assertEqual(centre['family'], 'site')
                self.assertIn('material_requests', [kpi['key'] for kpi in centre['kpis']])
                self.assertIn('requests_issued', [gauge['key'] for gauge in centre['gauges']])

    def test_dashboard_box_orders_are_each_users_own_and_checked(self):
        """9 December 2026: home apps, area cards and report topics keep each person's dragged order."""
        Users = self.env['res.users'].with_user(self.controller)
        Users.set_jakh_page_order('home', ['jakh_core.menu_finance', '42'])
        Users.set_jakh_page_order('area:jakh_core.menu_administration', ['jakh_core.menu_users'])
        self.assertEqual(self.controller.jakh_page_orders, {'home': ['jakh_core.menu_finance', '42'],
                                                            'area:jakh_core.menu_administration': ['jakh_core.menu_users']})
        self.assertFalse(self.staff.jakh_page_orders)
        Users.set_jakh_page_order('home', [])
        self.assertEqual(self.controller.jakh_page_orders, {'area:jakh_core.menu_administration': ['jakh_core.menu_users']})
        for page, order in (('settings', []), ('area:<script>', []), ('home', 'apps'), ('home', ['a', 'a']),
                            ('home', ['<b>']), ('home', [7]), ('home', ['k%d' % n for n in range(201)])):
            with self.subTest(page=page, order=order), self.assertRaises(ValidationError):
                Users.set_jakh_page_order(page, order)
