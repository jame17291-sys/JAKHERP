"""Phone site entry: site receipts, snags and diary photos; fresh synthetic DB only."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from . import test_access_roles as roles

PNG = bytes.fromhex(
    '89504e470d0a1a0a0000000d4948445200000001000000010806000000'
    '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082')
DENIED = (AccessError, UserError, ValidationError)


@tagged('post_install', '-at_install', 'jakh')
class TestSiteEntry(TransactionCase):
    """A synthetic project with a released WBS, an active contract and people from the real presets."""

    # The same helpers the role tests use (class methods, rebound to this class).
    _employee = roles.TestGranularAccessRoles.__dict__['_employee']
    _contract_values = roles.TestGranularAccessRoles.__dict__['_contract_values']

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='site.administrator', groups='base.group_system',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='site.director', groups='jakh_core.group_manager', context=context)
        cls.project = cls.env['project.project'].with_user(cls.manager).create(
            {'name': 'Synthetic site entry project', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        cls.project._jakh_prepare_cost_centre()
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Site entry WBS', 'code': 'SITE-01',
            'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.unit = cls.env.ref('uom.product_uom_unit')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'name': 'Synthetic site ' + kind, 'code': code,
                'account_type': kind, 'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.receivable = account('SITE901', 'asset_receivable', True)
        cls.payable = account('SITE902', 'liability_payable', True)
        cls.income = account('SITE903', 'income')
        cls.expense = account('SITE904', 'expense_direct_cost')
        cls.inventory = account('SITE905', 'asset_current')
        cls.sales = cls.env['account.journal'].create({'name': 'Site sales', 'code': 'STS', 'type': 'sale',
            'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.env['account.journal'].create({'name': 'Site purchases', 'code': 'STP', 'type': 'purchase',
            'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        stock_journal = cls.env['account.journal'].create({'name': 'Site stock', 'code': 'STV', 'type': 'general',
            'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        cls.partner = cls.env['res.partner'].create({'name': 'Synthetic site supplier and subcontractor',
            'property_account_receivable_id': cls.receivable.id, 'property_account_payable_id': cls.payable.id})
        cls.location = cls.env['jakh.project.location'].with_user(cls.manager).create({'name': 'Site building', 'code': 'SITE-A',
            'project_id': cls.project.id, 'kind': 'building'})
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create(cls._contract_values('Site entry contract'))
        cls.contract.action_activate()
        cls.storekeeper = cls._employee('storekeeper')
        cls.engineer = cls._employee('site_engineer')
        cls.quality = cls._employee('quality_hse')

    def photo(self, user, model, record):
        attachment = self.env['ir.attachment'].with_user(user).create({
            'name': 'site-photo.png', 'raw': PNG, 'mimetype': 'image/png', 'res_model': model, 'res_id': record.id})
        self.assertEqual(bytes(attachment.raw), PNG)
        return attachment

    def released_order(self, quantity=4):
        category = self.env['product.category'].create({'name': 'Synthetic site receipt category',
            'property_valuation': 'real_time', 'property_cost_method': 'standard',
            'property_stock_valuation_account_id': self.inventory.id, 'property_account_expense_categ_id': self.expense.id})
        product = self.env['product.product'].create({'name': 'Synthetic site receipt material', 'type': 'consu',
            'is_storable': True, 'standard_price': 10, 'categ_id': category.id, 'supplier_taxes_id': [Command.clear()]})
        request = self.env['jakh.purchase.request'].with_user(self.manager).create({
            'name': 'Synthetic site delivery', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'material_plan_reference': 'Synthetic delivery plan', 'supplier_id': self.partner.id,
            'line_ids': [Command.create({'name': product.name, 'product_id': product.id, 'quantity': quantity,
                                         'uom_id': product.uom_id.id})]})
        self.env['jakh.purchase.request.cost'].with_user(self.manager).create({'line_id': request.line_ids.id, 'unit_price': 10})
        request.action_submit(); request.action_approve(); request.action_release()
        request.purchase_order_id.button_confirm()
        return request

    def test_site_engineer_confirms_delivery_and_stores_receive_it(self):
        request = self.released_order()
        picking = request.purchase_order_id.picking_ids
        receipt = self.env['jakh.site.receipt'].with_user(self.engineer).create({'request_id': request.id})
        self.assertEqual((receipt.state, receipt.line_ids.expected_qty, receipt.order_reference),
                         ('draft', 4.0, request.purchase_order_id.name))
        self.assertTrue(receipt.name.startswith('SR/'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            picking.with_user(self.engineer).read(['state'])  # no stock rights needed on site
        with self.assertRaises(ValidationError), self.cr.savepoint():
            receipt.action_submit()  # no delivery-note photo yet
        photo = self.photo(self.engineer, 'jakh.site.receipt', receipt)
        receipt.write({'photo_ids': [Command.link(photo.id)], 'delivery_note_ref': 'DN-7781'})
        receipt.line_ids.write({'received_qty': 5})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            receipt.action_submit()  # more than ordered
        receipt.line_ids.write({'received_qty': 3})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            receipt.action_submit()  # short delivery with no reason (finding 22)
        receipt.write({'notes': 'One bundle short; supplier to deliver it next week.'})
        receipt.action_submit()
        self.assertTrue(any(('نقص في التوريد' if self.env.lang == 'ar_001' else 'Short delivery') in (message.body or '') for message in receipt.message_ids))
        self.assertEqual(receipt.state, 'submitted')
        with self.assertRaises(DENIED), self.cr.savepoint():
            photo.with_user(self.engineer).unlink()  # submitted evidence is locked
        with self.assertRaises(DENIED), self.cr.savepoint():
            receipt.line_ids.write({'received_qty': 4})
        with self.assertRaises(AccessError), self.cr.savepoint():
            receipt.action_validate()  # the engineer cannot receive into stock
        receipt.with_user(self.storekeeper).action_validate()
        self.assertEqual(receipt.state, 'validated')
        self.assertEqual(picking.state, 'done')
        self.assertEqual(sum(picking.move_ids.mapped('quantity')), 3)
        backorder = request.purchase_order_id.picking_ids - picking
        self.assertEqual((backorder.state != 'done', sum(backorder.move_ids.mapped('product_uom_qty'))), (True, 1))
        events = self.env['jakh.audit.event'].search([('resource_model', '=', 'jakh.site.receipt'), ('resource_id', '=', receipt.id)])
        self.assertEqual(set(events.mapped('operation')), {'site_receipt.submitted', 'site_receipt.validated'})

    def test_receipt_validation_survives_a_clock_tick(self):
        """Native Validate reads the clock twice; a second boundary in between must not block it."""
        request = self.released_order(quantity=2)
        receipt = self.env['jakh.site.receipt'].with_user(self.engineer).create({'request_id': request.id})
        receipt.write({'photo_ids': [Command.link(self.photo(self.engineer, 'jakh.site.receipt', receipt).id)],
                       'delivery_note_ref': 'DN-7783'})
        receipt.action_submit()
        start, ticks = fields.Datetime.now(), iter(range(10000))
        with patch.object(fields.Datetime, 'now', side_effect=lambda *args: start + timedelta(seconds=next(ticks))):
            receipt.with_user(self.storekeeper).action_validate()
        self.assertEqual(request.purchase_order_id.picking_ids.state, 'done')

    def test_stores_return_a_receipt_to_site(self):
        request = self.released_order()
        receipt = self.env['jakh.site.receipt'].with_user(self.engineer).create({'request_id': request.id})
        receipt.write({'photo_ids': [Command.link(self.photo(self.engineer, 'jakh.site.receipt', receipt).id)],
                       'delivery_note_ref': 'DN-7782'})
        receipt.action_submit()
        receipt.with_user(self.storekeeper).action_return_to_site()
        self.assertEqual(receipt.state, 'draft')
        self.assertEqual(request.purchase_order_id.picking_ids.state, 'assigned', 'nothing moved in stock')

    def test_snag_needs_an_after_photo_and_a_boq_item_of_the_project(self):
        line = self.contract.line_ids
        snag = self.env['jakh.assurance.case'].with_user(self.engineer).create({
            'name': 'Cracked tile at lobby', 'kind': 'snag', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'contract_line_id': line.id, 'location_id': self.location.id, 'responsible_partner_id': self.partner.id,
            'due_date': fields.Date.today(), 'description': '<p>Tile cracked near the lift</p>'})
        snag.write({'photo_before_ids': [Command.link(self.photo(self.engineer, 'jakh.assurance.case', snag).id)]})
        snag.action_submit()
        snag.with_user(self.quality).action_start()
        snag.write({'resolution': '<p>Tile replaced</p>'})
        snag.action_resolve()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            snag.with_user(self.quality).action_close()
        snag.write({'photo_after_ids': [Command.link(self.photo(self.engineer, 'jakh.assurance.case', snag).id)]})
        snag.with_user(self.quality).action_close()
        self.assertEqual(snag.state, 'closed')
        other = self.env['jakh.project.contract'].with_user(self.manager).search([('project_id', '!=', self.project.id)], limit=1)
        if other:
            with self.assertRaises(DENIED), self.cr.savepoint():
                self.env['jakh.assurance.case'].with_user(self.engineer).create({
                    'name': 'Wrong project item', 'kind': 'snag', 'project_id': self.project.id,
                    'contract_line_id': other.line_ids[:1].id, 'due_date': fields.Date.today(), 'description': '<p>x</p>'})

    def test_diary_photos_are_locked_once_submitted(self):
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': self.project.id, 'date': fields.Date.today(), 'work_done': 'Blockwork level 2',
            'manpower_line_ids': [Command.create({'trade': 'Masons', 'count': 6, 'hours': 8})]})
        photo = self.photo(self.engineer, 'jakh.site.diary', diary)
        diary.write({'photo_ids': [Command.link(photo.id)]})
        diary.action_submit()
        with self.assertRaises(DENIED), self.cr.savepoint():
            photo.with_user(self.engineer).unlink()

    def drawing_revision(self, document, name, lines):
        revision = self.env['jakh.document.revision'].with_user(self.manager).create({
            'document_id': document.id, 'name': name, 'summary': 'Beam detail', 'reviewer_id': self.quality.id,
            'due_date': fields.Date.today(), 'issued_for_construction': True,
            'contract_line_ids': [Command.set(lines.ids)]})
        self.env['ir.attachment'].with_user(self.manager).create({
            'name': 'beam-detail-%s.pdf' % name, 'raw': b'%PDF-1.4 synthetic', 'mimetype': 'application/pdf',
            'res_model': 'jakh.document.revision', 'res_id': revision.id})
        revision.action_submit()
        revision.with_user(self.quality).action_approve()
        return revision

    def test_a_quality_officer_writes_an_inspection_plan(self):
        """Full test, no. 106: saving its first revision asked for the right to read the priced contract items."""
        from odoo.tests import Form
        Document = self.env['jakh.document'].with_user(self.quality).with_context(default_kind='itp', default_project_id=self.project.id)
        with Form(Document) as form:
            form.name = 'Blockwork plan'
            form.code = 'ITP-07'
        document = form.record
        Revision = self.env['jakh.document.revision'].with_user(self.quality).with_context(default_document_id=document.id)
        with Form(Revision) as form:
            self.assertNotIn('contract_line_ids', form._view['fields'], 'they may not read the contract items, so no box asks for them')
            form.name = '0'
            form.summary = 'First issue'
            form.reviewer_id = self.manager
            form.due_date = fields.Date.today()
        revision = form.record
        self.assertEqual((revision.state, revision.document_id), ('draft', document))
        # The people who do tag items still see the box and what was tagged.
        revision.with_user(self.manager).contract_line_ids = self.contract.line_ids
        self.assertEqual(revision.with_user(self.manager).contract_line_ids, self.contract.line_ids)
        with Form(revision.with_user(self.quality)) as form:
            form.summary = 'First issue, checked'
        self.assertEqual(revision.with_user(self.manager).contract_line_ids, self.contract.line_ids)

    def test_drawing_revisions_tagged_to_boq_items_show_current_and_superseded(self):
        line = self.contract.line_ids
        document = self.env['jakh.document'].with_user(self.manager).create({
            'name': 'Beam details', 'code': 'S-301', 'project_id': self.project.id, 'kind': 'drawing'})
        self.assertEqual(line.drawing_status, 'none')
        first = self.drawing_revision(document, 'A', line)
        self.assertEqual((first.register_status, line.drawing_status, document.current_revision_id), ('current', 'current', first))
        viewer = first.action_view_drawing()
        self.assertEqual((viewer['type'], viewer['target']), ('ir.actions.act_url', 'new'))
        second = self.drawing_revision(document, 'B', self.env['jakh.project.contract.line'])
        self.assertEqual((first.register_status, second.register_status, document.current_revision_id),
                         ('superseded', 'current', second))
        line.invalidate_recordset(['drawing_status'])
        self.assertEqual(line.drawing_status, 'superseded', 'the item is only covered by an outdated sheet')
        with self.assertRaises(DENIED), self.cr.savepoint():
            first.write({'contract_line_ids': [Command.clear()]})  # tags lock with the revision
        self.assertIn(first, self.env['jakh.document.revision'].search(line.action_open_drawings()['domain']))
