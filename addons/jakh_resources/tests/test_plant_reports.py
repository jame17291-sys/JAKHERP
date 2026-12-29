"""Operators, plant reports and the plant role centre (1 November 2026, plan E7; owner decisions 2 and 14; critique 17,
38, 42 and 46). Fresh synthetic database only: lifting equipment is booked only with an operator holding valid licences
and while its inspection is valid, on every path that allocates; other plant needing licences warns; fuel inside the
rate goes to the plant-repairs location with no project; utilisation comes from approved site diaries; the plant team
reads hours and units, never amounts; recovery against ownership cost and cost by machine are for financial roles;
custody and the recharge log list what projects hold and were charged; the reports reach their designations under
their menu names.

The review fixes add: a certificate renewed as a new hr_skills row continues it; a lifting type naming no licence is
booked with a warning and listed in the plant role centre, and a company lifting machine is never worked by "the
supplier's operator"; the operator of an approved request line is named in the line's own dialog; fuel issues are
read on readable projects only, are fuel from a company store, and keep their stock moves; leased plant shows no
over (under) recovery; the recharge log tells accepted charges from those waiting for Finance and its accepted
amounts are the ledger's internal hire cost; the menus match the access rows."""
import importlib.util
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.addons.jakh_operations.tests.test_late_prices import an_hour_passes, bill_late, receive_unbilled
from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.safe_eval import safe_eval


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestPlantReports(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.plantrep.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.stores = user('stores', 'jakh_core.group_storekeeper')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA plant reports site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA reports plant cost', 'code': 'QPR901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA reports plant recovered', 'code': 'QPR902', 'account_type': 'expense', 'company_ids': accounts})
        cls.inventory = Account.create({'name': 'QA reports inventory', 'code': 'QPR903', 'account_type': 'asset_current', 'company_ids': accounts})
        cls.repairs_expense = Account.create({'name': 'QA reports plant repairs and fuel', 'code': 'QPR904', 'account_type': 'expense',
                                              'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA reports plant charges', 'code': 'QPRJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        stock_journal = cls.env['account.journal'].create({'name': 'QA reports valuation', 'code': 'QPRV', 'type': 'general',
                                                           'company_id': cls.company.id})
        plan = cls.env['account.analytic.plan'].create({'name': 'QA reports departments'})
        centre = cls.env['account.analytic.account'].create({'name': 'QA reports plant department', 'plan_id': plan.id,
                                                             'company_id': cls.company.id})
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False, 'jakh_plant_analytic_account_id': centre.id,
                           'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        Project = cls.env['project.project'].with_user(cls.director)
        cls.project = Project.create({'name': 'QA plant reports tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                      'user_id': cls.pm.id})
        cls.other = Project.create({'name': 'QA plant reports villas', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                    'user_id': cls.pm.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        cls.wbs = Wbs.create({'name': 'QA reports frame', 'code': 'QA-PRP-F', 'project_id': cls.project.id, 'budget_amount': 900000})
        cls.other_wbs = Wbs.create({'name': 'QA reports villas frame', 'code': 'QA-PRP-V', 'project_id': cls.other.id, 'budget_amount': 900000})
        (cls.wbs | cls.other_wbs).action_release()
        # A crane operator's licence, a certification with validity dates (hr_skills).
        cls.certificates = cls.env['hr.skill.type'].create({
            'name': 'QA lifting certificates', 'is_certification': True,
            'skill_ids': [Command.create({'name': 'QA crane operator licence'}), Command.create({'name': 'QA excavator ticket'})],
            'skill_level_ids': [Command.create({'name': 'QA certified', 'level_progress': 100, 'default_level': True})]})
        cls.crane_licence = cls.certificates.skill_ids.filtered(lambda skill: skill.name == 'QA crane operator licence')
        cls.excavator_ticket = cls.certificates.skill_ids - cls.crane_licence
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.excavators = cls.env.ref('jakh_resources.equipment_type_excavators')
        cls.cranes.jakh_skill_ids = cls.crane_licence
        cls.excavators.jakh_skill_ids = cls.excavator_ticket
        cls.certified = cls.operator('QA certified crane operator', date(2026, 1, 1), date(2027, 12, 31))
        cls.certified_two = cls.operator('QA second certified operator', date(2026, 6, 1), False)
        cls.lapsing = cls.operator('QA operator lapsing in November', date(2025, 11, 11), date(2026, 11, 10))
        cls.uncertified = cls.operator('QA operator without a licence', None, None)
        cls.supplier = cls.env['res.partner'].create({'name': 'QA reports crane hire'})
        cls.crane, cls.crane_two, cls.crane_three = (cls.machine(name) for name in ('QA reports crane', 'QA reports crane two',
                                                                                     'QA reports crane three'))
        cls.excavator = cls.machine('QA reports excavator', cls.excavators)
        cls.hired = cls.machine('QA reports hired crane')
        cls.hired.jakh_resource_ids.write({'ownership': 'hired_in', 'owner_partner_id': cls.supplier.id})
        cls.Entry = cls.env['jakh.project.control.entry']

    @classmethod
    def operator(cls, name, valid_from, valid_to):
        employee = cls.env['hr.employee'].create({'name': name, 'company_id': cls.company.id})
        if valid_from:
            cls.env['hr.employee.skill'].create({
                'employee_id': employee.id, 'skill_type_id': cls.certificates.id, 'skill_id': cls.crane_licence.id,
                'skill_level_id': cls.certificates.skill_level_ids.id, 'valid_from': valid_from, 'valid_to': valid_to})
        return employee

    @classmethod
    def machine(cls, name, category=None):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': (category or cls.cranes).id,
                                                             'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-PRP-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    def booking(self, equipment, start=None, end=None, project=None, **values):
        return self.env['jakh.resource.assignment'].with_user(self.pm).create({
            'name': 'QA hire ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': (project or self.project).id,
            'wbs_id': (self.other_wbs if project == self.other else self.wbs).id, 'start_at': start or dubai(date(2026, 10, 20)),
            'end_at': end or dubai(date(2026, 11, 21)), 'site_reference': 'QA plot', **values})

    def card(self, **values):
        rate = self.env['jakh.equipment.rate'].with_user(self.finance).create({'basis': 'day', 'unit_rate': 1000, 'date_from': date(2026, 8, 1),
                                                                                **values})
        rate.action_submit()
        rate.with_user(self.controller).action_approve()
        return rate

    def diary(self, day, equipment, worked, idle=0.0, cause=False, approve=True):
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': self.project.id, 'date': day, 'work_done': 'QA lifting steel',
            'manpower_line_ids': [Command.create({'trade': 'Riggers', 'count': 2})],
            'equipment_line_ids': [Command.create({'equipment_id': equipment.id, 'hours': worked, 'idle_hours': idle, 'idle_cause': cause})]})
        diary.with_user(self.engineer).action_submit()
        if approve:
            diary.with_user(self.pm).action_approve()
        return diary

    def person(self, code, login, projects=None):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        scope = {'project_scope': 'assigned', 'project_ids': [Command.set(projects.ids)]} if projects else {'project_scope': 'company'}
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, **scope, 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic plant reports acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def visible(self, user):
        return {key for key in self.env['ir.ui.menu'].with_user(user).load_menus(False) if isinstance(key, int)}

    def hub(self, user):
        sections = self.env['jakh.report.catalogue'].with_user(user).with_context(lang='en_US').get_catalogue()
        return {entry['code'] for section in sections for entry in section['entries']}

    def stock_setup(self):
        """Perpetual valuation, the plant-repairs consumption location, diesel (under Fuel and lubricants) and a spare
        part in the main store."""
        valuation = {'jakh_tracking_class': 'consumable', 'property_valuation': 'real_time', 'property_cost_method': 'standard',
                     'property_stock_valuation_account_id': self.inventory.id, 'property_account_expense_categ_id': self.repairs_expense.id}
        Category = self.env['product.category']
        fuel = Category.create({'name': 'QA reports diesel', 'parent_id': self.env.ref('jakh_operations.product_category_fuel').id,
                                **valuation})
        parts = Category.create({'name': 'QA reports spare parts', **valuation})
        Product = self.env['product.product']
        diesel = Product.create({'name': 'QA diesel', 'type': 'consu', 'is_storable': True, 'standard_price': 3, 'categ_id': fuel.id})
        filter_ = Product.create({'name': 'QA crane hydraulic filter', 'type': 'consu', 'is_storable': True, 'standard_price': 25,
                                  'categ_id': parts.id})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        warehouse.int_type_id.write({'active': True})
        self.env['stock.location'].create({'name': 'QA reports plant repairs', 'usage': 'inventory', 'company_id': self.company.id,
                                           'valuation_account_id': self.repairs_expense.id, 'jakh_plant_repairs': True})
        Quant = self.env['stock.quant']
        Quant._update_available_quantity(diesel, warehouse.lot_stock_id, 5000)
        Quant._update_available_quantity(filter_, warehouse.lot_stock_id, 10)
        return diesel, filter_, warehouse

    # ------------------------------------------------------------------ operators (decision 14)

    def test_lifting_equipment_needs_an_operator_with_a_valid_certificate(self):
        self.assertTrue(self.cranes._jakh_is_lifting() and self.env.ref('jakh_resources.equipment_category_lifting_gear')._jakh_is_lifting())
        self.assertFalse(self.excavators._jakh_is_lifting())
        refusals = {
            'no operator': {},
            'not named': {'operator_mode': 'own'},
            'no licence': {'operator_mode': 'own', 'operator_employee_id': self.uncertified.id},
            # Valid until 10 November, before the booking ends on 20 November.
            'lapsing': {'operator_mode': 'own', 'operator_employee_id': self.lapsing.id},
            # A company crane is worked by our operator, never "the supplier's".
            'supplier on our crane': {'operator_mode': 'supplier'},
        }
        for label, values in refusals.items():
            booking = self.booking(self.crane, **values)
            with self.subTest(label), self.assertRaisesRegex(UserError, 'معدات رفع|آليات الشركة' if self.env.lang == 'ar_001' else 'Lifting equipment|company plant'), self.cr.savepoint():
                booking.with_user(self.pm).action_approve()
            self.assertEqual(booking.state, 'draft')
            booking.with_user(self.pm).action_cancel()
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')):
            self.booking(self.crane, operator_mode='own', operator_employee_id=self.lapsing.id).with_user(self.pm).action_approve()
        # Booked only while the certificate is valid, the same operator passes.
        short = self.booking(self.crane, end=dubai(date(2026, 11, 11)), operator_mode='own', operator_employee_id=self.lapsing.id)
        short.with_user(self.pm).action_approve()
        self.assertEqual(short.state, 'approved')
        short.with_user(self.pm).action_cancel()
        # A renewal is a new hr_skills row: from the day after the old certificate ends, it continues it (review fix);
        # a day without a certificate between them still refuses.
        renewing = self.operator('QA operator renewing in November', date(2025, 11, 11), date(2026, 11, 10))
        Skill = self.env['hr.employee.skill']
        renewal = {'employee_id': renewing.id, 'skill_type_id': self.certificates.id, 'skill_id': self.crane_licence.id,
                   'skill_level_id': self.certificates.skill_level_ids.id}
        gap = Skill.create({**renewal, 'valid_from': date(2026, 11, 12), 'valid_to': date(2027, 11, 11)})
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')), self.cr.savepoint():
            self.booking(self.crane, operator_mode='own', operator_employee_id=renewing.id).with_user(self.pm).action_approve()
        gap.unlink()
        Skill.create({**renewal, 'valid_from': date(2026, 11, 11), 'valid_to': date(2027, 11, 10)})
        renewed = self.booking(self.crane, operator_mode='own', operator_employee_id=renewing.id)
        renewed.with_user(self.pm).action_approve()
        self.assertEqual(renewed.state, 'approved')
        renewed.with_user(self.pm).action_cancel()
        # A lifting type naming no licence cannot be checked: booked, with a warning in its history; but a company lifting
        # machine is never worked by the supplier's operator, licences or not (review fix).
        towers = self.env.ref('jakh_resources.equipment_type_tower_cranes')
        self.assertFalse(towers._jakh_skills())
        tower = self.machine('QA reports tower crane', towers)
        with self.assertRaisesRegex(UserError, ('آليات الشركة' if self.env.lang == 'ar_001' else 'company plant')), self.cr.savepoint():
            self.booking(tower, operator_mode='supplier').with_user(self.pm).action_approve()
        unchecked = self.booking(tower)
        unchecked.with_user(self.pm).action_approve()
        self.assertEqual(unchecked.state, 'approved')
        self.assertIn(('أي رخصة مشغّل' if self.env.lang == 'ar_001' else 'name no operator licence'), ' '.join(unchecked.message_ids.mapped('body')))
        unchecked.with_user(self.pm).action_cancel()
        booking = self.booking(self.crane, operator_mode='own', operator_employee_id=self.certified.id)
        booking.with_user(self.pm).action_approve()
        self.assertEqual((booking.state, booking.operator_employee_id), ('approved', self.certified))
        # Another operator on the allocated booking is checked from today, and audited; the rest stays frozen.
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')), self.cr.savepoint():
            booking.with_user(self.pm).write({'operator_employee_id': self.lapsing.id})
        booking.with_user(self.pm).write({'operator_employee_id': self.certified_two.id})
        events = self.env['jakh.audit.event'].search([('resource_model', '=', booking._name), ('resource_id', '=', booking.id),
                                                      ('operation', '=', 'resource_allocation.operator_changed')])
        self.assertEqual((len(events), events.actor_id), (1, self.pm))
        with self.assertRaises(UserError), self.cr.savepoint():
            booking.with_user(self.pm).write({'site_reference': 'QA another plot'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            booking.with_user(self.plant).write({'operator_employee_id': self.certified.id})
        # A hired unit worked by the supplier's operator (wet hire) carries the supplier's certificates.
        self.booking(self.hired, operator_mode='supplier').with_user(self.pm).action_approve()
        # The inspection of lifting equipment: a booking running past it is refused; no date, no check (Phase 3).
        self.crane_two.jakh_inspection_valid_until = date(2026, 11, 15)
        with self.assertRaisesRegex(UserError, 'فحصها صالح حتى' if self.env.lang == 'ar_001' else 'inspection is valid until'):
            self.booking(self.crane_two, operator_mode='own', operator_employee_id=self.certified.id).with_user(self.pm).action_approve()
        self.crane_two.jakh_inspection_valid_until = date(2027, 5, 31)
        self.booking(self.crane_two, operator_mode='own', operator_employee_id=self.certified.id).with_user(self.pm).action_approve()
        # Other plant needing a licence warns in the booking's history instead (decision 14 blocks lifting only).
        excavator = self.booking(self.excavator)
        excavator.with_user(self.pm).action_approve()
        self.assertEqual(excavator.state, 'approved')
        self.assertIn('QA excavator ticket', ' '.join(excavator.message_ids.mapped('body')))
        # The sourcing of an equipment request names the operator, which Fulfil carries onto the booking.
        request = self.env['jakh.equipment.request'].with_user(self.pm).create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'required_date': date(2026, 11, 5), 'reason': 'QA roof steel',
            'line_ids': [Command.create({'equipment_category_id': self.cranes.id, 'wbs_id': self.wbs.id, 'date_from': date(2026, 11, 5),
                                         'date_to': date(2026, 11, 20), 'operator_mode': 'own'})]})
        line = request.line_ids
        line.with_user(self.plant).write({'source': 'own_fleet', 'source_resource_ids': [Command.set(self.crane_three.jakh_resource_ids.ids)]})
        with self.assertRaisesRegex(UserError, ('معدات رفع' if self.env.lang == 'ar_001' else 'Lifting equipment')), self.cr.savepoint():
            line.with_user(self.plant)._jakh_check_sourcing()
        line.with_user(self.plant).write({'operator_employee_id': self.lapsing.id})
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')), self.cr.savepoint():
            line.with_user(self.plant)._jakh_check_sourcing()
        line.with_user(self.plant).write({'operator_employee_id': self.certified.id})
        line.with_user(self.plant)._jakh_check_sourcing()
        self.assertEqual(line._jakh_operator_values(), {'operator_mode': 'own', 'operator_employee_id': self.certified.id})
        # Approved, the plant team (who reads the request and writes its lines) names another operator in the line's own
        # dialog until the line is fulfilled; nothing else changes there. Fulfil books the unit with that operator.
        request.with_user(self.pm).action_submit()
        request.with_user(self.director).action_approve()
        request.with_user(self.plant).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertFalse(request.with_user(self.plant).has_access('write'))
        action = line.with_user(self.plant).action_jakh_open()
        self.assertEqual((action['res_model'], action['res_id'], action['target']), (line._name, line.id, 'new'))
        with Form(line.with_user(self.plant), view=action['views'][0][0]) as dialog:
            self.assertTrue(dialog._get_modifier('date_to', 'readonly'))
            self.assertFalse(dialog._get_modifier('operator_employee_id', 'readonly'))
            dialog.operator_employee_id = self.certified_two
        self.assertEqual(line.operator_employee_id, self.certified_two)
        with self.assertRaisesRegex(UserError, 'تم البتّ' if self.env.lang == 'ar_001' else 'decided'), self.cr.savepoint():
            line.with_user(self.plant).write({'date_to': date(2026, 11, 25)})
        request.with_user(self.plant).action_fulfil()
        fulfilled = line.sudo().assignment_ids
        self.assertEqual((fulfilled.state, fulfilled.operator_mode, fulfilled.operator_employee_id), ('approved', 'own', self.certified_two))
        with self.assertRaisesRegex(UserError, 'تم البتّ' if self.env.lang == 'ar_001' else 'decided'), self.cr.savepoint():
            line.with_user(self.plant).write({'operator_employee_id': self.certified.id})

    # ------------------------------------------------------------------ Q05 utilisation from approved diaries

    def test_utilisation_comes_from_approved_site_diaries(self):
        booking = self.booking(self.crane, operator_mode='own', operator_employee_id=self.certified.id)
        booking.with_user(self.pm).action_approve()
        self.diary(date(2026, 10, 26), self.crane, 6, 2, 'no_work')
        self.diary(date(2026, 10, 27), self.crane, 8)
        self.diary(date(2026, 10, 28), self.crane, 3, 5, 'client')
        # Not approved yet: not counted.
        self.diary(date(2026, 10, 29), self.crane, 1, 7, 'no_work', approve=False)
        Utilisation = self.env['jakh.plant.utilisation'].with_user(self.plant)
        rows = Utilisation.search([('equipment_id', '=', self.crane.id)], order='date')
        self.assertEqual([(row.worked_hours, row.idle_hours, row.utilisation) for row in rows], [(6, 2, 75), (8, 0, 100), (3, 5, 37.5)])
        self.assertEqual((sum(rows.mapped('no_work_hours')), sum(rows.mapped('client_hours')), sum(rows.mapped('standby_hours'))), (2, 5, 5))
        # A group's utilisation divides its summed hours: 17 worked of 24 recorded.
        [(category, utilisation, worked, recorded)] = Utilisation._read_group(
            [('equipment_id', '=', self.crane.id)], ['category_id'], ['utilisation:sum', 'worked_hours:sum', 'recorded_hours:sum'])
        self.assertEqual((category, round(utilisation, 2), worked, recorded),
                         (self.env.ref('jakh_resources.equipment_category_lifting'), 70.83, 17, 24))
        # Quantities only for the plant team (decision 2): the report has no amounts at all.
        self.assertFalse([name for name, field in Utilisation.fields_get().items() if field['type'] == 'monetary'])
        # A project manager limited to another project sees none of these hours.
        villas_pm = self.person('project_manager', 'qa.plantrep.pm.villas', projects=self.other)
        self.assertFalse(self.env['jakh.plant.utilisation'].with_user(villas_pm).search([('equipment_id', '=', self.crane.id)]))
        # The plant role centre measures utilisation over the last 30 days from the same hours.
        plant_manager = self.person('plant_manager', 'qa.plantrep.plant.centre')
        centre = self.env['jakh.dashboard'].with_user(plant_manager).get_data(period='month')['role_centre']
        gauges = {gauge['key']: gauge['value'] for gauge in centre['gauges']}
        self.assertEqual(round(gauges['utilisation'], 2), 70.83)

    # ------------------------------------------------------------------ Q06 recovery and Q07 cost by machine (financial only)

    def test_a_late_supplier_price_reaches_the_fuel_of_a_machine(self):
        diesel, _filter, warehouse = self.stock_setup()
        category = diesel.categ_id.copy({'name': 'QA new diesel', 'property_cost_method': 'average'})
        diesel = self.env['product.product'].create({'name': 'QA new diesel', 'type': 'consu', 'is_storable': True, 'categ_id': category.id})
        order = receive_unbilled(self.env, diesel, 1000, 3)
        self.card(resource_id=self.crane.jakh_resource_ids.id, includes_fuel=True)
        self.booking(self.crane, operator_mode='own', operator_employee_id=self.certified.id).with_user(self.pm).action_approve()
        issue = self.env['jakh.plant.fuel.issue'].with_user(self.stores).create({
            'equipment_id': self.crane.id, 'product_id': diesel.id, 'quantity': 200})
        issue.with_user(self.stores).action_jakh_issue()
        an_hour_passes(self.env, diesel)
        facts = self.Entry.search_count([])
        bill_late(self.env, order, 3.5, self.finance)
        self.assertEqual((issue.sudo().cost, self.Entry.search_count([])), (700, facts))
        spent = self.env['account.move.line'].search([('account_id', '=', self.repairs_expense.id), ('parent_state', '=', 'posted')])
        self.assertEqual(sum(spent.mapped('balance')), 700)

    def test_recovery_against_ownership_cost_is_for_financial_roles_only(self):
        diesel, filter_, warehouse = self.stock_setup()
        # Internal hire at 1,000 a day, two months charged and accepted by Finance; a leased crane (decision 12) too.
        self.card(resource_id=self.crane.jakh_resource_ids.id, includes_fuel=True)
        booking = self.booking(self.crane, start=dubai(date(2026, 9, 1)), end=dubai(date(2026, 12, 31)), operator_mode='own',
                               operator_employee_id=self.certified.id)
        booking.with_user(self.pm).action_approve()
        leased = self.machine('QA reports leased crane')
        leased.jakh_resource_ids.write({'ownership': 'leased', 'owner_partner_id': self.supplier.id})
        self.card(resource_id=leased.jakh_resource_ids.id)
        leased_booking = self.booking(leased, start=dubai(date(2026, 9, 1)), end=dubai(date(2026, 12, 31)), operator_mode='own',
                                      operator_employee_id=self.certified_two.id)
        leased_booking.with_user(self.pm).action_approve()
        self.env['jakh.resource.charge'].with_user(self.plant).action_jakh_prepare_charges()
        charges = booking.charge_ids
        self.assertEqual(len(charges), 2)
        (charges | leased_booking.charge_ids).feed_id.with_user(self.finance).action_accept()
        self.env.invalidate_all()
        # Fuel inside its rate: stores issue it to the plant-repairs location, with no project fact (critique 42).
        Fuel = self.env['jakh.plant.fuel.issue']
        issue = Fuel.with_user(self.stores).create({'equipment_id': self.crane.id, 'product_id': diesel.id, 'quantity': 200})
        facts_before = self.Entry.search_count([])
        with self.assertRaises(AccessError), self.cr.savepoint():
            issue.with_user(self.plant).action_jakh_issue()
        # Only fuel, and only from the yard or a company store: never other stock, nor a project's site store (review fix).
        not_fuel = Fuel.with_user(self.stores).create({'equipment_id': self.crane.id, 'product_id': filter_.id, 'quantity': 1})
        with self.assertRaisesRegex(UserError, ('ليس وقودًا' if self.env.lang == 'ar_001' else 'is not fuel')), self.cr.savepoint():
            not_fuel.with_user(self.stores).action_jakh_issue()
        self.project.with_user(self.director).action_jakh_create_store()
        from_site = Fuel.with_user(self.stores).create({'equipment_id': self.crane.id, 'product_id': diesel.id, 'quantity': 10,
                                                        'location_id': self.project.jakh_warehouse_id.lot_stock_id.id})
        with self.assertRaisesRegex(UserError, ('مخزن موقع' if self.env.lang == 'ar_001' else 'site store')), self.cr.savepoint():
            from_site.with_user(self.stores).action_jakh_issue()
        # R44: a draft issue is a record of its own; only the ERP administrator deletes it.
        with self.assertRaisesRegex(AccessError, ('اطلب من المسؤول إزالته' if self.env.lang == 'ar_001' else 'Ask an administrator to remove it')), self.cr.savepoint():
            (not_fuel | from_site).with_user(self.stores).unlink()
        (not_fuel | from_site).sudo().unlink()
        issue.with_user(self.stores).action_jakh_issue()
        self.assertEqual((issue.state, issue.project_id, issue.sudo().cost, issue.issued_by), ('issued', self.project, 600, self.stores))
        self.assertEqual(self.Entry.search_count([]), facts_before)
        self.assertEqual(issue.sudo().move_id.location_dest_id.jakh_plant_repairs, True)
        self.assertNotIn('cost', Fuel.with_user(self.plant).fields_get())
        # Its move keeps the issue Q06 counts as fuel: a stock user cannot move the link (review fix).
        for value in (False, issue.id):
            with self.subTest(value=value), self.assertRaises(AccessError), self.cr.savepoint():
                issue.sudo().move_id.with_user(self.stores).write({'jakh_fuel_issue_id': value})
        # The issue names the project the machine was booked to: only stores, the plant team, Finance, Directors and
        # auditors read issues, on projects they may read, as the where-is withholds the name (review fix).
        self.assertEqual(Fuel.with_user(self.plant).search([('equipment_id', '=', self.crane.id)]), issue)
        for user in (self.engineer, self.pm):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                Fuel.with_user(user).search([])
        self.assertNotIn('jakh_fuel_issue_ids', self.env['maintenance.equipment'].with_user(self.engineer).fields_get())
        villas_stores = self.person('storekeeper', 'qa.plantrep.stores.villas', projects=self.other)
        self.assertFalse(Fuel.with_user(villas_stores).search([('equipment_id', '=', self.crane.id)]))
        self.assertFalse(self.crane.with_user(villas_stores).jakh_fuel_issue_ids)
        # A rate without fuel leaves it with the project, and hired units are fuelled under their hire.
        self.card(resource_id=self.crane_two.jakh_resource_ids.id, includes_fuel=False)
        self.booking(self.crane_two, operator_mode='own', operator_employee_id=self.certified.id).with_user(self.pm).action_approve()
        for machine in (self.crane_two, self.hired):
            refused = Fuel.with_user(self.stores).create({'equipment_id': machine.id, 'product_id': diesel.id, 'quantity': 50})
            with self.subTest(machine=machine.name), self.assertRaisesRegex(UserError, 'طلب مواد للموقع' if self.env.lang == 'ar_001' else 'material request'), self.cr.savepoint():
                refused.with_user(self.stores).action_jakh_issue()
        # Repair parts issued to the crane's maintenance request.
        team = self.env['maintenance.team'].create({'name': 'QA Repairs', 'company_id': self.company.id})
        request = self.env['maintenance.request'].create({'maintenance_team_id': team.id, 'name': 'QA crane hydraulics', 'equipment_id': self.crane.id,
                                                          'maintenance_type': 'corrective'})
        self.env['jakh.maintenance.part'].create({'request_id': request.id, 'product_id': filter_.id, 'quantity': 4})
        request.with_user(self.stores).action_jakh_issue_parts()
        # Posted depreciation of the crane's fixed asset.
        asset = self.env['jakh.fixed.asset'].with_user(self.finance).create({
            'name': 'QA reports crane', 'equipment_id': self.crane.id, 'acquisition_date': date(2026, 7, 15), 'acquisition_value': 360000,
            'useful_life_months': 60, 'asset_account_id': self.env['account.account'].create({
                'name': 'QA reports cranes', 'code': 'QPR100', 'account_type': 'asset_fixed', 'company_ids': [Command.set(self.company.ids)]}).id,
            'accumulated_account_id': self.env['account.account'].create({
                'name': 'QA reports cranes depreciated', 'code': 'QPR101', 'account_type': 'asset_fixed',
                'company_ids': [Command.set(self.company.ids)]}).id,
            'expense_account_id': self.env['account.account'].create({
                'name': 'QA reports crane depreciation', 'code': 'QPR600', 'account_type': 'expense_depreciation',
                'company_ids': [Command.set(self.company.ids)]}).id,
            'journal_id': self.journal.id})
        asset.with_user(self.finance).action_confirm()
        asset.with_user(self.finance).action_prepare_entries().sudo().action_post()
        self.env.invalidate_all()
        posted = asset.line_ids.filtered(lambda line: line.state == 'posted')
        self.assertTrue(posted)
        Recovery = self.env['jakh.plant.recovery']
        # Leased plant: its lease payments are not linked to the machine, so no over (under) recovery is shown for it,
        # rather than all it recovers (review fix).
        leased_rows = Recovery.with_user(self.finance).search([('equipment_id', '=', leased.id)])
        self.assertEqual(sum(leased_rows.mapped('recovered_amount')), sum(leased_booking.charge_ids.mapped('amount')))
        self.assertTrue(leased_rows and not any(leased_rows.mapped('cost_complete')))
        [(leased_net,)] = Recovery.with_user(self.finance)._read_group([('equipment_id', '=', leased.id)], aggregates=['net_recovery:sum'])
        self.assertFalse(leased_net)
        rows = Recovery.with_user(self.finance).search([('equipment_id', '=', self.crane.id)])
        self.assertTrue(all(rows.mapped('cost_complete')))
        recovered = {row.date: row.recovered_amount for row in rows if row.recovered_amount}
        self.assertEqual(recovered, {charge.posting_date.replace(day=1): charge.amount for charge in charges})
        november = rows.filtered(lambda row: row.date == date(2026, 11, 1))
        self.assertEqual((november.fuel_amount, november.repairs_amount), (600, 100))
        self.assertAlmostEqual(sum(rows.mapped('depreciation_amount')), sum(posted.mapped('amount')), places=2)
        self.assertAlmostEqual(sum(rows.mapped('net_recovery')),
                               sum(charges.mapped('amount')) - 600 - 100 - sum(posted.mapped('amount')), places=2)
        # The plant team never reads it (decision 2, critique 17); nor do project managers.
        for user in (self.plant, self.pm):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                Recovery.with_user(user).search([])
        # Plant cost by machine (Q07): the ledger's facts that name the machine, for people with financial data.
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_plant_cost_by_machine')
        facts = self.Entry.with_user(self.pm).search(safe_eval(action['domain']) + [('entry_type', '=', 'actual_cost')])
        self.assertEqual(set(facts.mapped('equipment_id')), {self.crane, leased})
        self.assertAlmostEqual(sum(facts.mapped('amount')), sum((charges | leased_booking.charge_ids).mapped('amount')), places=2)
        with self.assertRaises(AccessError):
            self.Entry.with_user(self.plant).search(safe_eval(action['domain']))
        # C07 tells accepted charges from those waiting for Finance: the accepted ones are, per project, the ledger's
        # internal hire cost; the role centre counts them by the day they posted (review fix).
        self.env['jakh.resource.charge'].with_user(self.plant).action_jakh_prepare_charges()
        waiting = self.env['jakh.resource.charge'].sudo().search([('state', '=', 'prepared')])
        self.assertTrue(waiting)
        Log = self.env['jakh.plant.recharge.log'].with_user(self.finance)
        logged = Log.search([('kind', '=', 'charge'), ('project_id', '=', self.project.id)])
        self.assertEqual(set(logged.filtered(lambda row: row.charge_state == 'prepared').charge_id), set(waiting))
        accepted = logged.filtered(lambda row: row.charge_state == 'accepted')
        ledger = self.Entry.search([('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost'),
                                    ('cost_source', '=', 'internal_hire')])
        self.assertAlmostEqual(sum(accepted.mapped('amount')), sum(ledger.mapped('amount')), places=2)
        self.assertAlmostEqual(sum(accepted.mapped('amount')), sum((charges | leased_booking.charge_ids).mapped('amount')), places=2)
        kpis = {kpi['key']: kpi['value'] for kpi in self.env['jakh.dashboard'].with_user(self.finance)._jakh_plant_hire_kpis('year')}
        self.assertAlmostEqual(kpis['hire_charged'], sum(accepted.mapped('amount')), places=2)

    # ------------------------------------------------------------------ role centre, menus and catalogue

    def test_plant_role_centre_reports_and_menus(self):
        plant_manager = self.person('plant_manager', 'qa.plantrep.centre.plant')
        request = self.env['jakh.equipment.request'].with_user(self.pm).create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'required_date': date(2026, 11, 5), 'reason': 'QA roof steel',
            'line_ids': [Command.create({'equipment_category_id': self.cranes.id, 'wbs_id': self.wbs.id, 'date_from': date(2026, 11, 5),
                                         'date_to': date(2026, 11, 20)})]})
        request.with_user(self.pm).action_submit()
        self.assertEqual(request.state, 'submitted')
        self.crane.jakh_inspection_valid_until = date(2026, 11, 20)
        centre = self.env['jakh.dashboard'].with_user(plant_manager).get_data(period='month')['role_centre']
        kpis = {kpi['key']: kpi['value'] for kpi in centre['kpis']}
        self.assertEqual((kpis['units_on_hire'], kpis['overdue_off_hires'], kpis['requests_to_source']), (0, 0, 1))
        # Quantities only for the plant team: no money KPI (decision 2).
        self.assertFalse({'hire_charged', 'hire_in_received'} & set(kpis))
        self.assertIn('hire_charged', {kpi['key'] for kpi in self.env['jakh.dashboard'].with_user(self.finance)._jakh_plant_hire_kpis('month')})
        reminders = {reminder['label']: reminder['count'] for reminder in centre['reminders']}
        self.assertEqual((reminders[(
            'طلبات بانتظار تحديد المصدر'
            if self.env.lang == 'ar_001' else
            'Requests waiting for sourcing')], reminders[(
            'فحوص معدات الرفع التي تنتهي خلال 30 يومًا'
            if self.env.lang == 'ar_001' else
            'Lifting equipment inspections lapsing within 30 days')]), (1, 1))
        # Lifting machine types naming no operator licence are listed, so the plant team sets them up (decision 14 checks
        # nothing without them); lifting gear has no operator, and mobile cranes name theirs.
        unlicensed = next(reminder for reminder in centre['reminders'] if reminder['label'] == (
            'أنواع معدات الرفع التي لا تسمّي رخصة مشغّل'
            if self.env.lang == 'ar_001' else
            'Lifting equipment types naming no operator licence'))
        listed = self.env['maintenance.equipment.category'].search(unlicensed['domain'])
        self.assertIn(self.env.ref('jakh_resources.equipment_type_tower_cranes'), listed)
        self.assertFalse((self.cranes | self.env.ref('jakh_resources.equipment_type_slings')) & listed)
        self.assertEqual(unlicensed['count'], len(listed))
        labels = [row['label'] for row in centre['reports']]
        self.assertLessEqual({(
            'استخدام الآليات والتوقف'
            if self.env.lang == 'ar_001' else
            'Plant utilisation and idle'), ('الاستئجار الخارجي' if self.env.lang == 'ar_001' else 'Hire-ins'), (
            'طلبات المعدات والأدوات'
            if self.env.lang == 'ar_001' else
            'Equipment and tool requests'), (
            'عهدة الأدوات والمواد القابلة للإرجاع'
            if self.env.lang == 'ar_001' else
            'Tool and returnable custody')}, set(labels))
        # The reports reach their designations; recovery and cost by machine only people with financial data.
        menus = {key: self.env.ref('jakh_resources.menu_plant_' + key).id
                 for key in ('utilisation', 'recovery', 'cost_by_machine', 'custody', 'recharge_log')}
        expected = {
            'plant_manager': {'utilisation', 'custody', 'recharge_log'},
            'project_manager': {'utilisation', 'cost_by_machine', 'custody', 'recharge_log'},
            # The menus follow the access rows (review fix): planners read their projects' custody, Finance utilisation.
            'planner': {'utilisation', 'custody'},
            'project_accountant': {'utilisation', 'recovery', 'cost_by_machine', 'recharge_log'},
            'storekeeper': {'custody'},
            'inventory_manager': {'custody'},
        }
        users = {'plant_manager': plant_manager}
        for code, keys in expected.items():
            user = users.get(code) or self.person(code, 'qa.plantrep.menus.' + code)
            visible = self.visible(user)
            with self.subTest(designation=code):
                self.assertEqual({key for key, menu in menus.items() if menu in visible}, keys)
        self.assertIn(self.env.ref('jakh_resources.menu_plant_fuel_issues').id, self.visible(self.person('storekeeper', 'qa.plantrep.fuel.stores')))
        # Built now: the catalogue lists them under their menu names, in the hubs of the people they name.
        entries = self.env['jakh.report.catalogue'].search([('code', 'in', ('C07', 'Q05', 'Q06', 'Q07', 'Q09'))])
        self.assertEqual(set(entries.mapped('status')), {'standard'})
        for entry in entries:
            with self.subTest(code=entry.code):
                self.assertEqual(entry.name, entry.home_menu_id.name)
        self.assertLessEqual({'Q05', 'Q09', 'C07'}, self.hub(plant_manager))
        self.assertFalse({'Q06', 'Q07'} & self.hub(plant_manager))
        self.assertLessEqual({'Q06', 'Q07', 'C07'}, self.hub(self.person('project_accountant', 'qa.plantrep.hub.accountant')))

    def test_upgrade_marks_lifting_equipment_and_renews_the_report_arabic(self):
        self.env['res.lang']._activate_lang('ar_001')
        lifting = self.env.ref('jakh_resources.equipment_category_lifting')
        lifting.jakh_lifting = False
        entry = self.env.ref('jakh_resources.report_q05')
        for field in ('name', 'purpose', 'audience'):
            entry.update_field_translations(field, {'ar_001': 'QA old ' + field})
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.14.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_post_migrate_20_0_1_14_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.1.13.0')
        self.env.invalidate_all()
        self.assertTrue(lifting.jakh_lifting)
        self.env.ref('base.module_jakh_resources')._update_translations(['ar_001'])
        self.env.invalidate_all()
        menu = self.env.ref('jakh_resources.menu_plant_utilisation')
        self.assertEqual(entry.with_context(lang='ar_001').name, menu.with_context(lang='ar_001').name)
        self.assertNotIn('QA old', entry.with_context(lang='ar_001').purpose + entry.with_context(lang='ar_001').audience)
