"""The ERP's own designations, applied through Manage Employee Access, must fit the workflow."""
from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user
from .common import BatchCase


class DesignationCase(BatchCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.administrator = new_test_user(cls.env, login='fab.admin', groups='base.group_system')

    def staff(self, code, login=None, **values):
        """A new employee with exactly what the designation grants today."""
        login = 'fab.%s' % (login or code)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create(dict(dict(
            preset_id=self.env['jakh.access.preset'].search([('code', '=', code)]).id, name=login, login=login,
            email=False, designation=code, lang=self.language, company_ids=[Command.set(self.env.company.ids)],
            company_id=self.env.company.id, project_scope='company', reason='Synthetic designation check'), **values))
        wizard.action_preview()
        wizard.action_apply()
        user = self.env['res.users'].search([('login', '=', login)])
        self.assertTrue(user.jakh_access_managed)
        return user


@tagged('post_install', '-at_install', 'jakh')
class TestDesignations(DesignationCase):

    def test_named_roles_can_do_their_step(self):
        """Quality inspects and releases. Finance reads cost. Nobody needs a second, hand-picked role."""
        self.supply(20, 10)
        quality, finance = self.staff('quality_hse'), self.staff('accountant')
        batch = self.release.with_user(quality)
        steps = []

        def step(name, action):
            with self.subTest(step=name):
                steps.append(name)
                action()
        step('quality opens the batch', lambda: Form(batch))
        self.order.action_assign()
        step('quality records the component check', lambda: batch.write(dict(check_reference='IN-01')))
        step('quality confirms components', batch.action_check)
        self.assertEqual(self.release.checked_by, quality)
        self.produce(self.order, self.new_lot('PC-LOT-1'), 10)
        lot = self.release.output_lots
        step('quality records workshop evidence', lambda: self.evidence(batch))
        step('quality opens a lot decision', batch.action_inspect)
        step('quality decides the lot', lambda: self.env['jakh.fabrication.inspection'].with_user(quality).create(dict(
            release_id=batch.id, lot_id=lot.id, reference='QC-1', result='pass')))
        step('quality records the summary', lambda: batch.write(dict(evidence='Batch summary')))
        step('quality releases the batch', batch.action_release)
        self.assertEqual(self.release.state, 'released')
        step('quality raises a recall', batch.action_recall)
        money = self.release.with_user(finance)
        step('finance opens the batch', lambda: Form(money))
        step('finance reads stock value', lambda: self.assertEqual(money.finished_value, 1000))
        step('finance opens purchases', money.action_purchase_facts)
        step('finance opens journals', money.action_journal)
        self.assertEqual(len(steps), 13)

    def test_every_designation_sees_what_its_role_allows(self):
        """Status for the people who plan, buy, store, build and audit. Costs only with a finance role."""
        self.supply(20, 10)
        _good, bad = self.run_batch(8, 2)
        self.decide(bad, 'reject', 'QC-2')
        readers = ('director', 'project_manager', 'quality_hse', 'accountant', 'cfo', 'project_accountant', 'auditor',
                   'storekeeper', 'inventory_manager', 'procurement', 'purchase_manager', 'planner',
                   'technical_engineer', 'site_engineer')
        money = {'director', 'accountant', 'cfo', 'project_accountant', 'auditor'}
        for code in readers:
            with self.subTest(designation=code):
                user = self.staff(code)
                batch = self.release.with_user(user)
                self.assertIn(self.release.id, self.env['jakh.fabrication.release'].with_user(user).search([]).ids)
                form = Form(batch)
                self.assertEqual(form.mark, 'PC-10')
                self.assertEqual(batch.rejected, 2)
                if code in money:
                    self.assertEqual(batch.finished_value, 1000)
                else:
                    with self.assertRaises(AccessError):
                        batch.read(['finished_value'])
                if code != 'director':
                    for values in (dict(mark='X'), dict(state='released')):
                        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                            batch.write(values)
        for code in ('hr_manager', 'timekeeper', 'ap_clerk', 'ar_clerk', 'document_controller', 'fleet_coordinator'):
            with self.subTest(designation=code), self.assertRaises(AccessError):
                self.release.with_user(self.staff(code)).read(['mark'])

    def test_workshop_designations_are_complete_and_bounded(self):
        """Employee self-service like every other designation, and exactly three reviewed workshop rights."""
        presets = self.env['jakh.access.preset']
        self.assertEqual(presets._jakh_fabrication_groups(), self.env['res.groups'].union(self.env.ref(name) for name in (
            'jakh_manufacturing.group_production', 'mrp.group_mrp_user', 'mrp.group_mrp_manager')))
        self_service = presets._jakh_self_service_groups()
        for code in ('production_manager', 'production_operator'):
            preset = presets.search([('code', '=', code)])
            with self.subTest(code=code):
                self.assertTrue(self_service <= preset.group_ids)
                self.assertFalse(preset.group_ids - presets._jakh_fabrication_groups() - self_service)
                version = preset.version
                preset._fabrication_self_service()
                self.assertEqual(preset.version, version, 'A second run changes nothing')
                self.assertFalse(preset.group_ids.all_implied_ids & self.env['res.groups'].union(self.env.ref(name) for name in (
                    'stock.group_stock_manager', 'account.group_account_invoice', 'purchase.group_purchase_user',
                    'jakh_core.group_manager', 'jakh_core.group_quality', 'jakh_core.group_finance')))

    def test_removal_takes_back_workshop_rights(self):
        """Without the addon no designation explains native production rights, so nobody keeps them."""
        from odoo.addons.jakh_manufacturing.access import withdraw_access
        manager, operator, keeper = (self.staff(code) for code in ('production_manager', 'production_operator', 'storekeeper'))
        native = new_test_user(self.env, login='fab.native', groups='mrp.group_mrp_user')
        kept = keeper.group_ids
        events = self.env['jakh.audit.event'].search_count([('operation', '=', 'access.applied')])
        withdraw_access(self.env)
        for user in (manager, operator):
            with self.subTest(user=user.login):
                self.assertFalse(user.has_group('mrp.group_mrp_manager'))
                self.assertNotIn(self.env.ref('mrp.group_mrp_manager'), user.group_ids | user.jakh_preset_group_ids)
                self.assertNotIn(self.env.ref('mrp.group_mrp_user'), user.group_ids | user.jakh_preset_group_ids)
        self.assertFalse(operator.has_group('mrp.group_mrp_user'))
        self.assertTrue(operator.active and operator.has_group('base.group_user'))
        self.assertEqual(keeper.group_ids, kept)
        self.assertTrue(native.has_group('mrp.group_mrp_user'))
        self.assertEqual(self.env['jakh.audit.event'].search_count([('operation', '=', 'access.applied')]), events + 2)
        self.assertFalse(self.env['jakh.access.preset'].search([('group_ids', 'in', self.env.ref('mrp.group_mrp_manager').ids)]))

    def test_the_trace_prints_for_the_people_who_need_it(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.decide(lot, 'pass', 'QC-1')
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        report = 'jakh_manufacturing.print_batch'
        printer = self.env['ir.actions.report'].with_context(force_report_rendering=True)
        for code in ('project_manager', 'quality_hse', 'accountant', 'auditor', 'production_manager', 'director', 'storekeeper'):
            with self.subTest(designation=code):
                html, _kind = printer.with_user(self.staff(code))._render_qweb_html(report, self.release.ids)
                for token in (b'PC-LOT-1', b'HEAT-1', b'QC-1'):
                    self.assertIn(token, html)
        for code in ('production_operator', 'hr_manager'):
            with self.subTest(designation=code), self.assertRaises(AccessError), self.cr.savepoint():
                printer.with_user(self.staff(code))._render_qweb_html(report, self.release.ids)

    def test_the_whole_batch_from_its_screens(self):
        """Every save a person makes, with the exact values the browser sends for that person."""
        production, quality = self.staff('production_manager'), self.staff('quality_hse')
        director, site = self.staff('director'), self.staff('project_manager')

        def open_form(user, action):
            row = self.env[action['res_model']].with_user(user).with_context(**action.get('context', {}))
            return Form(row.browse(action['res_id']) if action.get('res_id') else row)
        plan = self.env_manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=self.extra_boq.id, reason='Second building',
            line_ids=[Command.create(dict(location_id=self.locations[0].id, quantity=4, budget_amount=0))]))
        plan.action_submit()
        plan.action_approve()
        demand = self.env['jakh.fabrication.demand'].browse(plan.with_user(director).action_fabrication_demand()['res_id'])
        form = open_form(production, demand.with_user(production).action_engineering())
        self.assertEqual(form.demand_id, demand)
        for name, value in dict(trade='precast', bom_id=self.bom.copy(dict(code='PC-R2')), consumption_id=self.site,
                                revision_id=self.release.revision_id, specification='C40', mark='PC-11', depth_mm=150,
                                width_mm=1000, height_mm=2000).items():
            form[name] = value
        batch = form.save()
        with Form(batch) as form:
            form.mark = 'PC-12'
        batch.action_submit()
        order = self.env['mrp.production'].browse(batch.with_user(director).action_approve()['res_id'])
        self.supply(8, 4)
        order.action_assign()
        checker = batch.with_user(quality)
        with Form(checker) as form:
            form.check_reference = 'IN-11'
        checker.action_check()
        lot = self.new_lot('PC-LOT-11')
        self.produce(order.with_user(self.approver), lot, 4)
        with Form(checker) as form:
            now = fields.Datetime.now()
            for name, value in dict(process_ref='QA-1', mix_batch='MX-1', mould='M-1', strength_ref='LAB-1', lift_ref='LFT-1',
                                    cast_at=fields.Datetime.subtract(now, days=5), cure_at=now).items():
                form[name] = value
        form = open_form(quality, checker.action_inspect())
        form.lot_id = lot
        form.reference = 'QC-11'
        form.result = 'pass'
        self.assertEqual(form.save().quantity, 4)
        with Form(checker) as form:
            form.evidence = 'Batch summary'
        checker.action_release()

        batch.with_user(director).action_site()
        self.stock.warehouse_id.int_type_id.active = True
        issue = batch.sudo().issues.with_user(self.manager)
        issue.action_submit()
        issue.action_approve()
        store = self.staff('storekeeper')
        picking = self.env['stock.picking'].with_user(store).browse(issue.with_user(store).action_prepare_issue()['res_id'])
        self.assertEqual(picking.move_ids.move_line_ids.lot_id, lot)
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, 'done')
        form = open_form(self.manager, batch.with_user(self.manager).action_installation())
        form.issue_id = issue
        form.reference = 'WIR-11'
        form.save()
        receiver = batch.with_user(site)
        with Form(receiver) as form:
            form.acceptance = 'SITE-11'
        receiver.action_accept()
        self.assertEqual(batch.accepted_by, site)
        hold = open_form(quality, checker.action_recall())
        hold.reference = 'RC-1'
        hold.save().action_apply()
        self.assertTrue(batch.recalled)

    def test_nobody_approves_what_they_submitted(self):
        """A manager who takes over a colleague's draft becomes its author, not its approver."""
        production, director = self.staff('production_manager'), self.staff('director')
        second = self.staff('director', login='director.2')
        plan = self.env_manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=self.extra_boq.id, reason='Second building',
            line_ids=[Command.create(dict(location_id=self.locations[0].id, quantity=4, budget_amount=0))]))
        plan.action_submit()
        plan.action_approve()
        demand = self.env['jakh.fabrication.demand'].browse(
            plan.with_user(director).action_fabrication_demand()['res_id'])
        batch = self.env['jakh.fabrication.release'].with_user(production).create(dict(
            demand_id=demand.id, consumption_id=self.site.id, bom_id=self.bom.copy(dict(code='PC-R2')).id,
            revision_id=self.release.revision_id.id, specification='C40', mark='PC-11', trade='precast',
            depth_mm=150, width_mm=1000, height_mm=2000))
        taken = batch.with_user(director)
        taken.write(dict(width_mm=1200))
        taken.action_submit()
        with self.assertRaises(AccessError), self.cr.savepoint():
            taken.action_approve()
        # Sent back and submitted by its first author, it has a different second person again.
        taken.action_revise()
        batch.action_submit()
        taken.action_revise()
        taken.action_submit()
        self.assertTrue(batch.with_user(second).action_approve())
        self.assertEqual((batch.submitted_by, batch.approved_by), (director, second))
        # The Director also holds the Quality role, but wrote this batch.
        for step in (lambda: taken.write(dict(check_reference='IN-11')), taken.action_check):
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                step()

    def test_a_batch_runs_on_designations_alone(self):
        """Production prepares and builds, the Director approves, Quality decides, the site accepts."""
        production, operator = self.staff('production_manager'), self.staff('production_operator')
        director, quality = self.staff('director'), self.staff('quality_hse')
        requested = self.env['jakh.fabrication.demand'].search([])
        self.assertTrue(requested)
        plan = self.env_manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=self.extra_boq.id, reason='Second building',
            line_ids=[Command.create(dict(location_id=self.locations[0].id, quantity=4, budget_amount=0))]))
        plan.action_submit()
        plan.action_approve()
        demand = self.env['jakh.fabrication.demand'].browse(
            plan.with_user(director).action_fabrication_demand()['res_id'])
        recipe = self.bom.copy(dict(code='PC-R2'))
        demand.with_user(production).action_engineering()
        batch = self.env['jakh.fabrication.release'].with_user(production).create(dict(
            demand_id=demand.id, consumption_id=self.site.id, bom_id=recipe.id, revision_id=self.release.revision_id.id,
            specification='C40', mark='PC-11', trade='precast', depth_mm=150, width_mm=1000, height_mm=2000))
        batch.action_submit()
        with self.assertRaises(AccessError):
            batch.action_approve()
        order = self.env['mrp.production'].browse(batch.with_user(director).action_approve()['res_id'])
        batch.action_schedule()
        self.supply(8, 4)
        order.action_assign()
        checker = batch.with_user(quality)
        checker.check_reference = 'IN-11'
        for person in (production, operator, director):
            # The Director holds the Quality role too, but approved this batch.
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                batch.with_user(person).action_check()
        checker.action_check()
        lot = self.env['stock.lot'].with_user(production).create(dict(name='PC-LOT-11', product_id=self.panel.id))
        order = order.with_user(production)
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=4))
        order._set_qty_producing()
        with freeze_time(fields.Datetime.now()):  # A second that passes between the two buttons is paid as well.
            for work in order.workorder_ids.with_user(operator):
                work.button_start()
                work.duration = 48
                work.button_finish()
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            order.with_user(operator).button_mark_done()
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        self.evidence(checker, 'MX-11')
        checker.evidence = 'Batch 11 summary'
        with self.assertRaises(AccessError), self.cr.savepoint():
            batch.action_release()
        checker.action_release()
        self.assertEqual(batch.state, 'released')
        self.assertEqual(batch.with_user(self.staff('accountant')).finished_value, 400)

    def test_assigned_staff_see_only_their_projects(self):
        self.supply(20, 10)
        other = self.env_manager['project.project'].create(dict(
            name='Other project', company_id=self.env.company.id, user_id=self.manager.id, privacy_visibility='employees'))
        for code in ('quality_hse', 'storekeeper', 'planner', 'project_manager'):
            with self.subTest(designation=code):
                inside = self.staff(code, code + '.in', project_scope='assigned', project_ids=[Command.set(self.project.ids)])
                outside = self.staff(code, code + '.out', project_scope='assigned', project_ids=[Command.set(other.ids)])
                releases = self.env['jakh.fabrication.release']
                self.assertEqual(releases.with_user(inside).search([]), self.release)
                self.assertFalse(releases.with_user(outside).search([]))
                with self.assertRaises(AccessError):
                    self.release.with_user(outside).read(['mark'])


@tagged('post_install', '-at_install', 'jakh')
class TestDesignationsArabic(TestDesignations):
    language = 'ar_001'
    allow_inherited_tests_method = True
