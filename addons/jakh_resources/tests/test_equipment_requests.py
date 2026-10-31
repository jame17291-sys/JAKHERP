"""Equipment and tool requests (1 November 2026, plan E4; owner decisions 1 and 3; critique 7 to 9, 12 to 16,
19, 21, 44 and 66). Fresh synthetic database only.

Engineers raise requests on their projects and never see other projects' names; the plant team and stores
source them internal first, and hire, lease or purchase needs the reason internal options were rejected;
approval rules route them with step conditions checked as each step is reached, a step nobody else may decide
waits for a Director, and the submitter never approves; Fulfil books company units, raises transfers that wait
for the releasing project's consent, requisitions split by WBS line and supplier that skip the project
manager, and company purchases that leave no commitment on the project, all without new rights for the plant
team or stores. The clock is frozen on 2 November 2026."""
import importlib.util
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestEquipmentRequests(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.eqr.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.director_two = user('director.two', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.pm_a = user('pm.a', 'jakh_core.group_project_manager')
        cls.pm_b = user('pm.b', 'jakh_core.group_project_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.stores = user('stores', 'jakh_core.group_storekeeper')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.company.write({'tz': 'Asia/Dubai', 'jakh_budget_check': 'block', 'jakh_capex_threshold': 0, 'jakh_equipment_fast_limit': 0})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.company.jakh_plant_yard_location_id = cls.warehouse.lot_stock_id
        Project = cls.env['project.project'].with_user(cls.director)
        cls.site_a = Project.create({'name': 'QA request site A', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                     'user_id': cls.pm_a.id})
        cls.site_b = Project.create({'name': 'QA request site B', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                     'user_id': cls.pm_b.id})
        cls.site_c = Project.create({'name': 'QA request site C', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        cls.site_a.message_subscribe(partner_ids=cls.engineer.partner_id.ids)
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        cls.frame_a = Wbs.create({'name': 'QA site A frame', 'code': 'QA-EQR-A1', 'project_id': cls.site_a.id, 'budget_amount': 900000})
        cls.prelims_a = Wbs.create({'name': 'QA site A establishment', 'code': 'QA-EQR-A2', 'project_id': cls.site_a.id,
                                    'budget_amount': 900000})
        cls.frame_b = Wbs.create({'name': 'QA site B frame', 'code': 'QA-EQR-B1', 'project_id': cls.site_b.id, 'budget_amount': 900000})
        cls.frame_c = Wbs.create({'name': 'QA site C frame', 'code': 'QA-EQR-C1', 'project_id': cls.site_c.id, 'budget_amount': 900000})
        (cls.frame_a | cls.prelims_a | cls.frame_b | cls.frame_c).action_release()
        cls.lifting = cls.env.ref('jakh_resources.equipment_category_lifting')
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.capacity = cls.env.ref('jakh_resources.capability_lifting_capacity')
        cls.crane_free = cls.machine('QA free crane', 60)
        cls.crane_b = cls.machine('QA crane on site B', 50)
        cls.crane_small = cls.machine('QA small crane', 30)
        cls.crane_c = cls.machine('QA crane on site C', 55)
        Booking = cls.env['jakh.resource.assignment'].with_user(cls.director)
        for crane, project, wbs in ((cls.crane_b, cls.site_b, cls.frame_b), (cls.crane_c, cls.site_c, cls.frame_c)):
            Booking.create({'name': 'QA hold ' + crane.name, 'resource_id': crane.jakh_resource_ids.id, 'project_id': project.id,
                            'wbs_id': wbs.id, 'start_at': dubai(date(2026, 10, 20)), 'end_at': dubai(date(2027, 1, 1)),
                            'site_reference': 'QA plot'}).action_approve()
        Category = cls.env['product.category']
        cls.scaffold = Category.create({'name': 'QA request scaffold', 'jakh_tracking_class': 'returnable', 'jakh_cost_type': 'equipment'})
        cls.hire_category = Category.create({'name': 'QA plant hire services', 'jakh_tracking_class': 'service', 'jakh_cost_type': 'equipment'})
        cls.consumables = Category.create({'name': 'QA request consumables', 'jakh_tracking_class': 'consumable'})
        Product = cls.env['product.product']
        cls.tube = Product.create({'name': 'QA request scaffold tube', 'type': 'consu', 'is_storable': True, 'standard_price': 50,
                                   'categ_id': cls.scaffold.id})
        cls.discs = Product.create({'name': 'QA request cutting discs', 'type': 'consu', 'is_storable': True, 'standard_price': 5,
                                    'categ_id': cls.consumables.id})
        cls.crane_hire = Product.create({'name': 'QA crane hire', 'type': 'service', 'categ_id': cls.hire_category.id})
        cls.tower_hire = Product.create({'name': 'QA light tower hire', 'type': 'service', 'categ_id': cls.hire_category.id})
        cls.new_crane = Product.create({'name': 'QA new 50 t crane', 'type': 'consu', 'standard_price': 400000})
        cls.env['stock.quant']._update_available_quantity(cls.tube, cls.warehouse.lot_stock_id, 100)
        Partner = cls.env['res.partner']
        cls.hirer, cls.lighting, cls.dealer = (Partner.create({'name': name}) for name in
                                               ('QA crane hirer', 'QA lighting hirer', 'QA crane dealer'))
        cls.Entry = cls.env['jakh.project.control.entry']

    @classmethod
    def machine(cls, name, tonnes):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.cranes.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'hourly_rate': 10,
                                              'source_reference': 'QA-EQR-' + name.upper().replace(' ', '-')})
        cls.env['jakh.equipment.capability.value'].create({'equipment_id': equipment.id, 'capability_id': cls.capacity.id, 'value': tonnes})
        return equipment

    def load_rules(self):
        self.env['jakh.approval.rule'].with_user(self.director).action_load_recommended()

    def request(self, lines, user=None, project=None, wbs=None):
        project = project or self.site_a
        wbs = wbs or self.frame_a
        values = []
        for line in lines:
            line = dict(line)
            capability = line.pop('capability', None)
            values.append(Command.create({'wbs_id': wbs.id, 'date_from': date(2026, 11, 5), 'date_to': date(2026, 11, 20),
                                          **({'capability_ids': [Command.create({'capability_id': self.capacity.id, 'minimum': capability})]}
                                             if capability else {}), **line}))
        return self.env['jakh.equipment.request'].with_user(user or self.engineer).create({
            'project_id': project.id, 'wbs_id': wbs.id, 'required_date': date(2026, 11, 5), 'reason': 'QA lifting the roof steel',
            'line_ids': values})

    def route(self, request):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', request._name), ('res_id', '=', request.id)],
                                                                order='id desc', limit=1)

    def source(self, line, user, **values):
        line.with_user(user).write(values)

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic request acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def test_engineers_never_see_other_projects_names(self):
        self.load_rules()
        request = self.request([{'equipment_category_id': self.lifting.id, 'capability': 40}])
        line = request.line_ids
        # Candidates are the company's machines of the category and its types with the capability asked for.
        self.assertEqual(line.sudo()._jakh_candidates().equipment_id, self.crane_free | self.crane_b | self.crane_c)
        as_engineer = line.with_user(self.engineer)
        self.assertEqual(as_engineer.availability_summary, '3 units of this kind in the company, 1 free for these dates.')
        self.assertNotIn('QA request site B', as_engineer.availability_html)
        self.assertNotIn('QA crane on site B', as_engineer.availability_html, 'The requester sees how many candidates, not the units')
        as_pm = line.with_user(self.pm_a)
        self.assertIn('QA crane on site B', as_pm.availability_html)
        self.assertIn('Another project', as_pm.availability_html)
        self.assertNotIn('QA request site B', as_pm.availability_html)
        self.assertIn('QA request site B', line.with_user(self.plant).availability_html)
        # The plant team sources a transfer from site B; its name and the snapshot are theirs to read (critique 19).
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        self.source(line, self.plant, source='transfer', source_project_id=self.site_b.id,
                    source_resource_ids=[Command.set(self.crane_b.jakh_resource_ids.ids)])
        request.with_user(self.plant).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertEqual(line.sourced_by, self.plant)
        self.assertIn('QA request site B', line.sudo().availability_snapshot)
        for field in ('availability_snapshot', 'source_project_id', 'source_resource_ids'):
            with self.subTest(field=field), self.assertRaises(AccessError), self.cr.savepoint():
                line.with_user(self.engineer).read([field])
        self.assertIn('QA request site B', line.with_user(self.director).read(['availability_snapshot'])[0]['availability_snapshot'])
        # Consumables are issued through a site material request, not asked for here.
        with self.assertRaises(UserError), self.cr.savepoint():
            self.request([{'product_id': self.discs.id, 'quantity': 10}])

    def test_hire_needs_the_reason_internal_options_were_rejected(self):
        self.load_rules()
        request = self.request([{'equipment_category_id': self.cranes.id, 'capability': 100, 'operator_mode': 'supplier'}])
        line = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        # The engineer and the project manager do not source; stores do not source machines.
        for user in (self.engineer, self.pm_a, self.stores):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                line.with_user(user).write({'source': 'hire'})
        self.source(line, self.plant, source='hire', supplier_id=self.hirer.id, purchase_product_id=self.crane_hire.id)
        with self.assertRaisesRegex(UserError, 'Say why'), self.cr.savepoint():
            request.with_user(self.plant).action_approve()
        self.assertEqual(request.state, 'submitted')
        self.source(line, self.plant, rejected_internal_reason='No company crane lifts 100 t.')
        request.with_user(self.plant).action_approve()
        self.assertEqual(request.state, 'approved')
        # A company unit that is booked elsewhere cannot be sourced as free.
        other = self.request([{'equipment_category_id': self.cranes.id}])
        other.with_user(self.engineer).action_submit()
        other.with_user(self.pm_a).action_approve()
        self.source(other.line_ids, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_b.jakh_resource_ids.ids)])
        with self.assertRaisesRegex(UserError, 'not free'), self.cr.savepoint():
            other.with_user(self.plant).action_approve()

    def test_routes_follow_step_conditions_and_the_submitter_never_approves(self):
        # No rule yet: the company gets the recommended one with its first request (critique 14).
        Rule = self.env['jakh.approval.rule'].sudo()
        self.assertFalse(Rule.search([('document_model', '=', 'jakh.equipment.request')]))
        own = self.request([{'equipment_category_id': self.cranes.id}], user=self.pm_a)
        own.with_user(self.pm_a).action_submit()
        rule = Rule.search([('document_model', '=', 'jakh.equipment.request')])
        self.assertEqual(rule.step_ids.mapped('condition_code'), ['equipment_need', 'equipment_machines', 'equipment_items', 'equipment_capex'])
        route = self.route(own)
        # The project manager raised it, so the need review has nobody else: a Director decides it (critique 7).
        self.assertEqual(route.step_id.name, 'Project manager review')
        self.assertTrue(route._step_escalated())
        self.assertIn(self.director, route._current_approvers())
        with self.assertRaises(AccessError), self.cr.savepoint():
            own.with_user(self.pm_a).action_approve()
        own.with_user(self.director).action_approve()
        self.assertEqual(route.step_id.name, 'Plant sourcing')
        self.source(own.line_ids, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        own.with_user(self.plant).action_approve()
        self.assertEqual((own.state, route.state), ('approved', 'approved'))
        self.assertEqual(route.decision_ids.filtered(lambda row: row.decision == 'skipped').mapped('step_name'),
                         ['Stores sourcing', 'Construction Director: purchase or lease'])

        # Tools only, below the company's limit: stores alone approve it.
        self.company.jakh_equipment_fast_limit = 5000
        tools = self.request([{'product_id': self.tube.id, 'quantity': 20}])
        tools.with_user(self.engineer).action_submit()
        route = self.route(tools)
        self.assertEqual(route.step_id.name, 'Stores sourcing')
        with self.assertRaises(AccessError), self.cr.savepoint():
            tools.with_user(self.engineer).action_approve()
        self.source(tools.line_ids, self.stores, source='yard_store')
        tools.with_user(self.stores).action_approve()
        self.assertEqual(tools.state, 'approved')
        # Above the limit the project manager reviews it first.
        self.company.jakh_equipment_fast_limit = 500
        larger = self.request([{'product_id': self.tube.id, 'quantity': 20}])
        larger.with_user(self.engineer).action_submit()
        self.assertEqual(self.route(larger).step_id.name, 'Project manager review')

        # Where rules exist but none applies, only a Director who did not raise it approves (critique 14).
        rule.active = False
        legacy = self.request([{'equipment_category_id': self.cranes.id}], user=self.director)
        legacy.with_user(self.director).action_submit()
        self.assertFalse(legacy._jakh_pending_request())
        self.source(legacy.line_ids, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        for user in (self.director, self.plant, self.pm_a):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                legacy.with_user(user).action_approve()
        legacy.with_user(self.director_two).action_approve()
        self.assertEqual(legacy.state, 'approved')

    def test_fulfil_books_units_and_raises_transfers_for_the_releasing_site(self):
        self.load_rules()
        request = self.request([{'equipment_category_id': self.cranes.id}, {'equipment_category_id': self.cranes.id},
                                {'equipment_category_id': self.cranes.id}])
        free, from_b, from_c = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        self.source(free, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        self.source(from_b, self.plant, source='transfer', source_project_id=self.site_b.id,
                    source_resource_ids=[Command.set(self.crane_b.jakh_resource_ids.ids)])
        self.source(from_c, self.plant, source='transfer', source_project_id=self.site_c.id,
                    source_resource_ids=[Command.set(self.crane_c.jakh_resource_ids.ids)])
        request.with_user(self.plant).action_approve()
        # The plant team gains no rights on bookings or transfers (decision 3).
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.resource.assignment'].with_user(self.plant).create({
                'name': 'QA direct', 'resource_id': self.crane_free.jakh_resource_ids.id, 'project_id': self.site_a.id,
                'wbs_id': self.frame_a.id, 'start_at': dubai(date(2026, 11, 5)), 'end_at': dubai(date(2026, 11, 21)), 'site_reference': 'QA'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.with_user(self.engineer).action_fulfil()
        request.with_user(self.plant).action_fulfil()
        self.assertEqual(request.state, 'done')
        booking = free.sudo().assignment_ids
        self.assertEqual((booking.state, booking.resource_id, booking.approved_by, booking.created_from_request_by),
                         ('approved', self.crane_free.jakh_resource_ids, self.plant, self.plant))
        self.assertEqual((booking.start_at, booking.end_at), (dubai(date(2026, 11, 5)), dubai(date(2026, 11, 21))))
        commitment = self.Entry.search([('source_model', '=', booking._name), ('source_id', '=', booking.id), ('entry_type', '=', 'commitment')])
        self.assertTrue(commitment.amount > 0)
        self.assertEqual(commitment.equipment_id, self.crane_free)
        # Transfers wait only for the releasing project's consent (critique 10).
        transfers = request.sudo().transfer_ids
        self.assertEqual(len(transfers), 2)
        to_b = transfers.filtered(lambda transfer: transfer.from_project_id == self.site_b)
        self.assertEqual((to_b.state, to_b.submitted_by, to_b.needs_release, to_b.needs_acceptance, to_b.needs_plant_approval),
                         ('submitted', self.plant, True, False, False))
        with self.assertRaises(UserError), self.cr.savepoint():
            to_b.with_user(self.pm_a).action_accept()
        to_b.with_user(self.pm_b).action_release()
        self.assertEqual(to_b.state, 'approved')
        # Site C has no manager: its release is a Director's, never left empty (critique 7).
        to_c = transfers - to_b
        with self.assertRaises(AccessError), self.cr.savepoint():
            to_c.with_user(self.pm_a).action_release()
        to_c.with_user(self.director).action_release()
        self.assertEqual(to_c.state, 'approved')
        events = self.env['jakh.audit.event'].search([('resource_model', '=', request._name), ('resource_id', '=', request.id),
                                                      ('operation', '=', 'equipment_request.fulfilled')])
        self.assertEqual(events.actor_id, self.plant)

    def test_fulfil_lends_yard_items_through_stores(self):
        self.company.jakh_equipment_fast_limit = 5000
        self.site_a.with_user(self.pm_a).action_jakh_create_store()
        self.site_a.with_user(self.director).jakh_returnable_wbs_id = self.prelims_a
        request = self.request([{'product_id': self.tube.id, 'quantity': 40}])
        self.assertIn('100 in the plant yard', request.line_ids.with_user(self.engineer).availability_summary)
        request.with_user(self.engineer).action_submit()
        self.source(request.line_ids, self.stores, source='yard_store')
        request.with_user(self.stores).action_approve()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.equipment.transfer'].with_user(self.stores).create({'to_project_id': self.site_a.id})
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(self.plant).action_fulfil()  # stores fulfil tools and items
        request.with_user(self.stores).action_fulfil()
        loan = request.sudo().transfer_ids
        self.assertEqual((loan.from_project_id, loan.to_project_id, loan.state, loan.line_ids.product_id, loan.line_ids.quantity),
                         (self.env['project.project'], self.site_a, 'approved', self.tube, 40))
        self.assertEqual(loan.created_from_request_by, self.stores)

    def test_fulfil_splits_requisitions_and_skips_the_project_manager(self):
        self.load_rules()
        request = self.request([{'equipment_category_id': self.cranes.id}, {'equipment_category_id': self.cranes.id, 'wbs_id': self.prelims_a.id},
                                {'equipment_category_id': self.lifting.id}])
        crane_frame, crane_prelims, tower = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        reason = {'rejected_internal_reason': 'Every company crane is booked for these dates.'}
        self.source(crane_frame, self.plant, source='hire', supplier_id=self.hirer.id, purchase_product_id=self.crane_hire.id, **reason)
        self.source(crane_prelims, self.plant, source='hire', supplier_id=self.hirer.id, purchase_product_id=self.crane_hire.id, **reason)
        self.source(tower, self.plant, source='hire', supplier_id=self.lighting.id, purchase_product_id=self.tower_hire.id, **reason)
        request.with_user(self.plant).action_approve()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.purchase.request'].with_user(self.plant).create({
                'project_id': self.site_a.id, 'wbs_id': self.frame_a.id, 'material_plan_reference': 'QA'})
        request.with_user(self.plant).action_fulfil()
        requisitions = request.sudo().purchase_request_ids
        # One requisition per WBS line and supplier (critique 44).
        self.assertEqual(sorted((row.wbs_id.code, row.supplier_id.name) for row in requisitions),
                         [('QA-EQR-A1', 'QA crane hirer'), ('QA-EQR-A1', 'QA lighting hirer'), ('QA-EQR-A2', 'QA crane hirer')])
        for requisition in requisitions:
            with self.subTest(requisition=requisition.name):
                self.assertEqual((requisition.state, requisition.jakh_need_approved, requisition.created_from_request_by),
                                 ('submitted', True, self.plant))
                route = self.route(requisition)
                self.assertEqual(route.submitted_by_id, self.plant)
                # The project manager approved the need on the request; Finance approves the price (critique 12).
                self.assertEqual(route.step_id.name, 'Finance approval')
                self.assertIn('Project manager', route.decision_ids.filtered(lambda row: row.decision == 'skipped').mapped('step_name'))
                self.assertNotIn(self.pm_a, route._current_approvers())
        self.assertEqual(crane_frame.sudo().purchase_request_id.line_ids.product_id, self.crane_hire)
        self.assertIn('Hire: Mobile cranes', crane_frame.sudo().purchase_request_id.line_ids.name)

    def test_a_capital_purchase_leaves_no_project_commitment(self):
        self.load_rules()
        self.company.jakh_require_wbs_on_purchases = True
        request = self.request([{'equipment_category_id': self.cranes.id}])
        line = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        self.source(line, self.plant, source='purchase', supplier_id=self.dealer.id, purchase_product_id=self.new_crane.id,
                    rejected_internal_reason='The company needs its own 50 t crane for the next three projects.')
        request.with_user(self.plant).action_approve()
        # Without a capital threshold, every plant purchase goes to the Construction Director (decision 1).
        route = self.route(request)
        self.assertEqual((request.state, route.step_id.name), ('submitted', 'Construction Director: purchase or lease'))
        request.with_user(self.director).action_approve()
        self.assertEqual(request.state, 'approved')
        before = self.Entry.search_count([('project_id', '=', self.site_a.id)])
        request.with_user(self.plant).action_fulfil()
        order = request.sudo().purchase_order_ids
        self.assertEqual((order.jakh_company_purchase, order.partner_id, order.created_from_request_by), (True, self.dealer, self.plant))
        self.assertFalse(order.order_line.jakh_wbs_id)
        self.assertEqual(order.picking_type_id, self.warehouse.in_type_id, 'Delivered to the plant yard')
        with self.assertRaises(UserError), self.cr.savepoint():
            order.order_line.with_user(self.director).jakh_wbs_id = self.frame_a
        order.with_user(self.director).button_confirm()
        self.assertEqual(order.state, 'purchase')
        self.assertEqual(self.Entry.search_count([('project_id', '=', self.site_a.id)]), before, 'No project commitment (critique 21)')
        self.assertFalse(self.Entry.search([('source_model', '=', 'purchase.order.line'), ('source_id', 'in', order.order_line.ids)]))
        # With a threshold, a purchase below it skips the Director; one of unknown value does not.
        self.company.jakh_capex_threshold = 500000
        cheaper = self.request([{'equipment_category_id': self.cranes.id}])
        cheaper.with_user(self.engineer).action_submit()
        cheaper.with_user(self.pm_a).action_approve()
        values = dict(source='purchase', supplier_id=self.dealer.id, purchase_product_id=self.new_crane.id,
                      rejected_internal_reason='A second crane for the yard.')
        self.source(cheaper.line_ids, self.plant, **values)
        with self.assertRaises(AccessError), self.cr.savepoint():
            cheaper.line_ids.with_user(self.plant).estimated_unit_price = 1  # money is not the plant team's (decision 2)
        cheaper.line_ids.with_user(self.pm_a).estimated_unit_price = 300000
        cheaper.with_user(self.plant).action_approve()
        self.assertEqual(cheaper.state, 'approved')

    def test_requests_reach_engineers_the_plant_team_and_stores(self):
        menu = 'jakh_resources.menu_equipment_requests'
        for code in ('site_engineer', 'technical_engineer', 'project_manager', 'plant_manager', 'storekeeper', 'planner', 'director'):
            with self.subTest(designation=code):
                user = self.person(code, 'qa.eqr.menus.' + code)
                loaded = self.env['ir.ui.menu'].with_user(user).load_menus(False)
                self.assertIn(menu, {item['xmlid'] for key, item in loaded.items() if isinstance(key, int)})
        for login in ('qa.eqr.menus.plant_manager', 'qa.eqr.menus.project_manager'):
            user = self.env['res.users'].search([('login', '=', login)])
            sections = self.env['jakh.report.catalogue'].with_user(user).get_catalogue()
            self.assertIn('Q02', {entry['code'] for section in sections for entry in section['entries']})
        # A request from the project form and from the site diary.
        action = self.site_a.with_user(self.engineer).action_jakh_equipment_requests()
        self.assertEqual((action['domain'], action['context']['default_project_id']), ([('project_id', '=', self.site_a.id)], self.site_a.id))
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({'project_id': self.site_a.id, 'date': date(2026, 11, 2),
                                                                             'work_done': 'QA steel'})
        context = diary.with_user(self.engineer).action_jakh_request_equipment()['context']
        self.assertEqual((context['default_project_id'], context['default_diary_id']), (self.site_a.id, diary.id))
        # Engineers raise requests on their own projects only.
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.request([{'equipment_category_id': self.cranes.id}], project=self.site_b, wbs=self.frame_b)

    def test_upgrade_renews_the_arabic_audience_of_the_request_report(self):
        self.env['res.lang']._activate_lang('ar_001')
        entry = self.env.ref('jakh_resources.report_q02')
        entry.update_field_translations('audience', {'ar_001': 'QA old audience'})
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.11.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_post_migrate_20_0_1_11_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.1.10.0')
        self.env.invalidate_all()
        self.assertEqual(entry.with_context(lang='ar_001').audience, entry.with_context(lang='en_US').audience)
        self.env.ref('base.module_jakh_resources')._update_translations(['ar_001'])
        self.env.invalidate_all()
        self.assertEqual(entry.with_context(lang='ar_001').audience, 'فريق الآليات والمعدات، المخازن، مديرو المشاريع، المهندسون')
        self.assertEqual((entry.status, entry.home_menu_id), ('standard', self.env.ref('jakh_resources.menu_equipment_requests')))
