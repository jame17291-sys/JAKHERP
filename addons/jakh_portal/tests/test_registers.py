"""RFIs, submittals and NCR verification through the consultant portal and by letter; synthetic DB only."""
import base64
import re
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import quote

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import PDF, PNG, PortalCase

ARABIC_NAME = 'رد المهندس.pdf'


@tagged('post_install', '-at_install', 'jakh')
class TestContractRegisters(PortalCase):

    def test_rfis_are_numbered_on_submission_with_a_due_date(self):
        self.assertRegex(self.rfi.name, r'^RFI-\d{4}$')
        self.assertNotEqual(self.rfi.name, self.rfi_structure.name)
        self.assertEqual({self.rfi.name, self.rfi_structure.name}, {'RFI-0001', 'RFI-0002'}, 'each project counts its own')
        self.assertFalse(re.match(r'^RFI-', self.rfi_draft.name), 'a draft has no number yet')
        # Another project of the same company starts at 0001: its Engineer sees no gaps from this one.
        self.appoint(self.other_project, self.engineer_firm, 'engineer')
        other = self.env['jakh.rfi'].with_user(self.technical).create({
            'subject': 'Other tower question', 'project_id': self.other_project.id, 'question': 'Which level?'})
        other.action_submit()
        self.assertEqual(other.name, 'RFI-0001')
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
                           files=[('files', (ARABIC_NAME, PDF, 'application/pdf')), ('files', ('site.png', PNG, 'image/png'))])
        self.assertEqual(answer.status_code, 303)
        rfi = self.rfi
        self.assertEqual((rfi.state, rfi.court, rfi.answer, rfi.answered_days_late), ('answered', 'contractor', 'The schedule governs: 150 mm.', 0))
        self.assertTrue(rfi.due_date, 'the due date stays as evidence after the answer')
        official = rfi.response_ids.filtered(lambda response: response.kind == 'answer')
        self.assertEqual((official.user_id, official.party_id, official.member_id), (self.engineer_user, self.engineer, self.engineer_member))
        self.assertEqual(sorted(official.attachment_ids.mapped('mimetype')), ['application/pdf', 'image/png'])
        self.assertFalse(any(official.attachment_ids.mapped('public')))
        self.assertEqual(rfi.activity_ids.filtered(lambda activity: ('ردّ' if self.manager.lang == 'ar_001' else 'answered') in activity.summary).user_id, self.manager)
        self.assertEqual(self.post('/my/jakh/rfis/%s/answer' % rfi.id, {'comment': 'Again'}).status_code, 404, 'one official answer')
        pdf = official.attachment_ids.filtered(lambda attachment: attachment.mimetype == 'application/pdf')
        download = self.url_open('/my/jakh/files/%s' % pdf.id)
        self.assertEqual((download.status_code, download.headers['X-Content-Type-Options']), (200, 'nosniff'))
        self.assertIn('attachment', download.headers['Content-Disposition'])
        self.assertIn("filename*=UTF-8''" + quote(ARABIC_NAME, safe=''), download.headers['Content-Disposition'],
                      'an Arabic file name downloads as written')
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

    def test_possible_impact_needs_a_change_event_or_a_reason_to_close(self):
        """Demo test 18 Dec 2026, item 9: an RFI whose cost or time impact is possible closed with no change
        event and no reason. Possible impact now needs one or the other, as certain impact does."""
        rfi = self.env['jakh.rfi'].with_user(self.technical).create({
            'subject': 'Ceiling void depth', 'project_id': self.project.id, 'discipline_id': self.mep.id,
            'question': 'Is 450 mm enough for the duct crossing?', 'time_impact': 'possible',
            'manager_id': self.manager.id})
        rfi.action_submit()
        rfi.sudo()._jakh_move(state='answered', court='contractor', answer='Use 500 mm.')
        with self.assertRaises(UserError):
            rfi.with_user(self.manager).action_close()
        rfi.with_user(self.manager).write({'closing_note': 'The extra 50 mm fits within the agreed ceiling level.'})
        rfi.with_user(self.manager).action_close()
        self.assertEqual(rfi.state, 'closed')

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

    def revision_of(self, document, name, chatter_file=False):
        """A submitted revision of a controlled document, reviewed by the document controller."""
        revision = self.env['jakh.document.revision'].with_user(self.technical).create({
            'document_id': document.id, 'name': name, 'summary': 'Revision %s' % name, 'reviewer_id': self.controller.id,
            'due_date': fields.Date.today() + timedelta(days=14)})
        self.env['ir.attachment'].with_user(self.technical).create({'name': '%s-%s.pdf' % (document.code, name), 'raw': PDF,
                                                                   'mimetype': 'application/pdf', 'res_model': revision._name,
                                                                   'res_id': revision.id})
        if chatter_file:
            revision.with_user(self.technical).message_post(body='Checker markup, internal', attachments=[('internal-check.pdf', PDF)])
        revision.action_submit()
        return revision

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
        with self.assertRaises(UserError):
            submittal.with_user(self.technical).action_resubmit()  # the C code must reach the revision first
        submittal.with_user(self.controller).action_apply_code()
        self.assertEqual((self.revision.state, submittal.code_applied), ('rejected', True))
        self.assertTrue(self.env['jakh.audit.event'].search_count([('operation', '=', 'document.consultant_code'),
                                                                   ('resource_id', '=', self.revision.id)]))
        with self.assertRaises(UserError):
            submittal.with_user(self.controller).action_apply_code()
        # Resubmission R01: a later revision of the same document, linked to the first submission, which is superseded.
        action = submittal.with_user(self.technical).action_resubmit()
        follow = self.env['jakh.submittal'].browse(action['res_id'])
        self.assertEqual(follow.previous_id, submittal)
        other = self.env['jakh.document'].with_user(self.technical).create({
            'name': 'Pump data sheet', 'code': 'PRT-SUB-002', 'project_id': self.project.id, 'kind': 'submittal'})
        follow.with_user(self.technical).write({'document_revision_id': self.revision_of(other, '03').id})
        with self.assertRaises(UserError):
            follow.with_user(self.technical).action_submit()  # another document is not a resubmission
        revision = self.revision_of(self.revision.document_id, '01', chatter_file=True)
        follow.with_user(self.technical).write({'document_revision_id': revision.id})
        follow.with_user(self.technical).action_submit()
        self.assertEqual((submittal.state, follow.state, follow.court), ('superseded', 'submitted', 'engineer'))
        self.assertEqual(follow.name, submittal.name + '-R01', 'one number with its revisions')
        # The Engineer gets the revision's document, never a file posted in its internal chatter.
        markup = self.env['ir.attachment'].search([('res_model', '=', revision._name), ('res_id', '=', revision.id),
                                                   ('name', '=', 'internal-check.pdf')])
        self.assertTrue(markup)
        page = self.url_open('/my/jakh/submittals/%s' % follow.id).text
        self.assertIn('PRT-SUB-001-01.pdf', page)
        self.assertNotIn('internal-check.pdf', page)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % markup.id).status_code, 404)
        self.post('/my/jakh/submittals/%s/review' % follow.id, {'code': 'B', 'comment': 'Note the access panel.'})
        follow.with_user(self.controller).write({'conditions_action': 'Access panel included in the installation instruction.'})
        follow.with_user(self.controller).action_acknowledge_conditions()
        follow.with_user(self.controller).action_apply_code()
        follow.with_user(self.manager).action_close()
        self.assertEqual((revision.state, revision.register_status, follow.state), ('approved', 'current', 'closed'),
                         'code B approves the revision without resubmission')
        # The Employer side reads approved submittals only.
        self.login(self.client_user)
        self.assertEqual(self.url_open('/my/jakh/submittals/%s' % follow.id).status_code, 200)
        self.assertEqual(self.url_open('/my/jakh/submittals/%s' % submittal.id).status_code, 404, 'a C-coded submission stays with the consultants')
        register = self.url_open('/my/jakh/projects/%s/submittals' % self.project.id).text
        self.assertIn(follow.name, register)
        self.assertNotIn('>%s<' % submittal.name, register)

    def test_the_register_cannot_decide_a_revision_the_engineer_holds(self):
        """The internal reviewer approving or rejecting the revision would make it current before, or
        against, the Engineer's code, and the submittal could then never be closed."""
        Revision = self.revision.with_user(self.controller)
        for action in ('action_approve', 'action_reject'):
            with self.subTest(action=action), self.assertRaises(UserError):
                getattr(Revision, action)()
        later = self.revision_of(self.revision.document_id, '01')
        with self.assertRaises(UserError):
            later.with_user(self.controller).action_approve()  # an earlier revision is still with the Engineer
        self.login(self.engineer_user)
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'A', 'comment': ''})
        self.assertEqual((self.submittal.state, self.revision.state), ('reviewed', 'submitted'))
        with self.assertRaises(UserError):
            Revision.action_approve()  # coded, not yet applied: still the Engineer's decision
        self.submittal.with_user(self.controller).action_apply_code()
        self.assertEqual((self.revision.state, self.revision.register_status, self.revision.approved_by_id),
                         ('approved', 'current', self.controller))
        self.submittal.with_user(self.manager).action_close()
        self.assertEqual(self.submittal.state, 'closed')
        # Once the Engineer's code is applied, the register decides a later revision as usual and keeps it current.
        newest = self.revision_of(self.revision.document_id, '02')
        newest.with_user(self.controller).action_approve()
        self.assertEqual((newest.register_status, self.revision.register_status), ('current', 'superseded'))
        # Revision 01 is older than the approved 02: it cannot go to the Engineer any more.
        stale = self.env['jakh.submittal'].with_user(self.technical).create({
            'subject': 'Chillers again', 'project_id': self.project.id, 'document_revision_id': later.id})
        with self.assertRaises(UserError):
            stale.action_submit()
        # Nothing holds it now: the register's reviewer decides it.
        later.with_user(self.controller).action_reject()
        self.assertEqual(newest.register_status, 'current')
        self.login(self.client_user)
        self.assertEqual(self.url_open('/my/jakh/submittals/%s' % self.submittal.id).status_code, 200, 'an approved submittal')
        self.assertEqual(self.url_open('/my/jakh/files/%s' % self.revision_pdf.id).status_code, 200)

    def test_code_r_takes_the_document_for_record_without_approving_it(self):
        self.login(self.engineer_user)
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'R', 'comment': 'Taken for record.'})
        self.submittal.with_user(self.controller).action_apply_code()
        self.assertEqual((self.revision.state, self.revision.register_status, self.submittal.code_applied),
                         ('submitted', 'review', True), 'the Engineer approved nothing')
        self.assertFalse(self.revision.approved_by_id)
        self.submittal.with_user(self.manager).action_close()
        # The contractor's own reviewer now decides it in the register.
        self.revision.with_user(self.controller).action_approve()
        self.assertEqual((self.revision.state, self.revision.approved_by_id), ('approved', self.controller))

    def test_a_d_coded_submittal_can_be_closed_without_resubmission(self):
        self.login(self.engineer_user)
        self.post('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'D', 'comment': 'Wrong manufacturer.'})
        submittal = self.submittal
        submittal.with_user(self.controller).action_apply_code()
        follow = self.env['jakh.submittal'].browse(submittal.with_user(self.technical).action_resubmit()['res_id'])
        follow.with_user(self.technical).write({'closing_note': 'Started by mistake'})
        follow.with_user(self.technical).action_void()
        with self.assertRaises(UserError):
            submittal.with_user(self.manager).action_close()  # C and D close only with a reason
        submittal.with_user(self.manager).write({'closing_note': 'Item omitted from the works by instruction EI-12.'})
        submittal.with_user(self.manager).action_close()
        self.assertEqual((submittal.state, submittal.court), ('closed', 'none'))

    def test_ncr_verification_and_independent_close(self):
        self.assertEqual(self.ncr._jakh_court(), 'engineer')
        repair = self.env['ir.attachment'].with_user(self.quality).create({'name': 'repair.png', 'raw': PNG, 'mimetype': 'image/png',
                                                                          'res_model': self.ncr._name, 'res_id': self.ncr.id})
        self.ncr.with_user(self.quality).message_post(body='Internal note', attachments=[('qa-internal.pdf', PDF)])
        note = self.env['ir.attachment'].search([('res_model', '=', self.ncr._name), ('res_id', '=', self.ncr.id),
                                                 ('name', '=', 'qa-internal.pdf')])
        with self.assertRaises(UserError):
            self.ncr.with_user(self.manager).action_close()
        with self.assertRaises(UserError):
            self.ncr.with_user(self.quality).write({'share_with_parties': False})  # unsharing would skip the Engineer
        self.login(self.engineer_user)
        page = self.url_open('/my/jakh/ncrs/%s' % self.ncr.id).text
        self.assertIn('repair.png', page, 'the Engineer verifies with the evidence')
        self.assertNotIn('qa-internal.pdf', page)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % repair.id).status_code, 200)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % note.id).status_code, 404)
        self.assertEqual(self.post('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'not_accepted', 'comment': ''}).headers['Location'].split('?')[1],
                         'error=comment')
        self.post('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'not_accepted', 'comment': 'Surface still porous.'})
        self.assertEqual((self.ncr._jakh_court(), self.ncr.engineer_verification), ('contractor', 'not_accepted'))
        self.assertEqual(self.ncr.activity_ids.user_id, self.quality, 'the NCR owner acts on the answer')
        with self.assertRaises(UserError):
            self.ncr.with_user(self.manager).action_close()
        with self.assertRaises(UserError):
            self.ncr.with_user(self.quality).write({'share_with_parties': False})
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
        # Sent 20 days ago and due 13 days ago; the letter arrived 3 days ago, typed in today.
        today = fields.Date.today()
        self.env.cr.execute('UPDATE jakh_rfi SET submitted_at = %s, due_date = %s WHERE id = %s',
                            [fields.Datetime.now() - timedelta(days=20), today - timedelta(days=13), self.rfi_structure.id])
        self.env.invalidate_all()
        Record = self.env['jakh.response.record']
        values = {'res_model': 'jakh.rfi', 'res_id': self.rfi_structure.id, 'party_id': self.engineer.id, 'kind': 'answer',
                  'comment': 'Cover confirmed at 40 mm.', 'source_reference': 'ENG/LTR/0042', 'received_date': today - timedelta(days=3)}
        with self.assertRaises(UserError):
            Record.with_user(self.controller).create({**values, 'letter': base64.b64encode(b'<html>no</html>').decode()}).action_apply()
        with self.assertRaises(AccessError):
            Record.with_user(self.technical).create({**values, 'letter': base64.b64encode(PDF).decode()}).action_apply()
        for received in (today + timedelta(days=1), today - timedelta(days=30)):
            with self.subTest(received=received), self.assertRaises(UserError):
                Record.with_user(self.controller).create({**values, 'received_date': received,
                                                          'letter': base64.b64encode(PDF).decode()}).action_apply()
        view_as = SimpleNamespace(session={'jakh_view_as': {'origin_uid': self.env.uid}})
        with patch('odoo.addons.jakh_portal.wizard.response_record.request', view_as):
            Record.with_user(self.controller).create({**values, 'letter': base64.b64encode(PDF).decode(), 'letter_name': 'ltr-0042.pdf'}).action_apply()
        response = self.rfi_structure.response_ids
        self.assertEqual((response.recorded_on_behalf, response.source_reference, response.user_id, response.member_id),
                         (True, 'ENG/LTR/0042', self.controller, self.env['jakh.project.party.member']))
        self.assertEqual((response.letter_id.mimetype, self.rfi_structure.state), ('application/pdf', 'answered'))
        self.assertTrue(response.recorded_in_view_as, 'recorded while an administrator viewed as a designation')
        rfi = self.rfi_structure
        self.assertEqual((rfi.answered_at.date(), rfi.answered_days_late, rfi.due_date),
                         (today - timedelta(days=3), 10, today - timedelta(days=13)), 'dated from the letter, lateness kept')
        self.login(self.engineer_user)
        page = self.url_open('/my/jakh/rfis/%s' % self.rfi_structure.id).text
        self.assertIn('ENG/LTR/0042', page, 'shown as recorded by the contractor from the letter')
        self.assertEqual(self.url_open('/my/jakh/files/%s' % response.letter_id.id).status_code, 200)

    def test_rfi_files_are_locked_once_sent(self):
        Rfi = self.env['jakh.rfi'].with_user(self.technical)
        upload = self.env['ir.attachment'].with_user(self.technical).create({'name': 'sketch.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
                                                                             'res_model': 'jakh.rfi', 'res_id': 0})
        rfi = Rfi.create({'subject': 'Stair nosing', 'project_id': self.project.id, 'question': 'Which nosing profile?',
                          'attachment_ids': [Command.link(upload.id)]})
        self.assertEqual((upload.res_model, upload.res_id), ('jakh.rfi', rfi.id), 'the form upload belongs to the RFI')
        upload.with_user(self.technical).write({'name': 'sketch-a.pdf'})  # a draft may still change
        rfi.action_submit()
        with self.assertRaises(ValidationError):
            upload.with_user(self.technical).write({'raw': b'%PDF-1.4 replaced'})
        with self.assertRaises(ValidationError):
            upload.with_user(self.technical).unlink()

    def test_internal_follow_ups_use_the_readers_language(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.manager.lang = 'en_US'
        self.engineer_user.write({'lang': 'ar_001'})
        self.login(self.engineer_user)
        self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'The schedule governs.'})
        activity = self.rfi.activity_ids
        self.assertEqual(activity.user_id, self.manager)
        self.assertIn('answered', activity.summary, 'the project manager reads English, whatever the Engineer uses')

    def test_view_as_opening_is_not_the_party_opening(self):
        self.authenticate(self.engineer_user.login, self.engineer_user.login,
                          session_extra={'jakh_view_as': {'origin_uid': self.manager.id, 'demo_uid': self.engineer_user.id}})
        self.assertEqual(self.url_open('/my/jakh/rfis/%s' % self.rfi.id).status_code, 200)
        self.assertFalse(self.env['jakh.audit.event'].search_count([('operation', '=', 'portal.first_opened'),
                                                                    ('resource_id', '=', self.rfi.id)]))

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
