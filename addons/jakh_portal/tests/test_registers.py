"""RFIs, submittals and NCR verification through the consultant portal and by letter; synthetic DB only."""
import base64
import re
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import PDF, PNG, PortalCase


@tagged('post_install', '-at_install', 'jakh')
class TestContractRegisters(PortalCase):

    def test_rfis_are_numbered_on_submission_with_a_due_date(self):
        self.assertRegex(self.rfi.name, r'^RFI-\d{4}$')
        self.assertNotEqual(self.rfi.name, self.rfi_structure.name)
        self.assertFalse(re.match(r'^RFI-', self.rfi_draft.name), 'a draft has no number yet')
        self.assertEqual((self.rfi.state, self.rfi.court, self.rfi.due_date),
                         ('submitted', 'engineer', fields.Date.today() + timedelta(days=self.project.jakh_rfi_days)))
        with self.assertRaises(AccessError):
            self.rfi.with_user(self.technical).write({'state': 'answered'})
        with self.assertRaises(UserError):
            self.rfi.with_user(self.technical).write({'question': 'Changed after sending'})
        with self.assertRaises(AccessError):
            self.env['jakh.rfi'].with_user(self.technical).with_context(default_court='engineer').create({
                'subject': 'Forged', 'project_id': self.project.id, 'question': 'Forged court'})

    def test_engineer_answers_an_rfi_and_the_contractor_raises_a_change_event(self):
        self.login(self.mep_user)
        self.assertNotIn('/answer', self.url_open('/my/jakh/rfis/%s' % self.rfi.id).text, 'sub-consultants comment only')
        self.assertEqual(self.post('/my/jakh/rfis/%s/comment' % self.rfi.id, {'comment': 'Riser clashes with the cable tray.'}).status_code, 303)
        self.login(self.engineer_user)
        page = self.url_open('/my/jakh/rfis/%s' % self.rfi.id).text
        self.assertIn('Riser clashes', page)
        self.assertNotIn('ZXQ-INTERNAL', page, 'the internal chatter never reaches the portal')
        self.url_open('/my/jakh/rfis/%s' % self.rfi.id)
        opened = self.env['jakh.audit.event'].search([('operation', '=', 'portal.first_opened'), ('resource_model', '=', 'jakh.rfi'),
                                                      ('resource_id', '=', self.rfi.id)])
        self.assertEqual(opened.actor_id, self.mep_user | self.engineer_user, 'once per person: first opened, not each visit')
        self.assertIn(self.mep_user.name, self.rfi.first_opened)
        answer = self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'The schedule governs: 150 mm.'},
                           files=[('files', ('markup.pdf', PDF, 'application/pdf')), ('files', ('site.png', PNG, 'image/png'))])
        self.assertEqual(answer.status_code, 303)
        rfi = self.rfi
        self.assertEqual((rfi.state, rfi.court, rfi.answer, rfi.due_date), ('answered', 'contractor', 'The schedule governs: 150 mm.', False))
        official = rfi.response_ids.filtered(lambda response: response.kind == 'answer')
        self.assertEqual((official.user_id, official.party_id, official.member_id), (self.engineer_user, self.engineer, self.engineer_member))
        self.assertEqual(sorted(official.attachment_ids.mapped('mimetype')), ['application/pdf', 'image/png'])
        self.assertFalse(any(official.attachment_ids.mapped('public')))
        self.assertEqual(rfi.activity_ids.filtered(lambda activity: 'answered' in activity.summary).user_id, self.manager)
        self.assertEqual(self.post('/my/jakh/rfis/%s/answer' % rfi.id, {'comment': 'Again'}).status_code, 404, 'one official answer')
        pdf = official.attachment_ids.filtered(lambda attachment: attachment.mimetype == 'application/pdf')
        download = self.url_open('/my/jakh/files/%s' % pdf.id)
        self.assertEqual((download.status_code, download.headers['X-Content-Type-Options']), (200, 'nosniff'))
        self.assertIn('attachment', download.headers['Content-Disposition'])
        self.login(self.client_user)
        page = self.url_open('/my/jakh/rfis/%s' % rfi.id).text
        self.assertIn('The schedule governs', page, 'the Employer reads the answer')
        self.assertNotIn('Riser clashes', page)
        self.assertNotIn('/comment', page)
        self.assertFalse(self.env['jakh.audit.event'].search_count([('operation', '=', 'portal.first_opened'), ('actor_id', '=', self.client_user.id)]),
                         'receipts record the addressed consultants only')
        self.login(self.other_user)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % pdf.id).status_code, 404)
        # Cost impact: closing needs a change event or a reason.
        with self.assertRaises(UserError):
            rfi.with_user(self.manager).action_close()
        action = rfi.with_user(self.manager).action_raise_change_event()
        event = self.env['jakh.change.event'].browse(action['res_id'])
        self.assertEqual((event.origin, event.reference, rfi.change_event_id), ('rfi', rfi.name, event))
        rfi.with_user(self.manager).action_close()
        self.assertEqual((rfi.state, rfi.court), ('closed', 'none'))

    def test_uploads_are_typed_by_content_and_limited(self):
        self.login(self.engineer_user)
        html = b'<html><script>alert(1)</script></html>'
        refused = self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'See file'},
                            files=[('files', ('drawing.pdf', html, 'application/pdf'))])
        self.assertEqual(refused.headers['Location'].split('?')[1], 'error=files')
        many = [('files', ('page-%s.png' % index, PNG, 'image/png')) for index in range(11)]
        refused = self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'See files'}, files=many)
        self.assertEqual(refused.headers['Location'].split('?')[1], 'error=files')
        self.assertFalse(self.rfi.response_ids)
        self.assertEqual(self.rfi.state, 'submitted')

    def test_submittal_codes_reach_the_document_revision_through_document_control(self):
        self.login(self.engineer_user)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % self.revision_pdf.id).status_code, 200, 'the reviewed file')
        self.assertEqual(self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'C', 'comment': ''}).headers['Location'].split('?')[1],
                         'error=comment')
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'C', 'comment': 'Show the anti-vibration mounts.'})
        submittal = self.submittal
        self.assertEqual((submittal.state, submittal.review_code, submittal.court), ('reviewed', 'C', 'contractor'))
        self.assertEqual(self.revision.state, 'submitted', 'the code waits for document control')
        with self.assertRaises(AccessError):
            submittal.with_user(self.technical).action_apply_code()
        with self.assertRaises(UserError):
            submittal.with_user(self.manager).action_close()
        submittal.with_user(self.controller).action_apply_code()
        self.assertEqual((self.revision.state, submittal.code_applied), ('rejected', True))
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'document.consultant_code'),
                                                                   ('resource_id', '=', self.revision.id)]))
        with self.assertRaises(UserError):
            submittal.with_user(self.controller).action_apply_code()
        # Resubmission R01: a new revision, linked to the first submission, which is superseded.
        action = submittal.with_user(self.technical).action_resubmit()
        follow = self.env['jakh.submittal'].browse(action['res_id'])
        self.assertEqual(follow.previous_id, submittal)
        revision = self.env['jakh.document.revision'].with_user(self.technical).create({
            'document_id': self.revision.document_id.id, 'name': '01', 'summary': 'Mounts added', 'reviewer_id': self.controller.id,
            'due_date': fields.Date.today() + timedelta(days=14)})
        self.env['ir.attachment'].with_user(self.technical).create({'name': 'chiller-01.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
                                                                   'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit()
        follow.with_user(self.technical).write({'document_revision_id': revision.id})
        follow.with_user(self.technical).action_submit()
        self.assertEqual((submittal.state, follow.state, follow.court), ('superseded', 'submitted', 'engineer'))
        self.assertRegex(follow.name, r'^SUB-\d{4}$')
        self.post('/my/jakh/submittals/%s/review' % follow.id, {'code': 'B', 'comment': 'Note the access panel.'})
        follow.with_user(self.controller).action_apply_code()
        follow.with_user(self.manager).action_close()
        self.assertEqual((revision.state, revision.register_status, follow.state), ('approved', 'current', 'closed'),
                         'code B approves the revision without resubmission')

    def test_ncr_verification_and_independent_close(self):
        self.assertEqual(self.ncr._jakh_court(), 'engineer')
        self.env['ir.attachment'].with_user(self.quality).create({'name': 'repair.png', 'raw': PNG, 'mimetype': 'image/png',
                                                                 'res_model': self.ncr._name, 'res_id': self.ncr.id})
        with self.assertRaises(UserError):
            self.ncr.with_user(self.manager).action_close()
        self.login(self.engineer_user)
        self.assertEqual(self.post('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'not_accepted', 'comment': ''}).headers['Location'].split('?')[1],
                         'error=comment')
        self.post('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'not_accepted', 'comment': 'Surface still porous.'})
        self.assertEqual((self.ncr._jakh_court(), self.ncr.engineer_verification), ('contractor', 'not_accepted'))
        self.assertEqual(self.ncr.activity_ids.user_id, self.quality, 'the NCR owner acts on the answer')
        with self.assertRaises(UserError):
            self.ncr.with_user(self.manager).action_close()
        self.ncr.with_user(self.quality).action_request_verification()
        self.assertEqual(self.ncr._jakh_court(), 'engineer')
        self.post('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'verified', 'comment': ''})
        self.assertEqual(self.ncr.engineer_verification, 'verified')
        self.assertEqual(self.ncr.state, 'resolved', 'the Engineer never closes the case itself')
        with self.assertRaises(UserError):
            self.ncr.with_user(self.quality).action_close()
        self.ncr.with_user(self.manager).action_close()
        self.assertEqual(self.ncr.state, 'closed')

    def test_document_controller_records_a_response_received_by_letter(self):
        Record = self.env['jakh.response.record']
        values = {'res_model': 'jakh.rfi', 'res_id': self.rfi_structure.id, 'party_id': self.engineer.id, 'kind': 'answer',
                  'comment': 'Cover confirmed at 40 mm.', 'source_reference': 'ENG/LTR/0042', 'received_date': fields.Date.today()}
        with self.assertRaises(UserError):
            Record.with_user(self.controller).create({**values, 'letter': base64.b64encode(b'<html>no</html>').decode()}).action_apply()
        with self.assertRaises(AccessError):
            Record.with_user(self.technical).create({**values, 'letter': base64.b64encode(PDF).decode()}).action_apply()
        Record.with_user(self.controller).create({**values, 'letter': base64.b64encode(PDF).decode(), 'letter_name': 'ltr-0042.pdf'}).action_apply()
        response = self.rfi_structure.response_ids
        self.assertEqual((response.recorded_on_behalf, response.source_reference, response.user_id, response.member_id),
                         (True, 'ENG/LTR/0042', self.controller, self.env['jakh.project.party.member']))
        self.assertEqual((response.letter_id.mimetype, self.rfi_structure.state), ('application/pdf', 'answered'))
        self.login(self.engineer_user)
        page = self.url_open('/my/jakh/rfis/%s' % self.rfi_structure.id).text
        self.assertIn('ENG/LTR/0042', page, 'shown as recorded by the contractor from the letter')
        self.assertEqual(self.url_open('/my/jakh/files/%s' % response.letter_id.id).status_code, 200)

    def test_ball_in_court_and_my_court(self):
        self.env.cr.execute('UPDATE jakh_rfi SET due_date = %s WHERE id = %s', [fields.Date.today() - timedelta(days=3), self.rfi.id])
        self.env.invalidate_all()
        rows = self.env['jakh.ball.in.court'].with_user(self.manager).search([('project_id', '=', self.project.id)])
        self.assertEqual(set(rows.mapped('item_type')), {'rfi', 'submittal'})
        late = rows.filtered(lambda row: row.item_type == 'rfi' and row.res_id == self.rfi.id)
        self.assertEqual((late.court, late.days_late), ('engineer', 3))
        self.assertEqual(late.action_open()['res_id'], self.rfi.id)
        self.assertTrue(self.rfi.is_overdue)
        self.assertIn(self.rfi, self.env['jakh.rfi'].search([('is_overdue', '=', True)]))
        self.login(self.engineer_user)
        court = self.url_open('/my/jakh/court?overdue=1').text
        self.assertIn(self.rfi.name, court)
        self.assertNotIn(self.rfi_structure.name, court)
        self.login(self.mep_user)
        court = self.url_open('/my/jakh/court').text
        self.assertIn(self.rfi.name, court)
        self.assertNotIn(self.rfi_structure.name, court, 'sub-consultants see their own discipline')
        self.assertNotIn('/my/jakh/ncrs/', court, 'only the Engineer verifies NCRs')
