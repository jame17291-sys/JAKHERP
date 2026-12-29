"""Equipment and tool requests (1 November 2026, plan E4; owner decisions 1 and 3; critique 7 to 9, 12 to 16,
19, 21, 44 and 66). Fresh synthetic database only.

Engineers raise requests on their projects and never see other projects' names; the plant team and stores
source them internal first, and hire, lease or purchase needs the reason internal options were rejected;
approval rules route them with step conditions checked as each step is reached, a step nobody else may decide
waits for a Director (the only Director too), and neither the submitter nor the requester approves; Fulfil
books company units, raises transfers that wait for the releasing project's consent while they stay as
raised, draft requisitions split by WBS line and supplier that procurement prices before they are submitted,
whose need cannot change and whose rule skips the project manager, and company purchases that leave no
commitment on the project, buy only what was approved and need a Director above what a Director approved, all
without new rights for the plant team or stores. Lines that cannot be fulfilled are cancelled, and lines whose
documents are cancelled are open again. The clock is frozen on 2 November 2026."""
import importlib.util
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.resource_workflow import SERVER_BOOKING


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestEquipmentRequests(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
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
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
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

    def price(self, requisition, unit_price, user=None):
        """Procurement prices every line of a requisition, then submits it."""
        for line in requisition.line_ids:
            self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': unit_price})
        requisition.with_user(user or self.buyer).action_submit()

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
        self.assertEqual(as_engineer.availability_summary, (
            '3 وحدات من هذا النوع في الشركة، 1 منها متاحة في هذه التواريخ.'
            if self.env.lang == 'ar_001' else
            '3 units of this kind in the company, 1 free for these dates.'))
        self.assertNotIn('QA request site B', as_engineer.availability_html)
        self.assertNotIn('QA crane on site B', as_engineer.availability_html, 'The requester sees how many candidates, not the units')
        as_pm = line.with_user(self.pm_a)
        self.assertIn('QA crane on site B', as_pm.availability_html)
        self.assertIn(('مشروع آخر' if self.env.lang == 'ar_001' else 'Another project'), as_pm.availability_html)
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
        with self.assertRaisesRegex(UserError, ('اذكر لماذا' if self.env.lang == 'ar_001' else 'Say why')), self.cr.savepoint():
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
        with self.assertRaisesRegex(UserError, ('غير متاحة' if self.env.lang == 'ar_001' else 'not free')), self.cr.savepoint():
            other.with_user(self.plant).action_approve()

    def test_routes_follow_step_conditions_and_the_submitter_never_approves(self):
        # No rule yet: the company gets the recommended one with its first request (critique 14).
        Rule = self.env['jakh.approval.rule'].sudo()
        self.assertFalse(Rule.search([('company_id', '=', self.company.id), ('document_model', '=', 'jakh.equipment.request')]))
        own = self.request([{'equipment_category_id': self.cranes.id}], user=self.pm_a)
        own.with_user(self.pm_a).action_submit()
        rule = Rule.search([('company_id', '=', self.company.id), ('document_model', '=', 'jakh.equipment.request')])
        self.assertEqual(rule.step_ids.mapped('condition_code'), ['equipment_need', 'equipment_machines', 'equipment_items', 'equipment_capex'])
        route = self.route(own)
        # The project manager raised it, so the need review has nobody else: a Director decides it (critique 7).
        self.assertEqual(route.step_id.name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        self.assertTrue(route._step_escalated())
        self.assertIn(self.director, route._current_approvers())
        with self.assertRaises(AccessError), self.cr.savepoint():
            own.with_user(self.pm_a).action_approve()
        own.with_user(self.director).action_approve()
        self.assertEqual(route.step_id.name, ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing'))
        self.source(own.line_ids, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        own.with_user(self.plant).action_approve()
        self.assertEqual((own.state, route.state), ('approved', 'approved'))
        self.assertEqual(route.decision_ids.filtered(lambda row: row.decision == 'skipped').mapped('step_name'),
                         [('تحديد مصادر المخازن' if self.env.lang == 'ar_001' else 'Stores sourcing'), (
            'مدير الإنشاءات: شراء أو إيجار'
            if self.env.lang == 'ar_001' else
            'Construction Director: purchase or lease')])

        # Tools only, below the company's limit: stores alone approve it.
        self.company.jakh_equipment_fast_limit = 5000
        tools = self.request([{'product_id': self.tube.id, 'quantity': 20}])
        tools.with_user(self.engineer).action_submit()
        route = self.route(tools)
        self.assertEqual(route.step_id.name, ('تحديد مصادر المخازن' if self.env.lang == 'ar_001' else 'Stores sourcing'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            tools.with_user(self.engineer).action_approve()
        self.source(tools.line_ids, self.stores, source='yard_store')
        tools.with_user(self.stores).action_approve()
        self.assertEqual(tools.state, 'approved')
        # Above the limit the project manager reviews it first.
        self.company.jakh_equipment_fast_limit = 500
        larger = self.request([{'product_id': self.tube.id, 'quantity': 20}])
        larger.with_user(self.engineer).action_submit()
        self.assertEqual(self.route(larger).step_id.name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))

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

    def test_the_requester_never_decides_and_a_low_value_route_keeps_the_project_manager(self):
        self.load_rules()
        # The project manager raises a request that an engineer submits: the need review still escalates, and the
        # requester decides no step of it (separation of duties covers whoever raised it).
        own = self.request([{'equipment_category_id': self.cranes.id}], user=self.pm_a)
        own.with_user(self.engineer).action_submit()
        route = self.route(own)
        self.assertEqual((route.step_id.name, route.submitted_by_id), (('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'), self.engineer))
        self.assertTrue(route._step_escalated())
        self.assertNotIn(self.pm_a, route._current_approvers())
        with self.assertRaisesRegex(AccessError, ('أنت من أنشأ' if self.env.lang == 'ar_001' else 'You raised')), self.cr.savepoint():
            own.with_user(self.pm_a).action_approve()
        own.with_user(self.director).action_approve()
        self.assertEqual(route.step_id.name, ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing'))

        # Below the low-value limit stores alone approve tools and items, so nobody reviewed the need for the project:
        # hiring what stores could not lend goes to the project manager on the requisition, and a transfer from another
        # project asks the receiving project's consent (critique 12 applies only to a reviewed need).
        self.company.jakh_equipment_fast_limit = 5000
        for project in (self.site_a, self.site_b):
            project.with_user(self.director).action_jakh_create_store()
        self.site_a.with_user(self.director).jakh_returnable_wbs_id = self.prelims_a
        self.env['stock.quant']._update_available_quantity(self.tube, self.site_b._jakh_returnable_location(), 30)
        tools = self.request([{'product_id': self.tube.id, 'quantity': 20}, {'product_id': self.tube.id, 'quantity': 10}],
                             wbs=self.prelims_a)
        hired, lent = tools.line_ids
        tools.with_user(self.engineer).action_submit()
        self.assertEqual(self.route(tools).step_id.name, ('تحديد مصادر المخازن' if self.env.lang == 'ar_001' else 'Stores sourcing'))
        self.source(hired, self.stores, source='hire', supplier_id=self.hirer.id, purchase_product_id=self.tower_hire.id,
                    rejected_internal_reason='QA the yard tubes are promised to another site.')
        self.source(lent, self.stores, source='transfer', source_project_id=self.site_b.id)
        tools.with_user(self.stores).action_approve()
        self.assertFalse(tools._jakh_need_reviewed())
        tools.with_user(self.stores).action_fulfil()
        requisition = hired.sudo().purchase_request_id
        self.assertFalse(requisition.jakh_need_approved)
        # Priced per tube and working day (plan E6): 20 tubes for the 12 working days asked, 24,000.
        self.assertEqual(requisition.line_ids.quantity, 240)
        self.price(requisition, 100)
        self.assertEqual(self.route(requisition).step_id.name, ('مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager'))
        transfer = tools.sudo().transfer_ids
        self.assertEqual((transfer.request_consented, transfer.needs_release, transfer.needs_acceptance, transfer.needs_plant_approval),
                         (False, True, True, True))

    def test_one_director_decides_the_steps_nobody_else_may_or_the_route_is_refused(self):
        # A company whose only Construction Director decides a need review they stood in for, then its purchase step.
        company = self.env['res.company'].create({'name': 'QA one-Director company', 'currency_id': self.company.currency_id.id,
                                                  'tz': 'Asia/Dubai'})
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        user = lambda login, groups: new_test_user(self.env, login='qa.eqr.one.' + login, groups=groups, context=context,
                                                   company_id=company.id, company_ids=[Command.set(company.ids)])
        director, pm, plant = user('director', 'jakh_core.group_manager'), user('pm', 'jakh_core.group_project_manager'), user(
            'plant', 'jakh_core.group_plant')
        project = self.env['project.project'].with_user(director).with_context(allowed_company_ids=company.ids).create({
            'name': 'QA one-Director site', 'company_id': company.id, 'privacy_visibility': 'employees', 'user_id': pm.id})
        wbs = self.env['jakh.wbs'].with_user(director).with_context(allowed_company_ids=company.ids).create({
            'name': 'QA one-Director frame', 'code': 'QA-EQR-ONE', 'project_id': project.id, 'budget_amount': 900000})
        wbs.with_user(director).action_release()

        def capital(raiser):
            request = self.env['jakh.equipment.request'].with_user(raiser).with_context(allowed_company_ids=company.ids).create({
                'project_id': project.id, 'wbs_id': wbs.id, 'required_date': date(2026, 11, 5), 'reason': 'QA a crane of our own',
                'line_ids': [Command.create({'equipment_category_id': self.cranes.id, 'wbs_id': wbs.id, 'date_from': date(2026, 11, 5),
                                             'date_to': date(2026, 11, 20)})]})
            request.with_user(raiser).action_submit()
            return request

        bought = capital(pm)
        route = self.route(bought)
        self.assertEqual((route.step_id.name, set(route._current_approvers())), (('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'), {director}))
        bought.with_user(director).action_approve()
        self.source(bought.line_ids, plant, source='purchase', supplier_id=self.dealer.id, purchase_product_id=self.new_crane.id,
                    rejected_internal_reason='QA the company has no crane.')
        bought.with_user(plant).action_approve()
        # Every Director decided an earlier step: the only one decides this one too, rather than nobody (critique 7).
        self.assertEqual((route.step_id.name, set(route._current_approvers())), ((
            'مدير الإنشاءات: شراء أو إيجار'
            if self.env.lang == 'ar_001' else
            'Construction Director: purchase or lease'), {director}))
        bought.with_user(director).action_approve()
        self.assertEqual(bought.state, 'approved')
        # The only Director raised it: nobody may decide its Director step, so reaching it is refused with the reason.
        own = capital(director)
        own.with_user(pm).action_approve()
        self.source(own.line_ids, plant, source='purchase', supplier_id=self.dealer.id, purchase_product_id=self.new_crane.id,
                    rejected_internal_reason='QA the company has no crane.')
        with self.assertRaisesRegex(UserError, ('لا أحد يستطيع أن يقرر' if self.env.lang == 'ar_001' else 'Nobody can decide')), self.cr.savepoint():
            own.with_user(plant).action_approve()
        self.assertEqual((own.state, self.route(own).step_id.name), ('submitted', ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing')))
        # Where rules exist and none applies, a request only its own Director could approve is refused at submission.
        self.env['jakh.approval.rule'].sudo().search([('company_id', '=', company.id)]).active = False
        with self.assertRaisesRegex(UserError, (
            'لا تنطبق أي قاعدة اعتماد'
            if self.env.lang == 'ar_001' else
            'No approval rule applies')), self.cr.savepoint():
            capital(director)

    def test_lines_are_fulfilled_on_their_own_or_cancelled(self):
        self.load_rules()
        request = self.request([{'equipment_category_id': self.cranes.id}, {'equipment_category_id': self.cranes.id}])
        first, second = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        self.source(first, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        self.source(second, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_small.jakh_resource_ids.ids)])
        request.with_user(self.plant).action_approve()
        # Before Fulfil, a project manager books the small crane elsewhere.
        self.env['jakh.resource.assignment'].with_user(self.director).create({
            'name': 'QA taken', 'resource_id': self.crane_small.jakh_resource_ids.id, 'project_id': self.site_c.id,
            'wbs_id': self.frame_c.id, 'start_at': dubai(date(2026, 11, 1)), 'end_at': dubai(date(2026, 12, 1)),
            'site_reference': 'QA plot'}).action_approve()
        with self.assertRaisesRegex(UserError, (
            'نفّذ البنود الأخرى'
            if self.env.lang == 'ar_001' else
            'Fulfil the other lines on their own')), self.cr.savepoint():
            request.with_user(self.plant).action_fulfil()
        first.with_user(self.plant).action_jakh_fulfil()
        self.assertEqual((first.line_state, second.line_state, request.state), ('fulfilled', 'sourced', 'approved'))
        second.with_user(self.pm_a).action_jakh_cancel()
        self.assertEqual((second.line_state, request.state), ('cancelled', 'done'))
        # An approved request nothing was fulfilled from is cancelled as a whole.
        idle = self.request([{'equipment_category_id': self.cranes.id}])
        idle.with_user(self.engineer).action_submit()
        idle.with_user(self.pm_a).action_approve()
        self.source(idle.line_ids, self.plant, source='own_fleet', source_resource_ids=[Command.set(self.crane_free.jakh_resource_ids.ids)])
        with self.assertRaises(UserError), self.cr.savepoint():
            idle.with_user(self.plant).action_approve()  # the free crane is now booked by the first request
        self.source(idle.line_ids, self.plant, source_resource_ids=[Command.set(self.crane_small.jakh_resource_ids.ids)])
        with self.assertRaises(UserError), self.cr.savepoint():
            idle.with_user(self.plant).action_approve()
        self.source(idle.line_ids, self.plant, source='hire', supplier_id=self.hirer.id, purchase_product_id=self.crane_hire.id,
                    source_resource_ids=[Command.clear()], rejected_internal_reason='QA every crane is booked.')
        idle.with_user(self.plant).action_approve()
        idle.with_user(self.engineer).action_cancel()
        self.assertEqual((idle.state, idle.line_ids.line_state), ('cancelled', 'cancelled'))
        # Only the budget refusal hides its amounts from the plant team; any other refusal passes as it is.
        draft_wbs = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA unreleased', 'code': 'QA-EQR-A9',
                                                                           'project_id': self.site_a.id, 'budget_amount': 1})
        booking = self.env['jakh.resource.assignment'].with_context(_jakh_server_booking=SERVER_BOOKING).create({
            'name': 'QA unreleased', 'resource_id': self.crane_c.jakh_resource_ids.id, 'project_id': self.site_a.id,
            'wbs_id': draft_wbs.id, 'start_at': dubai(date(2027, 2, 1)), 'end_at': dubai(date(2027, 2, 2)), 'site_reference': 'QA'})
        with self.assertRaisesRegex(UserError, ('هيكل تجزئة عمل ذي ميزانية مُجازة' if self.env.lang == 'ar_001' else 'released WBS')), self.cr.savepoint():
            first.with_user(self.plant)._jakh_allocate(booking)
        tight = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA tight', 'code': 'QA-EQR-A8',
                                                                      'project_id': self.site_a.id, 'budget_amount': 1})
        tight.with_user(self.director).action_release()
        booking.write({'wbs_id': tight.id})
        with self.assertRaisesRegex(UserError, (
            'لا يكفي المتبقي من ميزانية'
            if self.env.lang == 'ar_001' else
            'not enough budget left')), self.cr.savepoint():
            first.with_user(self.plant)._jakh_allocate(booking)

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
        # Refused and sent back to draft, it is no longer the transfer the request approved: it asks every consent, and
        # it is cancelled rather than deleted.
        to_b.with_user(self.pm_b).action_return_to_draft()
        self.assertEqual((to_b.request_consented, to_b.needs_acceptance, to_b.needs_plant_approval), (False, True, True))
        with self.assertRaises(UserError), self.cr.savepoint():
            to_b.with_user(self.plant).unlink()
        to_b.with_user(self.plant).action_submit()
        to_b.with_user(self.pm_b).action_release()
        self.assertEqual(to_b.state, 'submitted', 'The receiving project and the plant team consent again')
        to_b.with_user(self.pm_a).action_accept()
        to_b.with_user(self.director).action_plant_approve()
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
        # A cancelled transfer opens its line again: the plant team fulfils it again (a new transfer, which site C
        # refuses), or the requester cancels it.
        self.assertEqual(request.state, 'done')
        to_c.with_user(self.plant).action_cancel()
        self.assertEqual((request.state, from_c.line_state), ('approved', 'sourced'))
        from_c.with_user(self.plant).action_jakh_fulfil()
        again = request.sudo().transfer_ids - transfers
        self.assertEqual((again.state, again.request_consented, request.state), ('submitted', True, 'done'))
        again.with_user(self.plant).action_cancel()
        from_c.with_user(self.engineer).action_jakh_cancel()
        self.assertEqual((request.state, from_c.line_state), ('done', 'cancelled'))
        # A cancelled booking opens its line too.
        free.sudo().assignment_ids.with_user(self.pm_a).action_cancel()
        self.assertEqual((request.state, free.line_state), ('approved', 'sourced'))
        # Server values cannot be forged through the context, which would apply them after the checks.
        attempts = {
            'an approved request': lambda: self.env['jakh.equipment.request'].with_user(self.engineer).with_context(
                default_state='approved', default_approved_by=self.director.id).create({
                    'project_id': self.site_a.id, 'required_date': date(2026, 11, 5), 'reason': 'QA forged'}),
            'a fulfilled line': lambda: self.env['jakh.equipment.request.line'].with_user(self.engineer).with_context(
                default_fulfilled=True).create({'request_id': self.request([]).id, 'equipment_category_id': self.cranes.id,
                                                'wbs_id': self.frame_a.id}),
            'a consent-free transfer': lambda: self.env['jakh.equipment.transfer'].with_user(self.pm_a).with_context(
                default_request_id=request.id, default_request_consented=True).create({
                    'from_project_id': self.site_b.id, 'to_project_id': self.site_a.id, 'to_wbs_id': self.frame_a.id}),
            'an approved transfer': lambda: self.env['jakh.equipment.transfer'].with_user(self.pm_a).with_context(
                default_state='approved').create({'from_project_id': self.site_b.id, 'to_project_id': self.site_a.id}),
            'a company purchase': lambda: self.env['purchase.order'].with_user(self.buyer).with_context(
                default_jakh_company_purchase=True).create({'partner_id': self.dealer.id}),
            'a request purchase': lambda: self.env['purchase.order'].with_user(self.buyer).with_context(
                default_jakh_equipment_request_id=request.id).create({'partner_id': self.dealer.id}),
            'a request requisition': lambda: self.env['jakh.purchase.request'].with_user(self.pm_a).with_context(
                default_jakh_equipment_request_id=request.id).create({
                    'project_id': self.site_a.id, 'wbs_id': self.frame_a.id, 'material_plan_reference': 'QA forged'}),
            'a request booking': lambda: self.env['jakh.resource.assignment'].with_user(self.pm_a).with_context(
                default_request_line_id=free.id).create({
                    'name': 'QA forged', 'resource_id': self.crane_small.jakh_resource_ids.id, 'project_id': self.site_a.id,
                    'wbs_id': self.frame_a.id, 'start_at': dubai(date(2026, 12, 5)), 'end_at': dubai(date(2026, 12, 6)),
                    'site_reference': 'QA'}),
        }
        for label, attempt in attempts.items():
            with self.subTest(attempt=label), self.assertRaises(AccessError), self.cr.savepoint():
                attempt()

    def test_fulfil_lends_yard_items_through_stores(self):
        self.company.jakh_equipment_fast_limit = 5000
        self.site_a.with_user(self.pm_a).action_jakh_create_store()
        self.site_a.with_user(self.director).jakh_returnable_wbs_id = self.prelims_a
        request = self.request([{'product_id': self.tube.id, 'quantity': 40}])
        self.assertIn(('100 في ساحة الآليات' if self.env.lang == 'ar_001' else '100 in the plant yard'), request.line_ids.with_user(self.engineer).availability_summary)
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
        # One requisition per WBS line and supplier (critique 44), left in draft for procurement to price.
        self.assertEqual(sorted((row.wbs_id.code, row.supplier_id.name) for row in requisitions),
                         [('QA-EQR-A1', 'QA crane hirer'), ('QA-EQR-A1', 'QA lighting hirer'), ('QA-EQR-A2', 'QA crane hirer')])
        self.assertEqual(set(requisitions.mapped('state')), {'draft'})
        self.assertEqual(set(requisitions.mapped('jakh_need_approved')), {True})
        self.assertEqual(crane_frame.sudo().purchase_request_id.line_ids.product_id, self.crane_hire)
        self.assertIn(('استئجار: الرافعات المتنقلة' if self.env.lang == 'ar_001' else 'Hire: Mobile cranes'), crane_frame.sudo().purchase_request_id.line_ids.name)
        # What the request approved stays as it is: no new line, quantity, product or WBS line, by anyone, nor deletion.
        frame = crane_frame.sudo().purchase_request_id
        attempts = {
            'more cranes': lambda user: frame.line_ids.with_user(user).write({'quantity': 5}),
            'another product': lambda user: frame.line_ids.with_user(user).write({'product_id': self.tower_hire.id}),
            'a new line': lambda user: frame.with_user(user).write({'line_ids': [Command.create({
                'name': 'QA cement', 'product_id': self.discs.id, 'uom_id': self.discs.uom_id.id, 'quantity': 200})]}),
            'another WBS line': lambda user: frame.with_user(user).write({'wbs_id': self.prelims_a.id}),
            'removed': lambda user: frame.line_ids.with_user(user).unlink(),
            'deleted': lambda user: frame.with_user(user).unlink(),
        }
        for label, attempt in attempts.items():
            for user in (self.engineer, self.buyer, self.director):
                with self.subTest(attempt=label, user=user.login), self.assertRaises(UserError), self.cr.savepoint():
                    attempt(user)
        # Submitted unpriced, a requisition would be routed at zero: procurement prices it first (critique 13).
        with self.assertRaisesRegex(UserError, ('تسعّر كل بنوده' if self.env.lang == 'ar_001' else 'prices every line')), self.cr.savepoint():
            frame.with_user(self.engineer).action_submit()
        self.price(frame, 60000)
        lighting = requisitions.filtered(lambda row: row.supplier_id == self.lighting)
        self.price(lighting, 900)
        for requisition, rule in ((frame, ('طلبات الشراء فوق 50,000' if self.env.lang == 'ar_001' else 'Requisitions over 50,000')), (lighting, (
            'طلبات الشراء حتى 50,000'
            if self.env.lang == 'ar_001' else
            'Requisitions up to 50,000'))):
            with self.subTest(requisition=requisition.name):
                route = self.route(requisition)
                # Its value chose the rule; the project manager approved the need on the request and Finance approves the
                # price (critique 12).
                self.assertEqual((requisition.state, route.rule_id.name, route.submitted_by_id), ('submitted', rule, self.buyer))
                self.assertEqual(route.step_id.name, ('الاعتماد المالي' if self.env.lang == 'ar_001' else 'Finance approval'))
                self.assertTrue(route.decision_ids.filtered(lambda row: row.decision == 'skipped' and ('مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager') in row.step_name))
                self.assertNotIn(self.pm_a, route._current_approvers())
        frame.with_user(self.finance).action_approve()
        self.assertEqual(frame.state, 'approved')
        # Cancelling a requisition opens its request lines again, to fulfil again or cancel.
        self.assertEqual(request.state, 'done')
        lighting.with_user(self.finance).action_cancel()
        self.assertEqual((request.state, tower.line_state), ('approved', 'sourced'))
        self.assertFalse(self.Entry.search([('source_model', '=', 'jakh.purchase.request'), ('source_id', '=', lighting.id)]),
                         'A requisition that was never approved releases no commitment')
        with self.assertRaises(AccessError), self.cr.savepoint():
            tower.with_user(self.plant).action_jakh_cancel()  # the requester, the project's manager or a Director cancels
        tower.with_user(self.engineer).action_jakh_cancel()
        self.assertEqual((request.state, tower.line_state), ('done', 'cancelled'))

    def test_a_capital_purchase_leaves_no_project_commitment(self):
        self.load_rules()
        self.company.jakh_require_wbs_on_purchases = True
        # A plant yard inside the warehouse's stock, where the receipt type does not deliver by itself.
        yard = self.env['stock.location'].create({'name': 'QA plant yard', 'usage': 'internal', 'location_id': self.warehouse.lot_stock_id.id})
        self.company.jakh_plant_yard_location_id = yard
        request = self.request([{'equipment_category_id': self.cranes.id}])
        line = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm_a).action_approve()
        self.source(line, self.plant, source='purchase', supplier_id=self.dealer.id, purchase_product_id=self.new_crane.id,
                    rejected_internal_reason='The company needs its own 50 t crane for the next three projects.')
        request.with_user(self.plant).action_approve()
        # Without a capital threshold, every plant purchase goes to the Construction Director (decision 1).
        route = self.route(request)
        self.assertEqual((request.state, route.step_id.name), ('submitted', (
            'مدير الإنشاءات: شراء أو إيجار'
            if self.env.lang == 'ar_001' else
            'Construction Director: purchase or lease')))
        request.with_user(self.director).action_approve()
        self.assertEqual(request.state, 'approved')
        before = self.Entry.search_count([('project_id', '=', self.site_a.id)])
        request.with_user(self.plant).action_fulfil()
        order = request.sudo().purchase_order_ids
        self.assertEqual((order.jakh_company_purchase, order.partner_id, order.created_from_request_by), (True, self.dealer, self.plant))
        self.assertFalse(order.order_line.jakh_wbs_id)
        self.assertEqual(order.picking_type_id, self.warehouse.in_type_id)
        with self.assertRaises(UserError), self.cr.savepoint():
            order.order_line.with_user(self.director).jakh_wbs_id = self.frame_a
        # It buys what the request approved: no other product, quantity or line (critique 21).
        cement = {'order_id': order.id, 'product_id': self.discs.id, 'product_qty': 200, 'uom_id': self.discs.uom_id.id}
        for label, attempt in {'more cranes': lambda: order.order_line.with_user(self.buyer).write({'product_qty': 3}),
                               'another product': lambda: order.order_line.with_user(self.buyer).write({'product_id': self.discs.id}),
                               'another line': lambda: self.env['purchase.order.line'].with_user(self.buyer).create(cement),
                               'a line removed': lambda: order.order_line.with_user(self.buyer).unlink()}.items():
            with self.subTest(attempt=label), self.assertRaises(UserError), self.cr.savepoint():
                attempt()
        # The Director approved a purchase with no price: procurement cannot confirm it at any price; a Director does.
        with self.assertRaisesRegex(UserError, (
            'يؤكد مدير الإنشاءات'
            if self.env.lang == 'ar_001' else
            'Construction Director confirms')), self.cr.savepoint():
            order.with_user(self.buyer).button_confirm()
        order.with_user(self.director).button_confirm()
        self.assertEqual(order.state, 'purchase')
        self.assertEqual(self.Entry.search_count([('project_id', '=', self.site_a.id)]), before, 'No project commitment (critique 21)')
        self.assertFalse(self.Entry.search([('source_model', '=', 'purchase.order.line'), ('source_id', 'in', order.order_line.ids)]))
        # Received into the plant yard itself, whatever the receipt type's own destination.
        self.assertEqual(order.picking_ids.move_ids.location_dest_id, yard)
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
        cheaper.with_user(self.plant).action_fulfil()
        cheap_order = cheaper.sudo().purchase_order_ids
        self.assertEqual(cheap_order.order_line.price_unit, 300000, 'The expected price approved on the request')
        # Priced above the threshold after approval, it waits for a Director: an estimate cannot route around one.
        cheap_order.order_line.with_user(self.buyer).price_unit = 600000
        with self.assertRaisesRegex(UserError, ('لم يعتمد أي مدير الطلب' if self.env.lang == 'ar_001' else 'no Director approved')), self.cr.savepoint():
            cheap_order.with_user(self.buyer).button_confirm()
        cheap_order.order_line.with_user(self.buyer).price_unit = 290000
        cheap_order.with_user(self.buyer).button_confirm()
        self.assertEqual(cheap_order.state, 'purchase')
        # The request's purchases count together: three cranes on three lines are one capital purchase (decision 1).
        split = self.request([{'equipment_category_id': self.cranes.id}] * 3)
        split.with_user(self.engineer).action_submit()
        split.with_user(self.pm_a).action_approve()
        for line in split.line_ids:
            self.source(line, self.plant, **values)
            line.with_user(self.pm_a).estimated_unit_price = 300000
        split.with_user(self.plant).action_approve()
        self.assertEqual((split.state, self.route(split).step_id.name), ('submitted', (
            'مدير الإنشاءات: شراء أو إيجار'
            if self.env.lang == 'ar_001' else
            'Construction Director: purchase or lease')))
        # Rules for requests take no amount band: their value is known only once they are sourced.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['jakh.approval.rule'].search([('company_id', '=', self.company.id), ('document_model', '=', 'jakh.equipment.request')]).with_user(self.director).amount_min = 1000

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
