"""Who decides what (2 January 2027): each choice works when it is on, and changes nothing while it is off."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user

from . import test_stores


@tagged('post_install', '-at_install', 'jakh')
class TestDuties(test_stores.TestStores):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.administrator = new_test_user(cls.env, login='duties.administrator', groups='base.group_system')
        cls.project.with_user(cls.manager).action_jakh_create_store()

    def staff(self, code):
        login = 'duties.%s' % code
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': self.env['jakh.access.preset'].search([('code', '=', code)]).id, 'name': code, 'login': login, 'email': False,
            'designation': code, 'lang': 'en_US', 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'project_scope': 'assigned', 'project_ids': [Command.set(self.project.ids)], 'reason': 'Synthetic designation check'})
        wizard.action_preview()
        wizard.action_apply()
        return self.env['res.users'].search([('login', '=', login)])

    # 8. Site engineers and the store ask for material.

    def test_the_site_engineer_and_the_store_ask_for_material(self):
        for code in ('site_engineer', 'storekeeper'):
            user = self.staff(code)
            with Form(self.env['jakh.material.request.batch'].with_user(user)) as form:
                form.project_id = self.project
                form.wbs_id = self.wbs
                form.contract_line_id = self.contract.line_ids
                form.location_id = self.location
                form.consumption_location_id = self.consumption
                form.reason = 'Blockwork of the lobby'
                with form.line_ids.new() as line:
                    line.product_id = self.cement
                    line.quantity = 3
            batch = form.record
            batch.action_submit()
            request = batch.request_ids
            self.assertEqual((request.state, request.create_uid), ('submitted', user))
            request.read(['quantity', 'available_quantity', 'shortage_quantity'])
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                request.action_approve()
            request.with_user(self.manager).action_approve()

    def test_somebody_elses_request_stays_theirs(self):
        engineer = self.staff('site_engineer')
        request = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'Cement', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'contract_line_id': self.contract.line_ids.id,
            'location_id': self.location.id, 'product_id': self.cement.id, 'quantity': 1, 'reason': 'Raft',
            'source_location_id': self.project.jakh_warehouse_id.lot_stock_id.id, 'consumption_location_id': self.consumption.id})
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            request.with_user(engineer).write({'quantity': 100})
        self.assertFalse(self.env['jakh.material.request'].with_user(self.staff('quality_hse')).has_access('create'))

    # 10. The procurement officer corrects supplier pages.

    def test_the_procurement_officer_corrects_a_supplier_but_not_its_bank(self):
        officer = self.staff('procurement')
        supplier = self.env['res.partner'].create({'name': 'Gulf cement supplier', 'supplier_rank': 1, 'is_company': True})
        seller = self.env['res.partner'].create({'name': 'Seller', 'parent_id': supplier.id})
        client = self.env['res.partner'].create({'name': 'Client', 'customer_rank': 1})
        supplier.with_user(officer).write({'phone': '+971 4 000 0000'})
        seller.with_user(officer).write({'phone': '+971 50 000 0000'})
        # Nested bank lines are written with the rights of whoever signed in, which in a test is the superuser.
        self.addCleanup(setattr, self.env.transaction, 'default_env', self.env.transaction.default_env)
        self.env.transaction.default_env = self.env(user=officer.id, su=False)
        for refused in (
            lambda: supplier.with_user(officer).write({'bank_ids': [Command.create({'account_number': 'QA000111222333'})]}),
            lambda: self.env['res.partner.bank'].with_user(officer).create({'partner_id': supplier.id, 'account_number': 'QA000111222334'}),
            lambda: client.with_user(officer).write({'phone': '1'}),
            lambda: self.env.company.partner_id.with_user(officer).write({'phone': '1'}),
            lambda: supplier.with_user(officer).unlink(),
        ):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                refused()

    # 13. The site engineer books their own hours.

    def test_the_site_engineer_finds_their_timesheet(self):
        engineer = self.staff('site_engineer')
        self.assertTrue(engineer.has_group('hr_timesheet.group_hr_timesheet_user'))
        self.assertFalse(engineer.has_group('hr_timesheet.group_hr_timesheet_approver'))
        self.assertIn(self.env.ref('hr_timesheet.timesheet_menu_root').id, self.env['ir.ui.menu'].with_user(engineer)._visible_menu_ids())

    # 2. A second person for a large stock count.

    def test_a_large_count_needs_a_second_person(self):
        place = self.project.jakh_warehouse_id.lot_stock_id
        other = new_test_user(self.env, login='duties.keeper', groups='jakh_core.group_storekeeper')

        def count(quantity):
            Quant = self.env['stock.quant'].with_user(self.storekeeper).with_context(inventory_mode=True)
            quant = Quant.search([('product_id', '=', self.cement.id), ('location_id', '=', place.id)])
            if quant:
                quant.inventory_quantity = quantity
            else:
                quant = Quant.create({'product_id': self.cement.id, 'location_id': place.id, 'inventory_quantity': quantity})
            return quant

        count(10).action_apply_inventory()
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.cement, place), 10, 'no limit: as before')
        self.company.jakh_count_second_person_value = 100
        count(15).action_apply_inventory()
        quant = count(30)
        self.assertEqual(quant.jakh_counted_by_id, self.storekeeper)
        with self.assertRaisesRegex(UserError, 'Somebody else'), self.env.cr.savepoint():
            quant.action_apply_inventory()
        quant.with_user(other).with_context(inventory_mode=True).action_apply_inventory()
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.cement, place), 30)
        self.assertFalse(quant.jakh_counted_by_id)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.company.jakh_count_second_person_value = -1

    # 5. The platform owner approves only what names them.

    def test_the_platform_owner_is_no_extra_approver(self):
        owner = new_test_user(self.env, login='duties.owner', groups='jakh_core.group_platform_owner')
        director = new_test_user(self.env, login='duties.director', groups='jakh_core.group_manager')
        rule = self.env['jakh.approval.rule'].create({'name': 'Requisitions', 'document_model': 'jakh.purchase.request', 'step_ids': [
            Command.create({'name': 'Director', 'approver_kind': 'group', 'group_id': self.env.ref('jakh_core.group_manager').id})]})
        request = self.env['jakh.purchase.request'].with_user(self.manager).new({'project_id': self.project.id})
        step = rule.step_ids
        self.company.jakh_owner_named_only = False
        self.assertLessEqual(owner | director, step._approvers(request))
        self.company.jakh_owner_named_only = True
        self.assertIn(director, step._approvers(request))
        self.assertNotIn(owner, step._approvers(request))
        step.write({'approver_kind': 'users', 'user_ids': [Command.set(owner.ids)]})
        self.assertEqual(step._approvers(request), owner)
        # Somebody always decides: in a company with no other director the owner stays.
        step.write({'approver_kind': 'group', 'group_id': self.env.ref('jakh_core.group_manager').id})
        (step._approvers(request)).sudo().write({'active': False})
        self.assertIn(owner, step._approvers(request))

    # 7. The forecast adds up its lines.

    def test_the_forecast_adds_up_its_lines(self):
        Forecast = self.env['jakh.project.forecast'].with_user(self.manager)
        forecast = Forecast.create({'wbs_id': self.wbs.id, 'basis': 'Month end', 'remaining_uncommitted_cost': 700, 'risk_allowance': 50})
        self.assertEqual(forecast.forecast_final_cost, 750)
        forecast.write({'remaining_committed_cost': 100})
        self.assertEqual(forecast.forecast_final_cost, 850)
        with Form(forecast) as form:
            form.final_cost_override = True
            form.forecast_final_cost = 900
            form.override_reason = 'The client announced a later handover'
        self.assertEqual(forecast.forecast_final_cost, 900)
        forecast.write({'risk_allowance': 60})
        self.assertEqual(forecast.forecast_final_cost, 900, 'their own amount stays')
        forecast.override_reason = ' '
        with self.assertRaisesRegex(UserError, 'Say why'), self.env.cr.savepoint():
            forecast.action_submit()
        forecast.override_reason = 'The client announced a later handover'
        forecast.action_submit()
        self.assertEqual(forecast.state, 'submitted')

    # 14. The reviewer of a drawing can approve it.

    def test_a_drawing_goes_to_a_reviewer_who_can_approve(self):
        planner = self.staff('project_manager')
        controller = self.staff('document_controller')

        def revision(name, reviewer):
            document = self.env['jakh.document'].with_user(controller).create({
                'name': 'Lobby plan %s' % name, 'code': 'QA-D-%s' % name, 'project_id': self.project.id})
            row = self.env['jakh.document.revision'].with_user(controller).create({
                'name': '0', 'document_id': document.id, 'summary': 'First issue', 'reviewer_id': reviewer.id,
                'due_date': fields.Date.context_today(document)})
            self.env['ir.attachment'].with_user(controller).create({'name': 'plan.pdf', 'raw': b'%PDF-1.4 synthetic',
                                                                    'res_model': row._name, 'res_id': row.id})
            return row
        self.company.jakh_reviewer_can_approve = False
        revision('1', planner).action_submit()
        self.company.jakh_reviewer_can_approve = True
        with self.assertRaisesRegex(ValidationError, 'cannot approve'), self.env.cr.savepoint():
            revision('2', planner).action_submit()
        row = revision('3', self.manager)
        row.action_submit()
        row.with_user(self.manager).action_approve()

    # 18. Scheduled reports by email, when a schedule says so.

    def test_a_schedule_sends_email_only_when_it_says_so(self):
        self.manager.email = 'duties.manager@example.com'
        Schedule = self.env['jakh.report.schedule'].with_user(self.manager)
        schedule = Schedule.create({'name': 'Weekly cost', 'project_id': self.project.id, 'owner_id': self.manager.id, 'report_type': 'cvr'})
        Mail = self.env['mail.mail'].sudo()
        before = Mail.search([])
        self.assertEqual(schedule._run_once(run_key='quiet').state, 'generated')
        self.assertEqual(Mail.search([]), before, 'off: nothing is sent')
        schedule.send_email = True
        delivery = schedule._run_once(run_key='loud')
        mail = Mail.search([]) - before
        self.assertEqual(len(mail), 1)
        self.assertIn('duties.manager@example.com', mail.email_to)
        self.assertEqual(mail.attachment_ids, delivery.sudo().xlsx_attachment_id)
        schedule._run_once(run_key='loud')
        self.assertEqual(len(Mail.search([]) - before), 1, 'one run is sent once')


# The store's own tests run in their own class.
for _name in [name for name, value in vars(test_stores.TestStores).items() if name.startswith('test_') and callable(value)]:
    setattr(TestDuties, _name, None)
