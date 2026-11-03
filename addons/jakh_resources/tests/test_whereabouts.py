"""Equipment register and where-is (31 October 2026, plan E1; critique 5 and 32). Fresh synthetic
database only: a machine's project and status follow the bookings that hold it (the allocation
capacity check's rule), its typed location is locked once it is in the plant register, project
managers and planners see only their own projects' machines, a shared machine shows for each of its
projects, and a project a reader may not open is never named, nor does its machine disappear."""
import importlib.util

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import Form, TransactionCase, tagged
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
        """The where-is rows of a machine as ``user`` reads them, largest share first. Without a user, the
        named rows: the superuser also reads each booking row's twin without its project."""
        self.env.invalidate_all()
        Where = (self.Where.with_user(user) if user else self.Where).with_context(active_test=False)
        domain = [('equipment_id', '=', equipment.id)] + ([] if user else [('project_withheld', '=', False)])
        return Where.search(domain, order='share desc, id')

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
        # Shared at part capacity: one row per project with its share; the larger share is the main row,
        # which names the project on the machine's own form.
        draft.action_cancel()
        self.assertEqual(self.where(crane).status, 'available')
        self.book(crane, self.villa, self.villa_wbs, capacity=40)
        self.book(crane, self.tower, self.tower_wbs, capacity=60)
        rows = self.where(crane)
        self.assertEqual([(row.project_id, row.share, row.headline) for row in rows],
                         [(self.tower, 60, True), (self.villa, 40, False)])
        crane.invalidate_recordset()
        self.assertEqual((crane.jakh_status, crane.jakh_project_id), ('on_project', self.tower))
        self.assertEqual(self.env['maintenance.equipment'].search([('jakh_project_id', '=', self.villa.id)]), crane)
        # Rows have their own ids, so each project's row opens on its own.
        self.assertEqual(len(set(self.Where.with_context(active_test=False).search([('equipment_id', '=', crane.id)]).ids)), 4)
        # A machine nobody books has one row.
        idle = self.machine('QA spare generator')
        self.assertEqual((len(self.where(idle)), self.where(idle).headline, self.where(idle).share), (1, True, 0))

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
        # The rate is finance data (decision 2): the plant team, who neither see nor write it, cannot clear it
        # by changing ownership. The change is refused and the rate and ownership stay as they were.
        owned = self.machine('QA owned roller')
        roller = owned.jakh_resource_ids
        roller.with_user(self.manager).write({'hourly_rate': 85})
        for ownership in ('borrowed', 'hired_in'):
            with self.subTest(ownership=ownership), self.assertRaises(UserError), self.cr.savepoint():
                roller.with_user(plant).write({'ownership': ownership, 'owner_partner_id': self.owner.id})
        roller.invalidate_recordset()
        self.assertEqual((roller.sudo().hourly_rate, roller.ownership), (85, 'owned'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            roller.with_user(plant).write({'ownership': 'borrowed', 'owner_partner_id': self.owner.id, 'hourly_rate': 0})
        # Someone who keeps rates clears it in the same change, on the record and tracked in its chatter. On
        # the form, the change of ownership proposes the zero rate to them only.
        self.assertIn('hourly_rate', self.env['jakh.site.resource']._track_get_fields())
        with Form(roller.with_user(self.manager)) as form:
            form.ownership = 'borrowed'
            form.owner_partner_id = self.owner
            self.assertEqual(form.hourly_rate, 0)
        self.assertEqual((roller.sudo().hourly_rate, owned.jakh_ownership), (0, 'borrowed'))
        # Zero is a default: finance or a manager may still set a rate on purpose, and moving between hired in
        # and borrowed, or re-sending the same ownership (an import), keeps it.
        roller.with_user(self.manager).write({'ownership': 'hired_in', 'hourly_rate': 10})
        roller.with_user(plant).write({'ownership': 'hired_in'})
        roller.with_user(plant).write({'ownership': 'borrowed'})
        self.assertEqual((roller.sudo().hourly_rate, roller.ownership), (10, 'borrowed'))
        # A unit without a rate changes ownership freely, also for the plant team.
        spare = self.machine('QA spare pump').jakh_resource_ids
        spare.with_user(plant).write({'ownership': 'borrowed', 'owner_partner_id': self.owner.id})
        self.assertEqual((spare.ownership, spare.sudo().hourly_rate), ('borrowed', 0))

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
        # The plant team and Directors see every machine, auditors too (read only).
        plant = self.person('plant_manager', 'qa.whereis.plant')
        auditor = self.person('auditor', 'qa.whereis.auditor')
        machines = on_tower | on_villa | in_yard
        for user in (plant, self.manager, auditor):
            with self.subTest(user=user.login):
                self.assertEqual(self.Where.with_user(user).search([('equipment_id', 'in', machines.ids)]).equipment_id, machines)
        self.assertEqual(self.Where.with_user(plant).search([('equipment_id', '=', on_villa.id)]).project_id, self.villa)
        # Nobody changes the register through it; people outside plant and projects do not read it. Equipment
        # managers (the workshop, and the HR and fleet officers upstream Odoo makes equipment managers) do not
        # read bookings: they see a machine's status on its form, never its project, booking or return date.
        with self.assertRaises(AccessError):
            rows.with_user(manager).write({'status': 'available'})
        engineer = self.person('site_engineer', 'qa.whereis.engineer', projects=self.tower)
        workshop = self.person('workshop_supervisor', 'qa.whereis.workshop.supervisor')
        for user in (engineer, workshop, self.equipment_manager):
            with self.subTest(outside=user.login), self.assertRaises(AccessError):
                self.Where.with_user(user).search([])
            machine = self.env['maintenance.equipment'].with_user(user).browse(on_tower.id)
            self.assertEqual((machine.jakh_status, machine.jakh_project_id, machine.jakh_expected_return),
                             ('on_project', self.env['project.project'], False))
        self.assertFalse(self.env['maintenance.equipment'].with_user(workshop).search([('jakh_project_id', '!=', False)]))
        self.assertIn(on_tower, self.env['maintenance.equipment'].with_user(workshop).search([('jakh_status', '=', 'on_project')]))

    def test_a_shared_machine_shows_on_each_project_to_its_own_managers(self):
        """A crane shared 60/40 by two projects: the manager of the smaller share finds it too, and each
        manager sees only their own project's row (review of 31 October 2026)."""
        crane = self.machine('QA shared crane')
        self.book(crane, self.tower, self.tower_wbs, capacity=60)
        self.book(crane, self.villa, self.villa_wbs, capacity=40)
        for project, share in ((self.villa, 40), (self.tower, 60)):
            with self.subTest(project=project.name):
                manager = self.person('project_manager', 'qa.whereis.share.' + str(share), projects=project)
                planner = self.person('planner', 'qa.whereis.share.planner.' + str(share), projects=project)
                for user in (manager, planner):
                    rows = self.where(crane, user)
                    self.assertEqual([(row.project_id, row.share) for row in rows], [(project, share)])
                    self.assertEqual(rows.read(['project_id'])[0]['project_id'][0], project.id)
                    self.assertFalse(self.Where.with_user(user).search([('project_id', 'not in', project.ids)]))
                    Equipment = self.env['maintenance.equipment'].with_user(user)
                    self.assertEqual(Equipment.browse(crane.id).jakh_project_id, project)
                    self.assertEqual(Equipment.search([('jakh_project_id', '=', project.id)]), crane)
        # The plant team sees both shares; the machine's main row is the larger one.
        plant = self.person('plant_manager', 'qa.whereis.share.plant')
        self.assertEqual(self.where(crane, plant).project_id, self.tower | self.villa)
        self.assertEqual(self.env['maintenance.equipment'].with_user(plant).browse(crane.id).jakh_project_id, self.tower)

    def test_a_project_the_plant_team_may_not_open_is_withheld_not_hidden(self):
        """A project open to its members only: the plant team and auditors still find the machine booked to
        it, with its status and return date, but never the project, its booking or their names."""
        private = self.env['project.project'].with_user(self.manager).create({
            'name': 'QA where-is private tower', 'company_id': self.company.id, 'privacy_visibility': 'followers'})
        private_wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'QA private frame', 'code': 'QA-WHERE-P',
                                                                           'project_id': private.id})
        private_wbs.action_release()
        crane = self.machine('QA private crane')
        booking = self.book(crane, private, private_wbs)
        plant = self.person('plant_manager', 'qa.whereis.private.plant')
        auditor = self.person('auditor', 'qa.whereis.private.auditor')
        for user in (plant, auditor):
            with self.subTest(user=user.login):
                self.assertFalse(private.with_user(user).has_access('read'), 'The project is open to its members only')
                row = self.where(crane, user)
                self.assertEqual((len(row), row.status, row.project_withheld, row.expected_return),
                                 (1, 'on_project', True, booking.end_at))
                values = row.read(['project_id', 'assignment_id', 'display_name'])[0]
                self.assertEqual((values['project_id'], values['assignment_id']), (False, False))
                self.assertNotIn(private.name, str(row.web_read({'project_id': {'fields': {'display_name': {}}},
                                                                 'assignment_id': {'fields': {'display_name': {}}},
                                                                 'display_name': {}})))
                self.assertIn(row, self.Where.with_user(user).search([('status', '=', 'on_project')]))
                with self.assertRaises(AccessError), self.cr.savepoint():
                    row.read(['booked_project_id'])
                machine = self.env['maintenance.equipment'].with_user(user).browse(crane.id)
                self.assertEqual((machine.jakh_status, machine.jakh_project_id, machine.jakh_expected_return),
                                 ('on_project', self.env['project.project'], booking.end_at))
                self.assertFalse(self.Where.with_user(user).search([('project_id', '=', private.id)]))
        # The Director may open the project, so reads its named row and never the twin.
        row = self.where(crane, self.manager)
        self.assertEqual((len(row), row.project_id, row.project_withheld), (1, private, False))
        # The plant team still counts the machine among those on a project.
        self.assertEqual(self.Where.with_user(plant)._read_group([('equipment_id', '=', crane.id)], ['status'], ['__count']),
                         [('on_project', 1)])

    def test_bookings_hold_their_machine_by_the_capacity_check_rule(self):
        """Where-is and allocation agree on what holds a machine (critique 32): a booking whose actuals were
        prepared early holds it until its end, and one that ended without being closed is overdue back."""
        crane = self.machine('QA early crane')
        early = self.book(crane, self.tower, self.tower_wbs, start_days=-1, days=10)
        early.write({'actual_hours': 6, 'actual_cost': 600, 'actual_cost_reason': 'QA agreed charge', 'completion_reference': 'QA crane log early'})
        early.action_prepare_actual()
        self.assertEqual(early.state, 'completed')
        self.assertEqual((self.where(crane).status, self.where(crane).project_id, self.where(crane).expected_return),
                         ('on_project', self.tower, early.end_at))
        clash = self.book(crane, self.villa, self.villa_wbs, start_days=1, approve=False)
        with self.assertRaises(UserError), self.cr.savepoint():
            clash.action_approve()
        # Ended but still allocated: overdue back from that project, and due back now.
        pump = self.machine('QA overdue pump')
        late = self.book(pump, self.villa, self.villa_wbs, start_days=-6, days=2)
        row = self.where(pump)
        self.assertEqual((row.status, row.project_id, row.assignment_id, row.expected_return), ('overdue', self.villa, late, late.end_at))
        pump.invalidate_recordset()
        self.assertEqual((pump.jakh_status, pump.jakh_project_id), ('overdue', self.villa))
        self.assertIn(row, self.Where.search([('status', 'in', ('on_project', 'idle', 'overdue')), ('expected_return', '<=', fields.Datetime.now())]))
        # A newer booking that holds it now wins; once the old one is closed, the machine is back.
        current = self.book(pump, self.tower, self.tower_wbs, start_days=-1, days=3)
        self.assertEqual((self.where(pump).status, self.where(pump).assignment_id), ('on_project', current))
        current.action_cancel()
        self.assertEqual(self.where(pump).status, 'overdue')
        late.write({'actual_hours': 10, 'actual_cost': 1000, 'actual_cost_reason': 'QA agreed charge', 'completion_reference': 'QA pump log'})
        late.action_prepare_actual()
        self.assertEqual((self.where(pump).status, self.where(pump).project_id), ('available', self.env['project.project']))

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
        # The stored flags come from the plant register: they cannot be written to unlock the location, and
        # the lock reads the register itself.
        for values in ({'jakh_registered': False}, {'jakh_ownership': 'hired_in'}, {'jakh_registered': False, 'location_id': bay.id}):
            with self.subTest(values=values), self.assertRaises(AccessError), self.cr.savepoint():
                Equipment.browse(loose.id).write(values)
        self.env.flush_all()
        self.env.cr.execute('UPDATE maintenance_equipment SET jakh_registered = FALSE WHERE id = %s', [loose.id])
        loose.invalidate_recordset()
        with self.assertRaises(UserError), self.cr.savepoint():
            Equipment.browse(loose.id).write({'location_id': bay.id})
        # Server flows (transfers, a later slice) move it as the superuser.
        loose.sudo().write({'location_id': bay.id})
        self.assertEqual(loose.location_id, bay)
        arch = self.env['maintenance.equipment'].with_user(self.equipment_manager).get_view(
            self.env.ref('maintenance.hr_equipment_view_form').id)['arch']
        self.assertIn('jakh_registered', arch)
        # Hidden, not only read-only, until transfers keep it: it would contradict the project beside it.
        self.assertRegex(arch, r'name="location_id"[^>]*readonly="jakh_registered"')
        self.assertRegex(arch, r'name="location_id"[^>]*invisible="jakh_registered"')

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
            'auditor': {'jakh_resources.menu_equipment_whereabouts'},
        }
        for code, xmlids in expected.items():
            with self.subTest(designation=code):
                user = self.person(code, 'qa.whereis.menus.' + code)
                self.assertLessEqual(xmlids, self.menus(user))
        for code in ('storekeeper', 'workshop_supervisor'):
            with self.subTest(outside=code):
                self.assertNotIn('jakh_resources.menu_equipment_whereabouts', self.menus(self.person(code, 'qa.whereis.menus.' + code)))
        # The report catalogue lists it for the plant team, project managers, planners and auditors (Q01).
        for code in ('plant_manager', 'project_manager', 'planner', 'auditor'):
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
        self.assertEqual(entry.with_context(lang='ar_001').audience,
                         'فريق الآليات والمعدات، مدير الإنشاءات، المدققون، مديرو المشاريع ومخططو المشاريع (مشاريعهم)')
        self.assertEqual(entry.status, 'standard')
        self.assertEqual(entry.home_menu_id, self.env.ref('jakh_resources.menu_equipment_whereabouts'))
