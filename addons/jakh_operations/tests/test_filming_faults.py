"""Faults of stores and quality found while filming the training lessons (1 January 2027)."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user

from .test_certificate_completion import CommercialCompletionCase
from .test_receiving_quality import QualityCase


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaultsStores(QualityCase):
    def requested(self, quantity, taxes=()):
        """Material bought for the project through a requisition and received."""
        request = self.env['jakh.purchase.request'].with_user(self.manager).create({
            'name': 'Film requisition', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'material_plan_reference': 'Synthetic plan', 'supplier_id': self.vendor.id,
            'line_ids': [Command.create({'name': 'Steel', 'product_id': self.steel.id, 'quantity': quantity, 'uom_id': self.steel.uom_id.id})]})
        self.env['jakh.purchase.request.cost'].with_user(self.manager).create({
            'line_id': request.line_ids.id, 'unit_price': 10, 'tax_ids': [Command.set([tax.id for tax in taxes])]})
        request.action_submit()
        request.with_user(self.director).action_approve()
        request.action_release()
        order = request.purchase_order_id.sudo()
        order.button_confirm()
        move = order.picking_ids.move_ids
        move.write({'quantity': quantity, 'picked': True})
        order.picking_ids.button_validate()
        self.assertEqual(move.state, 'done')
        self.time_passes()
        return order

    def test_an_order_from_a_requisition_takes_the_suppliers_payment_terms(self):
        self.vendor.property_supplier_payment_term_id = self.env.ref('account.account_payment_term_30days')
        order = self.requested(5)
        self.assertEqual(order.payment_term_id, self.env.ref('account.account_payment_term_30days'))
        self.assertEqual(order._prepare_invoice()['invoice_payment_term_id'], order.payment_term_id.id, 'its bill is due in 30 days')

    def test_a_cancelled_requisition_leaves_my_approvals(self):
        planner = new_test_user(self.env, login='film.project.manager', groups='jakh_core.group_project_manager',
                                context={'no_reset_password': True})
        self.project.sudo().user_id = planner
        self.env['jakh.approval.rule'].create({
            'name': 'Synthetic requisitions', 'document_model': 'jakh.purchase.request', 'step_ids': [Command.create({
                'name': 'Director approval', 'approver_kind': 'group', 'group_id': self.env.ref('jakh_core.group_manager').id})]})
        request = self.env['jakh.purchase.request'].with_user(self.manager).create({
            'name': 'Film requisition to cancel', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'material_plan_reference': 'Synthetic plan', 'supplier_id': self.vendor.id,
            'line_ids': [Command.create({'name': 'Steel', 'product_id': self.steel.id, 'quantity': 5, 'uom_id': self.steel.uom_id.id})]})
        request.action_submit()
        waiting = self.env['jakh.approval.request'].sudo().search([('res_model', '=', request._name), ('res_id', '=', request.id)])
        todos = waiting.activity_ids
        self.assertEqual((waiting.state, bool(todos)), ('pending', True))
        request.with_user(planner).action_cancel()  # may not change purchase orders, and there is none yet
        self.assertEqual((request.state, waiting.state, waiting.step_id.id), ('cancelled', 'cancelled', False))
        self.assertFalse(todos.exists(), "the approvers' to-dos go with it")
        for user in (self.manager, self.director):
            inbox = self.env['jakh.approval.inbox'].with_user(user).get_inbox()
            self.assertNotIn((request._name, request.id), {(row['model'], row['id']) for row in inbox['waiting'] + inbox['mine']})
        # One left from before cancelling closed its request goes at the next daily reminder.
        waiting.write({'state': 'pending', 'step_deadline': fields.Date.subtract(fields.Date.today(), days=2)})
        self.env['jakh.approval.request']._cron_remind()
        self.assertEqual(waiting.state, 'cancelled')

    def test_goods_bought_for_a_project_go_back_to_the_supplier(self):
        order = self.requested(10)
        row = self.reject(order, 3)
        self.decide(row, 'credit', self.buyer)
        self.send_back(row)
        returned = row.sudo().return_picking_id
        self.assertEqual(returned.state, 'done')
        self.assertTrue(returned.date_done)
        self.assertEqual(order.order_line.qty_received, 7)
        # The completed receipt and the return stay closed to any later change of their date.
        for move in order.picking_ids.move_ids:
            with self.assertRaises(AccessError), self.cr.savepoint():
                move.write({'date': '2026-01-01 08:00:00'})

    def test_the_draft_bill_of_an_order_can_be_typed(self):
        """Changing the quantity on the draft bill of a project's order ended in an error, and a payables clerk could not
        make the bill at all."""
        tax = self.env['account.tax'].create({
            'name': 'Filming VAT 5%', 'amount': 5, 'type_tax_use': 'purchase', 'company_id': self.company.id})
        order = self.requested(10, tax)
        self.assertEqual(order.order_line.tax_ids, tax)
        owner = new_test_user(self.env, 'filming-owner', 'base.group_user,jakh_core.group_platform_owner')
        wizard = self.env['jakh.access.setup'].with_user(owner).create({
            'name': 'Filming payables', 'login': 'filming-payables', 'email': False, 'lang': 'en_US', 'designation': 'Payables clerk',
            'preset_id': self.env.ref('jakh_core.access_preset_ap_clerk').id, 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)], 'project_scope': 'assigned',
            'project_ids': [Command.set(self.project.ids)], 'reason': 'Synthetic test'})
        wizard.action_preview()
        wizard.action_apply()
        clerk = self.env['res.users'].search([('login', '=', wizard.login)])
        for user in (self.finance, clerk):
            with self.subTest(user=user.login):
                mine = self.env['purchase.order'].with_user(user).with_company(self.company).browse(order.id)
                bill = self.env['account.move'].with_user(user).browse(mine.action_create_invoice()['res_id'])
                with Form(bill) as form:
                    with form.invoice_line_ids.edit(0) as line:
                        line.quantity = 4
                self.assertEqual((bill.amount_untaxed, bill.amount_tax), (40, 2))
                bill.sudo().unlink()

    def test_material_return_numbers_itself_and_keeps_a_file_added_before_saving(self):
        self.point.active = False
        self.buy(10, 10)
        issue = self.issue(5)
        Return = self.env['jakh.material.return'].with_user(self.keeper)
        proof = self.env['ir.attachment'].with_user(self.keeper).create({
            'name': 'photo.png', 'raw': b'synthetic', 'res_model': 'jakh.material.return', 'res_id': 0})
        document = Return.create({'issue_move_id': issue.id, 'quantity': 2, 'reason': 'Not needed',
                                  'evidence_attachment_ids': [Command.set(proof.ids)]})
        self.assertTrue(document.name.startswith('MRT-'))
        document.action_submit()
        self.assertEqual((document.state, proof.res_id), ('submitted', document.id))
        waiting = self.env['jakh.approval.inbox'].with_user(self.giver).get_inbox()['waiting']
        self.assertIn(document.id, [row['id'] for row in waiting if row['model'] == document._name])
        # A file of another record is not taken over.
        other = self.env['ir.attachment'].create({'name': 'other', 'raw': b'x', 'res_model': 'res.partner', 'res_id': self.vendor.id})
        draft = Return.create({'issue_move_id': issue.id, 'quantity': 1, 'reason': 'Not needed'})
        draft.sudo().write({'evidence_attachment_ids': [Command.set(other.ids)]})
        self.assertEqual(other.res_model, 'res.partner')

    def test_the_project_manager_reaches_returns_and_applications(self):
        from odoo.addons.jakh_core.models.workspace import DEFAULT_WORKSPACES
        self.assertIn('jakh_operations.menu_material_returns', DEFAULT_WORKSPACES['project_manager'])
        self.assertIn('jakh_portal.menu_applications', DEFAULT_WORKSPACES['project_manager'])
        menus = self.env['ir.ui.menu'].with_user(self.giver)._visible_menu_ids()
        self.assertIn(self.env.ref('jakh_operations.menu_material_returns').id, menus)

    def test_physical_inventory_shows_the_stock(self):
        keeper = new_test_user(self.env, login='film.keeper', groups='jakh_core.group_storekeeper,stock.group_stock_user')
        action = self.env['stock.quant'].with_user(keeper).action_view_inventory()
        self.assertNotIn('search_default_my_count', action['context'])


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaultsCommercial(CommercialCompletionCase):
    def test_a_quantity_above_the_contract_is_refused_when_it_is_sent(self):
        contract = self._contract()
        ordered = contract.line_ids.quantity
        certificate = self._certificate(contract, ordered + 1)
        with self.assertRaises(UserError) as refused, self.cr.savepoint():
            certificate.action_submit()
        self.assertIn('{:g}'.format(ordered), str(refused.exception))
        self.assertEqual(certificate.state, 'draft')
        certificate.line_ids.write({'cumulative_quantity': ordered})
        certificate.action_submit()
        self.assertEqual(certificate.state, 'submitted')

    def test_a_claim_with_its_dates_typed_at_once_has_their_status(self):
        today = fields.Date.today()
        contract = self._contract()
        claim = lambda **values: self.env['jakh.claim'].with_user(self.manager).create({
            'project_id': contract.project_id.id, 'title': 'Late access', 'awareness_date': today, **values})
        self.assertEqual(claim(state='draft').state, 'draft')
        self.assertEqual(claim(state='draft', notice_date=today).state, 'notified')
        self.assertEqual(claim(notice_date=today, detailed_date=today).state, 'submitted')

    def test_the_surveyor_opens_the_project_billing_page(self):
        contract = self._contract()
        surveyor = new_test_user(self.env, login='film.surveyor', groups='jakh_core.group_commercial')
        self.project.sudo().message_subscribe(partner_ids=surveyor.partner_id.ids)
        page = self.project.with_user(surveyor).get_jakh_project_workspace()
        self.assertEqual([row['id'] for row in page['contracts']], contract.ids)
        self.assertFalse(self.env['jakh.project.schedule.progress'].with_user(surveyor).has_access('write'))

    def test_finance_invoices_a_sales_order_that_is_no_construction_contract(self):
        """The accountant saw Create Invoice on a sales order, and pressing it gave an access error."""
        product = self.env['product.product'].create({'name': 'Filming service', 'type': 'service', 'invoice_policy': 'order', 'list_price': 100})
        order = self.env['sale.order'].create({
            'partner_id': self.env['res.partner'].create({'name': 'Filming client'}).id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 2})]})
        order.action_confirm()
        finance = new_test_user(self.env, 'filming-finance', 'jakh_core.group_finance')
        self.env['sale.advance.payment.inv'].with_user(finance).with_context(
            active_model='sale.order', active_ids=order.ids, active_id=order.id).create({'advance_payment_method': 'delivered'}).create_invoices()
        self.assertEqual((order.invoice_ids.state, order.invoice_ids.amount_untaxed), ('draft', 200))

    def test_no_menu_opens_with_an_access_error(self):
        """An accountant was offered Physical inventory and Stock by location, and both refused on the click."""
        for group in ('group_finance', 'group_project_manager', 'group_planner', 'group_manager'):
            user = new_test_user(self.env, 'filming-' + group, 'jakh_core.' + group)
            Menu = self.env['ir.ui.menu'].with_user(user)
            shown = [row for key, row in Menu.load_menus(False).items() if key != 'root']
            with self.subTest(group=group):
                self.assertTrue(shown)
                for row in shown:
                    if row['action_model'] == 'ir.actions.server':
                        action = self.env['ir.actions.server'].with_user(user).browse(row['action_id'])
                        action._can_execute_action_on_records(self.env[action.sudo().model_name].with_user(user))
                    # A folder that lost its only screen goes with it.
                    self.assertTrue(row['action_id'] or row['children'], row['name'])
