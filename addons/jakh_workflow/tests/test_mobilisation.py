"""Mobilisation templates and plans (1 November 2026, plan M3; design 2.4 to 2.6; critique 53 and 55). Fresh synthetic
database only.

Two templates are seeded, their Dubai permit tasks marked "verify with the authority". A project manager prepares a
plan from one, the items charged to the preliminaries WBS line of their heading; the plan is approved through the
engine (the project manager's review is skipped for a plan they prepared, Finance reviews one above the band, a
Director approves); "Create requests" raises one equipment and tool request whose project manager review is skipped
by its condition, and draft requisitions for what is bought, never an equipment request for a service. Every item is
costed before submission, so a plan never skips Finance's review by leaving its costs out. A plan's request sent back
to draft loses its exemption, and what a plan raised is cancelled, never deleted. Tasks complete themselves from the
records that prove them (the site store, a guarantee, the team, from a direct or a tender set-up), the others are
marked with their evidence by the team they name (Quality / HSE included), and evidence is locked once marked. The
set-up checklist's "Mobilise" step follows contract activation, projects from before plans keep 100% set-up progress,
and only a Director's button marks a project as needing no plan. The clock is frozen on 2 November 2026."""
import importlib.util
from datetime import date

from freezegun import freeze_time
from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestMobilisation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.mob.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.director_two = user('director.two', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.planner = user('planner', 'jakh_core.group_planner')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.quality = user('quality', 'jakh_core.group_quality')
        cls.company.write({'tz': 'Asia/Dubai', 'jakh_capex_threshold': 0, 'jakh_equipment_fast_limit': 0})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA mobilisation villa', 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        cls.project.message_subscribe(partner_ids=cls.engineer.partner_id.ids)
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        cls.lines = {}
        for code, heading in (('QA-MOB-SE', 'site_establishment'), ('QA-MOB-TS', 'temporary_services'), ('QA-MOB-SC', 'security'),
                              ('QA-MOB-CL', 'cleaning')):
            cls.lines[heading] = Wbs.create({'name': 'QA ' + heading, 'code': code, 'project_id': cls.project.id, 'budget_amount': 500000,
                                             'jakh_is_prelims': True, 'prelims_heading': heading, 'prelims_charge_type': 'time_related'})
        cls.frame = Wbs.create({'name': 'QA mobilisation frame', 'code': 'QA-MOB-FR', 'project_id': cls.project.id, 'budget_amount': 500000})
        Wbs.browse([line.id for line in cls.lines.values()] + [cls.frame.id]).action_release()
        cls.villa = cls.env.ref('jakh_workflow.mobilisation_template_villa')
        cls.tower = cls.env.ref('jakh_workflow.mobilisation_template_multi_storey')
        consumables = cls.env['product.category'].create({'name': 'QA mobilisation consumables', 'jakh_tracking_class': 'consumable'})
        returnables = cls.env['product.category'].create({'name': 'QA mobilisation returnables', 'jakh_tracking_class': 'returnable'})
        cls.signboard = cls.env['product.product'].create({'name': 'QA project signboard', 'type': 'consu', 'categ_id': consumables.id,
                                                           'standard_price': 900})
        cls.fence = cls.env['product.product'].create({'name': 'QA fence panel', 'type': 'consu', 'is_storable': True,
                                                       'categ_id': returnables.id, 'standard_price': 40})
        cls.client = cls.env['res.partner'].create({'name': 'QA mobilisation client'})
        cls.bank = cls.env['res.partner'].create({'name': 'QA mobilisation bank'})
        cls.income = cls.env['account.account'].create({'name': 'QA mobilisation income', 'code': 'QAMOB901', 'account_type': 'income',
                                                        'company_ids': [Command.set(cls.company.ids)]})
        cls.sales = cls.env['account.journal'].create({'name': 'QA mobilisation sales', 'code': 'QMOB', 'type': 'sale',
                                                       'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.unit = cls.env.ref('uom.product_uom_unit')

    def plan(self, user=None, template=None, project=None, **values):
        plan = self.env['jakh.mobilisation.plan'].with_user(user or self.pm).create({
            'project_id': (project or self.project).id, 'template_id': (template or self.villa).id, 'mobilisation_date': date(2026, 11, 10),
            'duration_months': 12, **values})
        plan.action_load_template()
        signboard = plan.item_ids.filtered(lambda item: item.charge_type == 'fixed' and item.kind == 'purchase')
        signboard.write({'product_id': self.signboard.id})
        return plan

    def approve(self, plan):
        """Cost every item, charge the removal item, submit the plan as its preparer and approve it as a Director."""
        for item in plan.item_ids.filtered(lambda item: not item.unit_cost):
            item.unit_cost = 100
        plan.item_ids.filtered(lambda item: not item.wbs_id).wbs_id = self.lines['site_establishment']
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        return plan

    def evidence(self, task, user, name='QA evidence.pdf'):
        attachment = self.env['ir.attachment'].with_user(user).create({'name': name, 'raw': b'QA evidence',
                                                                 'res_model': task._name, 'res_id': task.id})
        self.assertEqual(bytes(attachment.raw), b'QA evidence')
        return attachment

    def route(self, record):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)],
                                                                order='id desc', limit=1)

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic mobilisation acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def visible(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {menu['xmlid'] for key, menu in menus.items() if isinstance(key, int)}

    def contract(self, project, wbs):
        return self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA mobilisation contract ' + project.name, 'project_id': project.id, 'partner_id': self.client.id,
            'journal_id': self.sales.id, 'income_account_id': self.income.id,
            'line_ids': [Command.create({'name': 'Concrete frame', 'code': 'QA-MOB-BOQ', 'wbs_id': wbs.id, 'uom_id': self.unit.id,
                                         'quantity': 10, 'unit_price': 600})]})

    def set_up(self, name):
        """A project through the first five set-up steps: created, BOQ, released budget, team, active contract."""
        setup = self.env['jakh.project.onboarding'].with_user(self.director).create({'path': 'direct', 'new_project_name': name,
                                                                                      'client_id': self.client.id})
        setup.action_step_project()
        project = setup.project_id
        wbs = self.env['jakh.wbs'].with_user(self.director).create({'name': 'Superstructure', 'code': 'QA-SET-' + name[-1],
                                                                    'project_id': project.id, 'budget_amount': 5000})
        contract = self.contract(project, wbs)
        wbs.action_release()
        setup.write({'team_line_ids': [Command.create({'role': 'project_manager', 'user_id': self.pm.id})]})
        setup.action_apply_team()
        contract.action_activate()
        setup.invalidate_recordset()
        return setup, project, wbs

    def test_templates_are_seeded_with_permits_to_verify(self):
        for template in (self.villa, self.tower):
            with self.subTest(template=template.name):
                codes = set(template.task_ids.mapped('check_code'))
                self.assertLessEqual({'site_store', 'performance_bond', 'advance_guarantee', 'advance_invoiced', 'team_applied',
                                      'insurance', 'site_permit', 'structure_permit', 'utilities', 'hse_plan'}, codes)
                dubai = template.task_ids.filtered(lambda task: 'دبي' in task.name or 'Dubai' in task.name or 'DEWA' in task.name)
                self.assertTrue(dubai)
                self.assertTrue(all(dubai.mapped('verify_with_authority')), 'Dubai permits come from secondary sources')
                self.assertEqual(set(template.task_ids.mapped('stage')), {'pre_mobilisation', 'establishment', 'readiness', 'demobilisation'})
                machines = template.item_ids.filtered(lambda item: item.kind == 'machine')
                self.assertIn(self.env.ref('jakh_resources.equipment_type_cabins'), machines.equipment_category_id)
                # Services are never machines or items lent: they are bought, or are tasks (critique 55).
                self.assertFalse(template.item_ids.filtered(lambda item: item.kind == 'machine' and item.product_id))
        self.assertIn(self.env.ref('jakh_resources.equipment_type_tower_cranes'), self.tower.item_ids.equipment_category_id)
        self.assertNotIn(self.env.ref('jakh_resources.equipment_type_tower_cranes'), self.villa.item_ids.equipment_category_id)
        # Directors keep templates; project managers read them.
        self.assertTrue(self.villa.with_user(self.pm).task_ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.villa.with_user(self.pm).write({'name': 'QA renamed'})
        self.villa.with_user(self.director).write({'note': 'QA villas and townhouses'})

    def test_plan_approval_then_its_request_skips_the_pm_step(self):
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.mobilisation.plan'].with_user(self.engineer).create({'project_id': self.project.id, 'mobilisation_date': date(2026, 11, 10)})
        plan = self.plan()
        self.assertEqual(plan.name[:4], 'MOB-')
        self.assertEqual(len(plan.task_ids), len(self.villa.task_ids))
        items = {item.name: item for item in plan.item_ids}
        # Each item is charged to the preliminaries line of its heading (design 2.6).
        self.assertEqual(items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')].wbs_id, self.lines['site_establishment'])
        self.assertEqual(items[('مولد كهربائي' if self.env.lang == 'ar_001' else 'Generator')].wbs_id, self.lines['temporary_services'])
        self.assertEqual(items[('كشك حراسة' if self.env.lang == 'ar_001' else 'Guard hut')].wbs_id, self.lines['security'])
        self.assertEqual(items[('حاوية مخلفات' if self.env.lang == 'ar_001' else 'Waste skip')].wbs_id, self.lines['cleaning'])
        self.assertEqual((items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')].date_from, items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')].date_to), (date(2026, 11, 10), date(2027, 11, 9)))
        self.assertEqual(items[('لوحة المشروع' if self.env.lang == 'ar_001' else 'Project signboard')].kind, 'purchase')
        transport = items[(
            'نقل منشآت الموقع إلى الساحة'
            if self.env.lang == 'ar_001' else
            'Transport of site facilities back to the yard')]
        self.assertEqual((transport.charge_type, transport.status), ('removal', 'later'))
        transport.wbs_id = self.lines['site_establishment']
        items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')].unit_cost = 1500
        self.assertEqual(plan.estimated_cost, 18000, '1 cabin x 1,500 a month x 12 months')
        # Every item is costed first: the estimated internal cost decides whether Finance reviews the plan.
        with self.assertRaisesRegex(UserError, (
            'التكلفة التقديرية للوحدة لـ وحدات الاستراحة ودورات المياه'
            if self.env.lang == 'ar_001' else
            'estimated unit cost of Welfare and toilet units')), self.cr.savepoint():
            plan.action_submit()
        (plan.item_ids - items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')]).write({'unit_cost': 100})
        plan.action_submit()
        self.assertEqual(plan.state, 'to_approve')
        rules = self.env['jakh.approval.rule'].search([('document_model', '=', plan._name), ('company_id', '=', self.company.id)])
        self.assertEqual(len(rules), 2, 'The recommended rules arrive with the first plan (critique 14)')
        route = self.route(plan)
        # The project manager prepared it, so their review is not needed; a Director approves.
        self.assertEqual(route.decision_ids.filtered(lambda decision: decision.decision == 'skipped').step_name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        self.assertEqual(route.step_id.name, (
            'اعتماد مدير الإنشاءات'
            if self.env.lang == 'ar_001' else
            'Construction Director approval'))
        with self.assertRaises(UserError), self.cr.savepoint():
            plan.write({'duration_months': 6})
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.pm).action_approve()
        plan.with_user(self.director).action_approve()
        self.assertEqual((plan.state, plan.approved_by), ('approved', self.director))
        # One open plan per project.
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'), self.cr.savepoint():
            self.env['jakh.mobilisation.plan'].with_user(self.pm).create({'project_id': self.project.id}).flush_recordset()
        # The project's manager or a Director raises the requests, not a planner.
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_create_requests()
        plan.action_create_requests()
        self.assertEqual(plan.state, 'mobilising')
        request = plan.sudo().equipment_request_ids
        self.assertEqual(len(request), 1)
        self.assertEqual((request.origin, request.state, request.requested_by, request.mobilisation_plan_id),
                         ('mobilisation', 'submitted', self.pm, plan))
        machines = plan.item_ids.filtered(lambda item: item.kind == 'machine')
        self.assertEqual(request.line_ids, machines.sudo().request_line_id)
        self.assertEqual(set(machines.mapped('status')), {'requested'})
        cabin = items[('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin')].sudo().request_line_id
        self.assertEqual((cabin.equipment_category_id, cabin.wbs_id, cabin.date_from, cabin.date_to),
                         (self.env.ref('jakh_resources.equipment_type_cabins'), self.lines['site_establishment'], date(2026, 11, 10),
                          date(2027, 11, 9)))
        # Its project manager review is skipped by its condition: the plan's approvers approved the need.
        request_route = self.route(request)
        skipped = request_route.decision_ids.filtered(lambda decision: decision.decision == 'skipped')
        self.assertEqual(skipped.step_name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        self.assertIn('خطة تعبئة وحشد' if self.env.lang == 'ar_001' else 'mobilisation plan', skipped.comment)
        self.assertEqual(request_route.step_id.name, ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing'))
        self.assertIn(self.plant, request_route._current_approvers())
        self.assertTrue(request._jakh_need_reviewed())
        # A request raised directly still goes to the project manager first.
        direct = self.env['jakh.equipment.request'].with_user(self.engineer).create({
            'project_id': self.project.id, 'required_date': date(2026, 11, 10), 'reason': 'QA direct cabin',
            'line_ids': [Command.create({'equipment_category_id': self.env.ref('jakh_resources.equipment_type_cabins').id,
                                         'wbs_id': self.frame.id, 'date_from': date(2026, 11, 10), 'date_to': date(2026, 12, 10)})]})
        direct.action_submit()
        self.assertEqual((direct.origin, self.route(direct).step_id.name), ('direct', ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review')))
        self.assertFalse(direct._jakh_need_reviewed())
        # Only the plan links a request to it: the link skips the review.
        for user in (self.engineer, self.pm):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                self.env['jakh.equipment.request'].with_user(user).create({
                    'project_id': self.project.id, 'reason': 'QA forged', 'mobilisation_plan_id': plan.id})
        draft = self.env['jakh.equipment.request'].with_user(self.engineer).create({'project_id': self.project.id, 'reason': 'QA forged'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            draft.write({'mobilisation_plan_id': plan.id})
        # What is bought for the site goes to a draft requisition, never through an equipment request (critique 55).
        signboard = items[('لوحة المشروع' if self.env.lang == 'ar_001' else 'Project signboard')]
        requisition = signboard.sudo().purchase_line_id.request_id
        self.assertEqual((requisition.state, requisition.wbs_id, requisition.material_plan_reference, requisition.jakh_need_approved),
                         ('draft', self.lines['site_establishment'], plan.name, False))
        self.assertEqual((signboard.sudo().purchase_line_id.product_id, signboard.sudo().purchase_line_id.quantity), (self.signboard, 1))
        self.assertEqual(plan.sudo().purchase_request_ids, requisition)
        self.assertNotIn(self.signboard, request.line_ids.product_id)
        self.assertEqual(transport.status, 'later', 'Removal items wait for demobilisation')
        # Sourced and fulfilled lines show on the plan; it is mobilised once its tasks and items are done.
        with self.assertRaisesRegex(UserError, ('مهام لم تُنجز بعد' if self.env.lang == 'ar_001' else 'Tasks still to do')), self.cr.savepoint():
            plan.action_mark_mobilised()

    def test_finance_reviews_a_plan_above_the_band(self):
        other = self.env['project.project'].with_user(self.director).create({
            'name': 'QA mobilisation tower', 'company_id': self.company.id, 'privacy_visibility': 'employees', 'user_id': self.pm.id})
        line = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA tower establishment', 'code': 'QA-MOB-T1',
                                                                    'project_id': other.id, 'budget_amount': 900000})
        line.action_release()
        plan = self.plan(user=self.planner, template=self.tower, project=other, wbs_id=line.id)
        self.assertEqual(set(plan.item_ids.mapped('wbs_id')), {line}, 'Without a preliminaries section, items take the plan\'s WBS line')
        crane = plan.item_ids.filtered(lambda item: item.equipment_category_id == self.env.ref('jakh_resources.equipment_type_tower_cranes'))
        # Without its costs the plan would route below the band and skip Finance: it is not submitted.
        with self.assertRaisesRegex(UserError, ('التكلفة التقديرية للوحدة' if self.env.lang == 'ar_001' else 'estimated unit cost')), self.cr.savepoint():
            plan.with_user(self.planner).action_submit()
        # The crane is hired wet. Its 18 months stop at the plan's 12, in its dates and its cost alike.
        crane.with_user(self.planner).write({'unit_cost': 30000, 'months': 18, 'operator_mode': 'supplier', 'fuel_by': 'supplier'})
        self.assertEqual(crane.date_to, plan.demobilisation_date)
        self.assertEqual(crane.estimated_cost, 360000, '30,000 a month for the plan\'s 12 months')
        others = plan.item_ids - crane
        others.with_user(self.planner).write({'unit_cost': 10})
        self.assertEqual(plan.estimated_cost, 360000 + sum(others.mapped('estimated_cost')))
        plan.with_user(self.planner).action_submit()
        route = self.route(plan)
        self.assertEqual(route.rule_id.name, (
            'خطط التعبئة والحشد مع مراجعة المالية'
            if self.env.lang == 'ar_001' else
            'Mobilisation plans with Finance review'))
        # The rule's name is posted in the plan's history, which the plant team reads: it names no amount (decision 2).
        bodies = ' '.join(str(message.body) for message in plan.sudo().message_ids)
        self.assertIn((
            'خطط التعبئة والحشد مع مراجعة المالية'
            if self.env.lang == 'ar_001' else
            'Mobilisation plans with Finance review'), bodies)
        self.assertNotIn('250,000', bodies)
        # A planner prepared it, so the project manager reviews it, then Finance, then a Director.
        self.assertEqual(route.step_id.name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.finance).action_approve()
        plan.with_user(self.pm).action_approve()
        self.assertEqual(self.route(plan).step_id.name, ('مراجعة المالية' if self.env.lang == 'ar_001' else 'Finance review'))
        plan.with_user(self.finance).action_approve()
        self.assertEqual(plan.state, 'to_approve')
        plan.with_user(self.director).action_approve()
        self.assertEqual(plan.state, 'approved')
        # The plant team reads what sites will need, never the amounts (decision 2).
        self.assertNotIn('estimated_cost', plan.with_user(self.plant).fields_get())
        self.assertNotIn('unit_cost', self.env['jakh.mobilisation.item'].with_user(self.plant).fields_get())
        self.assertTrue(plan.with_user(self.plant).item_ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.plant).action_cancel()
        # The machine's operator and fuel reach its request line, so the hire is not priced dry.
        plan.with_user(self.pm).action_create_requests()
        line = crane.sudo().request_line_id
        self.assertEqual((line.operator_mode, line.fuel_by), ('supplier', 'supplier'))

    def test_a_plan_request_sent_back_is_reviewed_again(self):
        plan = self.approve(self.plan())
        plan.action_create_requests()
        request = plan.sudo().equipment_request_ids
        self.assertTrue(request._jakh_from_approved_plan())
        self.assertEqual(self.route(request).step_id.name, ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing'))
        # The plant team sends it back for changes: in draft its lines may change, so the plan's exemption goes.
        request.with_user(self.plant).action_jakh_return()
        self.assertEqual((request.state, request.plan_need_approved, request.origin), ('draft', False, 'mobilisation'))
        self.assertFalse(request._jakh_from_approved_plan())
        self.assertTrue(request.message_ids.filtered(lambda message: (
            'يراجعه مدير المشروع عند تقديمه مرة أخرى'
            if self.env.lang == 'ar_001' else
            'reviews it when it is submitted again') in str(message.body)))
        # What the plan raised is cancelled, never deleted, so the plan shows what became of each item.
        cabin = plan.item_ids.filtered(lambda item: item.name == ('كبينة مكتب الموقع' if self.env.lang == 'ar_001' else 'Site office cabin'))
        with self.assertRaisesRegex(UserError, (
            'ألغِه بدلًا من حذفه'
            if self.env.lang == 'ar_001' else
            'cancel it rather than delete it')), self.cr.savepoint():
            cabin.sudo().request_line_id.with_user(self.pm).unlink()
        with self.assertRaisesRegex(UserError, (
            'ألغِه بدلًا من حذفه'
            if self.env.lang == 'ar_001' else
            'cancel it rather than delete it')), self.cr.savepoint():
            request.with_user(self.pm).unlink()
        # An engineer on the project asks for more and submits it again: its need is reviewed this time, and Fulfil
        # does not treat it as approved by the plan.
        request.with_user(self.engineer).write({'line_ids': [Command.create({
            'equipment_category_id': self.env.ref('jakh_resources.equipment_type_generators').id, 'quantity': 2, 'wbs_id': self.frame.id,
            'date_from': date(2026, 11, 10), 'date_to': date(2027, 5, 9)})]})
        request.with_user(self.engineer).action_submit()
        route = self.route(request)
        self.assertEqual(route.step_id.name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        self.assertFalse(route.decision_ids.filtered(lambda decision: decision.decision == 'skipped' and decision.step_name == ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review')))
        self.assertFalse(request._jakh_need_reviewed())
        # The draft requisition the plan raised is cancelled too, not deleted: its item shows it.
        signboard = plan.item_ids.filtered(lambda item: item.kind == 'purchase' and item.charge_type == 'fixed')
        requisition = signboard.sudo().purchase_line_id.request_id
        for record in (requisition, signboard.sudo().purchase_line_id):
            with self.subTest(model=record._name), self.assertRaisesRegex(UserError, (
            'ألغِه بدلًا من حذفه'
            if self.env.lang == 'ar_001' else
            'cancel it rather than delete it')), self.cr.savepoint():
                record.with_user(self.director).unlink()
        requisition.with_user(self.director).action_cancel()
        signboard.invalidate_recordset(['status'])
        self.assertEqual(signboard.status, 'cancelled')
        self.assertEqual(set(plan.item_ids.filtered(lambda item: item.kind == 'machine').mapped('status')), {'requested'})

    def test_open_tasks_are_removed_with_their_evidence(self):
        plan = self.plan()
        hoarding = plan.task_ids.filtered(lambda task: task.check_code == 'none' and task.evidence_required)[:1]
        scan = self.evidence(hoarding, self.pm)
        hoarding.write({'attachment_ids': [Command.link(scan.id)]})
        plan.write({'task_ids': [Command.delete(hoarding.id)]})
        self.assertFalse(hoarding.exists())
        self.assertFalse(scan.exists())
        # Loading the template again replaces open tasks, their evidence with them.
        permit = plan.task_ids.filtered(lambda task: task.check_code == 'site_permit')
        self.evidence(permit, self.pm)
        plan.action_load_template()
        self.assertEqual(len(plan.task_ids), len(self.villa.task_ids))
        self.assertFalse(self.env['ir.attachment'].sudo().search_count([('res_model', '=', permit._name), ('res_id', '=', permit.id)]))

    def test_tasks_complete_themselves_from_real_records(self):
        plan = self.plan()
        tasks = {task.check_code: task for task in plan.task_ids}
        store = tasks['site_store']
        self.assertEqual(store.effective_state, 'todo')
        with self.assertRaisesRegex(UserError, ('تلقائيًا' if self.env.lang == 'ar_001' else 'completes itself')), self.cr.savepoint():
            store.action_mark_done()
        self.project.with_user(self.pm).action_jakh_create_store()
        store.invalidate_recordset()
        self.assertEqual(store.effective_state, 'done', 'The site store created completes the task')
        self.assertIn(self.project.jakh_warehouse_id.name, store.check_detail)
        # A performance bond recorded and activated by Finance completes its task.
        contract = self.contract(self.project, self.frame)
        bond = self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': 'QA-PB-1', 'kind': 'performance', 'direction': 'issued', 'partner_id': self.client.id, 'bank_id': self.bank.id,
            'contract_id': contract.id, 'amount': 5000, 'issue_date': date(2026, 11, 1), 'expiry_date': date(2027, 12, 31)})
        tasks['performance_bond'].invalidate_recordset()
        self.assertEqual(tasks['performance_bond'].effective_state, 'todo', 'A draft guarantee is not recorded yet')
        bond.action_activate()
        tasks['performance_bond'].invalidate_recordset()
        self.assertEqual(tasks['performance_bond'].effective_state, 'done')
        # The team applied on the set-up checklist completes its task.
        setup = self.env['jakh.project.onboarding'].with_user(self.director).create({'path': 'direct', 'project_id': self.project.id,
            'team_line_ids': [Command.create({'role': 'project_manager', 'user_id': self.pm.id})]})
        setup.action_apply_team()
        tasks['team_applied'].invalidate_recordset()
        self.assertEqual(tasks['team_applied'].effective_state, 'done')
        # A set-up started from a won tender reaches its project through the estimate handed over, not its own field.
        tender = self.env['project.project'].with_user(self.director).create({
            'name': 'QA mobilisation tender', 'company_id': self.company.id, 'privacy_visibility': 'employees', 'user_id': self.pm.id})
        estimate = self.env['jakh.estimate'].with_user(self.director).create({'title': 'QA mobilisation tender study',
                                                                               'partner_id': self.client.id, 'company_id': self.company.id})
        estimate.flush_recordset()
        self.env.cr.execute('UPDATE jakh_estimate SET project_id = %s WHERE id = %s', [tender.id, estimate.id])
        estimate.invalidate_recordset(['project_id'])
        team = self.plan(project=tender).task_ids.filtered(lambda task: task.check_code == 'team_applied')
        tender_setup = self.env['jakh.project.onboarding'].with_user(self.director).create({
            'path': 'tender', 'estimate_id': estimate.id, 'team_line_ids': [Command.create({'role': 'project_manager', 'user_id': self.pm.id})]})
        self.assertFalse(tender_setup.project_id)
        self.assertEqual(team.effective_state, 'todo')
        tender_setup.action_apply_team()
        team.invalidate_recordset()
        self.assertEqual(team.effective_state, 'done')
        # Insurance is marked by Finance, whose job it is, with its evidence; an engineer cannot.
        insurance = tasks['insurance']
        self.assertEqual(insurance.responsible_group_id, self.env.ref('jakh_core.group_finance'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            insurance.with_user(self.engineer).action_mark_done()
        with self.assertRaisesRegex(UserError, ('أرفق دليل' if self.env.lang == 'ar_001' else 'Attach the evidence')), self.cr.savepoint():
            insurance.with_user(self.finance).action_mark_done()
        policy = self.env['ir.attachment'].with_user(self.finance).create({
            'name': 'QA policy.pdf', 'raw': b'QA policy schedule', 'res_model': insurance._name, 'res_id': insurance.id})
        insurance.with_user(self.finance).write({'attachment_ids': [Command.link(policy.id)], 'note': 'QA all-risks policy'})
        insurance.with_user(self.finance).action_mark_done()
        self.assertEqual((insurance.state, insurance.effective_state, insurance.done_by), ('done', 'done', self.finance))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([('resource_model', '=', insurance._name),
                                                                          ('resource_id', '=', insurance.id), ('operation', '=', 'mobilisation_task.done')]))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            policy.with_user(self.finance).unlink()
        with self.assertRaises(UserError), self.cr.savepoint():
            insurance.with_user(self.finance).write({'note': 'QA changed'})
        # A permit keeps its reference until the permit register exists.
        permit = tasks['site_permit']
        self.assertTrue(permit.verify_with_authority)
        scan = self.env['ir.attachment'].with_user(self.pm).create({
            'name': 'QA permit.pdf', 'raw': b'QA permit', 'res_model': permit._name, 'res_id': permit.id})
        permit.with_user(self.pm).write({'attachment_ids': [Command.link(scan.id)]})
        with self.assertRaisesRegex(UserError, ('رقم التصريح' if self.env.lang == 'ar_001' else 'reference')), self.cr.savepoint():
            permit.with_user(self.pm).action_mark_done()
        permit.with_user(self.pm).write({'permit_reference': 'QA-DM-2026-001'})
        permit.with_user(self.pm).action_mark_done()
        # The project manager marks a task not applicable, with the reason, and can reopen it; Finance cannot.
        hse = tasks['hse_plan']
        with self.assertRaises(AccessError), self.cr.savepoint():
            hse.with_user(self.finance).action_mark_na()
        with self.assertRaisesRegex(UserError, 'سبب عدم انطباق' if self.env.lang == 'ar_001' else 'why'), self.cr.savepoint():
            hse.with_user(self.pm).action_mark_na()
        hse.with_user(self.pm).write({'note': 'QA the client waived it for a single villa'})
        hse.with_user(self.pm).action_mark_na()
        self.assertEqual(hse.effective_state, 'na')
        hse.with_user(self.pm).action_reopen()
        self.assertEqual(hse.state, 'todo')
        hse.with_user(self.pm).action_mark_na()
        # Quality / HSE gives the evidence of the site induction it is named for, from the task's own form.
        induction = plan.task_ids.filtered(lambda task: task.responsible_group_id == self.env.ref('jakh_core.group_quality')
                                           and task.check_code == 'none')[:1]
        self.assertEqual(induction.with_user(self.quality).action_open()['res_id'], induction.id)
        talk = self.evidence(induction, self.quality, 'QA toolbox talk.pdf')
        induction.with_user(self.quality).write({'attachment_ids': [Command.link(talk.id)], 'note': 'QA induction held'})
        induction.with_user(self.quality).action_mark_done()
        self.assertEqual((induction.state, induction.done_by), ('done', self.quality))
        self.assertTrue(plan.with_user(self.quality).item_ids)
        self.assertNotIn('unit_cost', self.env['jakh.mobilisation.item'].with_user(self.quality).fields_get())
        with self.assertRaises(AccessError), self.cr.savepoint():
            insurance.with_user(self.quality).write({'note': 'QA not mine'})
        # Marked tasks keep their evidence: the template is loaded again only once they are reopened.
        with self.assertRaisesRegex(UserError, ('أعد فتحها' if self.env.lang == 'ar_001' else 'reopen it')), self.cr.savepoint():
            plan.action_load_template()
        plan.invalidate_recordset()
        open_tasks = plan.task_ids.filtered(lambda task: task.stage != 'demobilisation' and task.effective_state != 'na')
        done = open_tasks.filtered(lambda task: task.effective_state == 'done')
        self.assertEqual(plan.progress, round(100 * len(done) / len(open_tasks)))
        self.assertFalse(plan.pre_mobilisation_done, 'Bond, store and team done; the advance and its guarantee are not')

    def test_mobilise_follows_contract_activation(self):
        setup, project, wbs = self.set_up('QA set-up tower B')
        self.assertEqual((setup.step_activate, setup.step_mobilise, setup.progress), ('done', 'todo', 83))
        steps = [step['key'] for step in project.jakh_journey]
        self.assertEqual(steps[steps.index('contract') + 1], 'mobilisation', 'Mobilisation follows the contract (critique 53)')
        self.assertEqual({step['key']: step for step in project.jakh_journey}['mobilisation']['state'], 'todo')
        self.assertEqual(setup.action_step_mobilise()['context'], {'default_project_id': project.id})
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({
            'project_id': project.id, 'mobilisation_date': date(2026, 11, 15), 'duration_months': 6,
            'task_ids': [Command.create({'name': 'QA hoarding permit', 'stage': 'pre_mobilisation'}),
                         Command.create({'name': 'QA site cleared', 'stage': 'demobilisation'})]})
        self.assertEqual(setup.action_step_mobilise()['res_id'], plan.id)
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        setup.invalidate_recordset()
        self.assertEqual(setup.step_mobilise, 'todo', 'Approved, its pre-mobilisation tasks still to do')
        plan.task_ids.filtered(lambda task: task.stage == 'pre_mobilisation').with_user(self.pm).action_mark_done()
        setup.invalidate_recordset()
        self.assertEqual((setup.step_mobilise, setup.progress), ('done', 100))
        project.invalidate_recordset(['jakh_journey'])
        self.assertEqual({step['key']: step for step in project.jakh_journey}['mobilisation']['state'], 'done')
        self.assertEqual(project.with_user(self.pm).action_jakh_journey('mobilisation')['res_id'], plan.id)

    def test_old_projects_keep_full_setup_progress(self):
        setup, project, wbs = self.set_up('QA set-up villa C')
        self.assertEqual(setup.progress, 83)
        # The upgrade marks projects from before mobilisation plans as needing none.
        path = get_module_path('jakh_workflow') + '/migrations/20.0.2.6.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_workflow_mobilisation_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        migration.migrate(self.env.cr, '20.0.2.5.0')
        self.env.invalidate_all()
        self.assertTrue(project.jakh_mobilisation_na)
        self.assertEqual((setup.step_mobilise, setup.progress), ('na', 100), 'Old projects keep 100% set-up progress')
        journey = {step['key']: step for step in project.jakh_journey}
        self.assertEqual((journey['mobilisation']['state'], journey['mobilisation']['detail']), ('done', ('لا ينطبق' if self.env.lang == 'ar_001' else 'Not applicable')))
        # A plan raised for an old project counts again.
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({'project_id': project.id, 'mobilisation_date': date(2026, 11, 15)})
        setup.invalidate_recordset()
        self.assertEqual((setup.step_mobilise, setup.progress), ('todo', 83))
        plan.action_cancel()
        setup.invalidate_recordset()
        self.assertEqual(setup.step_mobilise, 'na')
        # A Director, not the project manager, records that a new project needs no plan.
        new_setup, new_project, _wbs = self.set_up('QA set-up shop D')
        self.assertEqual(new_setup.step_mobilise, 'todo')
        with self.assertRaises(AccessError), self.cr.savepoint():
            new_project.with_user(self.pm).action_jakh_mobilisation_not_needed()
        # Only that button sets the flag, as a Director's audited decision: nobody writes it directly.
        for user in (self.pm, self.director):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                new_project.with_user(user).write({'jakh_mobilisation_na': True})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['project.project'].with_user(self.director).create({'name': 'QA flagged project', 'jakh_mobilisation_na': True})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['project.project'].with_user(self.director).with_context(default_jakh_mobilisation_na=False).create({'name': 'QA flagged'})
        self.assertEqual(new_setup.step_mobilise, 'todo')
        new_setup.action_mobilisation_not_needed()
        new_setup.invalidate_recordset()
        self.assertEqual((new_setup.step_mobilise, new_setup.progress), ('na', 100))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('resource_model', '=', new_project._name), ('resource_id', '=', new_project.id), ('operation', '=', 'mobilisation.not_needed')]))

    def test_menus_reach_their_designations(self):
        menu = self.env.ref('jakh_workflow.menu_mobilisation')
        self.assertEqual(menu.parent_id, self.env.ref('jakh_core.menu_area_projects'))
        for code in ('project_manager', 'planner', 'plant_manager', 'project_accountant', 'commercial_manager', 'quality_hse', 'director'):
            with self.subTest(designation=code):
                visible = self.visible(self.person(code, 'qa.mob.menu.' + code))
                self.assertIn('jakh_workflow.menu_mobilisation_plans', visible)
        for code in ('storekeeper', 'site_engineer'):
            with self.subTest(designation=code):
                self.assertNotIn('jakh_workflow.menu_mobilisation_plans', self.visible(self.person(code, 'qa.mob.menu.' + code)))
        self.assertIn('jakh_workflow.menu_mobilisation_templates', self.visible(self.person('director', 'qa.mob.menu.director.two')))
        self.assertEqual(self.project.with_user(self.pm).action_jakh_mobilisation()['res_model'], 'jakh.mobilisation.plan')

    def test_induction_records_connect_reviewed_training_to_the_mobilisation_task(self):
        trainer = new_test_user(self.env, login='qa.mob.training.reviewer', groups='jakh_core.group_quality,jakh_resources.group_training_manager')
        employee = self.env['hr.employee'].create({'name': 'QA mobilisation learner', 'user_id': self.pm.id, 'company_id': self.company.id})
        course = self.env['jakh.training.course'].with_user(trainer).create({'name': 'QA mobilisation induction', 'content': '<p>QA approved site material</p>', 'published': True})
        assignment = self.env['jakh.training.assignment'].with_user(trainer).create({'course_id': course.id, 'employee_id': employee.id, 'project_id': self.project.id})
        plan = self.plan(); self.approve(plan)
        task = plan.task_ids.filtered(lambda row: row.responsible_group_id == self.env.ref('jakh_core.group_quality') and row.check_code == 'none')[:1]
        self.assertTrue(task)
        task.with_user(trainer).write({'training_assignment_ids': [Command.link(assignment.id)]})
        with self.assertRaisesRegex(UserError, (
            'راجع الدورات التعريفية المرتبطة'
            if self.env.lang == 'ar_001' else
            'Review the linked inductions')):
            task.with_user(trainer).action_mark_done()
        attendance = self.env['ir.attachment'].with_user(trainer).create({'name': 'QA training attendance.txt', 'raw': b'Fictional attendance evidence', 'res_model': assignment._name, 'res_id': assignment.id})
        assignment.write({'note': 'QA attendance reviewed', 'attachment_ids': [Command.link(attendance.id)]})
        assignment.action_complete()
        proof = self.evidence(task, trainer)
        task.with_user(trainer).write({'note': 'QA induction evidence reviewed', 'attachment_ids': [Command.link(proof.id)]})
        task.with_user(trainer).action_mark_done()
        self.assertEqual(task.state, 'done')
        self.assertEqual(task.training_assignment_ids, assignment)
