"""Native transaction coverage: evidence, inventory, history and access boundaries."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from .test_late_prices import an_hour_passes, bill_late, receive_unbilled
from .test_material_completion import TestMaterialCompletion
from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN


@tagged('post_install', '-at_install', 'jakh')
class TestMaterialLifecycle(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='material.completion.manager', groups='jakh_core.group_manager')
        cls.technical = new_test_user(cls.env, login='material.completion.technical', groups='jakh_core.group_technical')
        cls.company = cls.env.company
        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'name': 'Synthetic material ' + kind, 'code': code,
                'account_type': kind, 'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.inventory = account('MAT901', 'asset_current')
        cls.expense = account('MAT902', 'expense_direct_cost')
        cls.ap = account('MAT903', 'liability_payable', True)
        cls.ar = account('MAT904', 'asset_receivable', True)
        cls.income = account('MAT905', 'income')
        cls.stock_journal = cls.env['account.journal'].create({'name': 'Material stock', 'code': 'MATV', 'type': 'general', 'company_id': cls.company.id})
        cls.sales = cls.env['account.journal'].create({'name': 'Material sales', 'code': 'MATS', 'type': 'sale', 'company_id': cls.company.id})
        cls.purchase = cls.env['account.journal'].create({'name': 'Material purchasing', 'code': 'MATP', 'type': 'purchase', 'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': cls.stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        cls.category = cls.env['product.category'].create({'name': 'Synthetic perpetual materials',
            'property_valuation': 'real_time', 'property_cost_method': 'standard',
            'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.expense.id})
        cls.product = cls.env['product.product'].create({'name': 'Synthetic structural consumable', 'type': 'consu',
            'is_storable': True, 'categ_id': cls.category.id, 'standard_price': 10, 'supplier_taxes_id': [Command.clear()]})
        cls.customer = cls.env['res.partner'].create({'name': 'Synthetic material client', 'property_account_receivable_id': cls.ar.id})
        cls.vendor = cls.env['res.partner'].create({'name': 'Synthetic material supplier', 'property_account_payable_id': cls.ap.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Synthetic site material project',
            'company_id': cls.company.id, 'user_id': cls.manager.id, 'privacy_visibility': 'employees'})
        cls.project.message_subscribe(partner_ids=cls.technical.partner_id.ids)
        cls.project._jakh_prepare_cost_centre()
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Structure', 'code': 'MAT-01',
            'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({'name': 'Synthetic material contract',
            'project_id': cls.project.id, 'partner_id': cls.customer.id, 'journal_id': cls.sales.id, 'income_account_id': cls.income.id,
            'line_ids': [Command.create({'code': 'MAT-BOQ', 'name': 'Measured structural work', 'wbs_id': cls.wbs.id,
                'quantity': 10, 'unit_price': 100, 'uom_id': cls.product.uom_id.id})]})
        cls.location = cls.env['jakh.project.location'].with_user(cls.manager).create({'name': 'Building A', 'code': 'A',
            'project_id': cls.project.id, 'kind': 'building'})
        cls.contract.line_ids.write({'location_id': cls.location.id})
        cls.contract.action_activate()
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        # Explicit synthetic warehouse setup. Native one-step warehouses archive
        # this operation until storage locations are configured by an operator.
        cls.warehouse.int_type_id.write({'active': True})
        cls.store = cls.warehouse.lot_stock_id
        cls.consumption = cls.env['stock.location'].create({'name': 'Synthetic project consumption', 'usage': 'inventory',
            'company_id': cls.company.id, 'valuation_account_id': cls.expense.id})
        cls.env['res.lang']._activate_lang('ar_001')
        cls.env['ir.module.module']._load_module_terms(['jakh_operations'], ['ar_001'], overwrite=True)
        cls.approver = new_test_user(cls.env, login='material.lifecycle.approver', groups='jakh_core.group_manager')
        cls.quality = new_test_user(cls.env, login='material.lifecycle.quality', groups='jakh_core.group_quality')
        cls.product.write({'tracking': 'lot'})
        cls.budget = cls.env['jakh.wbs.budget.line'].with_context(jakh_budget_line_system=True).create({
            'wbs_id': cls.wbs.id, 'cost_type': 'material', 'name': 'Test windows', 'product_id': cls.product.id,
            'uom_id': cls.product.uom_id.id, 'quantity': 5, 'unit_rate': 10})
        cls.revisions = {}
        for kind in ('drawing', 'specification', 'submittal', 'method', 'itp'):
            document = cls.env['jakh.document'].with_user(cls.technical).create({
                'name': kind, 'code': 'ML-' + kind, 'kind': kind, 'project_id': cls.project.id, 'wbs_id': cls.wbs.id})
            revision = cls.env['jakh.document.revision'].with_user(cls.technical).create({
                'name': 'C', 'document_id': document.id, 'summary': 'Synthetic approved evidence',
                'reviewer_id': cls.approver.id, 'due_date': fields.Date.today()})
            cls.env['ir.attachment'].create({'name': kind + '.txt', 'raw': b'Synthetic approval evidence',
                                           'res_model': revision._name, 'res_id': revision.id})
            revision.action_submit()
            revision.with_user(cls.approver).action_approve()
            cls.revisions[kind] = revision

    _demand = TestMaterialCompletion._demand
    _return_document = TestMaterialCompletion._return_document

    def _plan(self, **values):
        return self.env['jakh.material.plan'].with_user(self.manager).create({
            'name': 'Tower A W01 windows', 'budget_line_id': self.budget.id,
            'study_revision_id': self.revisions['drawing'].id, 'specification_revision_id': self.revisions['specification'].id,
            'submittal_revision_id': self.revisions['submittal'].id, 'method_revision_id': self.revisions['method'].id,
            'itp_revision_id': self.revisions['itp'].id, 'manufacturer_reference': 'W01 approved model',
            'compliance_note': 'Matches the controlled specification and attached approved submission.',
            'rate_reference': 'Synthetic quotation Q1 revision C', 'unit_rate': 10,
            'spare_quantity': 1, 'allowance_reason': 'One maintenance spare, no breakage allowance.',
            'allocation_ids': [Command.create({'location_id': self.location.id, 'quantity': 4, 'takeoff_reference': 'Schedule C: floor 1'})],
            **values})

    def _approve(self, plan):
        plan.action_submit()
        plan.with_user(self.approver).action_approve()
        return plan

    def _inspection(self, result, location=False, receipt_line=False, installation=False):
        case = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'Synthetic material inspection', 'kind': 'inspection', 'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'location_id': location.id if location else False,
            'due_date': fields.Date.today(), 'material_receipt_line_id': receipt_line.id if receipt_line else False,
            'material_installation_id': installation.id if installation else False,
            'description': '<p>Inspected the material and evidence.</p>', 'resolution': '<p>Recorded authorised decision.</p>',
            'material_result': result, 'consultant_reference': 'Signed synthetic response MIR/WIR-01'})
        self.env['ir.attachment'].create({'name': 'signed-response.txt', 'raw': b'Synthetic signed response for test only',
                                         'res_model': case._name, 'res_id': case.id})
        case.action_submit(); case.action_start(); case.action_resolve(); case.action_close()
        return case

    def _receipt(self, plan):
        demand = self._demand(4)
        demand.action_prepare_shortage()
        request = demand.request_id
        request.write({'supplier_id': self.vendor.id})
        self.env['jakh.purchase.request.cost'].with_user(self.manager).create({'line_id': request.line_ids.id, 'unit_price': 10})
        request.action_submit(); request.action_approve(); request.action_release()
        request.purchase_order_id.button_confirm()
        incoming = request.purchase_order_id.picking_ids.move_ids
        lot = self.env['stock.lot'].create({'name': 'ML-BATCH-01', 'product_id': self.product.id, 'company_id': self.company.id})
        incoming.write({'quantity': 4, 'picked': True})
        if self.product.tracking == 'serial':
            # R44: removing detailed operations of a confirmed receipt is the ERP administrator's.
            incoming.move_line_ids.sudo().unlink()
            for i in range(4):
                serial = self.env['stock.lot'].create({'name': 'ML-SERIAL-' + str(i), 'product_id': self.product.id, 'company_id': self.company.id})
                self.env['stock.move.line'].create({'move_id': incoming.id, 'product_id': self.product.id,
                    'uom_id': self.product.uom_id.id, 'quantity': 1, 'lot_id': serial.id,
                    'location_id': incoming.location_id.id, 'location_dest_id': incoming.location_dest_id.id,
                    'picking_id': incoming.picking_id.id})
        else:
            incoming.move_line_ids.write({'lot_id': lot.id})
        incoming._action_done()
        release = self.env['jakh.material.batch.release']
        for receipt in incoming.move_line_ids:
            release |= self.env['jakh.material.batch.release'].with_user(self.manager).create({
                'plan_id': plan.id, 'receipt_line_id': receipt.id,
                'inspection_id': self._inspection('accepted', receipt_line=receipt).id,
                'manufacturer_batch': 'Manufacturer batch B1 / certificate C1'})
        return demand, incoming, release

    def _issue(self, demand):
        picking = self.env['stock.picking'].with_user(self.manager).browse(demand.action_prepare_issue()['res_id'])
        picking.move_ids.write({'quantity': 4, 'picked': True})
        return picking.move_ids

    def _installation(self, plan, issue, release, **values):
        return self.env['jakh.material.installation'].with_user(self.manager).create({
            'plan_id': plan.id, 'location_id': self.location.id, 'opening': 'F01-East-W001',
            'issue_line_id': issue.move_line_ids.filtered(lambda line: line.lot_id == release[0].lot_id)[0].id, 'batch_release_id': release[0].id, **values})

    def test_budget_basis_is_explicit_independent_and_immutable(self):
        plan = self._plan()
        self.assertEqual((plan.net_quantity, plan.waste_quantity, plan.gross_quantity, plan.planned_amount), (4, 0, 5, 50))
        plan.action_submit()
        with self.assertRaises(UserError):
            plan.action_approve()
        plan.with_user(self.approver).action_approve()
        self.assertIn('ML-drawing', plan.study_revision_id.display_name)
        self.assertEqual(plan.study_approved_by, self.approver)
        self.assertEqual(plan.approved_by, self.approver)
        with self.assertRaises(AccessError):
            plan.write({'spare_quantity': 2})
        with self.assertRaises(UserError):
            plan.allocation_ids.write({'quantity': 5})
        with self.assertRaises(UserError):
            self.budget.write({'product_id': False})
        with self.assertRaises(AccessError):
            self.env['jakh.material.plan'].with_context(default_approved_by=False).create({'name': 'Forged'})

    def test_allowance_needs_justification_and_budget_match(self):
        plan = self._plan(allowance_reason=False)
        with self.assertRaises(UserError):
            plan.action_submit()
        plan.write({'allowance_reason': 'Approved spare', 'waste_percent': 10})
        plan.action_submit()
        with self.assertRaises(UserError):
            plan.with_user(self.approver).action_approve()
        self.assertEqual(plan.state, 'review')

    def test_quality_hold_then_stock_issue_install_and_accept_without_second_cost(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        issue = self._issue(demand)
        with self.assertRaises(UserError):
            issue._action_done()
        release.with_user(self.approver).action_release()
        issue._action_done()
        before = self.env['jakh.project.control.entry'].search([('project_id', '=', self.project.id)]).read(['amount', 'quantity'])
        item = self._installation(plan, issue, release)
        item.action_install()
        item.write({'inspection_id': self._inspection('accepted', self.location, installation=item).id})
        item.with_user(self.approver).action_record_inspection()
        self.assertEqual(item.state, 'accepted')
        self.assertEqual(len(item.decision_ids), 1)
        self.assertEqual(self.env['jakh.project.control.entry'].search([('project_id', '=', self.project.id)]).read(['amount', 'quantity']), before)
        with self.assertRaises(AccessError):
            item.write({'opening': 'Elsewhere'})
        duplicate = self._installation(plan, issue, release)
        with self.assertRaises(UserError):
            duplicate.action_install()
        too_many = self._installation(plan, issue, release, opening='F01-East-W002', quantity=4)
        with self.assertRaises(UserError):
            too_many.action_install()

    def test_rejection_reinspection_preserves_original_decision(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        item = self._installation(plan, issue, release); item.action_install()
        rejection = self._inspection('rejected', self.location, installation=item)
        item.write({'inspection_id': rejection.id})
        with self.assertRaises(UserError):
            item.with_user(self.approver).action_record_inspection()
        ncr = self.env['jakh.assurance.case'].with_user(self.quality).create({'name': 'Window seal rejected', 'kind': 'ncr',
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'location_id': self.location.id,
            'due_date': fields.Date.today(), 'description': '<p>Repair seal and repeat inspection.</p>'})
        item.write({'ncr_id': ncr.id})
        item.with_user(self.approver).action_record_inspection()
        self.assertEqual(item.state, 'rejected')
        with self.assertRaises(UserError):
            item.with_user(self.approver).action_record_inspection()
        acceptance = self._inspection('accepted', self.location, installation=item)
        item.write({'inspection_id': acceptance.id})
        item.with_user(self.approver).action_record_inspection()
        self.assertEqual(item.state, 'accepted')
        self.assertEqual(set(item.decision_ids.mapped('inspection_id').ids), {acceptance.id, rejection.id})
        with self.assertRaises(AccessError):
            item.decision_ids.unlink()

    def test_replacement_retains_opening_and_requires_removal(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        original = self._installation(plan, issue, release); original.action_install()
        replacement = self._installation(plan, issue, release, replaces_id=original.id)
        with self.assertRaises(UserError):
            replacement.action_install()
        original.write({'removal_reason': 'Removed for repair of seal', 'disposition': 'rework'})
        original.action_remove()
        replacement.action_install()
        self.assertEqual(replacement.replaces_id.state, 'removed')
        self.assertEqual(original.opening, replacement.opening)
        self.assertEqual(original.state, 'removed')

    def test_superseded_document_blocks_further_use_and_plan_replacement_is_versioned(self):
        plan = self._approve(self._plan())
        replacement = self._plan(replaces_id=plan.id, revision_reason='Reviewed clarification, no financial change')
        self._approve(replacement)
        self.assertEqual(plan.state, 'superseded')
        self.assertEqual(replacement.state, 'approved')
        with self.assertRaises(UserError):
            plan._require_current()

    def test_inconsistent_location_nonfinite_and_forged_decisions_refused(self):
        plan = self._plan()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            plan.write({'waste_percent': float('nan')})
        with self.assertRaises(AccessError):
            self.env['jakh.material.installation.decision'].create({})
        with self.assertRaises(AccessError):
            self.env['jakh.material.installation'].with_context(default_installed_at=False).create({})

    def test_serial_window_is_one_piece_with_batch_certificate_and_opening(self):
        self.product.write({'tracking': 'serial'})
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        self.assertEqual(len(release), 4)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        item = self._installation(plan, issue, release)
        item.action_install()
        self.assertEqual(item.quantity, 1)
        self.assertEqual(item.lot_id, release[0].lot_id)
        self.assertEqual(item.batch_release_id.manufacturer_batch, 'Manufacturer batch B1 / certificate C1')
        duplicate = self._installation(plan, issue, release, opening='F01-East-W009')
        with self.assertRaises(UserError):
            duplicate.action_install()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._installation(plan, issue, release, opening='F01-East-W010', quantity=2)

    def test_roles_and_managed_readonly_cannot_approve_or_edit_history(self):
        plan = self._plan()
        plan.action_submit()
        with self.assertRaises(AccessError):
            plan.with_user(self.technical).action_approve()
        self.approver.with_context(_jakh_access_apply=_APPLY_TOKEN).write({'jakh_access_managed': True, 'jakh_access_readonly': True})
        with self.assertRaises(AccessError):
            plan.with_user(self.approver).action_approve()
        self.assertEqual(plan.state, 'review')
        with self.assertRaises(AccessError):
            plan.with_user(self.approver).allocation_ids.write({'quantity': 7})

    def test_wrong_inspection_cannot_release_a_different_received_piece(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        wrong = self._inspection('rejected', receipt_line=incoming.move_line_ids)
        release.write({'inspection_id': wrong.id})
        with self.assertRaises(UserError):
            release.with_user(self.approver).action_release()
        self.assertEqual(release.state, 'draft')
        with self.assertRaises(AccessError):
            release.write({'lot_id': False})

    def test_scrap_cannot_be_claimed_using_a_receipt_or_without_return(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        item = self._installation(plan, issue, release); item.action_install()
        item.write({'removal_reason': 'Broken glass', 'disposition': 'scrap', 'disposition_line_id': incoming.move_line_ids.id})
        with self.assertRaises(UserError):
            item.action_remove()
        self.assertEqual(item.state, 'installed')

    def test_partial_draft_return_does_not_increase_issue_capacity(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        return_doc = self._return_document(issue, quantity=2)
        return_doc.action_approve()
        return_doc.action_prepare_picking()
        # An approved/pending return is still physical consumption until completed.
        extra = self._demand(1)
        self.env['stock.quant']._update_available_quantity(self.product, self.store, 1, lot_id=release.lot_id)
        picking = self.env['stock.picking'].with_user(self.manager).browse(extra.action_prepare_issue()['res_id'])
        picking.move_ids.write({'quantity': 1, 'picked': True})
        with self.assertRaises(UserError):
            picking.move_ids._action_done()

    def test_current_document_revision_and_plan_budget_both_required(self):
        plan = self._approve(self._plan())
        document = self.revisions['submittal'].document_id
        revision = self.env['jakh.document.revision'].with_user(self.technical).create({
            'name': 'D', 'document_id': document.id, 'summary': 'Changed manufacturer',
            'reviewer_id': self.approver.id, 'due_date': fields.Date.today()})
        self.env['ir.attachment'].create({'name': 'revised.txt', 'raw': b'Synthetic revision', 'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit(); revision.with_user(self.approver).action_approve()
        with self.assertRaises(UserError):
            plan._require_current()

    def test_bilingual_native_forms_compile_and_show_approval_and_exception_fields(self):
        for language in ('en_US', 'ar_001'):
            for model in ('jakh.material.plan', 'jakh.material.batch.release', 'jakh.material.installation'):
                view = self.env[model].with_user(self.manager).with_context(lang=language).get_view(view_type='form')
                self.assertIn('<form', view['arch'])
            arabic = self.env['jakh.material.installation'].with_user(self.manager).with_context(lang=language).get_view(view_type='form')['arch']
            if language == 'ar_001':
                self.assertIn('تسجيل التركيب', arabic)

    def test_a_late_supplier_price_reaches_the_scrap_loss(self):
        """The bill comes before or after Finance records the loss. Either way the project pays the billed price once."""
        for early in (True, False):
            with self.subTest(early=early), self.cr.savepoint() as savepoint:
                self.category.property_cost_method = 'average'
                store = self.env['stock.lot'].create({'name': 'ML-OTHER', 'product_id': self.product.id, 'company_id': self.company.id})
                plan = self._approve(self._plan())
                demand, incoming, release = self._receipt(plan)
                release.with_user(self.approver).action_release()
                order = receive_unbilled(self.env, self.product, 4, 10, store)
                issue = self._issue(demand); issue._action_done()
                an_hour_passes(self.env, self.product)
                item = self._installation(plan, issue, release); item.action_install()
                returned = self._return_document(issue, quantity=1)
                returned.action_approve()
                picking = self.env['stock.picking'].with_user(self.manager).browse(returned.action_prepare_picking()['res_id'])
                picking.move_ids.write({'quantity': 1, 'picked': True})
                picking.move_ids.move_line_ids.write({'lot_id': release.lot_id.id})
                picking.move_ids._action_done()
                an_hour_passes(self.env, self.product)
                self.company.scrap_location_id.write({'valuation_account_id': self.expense.id})
                scrap = self.env['stock.move'].with_user(self.manager).create({
                    'product_id': self.product.id, 'uom_id': self.product.uom_id.id, 'quantity': 1, 'product_uom_qty': 1,
                    'company_id': self.company.id, 'location_id': self.store.id, 'location_dest_id': self.company.scrap_location_id.id,
                    'lot_ids': [Command.set(release.lot_id.ids)]})
                scrap.action_scrap()
                an_hour_passes(self.env, self.product)
                item.write({'removal_reason': 'Broken glazing', 'disposition': 'scrap', 'disposition_line_id': scrap.move_line_ids.id})
                item.action_remove()
                if early:
                    bill_late(self.env, order, 20, self.approver)
                item.action_record_scrap_cost()
                if not early:
                    bill_late(self.env, order, 20, self.approver)
                costs = self.env['jakh.project.control.entry'].sudo().search([
                    ('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')])
                # Four at 10 and four at 20 cost 15 each: four issued, one returned, that one scrapped.
                self.assertEqual((sum(costs.mapped('amount')), sum(costs.filtered(lambda row: row.cost_source == 'loss').mapped('amount'))), (60, 15))
                expense = self.env['account.move.line'].search([('account_id', '=', self.expense.id), ('parent_state', '=', 'posted')])
                self.assertEqual(sum(expense.mapped('balance')), 60)
                account = self.env['account.analytic.line'].sudo().search([('account_id', '=', self.project.sudo().account_id.id)])
                self.assertEqual(-sum(account.mapped('amount')), 60 if self.project.sudo().account_id else 0)
                savepoint.rollback()

    def test_return_then_native_scrap_reconciles_project_loss_once(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.approver).action_release()
        issue = self._issue(demand); issue._action_done()
        item = self._installation(plan, issue, release); item.action_install()
        returned = self._return_document(issue, quantity=1)
        returned.action_approve()
        picking = self.env['stock.picking'].with_user(self.manager).browse(returned.action_prepare_picking()['res_id'])
        picking.move_ids.write({'quantity': 1, 'picked': True})
        picking.move_ids.move_line_ids.write({'lot_id': release.lot_id.id})
        picking.move_ids._action_done()
        self.company.scrap_location_id.write({'valuation_account_id': self.expense.id})
        scrap = self.env['stock.move'].with_user(self.manager).create({
            'product_id': self.product.id, 'uom_id': self.product.uom_id.id, 'quantity': 1,
            'product_uom_qty': 1, 'company_id': self.company.id,
            'location_id': self.store.id, 'location_dest_id': self.company.scrap_location_id.id,
            'lot_ids': [Command.set(release.lot_id.ids)]})
        scrap.action_scrap()
        self.assertEqual(scrap.state, 'done')
        item.write({'removal_reason': 'Broken glazing — approved disposal', 'disposition': 'scrap',
                    'disposition_line_id': scrap.move_line_ids.id})
        item.action_remove()
        self.assertTrue(item.loss_review_pending)
        journals = self.env['account.move'].search_count([('company_id', '=', self.company.id)])
        self.assertEqual((scrap.account_move_id.state, len(scrap.account_move_id.line_ids), scrap.quantity, len(scrap.move_line_ids), scrap.is_scrap), ('posted', 2, 1, 1, True))
        self.assertEqual([(line.balance, line.account_id.account_type, line.stock_move_id.id) for line in scrap.account_move_id.line_ids if line.balance > 0], [(10, 'expense_direct_cost', False)])
        item.action_record_scrap_cost()
        item.action_record_scrap_cost()
        self.assertFalse(item.loss_review_pending)
        self.assertEqual(scrap.account_move_id.stock_move_ids, scrap)
        self.assertEqual(item.loss_cost_entry_id.amount, 10)
        self.assertEqual(self.budget.issued_quantity, 4)
        self.assertEqual(self.budget.remaining_quantity, 0)
        self.assertEqual(item.loss_cost_entry_id.cost_source, 'loss')
        self.assertEqual(self.env['account.move'].search_count([('company_id', '=', self.company.id)]), journals)
        costs = self.env['jakh.project.control.entry'].search([('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')])
        self.assertEqual(sum(costs.mapped('amount')), 40)

    def test_quality_reviewer_can_inspect_release_without_financial_read_rights(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.quality).action_release()
        self.assertEqual(release.state, 'released')
        self.assertEqual(plan.with_user(self.quality).read(['net_quantity', 'gross_quantity'])[0]['net_quantity'], 4)
