"""Owner (client) and subcontractor portals: memberships, real certificate figures, responses; synthetic DB only."""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.http.stream import content_disposition
from odoo.tests import tagged

from odoo.addons.jakh_operations.tests.test_subcontract_workflow import TestSubcontractWorkflow
from odoo.addons.jakh_operations.tests.test_subcontract_cash_workflow import TestSubcontractCashWorkflow

from .common import PortalCase


@tagged('post_install', '-at_install', 'jakh')
class TestJakhPortals(PortalCase):
    _order = TestSubcontractWorkflow.__dict__['_order']
    _agreement = TestSubcontractCashWorkflow.__dict__['_agreement']

    def test_client_sees_approved_figures_and_responds_once(self):
        self.assertEqual((self.certificate.state, self.certificate.period_gross, self.certificate.retention_amount),
                         ('invoiced', 400, 40), 'real figures from finance approval, not SQL')
        event_domain = [('operation', 'in', ['portal.client_acknowledged', 'portal.client_approved'])]
        prior_events = self.env['jakh.audit.event'].search(event_domain)
        self.login(self.client_user)
        page = self.url_open('/my/jakh/projects')
        self.assertEqual(page.status_code, 200)
        self.assertIn('Portal tower', page.text)
        self.assertNotIn('Other tower', page.text)
        self.assertEqual(self.url_open('/my/jakh/projects/%s' % self.other_project.id).status_code, 404)
        project = self.url_open('/my/jakh/projects/%s' % self.project.id).text
        self.assertIn('IPC 7', project)
        self.assertNotIn('IPC 8', project, 'a certificate still in internal review has no figures yet')
        self.assertIn('VO 3', project)
        self.assertNotIn('VO 4', project, 'finance prices a variation before the client sees it')
        self.assertEqual(self.url_open('/my/jakh/certificates/%s' % self.pending.id).status_code, 404)
        self.assertEqual(self.url_open('/my/jakh/variations/%s' % self.unpriced.id).status_code, 404)
        certificate = self.url_open('/my/jakh/certificates/%s' % self.certificate.id).text
        for text in (('المطالَب به حتى تاريخه' if self.client_user.lang == 'ar_001' else 'Applied to date'), ('خصومات أخرى' if self.client_user.lang == 'ar_001' else 'Other deductions'), '360.00', '/my/invoices/%s' % self.certificate.invoice_id.id,
                     ('صدرت الفاتورة' if self.client_user.lang == 'ar_001' else 'Invoice issued')):
            self.assertIn(text, certificate)
        from odoo.addons.jakh_operations.models.pdf_renderer import _backend_available
        if _backend_available():
            pdf = self.url_open('/my/jakh/certificates/%s/pdf' % self.certificate.id)
            self.assertEqual((pdf.status_code, pdf.content[:5]), (200, b'%PDF-'), 'client PDF through the sandboxed renderer')
            self.assertEqual(pdf.headers['Content-Disposition'], content_disposition('IPC 7.pdf'))
        response = self.post('/my/jakh/certificates/%s/respond' % self.certificate.id, {'decision': 'disputed', 'comment': ''})
        self.assertEqual((response.status_code, response.headers['Location'].split('?')[1]), (303, 'error=comment'))
        self.assertFalse(self.certificate.client_response_ids, 'a dispute needs a comment')
        self.post('/my/jakh/certificates/%s/respond' % self.certificate.id, {'decision': 'acknowledged', 'comment': 'Agreed'})
        answer = self.certificate.client_response_ids
        self.assertEqual((answer.decision, answer.kind, answer.partner_id, answer.user_id, answer.member_id, answer.project_id),
                         ('acknowledged', 'decision', self.client, self.client_user, self.client_member, self.project))
        self.assertEqual(self.certificate.state, 'invoiced', 'internal approvals and invoicing are unchanged')
        self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                                   {'decision': 'disputed', 'comment': 'Late'}).status_code, 404, 'one response only')
        self.post('/my/jakh/variations/%s/respond' % self.variation.id, {'decision': 'approved', 'comment': ''})
        self.assertEqual(self.variation.client_response_ids.decision, 'approved')
        self.assertEqual(self.variation.state, 'priced', 'the client answer is recorded beside the variation')
        events = self.env['jakh.audit.event'].search(event_domain) - prior_events
        self.assertEqual(set(events.mapped('operation')), {'portal.client_acknowledged', 'portal.client_approved'})
        self.assertEqual(len(events), 2)
        with self.assertRaises(AccessError):
            answer.with_user(self.manager).write({'comment': 'edited'})

    def test_disputes_and_rejections_reach_the_project_manager(self):
        self.login(self.client_user)
        self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                  {'decision': 'disputed', 'comment': '<b>Quantities</b> are overstated <img src="https://tracker.example/p.png">'})
        activity = self.certificate.activity_ids
        self.assertEqual((activity.user_id, len(activity)), (self.manager, 1))
        self.assertIn('اعترض' if self.manager.lang == 'ar_001' else 'disputed', activity.summary)
        self.assertIn('overstated', str(activity.note))
        self.assertNotIn('<b>Quantities', str(activity.note), 'the activity note escapes portal text too')
        self.assertNotIn('<img', str(activity.note), 'no remote image loads in the project manager\'s to-do')
        note = self.certificate.message_ids.filtered(lambda message: 'overstated' in (message.body or ''))[:1]
        self.assertTrue(note.subtype_id.internal, 'an internal note, never a message to the client')
        self.assertNotIn('<b>Quantities', note.body, 'portal text is escaped')
        self.post('/my/jakh/variations/%s/respond' % self.variation.id,
                  {'decision': 'rejected', 'comment': 'Not instructed <a href="https://evil.example/login">sign in</a>'})
        activity = self.variation.activity_ids
        self.assertEqual(activity.user_id, self.manager)
        self.assertIn('&lt;a href=', str(activity.note), 'the client\'s markup is shown as text')
        self.assertNotIn('>sign in</a>', str(activity.note), 'no link disguised behind the client\'s wording')

    def test_contacts_without_amounts_never_answer_on_figures(self):
        """An Employer's representative who may not see amounts cannot acknowledge or approve them."""
        firm = self.env['res.partner'].create({'name': 'Portal client representative', 'is_company': True})
        representative = self.user('portal.representative', 'base.group_portal', firm)
        self.grant(self.appoint(self.project, firm, 'employer_rep'), representative, level='reviewer', show_amounts=False)
        self.login(representative)
        for url in ('/my/jakh/certificates/%s' % self.certificate.id, '/my/jakh/variations/%s' % self.variation.id):
            page = self.url_open(url)
            with self.subTest(url=url):
                self.assertEqual(page.status_code, 200)
                self.assertNotIn('/respond', page.text)
        self.assertNotIn('waits for your', self.url_open('/my/jakh/projects/%s' % self.project.id).text)
        self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id, {'decision': 'acknowledged'}).status_code, 404)
        self.assertEqual(self.post('/my/jakh/variations/%s/respond' % self.variation.id, {'decision': 'approved'}).status_code, 404)
        self.assertFalse(self.certificate.client_response_ids | self.variation.client_response_ids)

    def test_client_pdf_states_the_contractors_approval(self):
        """The Employer's PDF never presents the contractor's finance approval as a certification."""
        html, _kind = self.env['ir.actions.report']._render_qweb_html('jakh_portal.report_client_certificate', self.certificate.ids)
        html = html.decode()
        if self.env.lang == 'ar_001':
            self.assertIn('كشف الدفع المرحلي للمقاول', html)
            self.assertIn('صدرت الفاتورة', html)
            self.assertIn('ليست اعتماداً من المهندس', html)
            self.assertNotIn('شهادة الدفع المرحلية', html)
            self.assertNotIn('الحالة: معتمد.', html)
            return
        self.assertIn('interim payment statement', html)
        self.assertIn('Invoice issued', html)
        self.assertIn('not a certification by the Engineer', html)
        self.assertNotIn('Interim payment certificate', html)
        self.assertNotIn('Status: Approved.', html)

    def test_viewers_and_other_firms_read_without_answering(self):
        self.login(self.viewer_user)
        page = self.url_open('/my/jakh/certificates/%s' % self.certificate.id)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('/respond', page.text)
        self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                                   {'decision': 'acknowledged'}).status_code, 404)
        self.assertFalse(self.certificate.client_response_ids)
        # A project management consultant from another firm: no amounts and no invoice link it could not open.
        self.login(self.pmc_user)
        page = self.url_open('/my/jakh/certificates/%s' % self.certificate.id)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('/my/invoices/', page.text)
        self.assertNotIn('360.00', page.text)
        self.assertEqual(self.url_open('/my/jakh/certificates/%s/pdf' % self.certificate.id).status_code, 404)

    def test_other_partners_get_404_and_unshared_photos_stay_private(self):
        self.login(self.sub_user)
        for url in ('/my/jakh/projects/%s' % self.project.id, '/my/jakh/certificates/%s' % self.certificate.id,
                    '/my/jakh/variations/%s' % self.variation.id, '/my/jakh/photo/%s' % self.photo.id):
            with self.subTest(url=url):
                self.assertEqual(self.url_open(url).status_code, 404)
        self.login(self.engineer_user)
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.photo.id).status_code, 200, 'the Engineer sees shared photos')
        self.assertEqual(self.url_open('/my/jakh/certificates/%s' % self.certificate.id).status_code, 404, 'but not the money')
        self.env.cr.execute("UPDATE jakh_site_diary SET share_with_client=false WHERE id=%s", [self.diary.id])
        self.env.invalidate_all()
        self.login(self.client_user)
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.photo.id).status_code, 404)

    def test_shared_diary_serves_raster_photos_only(self):
        self.assertEqual(self.svg.mimetype, 'image/svg+xml')
        self.login(self.client_user)
        self.assertEqual(self.url_open('/my/jakh/photo/%s' % self.svg.id).status_code, 404, 'SVG never runs on the ERP origin')
        self.assertNotIn('/my/jakh/photo/%s"' % self.svg.id, self.url_open('/my/jakh/projects/%s' % self.project.id).text)
        photo = self.url_open('/my/jakh/photo/%s' % self.photo.id)
        self.assertEqual((photo.headers['Content-Type'], photo.headers['X-Content-Type-Options'],
                          photo.headers['Content-Security-Policy']), ('image/png', 'nosniff', "default-src 'none'"))
        month = self.diary.date.strftime('%Y-%m')
        photos = self.url_open('/my/jakh/projects/%s/photos?month=%s' % (self.project.id, month))
        self.assertIn('/my/jakh/photo/%s' % self.photo.id, photos.text)
        self.assertNotIn('/my/jakh/photo/%s' % self.photo.id,
                         self.url_open('/my/jakh/projects/%s/photos?month=2001-01' % self.project.id).text)

    def test_subcontractor_applies_and_the_project_manager_creates_service_entries(self):
        order = self._order()
        agreement = self._agreement(order)
        line = order.order_line
        self.login(self.client_user)
        self.assertEqual(self.url_open('/my/jakh/subcontracts/%s' % agreement.id).status_code, 404)
        self.login(self.sub_user)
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
        self.assertEqual(application.activity_ids.user_id, self.manager, 'the project manager is told')
        action = application.with_user(self.manager).action_accept()
        entry = self.env['jakh.subcontract.service.entry'].browse(action['domain'][0][2])
        self.assertEqual((application.state, entry.quantity, entry.purchase_line_id, entry.state), ('accepted', 4, line, 'draft'))
        with self.assertRaises(AccessError):
            self.env['jakh.subcontract.application'].with_user(self.manager).create({
                'agreement_id': agreement.id, 'period_start': '2026-10-01', 'period_end': '2026-10-31'})

    def test_everyone_asked_to_review_an_application_can_accept_it(self):
        """The quantity surveyor, the commercial side and the project manager review applications. Until January 2027 only a
        director could accept one: the service entries were written with the reviewer's own rights."""
        order = self._order()
        agreement = self._agreement(order)
        for number, group in enumerate(('group_commercial', 'group_project_manager'), 1):
            with self.subTest(group=group):
                reviewer = self.user('portal.reviewer.%s' % number, 'jakh_core.' + group)
                self.project.sudo().message_subscribe(partner_ids=reviewer.partner_id.ids)
                application = self.env['jakh.subcontract.application'].sudo().create({
                    'agreement_id': agreement.id, 'period_start': '2026-0%s-01' % number, 'period_end': '2026-0%s-28' % number,
                    'line_ids': [Command.create({'purchase_line_id': order.order_line.id, 'claimed_quantity': 2})]})
                action = application.with_user(reviewer).action_accept()
                entry = application.sudo().service_entry_ids
                if group == 'group_project_manager':
                    self.assertEqual(self.env['jakh.subcontract.service.entry'].with_user(reviewer).search(action['domain']), entry)
                else:
                    # They do not read service entries: a message, not a list that refuses them.
                    self.assertEqual(action['tag'], 'display_notification')
                self.assertEqual((application.state, entry.state, entry.quantity, entry.create_uid), ('accepted', 'draft', 2, reviewer))
        stranger = self.user('portal.reviewer.none', 'jakh_core.group_storekeeper')
        with self.assertRaises(AccessError):
            application.with_user(stranger).action_accept()

    def test_viewer_subcontractor_reads_but_cannot_apply_and_file_errors_are_explained(self):
        """Give portal access tells staff a viewer "reads only": a viewer-level subcontractor contact sees the
        subcontract but never submits a payment application. A refused file gets the file message."""
        order = self._order()
        agreement = self._agreement(order)
        line = order.order_line
        viewer = self.user('portal.sub.viewer', 'base.group_portal', self.vendor)
        self.grant(self.subcontractor_party, viewer, level='viewer')
        claim = {'period_start': '2026-09-01', 'period_end': '2026-09-30', 'qty_%s' % line.id: '4'}
        self.login(viewer)
        self.assertIn(agreement.name, self.url_open('/my/jakh/subcontracts').text)
        page = self.url_open('/my/jakh/subcontracts/%s' % agreement.id)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('/my/jakh/subcontracts/%s/apply' % agreement.id, page.text, 'no application form for a viewer')
        self.assertIn(('بمستوى «مراجِع»' if viewer.lang == 'ar_001' else 'reviewer-level contact'), page.text)
        self.assertEqual(self.post('/my/jakh/subcontracts/%s/apply' % agreement.id, claim).status_code, 404)
        self.assertFalse(self.env['jakh.subcontract.application'].search([('agreement_id', '=', agreement.id)]),
                         'a viewer never creates a payment application')
        self.login(self.sub_user)
        page = self.url_open('/my/jakh/subcontracts/%s' % agreement.id)
        self.assertIn('/my/jakh/subcontracts/%s/apply' % agreement.id, page.text, 'the reviewer applies')
        self.assertNotIn('xlsx', page.text, 'the form offers only the file types the portal accepts')
        refused = self.url_open('/my/jakh/subcontracts/%s/apply' % agreement.id, data={**claim, 'csrf_token': self.csrf_token()},
                                files={'documents': ('claim.xlsx', b'PK\x03\x04 not a pdf', 'application/octet-stream')},
                                allow_redirects=False)
        self.assertEqual(refused.headers['Location'].split('?')[1], 'error=files')
        self.assertFalse(self.env['jakh.subcontract.application'].search([('agreement_id', '=', agreement.id)]))
        explained = self.url_open('/my/jakh/subcontracts/%s?error=files' % agreement.id).text
        self.assertIn(('لم تُقبل الملفات' if self.sub_user.lang == 'ar_001' else 'The files were not accepted'), explained)
        self.assertNotIn(('تحقق من الفترة واطلب' if self.sub_user.lang == 'ar_001' else 'Check the period and claim'), explained)
        self.sub_user.lang = 'ar_001'
        self.login(self.sub_user)
        arabic = self.url_open('/my/jakh/subcontracts/%s?error=files' % agreement.id).text
        self.assertIn('لم تُقبل الملفات', arabic)
