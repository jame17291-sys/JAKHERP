"""Resource apps inside JAKH: designation presets, navigation and WBS timesheets.

Fresh synthetic database only. Fixtures may use native new_test_user; every
access-setup action runs as the declared ordinary administrator.
"""
from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.convert import convert_file

from odoo.addons.jakh_core.models import access_setup


DENIED = (AccessError, UserError, ValidationError)
FORBIDDEN = ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner',
             'base.group_portal', 'base.group_public')
SELF_SERVICE = ('hr_holidays.group_hr_holidays_employee', 'hr_attendance.group_hr_attendance_own')
PRESET_GROUPS = {
    'hr_manager': ('hr.group_hr_manager', 'hr_holidays.group_hr_holidays_manager',
                   'hr_attendance.group_hr_attendance_manager', 'hr_timesheet.group_hr_timesheet_approver',
                   'jakh_resources.group_training_manager', 'hr_expense.group_hr_expense_team_approver',
                   'hr_recruitment.group_hr_recruitment_user') + SELF_SERVICE,
    'timekeeper': ('hr_attendance.group_hr_attendance_user', 'hr_timesheet.group_hr_timesheet_approver') + SELF_SERVICE,
    'plant_manager': ('maintenance.group_equipment_manager', 'fleet.fleet_group_manager', 'jakh_core.group_plant') + SELF_SERVICE,
    'workshop_supervisor': ('maintenance.group_equipment_manager',) + SELF_SERVICE,
    'maintenance_technician': ('jakh_resources.group_maintenance_technician',) + SELF_SERVICE,
    'fleet_coordinator': ('fleet.fleet_group_user',) + SELF_SERVICE,
}
# The native and addon groups this addon reviews; jakh_core's list never contains them.
RESOURCE_ONLY = ('maintenance.group_equipment_manager', 'jakh_resources.group_maintenance_technician',
                 'fleet.fleet_group_user', 'fleet.fleet_group_manager')


@tagged('post_install', '-at_install', 'jakh')
class TestJakhResources(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.company = cls.env.company
        cls.env['maintenance.team'].create({'name': 'QA Plant', 'company_id': cls.company.id})
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.resources.administrator', groups='base.group_system',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='qa.resources.director', groups='jakh_core.group_manager',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.projects = cls.env['project.project'].create([
            {'name': 'QA Resources Villa Compound', 'company_id': cls.company.id,
             'privacy_visibility': 'employees', 'allow_timesheets': True},
            {'name': 'QA Resources Warehouse', 'company_id': cls.company.id,
             'privacy_visibility': 'employees', 'allow_timesheets': True},
        ])
        cls.wbs = cls.env['jakh.wbs'].create([
            {'name': 'QA Villa structure', 'code': 'QA-RES-VILLA', 'project_id': cls.projects[0].id},
            {'name': 'QA Warehouse structure', 'code': 'QA-RES-WH', 'project_id': cls.projects[1].id},
            {'name': 'QA Villa finishes', 'code': 'QA-RES-DRAFT', 'project_id': cls.projects[0].id},
        ])
        cls.wbs[:2].with_user(cls.manager).action_release()
        cls.employee = cls.env['hr.employee'].create({'name': 'QA Site Labourer', 'company_id': cls.company.id})

    def preset(self, code):
        record = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        self.assertTrue(record, 'The reviewed built-in preset %s must exist' % code)
        return record

    def wizard(self, code, login, **values):
        vals = {
            'preset_id': self.preset(code).id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'project_scope': 'company', 'name': 'QA ' + login,
            'login': login, 'email': False, 'designation': 'QA ' + code, 'lang': 'en_US',
            'reason': 'Synthetic resource access acceptance',
        }
        vals.update(values)
        return self.env['jakh.access.setup'].with_user(self.administrator).create(vals)

    def apply(self, wizard):
        wizard.action_preview()
        self.assertTrue(wizard.review_token)
        wizard.action_apply()
        user = wizard.target_user_id
        self.assertTrue(user)
        return user

    def timesheet(self, project, **values):
        return self.env['account.analytic.line'].create({
            'name': 'QA site work', 'project_id': project.id, 'employee_id': self.employee.id,
            'unit_amount': 8, **values})

    def groups(self, xmlids):
        return self.env['res.groups'].union(self.env.ref(xmlid) for xmlid in xmlids)

    def test_resource_presets_are_available_with_reviewed_native_groups(self):
        forbidden = self.groups(FORBIDDEN)
        for code, xmlids in PRESET_GROUPS.items():
            with self.subTest(code=code):
                preset = self.preset(code)
                self.assertTrue(preset.available)
                self.assertFalse(preset.required_module)
                self.assertTrue(preset.is_builtin)
                self.assertEqual(preset.group_ids, self.groups(xmlids))
                self.assertFalse(preset.group_ids.all_implied_ids & forbidden)
                preset._check_capabilities()
        self.assertEqual(self.preset('hr_manager').scope_default, 'company')
        self.assertEqual(self.preset('timekeeper').scope_default, 'assigned')
        for code in ('plant_manager', 'workshop_supervisor', 'maintenance_technician', 'fleet_coordinator'):
            self.assertEqual(self.preset(code).scope_default, 'company')
        payroll = self.preset('payroll_officer')
        self.assertFalse(payroll.available)
        self.assertEqual(payroll.required_module, 'hr_payroll')

    def test_validation_accepts_only_reviewed_resource_groups(self):
        allowed = access_setup._allowed_groups(self.env)
        core = access_setup._core_business_groups(self.env)
        Presets = self.env['jakh.access.preset']
        resource = Presets._jakh_resource_groups()
        # Other installed JAKH addons add their own reviewed groups through the same hook,
        # and nothing else: jakh_meeting's two recording groups and, where the optional
        # fabrication addon is installed, its three workshop groups.
        reviewed = resource
        for name in ('_jakh_meeting_groups', '_jakh_fabrication_groups'):
            if hasattr(Presets, name):
                reviewed |= getattr(Presets, name)()
        extra = Presets._jakh_extra_business_groups()
        self.assertEqual(extra, reviewed)
        self.assertEqual(allowed, core | reviewed)
        self.assertFalse(core & self.groups(RESOURCE_ONLY))
        self.assertIn(self.env.ref('jakh_core.group_plant'), core)
        self.assertTrue(self.groups(xmlid for xmlids in PRESET_GROUPS.values() for xmlid in xmlids) <= allowed)
        Presets = self.env['jakh.access.preset'].with_user(self.administrator)
        unreviewed = self.env.ref('hr_holidays.group_hr_holidays_responsible')
        for groups in (unreviewed, self.env.ref('hr.group_hr_manager') | self.env.ref('base.group_system')):
            with self.subTest(groups=groups.mapped('name')):
                # jakh_core's review rejects them; the native field domain refuses the link first.
                with self.assertRaises(ValidationError):
                    access_setup._validate_groups(self.env, groups)
                with self.assertRaises((ValidationError, ValueError)), self.cr.savepoint():
                    Presets.create({'name': 'QA unreviewed HR', 'description': 'Synthetic', 'scope_default': 'company',
                                    'group_ids': [Command.set(groups.ids)]})
        plant = self.preset('plant_manager')
        with self.assertRaises((ValidationError, ValueError)), self.cr.savepoint():
            plant.with_user(self.administrator).write({'group_ids': [Command.link(self.env.ref('base.group_erp_manager').id)]})
        self.assertEqual(plant.group_ids, self.groups(PRESET_GROUPS['plant_manager']))

    def test_every_designation_offers_employee_self_service(self):
        self_service = self.groups(SELF_SERVICE)
        auditor = self.env.ref('jakh_core.group_auditor')
        presets = self.env['jakh.access.preset'].search([('available', '=', True)])
        for preset in presets:
            with self.subTest(code=preset.code):
                readonly = preset.readonly_business or auditor in preset.group_ids.all_implied_ids
                self.assertEqual(self_service <= preset.group_ids, not readonly)
        self.assertTrue(presets.filtered(lambda preset: preset.code == 'auditor'))
        # An estimator requests their own time off, which waits for approval, and keeps their own attendance.
        user = self.apply(self.wizard('estimator', 'qa.resources.self.service'))
        self.assertTrue(self_service <= user.all_group_ids)
        own = self.env['hr.employee'].create({'name': 'QA Self Service', 'company_id': self.company.id, 'user_id': user.id})
        kind = self.env['hr.work.entry.type'].search([
            ('requires_allocation', '=', False), ('time_off_selectable', '=', True), ('leave_validation_type', '!=', 'no_validation'),
            ('country_id', 'in', [False, self.company.country_id.id])], limit=1)
        day = fields.Date.today() + relativedelta(days=7)
        while day.weekday() > 4:
            day += relativedelta(days=1)
        leave = self.env['hr.leave'].with_user(user).create({
            'name': 'QA own request', 'employee_id': own.id, 'work_entry_type_id': kind.id,
            'request_date_from': day, 'request_date_to': day})
        self.assertEqual(leave.state, 'confirm')
        self.env['hr.attendance'].with_user(user).create({'employee_id': own.id, 'check_in': fields.Datetime.now()})
        # Self-service never reaches other people's records.
        for model, values in (('hr.leave', {'name': 'QA not mine', 'employee_id': self.employee.id, 'work_entry_type_id': kind.id,
                                            'request_date_from': day, 'request_date_to': day}),
                              ('hr.attendance', {'employee_id': self.employee.id, 'check_in': fields.Datetime.now()})):
            with self.subTest(model=model), self.assertRaises(AccessError), self.cr.savepoint():
                self.env[model].with_user(user).create(values)
        auditor_user = self.apply(self.wizard('auditor', 'qa.resources.auditor'))
        self.assertFalse(self_service & auditor_user.all_group_ids)

    def test_upgrade_gives_existing_designations_self_service_once(self):
        # A database that had this addon before self-service: the data file's call
        # does not run on upgrade (noupdate), the version's migration does.
        import importlib.util
        from odoo.modules.module import get_module_path
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.1.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_self_service_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self_service = self.groups(SELF_SERVICE)
        presets = self.env['jakh.access.preset'].search([('available', '=', True), ('readonly_business', '=', False),
                                                         ('group_ids', 'in', self_service.ids)])
        self.assertTrue(presets)
        presets.write({'group_ids': [Command.unlink(group.id) for group in self_service]})
        migration.migrate(self.env.cr, '20.0.1.0.0')
        for preset in presets:
            with self.subTest(code=preset.code):
                self.assertTrue(self_service <= preset.group_ids)
        auditor = self.env['jakh.access.preset'].search([('code', '=', 'auditor')])
        self.assertFalse(self_service & auditor.group_ids)

    def test_plant_manager_preset_applies_through_access_setup(self):
        user = self.apply(self.wizard('plant_manager', 'qa.resources.plant'))
        self.assertTrue(user.jakh_access_managed)
        self.assertEqual(user.jakh_access_preset_id, self.preset('plant_manager'))
        self.assertEqual(user.jakh_project_scope, 'company')
        self.assertEqual(user.jakh_preset_group_ids, self.groups(PRESET_GROUPS['plant_manager']))
        for xmlid in ('maintenance.group_equipment_manager', 'fleet.fleet_group_manager', 'fleet.fleet_group_user'):
            self.assertIn(self.env.ref(xmlid), user.all_group_ids)
        self.assertFalse(user.all_group_ids & self.groups(FORBIDDEN))
        for model in ('maintenance.equipment', 'maintenance.request', 'fleet.vehicle', 'fleet.vehicle.log.services'):
            self.env[model].with_user(user).check_access('create')
        equipment = self.env['maintenance.equipment'].with_user(user).create({'name': 'QA Excavator 20 t'})
        self.assertEqual(equipment.company_id, self.company)

    def bookings(self):
        """A plant and a labour crew, each booked by the director to the released villa WBS."""
        Resources = self.env['jakh.site.resource'].with_user(self.manager)
        excavator, crew = Resources.create([
            {'name': 'QA Excavator booking', 'kind': 'plant', 'source_reference': 'QA-PLANT-01'},
            {'name': 'QA Steel fixing crew', 'kind': 'labour', 'source_reference': 'QA-CREW-01'}])
        start = fields.Datetime.now().replace(microsecond=0)
        Bookings = self.env['jakh.resource.assignment'].with_user(self.manager)
        bookings = Bookings.create([{
            'name': 'QA booking ' + resource.name, 'resource_id': resource.id, 'project_id': self.projects[0].id,
            'wbs_id': self.wbs[0].id, 'start_at': start, 'end_at': start + relativedelta(days=5),
            'site_reference': 'QA villa plot', 'capacity_percent': 100} for resource in (excavator, crew)])
        return excavator, crew, bookings

    def test_plant_manager_keeps_the_plant_register_and_sees_plant_bookings_only(self):
        excavator, crew, bookings = self.bookings()
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.plant.register'))
        self.assertIn(self.env.ref('jakh_core.group_plant'), plant.all_group_ids)
        self.assertNotIn(self.env.ref('jakh_core.group_financial'), plant.all_group_ids)
        Resources = self.env['jakh.site.resource'].with_user(plant)
        self.assertEqual(Resources.search([('id', 'in', (excavator | crew).ids)]), excavator)
        roller = Resources.create({'name': 'QA Vibratory roller', 'source_reference': 'QA-PLANT-02'})
        self.assertEqual(roller.kind, 'plant')
        roller.write({'name': 'QA Vibratory roller 10 t'})
        # Cost accounts stay with finance; labour crews stay with project managers.
        self.assertFalse({'cost_journal_id', 'expense_account_id', 'clearing_account_id'} & set(Resources.fields_get()))
        with self.assertRaises(AccessError), self.cr.savepoint():
            Resources.create({'name': 'QA crew', 'kind': 'labour', 'source_reference': 'QA-CREW-02'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            roller.unlink()
        # Every plant booking is visible, read-only; labour bookings are not.
        Bookings = self.env['jakh.resource.assignment'].with_user(plant)
        self.assertEqual(Bookings.search([('id', 'in', bookings.ids)]), bookings.filtered(lambda row: row.resource_id == excavator))
        self.assertFalse(Bookings.has_access('create'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            bookings.filtered(lambda row: row.resource_id == excavator).with_user(plant).write({'site_reference': 'Changed'})
        visible = {menu['xmlid'] for key, menu in self.env['ir.ui.menu'].with_user(plant).load_menus(False).items()
                   if isinstance(key, int)}
        self.assertTrue({'jakh_operations.menu_resource_assignments', 'jakh_operations.menu_plant_register'} <= visible)

    def test_planner_reads_resource_bookings_without_changing_them(self):
        excavator, crew, bookings = self.bookings()
        planner = self.apply(self.wizard('planner', 'qa.resources.planner'))
        self.assertEqual(self.env['jakh.resource.assignment'].with_user(planner).search([('id', 'in', bookings.ids)]), bookings)
        self.assertEqual(self.env['jakh.site.resource'].with_user(planner).search([('id', 'in', (excavator | crew).ids)]),
                         excavator | crew)
        for model in ('jakh.resource.assignment', 'jakh.site.resource'):
            with self.subTest(model=model):
                self.assertFalse(self.env[model].with_user(planner).has_access('create'))
                self.assertFalse(self.env[model].with_user(planner).has_access('write'))

    def test_workshop_supervisor_runs_maintenance_without_fleet_or_bookings(self):
        user = self.apply(self.wizard('workshop_supervisor', 'qa.resources.workshop'))
        self.assertEqual(user.jakh_preset_group_ids, self.groups(PRESET_GROUPS['workshop_supervisor']))
        loader = self.env['maintenance.equipment'].with_user(user).create({'name': 'QA Wheel loader'})
        request = self.env['maintenance.request'].create({'name': 'QA loader service', 'equipment_id': loader.id,
                                                          'maintenance_type': 'preventive'})
        request.with_user(user).write({'user_ids': [Command.set(user.ids)], 'schedule_date': fields.Datetime.now()})
        for group in ('fleet.fleet_group_user', 'jakh_core.group_plant', 'jakh_core.group_financial'):
            self.assertNotIn(self.env.ref(group), user.all_group_ids)
        # Closing a recurring service schedules the next one by copying the request; the workshop
        # supervisor holds no stores rights and must still be able to close it (found 30 October 2026).
        recurring = self.env['maintenance.request'].create({
            'name': 'QA monthly loader service', 'equipment_id': loader.id, 'maintenance_type': 'preventive',
            'schedule_date': fields.Datetime.now(), 'recurring_maintenance': True, 'repeat_interval': 1, 'repeat_unit': 'month',
            'repeat_type': 'forever'})
        recurring.with_user(user).write({'stage_id': self.env.ref('maintenance.stage_3').id, 'state': 'done'})
        following = self.env['maintenance.request'].search([('equipment_id', '=', loader.id), ('name', '=', recurring.name), ('id', '!=', recurring.id)])
        self.assertEqual(len(following), 1, 'The next service is scheduled')
        for model in ('fleet.vehicle', 'jakh.resource.assignment'):
            with self.subTest(model=model):
                self.assertFalse(self.env[model].with_user(user).has_access('read'))

    def test_maintenance_technician_sees_the_queue_and_works_own_requests(self):
        user = self.apply(self.wizard('maintenance_technician', 'qa.resources.technician'))
        self.assertTrue(user.has_group('base.group_user_regular'), 'technicians are regular users of Maintenance')
        dozer = self.env['maintenance.equipment'].create({'name': 'QA Dozer D6'})
        assigned, other = self.env['maintenance.request'].create([
            {'name': 'QA track tension', 'equipment_id': dozer.id, 'maintenance_type': 'corrective', 'user_ids': [Command.set(user.ids)]},
            {'name': 'QA blade wear', 'equipment_id': dozer.id, 'maintenance_type': 'corrective', 'user_ids': [Command.clear()]}])
        Requests = self.env['maintenance.request'].with_user(user)
        self.assertEqual(Requests.search([('id', 'in', (assigned | other).ids)]), assigned | other)
        assigned.with_user(user).write({'description': 'Adjusted and tested'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            other.with_user(user).write({'description': 'Not mine'})
        # Raising a request needs the person's employee record, as for every employee (hr_maintenance).
        self.env['hr.employee'].create({'name': 'QA Mechanic', 'company_id': self.company.id, 'user_id': user.id})
        own = Requests.create({'name': 'QA hose split on site', 'equipment_id': dozer.id, 'maintenance_type': 'corrective'})
        own.write({'description': 'Reported from site'})
        self.assertTrue(self.env['maintenance.equipment'].with_user(user).has_access('read'))
        self.assertNotIn(self.env.ref('maintenance.group_equipment_manager'), user.all_group_ids)
        self.assertFalse(self.env['fleet.vehicle'].with_user(user).has_access('read'))
        self.assertEqual(self.centre(user)['family'], 'plant')

    def test_fleet_coordinator_keeps_vehicles_and_contracts_but_not_service_costs(self):
        user = self.apply(self.wizard('fleet_coordinator', 'qa.resources.fleet'))
        brand = self.env['fleet.vehicle.model.brand'].create({'name': 'QA Pickups'})
        model = self.env['fleet.vehicle.model'].create({'name': 'QA Double cab', 'brand_id': brand.id})
        vehicle = self.env['fleet.vehicle'].with_user(user).create({'model_id': model.id, 'license_plate': 'QA-5678'})
        self.env['fleet.vehicle.log.contract'].with_user(user).create({
            'vehicle_id': vehicle.id, 'expiration_date': fields.Date.today() + relativedelta(days=20)})
        self.env['fleet.vehicle.odometer'].with_user(user).create({'vehicle_id': vehicle.id, 'value': 1250})
        service_type = self.env['fleet.service.type'].create({'name': 'QA oil change', 'category': 'service'})
        self.env['fleet.vehicle.log.services'].create({'vehicle_id': vehicle.id, 'service_type_id': service_type.id, 'amount': 300})
        self.assertTrue(self.env['fleet.vehicle.log.services'].with_user(user).search([('vehicle_id', '=', vehicle.id)]))
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['fleet.vehicle.log.services'].with_user(user).create({
                'vehicle_id': vehicle.id, 'service_type_id': service_type.id, 'amount': 100})
        self.assertFalse(self.env['fleet.vehicle.model'].with_user(user).has_access('create'))
        for group in ('fleet.fleet_group_manager', 'jakh_core.group_plant'):
            self.assertNotIn(self.env.ref(group), user.all_group_ids)
        # Upstream fleet_maintenance makes every Fleet officer an Equipment Manager, so vehicles
        # can be serviced as equipment; the designation's description says so.
        self.assertIn(self.env.ref('maintenance.group_equipment_manager'), user.all_group_ids)
        self.assertIn('Maintenance equipment manager', self.preset('fleet_coordinator').with_context(lang='en_US').description)
        centre = self.centre(user)
        self.assertEqual(centre['family'], 'plant')
        self.assertEqual({kpi['key']: kpi['value'] for kpi in centre['kpis']}['vehicles'], 1)

    def test_upgrade_gives_the_plant_manager_the_plant_register_once(self):
        import importlib.util
        from odoo.modules.module import get_module_path
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.3.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_plant_register_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        plant, group = self.preset('plant_manager'), self.env.ref('jakh_core.group_plant')
        # The record as an earlier version left it.
        plant.write({'group_ids': [Command.unlink(group.id)]})
        plant.with_context(lang='en_US').write({'description': migration.PREVIOUS_DESCRIPTION})
        version = plant.version
        migration.migrate(self.env.cr, '20.0.1.2.0')
        self.assertIn(group, plant.group_ids)
        self.assertEqual(plant.with_context(lang='en_US').description, migration.DESCRIPTION)
        self.assertEqual(plant.version, version + 1, 'people holding it see the change when re-applied')
        # The HR Manager now states the equipment rights upstream hr_maintenance gives HR officers.
        hr_manager = self.preset('hr_manager')
        hr_manager.with_context(lang='en_US').write({'description': migration.HR_PREVIOUS_DESCRIPTION})
        migration.migrate(self.env.cr, '20.0.1.2.0')
        self.assertEqual(hr_manager.with_context(lang='en_US').description, migration.HR_DESCRIPTION)
        self.assertIn(self.env.ref('maintenance.group_equipment_manager'), self.env.ref('hr.group_hr_user').all_implied_ids)
        # An administrator's own wording is kept.
        plant.with_context(lang='en_US').write({'description': 'QA company wording'})
        migration.migrate(self.env.cr, '20.0.1.2.0')
        self.assertEqual(plant.with_context(lang='en_US').description, 'QA company wording')
        self.assertEqual(plant.group_ids, self.groups(PRESET_GROUPS['plant_manager']))

    def test_hr_manager_preset_applies_through_access_setup(self):
        user = self.apply(self.wizard('hr_manager', 'qa.resources.hr'))
        self.assertEqual(user.jakh_access_preset_id, self.preset('hr_manager'))
        for xmlid in PRESET_GROUPS['hr_manager'] + ('hr.group_hr_user', 'hr_holidays.group_hr_holidays_user'):
            self.assertIn(self.env.ref(xmlid), user.all_group_ids)
        self.assertFalse(user.all_group_ids & self.groups(FORBIDDEN))
        self.env['hr.employee'].with_user(user).check_access('create')
        self.env['hr.leave.allocation'].with_user(user).check_access('create')

    def test_timekeeper_records_time_only_on_selected_projects(self):
        user = self.apply(self.wizard('timekeeper', 'qa.resources.timekeeper',
                                      project_scope='assigned', project_ids=[Command.set(self.projects[0].ids)]))
        self.assertEqual(user.jakh_allowed_project_ids, self.projects[0])
        self.assertIn(self.env.ref('hr_attendance.group_hr_attendance_user'), user.all_group_ids)
        self.assertNotIn(self.env.ref('hr.group_hr_user'), user.all_group_ids)
        selected = self.timesheet(self.projects[0], jakh_wbs_id=self.wbs[0].id)
        excluded = self.timesheet(self.projects[1], jakh_wbs_id=self.wbs[1].id)
        Lines = self.env['account.analytic.line'].with_user(user)
        self.assertEqual(Lines.search([('id', 'in', (selected | excluded).ids)]), selected)
        recorded = Lines.create({'name': 'QA timekeeper entry', 'project_id': self.projects[0].id,
                                 'employee_id': self.employee.id, 'unit_amount': 4, 'jakh_wbs_id': self.wbs[0].id})
        self.assertEqual(recorded.jakh_wbs_id, self.wbs[0])
        with self.assertRaises(AccessError), self.cr.savepoint():
            Lines.create({'name': 'QA outside scope', 'project_id': self.projects[1].id,
                          'employee_id': self.employee.id, 'unit_amount': 4})

    def test_timesheet_wbs_must_be_released_and_belong_to_the_project(self):
        line = self.timesheet(self.projects[0], jakh_wbs_id=self.wbs[0].id)
        self.assertEqual(line.jakh_wbs_id, self.wbs[0])
        for project, wbs in ((self.projects[1], self.wbs[0]), (self.projects[0], self.wbs[2])):
            with self.subTest(project=project.name, wbs=wbs.code), self.assertRaises(ValidationError), self.cr.savepoint():
                self.timesheet(project, jakh_wbs_id=wbs.id)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            line.write({'jakh_wbs_id': self.wbs[1].id})
        # Moving time to another project clears the work package instead of
        # charging the new project through the old project's WBS.
        line.write({'project_id': self.projects[1].id})
        self.assertFalse(line.jakh_wbs_id)
        line.write({'jakh_wbs_id': self.wbs[1].id})
        self.assertEqual(line.jakh_wbs_id, self.wbs[1])
        self.assertEqual(self.timesheet(self.projects[0]).jakh_wbs_id, self.env['jakh.wbs'])
        for view in ('hr_timesheet.hr_timesheet_line_tree', 'hr_timesheet.hr_timesheet_line_form',
                     'hr_timesheet.hr_timesheet_line_search'):
            with self.subTest(view=view):
                arch = self.env['account.analytic.line'].get_view(self.env.ref(view).id)['arch']
                self.assertIn('jakh_wbs_id', arch)

    def test_resource_apps_are_placed_in_jakh_navigation_with_native_groups(self):
        # Employee services are grouped without changing their native menu groups.
        plant = self.env.ref('jakh_operations.menu_area_plant')
        people = self.env.ref('jakh_core.menu_area_people')
        projects = self.env.ref('jakh_core.menu_area_projects')
        expected = {
            'hr.menu_hr_root': ('Employees', people, ('hr.group_hr_manager', 'hr.group_hr_user', 'base.group_user')),
            'hr_holidays.menu_hr_holidays_root': ('Time Off', people, ('base.group_user',)),
            'hr_attendance.menu_hr_attendance_root': ('Attendance', people, (
                'hr_attendance.group_hr_attendance_own', 'hr_attendance.group_hr_attendance_officer')),
            'hr_timesheet.timesheet_menu_root': ('Timesheets', projects, ('hr_timesheet.group_hr_timesheet_user',)),
            'maintenance.menu_maintenance_title': ('Maintenance', plant, ('base.group_user_regular',)),
            'fleet.menu_root': ('Fleet & Vehicles', plant, ('fleet.fleet_group_user',)),
        }
        for xmlid, (name, parent, groups) in expected.items():
            with self.subTest(menu=xmlid):
                menu = self.env.ref(xmlid).with_context(lang='en_US')
                self.assertEqual(menu.parent_id, parent)
                self.assertEqual(menu.name, name)
                self.assertTrue(self.groups(groups) <= menu.group_ids, 'Upstream menu groups are never removed')
        purchasing = self.env.ref('purchase.menu_purchase_root')
        agreements = self.env.ref('purchase_requisition.menu_purchase_requisition_pro_mgt')
        self.assertIn(str(purchasing.id), agreements.parent_path.split('/'))
        self.assertEqual(agreements.action, self.env.ref('purchase_requisition.action_purchase_requisition'))

    def test_arabic_contracting_names_replace_upstream_translations(self):
        self.env['res.lang']._activate_lang('ar_001')
        menu = self.env.ref('hr.menu_hr_root')
        # Simulate an upstream app update that restored its own root menu.
        menu.with_context(lang='en_US').write({'name': 'Employees', 'parent_id': False})
        menu.update_field_translations('name', {'ar_001': 'الموظفون'})
        hr_manager = self.preset('hr_manager')
        hr_manager.update_field_translations('description', {'ar_001': 'غير متاح'})
        self.env['ir.ui.menu']._jakh_configure_module_menus()
        self.env['jakh.access.preset']._jakh_reset_translations(hr_manager.ids, 'description')
        # Native loading without overwrite, as during installation.
        self.env.ref('base.module_jakh_resources')._update_translations(['ar_001'])
        self.assertEqual(menu.parent_id,self.env.ref('jakh_core.menu_area_people'))
        self.assertEqual(menu.with_context(lang='ar_001').name, 'الموظفون')
        self.assertIn('الموظفين', hr_manager.with_context(lang='ar_001').description)
        self.assertNotIn('غير متاح', hr_manager.with_context(lang='ar_001').description)
        expected = {
            'maintenance.menu_maintenance_title': 'الصيانة',
            'fleet.menu_root': 'الأسطول والمركبات',
            'hr_timesheet.timesheet_menu_root': 'الجداول الزمنية',
        }
        self.env['ir.module.module'].search([('name', 'in', ('maintenance', 'fleet', 'hr_timesheet', 'jakh_resources'))]
                                           )._update_translations(['ar_001'], overwrite=True)
        for xmlid, name in expected.items():
            with self.subTest(menu=xmlid):
                self.assertEqual(self.env.ref(xmlid).with_context(lang='ar_001').name, name)
        self.env['ir.ui.menu']._jakh_configure_module_menus()  # every addon that places menus runs it again
        for xmlid, name in expected.items():
            with self.subTest(menu=xmlid, again=True):
                self.assertEqual(self.env.ref(xmlid).with_context(lang='ar_001').name, name)
        plant = self.preset('plant_manager').with_context(lang='ar_001')
        self.assertEqual(plant.name, 'مدير الآليات والمعدات')
        field = self.env['ir.model.fields']._get('account.analytic.line', 'jakh_wbs_id')
        self.assertEqual(field.with_context(lang='ar_001').field_description, 'هيكل تجزئة العمل')

    def centre(self, user, period='month'):
        return self.env['jakh.dashboard'].with_user(user).get_data(period=period)['role_centre']

    def test_hr_role_centres_follow_designation_and_project_scope(self):
        hr = self.apply(self.wizard('hr_manager', 'qa.resources.hr.centre'))
        timekeeper = self.apply(self.wizard('timekeeper', 'qa.resources.timekeeper.centre',
                                            project_scope='assigned', project_ids=[Command.set(self.projects[0].ids)]))
        self.timesheet(self.projects[0], jakh_wbs_id=self.wbs[0].id)
        self.timesheet(self.projects[1])
        now = fields.Datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        midnight = fields.Datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        absent, operator = self.env['hr.employee'].create([
            {'name': 'QA Absent Foreman', 'company_id': self.company.id, 'date_version': fields.Date.today() - relativedelta(months=3)},
            {'name': 'QA Crane Operator', 'company_id': self.company.id}])
        shift = self.env['hr.attendance'].create({'employee_id': operator.id, 'check_in': now - relativedelta(days=2, hours=12),
                                                  'check_out': now - relativedelta(days=2, hours=4)})
        self.env['hr.attendance'].create([
            {'employee_id': self.employee.id, 'check_in': now - relativedelta(days=3, hours=4), 'check_out': now - relativedelta(days=3)},
            {'employee_id': self.employee.id, 'check_in': now - relativedelta(days=1, hours=4)},
            # Overtime rules record the extra hours as a linked piece of the same shift: still one shift.
            {'employee_id': operator.id, 'check_in': now - relativedelta(days=2, hours=4), 'check_out': now - relativedelta(days=2),
             'source_attendance_id': shift.id},
            # Still on today's shift: not a missing check-out.
            {'employee_id': operator.id, 'check_in': midnight},
        ])
        # Approved time off is booked as timesheet lines on the internal project; it is absence, not project time.
        day = fields.Date.today() - relativedelta(days=1)
        while day.weekday() > 4:
            day -= relativedelta(days=1)
        kind = self.env['hr.work.entry.type'].search([
            ('requires_allocation', '=', False), ('count_as', '=', 'absence'), ('time_off_selectable', '=', True),
            ('country_id', 'in', [False, self.company.country_id.id])], limit=1)
        leave = self.env['hr.leave'].with_user(hr).create({
            'name': 'QA day off', 'employee_id': absent.id, 'work_entry_type_id': kind.id,
            'request_date_from': day, 'request_date_to': day})
        self.assertEqual(leave.state, 'validate')
        self.assertTrue(leave.sudo().timesheet_ids)
        project_time = self.env['jakh.dashboard'].with_user(hr)._jakh_project_time()
        self.assertFalse(self.env['account.analytic.line'].search_count(project_time + [('employee_id', '=', absent.id)]))
        self.assertEqual({kpi['key']: kpi['value'] for kpi in self.centre(hr, 'year')['kpis']}['timesheet_hours'], 16)
        centre = self.centre(hr)
        self.assertEqual((centre['family'], centre['title']), ('hr', ('مدير الموارد البشرية' if self.env.lang == 'ar_001' else 'HR Manager')))
        kpis = {kpi['key']: kpi for kpi in centre['kpis']}
        self.assertTrue({'headcount', 'joiners', 'leave_days', 'leave_to_approve', 'attendance_hours', 'timesheet_hours'} <= set(kpis))
        self.assertGreaterEqual(kpis['headcount']['value'], 1)
        self.assertEqual(kpis['timesheet_hours']['value'], 16)
        self.assertEqual(kpis['leave_days']['unit'], 'days')  # Stable unit key translated by the dashboard.
        gauges = {gauge['key']: gauge for gauge in centre['gauges']}
        self.assertEqual(gauges['wbs_coverage']['value'], 50)
        self.assertAlmostEqual(gauges['checkouts']['value'], 200 / 3, places=3)
        reminders = {reminder['label']: reminder['count'] for reminder in centre['reminders']}
        self.assertEqual(reminders[('تسجيلات انصراف مفقودة' if self.env.lang == 'ar_001' else 'Missing check-outs')], 1)
        self.assertEqual(reminders[(
            'جداول زمنية دون هيكل تجزئة العمل'
            if self.env.lang == 'ar_001' else
            'Timesheets without a WBS')], 1)
        self.assertEqual([series['label'] for series in centre['chart']['series']], [('محمّلة على هيكل تجزئة العمل' if self.env.lang == 'ar_001' else 'Charged to a WBS'), ('دون هيكل تجزئة العمل' if self.env.lang == 'ar_001' else 'Without a WBS')])
        self.assertIn('الوصول إلى الرواتب ونظام حماية الأجور على دورك' if self.env.lang == 'ar_001' else 'Payroll and WPS depends on your role', centre['notice'])
        # The project-scoped timekeeper sees attendance and only its projects' time.
        centre = self.centre(timekeeper)
        self.assertEqual((centre['family'], centre['title']), ('hr', ('مسجل الدوام' if self.env.lang == 'ar_001' else 'Timekeeper')))
        kpis = {kpi['key']: kpi for kpi in centre['kpis']}
        self.assertFalse({'headcount', 'leave_days', 'leave_to_approve'} & set(kpis))
        self.assertEqual(kpis['timesheet_hours']['value'], 8)
        self.assertEqual({gauge['key']: gauge['value'] for gauge in centre['gauges']}['wbs_coverage'], 100)
        self.assertNotIn(('إجازات بانتظار الاعتماد' if self.env.lang == 'ar_001' else 'Time off to approve'), {reminder['label'] for reminder in centre['reminders']})

    def test_plant_role_centre_measures_breakdowns_availability_and_fleet_costs(self):
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.plant.centre'))
        Equipment = self.env['maintenance.equipment'].with_user(plant)
        excavator, crane = Equipment.create([{'name': 'QA Excavator 20 t'}, {'name': 'QA Mobile crane 50 t'}])
        Requests = self.env['maintenance.request'].with_user(plant)
        leak, service, _next = Requests.create([
            {'name': 'QA hydraulic leak', 'equipment_id': excavator.id, 'maintenance_type': 'corrective'},
            {'name': 'QA 250 h service', 'equipment_id': crane.id, 'maintenance_type': 'preventive'},
            {'name': 'QA 500 h service', 'equipment_id': crane.id, 'maintenance_type': 'preventive'},
        ])
        service.write({'state': 'done'})
        brand = self.env['fleet.vehicle.model.brand'].create({'name': 'QA Trucks'})
        model = self.env['fleet.vehicle.model'].create({'name': 'QA Tipper', 'brand_id': brand.id})
        vehicle = self.env['fleet.vehicle'].with_user(plant).create({'model_id': model.id, 'license_plate': 'QA-1234'})
        service = self.env['fleet.service.type'].create({'name': 'QA tyre change', 'category': 'service'})
        self.env['fleet.vehicle.log.services'].with_user(plant).create({
            'vehicle_id': vehicle.id, 'service_type_id': service.id, 'amount': 500})
        centre = self.centre(plant)
        self.assertEqual((centre['family'], centre['title']), ('plant', ('مدير الآليات والمعدات' if self.env.lang == 'ar_001' else 'Plant & Equipment Manager')))
        kpis = {kpi['key']: kpi for kpi in centre['kpis']}
        self.assertEqual(kpis['equipment']['value'], 2)
        self.assertEqual(kpis['open_requests']['value'], 2)
        self.assertEqual(kpis['breakdowns']['value'], 1)
        self.assertEqual(kpis['completed']['value'], 1)
        self.assertEqual(kpis['vehicles']['value'], 1)
        self.assertEqual(kpis['fleet_costs']['value'], 500)
        # Planned share and the chart measure completed work by its close date.
        gauges = {gauge['key']: gauge['value'] for gauge in centre['gauges']}
        self.assertEqual(gauges, {'availability': 50, 'planned_share': 100, 'utilisation': None})
        reminders = {reminder['label']: reminder['count'] for reminder in centre['reminders']}
        self.assertEqual(reminders[('أعطال مفتوحة' if self.env.lang == 'ar_001' else 'Open breakdowns')], 1)
        self.assertEqual(reminders[(
            'خدمات مركبات بانتظار الإنجاز'
            if self.env.lang == 'ar_001' else
            'Vehicle services to complete')], 1)
        self.assertEqual([(series['label'], series['points'][-1]['value']) for series in centre['chart']['series']],
                         [(('وقائية' if self.env.lang == 'ar_001' else 'Preventive'), 1), (('الأعطال' if self.env.lang == 'ar_001' else 'Breakdowns'), 0)])
        self.assertTrue(centre['reports'])
        # Counts follow the reported date, not when the request was typed in.
        self.assertEqual(leak.jakh_reported_on, fields.Date.context_today(leak))
        leak.write({'jakh_reported_on': leak.jakh_reported_on - relativedelta(months=2)})
        self.assertEqual({kpi['key']: kpi for kpi in self.centre(plant)['kpis']}['breakdowns']['value'], 0)

    def test_preset_arabic_survives_core_catalog_loads_and_upgrades(self):
        self.env['res.lang']._activate_lang('ar_001')
        plant, hr_manager = self.preset('plant_manager'), self.preset('hr_manager')
        # Arabic switched on after installation, then only jakh_core's catalog
        # loaded, as jakh_core's own catalog test does.
        for preset, field in ((plant, 'name'), (plant, 'description'), (hr_manager, 'description')):
            preset.update_field_translations(field, {'ar_001': False})
        self.env['ir.module.module'].search([('name', '=', 'jakh_core')])._update_translations(['ar_001'], overwrite=True)
        expected = {'name': 'مدير الآليات والمعدات', 'hr': hr_manager.with_context(lang='ar_001').description}
        self.assertEqual(plant.with_context(lang='ar_001').name, expected['name'])
        self.assertIn('الأسطول', plant.with_context(lang='ar_001').description)
        self.assertIn('الموظفين', expected['hr'])
        self.assertNotIn('غير متاح', expected['hr'])
        # An upgrade reloads this addon's data in update mode: the presets, their
        # versions and their Arabic stay as they are.
        before = [(preset.version, preset.group_ids, preset.required_module) for preset in (plant, hr_manager)]
        for filename in ('data/access_presets.xml', 'data/menus.xml'):
            convert_file(self.env, 'jakh_resources', filename, {}, mode='update')
        self.env['ir.module.module'].search([('name', '=', 'jakh_resources')])._update_translations(['ar_001'])
        self.env.invalidate_all()
        self.assertEqual([(preset.version, preset.group_ids, preset.required_module) for preset in (plant, hr_manager)], before)
        self.assertEqual(plant.with_context(lang='ar_001').name, expected['name'])
        self.assertEqual(hr_manager.with_context(lang='ar_001').description, expected['hr'])

    def test_plant_register_names_one_machine_and_refuses_booking_it_while_broken_down(self):
        from odoo.tools import mute_logger
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.plant.machine'))
        crane, spare, loader = self.env['maintenance.equipment'].create([
            {'name': 'QA Crawler crane 80 t', 'serial_no': 'QA-CC80'}, {'name': 'QA Spare crane'}, {'name': 'QA Skid loader'}])
        Register = self.env['jakh.site.resource'].with_user(plant)
        entry = Register.create({'name': crane.name, 'source_reference': crane.serial_no, 'equipment_id': crane.id})
        self.assertEqual(crane.with_user(plant).jakh_resource_id, entry)
        with self.assertRaises(Exception), self.cr.savepoint(), mute_logger('odoo.sql_db'):
            self.env['jakh.site.resource'].create({'name': 'QA second entry', 'source_reference': 'QA-CC80-B', 'equipment_id': crane.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['jakh.site.resource'].create({'name': 'QA crew', 'kind': 'labour', 'source_reference': 'QA-CREW-9',
                                                   'equipment_id': loader.id})
        start = fields.Datetime.now().replace(microsecond=0)
        Bookings = self.env['jakh.resource.assignment'].with_user(self.manager)

        def booking(resource, days):
            return Bookings.create({
                'name': 'QA lift %s' % days, 'resource_id': resource.id, 'project_id': self.projects[0].id,
                'wbs_id': self.wbs[0].id, 'start_at': start + relativedelta(days=days),
                'end_at': start + relativedelta(days=days + 2), 'site_reference': 'QA villa plot', 'capacity_percent': 100})
        breakdown = self.env['maintenance.request'].create({'name': 'QA slew ring noise', 'equipment_id': crane.id,
                                                            'maintenance_type': 'corrective'})
        first = booking(entry, 1)
        with self.assertRaisesRegex(UserError, ('طلب عطل مفتوح' if self.env.lang == 'ar_001' else 'open breakdown')):
            first.action_approve()
        self.assertEqual(first.state, 'draft')
        breakdown.write({'state': 'done'})
        first.action_approve()
        self.assertEqual(first.state, 'approved')
        # A breakdown reported on a booked machine flags its bookings for whoever allocated them.
        technician = self.apply(self.wizard('maintenance_technician', 'qa.resources.crane.mechanic'))
        self.env['hr.employee'].create({'name': 'QA Crane mechanic', 'company_id': self.company.id, 'user_id': technician.id})
        self.env['maintenance.request'].with_user(technician).create({
            'name': 'QA hydraulic hose burst', 'equipment_id': crane.id, 'maintenance_type': 'corrective'})
        activity = self.env['mail.activity'].search([('res_model', '=', 'jakh.resource.assignment'), ('res_id', '=', first.id)])
        self.assertEqual(activity.user_id, self.manager)
        self.assertIn('QA hydraulic hose burst', str(activity.note))
        self.assertEqual(crane.with_user(plant).jakh_booking_count, 1)
        reminders = {reminder['label']: reminder['count'] for reminder in self.centre(plant)['reminders']}
        self.assertEqual(reminders[(
            'آليات محجوزة عليها عطل مفتوح'
            if self.env.lang == 'ar_001' else
            'Booked plant with an open breakdown')], 1)
        # A booked entry keeps its machine; an unlinked one can be joined to its machine.
        with self.assertRaises(UserError), self.cr.savepoint():
            entry.write({'equipment_id': spare.id})
        older = Register.create({'name': 'QA Older crane', 'source_reference': 'QA-OLD-CRANE'})
        older.write({'equipment_id': spare.id})
        # A scrapped or archived machine cannot be allocated.
        spare.write({'scrap_date': fields.Date.today()})
        with self.assertRaisesRegex(UserError, ('مؤرشفة أو مُخرجة من الخدمة' if self.env.lang == 'ar_001' else 'archived or scrapped')):
            booking(older, 10).action_approve()
        # People who may not see bookings never see the link.
        self.assertNotIn('jakh_resource_id', self.env['maintenance.equipment'].with_user(technician).fields_get())
        self.assertIn('jakh_resource_id', self.env['maintenance.equipment'].with_user(plant).fields_get())

    def test_meter_readings_run_forward_and_are_only_corrected_with_a_reason(self):
        supervisor = self.apply(self.wizard('workshop_supervisor', 'qa.resources.meter.supervisor'))
        technician = self.apply(self.wizard('maintenance_technician', 'qa.resources.meter.mechanic'))
        excavator, roller = self.env['maintenance.equipment'].create([
            {'name': 'QA Excavator meter', 'technician_user_id': technician.id}, {'name': 'QA Roller meter'}])
        Readings = self.env['jakh.equipment.meter.reading']
        today = fields.Date.today()
        Readings.with_user(supervisor).create({'equipment_id': excavator.id, 'hours': 1200, 'date': today - relativedelta(days=7)})
        Readings.with_user(technician).create({'equipment_id': excavator.id, 'hours': 1236.5})
        self.assertEqual(excavator.jakh_meter_hours, 1236.5)
        self.assertEqual(excavator.jakh_meter_date, today)
        # Only machines the technician looks after.
        with self.assertRaises(AccessError), self.cr.savepoint():
            Readings.with_user(technician).create({'equipment_id': roller.id, 'hours': 10})
        # Never backwards, never in the future, never changed or deleted.
        for values in ({'hours': 1100}, {'hours': 1300, 'date': today + relativedelta(days=1)}, {'hours': -1},
                       {'hours': 1210, 'date': today - relativedelta(days=8)}):
            with self.subTest(values=values), self.assertRaises(ValidationError), self.cr.savepoint():
                Readings.with_user(supervisor).create({'equipment_id': excavator.id, **values})
        reading = excavator.jakh_reading_ids[:1]
        for operation in (lambda: reading.with_user(supervisor).write({'hours': 1}), lambda: reading.with_user(supervisor).unlink()):
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                operation()
        with self.assertRaises(AccessError), self.cr.savepoint():
            Readings.with_user(supervisor).create({'equipment_id': excavator.id, 'hours': 1240, 'source': 'booking'})
        # A replaced meter: an equipment manager records a correction with its reason.
        with self.assertRaises(AccessError), self.cr.savepoint():
            Readings.with_user(technician).create({'equipment_id': excavator.id, 'hours': 0, 'source': 'correction', 'note': 'New meter'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Readings.with_user(supervisor).create({'equipment_id': excavator.id, 'hours': 0, 'source': 'correction'})
        Readings.with_user(supervisor).create({'equipment_id': excavator.id, 'hours': 0, 'source': 'correction', 'note': 'Meter replaced'})
        self.assertEqual(excavator.jakh_meter_hours, 0)
        self.assertTrue(Readings.with_user(self.manager).search([('equipment_id', '=', excavator.id)]), 'everyone may read readings')

    def test_servicing_by_hours_opens_one_request_and_records_the_service(self):
        category = self.env['maintenance.equipment.category'].create({'name': 'QA Excavators', 'jakh_service_interval_hours': 250})
        excavator = self.env['maintenance.equipment'].create({'name': 'QA Excavator service', 'category_id': category.id,
                                                              'jakh_service_notice_hours': 20})
        self.assertEqual(excavator.jakh_service_interval_hours, 250, 'the category gives the default')
        supervisor = self.apply(self.wizard('workshop_supervisor', 'qa.resources.service.supervisor'))
        Readings = self.env['jakh.equipment.meter.reading'].with_user(supervisor)
        Requests = self.env['maintenance.request']
        services = lambda: Requests.search([('equipment_id', '=', excavator.id), ('jakh_due_hours', '>', 0)])
        Readings.create({'equipment_id': excavator.id, 'hours': 200})
        self.assertFalse(services())
        self.assertEqual((excavator.jakh_next_service_hours, excavator.jakh_hours_to_service), (250, 50))
        Readings.create({'equipment_id': excavator.id, 'hours': 235})
        self.assertTrue(excavator.jakh_service_due)
        first = services()
        self.assertEqual(len(first), 1)
        self.assertEqual((first.maintenance_type, first.jakh_due_hours), ('preventive', 250))
        Readings.create({'equipment_id': excavator.id, 'hours': 248})
        self.assertEqual(services(), first, 'never a second request while one is open')
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.service.plant'))
        reminders = {reminder['label']: reminder['count'] for reminder in self.centre(plant)['reminders']}
        self.assertEqual(reminders[('صيانات مستحقة حسب الساعات' if self.env.lang == 'ar_001' else 'Services due by hours')], 1)
        # Closing it records the service at the hours on the meter; the next one counts from there.
        first.with_user(supervisor).write({'state': 'done'})
        self.assertEqual(excavator.jakh_last_service_hours, 248)
        self.assertEqual(excavator.jakh_next_service_hours, 498)
        self.assertFalse(excavator.jakh_service_due)
        Readings.create({'equipment_id': excavator.id, 'hours': 480})
        second = services() - first
        self.assertEqual((len(second), second.jakh_due_hours), (1, 498))
        # A cancelled service leaves the machine due: the daily run opens it again.
        second.write({'state': 'cancelled'})
        self.env['maintenance.equipment']._cron_jakh_open_due_services()
        third = services() - first - second
        self.assertEqual((len(third), third.jakh_due_hours), (1, 498))
        # Setting an interval that is already reached opens the service at once.
        loader = self.env['maintenance.equipment'].create({'name': 'QA Loader service'})
        Readings.create({'equipment_id': loader.id, 'hours': 900})
        self.assertFalse(Requests.search([('equipment_id', '=', loader.id)]))
        loader.with_user(supervisor).write({'jakh_service_interval_hours': 1000})
        self.assertFalse(Requests.search([('equipment_id', '=', loader.id)]))
        loader.with_user(supervisor).write({'jakh_service_interval_hours': 500})
        self.assertEqual(Requests.search([('equipment_id', '=', loader.id)]).jakh_due_hours, 500)

    def test_completed_booking_adds_its_hours_to_the_meter_once(self):
        crane = self.env['maintenance.equipment'].create({'name': 'QA Tower crane meter', 'serial_no': 'QA-TC-M'})
        entry = self.env['jakh.site.resource'].create({'name': crane.name, 'source_reference': 'QA-TC-M', 'equipment_id': crane.id})
        self.env['jakh.equipment.meter.reading'].create({'equipment_id': crane.id, 'hours': 5000,
                                                         'date': fields.Date.today() - relativedelta(days=10)})
        start = fields.Datetime.now().replace(microsecond=0) - relativedelta(days=5)
        Bookings = self.env['jakh.resource.assignment'].with_user(self.manager)

        def booking(name, begin):
            row = Bookings.create({'name': name, 'resource_id': entry.id, 'project_id': self.projects[0].id,
                                   'wbs_id': self.wbs[0].id, 'start_at': start + relativedelta(days=begin),
                                   'end_at': start + relativedelta(days=begin + 1), 'site_reference': 'QA tower', 'capacity_percent': 100})
            row.action_approve()
            row.write({'actual_hours': 9, 'actual_cost': 900, 'actual_cost_reason': 'QA agreed charge', 'completion_reference': 'QA crane log ' + name})
            return row
        lift = booking('QA lift A', 0)
        lift.action_prepare_actual()
        lift.action_prepare_actual()
        reading = self.env['jakh.equipment.meter.reading'].search([('booking_id', '=', lift.id)])
        self.assertEqual((len(reading), reading.hours, reading.source), (1, 5009, 'booking'))
        self.assertEqual(crane.jakh_meter_hours, 5009)
        # When the meter was read during or after the booking, that reading already counts its hours.
        later = booking('QA lift B', 2)
        self.env['jakh.equipment.meter.reading'].create({'equipment_id': crane.id, 'hours': 5020})
        later.action_prepare_actual()
        self.assertFalse(self.env['jakh.equipment.meter.reading'].search([('booking_id', '=', later.id)]))
        self.assertEqual(crane.jakh_meter_hours, 5020)

    def stores_setup(self):
        """Perpetual valuation, a stocked part and a consumption location, as finance would set them."""
        def account(code, kind):
            return self.env['account.account'].create({'name': 'QA parts ' + kind, 'code': code, 'account_type': kind,
                                                       'company_ids': [Command.set(self.company.ids)]})
        inventory, expense = account('QAP901', 'asset_current'), account('QAP902', 'expense')
        journal = self.env['account.journal'].create({'name': 'QA parts stock', 'code': 'QAPS', 'type': 'general',
                                                      'company_id': self.company.id})
        self.company.write({'account_stock_journal_id': journal.id, 'account_stock_valuation_id': inventory.id})
        category = self.env['product.category'].create({
            'name': 'QA spare parts', 'property_valuation': 'real_time', 'property_cost_method': 'standard',
            'property_stock_valuation_account_id': inventory.id, 'property_account_expense_categ_id': expense.id})
        part = self.env['product.product'].create({'name': 'QA hydraulic filter', 'type': 'consu', 'is_storable': True,
                                                   'standard_price': 25, 'categ_id': category.id})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        warehouse.int_type_id.write({'active': True})
        repairs = self.env['stock.location'].create({'name': 'QA plant repairs', 'usage': 'inventory',
                                                     'company_id': self.company.id, 'valuation_account_id': expense.id})
        self.env['stock.quant']._update_available_quantity(part, warehouse.lot_stock_id, 10)
        return part, warehouse, repairs

    def test_stores_issue_repair_parts_at_stock_value_and_take_back_unused_ones(self):
        part, warehouse, repairs = self.stores_setup()
        technician = self.apply(self.wizard('maintenance_technician', 'qa.resources.parts.mechanic'))
        storekeeper = self.apply(self.wizard('storekeeper', 'qa.resources.parts.stores'))
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.parts.plant'))
        dozer = self.env['maintenance.equipment'].create({'name': 'QA Dozer parts'})
        request = self.env['maintenance.request'].create({'name': 'QA hydraulic leak repair', 'equipment_id': dozer.id,
                                                          'maintenance_type': 'corrective', 'user_ids': [Command.set(technician.ids)]})
        Parts = self.env['jakh.maintenance.part']
        # Listed by the technician; checked below with full rights.
        line = Parts.with_user(technician).create({'request_id': request.id, 'product_id': part.id, 'quantity': 4}).with_env(self.env)
        self.assertTrue(request.jakh_parts_to_issue)
        for user in (technician, storekeeper):
            self.assertNotIn('cost', Parts.with_user(user).fields_get(), 'costs stay with equipment managers and finance')
        with self.assertRaises(AccessError):
            request.with_user(technician).action_jakh_issue_parts()
        with self.assertRaisesRegex(UserError, (
            'موقع استهلاك إصلاح الآليات'
            if self.env.lang == 'ar_001' else
            'plant repairs consumption location')):
            request.with_user(storekeeper).action_jakh_issue_parts()
        repairs.write({'jakh_plant_repairs': True})
        request.with_user(storekeeper).action_jakh_issue_parts()
        self.assertEqual((line.issued_quantity, line.remaining_quantity, line.cost), (4, 0, 100))
        self.assertFalse(request.jakh_parts_to_issue)
        Quants = self.env['stock.quant']
        self.assertEqual(Quants._get_available_quantity(part, warehouse.lot_stock_id), 6)
        self.assertEqual(request.with_user(plant).jakh_parts_cost, 100)
        self.assertEqual(dozer.with_user(plant).jakh_parts_cost, 100)
        # One unused filter goes back to stores at the value it left with, and is not issued again.
        line.with_user(storekeeper).write({'return_quantity': 1})
        request.with_user(storekeeper).action_jakh_return_parts()
        self.assertEqual((line.returned_quantity, line.return_quantity, line.remaining_quantity, line.cost), (1, 0, 0, 75))
        self.assertEqual(Quants._get_available_quantity(part, warehouse.lot_stock_id), 7)
        line.with_user(storekeeper).write({'return_quantity': 4})
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(storekeeper).action_jakh_return_parts()
        line.with_user(storekeeper).write({'return_quantity': 0})
        # A shortage goes through purchasing, never from the request.
        short = Parts.with_user(technician).create({'request_id': request.id, 'product_id': part.id, 'quantity': 50})
        with self.assertRaisesRegex(UserError, ('لا يكفي' if self.env.lang == 'ar_001' else 'Not enough')):
            request.with_user(storekeeper).action_jakh_issue_parts()
        reminders = {reminder['label']: reminder['count'] for reminder in self.centre(plant)['reminders']}
        self.assertEqual(reminders['قطع إصلاح بانتظار المخازن' if self.env.lang == 'ar_001' else 'Repair parts waiting for stores'], 1)
        # R44: the request is no draft document, so its lines are removed by the ERP administrator only.
        with self.assertRaisesRegex(AccessError, (
            'اطلب من المسؤول إزالته'
            if self.env.lang == 'ar_001' else
            'Ask an administrator to remove it')), self.cr.savepoint():
            short.with_user(technician).unlink()
        short.sudo().unlink()
        # Issued lines and their request stay as the record of the repair; moves keep their part.
        for action in (lambda: line.with_user(technician).unlink(), lambda: line.with_user(technician).write({'quantity': 2}),
                       lambda: request.unlink()):
            with self.assertRaises(UserError), self.cr.savepoint():
                action()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['stock.move'].create({
                'product_id': part.id, 'product_uom_qty': 1, 'uom_id': part.uom_id.id, 'location_id': warehouse.lot_stock_id.id,
                'location_dest_id': repairs.id, 'jakh_maintenance_part_id': line.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['stock.location'].create({'name': 'QA second repairs', 'usage': 'inventory', 'company_id': self.company.id,
                                               'jakh_plant_repairs': True})

    def asset_setup(self):
        def account(code, kind):
            return self.env['account.account'].create({'name': 'QA asset ' + code, 'code': code, 'account_type': kind,
                                                       'company_ids': [Command.set(self.company.ids)]})
        accounts = {key: account(code, kind) for key, code, kind in (
            ('asset', 'QAF100', 'asset_fixed'), ('accumulated', 'QAF101', 'asset_fixed'),
            ('expense', 'QAF600', 'expense_depreciation'), ('proceeds', 'QAF120', 'asset_current'),
            ('gain', 'QAF700', 'income_other'), ('loss', 'QAF610', 'expense'))}
        journal = self.env['account.journal'].create({'name': 'QA depreciation', 'code': 'QADP', 'type': 'general',
                                                      'company_id': self.company.id})
        accountant = self.apply(self.wizard('accountant', 'qa.resources.asset.accountant'))
        return accounts, journal, accountant

    def new_asset(self, user, accounts, journal, **values):
        # Bought mid-month four months ago: at least three month-ends are due today.
        start = fields.Date.start_of(fields.Date.subtract(fields.Date.today(), months=4), 'month')
        return self.env['jakh.fixed.asset'].with_user(user).create({
            'name': 'QA Excavator CAT 320', 'acquisition_date': start + relativedelta(days=14), 'acquisition_value': 50000,
            'useful_life_months': 36, 'asset_account_id': accounts['asset'].id, 'accumulated_account_id': accounts['accumulated'].id,
            'expense_account_id': accounts['expense'].id, 'journal_id': journal.id, **values}).with_env(self.env)

    def test_finance_depreciates_a_machine_with_draft_entries_it_posts(self):
        accounts, journal, accountant = self.asset_setup()
        plant = self.apply(self.wizard('plant_manager', 'qa.resources.asset.plant'))
        storekeeper = self.apply(self.wizard('storekeeper', 'qa.resources.asset.stores'))
        excavator = self.env['maintenance.equipment'].create({'name': 'QA Excavator asset'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.new_asset(plant, accounts, journal)
        self.assertFalse(self.env['jakh.fixed.asset'].with_user(storekeeper).has_access('read'))
        asset = self.new_asset(accountant, accounts, journal, equipment_id=excavator.id)
        asset.with_user(accountant).action_confirm()
        lines = asset.line_ids
        self.assertEqual(len(lines), 36)
        self.assertEqual(lines[0].date, fields.Date.end_of(fields.Date.add(asset.acquisition_date, months=1), 'month'))
        self.assertEqual((lines[0].amount, lines[-1].amount, lines[-1].remaining_value), (1388.89, 1388.85, 0))
        self.assertAlmostEqual(sum(lines.mapped('amount')), 50000, places=2)
        with self.assertRaises(UserError), self.cr.savepoint():
            asset.with_user(accountant).write({'acquisition_value': 60000})
        # Months that have ended become draft entries, once; nothing counts until finance posts.
        due = lines.filtered(lambda line: line.date <= fields.Date.today())
        self.assertGreaterEqual(len(due), 3)
        moves = asset.with_user(accountant).action_prepare_entries()
        self.assertEqual(len(moves), len(due))
        self.assertEqual(set(due.mapped('state')), {'draft'})
        first = due[0].move_id
        self.assertEqual(first.line_ids.filtered(lambda item: item.account_id == accounts['expense']).balance, due[0].amount)
        self.assertEqual(first.line_ids.filtered(lambda item: item.account_id == accounts['accumulated']).balance, -due[0].amount)
        self.assertFalse(asset.with_user(accountant).action_prepare_entries(), 'never prepared twice')
        self.env['jakh.fixed.asset']._cron_jakh_prepare_depreciation()
        self.assertEqual(len(asset.move_ids), len(due))
        self.assertEqual(asset.depreciated_value, 0)
        due[:2].move_id.with_user(accountant).action_post()
        self.assertAlmostEqual(asset.depreciated_value, due[0].amount + due[1].amount, places=2)
        self.assertAlmostEqual(excavator.with_user(plant).jakh_book_value, 50000 - asset.depreciated_value, places=2)
        with self.assertRaises(UserError), self.cr.savepoint():
            asset.with_user(accountant).action_reset_draft()
        # An entry changed after it was prepared does not post; deleted (R44: by the ERP administrator), it is prepared
        # again.
        changed = due[2].move_id.with_user(accountant)
        expense_line = changed.line_ids.filtered(lambda item: item.account_id == accounts['expense'])
        changed.write({'line_ids': [Command.update(expense_line.id, {'debit': 100}),
                                    Command.update((changed.line_ids - expense_line).id, {'credit': 100})]})
        with self.assertRaisesRegex(UserError, ('بعد إعداده' if self.env.lang == 'ar_001' else 'changed after it was prepared')), self.cr.savepoint():
            changed.action_post()
        with self.assertRaisesRegex(AccessError, (
            'اطلب من المسؤول إزالته'
            if self.env.lang == 'ar_001' else
            'Ask an administrator to remove it')), self.cr.savepoint():
            changed.unlink()
        changed.sudo().unlink()
        self.assertEqual(due[2].state, 'planned')
        self.assertEqual(asset.with_user(accountant).action_prepare_entries(), due[2].move_id)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'jakh_asset_id': asset.id})

    def test_disposal_puts_the_difference_to_gain_or_loss_and_retires_the_machine(self):
        accounts, journal, accountant = self.asset_setup()
        crane = self.env['maintenance.equipment'].create({'name': 'QA Mobile crane asset'})
        entry = self.env['jakh.site.resource'].create({'name': crane.name, 'source_reference': 'QA-CRANE-ASSET', 'equipment_id': crane.id})
        asset = self.new_asset(accountant, accounts, journal, equipment_id=crane.id, name='QA Mobile crane 50 t')
        asset.with_user(accountant).action_confirm()
        Disposal = self.env['jakh.fixed.asset.disposal'].with_user(accountant)

        def dispose(target, **values):
            return Disposal.create({'asset_id': target.id, 'reason': 'QA sold to a dealer', **values}).action_prepare()
        sale = {'proceeds_account_id': accounts['proceeds'].id}
        with self.assertRaisesRegex(UserError, ('رحّل الإهلاك' if self.env.lang == 'ar_001' else 'Post the depreciation')), self.cr.savepoint():
            dispose(asset, proceeds=40000, gain_account_id=accounts['gain'].id, **sale)
        asset.with_user(accountant).action_prepare_entries().with_user(accountant).action_post()
        posted = asset.depreciated_value
        book = 50000 - posted
        with self.assertRaisesRegex(UserError, ('حساب إيراد' if self.env.lang == 'ar_001' else 'income account')), self.cr.savepoint():
            dispose(asset, proceeds=book + 1000, **sale)
        move = self.env['account.move'].browse(dispose(asset, proceeds=book + 1000, gain_account_id=accounts['gain'].id, **sale)['res_id'])
        balances = {line.account_id: line.balance for line in move.line_ids}
        self.assertAlmostEqual(balances[accounts['accumulated']], posted, places=2)
        self.assertAlmostEqual(balances[accounts['proceeds']], book + 1000, places=2)
        self.assertAlmostEqual(balances[accounts['asset']], -50000, places=2)
        self.assertAlmostEqual(balances[accounts['gain']], -1000, places=2)
        self.assertEqual((move.state, asset.state, crane.scrap_date), ('draft', 'running', False), 'nothing closes until finance posts')
        with self.assertRaises(UserError), self.cr.savepoint():
            dispose(asset, proceeds=0)
        move.with_user(accountant).action_post()
        self.assertEqual((asset.state, asset.book_value, crane.scrap_date), ('disposed', 0, move.date))
        self.assertFalse(asset.line_ids.filtered(lambda line: line.date > move.date))
        # The retired machine can no longer be booked to projects.
        start = fields.Datetime.now().replace(microsecond=0)
        booking = self.env['jakh.resource.assignment'].with_user(self.manager).create({
            'name': 'QA lift after sale', 'resource_id': entry.id, 'project_id': self.projects[0].id, 'wbs_id': self.wbs[0].id,
            'start_at': start + relativedelta(days=1), 'end_at': start + relativedelta(days=2), 'site_reference': 'QA', 'capacity_percent': 100})
        with self.assertRaisesRegex(UserError, ('مؤرشفة أو مُخرجة من الخدمة' if self.env.lang == 'ar_001' else 'archived or scrapped')):
            booking.action_approve()
        # Scrapped for nothing: the book value is a loss.
        scrap = self.new_asset(accountant, accounts, journal, name='QA Compactor')
        scrap.with_user(accountant).action_confirm()
        scrap.with_user(accountant).action_prepare_entries().with_user(accountant).action_post()
        loss = self.env['account.move'].browse(dispose(scrap, proceeds=0, loss_account_id=accounts['loss'].id)['res_id'])
        self.assertAlmostEqual({line.account_id: line.balance for line in loss.line_ids}[accounts['loss']], scrap.book_value, places=2)

    def test_reviewed_stores_traceability_keeps_lot_through_repair_issue_and_return(self):
        original, warehouse, repairs = self.stores_setup()
        repairs.jakh_plant_repairs = True
        product = original.copy({'name': 'QA tracked repair filter', 'tracking': 'lot', 'standard_price': 25})
        lot = self.env['stock.lot'].create({'name': 'QA-REPAIR-LOT', 'product_id': product.id, 'company_id': self.company.id})
        self.env['stock.quant']._update_available_quantity(product, warehouse.lot_stock_id, 5, lot_id=lot)
        storekeeper = self.apply(self.wizard('storekeeper', 'qa.ecosystem.lot.stores'))
        self.assertTrue(storekeeper.has_group('stock.group_production_lot'))
        self.assertTrue(storekeeper.has_group('stock.group_stock_multi_locations'))
        equipment = self.env['maintenance.equipment'].create({'name': 'QA tracked repair machine', 'company_id': self.company.id})
        request = self.env['maintenance.request'].create({'name': 'QA tracked repair', 'equipment_id': equipment.id, 'company_id': self.company.id})
        part = self.env['jakh.maintenance.part'].create({'request_id': request.id, 'product_id': product.id, 'quantity': 2})
        request.with_user(storekeeper).action_jakh_issue_parts()
        self.assertEqual(part.move_ids.move_line_ids.lot_id, lot)
        self.assertEqual(part.cost, 50)
        part.with_user(storekeeper).return_quantity = 1
        request.with_user(storekeeper).action_jakh_return_parts()
        returned = part.move_ids.filtered('origin_returned_move_id')
        self.assertEqual(returned.move_line_ids.lot_id, lot)
        self.assertEqual(part.cost, 25)
        self.assertEqual(self.env['stock.quant']._get_available_quantity(product, warehouse.lot_stock_id, lot_id=lot), 4)

    def test_multi_lot_repair_return_requires_a_source_lot_and_its_remaining_quantity(self):
        original, warehouse, repairs = self.stores_setup(); repairs.jakh_plant_repairs = True
        product = original.copy({'name': 'QA multi-lot repair part', 'tracking': 'lot', 'standard_price': 25})
        lots = self.env['stock.lot'].create([{'name': name, 'product_id': product.id, 'company_id': self.company.id} for name in ['QA-REPAIR-A', 'QA-REPAIR-B']])
        for lot, quantity in zip(lots, [3, 2]): self.env['stock.quant']._update_available_quantity(product, warehouse.lot_stock_id, quantity, lot_id=lot)
        storekeeper = self.apply(self.wizard('storekeeper', 'qa.ecosystem.multilot.stores'))
        machine = self.env['maintenance.equipment'].create({'name': 'QA multi-lot machine', 'company_id': self.company.id})
        request = self.env['maintenance.request'].create({'name': 'QA multi-lot repair', 'equipment_id': machine.id, 'company_id': self.company.id})
        part = self.env['jakh.maintenance.part'].create({'request_id': request.id, 'product_id': product.id, 'quantity': 5})
        request.with_user(storekeeper).action_jakh_issue_parts()
        part.with_user(storekeeper).return_quantity = 3
        with self.assertRaisesRegex(UserError, (
            'اختر تشغيلة أو رقماً تسلسلياً مصروفاً أصلاً'
            if self.env.lang == 'ar_001' else
            'Choose an original issued lot')):
            request.with_user(storekeeper).action_jakh_return_parts()
        part.with_user(storekeeper).return_lot_id = lots[1]
        with self.assertRaisesRegex(UserError, ('الكمية غير المستخدمة' if self.env.lang == 'ar_001' else 'unused quantity')):
            request.with_user(storekeeper).action_jakh_return_parts()
        part.with_user(storekeeper).return_lot_id = lots[0]
        request.with_user(storekeeper).action_jakh_return_parts()
        self.assertEqual(part.move_ids.filtered('origin_returned_move_id').move_line_ids.lot_id, lots[0])
        self.assertEqual(part.cost, 50)
