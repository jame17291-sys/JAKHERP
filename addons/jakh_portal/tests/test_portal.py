"""Client and subcontractor portals: ownership, responses, applications; synthetic DB only."""
import base64

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.tests.test_subcontract_workflow import TestSubcontractWorkflow
from odoo.addons.jakh_operations.tests.test_subcontract_cash_workflow import TestSubcontractCashWorkflow

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')


@tagged('post_install', '-at_install', 'jakh')
class TestJakhPortals(HttpCase):
    _order = TestSubcontractWorkflow.__dict__['_order']
    _agreement = TestSubcontractCashWorkflow.__dict__['_agreement']

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.manager = new_test_user(cls.env, login='portal.manager', groups='jakh_core.group_manager', context=context)

        def account(code, account_type, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'Portal ' + code, 'account_type': account_type,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.payable = account('PRT901', 'liability_payable', True)
        cls.expense = account('PRT902', 'expense')
        cls.retention = account('PRT903', 'liability_current')
        cls.advance = account('PRT904', 'asset_prepayments')
        income = account('PRT905', 'income')
        cls.journal = cls.env['account.journal'].create({'name': 'Portal AP', 'code': 'PRA', 'type': 'purchase',
            'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        sales = cls.env['account.journal'].create({'name': 'Portal sales', 'code': 'PRS', 'type': 'sale',
            'company_id': cls.company.id, 'default_account_id': income.id})
        cls.vendor = cls.env['res.partner'].create({'name': 'Portal subcontractor', 'is_company': True,
                                                    'property_account_payable_id': cls.payable.id})
        cls.service = cls.env['product.product'].create({'name': 'Portal installation work', 'type': 'service',
            'purchase_ok': True, 'purchase_method': 'receive', 'property_account_expense_id': cls.expense.id})
        cls.client, cls.other_client = cls.env['res.partner'].create([{'name': 'Portal client', 'is_company': True},
                                                                        {'name': 'Other client', 'is_company': True}])
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Portal tower', 'company_id': cls.company.id, 'user_id': cls.manager.id, 'partner_id': cls.client.id})
        cls.other_project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Other tower', 'company_id': cls.company.id, 'partner_id': cls.other_client.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Portal frame', 'code': 'PRT-01',
            'project_id': cls.project.id, 'budget_amount': 5000})
        cls.wbs.action_release()
        unit = cls.env.ref('uom.product_uom_unit')
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Portal contract', 'project_id': cls.project.id, 'partner_id': cls.client.id, 'journal_id': sales.id,
            'income_account_id': income.id, 'line_ids': [Command.create({'name': 'Frame', 'code': 'P-1', 'wbs_id': cls.wbs.id,
                                                                          'uom_id': unit.id, 'quantity': 10, 'unit_price': 100})]})
        cls.contract.action_activate()
        cls.certificate = cls.env['jakh.payment.certificate'].with_user(cls.manager).create({
            'name': 'IPC 7', 'contract_id': cls.contract.id, 'date': fields.Date.today()})
        cls.variation = cls.env['jakh.project.variation'].with_user(cls.manager).create({
            'name': 'VO 3', 'variation_type': 'owner', 'project_id': cls.project.id, 'wbs_id': cls.wbs.id,
            'contract_id': cls.contract.id, 'partner_id': cls.client.id, 'description': 'Extra parapet',
            'quantity': 2, 'uom_id': unit.id, 'unit_price': 300})
        cls.diary = cls.env['jakh.site.diary'].with_user(cls.manager).create({
            'project_id': cls.project.id, 'date': fields.Date.today(), 'work_done': 'Level 5 slab poured',
            'manpower_line_ids': [Command.create({'trade': 'Carpenters', 'count': 8, 'hours': 8})]})
        cls.photo = cls.env['ir.attachment'].with_user(cls.manager).create({
            'name': 'slab.png', 'raw': PNG, 'mimetype': 'image/png', 'res_model': 'jakh.site.diary', 'res_id': cls.diary.id})
        # Superuser upload keeps the SVG type (Odoo relabels it for other users); the portal must still refuse it.
        cls.svg = cls.env['ir.attachment'].create({
            'name': 'plan.svg', 'raw': b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            'mimetype': 'image/svg+xml', 'res_model': 'jakh.site.diary', 'res_id': cls.diary.id})
        cls.diary.write({'photo_ids': [Command.link(cls.photo.id), Command.link(cls.svg.id)], 'share_with_client': True})
        # Workflow states are fixture data here; their own workflows are tested in jakh_operations.
        cls.env.cr.execute("UPDATE jakh_payment_certificate SET state='submitted', period_gross=1000, cumulative_gross=1000, "
                           "net_before_tax=900, retention_amount=100 WHERE id=%s", [cls.certificate.id])
        cls.env.cr.execute("UPDATE jakh_project_variation SET state='priced', amount=600 WHERE id=%s", [cls.variation.id])
        cls.env.cr.execute("UPDATE jakh_site_diary SET state='approved' WHERE id=%s", [cls.diary.id])
        cls.env.invalidate_all()
        cls.client_user = new_test_user(cls.env, login='portal.client', groups='base.group_portal', context=context)
        cls.client_user.partner_id.parent_id = cls.client
        cls.sub_user = new_test_user(cls.env, login='portal.sub', groups='base.group_portal', context=context)
        cls.sub_user.partner_id.parent_id = cls.vendor

    def post(self, url, data):
        return self.url_open(url, data={**data, 'csrf_token': self.csrf_token()}, allow_redirects=False)

    def test_client_sees_only_their_projects_and_responds_once(self):
        self.authenticate('portal.client', 'portal.client')
        page = self.url_open('/my/jakh/projects')
        self.assertEqual(page.status_code, 200)
        self.assertIn('Portal tower', page.text)
        self.assertNotIn('Other tower', page.text)
        self.assertEqual(self.url_open('/my/jakh/projects/%s' % self.other_project.id).status_code, 404)
        project = self.url_open('/my/jakh/projects/%s' % self.project.id)
        self.assertIn('IPC 7', project.text)
        self.assertIn('VO 3', project.text)
        photo = self.url_open('/my/jakh/photo/%s' % self.photo.id)
        self.assertEqual((photo.headers['Content-Type'], photo.headers['X-Content-Type-Options'],
                          photo.headers['Content-Security-Policy']), ('image/png', 'nosniff', "default-src 'none'"))
        from odoo.addons.jakh_operations.models.pdf_renderer import _backend_available
        if _backend_available():
            pdf = self.url_open('/my/jakh/certificates/%s/pdf' % self.certificate.id)
            self.assertEqual((pdf.status_code, pdf.content[:5]), (200, b'%PDF-'), 'client PDF through the sandboxed renderer')
        self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                                   {'decision': 'disputed', 'comment': ''}).status_code, 303)
        self.assertFalse(self.certificate.client_response_ids, 'a dispute needs a comment')
        self.post('/my/jakh/certificates/%s/respond' % self.certificate.id, {'decision': 'acknowledged', 'comment': 'Agreed'})
        response = self.certificate.client_response_ids
        self.assertEqual((response.decision, response.partner_id, response.user_id), ('acknowledged', self.client, self.client_user))
        self.assertEqual(self.certificate.state, 'submitted', 'internal approvals are unchanged')
        self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                                   {'decision': 'disputed', 'comment': 'Late'}).status_code, 404, 'one response only')
        self.post('/my/jakh/variations/%s/respond' % self.variation.id, {'decision': 'approved', 'comment': ''})
        self.assertEqual(self.variation.client_response_ids.decision, 'approved')
        events = self.env['jakh.audit.event'].search([('operation', 'in', ['portal.client_acknowledged', 'portal.client_approved'])])
        self.assertEqual(len(events), 2)
        with self.assertRaises(AccessError):
            response.with_user(self.manager).write({'comment': 'edited'})

    def test_other_partners_get_404_and_unshared_photos_stay_private(self):
        self.authenticate('portal.sub', 'portal.sub')
        for url in ('/my/jakh/projects/%s' % self.project.id, '/my/jakh/certificates/%s' % self.certificate.id,
                    '/my/jakh/variations/%s' % self.variation.id, '/my/jakh/photo/%s' % self.photo.id):
            with self.subTest(url=url):
                self.assertEqual(self.url_open(url).status_code, 404)
        self.env.cr.execute("UPDATE jakh_site_diary SET share_with_client=false WHERE id=%s", [self.diary.id])
        self.authenticate('portal.client', 'portal.client')
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.photo.id).status_code, 404)

    def test_shared_diary_serves_raster_photos_only(self):
        self.assertEqual(self.svg.mimetype, 'image/svg+xml')
        self.authenticate('portal.client', 'portal.client')
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.svg.id).status_code, 404, 'SVG never runs on the ERP origin')
        self.assertNotIn('/my/jakh/photo/%s"' % self.svg.id, self.url_open('/my/jakh/projects/%s' % self.project.id).text)
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.photo.id).status_code, 200)

    def test_subcontractor_applies_and_the_project_manager_creates_service_entries(self):
        order = self._order()
        agreement = self._agreement(order)
        line = order.order_line
        self.authenticate('portal.client', 'portal.client')
        self.assertEqual(self.url_open('/my/jakh/subcontracts/%s' % agreement.id).status_code, 404)
        self.authenticate('portal.sub', 'portal.sub')
        page = self.url_open('/my/jakh/subcontracts/%s' % agreement.id)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(self.post('/my/jakh/subcontracts/%s/apply' % agreement.id,
                                   {'period_start': '2026-09-01', 'period_end': '2026-09-30', 'qty_%s' % line.id: '99'}).status_code, 303)
        self.assertFalse(self.env['jakh.subcontract.application'].search([('agreement_id', '=', agreement.id)]), 'over the ordered quantity')
        for value in ('nan', 'inf', '-1'):
            with self.subTest(quantity=value):
                self.assertEqual(self.post('/my/jakh/subcontracts/%s/apply' % agreement.id, {
                    'period_start': '2026-09-01', 'period_end': '2026-09-30', 'qty_%s' % line.id: value}).headers['Location'].split('?')[1],
                    'error=values')
        self.assertFalse(self.env['jakh.subcontract.application'].search([('agreement_id', '=', agreement.id)]), 'no non-finite claim')
        self.post('/my/jakh/subcontracts/%s/apply' % agreement.id,
                  {'period_start': '2026-09-01', 'period_end': '2026-09-30', 'qty_%s' % line.id: '4', 'comment': 'September works'})
        application = self.env['jakh.subcontract.application'].search([('agreement_id', '=', agreement.id)])
        self.assertEqual((application.state, application.line_ids.claimed_quantity, application.submitted_by),
                         ('submitted', 4, self.sub_user))
        action = application.with_user(self.manager).action_accept()
        entry = self.env['jakh.subcontract.service.entry'].browse(action['domain'][0][2])
        self.assertEqual((application.state, entry.quantity, entry.purchase_line_id, entry.state), ('accepted', 4, line, 'draft'))
        with self.assertRaises(AccessError):
            self.env['jakh.subcontract.application'].with_user(self.manager).create({
                'agreement_id': agreement.id, 'period_start': '2026-10-01', 'period_end': '2026-10-31'})
