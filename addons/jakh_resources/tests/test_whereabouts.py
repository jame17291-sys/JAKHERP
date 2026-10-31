"""Equipment register and where-is (31 October 2026, plan E1; critique 5 and 32). Fresh synthetic
database only: a machine's project and status follow its active booking, its typed location is
locked once it is in the plant register, and project managers see only their own projects' machines."""
import importlib.util

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestEquipmentWhereabouts(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.administrator = new_test_user(cls.env, login='qa.whereis.administrator', groups='base.group_system', context=context, **companies)
        cls.manager = new_test_user(cls.env, login='qa.whereis.director', groups='jakh_core.group_manager', context=context, **companies)
        cls.equipment_manager = new_test_user(cls.env, login='qa.whereis.workshop', groups='maintenance.group_equipment_manager',
                                              context=context, **companies)
        Project = cls.env['project.project'].with_user(cls.manager)
        cls.tower = Project.create({'name': 'QA where-is tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        cls.villa = Project.create({'name': 'QA where-is villa', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        Wbs = cls.env['jakh.wbs'].with_user(cls.manager)
        cls.tower_wbs = Wbs.create({'name': 'QA tower frame', 'code': 'QA-WHERE-T', 'project_id': cls.tower.id})
        cls.villa_wbs = Wbs.create({'name': 'QA villa frame', 'code': 'QA-WHERE-V', 'project_id': cls.villa.id})
        (cls.tower_wbs | cls.villa_wbs).action_release()
        cls.owner = cls.env['res.partner'].create({'name': 'QA Plant Hire Supplier'})
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.Where = cls.env['jakh.equipment.whereabouts']

    def machine(self, name, register=True, **values):
        """A machine in Maintenance and, with ``register``, its plant register entry (``values`` added)."""
        equipment = self.env['maintenance.equipment'].create({'name': name, 'category_id': self.cranes.id, 'company_id': self.company.id})
        if register:
            self.env['jakh.site.resource'].with_user(self.manager).create({
                'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-' + name.upper().replace(' ', '-'),
                **values})
        return equipment

    def book(self, equipment, project, wbs, start_days=-1, days=5, capacity=100, approve=True):
        start = fields.Datetime.now().replace(microsecond=0) + relativedelta(days=start_days)
        booking = self.env['jakh.resource.assignment'].with_user(self.manager).create({
            'name': 'QA booking ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': project.id,
            'wbs_id': wbs.id, 'start_at': start, 'end_at': start + relativedelta(days=days), 'site_reference': 'QA plot',
            'capacity_percent': capacity})
        if approve:
            booking.action_approve()
        return booking

    def where(self, equipment, user=None):
        self.env.invalidate_all()
        Where = self.Where.with_user(user) if user else self.Where
        return Where.with_context(active_test=False).search([('equipment_id', '=', equipment.id)])

    def person(self, code, login, projects=None):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        scope = {'project_scope': 'assigned', 'project_ids': [Command.set(projects.ids)]} if projects else {'project_scope': 'company'}
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'name': login, 'login': login, 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic where-is acceptance', **scope})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id

    def menus(self, user):
        return {menu['xmlid'] for key, menu in self.env['ir.ui.menu'].with_user(user).load_menus(False).items() if isinstance(key, int)}

    def test_an_allocated_booking_puts_the_unit_on_its_project(self):
        crane = self.machine('QA 60 t crane')
        self.assertEqual((self.where(crane).status, self.where(crane).project_id), ('available', self.env['project.project']))
        # Booked for later, or only drafted: still in the yard.
        self.book(crane, self.villa, self.villa_wbs, start_days=10)
        draft = self.book(crane, self.tower, self.tower_wbs, approve=False)
        self.assertEqual(self.where(crane).status, 'available')
        draft.action_approve()
        row = self.where(crane)
        self.assertEqual((row.status, row.project_id, row.assignment_id), ('on_project', self.tower, draft))
        self.assertEqual(row.expected_return, draft.end_at)
        self.assertEqual((row.category_id, row.type_id, row.tracking_class), (self.cranes.jakh_parent_id, self.cranes, 'heavy_plant'))
        self.assertEqual((row.registered, row.ownership), (True, 'owned'))
        # What the unit can do shows beside where it is (critique 37).
        self.env['jakh.equipment.capability.value'].create({
            'equipment_id': crane.id, 'capability_id': self.env.ref('jakh_resources.capability_lifting_capacity').id, 'value': 60})
        self.assertIn('60 t', self.where(crane).with_context(lang='en_US').capabilities)
        crane.invalidate_recordset()
        self.assertEqual((crane.jakh_status, crane.jakh_project_id, crane.jakh_expected_return), ('on_project', self.tower, draft.end_at))
        self.assertEqual(self.env['maintenance.equipment'].search([('jakh_project_id', '=', self.tower.id)]), crane)
        self.assertIn(crane, self.env['maintenance.equipment'].search([('jakh_status', '=', 'on_project')]))
        # The typed location plays no part: only the booking moves the machine.
        self.assertFalse(crane.location_id)
        # A breakdown keeps it on its project, down for repair.
        breakdown = self.env['maintenance.request'].create({'name': 'QA hydraulic leak', 'equipment_id': crane.id,
                                                            'maintenance_type': 'corrective'})
        self.assertEqual((self.where(crane).status, self.where(crane).project_id), ('down_for_repair', self.tower))
        breakdown.write({'state': 'done'})
        # Shared at part capacity: the larger share names the project.
        draft.action_cancel()
        self.assertEqual(self.where(crane).status, 'available')
        self.book(crane, self.villa, self.villa_wbs, capacity=40)
        self.book(crane, self.tower, self.tower_wbs, capacity=60)
        self.assertEqual(self.where(crane).project_id, self.tower)
        # A booking whose period has ended leaves the project.
        ended = self.machine('QA concrete pump')
        self.book(ended, self.villa, self.villa_wbs, start_days=-6, days=2)
        self.assertEqual((self.where(ended).status, self.where(ended).project_id), ('available', self.env['project.project']))

    def test_a_scrapped_unit_shows_scrapped(self):
        crane = self.machine('QA old crane')
        self.book(crane, self.tower, self.tower_wbs)
        crane.write({'scrap_date': fields.Date.today()})
        row = self.where(crane)
        self.assertEqual((row.status, row.project_id), ('scrapped', self.tower))
        self.assertIn(crane, self.env['maintenance.equipment'].search([('jakh_status', '=', 'scrapped')]))
        archived = self.machine('QA retired roller', register=False)
        archived.write({'active': False})
        self.assertEqual(self.where(archived).status, 'scrapped')
        self.assertFalse(self.where(archived).registered)
        self.assertNotIn(self.where(archived), self.Where.search([]), 'Archived machines are out of the default list')

    def test_hired_in_units_their_owner_and_a_zero_rate(self):
        plant = self.person('plant_manager', 'qa.whereis.plant.owner')
        Resources = self.env['jakh.site.resource'].with_user(plant)
        hired = self.machine('QA hired telehandler', register=False)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Resources.create({'name': 'QA hired telehandler', 'equipment_id': hired.id, 'source_reference': 'QA-HIRED-1',
                              'ownership': 'hired_in'})
        entry = Resources.create({'name': 'QA hired telehandler', 'equipment_id': hired.id, 'source_reference': 'QA-HIRED-1',
                                  'ownership': 'hired_in', 'owner_partner_id': self.owner.id})
        self.assertEqual(entry.sudo().hourly_rate, 0)
        self.assertEqual((hired.jakh_ownership, self.where(hired).status, self.where(hired).owner_partner_id),
                         ('hired_in', 'hired_in', self.owner))
        self.book(hired, self.tower, self.tower_wbs)
        self.assertEqual((self.where(hired).status, self.where(hired).ownership), ('on_project', 'hired_in'))
        # An owned machine with a rate that becomes borrowed: the plant team never sees the rate, which drops to zero.
        owned = self.machine('QA owned roller')
        roller = owned.jakh_resource_ids
        roller.with_user(self.manager).write({'hourly_rate': 85})
        roller.with_user(plant).write({'ownership': 'borrowed', 'owner_partner_id': self.owner.id})
        self.assertEqual((roller.sudo().hourly_rate, owned.jakh_ownership), (0, 'borrowed'))
        # Zero is a default: finance or a manager may still set a rate on purpose.
        roller.with_user(self.manager).write({'ownership': 'hired_in', 'hourly_rate': 10})
        self.assertEqual(roller.sudo().hourly_rate, 10)

    def test_idle_when_the_hour_meter_has_not_moved_for_seven_days(self):
        crane = self.machine('QA idle crane')
        self.book(crane, self.tower, self.tower_wbs, start_days=-12, days=30)
        Readings = self.env['jakh.equipment.meter.reading'].with_user(self.equipment_manager)
        today = fields.Date.context_today(self.env.user)
        Readings.create({'equipment_id': crane.id, 'date': today - relativedelta(days=10), 'hours': 1200})
        self.assertEqual(self.where(crane).status, 'on_project', 'No reading in the last 7 days says nothing')
        Readings.create({'equipment_id': crane.id, 'date': today - relativedelta(days=2), 'hours': 1200})
        self.assertEqual((self.where(crane).status, self.where(crane).project_id), ('idle', self.tower))
        Readings.create({'equipment_id': crane.id, 'date': today, 'hours': 1206})
        self.assertEqual(self.where(crane).status, 'on_project')
        # A machine booked less than 7 days ago is not idle yet.
        fresh = self.machine('QA new crane')
        self.book(fresh, self.villa, self.villa_wbs, start_days=-3)
        Readings.create([{'equipment_id': fresh.id, 'date': today - relativedelta(days=9), 'hours': 50},
                         {'equipment_id': fresh.id, 'date': today, 'hours': 50}])
        self.assertEqual(self.where(fresh).status, 'on_project')

    def test_a_project_manager_sees_where_is_only_for_their_projects(self):
        on_tower, on_villa, in_yard = self.machine('QA tower crane'), self.machine('QA villa crane'), self.machine('QA yard crane')
        self.book(on_tower, self.tower, self.tower_wbs)
        self.book(on_villa, self.villa, self.villa_wbs)
        manager = self.person('project_manager', 'qa.whereis.pm', projects=self.tower)
        self.env.invalidate_all()
        rows = self.Where.with_user(manager).search([('equipment_id', 'in', (on_tower | on_villa | in_yard).ids)])
        self.assertEqual(rows.equipment_id, on_tower)
        self.assertEqual(rows.project_id, self.tower)
        # Machines are native records every employee may read: their where-is fields still keep the
        # other project's name from this project manager.
        Equipment = self.env['maintenance.equipment'].with_user(manager)
        self.assertEqual(Equipment.browse(on_villa.id).jakh_project_id, self.env['project.project'])
        self.assertEqual(Equipment.browse(on_villa.id).jakh_status, 'on_project')
        self.assertEqual(Equipment.browse(on_tower.id).jakh_project_id, self.tower)
        self.assertFalse(Equipment.search([('jakh_project_id', '=', self.villa.id)]))
        self.assertFalse(self.Where.with_user(manager).search([('project_id', '=', self.villa.id)]))
        # The plant team, Directors and equipment managers see every machine.
        plant = self.person('plant_manager', 'qa.whereis.plant')
        machines = on_tower | on_villa | in_yard
        for user in (plant, self.manager, self.equipment_manager):
            with self.subTest(user=user.login):
                self.assertEqual(self.Where.with_user(user).search([('equipment_id', 'in', machines.ids)]).equipment_id, machines)
        self.assertEqual(self.Where.with_user(plant).search([('equipment_id', '=', on_villa.id)]).project_id, self.villa)
        # Nobody changes the register through it; people outside plant and projects do not read it.
        with self.assertRaises(AccessError):
            rows.with_user(manager).write({'status': 'available'})
        engineer = self.person('site_engineer', 'qa.whereis.engineer', projects=self.tower)
        with self.assertRaises(AccessError):
            self.Where.with_user(engineer).search([])
        self.assertFalse(self.env['maintenance.equipment'].with_user(engineer).browse(on_tower.id).jakh_project_id)

    def test_location_cannot_be_typed_on_a_registered_unit(self):
        yard = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1).lot_stock_id
        bay = self.env['stock.location'].create({'name': 'QA workshop bay', 'usage': 'internal', 'location_id': yard.location_id.id})
        loose = self.machine('QA loose compactor', register=False)
        Equipment = self.env['maintenance.equipment'].with_user(self.equipment_manager)
        Equipment.browse(loose.id).write({'location_id': yard.id})
        self.assertEqual(loose.location_id, yard, 'Not in the plant register: the native field stays editable')
        self.env['jakh.site.resource'].with_user(self.manager).create({'name': loose.name, 'kind': 'plant', 'equipment_id': loose.id,
                                                                         'source_reference': 'QA-LOOSE-1'})
        self.assertTrue(loose.jakh_registered)
        with self.assertRaises(UserError):
            Equipment.browse(loose.id).write({'location_id': bay.id})
        with self.assertRaises(UserError):
            Equipment.browse(loose.id).write({'location_id': False})
        Equipment.browse(loose.id).write({'location_id': yard.id, 'note': '<p>Unchanged location</p>'})
        # Server flows (transfers, a later slice) move it as the superuser.
        loose.sudo().write({'location_id': bay.id})
        self.assertEqual(loose.location_id, bay)
        arch = self.env['maintenance.equipment'].with_user(self.equipment_manager).get_view(
            self.env.ref('maintenance.hr_equipment_view_form').id)['arch']
        self.assertIn('jakh_registered', arch)
        self.assertRegex(arch, r'name="location_id"[^>]*readonly="jakh_registered"')

    def test_register_menus_reach_their_designations(self):
        register = self.env.ref('jakh_operations.menu_plant_registers')
        self.assertEqual(register.parent_id, self.env.ref('jakh_operations.menu_area_plant'))
        for xmlid in ('jakh_resources.menu_equipment_whereabouts', 'jakh_operations.menu_plant_register', 'jakh_operations.menu_site_resources'):
            self.assertEqual(self.env.ref(xmlid).parent_id, register, xmlid)
        expected = {
            'plant_manager': {'jakh_resources.menu_equipment_whereabouts', 'jakh_operations.menu_plant_register'},
            'project_manager': {'jakh_resources.menu_equipment_whereabouts', 'jakh_operations.menu_site_resources'},
            'planner': {'jakh_resources.menu_equipment_whereabouts'},
            'director': {'jakh_resources.menu_equipment_whereabouts', 'jakh_operations.menu_site_resources'},
        }
        for code, xmlids in expected.items():
            with self.subTest(designation=code):
                user = self.person(code, 'qa.whereis.menus.' + code)
                self.assertLessEqual(xmlids, self.menus(user))
        storekeeper = self.person('storekeeper', 'qa.whereis.menus.storekeeper')
        self.assertNotIn('jakh_resources.menu_equipment_whereabouts', self.menus(storekeeper))
        # The report catalogue lists it for the plant team and project managers (Q01).
        for code in ('plant_manager', 'project_manager'):
            with self.subTest(hub=code):
                user = self.env['res.users'].search([('login', '=', 'qa.whereis.menus.' + code)])
                sections = self.env['jakh.report.catalogue'].with_user(user).get_catalogue()
                self.assertIn('Q01', {entry['code'] for section in sections for entry in section['entries']})

    def test_upgrade_renews_the_arabic_audience_of_the_register_report(self):
        self.env['res.lang']._activate_lang('ar_001')
        entry = self.env.ref('jakh_resources.report_q01')
        entry.with_context(lang='ar_001').write({'audience': 'فريق الآليات والمعدات، مديرو المشاريع، المخازن'})
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.7.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_post_migrate_20_0_1_7_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.1.6.0')
        self.env.invalidate_all()
        self.assertEqual(entry.with_context(lang='ar_001').audience, entry.with_context(lang='en_US').audience)
        self.env.ref('base.module_jakh_resources')._update_translations(['ar_001'])
        self.env.invalidate_all()
        self.assertEqual(entry.with_context(lang='ar_001').audience, 'فريق الآليات والمعدات، مدير الإنشاءات، مديرو المشاريع (مشاريعهم)')
        self.assertEqual(entry.status, 'standard')
        self.assertEqual(entry.home_menu_id, self.env.ref('jakh_resources.menu_equipment_whereabouts'))
