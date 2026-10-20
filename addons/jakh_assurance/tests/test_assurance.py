from datetime import timedelta
from freezegun import freeze_time
from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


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
