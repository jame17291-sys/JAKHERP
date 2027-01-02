"""Faults found while filming the training lessons (1 January 2027): drawings by their number, the revision file on the new
form, and a preview that reaches the server after the record was locked."""
from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaults(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.author = new_test_user(cls.env, login='film.author', groups='jakh_core.group_technical')
        cls.reviewer = new_test_user(cls.env, login='film.reviewer', groups='jakh_core.group_quality')
        cls.project = cls.env['project.project'].create({
            'name': 'Filming', 'company_id': cls.env.company.id, 'privacy_visibility': 'employees'})
        cls.document = cls.env['jakh.document'].with_user(cls.author).create({
            'name': 'Foundation plan', 'code': 'DRW-FILM-07', 'project_id': cls.project.id})

    def revision(self, **values):
        return self.env['jakh.document.revision'].with_user(self.author).create({
            'document_id': self.document.id, 'name': 'B', 'summary': 'Issue', 'reviewer_id': self.reviewer.id,
            'due_date': fields.Date.today(), **values})

    def upload(self, name='drawing.pdf'):
        # As the upload box on an unsaved form leaves it: no record yet.
        return self.env['ir.attachment'].with_user(self.author).create({
            'name': name, 'raw': b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer<<>>\n%%EOF\n', 'mimetype': 'application/pdf', 'res_model': 'jakh.document.revision', 'res_id': 0})

    def test_a_drawing_is_found_by_its_number(self):
        revision = self.revision()
        self.assertIn('DRW-FILM-07', revision.display_name)
        self.assertIn('B', revision.display_name)
        for words in ('DRW-FILM-07', 'film-07', 'Foundation plan'):
            with self.subTest(words=words):
                self.assertIn(revision.id, [row[0] for row in self.env['jakh.document.revision'].name_search(words)])

    def test_the_file_is_attached_on_the_new_form(self):
        file = self.upload()
        revision = self.revision(upload_ids=[Command.set(file.ids)])
        self.assertEqual((file.res_id, revision.attachment_ids, revision.upload_ids), (revision.id, file, file))
        other = self.upload('details.pdf')
        revision.write({'upload_ids': [Command.link(other.id)]})
        self.assertEqual(revision.attachment_ids, file | other)
        revision.write({'upload_ids': [Command.unlink(other.id)]})
        self.assertFalse(other.exists())
        revision.action_submit()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            file.write({'name': 'changed.pdf'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            revision.write({'upload_ids': [Command.clear()]})
        self.assertTrue(file.exists())

    def test_a_late_preview_of_a_locked_file_is_dropped_quietly(self):
        revision = self.revision(upload_ids=[Command.set(self.upload().ids)])
        file = revision.attachment_ids
        self.assertEqual(file.mimetype, 'application/pdf')
        preview = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
        self.author.password = 'film-author-password'
        self.authenticate('film.author', 'film-author-password')
        self.make_jsonrpc_request('/mail/attachment/update_thumbnail', {'attachment_id': file.id, 'thumbnail': preview})
        self.assertTrue(file.sudo().thumbnail, 'A draft keeps its preview')
        file.sudo().thumbnail = False
        revision.action_submit()
        self.make_jsonrpc_request('/mail/attachment/update_thumbnail', {'attachment_id': file.id, 'thumbnail': preview})
        self.env.invalidate_all()
        self.assertFalse(file.sudo().thumbnail, 'The locked file is unchanged')
