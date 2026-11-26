"""Real authenticated portal users in the isolated synthetic DB, never View as/admin sessions."""
from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval
from ..models.external_scope import invoice_ids
from ..models.supplier import payment_label
from .common import PortalCase, PDF
from .construction_pdf import assert_construction_pdf


@tagged('post_install', '-at_install', 'jakh')
class TestExternalWorkflows(PortalCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.supplier_user = cls.user('external.supplier', 'base.group_portal', cls.vendor)
        cls.supplier_party = cls.appoint(cls.project, cls.vendor, 'supplier')
        cls.supplier_member = cls.grant(cls.supplier_party, cls.supplier_user)
        cls.rfq = cls.env['purchase.order'].with_user(cls.manager).create({
            'partner_id': cls.vendor.id, 'company_id': cls.company.id, 'jakh_portal_project_id': cls.project.id,
            'order_line': [Command.create({'product_id': cls.service.id, 'name': 'Window installation supply',
                'product_qty': 2, 'price_unit': 20, 'uom_id': cls.service.uom_id.id, 'date_planned': fields.Datetime.now()})]})
        cls.foreign_rfq = cls.env['purchase.order'].sudo().with_company(cls.foreign_company).create({
            'partner_id': cls.vendor.id, 'company_id': cls.foreign_company.id, 'jakh_portal_project_id': cls.foreign_project.id})
        cls.unrelated_rfq = cls.env['purchase.order'].with_user(cls.manager).create({
            'partner_id': cls.vendor.id, 'company_id': cls.company.id, 'jakh_portal_project_id': cls.other_project.id,
            'order_line': [Command.create({'product_id': cls.service.id, 'name': 'OTHER-PROJECT-SECRET',
                'product_qty': 1, 'price_unit': 99, 'uom_id': cls.service.uom_id.id, 'date_planned': fields.Datetime.now()})]})

    def quote(self, reference='Q-001', **extra):
        line = self.rfq.order_line
        values = {'kind': 'quote', 'reference': reference, 'valid_until': str(fields.Date.today() + timedelta(days=30)),
                  'quantity_%s' % line.id: '2', 'price_%s' % line.id: '22', 'available_%s' % line.id: '1',
                  'delivery_%s' % line.id: str(fields.Date.today() + timedelta(days=10)), 'comment': 'Balance delivered next week.'}
        values.update(extra)
        return self.post('/my/jakh/supply/%s/submit' % self.rfq.id, values)

    def test_supplier_quote_availability_review_correction_and_message(self):
        self.login(self.supplier_user)
        home = self.url_open('/my/jakh/supply')
        self.assertEqual(home.status_code, 200)
        self.assertIn(self.rfq.name, home.text)
        self.assertNotIn(self.unrelated_rfq.name, home.text)
        self.assertEqual(self.url_open('/my/jakh/supply/%s' % self.unrelated_rfq.id).status_code, 404)
        self.assertEqual(self.url_open('/my/jakh/supply/%s' % self.foreign_rfq.id).status_code, 404)
        self.assertNotEqual(self.url_open('/my/purchase/%s?access_token=%s' % (self.foreign_rfq.id, self.foreign_rfq._portal_ensure_token()), allow_redirects=False).status_code, 200)
        page = self.url_open('/my/jakh/supply/%s' % self.rfq.id)
        self.assertEqual(page.status_code, 200)
        self.quote()
        record = self.env['jakh.supplier.submission'].search([('order_id', '=', self.rfq.id)])
        self.assertEqual((len(record), record.kind, record.line_ids.available, record.line_ids.price), (1, 'quote', 1, 22))
        self.assertEqual(self.rfq.order_line.price_unit, 20, 'supplier cannot overwrite RFQ')
        with self.assertRaises(AccessError):
            record.with_user(self.supplier_user).action_accept()
        record.with_user(self.manager).write({'review_note': 'Confirm delivery and revise the price.'})
        record.with_user(self.manager).action_reject()
        from lxml import html
        page = html.fromstring(self.url_open('/my/jakh/supply/%s' % self.rfq.id).text)
        self.assertEqual(page.xpath('//select[@name="previous_id"]/option[@value="%s"]/@data-kind' % record.id), ['quote'])
        self.quote('Q-002', previous_id=str(record.id))
        follow = self.env['jakh.supplier.submission'].search([('previous_id', '=', record.id)])
        self.assertEqual(len(follow), 1)
        page = html.fromstring(self.url_open('/my/jakh/supply/%s' % self.rfq.id).text)
        self.assertFalse(page.xpath('//select[@name="previous_id"]/option[@value="%s"]' % record.id),
                         'an already corrected rejection must not invite another resubmission')
        follow.with_user(self.manager).write({'review_note': 'Accepted for RFQ review.'})
        follow.with_user(self.manager).action_accept()
        follow.with_user(self.manager).action_apply_quote()
        self.assertEqual(self.rfq.order_line.price_unit, 22)
        self.post('/my/jakh/supply/%s/submit' % self.rfq.id, {'kind': 'message', 'reference': 'MSG-1', 'comment': '<b>Dispatch update</b>'})
        page = self.url_open('/my/jakh/supply/%s' % self.rfq.id)
        self.assertIn('&lt;b&gt;Dispatch update&lt;/b&gt;', page.text)
        self.assertIn('Confirm delivery and revise the price.', page.text)
        self.assertEqual(self.rfq.state, 'draft')

    def test_supplier_bad_upload_and_numeric_rows_roll_back(self):
        self.login(self.supplier_user)
        self.quote('NAN', **{'price_%s' % self.rfq.order_line.id: 'nan'})
        self.assertFalse(self.env['jakh.supplier.submission'].search([('order_id', '=', self.rfq.id)]))
        r = self.post('/my/jakh/supply/%s/submit' % self.rfq.id,
                      {'kind': 'message', 'reference': 'BAD', 'comment': 'Bad file'}, files={'files': ('fake.pdf', b'<html>bad</html>', 'application/pdf')})
        self.assertIn('error=files', r.headers['Location'])
        self.assertFalse(self.env['jakh.supplier.submission'].search([('order_id', '=', self.rfq.id)]))

    def test_native_invoice_and_token_download_revoked_immediately(self):
        self.login(self.client_user)
        invoice = self.certificate.invoice_id
        token = invoice._portal_ensure_token()
        attachment = self.env['ir.attachment'].create({'name': 'invoice-proof.pdf', 'raw': PDF,
            'mimetype': 'application/pdf', 'res_model': 'account.move', 'res_id': invoice.id})
        file_token = attachment.generate_access_token()[0]
        self.assertIn(invoice.id, invoice_ids(self.env(user=self.client_user)))
        self.assertEqual(self.url_open('/my/invoices/%s' % invoice.id).status_code, 200)
        self.env['jakh.member.revoke'].with_user(self.manager).create({'member_id': self.client_member.id, 'reason': 'Scope ended'}).action_apply()
        self.assertNotIn(invoice.id, invoice_ids(self.env(user=self.client_user)))
        self.assertFalse(self.env['account.move'].with_user(self.client_user).search([('id', '=', invoice.id)]))
        for url in ('/my/invoices/%s?access_token=%s' % (invoice.id, token),
                    '/web/content/%s?access_token=%s' % (attachment.id, file_token)):
            result = self.url_open(url, allow_redirects=False)
            self.assertNotEqual(result.status_code, 200, url)
        self.assertTrue(self.client_user.active, 'project revocation does not archive another legitimate sign-in')

    def test_supplier_revocation_native_order_and_files(self):
        self.login(self.supplier_user)
        self.quote()
        r = self.env['jakh.supplier.submission'].search([('order_id', '=', self.rfq.id)])
        file = self.env['ir.attachment'].create({'name': 'quote.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
            'res_model': r._name, 'res_id': r.id})
        # Submitted evidence is set only by the private capture path; use its native super in this synthetic fixture.
        from ..models.supplier import SupplierSubmission
        super(SupplierSubmission, r).write({'attachment_ids': [Command.link(file.id)]})
        self.assertEqual(self.url_open('/my/jakh/files/%s' % file.id).status_code, 200)
        token = self.rfq._portal_ensure_token()
        self.env['jakh.member.revoke'].with_user(self.manager).create({'member_id': self.supplier_member.id, 'reason': 'Supplier removed'}).action_apply()
        self.assertEqual(self.url_open('/my/jakh/supply/%s' % self.rfq.id).status_code, 404)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % file.id).status_code, 404)
        self.assertFalse(self.env['purchase.order'].with_user(self.supplier_user).search([('id', '=', self.rfq.id)]))
        self.assertNotEqual(self.url_open('/my/purchase/%s?access_token=%s' % (self.rfq.id, token), allow_redirects=False).status_code, 200)

    def test_invoice_submission_drafts_only_and_unpaid_proof_refused(self):
        self.rfq.button_confirm()
        self.login(self.supplier_user)
        line = self.rfq.order_line
        data = {'invoice_date': str(fields.Date.today()), 'kind': 'invoice', 'reference': 'INV-SUP-1', 'quantity_%s' % line.id: '1',
                'price_%s' % line.id: '20', 'delivery_%s' % line.id: str(fields.Date.today())}
        self.post('/my/jakh/supply/%s/submit' % self.rfq.id, data, files={'files': ('invoice.pdf', PDF, 'application/pdf')})
        record = self.env['jakh.supplier.submission'].search([('order_id', '=', self.rfq.id)])
        self.assertEqual(len(record), 1)
        record.with_user(self.manager).write({'review_note': 'Checked supplier file; Finance to match receipt.'})
        record.with_user(self.manager).action_accept()
        record.with_user(self.manager).action_prepare_bill()
        self.assertEqual(record.bill_id.state, 'draft')
        with self.assertRaises(UserError):
            record.with_user(self.manager).action_prepare_bill()
        from odoo.tools.binary import BinaryBytes
        advice = self.env['jakh.supplier.remittance'].with_user(self.manager).create({
            'invoice_id': record.bill_id.id, 'reference': 'REM-1', 'proof': BinaryBytes(PDF), 'filename': 'proof.pdf'})
        with self.assertRaises(UserError):
            advice.action_publish()
        self.assertEqual(advice.state, 'draft')
        self.assertNotEqual(payment_label(self.env, record.bill_id), 'Paid')
        record.bill_id.with_user(self.manager).action_post()
        bank = self.env['account.account'].create({'code': 'PSB9001', 'name': 'Portal synthetic bank', 'account_type': 'asset_cash',
            'reconcile': True, 'company_ids': [Command.set(self.company.ids)]})
        journal = self.env['account.journal'].create({'name': 'Portal synthetic bank', 'code': 'PSB', 'type': 'bank',
            'company_id': self.company.id, 'default_account_id': bank.id})
        journal.outbound_payment_method_line_ids.write({'payment_account_id': bank.id})
        register = self.env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=record.bill_id.ids).create({'journal_id': journal.id,
            'payment_method_line_id': journal.outbound_payment_method_line_ids[:1].id,
            'payment_date': fields.Date.today(), 'amount': abs(record.bill_id.amount_residual)})
        register._create_payments()
        self.assertTrue(record.bill_id._get_reconciled_payments())
        advice.action_publish()
        self.login(self.supplier_user)
        page = self.url_open('/my/jakh/supply/%s' % self.rfq.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn('INV-SUP-1', page.text)
        self.assertEqual(self.url_open('/my/jakh/remittance/%s' % advice.id).content, PDF)
        self.login(self.other_user)
        self.assertEqual(self.url_open('/my/jakh/remittance/%s' % advice.id).status_code, 404)
        self.login(self.supplier_user)
        self.supplier_member.sudo().write({'date_to': fields.Date.today() - timedelta(days=1)})
        self.assertEqual(self.url_open('/my/jakh/remittance/%s' % advice.id).status_code, 404)

    def test_conditional_submittal_needs_comments_and_recorded_action(self):
        menu = self.env.ref('jakh_portal.menu_mar').with_user(self.controller)
        action = menu.action.sudo()
        self.assertEqual(menu.parent_id, self.env.ref('jakh_portal.menu_submittals'))
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.controller)._visible_menu_ids())
        self.assertEqual(action.res_model, self.submittal._name)
        submittal = self.submittal.with_user(self.controller)
        self.assertEqual(submittal.search([('id', '=', submittal.id), *safe_eval(action.domain)]), submittal)
        form_id = next(view_id for view_id, view_type in action.views if view_type == 'form')
        form = submittal.get_view(view_id=form_id, view_type='form')['arch']
        self.assertIn('name="document_revision_id"', form)
        self.assertIn('name="action_acknowledge_conditions"', form)
        self.assertIn('name="action_apply_code"', form)
        self.login(self.engineer_user)
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'B', 'comment': ''})
        self.assertEqual(self.submittal.state, 'submitted')
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'B', 'comment': 'Add isolators at supports.'})
        with self.assertRaises(UserError):
            self.submittal.with_user(self.controller).action_apply_code()
        self.submittal.with_user(self.controller).write({'conditions_action': 'Isolators included in the fabrication instruction.'})
        self.submittal.with_user(self.controller).action_acknowledge_conditions()
        self.submittal.with_user(self.controller).action_apply_code()
        self.assertEqual(self.revision.state, 'approved')
        self.assertEqual(self.submittal.conditions_acknowledged_by, self.controller)

    def test_mar_pdf_uses_controlled_revision_and_recorded_decision(self):
        self.login(self.engineer_user)
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'A', 'comment': 'Accepted as submitted.'})
        self.submittal.with_user(self.controller).action_apply_code()
        with self.assertRaises(UserError):
            self.submittal.mar_item_ids.with_user(self.controller).write({'description': 'Changed after issue'})
        assert_construction_pdf(self, self.submittal, 'mar', self.controller, 'Material Approval Request',
                                'طلب اعتماد مواد', 'Acoustic chiller')

    def test_arabic_supplier_workspace_with_real_portal_signin(self):
        self.supplier_user.lang = 'ar_001'
        self.login(self.supplier_user)
        home = self.url_open('/my/jakh/supply')
        self.assertEqual(home.status_code, 200)
        self.assertIn('مساحة عمل المورد', home.text)
        detail = self.url_open('/my/jakh/supply/%s' % self.rfq.id)
        self.assertEqual(detail.status_code, 200)
        self.assertIn('إرسال للمراجعة', detail.text)
        self.assertIn('rtl', detail.text)

    def test_supplier_footer_language_switch_keeps_scope_and_changes_language(self):
        self.supplier_user.lang = 'en_US'
        self.login(self.supplier_user)
        page = self.url_open('/ar/my/jakh/supply/%s' % self.rfq.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn('إرسال للمراجعة', page.text)
        self.assertIn('rtl', page.text)
        self.assertNotIn('OTHER-PROJECT-SECRET', page.text)
        self.assertEqual(self.url_open('/ar/my/jakh/supply/%s' % self.foreign_rfq.id).status_code, 404)

    def test_native_binding_actions_require_project_signatory(self):
        from ..models.external_scope import check_document
        for user in (self.viewer_user, self.client_user):
            with self.assertRaises(AccessError):
                check_document(self.env(user=user), 'account.move', self.certificate.invoice_id.id, level='signatory')
        viewer = self.user('external.supplier.viewer', 'base.group_portal', self.vendor)
        self.grant(self.supplier_party, viewer, level='viewer')
        with self.assertRaises(AccessError):
            check_document(self.env(user=viewer), 'purchase.order', self.rfq.id, level='reviewer')
        check_document(self.env(user=self.supplier_user), 'purchase.order', self.rfq.id, level='reviewer')

    def test_same_firm_unappointed_contact_cannot_inherit_project_access(self):
        user = self.user('external.unappointed', 'base.group_portal', self.vendor)
        self.login(user)
        self.assertFalse(self.env['purchase.order'].with_user(user).search([('id', '=', self.rfq.id)]))
        token = self.rfq._portal_ensure_token()
        self.assertNotEqual(self.url_open('/my/purchase/%s?access_token=%s' % (self.rfq.id, token), allow_redirects=False).status_code, 200)
        owner_contact = self.user('external.owner.unappointed', 'base.group_portal', self.client)
        self.login(owner_contact)
        invoice = self.certificate.invoice_id
        self.assertFalse(self.env['account.move'].with_user(owner_contact).search([('id', '=', invoice.id)]))
        self.assertNotEqual(self.url_open('/my/invoices/%s?access_token=%s' % (invoice.id, invoice._portal_ensure_token()), allow_redirects=False).status_code, 200)
        refund = invoice.with_context(move_reverse_cancel=False)._reverse_moves([{'date': fields.Date.today()}])
        refund.action_post()
        self.assertFalse(self.env['account.move'].with_user(owner_contact).search([('id', '=', refund.id)]))
        self.assertNotEqual(self.url_open('/my/invoices/%s?access_token=%s' % (refund.id, refund._portal_ensure_token()), allow_redirects=False).status_code, 200)

    def test_portal_tables_keep_whole_words_on_a_phone_in_both_directions(self):
        """At 375 px the supplier line table squeezed each word into one letter per line: cells wrap only
        between words, the responsive wrapper scrolls, and entry fields keep a typing width (LTR and RTL)."""
        import re
        for rtl in (False, True):
            css = ''.join(attachment.raw.decode() for attachment in
                          self.env['ir.qweb']._get_asset_bundle('web.assets_frontend', js=False, rtl=rtl).css())
            with self.subTest(rtl=rtl):
                self.assertNotIn('A css error occurred', css)
                cells = re.search(r'\.o_jakh_portal \.table td\s*\{([^}]*)\}', css)
                self.assertTrue(cells, 'portal table cell rule compiled')
                self.assertIn('break-word', cells.group(1))
                self.assertNotIn('anywhere', cells.group(1))
                self.assertRegex(css, r'\.o_jakh_supplier_response \.table \.form-control\s*\{[^}]*min-width:\s*6\.5rem')
