"""Normal-actor regressions for reviewed managed access capabilities.

These fixtures are synthetic and transaction-scoped. User creation and policy
assignment use the ordinary administrator wizard; business actions run as the
employee being tested. No server permission or workflow is mocked.
"""
from datetime import timedelta
import logging

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.forms import open_form


_logger = logging.getLogger(__name__)
DENIED = (AccessError, UserError, ValidationError)


@tagged('post_install', '-at_install', 'jakh', 'jakh_access_roles')
class TestGranularAccessRoles(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='roles.administrator', groups='base.group_system',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='roles.director', groups='jakh_core.group_manager', context=context)
        cls.technical = new_test_user(cls.env, login='roles.technical', groups='jakh_core.group_technical', context=context)
        cls.project, cls.excluded = cls.env['project.project'].with_user(cls.manager).create([
            {'name': 'Synthetic role assigned project', 'company_id': cls.company.id, 'privacy_visibility': 'employees'},
            {'name': 'Synthetic role excluded project', 'company_id': cls.company.id, 'privacy_visibility': 'employees'},
        ])
        cls.project._jakh_prepare_cost_centre()
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Role test WBS', 'code': 'ROLE-01',
            'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.unit = cls.env.ref('uom.product_uom_unit')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'name': 'Synthetic role ' + kind, 'code': code,
                'account_type': kind, 'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.receivable = account('ROLE901', 'asset_receivable', True)
        cls.payable = account('ROLE902', 'liability_payable', True)
        cls.income = account('ROLE903', 'income')
        cls.expense = account('ROLE904', 'expense_direct_cost')
        cls.inventory = account('ROLE905', 'asset_current')
        cls.cash = account('ROLE906', 'asset_cash')
        cls.sales = cls.env['account.journal'].create({'name': 'Role sales', 'code': 'RLS', 'type': 'sale',
            'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.purchase = cls.env['account.journal'].create({'name': 'Role purchases', 'code': 'RLP', 'type': 'purchase',
            'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        cls.bank = cls.env['account.journal'].create({'name': 'Role bank', 'code': 'RLB', 'type': 'bank',
            'company_id': cls.company.id, 'default_account_id': cls.cash.id})
        (cls.bank.inbound_payment_method_line_ids | cls.bank.outbound_payment_method_line_ids).write({'payment_account_id': cls.cash.id})
        cls.stock_journal = cls.env['account.journal'].create({'name': 'Role stock', 'code': 'RLV', 'type': 'general',
            'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': cls.stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        cls.partner = cls.env['res.partner'].create({'name': 'Synthetic role customer and supplier',
            'property_account_receivable_id': cls.receivable.id, 'property_account_payable_id': cls.payable.id})
        cls.service = cls.env['product.product'].create({'name': 'Synthetic role BOQ service', 'type': 'service',
            'uom_id': cls.unit.id, 'property_account_income_id': cls.income.id,
            'property_account_expense_id': cls.expense.id, 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        cls.cost_code = cls.env['jakh.cost.code'].with_user(cls.manager).create({'name': 'Role cost code', 'code': 'ROLE-CIV',
            'company_id': cls.company.id})
        cls.location = cls.env['jakh.project.location'].with_user(cls.manager).create({'name': 'Role building', 'code': 'ROLE-A',
            'project_id': cls.project.id, 'kind': 'building'})
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create(cls._contract_values('Activated role contract'))
        cls.contract.action_activate()
        for attr, code in [('commercial', 'quantity_surveyor'), ('reviewer', 'commercial_manager'), ('planner', 'planner'),
                           ('storekeeper', 'storekeeper'), ('document_controller', 'document_controller'),
                           ('auditor', 'auditor'), ('ap_clerk', 'ap_clerk'), ('ar_clerk', 'ar_clerk')]:
            setattr(cls, attr, cls._employee(code))

    @classmethod
    def _employee(cls, code):
        preset = cls.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        if not preset:
            raise AssertionError('Missing approved preset ' + code)
        wizard = cls.env['jakh.access.setup'].with_user(cls.administrator).create({
            'name': 'Synthetic role ' + code, 'login': 'roles.' + code, 'email': False, 'lang': 'en_US',
            'designation': 'Synthetic acceptance role', 'preset_id': preset.id,
            'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
            'project_scope': 'assigned', 'project_ids': [Command.set(cls.project.ids)],
            'reason': 'Isolated synthetic role acceptance',
        })
        wizard.action_preview(); wizard.action_apply()
        user = cls.env['res.users'].search([('login', '=', wizard.login)], limit=1)
        if not user or not user.jakh_access_managed:
            raise AssertionError('Normal access wizard did not produce the managed employee')
        return user

    @classmethod
    def _contract_values(cls, name):
        return {'name': name, 'project_id': cls.project.id, 'partner_id': cls.partner.id,
            'journal_id': cls.sales.id, 'income_account_id': cls.income.id,
            'line_ids': [Command.create({'name': 'Role measured work', 'code': 'ROLE-BOQ', 'wbs_id': cls.wbs.id,
                'uom_id': cls.unit.id, 'quantity': 10, 'unit_price': 100, 'location_id': cls.location.id})]}

    def _invoice(self, move_type='out_invoice', actor=None):
        supplier = move_type.startswith('in_')
        return self.env['account.move'].with_user(actor or self.manager).create({
            'move_type': move_type, 'partner_id': self.partner.id, 'company_id': self.company.id,
            'journal_id': (self.purchase if supplier else self.sales).id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Synthetic clerk scope', 'quantity': 1, 'price_unit': 100,
                'account_id': (self.expense if supplier else self.income).id, 'tax_ids': [Command.clear()]})],
        })

    def _payment(self, partner_type='customer'):
        incoming = partner_type == 'customer'
        lines = self.bank.inbound_payment_method_line_ids if incoming else self.bank.outbound_payment_method_line_ids
        self.assertTrue(lines, 'Native bank journal must have its normal payment method')
        return self.env['account.payment'].with_user(self.manager).create({
            'partner_id': self.partner.id, 'partner_type': partner_type,
            'payment_type': 'inbound' if incoming else 'outbound', 'amount': 25,
            'journal_id': self.bank.id, 'payment_method_line_id': lines[0].id,
        })

    def test_conditional_access_domains_validate_for_actual_managed_actor_branches(self):
        references = self.env['ir.model.data'].search([
            ('module', 'in', ['jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance']),
            ('model', '=', 'ir.access'),
        ])
        access = self.env['ir.access'].browse(references.mapped('res_id')).exists()
        self.assertTrue(access)
        for actor in (self.commercial, self.planner, self.storekeeper, self.auditor, self.ap_clerk, self.ar_clerk):
            # Native installation validates as the unmanaged installer. Re-run
            # its exact native validator as each real managed actor so active
            # conditional branches resolve against the actual model registry.
            # Only security METADATA is read with elevation here. sudo retains
            # this actual user's uid/groups/policy, and the native validator
            # skips access-operator execution. No business action uses sudo.
            validator = access.with_user(actor).sudo()
            self.assertEqual(validator.env.uid, actor.id)
            validator._check_domain()

    def test_commercial_prepares_estimate_and_draft_contract_without_finance_approval(self):
        estimate = self.env['jakh.estimate'].with_user(self.commercial).create({
            'title': 'Synthetic commercial BOQ', 'company_id': self.company.id, 'partner_id': self.partner.id,
            'line_ids': [Command.create({'code': 'ROLE-EST', 'name': 'Measured estimate', 'cost_code_id': self.cost_code.id,
                'product_id': self.service.id, 'uom_id': self.unit.id, 'quantity': 10, 'unit_cost': 80})],
        })
        estimate.action_save_version(); estimate.action_submit()
        self.assertEqual(estimate.state, 'review')
        with self.assertRaises(AccessError), self.cr.savepoint():
            estimate.action_approve()
        contract = self.env['jakh.project.contract'].with_user(self.commercial).create(self._contract_values('Commercial draft'))
        contract.line_ids.write({'quantity': 12})
        self.assertEqual(contract.line_ids.quantity, 12)
        with self.assertRaises(AccessError), self.cr.savepoint():
            contract.action_activate()
        self.assertFalse(self.commercial.has_group('account.group_account_invoice'))
        self.assertFalse(self.commercial.has_group('jakh_core.group_manager'))

    def test_commercial_certificate_and_review_stage_preserve_finance_gate(self):
        values = self._contract_values('Three-stage role contract')
        values['certificate_review_policy'] = 'technical_commercial_finance'
        contract = self.env['jakh.project.contract'].with_user(self.manager).create(values)
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.commercial).create({
            'contract_id': contract.id, 'line_ids': [Command.create({'contract_line_id': contract.line_ids.id,
                'cumulative_quantity': 2})],
        })
        certificate.action_submit()
        with self.assertRaises(AccessError), self.cr.savepoint():
            certificate.with_user(self.reviewer).action_review_approve()
        certificate.with_user(self.manager).action_review_approve()
        self.assertEqual(certificate.review_stage, 'commercial')
        certificate.with_user(self.reviewer).action_review_approve()
        self.assertEqual(certificate.review_stage, 'finance')
        with self.assertRaises(AccessError), self.cr.savepoint():
            certificate.with_user(self.reviewer).action_approve()
        self.assertEqual(certificate.state, 'submitted')

    def test_planner_submits_reconciled_forecast_and_progress_without_approval(self):
        forecast = self.env['jakh.project.forecast'].with_user(self.planner).create({
            'wbs_id': self.wbs.id, 'forecast_final_cost': 900, 'remaining_uncommitted_cost': 900,
            'basis': 'Synthetic remaining scope with no committed or posted cost',
        })
        forecast.action_submit()
        self.assertEqual(forecast.state, 'submitted')
        with self.assertRaises(AccessError), self.cr.savepoint():
            forecast.action_approve()
        progress = self.env['jakh.project.schedule.progress'].with_user(self.planner).create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'source_system': 'verified',
            'external_id': 'roles-progress-1', 'source_reference': 'Synthetic reviewed site status',
            'planned_value': 100, 'earned_value': 80, 'progress_percent': 8,
        })
        progress.action_submit()
        with self.assertRaises(AccessError), self.cr.savepoint():
            progress.action_accept()
        report = self.env['jakh.project.control.report'].with_user(self.planner).create({'project_id': self.project.id})
        report.action_generate()
        self.assertTrue(report.line_ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.project.threshold.policy'].with_user(self.planner).create({
                'name': 'Unauthorized unrelated policy', 'project_id': self.project.id,
                'metric': 'commitment_percent', 'threshold': 80, 'owner_id': self.planner.id,
            })
        policy = self.env['jakh.project.threshold.policy'].with_user(self.manager).create({
            'name': 'Existing finance-owned threshold', 'project_id': self.project.id,
            'metric': 'commitment_percent', 'threshold': 80, 'owner_id': self.manager.id,
        })
        for actor in (self.planner, self.commercial):
            with self.assertRaises(AccessError), self.cr.savepoint():
                policy.with_user(actor).write({'threshold': 90})
            # Legacy Financial ACL has CRUD and unlink has no role gate; this
            # verifies the managed global cap itself, not only require_role.
            with self.assertRaises(AccessError), self.cr.savepoint():
                policy.with_user(actor).unlink()

    def test_document_controller_submits_real_attachment_but_cannot_self_approve(self):
        doc = self.env['jakh.document'].with_user(self.document_controller).create({
            'name': 'Synthetic controlled drawing', 'code': 'ROLE-DOC', 'project_id': self.project.id,
        })
        revision = self.env['jakh.document.revision'].with_user(self.document_controller).create({
            'name': 'A', 'document_id': doc.id, 'summary': 'Synthetic issue for independent review',
            'reviewer_id': self.manager.id, 'due_date': fields.Date.today(),
        })
        self.env['ir.attachment'].with_user(self.document_controller).create({'name': 'Synthetic drawing.txt',
            'raw': b'Synthetic drawing for isolated access acceptance', 'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit()
        self.assertEqual(revision.state, 'submitted')
        with self.assertRaises(DENIED), self.cr.savepoint():
            revision.action_approve()
        revision.with_user(self.manager).action_approve()
        self.assertEqual(revision.state, 'approved')
        self.assertFalse(self.document_controller.has_group('jakh_core.group_quality'))

    def _material_demand(self, excluded=False):
        project, wbs, contract, location = self.project, self.wbs, self.contract, self.location
        if excluded:
            project = self.excluded
            wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Excluded material WBS',
                'code': 'ROLE-X', 'project_id': project.id, 'budget_amount': 1000})
            wbs.action_release()
            location = self.env['jakh.project.location'].with_user(self.manager).create({'name': 'Excluded building',
                'code': 'ROLE-X', 'project_id': project.id, 'kind': 'building'})
            values = self._contract_values('Excluded material contract')
            values['project_id'] = project.id
            values['line_ids'][0][2].update(wbs_id=wbs.id, location_id=location.id)
            contract = self.env['jakh.project.contract'].with_user(self.manager).create(values)
            contract.action_activate()
        category = self.env['product.category'].create({'name': 'Synthetic role perpetual category',
            'property_valuation': 'real_time', 'property_cost_method': 'standard',
            'property_stock_valuation_account_id': self.inventory.id,
            'property_account_expense_categ_id': self.expense.id})
        product = self.env['product.product'].create({'name': 'Synthetic role stock material', 'type': 'consu',
            'is_storable': True, 'standard_price': 10, 'categ_id': category.id, 'supplier_taxes_id': [Command.clear()]})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        warehouse.int_type_id.write({'active': True})
        consumption = self.env['stock.location'].create({'name': 'Synthetic role consumption', 'usage': 'inventory',
            'company_id': self.company.id, 'valuation_account_id': self.expense.id})
        # Initial synthetic stock is fixture data; the tested issue is ordinary
        # storekeeper execution through the real approved-demand action.
        self.env['stock.quant']._update_available_quantity(product, warehouse.lot_stock_id, 5)
        demand = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'Synthetic role site demand', 'project_id': project.id, 'wbs_id': wbs.id,
            'contract_line_id': contract.line_ids.id, 'location_id': location.id,
            'product_id': product.id, 'quantity': 5, 'source_location_id': warehouse.lot_stock_id.id,
            'consumption_location_id': consumption.id, 'reason': 'Synthetic authorized measured work',
        })
        demand.action_submit()
        return demand

    def test_storekeeper_completes_approved_stock_issue_without_purchase_or_approval(self):
        demand = self._material_demand()
        with self.assertRaises(AccessError), self.cr.savepoint():
            demand.with_user(self.storekeeper).action_approve()
        demand.action_approve()
        actor_demand = demand.with_user(self.storekeeper)
        try:
            action = actor_demand.action_prepare_issue()
        except AccessError:
            # Diagnostic only: inspect failed rule NAMES on this synthetic
            # fixture, then re-raise. No elevated business action is retried.
            moves = self.env['stock.move'].search([('jakh_material_request_id', '=', demand.id)])
            failures = self.env['ir.access'].with_user(self.storekeeper)._get_failed_accesses(
                moves.with_user(self.storekeeper), 'create')
            _logger.error('Synthetic storekeeper move CREATE failed rules: %s', failures.mapped('name'))
            raise
        picking = self.env['stock.picking'].with_user(self.storekeeper).browse(action['res_id'])
        picking.move_ids.write({'quantity': 5, 'picked': True})
        picking.button_validate()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(picking.move_ids.date, picking.date_done)
        done_date = picking.date_done
        for action in (lambda: picking.move_ids.write({'date': done_date + timedelta(days=1)}),
                       lambda: picking.write({'date_done': done_date + timedelta(days=1)}),
                       lambda: picking.move_ids.with_context(_jakh_material_finish_date=True).write({'date': done_date}),
                       lambda: picking._action_done()):
            with self.assertRaises(AccessError), self.cr.savepoint():
                action()
        self.assertEqual(picking.date_done, done_date)
        self.assertEqual(picking.move_ids.date, done_date)
        self.assertEqual(demand.state, 'done')
        self.assertFalse(self.storekeeper.has_group('purchase.group_purchase_user'))
        self.assertFalse(self.storekeeper.has_group('jakh_core.group_financial'))
        context = actor_demand.action_prepare_return()['context']
        returned = self.env['jakh.material.return'].with_user(self.storekeeper).with_context(context).create({
            'name': 'Synthetic authorized site return', 'quantity': 2, 'reason': 'Unused measured materials',
        })
        evidence = self.env['ir.attachment'].with_user(self.storekeeper).create({
            'name': 'Synthetic return evidence.txt', 'raw': b'Synthetic private return evidence',
            'res_model': returned._name, 'res_id': returned.id,
        })
        returned.write({'evidence_attachment_ids': [Command.set(evidence.ids)]})
        returned.action_submit()
        with self.assertRaises(AccessError), self.cr.savepoint():
            returned.action_approve()
        returned.with_user(self.manager).action_approve()
        return_picking = self.env['stock.picking'].with_user(self.storekeeper).browse(
            returned.action_prepare_picking()['res_id'])
        return_picking.move_ids.write({'quantity': 2, 'picked': True})
        return_picking.button_validate()
        self.assertEqual(return_picking.state, 'done')
        self.assertEqual(returned.state, 'done')
        self.assertEqual(demand.issued_quantity, 3)
        self.assertEqual(demand.remaining_quantity, 2)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['purchase.order'].with_user(self.storekeeper).create({'partner_id': self.partner.id})

    def test_stock_scope_denies_excluded_project_moves_and_preserves_unlinked_native_transfer(self):
        demand = self._material_demand(excluded=True)
        demand.action_approve()
        foreign = self.env['stock.picking'].with_user(self.manager).browse(demand.action_prepare_issue()['res_id'])
        moves = foreign.move_ids
        self.assertTrue(moves)
        for records in (foreign, moves):
            with self.assertRaises(AccessError), self.cr.savepoint():
                records.with_user(self.storekeeper).read(['state'])
        self.assertFalse(self.env['stock.move'].with_user(self.storekeeper).search([('id', 'in', moves.ids)]))
        self.assertFalse(self.env['stock.move.line'].with_user(self.storekeeper).search([('move_id', 'in', moves.ids)]))
        # Native same-company work without a JAKH link retains stock-user CRUD.
        native = self.env['stock.picking'].with_user(self.storekeeper).create({
            'picking_type_id': foreign.picking_type_id.id, 'company_id': self.company.id,
            'location_id': foreign.location_id.id, 'location_dest_id': foreign.location_dest_id.id,
            'move_ids': [Command.create({'product_id': moves.product_id.id, 'product_uom_qty': 1,
                'uom_id': moves.product_id.uom_id.id, 'location_id': foreign.location_id.id,
                'location_dest_id': foreign.location_dest_id.id, 'company_id': self.company.id})],
        })
        self.assertEqual(native.company_id, self.company)
        self.assertTrue(native.move_ids.read(['state', 'product_uom_qty']))

    def test_mixed_receipt_rejects_any_excluded_purchase_project_source(self):
        foreign_demand = self._material_demand(excluded=True)
        product = foreign_demand.product_id

        def order(project, wbs, label):
            request = self.env['jakh.purchase.request'].with_user(self.manager).create({
                'name': label, 'project_id': project.id, 'wbs_id': wbs.id,
                'material_plan_reference': 'Synthetic approved delivery plan', 'supplier_id': self.partner.id,
                'line_ids': [Command.create({'name': product.name, 'product_id': product.id,
                    'quantity': 1, 'uom_id': product.uom_id.id})],
            })
            self.env['jakh.purchase.request.cost'].with_user(self.manager).create({
                'line_id': request.line_ids.id, 'unit_price': 10,
            })
            request.action_submit(); request.action_approve(); request.action_release()
            purchase = request.purchase_order_id
            purchase.button_confirm()
            return purchase

        allowed = order(self.project, self.wbs, 'Synthetic selected-project order')
        excluded = order(self.excluded, foreign_demand.wbs_id, 'Synthetic excluded-project order')
        picking = allowed.picking_ids
        self.assertEqual(len(picking), 1)
        self.assertTrue(picking.with_user(self.storekeeper).read(['state']))
        with self.assertRaises(AccessError), self.cr.savepoint():
            excluded.picking_ids.with_user(self.storekeeper).read(['state'])
        # A normal stock manager can consolidate open same-vendor/company
        # receipt moves. The employee must not see a mixed project's parent.
        excluded.picking_ids.move_ids.write({'picking_id': picking.id})
        self.assertEqual(len(picking.move_ids), 2)
        with self.assertRaises(AccessError), self.cr.savepoint():
            picking.with_user(self.storekeeper).read(['state'])
        self.assertFalse(self.env['stock.move'].with_user(self.storekeeper).search([
            ('picking_id', '=', picking.id),
        ]))

    def test_clerks_create_and_render_own_draft_but_cannot_post_or_inject_posted_defaults(self):
        for actor, kind, opposite in [(self.ap_clerk, 'in_invoice', 'out_invoice'),
                                       (self.ar_clerk, 'out_invoice', 'in_invoice')]:
            with self.subTest(actor=actor.login):
                move = self._invoice(kind, actor)
                self.assertEqual(move.read(['state', 'payment_state', 'amount_residual'])[0]['state'], 'draft')
                move.invoice_line_ids.write({'price_unit': 90})
                for action in (lambda: move.action_post(), lambda: move._post(), lambda: move.write({'state': 'posted'}),
                               lambda: self._invoice(opposite, actor),
                               lambda: self.env['account.move'].with_user(actor).with_context(default_state='posted',
                                   default_move_type=kind).create({'partner_id': self.partner.id})):
                    with self.assertRaises(DENIED), self.cr.savepoint():
                        action()
                self.assertEqual(move.state, 'draft')
                self.assertFalse(actor.has_group('account.group_account_user'))
                self.assertFalse(actor.has_group('account.group_account_manager'))

    def test_clerk_analysis_payments_and_mixed_objects_are_separated(self):
        invoices = self._invoice('out_invoice') | self._invoice('in_invoice')
        invoices.action_post()
        customer_payment, supplier_payment = self._payment('customer'), self._payment('supplier')
        for actor, own, opposite, payment, excluded in [
                (self.ap_clerk, 'in_invoice', 'out_invoice', supplier_payment, customer_payment),
                (self.ar_clerk, 'out_invoice', 'in_invoice', customer_payment, supplier_payment)]:
            with self.subTest(actor=actor.login):
                own_invoice = invoices.filtered(lambda row: row.move_type == own).with_user(actor)
                own_invoice.read(['state', 'payment_state', 'amount_residual'])
                report = self.env['account.invoice.report'].with_user(actor)
                self.assertTrue(report.search([('move_id', '=', own_invoice.id)]))
                self.assertFalse(report.search([('move_id', 'in', invoices.ids), ('move_type', '=', opposite)]))
                self.assertEqual(payment.with_user(actor).read(['partner_type'])[0]['partner_type'], payment.partner_type)
                with self.assertRaises(AccessError), self.cr.savepoint():
                    excluded.with_user(actor).read(['amount'])
                for model in ('account.partial.reconcile', 'account.full.reconcile', 'account.bank.statement', 'account.bank.statement.line'):
                    self.assertFalse(self.env[model].with_user(actor).search([]), model)
                for action in (lambda: payment.with_user(actor).write({'amount': 26}),
                               lambda: payment.with_user(actor).action_post(),
                               lambda: self.env['account.payment'].with_user(actor).create({'amount': 25})):
                    with self.assertRaises(DENIED), self.cr.savepoint():
                        action()
        # Existing ordinary Finance/Director posting remains functional.
        self.assertEqual(set(invoices.mapped('state')), {'posted'})

    def test_clerks_read_own_reconciled_invoice_status_without_mixed_reconciliation_access(self):
        for actor, kind in [(self.ap_clerk, 'in_invoice'), (self.ar_clerk, 'out_invoice')]:
            invoice = self._invoice(kind)
            invoice.action_post()
            methods = self.bank.outbound_payment_method_line_ids if kind == 'in_invoice' else self.bank.inbound_payment_method_line_ids
            register = self.env['account.payment.register'].with_user(self.manager).with_context(
                active_model='account.move', active_ids=invoice.ids).create({
                    'journal_id': self.bank.id, 'payment_method_line_id': methods[0].id,
                    'payment_date': fields.Date.today(), 'amount': 100,
                })
            register.action_create_payments()
            row = invoice.with_user(actor).read([
                'state', 'payment_state', 'amount_residual', 'invoice_payments_widget',
            ])[0]
            self.assertEqual(row['state'], 'posted')
            self.assertEqual(row['amount_residual'], 0)
            self.assertTrue(row['invoice_payments_widget']['content'])
            self.assertFalse(self.env['account.partial.reconcile'].with_user(actor).search([]))
            self.assertFalse(self.env['account.full.reconcile'].with_user(actor).search([]))

    def test_clerk_native_configuration_mutations_are_denied(self):
        method = self.bank.inbound_payment_method_line_ids[0]
        for actor in (self.ap_clerk, self.ar_clerk):
            with self.subTest(actor=actor.login):
                for record, vals in [(method, {'name': 'Unauthorized clerk method edit'}),
                                     (method.payment_method_id, {'name': 'Unauthorized global method edit'})]:
                    with self.assertRaises(AccessError), self.cr.savepoint():
                        record.with_user(actor).write(vals)
                with self.assertRaises(AccessError), self.cr.savepoint():
                    self.env['account.cash.rounding'].with_user(actor).create({'name': 'Unauthorized rounding', 'rounding': 1})
                with self.assertRaises(AccessError), self.cr.savepoint():
                    self.env['account.reconcile.model'].with_user(actor).create({'name': 'Unauthorized reconcile policy'})

    def test_auditor_project_children_are_readonly_and_project_scoped(self):
        milestones = self.env['project.milestone'].with_user(self.manager).create([
            {'name': 'Assigned milestone', 'project_id': self.project.id},
            {'name': 'Excluded milestone', 'project_id': self.excluded.id},
        ])
        updates = self.env['project.update'].with_user(self.manager).create([
            {'name': 'Assigned update', 'project_id': self.project.id, 'status': 'on_track'},
            {'name': 'Excluded update', 'project_id': self.excluded.id, 'status': 'on_track'},
        ])
        leave = self.env['resource.calendar.leaves'].create({'name': 'Synthetic shared work calendar leave',
            'calendar_id': self.company.resource_calendar_id.id, 'date_from': fields.Datetime.now(),
            'date_to': fields.Datetime.now() + timedelta(hours=1)})
        for model, rows in [('project.milestone', milestones), ('project.update', updates)]:
            visible = self.env[model].with_user(self.auditor).search([('id', 'in', rows.ids)])
            self.assertEqual(visible.ids, rows[:1].ids)
            with self.assertRaises(AccessError), self.cr.savepoint():
                visible.write({'name': 'Unauthorized auditor edit'})
            with self.assertRaises(AccessError), self.cr.savepoint():
                visible.unlink()
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.env[model].with_user(self.auditor).create({'name': 'Unauthorized child', 'project_id': self.project.id,
                    **({'status': 'on_track'} if model == 'project.update' else {})})
        with self.assertRaises(AccessError), self.cr.savepoint():
            leave.with_user(self.auditor).write({'name': 'Unauthorized calendar edit'})
        report = self.env['jakh.project.control.report'].with_user(self.auditor).create({'project_id': self.project.id})
        report.action_generate()
        self.assertTrue(report.line_ids, 'Read-only business access still permits private report output')

    def test_forms_open_for_readers_who_may_not_open_what_they_count(self):
        """A form that counts documents its reader may not open still opens, and counts only what the reader may open."""
        finance, tendering = self._employee('cfo'), self._employee('tendering_manager')
        order, measured = self.env['sale.order'].create([{'partner_id': self.partner.id, 'company_id': self.company.id,
            'user_id': tendering.id, 'project_id': project.id, 'order_line': [Command.create({
                'product_id': self.service.id, 'product_uom_qty': 1, 'price_unit': 100})]} for project in (self.excluded, self.project)])
        order.action_confirm()
        order.order_line.qty_delivered = 1
        invoice = order._create_invoices()
        self.env['jakh.project.contract'].with_user(self.manager).create({**self._contract_values('Measured order'), 'sale_order_id': measured.id})
        self.assertFalse(self.env['jakh.contract.cash.document'].with_user(tendering).has_access('read'))
        self.assertEqual(open_form(measured, tendering)['jakh_process_contract_count'], 1)
        # Finance reads the invoice; the storekeeper reads the order without it.
        director = open_form(order, self.manager)
        self.assertEqual((director['invoice_count'], director['project_count']), (1, 1))
        self.assertFalse(invoice.with_user(self.storekeeper).has_access('read'))
        self.assertEqual(open_form(order, self.storekeeper)['invoice_count'], 0)
        with self.assertRaises(AccessError), self.cr.savepoint():
            order.with_user(self.storekeeper)._action_cancel()
        self.assertEqual((order.state, invoice.state), ('sale', 'draft'))

        for clerk, partner_type in ((self.ap_clerk, 'supplier'), (self.ar_clerk, 'customer')):
            payment = self._payment(partner_type)
            payment.action_post()
            self.assertEqual(open_form(payment, clerk)['amount'], 25)

        product = self.env['product.product'].create({'name': 'Role lot item', 'is_storable': True, 'tracking': 'lot'})
        lot = self.env['stock.lot'].create({'name': 'ROLE-LOT', 'product_id': product.id, 'company_id': self.company.id})
        self.assertFalse(self.env['stock.move'].with_user(self.planner).has_access('read'))
        self.assertEqual(open_form(lot, self.planner)['purchase_order_count'], 0)

        # The balance of an account is the ledger's: whoever may not read journal items opens the account without it.
        self.assertNotIn('current_balance', open_form(self.income, self.commercial))
        self.assertIn('current_balance', open_form(self.income, finance))

    def test_a_planner_sees_the_revised_value_and_an_engineer_the_number_of_variations(self):
        event = self.env['jakh.change.event'].with_user(self.manager).create({'title': 'Role change', 'description': 'Instructed on site', 'project_id': self.project.id})
        variation = self.env['jakh.project.variation'].with_user(self.manager).create({'name': 'Role variation',
            'contract_id': self.contract.id, 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'variation_type': 'owner',
            'description': 'Instructed on site', 'quantity': 1, 'uom_id': self.unit.id, 'unit_price': 250, 'change_event_id': event.id})
        self.env.cr.execute("UPDATE jakh_project_variation SET state = 'approved' WHERE id = %s", [variation.id])
        contract = open_form(self.contract, self.planner)
        self.assertEqual((contract['original_contract_value'], contract['current_contract_value']), (1000, 1250))
        self.assertEqual(open_form(event, self._employee('site_engineer'))['variation_count'], 1)
