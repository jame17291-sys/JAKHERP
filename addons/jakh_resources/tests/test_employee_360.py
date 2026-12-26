"""Employee 360, the Directory in the active companies, vehicle history and driver recharges (R45).

Fresh synthetic database only: two companies, people and vehicles made here. Every part is read with the reader's
own access; the owner's multi-company case (Cars History failing for a person of a company not selected) is
reproduced first.
"""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from psycopg2 import IntegrityError

from odoo.tools import mute_logger
from odoo.tools.misc import format_date
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'jakh')
class TestEmployee360(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.c1 = cls.env.company
        cls.c2 = cls.env['res.company'].create({'name': 'QA Other Contracting LLC', 'currency_id': cls.c1.currency_id.id})
        both = [Command.set((cls.c1 | cls.c2).ids)]
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}

        def user(login, groups, companies=both):
            return new_test_user(cls.env, login=login, groups=groups, context=context, company_id=cls.c1.id, company_ids=companies)

        cls.hr_manager = user('qa.360.hrmanager', 'base.group_user,hr.group_hr_manager')
        cls.hr_manager_2 = user('qa.360.hrmanager2', 'base.group_user,hr.group_hr_manager')
        cls.hr_officer = user('qa.360.hrofficer', 'base.group_user,hr.group_hr_user')
        cls.administrator = user('qa.360.admin', 'base.group_user,base.group_system')
        cls.hr_administrator = user('qa.360.hradmin', 'base.group_user,base.group_system,hr.group_hr_user')
        cls.fleet = user('qa.360.fleet', 'base.group_user,fleet.fleet_group_user')
        cls.staff = user('qa.360.staff', 'base.group_user')
        cls.only_c1 = user('qa.360.onlyc1', 'base.group_user,fleet.fleet_group_user', [Command.set(cls.c1.ids)])
        cls.driver_user = user('qa.360.driver', 'base.group_user', [Command.set(cls.c1.ids)])
        Employee = cls.env['hr.employee'].with_context(tracking_disable=True)
        today = fields.Date.today()
        cls.today = today
        cls.driver = Employee.create({'name': 'QA Heavy Vehicle Driver', 'company_id': cls.c1.id, 'user_id': cls.driver_user.id,
                                      'job_title': 'Heavy Vehicle Driver'})
        cls.driver.write({'contract_date_start': today - timedelta(days=800), 'wage': 4200,
                          'visa_no': 'QA-VISA-1', 'visa_expire': today + timedelta(days=20),
                          'jakh_emirates_id_expiry': today + timedelta(days=400)})
        cls.other_driver = Employee.create({'name': 'QA Other Company Driver', 'company_id': cls.c2.id})
        cls.colleague = Employee.create({'name': 'QA Office Colleague', 'company_id': cls.c1.id})
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'QA Trucks'})
        model = cls.env['fleet.vehicle.model'].create({'name': 'QA Water tanker', 'brand_id': brand.id, 'vehicle_type': 'car'})
        Vehicle = cls.env['fleet.vehicle'].with_context(tracking_disable=True)
        cls.tanker = Vehicle.create({'model_id': model.id, 'license_plate': 'QA H 1001', 'company_id': cls.c1.id, 'car_value': 100000})
        cls.bus = Vehicle.create({'model_id': model.id, 'license_plate': 'QA F 2002', 'company_id': cls.c2.id})
        Log = cls.env['fleet.vehicle.assignation.log']
        Log.create({'vehicle_id': cls.tanker.id, 'driver_id': cls.driver.work_contact_id.id, 'driver_employee_id': cls.driver.id,
                    'date_start': today - timedelta(days=60), 'date_end': today - timedelta(days=10)})
        Log.create({'vehicle_id': cls.tanker.id, 'driver_id': cls.other_driver.work_contact_id.id,
                    'driver_employee_id': cls.other_driver.id, 'date_start': today - timedelta(days=9)})
        Log.create({'vehicle_id': cls.bus.id, 'driver_id': cls.other_driver.work_contact_id.id,
                    'driver_employee_id': cls.other_driver.id, 'date_start': today - timedelta(days=30)})

    def as_user(self, model, user, companies=None):
        self.env.invalidate_all()
        return self.env[model].with_user(user).with_context(allowed_company_ids=(companies or (self.c1 | self.c2)).ids)

    def fine(self, user=None, **values):
        values = {'name': 'QA-%s' % values.get('kind', 'traffic'), 'vehicle_id': self.tanker.id, 'amount': 600,
                  'date': fields.Datetime.now() - timedelta(days=20), 'description': 'Speeding', 'black_points': 4, **values}
        return self.as_user('jakh.fleet.fine', user or self.fleet).create(values)

    # ------------------------------------------------------------ Directory and the active companies

    def test_demo_presenter_directory_email_does_not_mutate_login(self):
        manager = self.administrator
        manager.partner_id.email = 'owner-test@example.invalid'
        login = manager.login
        self.env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database', True)
        employee = self.env['hr.employee'].with_context(tracking_disable=True).create({
            'name': 'Fictional demonstration presenter', 'company_id': self.c1.id, 'user_id': manager.id})
        self.env.flush_all()
        self.assertFalse(employee.work_email)
        public = self.env['hr.employee.public'].browse(employee.id)
        self.assertFalse(public.work_email)
        self.assertEqual(manager.login, login)
        self.assertEqual(manager.partner_id.email, 'owner-test@example.invalid')
        manager.partner_id.email = 'new-owner-test@example.invalid'
        self.env.flush_all()
        public.invalidate_recordset(['work_email'])
        self.assertFalse(public.work_email)
        self.assertEqual(manager.partner_id.email, 'new-owner-test@example.invalid')

    def test_directory_lists_the_selected_companies_only(self):
        domain = safe_eval(self.env.ref('hr.hr_employee_public_action').domain, {'allowed_company_ids': self.c1.ids})
        people = self.as_user('hr.employee.public', self.staff, self.c1).search(domain)
        self.assertIn(self.driver.id, people.ids)
        self.assertNotIn(self.other_driver.id, people.ids, 'A person of a company not selected must not be listed')
        domain = safe_eval(self.env.ref('hr.hr_employee_public_action').domain, {'allowed_company_ids': (self.c1 | self.c2).ids})
        self.assertIn(self.other_driver.id, self.as_user('hr.employee.public', self.staff).search(domain).ids)

    def test_cars_history_never_fails_for_a_company_not_selected(self):
        """The owner's case: only the first company selected, a person of the other company with driver history."""
        person = self.as_user('hr.employee.public', self.fleet, self.c1).browse(self.other_driver.id)
        self.assertFalse(person.jakh_company_active)
        self.assertTrue(person.jakh_company_allowed)
        self.assertEqual(person.employee_cars_count, 0, 'The button must not show where its list would fail')
        with self.assertRaises(UserError) as refused:
            person.action_open_employee_cars()
        self.assertNotIsInstance(refused.exception, AccessError)
        self.assertIn(self.c2.name, str(refused.exception))
        arch = person.get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('not jakh_company_active', arch, 'The smart buttons hide for a company not selected')
        switch = person.action_jakh_show_in_company()
        self.assertEqual(switch['tag'], 'jakh_open_in_company')
        self.assertEqual(switch['params'], {'company_id': self.c2.id, 'employee_id': self.other_driver.id})
        # Both companies selected: the count is the history the user may read, and the button opens it.
        person = self.as_user('hr.employee.public', self.fleet).browse(self.other_driver.id)
        self.assertTrue(person.jakh_company_active)
        self.assertEqual(person.employee_cars_count, 2)
        self.assertEqual(person.action_open_employee_cars()['res_model'], 'fleet.vehicle.assignation.log')
        # A user who does not have the other company cannot select it.
        stranger = self.as_user('hr.employee.public', self.only_c1, self.c1).browse(self.other_driver.id)
        self.assertFalse(stranger.jakh_company_allowed)
        with self.assertRaises(UserError):
            stranger.action_jakh_show_in_company()

    def test_employee_form_header_reads_in_arabic(self):
        """The owner's deck review (19 November): on the Arabic employee form the engine's Cars History button and
        Not Invited pill were English, and the version bar showed 01/10/2026 as "012026/10/"."""
        if not self.env['res.lang']._lang_get('ar_001'):
            self.skipTest('Arabic is not installed')
        reader = new_test_user(self.env, login='qa.360.hrfleet', groups='base.group_user,hr.group_hr_user,fleet.fleet_group_user',
                               context={'no_reset_password': True}, company_id=self.c1.id, company_ids=[Command.set((self.c1 | self.c2).ids)])
        for model in ('hr.employee', 'hr.employee.public'):
            arch = self.as_user(model, reader).with_context(lang='ar_001').get_views([(False, 'form')])['views']['form']['arch']
            self.assertIn('سجل المركبات', arch, model)
            self.assertNotIn('Cars History', arch, model)
        driver = self.as_user('hr.employee', reader).browse(self.driver.id)
        self.assertEqual(driver.with_context(lang='en_US').action_open_employee_cars()['name'], 'Cars History')
        self.assertEqual(driver.with_context(lang='ar_001').action_open_employee_cars()['name'], 'سجل المركبات')
        # The web client's Arabic for the status pill and the version bar (the engine leaves them empty).
        from odoo.tools.translate import code_translations
        web = {message['id']: message['string'] for message in code_translations.get_web_translations('jakh_resources', 'ar_001')['messages']}
        for term in ('Not Invited', 'Invited', 'Confirmed', 'Resend Invitation', 'New Employee Record', 'No contract'):
            self.assertTrue(web.get(term), term)
        # The version label: the language's day-first date without bidi marks in Arabic; the engine's label in English.
        from odoo.addons.hr.models.hr_version import format_date_abbr
        version = self.driver.version_id
        arabic_env = self.env(context=dict(self.env.context, lang='ar_001'))
        arabic = version.with_env(arabic_env).display_name
        direction_marks = '\u200e\u200f\u061c'
        localized = format_date(arabic_env, version.date_version)
        self.assertEqual(arabic, localized.translate(str.maketrans('', '', direction_marks)))
        self.assertFalse(set(arabic) & set(direction_marks), ascii(arabic))
        english_env = self.env(context=dict(self.env.context, lang='en_US'))
        self.assertEqual(version.with_env(english_env).display_name, format_date_abbr(english_env, version.date_version))

    def test_directory_opens_the_full_record_for_hr_and_administrators(self):
        for reader in (self.hr_officer, self.hr_administrator):
            Public = self.as_user('hr.employee.public', reader, self.c1)
            views = Public.get_views([(False, 'kanban'), (False, 'list')])['views']
            for view_type in ('kanban', 'list'):
                self.assertIn('action="action_jakh_open_profile"', views[view_type]['arch'], (reader.login, view_type))
            opened = Public.browse(self.driver.id).action_jakh_open_profile()
            self.assertEqual((opened['res_model'], opened['res_id']), ('hr.employee', self.driver.id), reader.login)
        # Everyone else keeps the public profile, and so does an administrator without HR rights: the engine's
        # employee form reads the contract versions they may not read.
        for reader in (self.staff, self.administrator):
            Public = self.as_user('hr.employee.public', reader, self.c1)
            views = Public.get_views([(False, 'kanban'), (False, 'list')])['views']
            for view_type in ('kanban', 'list'):
                self.assertNotIn('action_jakh_open_profile', views[view_type]['arch'], (reader.login, view_type))
            self.assertEqual(Public.browse(self.driver.id).action_jakh_open_profile()['res_model'], 'hr.employee.public')

    # ------------------------------------------------------------ the overview

    def overview(self, user, employee=None, lang='en_US'):
        self.env.invalidate_all()
        data = self.env['jakh.employee.360'].with_user(user).with_context(
            lang=lang, allowed_company_ids=self.c1.ids).get_data((employee or self.driver).id)
        for section in data['sections']:
            for rows in section['records']:
                Model = self.env[rows['model']].with_user(user).with_context(allowed_company_ids=self.c1.ids)
                self.assertEqual(Model.browse(rows['ids'])._filtered_access('read').ids, rows['ids'],
                                 'Least privilege: %s returned %s it may not read' % (user.login, rows['model']))
        return data, {section['key'] for section in data['sections']}

    def test_overview_shows_what_each_reader_may_read(self):
        fine = self.fine()
        fine.action_jakh_recharge()
        data, keys = self.overview(self.hr_manager)
        self.assertTrue({'contracts', 'pay', 'documents', 'fines', 'recharges'} <= keys, keys)
        documents = next(section for section in data['sections'] if section['key'] == 'documents')
        self.assertEqual(documents['attention'], 1, 'The visa expiring within 60 days needs attention')
        self.assertTrue(any('In service since' in fact for fact in data['header']['facts']))
        _data, keys = self.overview(self.hr_officer)
        self.assertIn('contracts', keys)
        self.assertNotIn('pay', keys, 'Pay is for HR managers only')
        _data, keys = self.overview(self.administrator)
        self.assertFalse({'contracts', 'pay', 'documents'} & keys, 'Contract and pay are for HR only')
        with self.assertRaises(AccessError):
            self.overview(self.staff)
        if self.env['res.lang'].search([('code', '=', 'ar_001')]):
            data, arabic = self.overview(self.hr_manager, lang='ar_001')
            self.assertEqual(arabic, self.overview(self.hr_manager)[1], 'The same parts in Arabic')

    def test_a_manager_sees_the_overview_of_their_people(self):
        """The owner's standard: a manager sees their people in one place, read with the manager's own access."""
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        manager = new_test_user(self.env, login='qa.360.manager', groups='base.group_user', context=context,
                                company_id=self.c1.id, company_ids=[Command.set(self.c1.ids)])
        lead = self.env['hr.employee'].create({'name': 'QA Transport Supervisor', 'company_id': self.c1.id, 'user_id': manager.id})
        self.driver.parent_id = lead
        self.env['maintenance.equipment'].create({'name': 'QA radio RD-9', 'company_id': self.c1.id, 'equipment_assign_to': 'employee',
                                                  'employee_id': self.driver.id})
        profile = self.as_user('hr.employee.public', manager, self.c1).browse(self.driver.id)
        self.assertTrue(profile.jakh_led_by_me)
        self.assertFalse(self.as_user('hr.employee.public', self.staff, self.c1).browse(self.driver.id).jakh_led_by_me)
        arch = profile.get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('jakh_employee_360', arch)
        data, keys = self.overview(manager)
        self.assertIn('equipment', keys)
        self.assertFalse({'contracts', 'pay', 'documents'} & keys, 'Contract, pay and permits stay with HR')
        with self.assertRaises(AccessError):
            self.overview(self.staff)

    def test_employee_buttons_count_with_the_readers_access(self):
        fine = self.fine()
        recharge = self.env['jakh.employee.recharge'].browse(fine.with_user(self.fleet).action_jakh_recharge()['res_id'])
        recharge.with_user(self.fleet).write({'informed_date': self.today})
        recharge.with_user(self.fleet).action_submit()
        employee = self.as_user('hr.employee', self.hr_officer, self.c1).browse(self.driver.id)
        self.assertEqual((employee.jakh_fine_count, employee.jakh_recharge_count, employee.jakh_waiting_count), (1, 1, 1))
        self.assertEqual(employee.action_jakh_open_fines()['domain'], [('driver_employee_id', '=', self.driver.id)])
        self.assertEqual(employee.action_jakh_open_waiting()['res_model'], 'jakh.employee.recharge')

    # ------------------------------------------------------------ vehicle history and recharges

    def test_fines_name_the_driver_at_the_time(self):
        self.assertEqual(self.fine().driver_employee_id, self.driver)
        recent = self.fine(name='QA-recent', date=fields.Datetime.now() - timedelta(days=2))
        self.assertEqual(recent.driver_employee_id, self.other_driver)
        recent.date = fields.Datetime.now() - timedelta(days=30)
        self.assertEqual(recent.driver_employee_id, self.driver, 'A new date finds who drove then')
        recent.driver_employee_id = self.colleague
        self.assertEqual(recent.driver_employee_id, self.colleague, 'and it can be corrected by hand')
        toll = self.fine(name='QA-salik', kind='salik', amount=8, black_points=0)
        self.assertEqual(toll.responsibility, 'company', 'Tolls are the company\'s')
        with self.assertRaises(UserError):
            toll.action_jakh_recharge()
        self.assertEqual(self.fine(name='QA-parking', kind='parking').responsibility, 'driver')

    def test_recharge_is_approved_by_another_hr_manager(self):
        fine = self.fine()
        opened = fine.with_user(self.fleet).action_jakh_recharge()
        recharge = self.env['jakh.employee.recharge'].browse(opened['res_id'])
        self.assertEqual((recharge.state, recharge.employee_id, recharge.amount, recharge.legal_basis, fine.recharge_id),
                         ('draft', self.driver, 600, 'paid_for_employee', recharge))
        with self.assertRaises(UserError):
            fine.with_user(self.fleet).action_jakh_recharge()
        mine = recharge.with_user(self.fleet)
        with self.assertRaises(UserError):
            mine.action_submit()   # the employee was not told yet
        mine.write({'informed_date': self.today, 'instalments': 3})
        mine.action_submit()
        self.assertEqual(recharge.state, 'submitted')
        self.assertEqual(recharge.instalment_amount, 200)
        inbox = self.env['jakh.approval.inbox'].with_user(self.hr_manager).get_inbox()
        self.assertTrue(any(row.get('model') == recharge._name and row.get('id') == recharge.id for row in inbox['waiting']), inbox)
        for refused in (self.fleet, self.hr_officer):
            with self.assertRaises(UserError):
                recharge.with_user(refused).action_approve()
        with self.assertRaises(UserError):
            mine.write({'amount': 1})
        # The driver reads the recharge submitted to them; another employee does not.
        self.assertEqual(self.as_user('jakh.employee.recharge', self.driver_user, self.c1).search([]), recharge)
        self.assertFalse(self.as_user('jakh.employee.recharge', self.staff, self.c1).search([]))
        recharge.with_user(self.hr_manager).action_approve()
        self.assertEqual((recharge.state, recharge.approved_by_id, recharge.balance), ('approved', self.hr_manager, 600))
        self.assertEqual(fine.recharge_state, 'approved')
        # An HR manager who submitted a recharge never approves it.
        second = self.env['jakh.employee.recharge'].with_user(self.hr_manager).create({
            'employee_id': self.driver.id, 'description': 'QA other', 'amount': 50, 'informed_date': self.today})
        second.action_submit()
        with self.assertRaises(UserError):
            second.action_approve()
        second.with_user(self.hr_manager_2).action_approve()
        self.assertEqual(second.state, 'approved')
        # Nobody approves a deduction from their own salary.
        own = self.env['hr.employee'].create({'name': 'QA HR Manager Two', 'company_id': self.c1.id, 'user_id': self.hr_manager_2.id})
        mine = self.env['jakh.employee.recharge'].with_user(self.hr_manager).create({
            'employee_id': own.id, 'description': 'QA own', 'amount': 10, 'informed_date': self.today})
        mine.action_submit()
        with self.assertRaises(UserError):
            mine.with_user(self.hr_manager_2).action_approve()

    def test_accident_cost_insurance_and_driver_share(self):
        insurer = self.env['res.partner'].create({'name': 'QA Motor Insurance', 'is_company': True})
        insurance = self.env.ref('fleet.type_contract_omnium', raise_if_not_found=False) or self.env['fleet.service.type'].create(
            {'name': 'Comprehensive insurance', 'category': 'contract'})
        self.env['fleet.vehicle.log.contract'].create({
            'vehicle_id': self.tanker.id, 'cost_subtype_id': insurance.id, 'insurer_id': insurer.id, 'amount': 3000,
            'cost_frequency': 'no', 'start_date': self.today - timedelta(days=100), 'expiration_date': self.today + timedelta(days=265),
            'state': 'open'})
        Accident = self.as_user('jakh.fleet.accident', self.fleet, self.c1)
        accident = Accident.create({'vehicle_id': self.tanker.id, 'date': fields.Datetime.now() - timedelta(days=30),
                                    'repair_cost': 5000, 'other_cost': 500, 'insurance_recovery': 4000, 'excess': 1000,
                                    'driver_charge': 1000})
        self.assertTrue(accident.name.startswith('ACC/'))
        self.assertEqual(accident.driver_employee_id, self.driver)
        self.assertEqual(accident.insurer_id, insurer)
        self.assertEqual(accident.company_cost, 1500)
        with self.assertRaises(UserError):
            accident.action_jakh_recharge()   # fault still under investigation
        accident.fault = 'driver'
        recharge = self.env['jakh.employee.recharge'].browse(accident.action_jakh_recharge()['res_id'])
        self.assertEqual((recharge.amount, recharge.legal_basis, recharge.source), (1000, 'damage', 'accident'))
        with self.assertRaises(ValidationError):
            accident.driver_charge = 6000

    def test_fuel_consumption_and_cost_of_ownership(self):
        Fuel = self.as_user('jakh.fleet.fuel', self.fleet, self.c1)
        Fuel.create({'vehicle_id': self.tanker.id, 'date': self.today - timedelta(days=5), 'litres': 60, 'price_per_litre': 3.0,
                     'odometer': 10000})
        second = Fuel.create({'vehicle_id': self.tanker.id, 'date': self.today - timedelta(days=1), 'litres': 50,
                              'price_per_litre': 3.0, 'odometer': 10500})
        self.assertEqual((second.amount, second.distance, second.consumption), (150, 500, 10))
        self.assertTrue(second.odometer_id, 'The fill is recorded in the vehicle\'s odometer log')
        service_type = self.env['fleet.service.type'].create({'name': 'QA service', 'category': 'service'})
        self.env['fleet.vehicle.log.services'].create({'vehicle_id': self.tanker.id, 'service_type_id': service_type.id,
                                                       'amount': 700, 'state': 'done', 'date_from': self.today - timedelta(days=40)})
        fine = self.fine()
        recharge = self.env['jakh.employee.recharge'].browse(fine.with_user(self.fleet).action_jakh_recharge()['res_id'])
        recharge.write({'informed_date': self.today})
        recharge.with_user(self.fleet).action_submit()
        recharge.with_user(self.hr_manager).action_approve()
        self.fine(name='QA-salik', kind='salik', amount=40, black_points=0)
        vehicle = self.as_user('fleet.vehicle', self.fleet, self.c1).browse(self.tanker.id)
        self.assertEqual((vehicle.jakh_fine_count, vehicle.jakh_fuel_count), (2, 2))
        self.assertEqual(vehicle.jakh_cost_acquisition, 100000)
        self.assertEqual(vehicle.jakh_cost_services, 700)
        self.assertEqual(vehicle.jakh_cost_fuel, 330)
        self.assertEqual(vehicle.jakh_cost_fines, 640)
        self.assertEqual(vehicle.jakh_cost_recovered, 600)
        self.assertEqual(vehicle.jakh_cost_total, 100000 + 700 + 330 + 640 - 600)
        self.assertEqual(vehicle.jakh_cost_per_km, (700 + 330 + 640 - 600) / 500)
        # A leased vehicle has no purchase value; its lease costs every month started.
        lease = self.env['fleet.service.type'].create({'name': 'QA lease', 'category': 'contract'})
        self.env['fleet.vehicle.log.contract'].create({
            'vehicle_id': self.tanker.id, 'cost_subtype_id': lease.id, 'amount': 0, 'cost_generated': 1000, 'cost_frequency': 'monthly',
            'start_date': self.today - timedelta(days=65), 'expiration_date': self.today + timedelta(days=900), 'state': 'open'})
        self.env.invalidate_all()
        vehicle = self.as_user('fleet.vehicle', self.fleet, self.c1).browse(self.tanker.id)
        self.assertEqual(vehicle.jakh_cost_acquisition, 0)
        self.assertEqual(vehicle.jakh_cost_contracts, 3000)

    def test_vehicle_history_stays_in_its_company(self):
        other = self.fine(name='QA-bus', vehicle_id=self.bus.id, company_id=self.c2.id)
        self.assertEqual(other.driver_employee_id, self.other_driver)
        mine = self.fine()
        visible = self.as_user('jakh.fleet.fine', self.fleet, self.c1).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(other, visible, 'A fine of a company not selected is not listed')
        self.assertEqual(self.as_user('jakh.fleet.fine', self.driver_user, self.c1).search([]), mine,
                         'A driver reads their own fines only')

    # ------------------------------------------------------------ salary structure

    def test_salary_structure_is_for_hr_managers(self):
        self.driver.write({'jakh_housing_allowance': 1500, 'jakh_transport_allowance': 400, 'jakh_other_allowance': 100})
        self.assertEqual(self.driver.jakh_total_wage, 4200 + 1500 + 400 + 100)
        data, _keys = self.overview(self.hr_manager)
        pay = next(section for section in data['sections'] if section['key'] == 'pay')
        self.assertIn('6,200', pay['summary'])
        officer = self.as_user('hr.employee', self.hr_officer, self.c1).browse(self.driver.id)
        with self.assertRaises(AccessError):
            officer.jakh_housing_allowance
        with self.assertRaises(ValidationError):
            self.driver.jakh_wps_person_id = '12345'
        self.driver.jakh_wps_person_id = '10020030040050'
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.driver.version_id.write({'jakh_other_allowance': -1})
            self.env.flush_all()


@tagged('post_install', '-at_install', 'jakh')
class TestEmploymentContract(TransactionCase):
    """Employment contracts to UAE best practice (R45): terms, templates, the contract form and the printed contract."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.hr_manager = new_test_user(cls.env, login='qa.contract.hrmanager', groups='base.group_user,hr.group_hr_manager', context=context)
        cls.hr_officer = new_test_user(cls.env, login='qa.contract.hrofficer', groups='base.group_user,hr.group_hr_user', context=context)
        Calendar = cls.env['resource.calendar']

        def week(name, days, start, end):
            lines = []
            for day in days:
                lines += [(0, 0, {'dayofweek': str(day), 'hour_from': start, 'hour_to': 12, 'day_period': 'morning'}),
                          (0, 0, {'dayofweek': str(day), 'hour_from': 13, 'hour_to': end, 'day_period': 'afternoon'})]
            return Calendar.create({'name': name, 'company_id': cls.company.id, 'attendance_ids': [(5, 0, 0)] + lines})

        cls.site_week = week('QA site week', range(6), 7, 16)
        cls.long_week = week('QA long week', range(7), 7, 17)
        Version = cls.env['hr.version'].with_context(tracking_disable=True)
        cls.template = Version.create({
            'name': 'QA site driver template', 'employee_id': False, 'company_id': cls.company.id, 'wage': 2800,
            'jakh_housing_allowance': 1100, 'jakh_transport_allowance': 300, 'resource_calendar_id': cls.site_week.id,
            'jakh_work_pattern': 'full_time', 'jakh_staff_category': 'site', 'jakh_probation_months': 3, 'jakh_notice_days': 60,
            'jakh_end_of_service': 'gratuity', 'jakh_visa_sponsor': 'employer', 'date_version': fields.Date.today()})
        cls.employee = cls.env['hr.employee'].with_context(tracking_disable=True).create({
            'name': 'QA Contract Driver', 'company_id': cls.company.id, 'birthday': fields.Date.to_date('1990-04-12'),
            'visa_no': 'QA-V-7', 'visa_expire': fields.Date.today() + timedelta(days=300)})

    def test_template_passes_its_terms_and_pay_on(self):
        values = self.env['hr.version'].get_values_from_contract_template(self.template)
        for name, value in (('jakh_staff_category', 'site'), ('jakh_probation_months', 3), ('jakh_notice_days', 60),
                            ('jakh_housing_allowance', 1100), ('wage', 2800)):
            self.assertEqual(values.get(name), value, name)
        self.employee.write({'contract_date_start': fields.Date.today() - timedelta(days=30), **values})
        version = self.employee.version_id
        self.assertEqual((version.jakh_staff_category, version.jakh_total_wage), ('site', 4200))
        self.assertEqual(version.jakh_probation_end, version.contract_date_start + relativedelta(months=3, days=-1))

    def test_terms_follow_the_law(self):
        version = self.employee.version_id
        with self.assertRaises(ValidationError):
            version.jakh_probation_months = 7
        with self.assertRaises(ValidationError):
            version.jakh_notice_days = 20
        with self.assertRaises(ValidationError):
            version.jakh_notice_days = 120
        version.write({'resource_calendar_id': self.site_week.id})
        self.assertEqual((version.jakh_weekly_hours, version.jakh_daily_hours), (48, 8))
        self.assertEqual(version.jakh_rest_days, 'الأحد' if self.env.lang == 'ar_001' else 'Sunday')
        self.assertFalse(version.jakh_schedule_warning)
        version.write({'resource_calendar_id': self.long_week.id})
        self.assertIn((
            'لا يوجد يوم راحة أسبوعي'
            if self.env.lang == 'ar_001' else
            'No weekly rest day'), version.jakh_schedule_warning)
        self.assertIn('48', version.jakh_schedule_warning)

    def test_contract_opens_from_the_employee_and_its_history(self):
        employee = self.employee.with_user(self.hr_officer)
        opened = employee.action_jakh_open_contract()
        form = self.env.ref('hr.hr_contract_template_form_view').id
        self.assertEqual((opened['res_model'], opened['res_id'], opened['views'][0]), ('hr.version', self.employee.version_id.id, [form, 'form']))
        history = employee.action_open_versions()
        self.assertIn((form, 'form'), [tuple(view) for view in history['views']], 'The contract history opens each contract')
        arch = self.env['hr.version'].with_user(self.hr_officer).get_views([(form, 'form')])['views']['form']['arch']
        self.assertIn('jakh_terms', arch)
        self.assertNotIn('jakh_housing_allowance', arch, 'Pay stays with HR managers')

    def test_printed_contract_is_for_hr_managers_in_english_and_arabic(self):
        self.employee.write({'contract_date_start': fields.Date.today() - timedelta(days=30), 'wage': 2800,
                             'jakh_housing_allowance': 1100, 'resource_calendar_id': self.site_week.id})
        version = self.employee.version_id
        with self.assertRaises(AccessError):
            version.with_user(self.hr_officer).action_jakh_print_contract_en()
        self.assertIn('jakh_resources.employment_contract_document', self.env['ir.actions.report']._jakh_governed_reports())
        action = version.with_user(self.hr_manager).action_jakh_print_contract_en()
        self.assertIn(action['type'], ('ir.actions.act_url', 'ir.actions.report'))
        Report = self.env['ir.actions.report'].with_user(self.hr_manager).with_context(lang='en_US')
        html = Report._render_qweb_html('jakh_resources.employment_contract_document', version.ids)[0].decode()
        born = format_date(Report.env, fields.Date.to_date('1990-04-12'))
        for text in ('Employment contract', 'QA Contract Driver', 'Basic wage', 'Ministry of Human Resources and Emiratisation',
                     born, 'Sunday', 'QA-V-7', '48 hours a week, about 8 hours a day'):
            self.assertIn(text, html)
        self.assertNotIn('Odoo', html)
        if self.env['res.lang']._lang_get('ar_001'):
            arabic = Report.with_context(lang='ar_001')._render_qweb_html('jakh_resources.employment_contract_document', version.ids)[0].decode()
            self.assertIn('dir="rtl"', arabic)
            self.assertIn('عقد العمل', arabic)
        # A template prints too, with a placeholder for the employee.
        template_html = Report._render_qweb_html('jakh_resources.employment_contract_document', self.template.ids)[0].decode()
        self.assertIn('[Employee name]', template_html)

    def test_advances_and_loans_are_deductions_due(self):
        Deduction = self.env['jakh.employee.recharge'].with_user(self.hr_officer)
        loan = Deduction.create({'employee_id': self.employee.id, 'source': 'loan', 'description': 'QA loan for school fees',
                                 'amount': 3000, 'instalments': 6, 'paid_date': fields.Date.today(), 'informed_date': fields.Date.today()})
        prefix = self.env.ref('jakh_resources.sequence_employee_recharge').prefix.split('%')[0]
        self.assertEqual((loan.legal_basis, loan.instalment_amount, loan.name[:len(prefix)]), ('paid_for_employee', 500, prefix))
        loan.action_submit()
        loan.with_user(self.hr_manager).action_approve()
        self.assertEqual((loan.state, loan.balance), ('approved', 3000))
