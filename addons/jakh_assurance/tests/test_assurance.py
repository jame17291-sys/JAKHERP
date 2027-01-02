import io
from datetime import timedelta
from freezegun import freeze_time
from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes
from PIL import Image
from odoo.addons.mail.tools.discuss import Store


def preview_png():
    """A small PNG, as the web client saves it on a PDF or video file (/mail/attachment/update_thumbnail)."""
    stream = io.BytesIO()
    Image.new('RGB', (4, 4), (0, 128, 128)).save(stream, format='PNG')
    return BinaryBytes(stream.getvalue())


@tagged('post_install', '-at_install', 'jakh')
class TestJakhAssurance(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.author = new_test_user(cls.env, login='jakh.document.author', groups='jakh_core.group_technical')
        cls.reviewer = new_test_user(cls.env, login='jakh.document.reviewer', groups='jakh_core.group_quality')
        cls.project = cls.env['project.project'].create({'name': 'QA Assurance Project', 'company_id': cls.env.company.id, 'privacy_visibility': 'employees'})
        cls.document = cls.env['jakh.document'].with_user(cls.author).create({'name': 'Foundation Drawing', 'code': 'DRW-QA-01', 'project_id': cls.project.id})

    def _file(self, model, record):
        return self.env['ir.attachment'].with_user(self.author).create({
            'name': 'QA evidence.txt', 'res_model': model, 'res_id': record.id,
            'raw': b'Synthetic QA fixture only', 'mimetype': 'text/plain',
        })

    def test_revision_approval_and_attachment_lock(self):
        revision = self.env['jakh.document.revision'].with_user(self.author).create({
            'document_id': self.document.id, 'name': 'A', 'summary': 'Initial issue',
            'reviewer_id': self.reviewer.id, 'due_date': fields.Date.today(),
        })
        with self.assertRaises(ValidationError):
            revision.action_submit()
        attachment = self._file(revision._name, revision)
        revision.action_submit()
        with self.assertRaises(ValidationError):
            attachment.write({'name': 'changed.txt'})
        revision.with_user(self.reviewer).action_approve()
        self.assertEqual(revision.state, 'approved')
        self.assertEqual(revision.approved_by_id, self.reviewer)
        with self.assertRaises(ValidationError):
            attachment.unlink()
        with self.assertRaises(ValidationError):
            revision.write({'summary': 'overwritten'})
        with self.assertRaises(AccessError):
            revision.write({'state': 'draft'})

    def test_project_manager_records_but_does_not_decide(self):
        """Owner decision of 1 January 2027: accepting, verifying and closing stay with quality staff and directors."""
        manager = new_test_user(self.env, login='jakh.case.manager', groups='jakh_core.group_project_manager')
        start = fields.Datetime.now() + timedelta(days=1)
        for kind in ('inspection', 'ncr', 'permit', 'incident', 'snag'):
            case = self.env['jakh.assurance.case'].with_user(manager).create({
                'name': 'Synthetic ' + kind, 'kind': kind, 'project_id': self.project.id, 'due_date': fields.Date.today(),
                'description': '<p>QA finding</p>', 'permit_start': kind == 'permit' and start,
                'permit_end': kind == 'permit' and start + timedelta(hours=8)})
            case.write({'name': case.name + ', corrected'})
            case.action_submit()
            for decision in ('action_start', 'action_close', 'action_cancel'):
                with self.assertRaises(AccessError):
                    getattr(case, decision)()
            self.assertEqual(case.state, 'submitted')
        with self.assertRaises(AccessError):
            self.document.with_user(manager).write({'name': 'Project managers do not register documents'})

    def test_quality_action_independent_verification(self):
        case = self.env['jakh.assurance.case'].with_user(self.author).create({
            'name': 'Synthetic NCR', 'kind': 'ncr', 'project_id': self.project.id,
            'due_date': fields.Date.today(), 'description': '<p>QA inspection finding</p>',
        })
        case.action_submit()
        case.with_user(self.reviewer).action_start()
        case.write({'resolution': '<p>QA corrective action</p>'})
        case.action_resolve()
        with self.assertRaises(ValidationError):
            case.with_user(self.reviewer).action_close()
        attachment = self._file(case._name, case)
        case.with_user(self.reviewer).action_close()
        self.assertEqual(case.state, 'closed')
        with self.assertRaises(ValidationError):
            attachment.unlink()

    def test_lifecycle_fields_not_rpc_writeable(self):
        with self.assertRaises(AccessError):
            self.env['jakh.document.revision'].with_user(self.author).create({
                'document_id': self.document.id, 'name': 'B', 'summary': 'Unsafe direct approval',
                'reviewer_id': self.reviewer.id, 'due_date': fields.Date.today(), 'state': 'approved',
            })

    def _revision(self, name):
        return self.env['jakh.document.revision'].with_user(self.author).create({
            'document_id': self.document.id, 'name': name, 'summary': 'Reviewed attachment regression',
            'reviewer_id': self.reviewer.id, 'due_date': fields.Date.today()})

    def test_context_defaults_cannot_forge_revision_or_assurance_lifecycle(self):
        for model, names in {
            'jakh.document.revision': ('state', 'submitted_at', 'completed_at', 'approved_by_id'),
            'jakh.assurance.case': ('state', 'submitted_at', 'resolved_at', 'closed_at', 'verified_by_id'),
        }.items():
            records = self.env[model].with_user(self.author)
            for name in names:
                for value in (False, 'approved' if name == 'state' else 1):
                    with self.subTest(model=model, name=name, value=value), self.assertRaises(AccessError), self.cr.savepoint():
                        records.with_context(**{'default_' + name: value}).create({})

    def test_attachment_relink_checks_destination_and_context_defaults(self):
        approved = self._revision('LOCKED')
        self._file(approved._name, approved)
        approved.action_submit(); approved.with_user(self.reviewer).action_approve()
        draft = self._revision('DRAFT')
        attachment = self._file(draft._name, draft)
        for values in ({'res_id': approved.id}, {'res_model': approved._name, 'res_id': approved.id}):
            with self.subTest(values=values), self.assertRaises(ValidationError), self.cr.savepoint():
                attachment.write(values)
        self.assertEqual(attachment.res_id, draft.id)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['ir.attachment'].with_user(self.author).with_context(
                default_res_model=approved._name, default_res_id=approved.id).create({'name': 'Context upload', 'raw': b'fixture'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['ir.attachment'].with_user(self.author).with_context(
                default_res_model=draft._name, default_res_id=draft.id, default_public=True).create({'name': 'Public default', 'raw': b'fixture'})
        private = self.env['ir.attachment'].with_user(self.author).with_context(
            default_res_model=draft._name, default_res_id=draft.id).create({'name': 'Private fixture', 'raw': b'fixture'})
        self.assertFalse(private.public)
        upload = self.env['ir.attachment'].with_user(self.author).create({'name': 'Unlinked upload', 'raw': b'fixture', 'public': True})
        upload.write({'res_model': draft._name, 'res_id': draft.id})
        self.assertFalse(upload.public)
        with self.assertRaises(AccessError), self.cr.savepoint():
            upload.write({'public': True})

    def test_permit_start_and_expiry_are_enforced_at_the_transition(self):
        now = fields.Datetime.to_datetime('2026-10-16 08:00:00')
        values = {'name': 'Future permit', 'kind': 'permit', 'project_id': self.project.id,
                  'due_date': now.date(), 'description': '<p>Synthetic permit</p>',
                  'permit_start': now + timedelta(hours=1), 'permit_end': now + timedelta(hours=2)}
        permit = self.env['jakh.assurance.case'].with_user(self.reviewer).create(values)
        expired = self.env['jakh.assurance.case'].with_user(self.reviewer).create({**values, 'name': 'Expired permit'})
        permit.action_submit(); expired.action_submit()
        with freeze_time(now), self.assertRaises(ValidationError), self.cr.savepoint():
            permit.action_start()
        with freeze_time(now + timedelta(hours=1)):
            permit.action_start()
        self.assertEqual(permit.state, 'in_progress')
        with freeze_time(now + timedelta(hours=2)), self.assertRaises(ValidationError), self.cr.savepoint():
            expired.action_start()

    def test_turnaround_average_excludes_pending_but_retains_zero_day_completions(self):
        with freeze_time('2026-10-01 08:00:00'):
            completed = self._revision('AVG-5'); self._file(completed._name, completed); completed.action_submit()
        with freeze_time('2026-10-03 08:00:00'):
            pending = self._revision('AVG-PENDING'); self._file(pending._name, pending); pending.action_submit()
        with freeze_time('2026-10-06 08:00:00'):
            completed.with_user(self.reviewer).action_approve()
            immediate = self._revision('AVG-0'); self._file(immediate._name, immediate); immediate.action_submit()
            immediate.with_user(self.reviewer).action_approve()
        revisions = completed | pending | immediate
        domain = [('id', 'in', revisions.ids)]
        self.assertEqual(revisions._read_group(domain, [], ['cycle_days:avg', '__count']), [(2.5, 3)])
        self.assertEqual(revisions._read_group(domain, [], ['__count']), [(3,)])
        self.assertEqual(revisions._read_grouping_sets(domain, [[]], ['cycle_days:avg', '__count']), [[(2.5, 3)]])
        with freeze_time('2026-10-08 08:00:00'):
            pending.invalidate_recordset(['pending_days'])
            self.assertEqual(pending.pending_days, 5)

    def test_opening_a_locked_record_reads_its_files_and_never_changes_them(self):
        """R44 fix: opening a submitted revision showed "Files on locked controlled records are immutable". The form reads
        (web_read with the form's own fields) and the chatter's file list both work; the files are marked locked so the
        web client does not save a preview on them; every change to them, a preview included, is still refused."""
        draft = self._revision('OPEN-DRAFT')
        draft_file = self.env['ir.attachment'].with_user(self.author).create({
            'name': 'Draft drawing.pdf', 'res_model': draft._name, 'res_id': draft.id,
            'raw': b'%PDF-1.4 synthetic draft drawing', 'mimetype': 'application/pdf'})
        locked = self._revision('OPEN-LOCKED')
        drawing = self.env['ir.attachment'].with_user(self.author).create({
            'name': 'Issued drawing.pdf', 'res_model': locked._name, 'res_id': locked.id,
            'raw': b'%PDF-1.4 synthetic issued drawing', 'mimetype': 'application/pdf'})
        locked.action_submit()
        self.env.flush_all()
        before = drawing.read(['write_date', 'checksum', 'name'])[0]
        reviewer = locked.with_user(self.reviewer)
        form = reviewer.get_views([(False, 'form')])
        spec = {name: {} for name in form['models'][locked._name]['fields']}
        [values] = reviewer.web_read(spec)
        self.assertEqual((values['id'], values['state']), (locked.id, 'submitted'))
        thread = Store().add(reviewer, '_store_thread_fields', as_thread=True, fields_params={
            'request_list': ['attachments'], 'chatter_fields': True})._build_result()
        files = {row['id']: row for row in thread['ir.attachment']}
        self.assertIs(files[drawing.id]['jakh_locked'], True)
        self.assertFalse(files[drawing.id]['has_thumbnail'])
        draft_files = Store().add(draft_file.with_user(self.author), '_store_attachment_fields')._build_result()
        self.assertIs(draft_files['ir.attachment'][0]['jakh_locked'], False)
        self.env.flush_all()
        self.assertEqual(drawing.read(['write_date', 'checksum', 'name'])[0], before)
        for change in ({'thumbnail': preview_png()}, {'raw': b'changed'}, {'name': 'Renamed.pdf'}):
            with self.subTest(change=list(change)), self.assertRaisesRegex(ValidationError, ('لا يمكن تعديل الملفات' if self.env.lang == 'ar_001' else 'immutable')), self.cr.savepoint():
                drawing.with_user(self.author).write(change)
        with self.assertRaisesRegex(ValidationError, ('لا يمكن تعديل الملفات' if self.env.lang == 'ar_001' else 'immutable')), self.cr.savepoint():
            drawing.with_user(self.author).unlink()
        # A file on a draft may still get its preview.
        draft_file.with_user(self.author).write({'thumbnail': preview_png()})
        self.assertTrue(draft_file.has_thumbnail)
