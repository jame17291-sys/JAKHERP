"""The action owner of a letter records the reply, where the company chose so (2 January 2027)."""
from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestLetterReply(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.controller = new_test_user(cls.env, login='letters.controller', groups='jakh_core.group_document_controller')
        cls.owner = new_test_user(cls.env, login='letters.owner', groups='jakh_core.group_project_manager')
        cls.other = new_test_user(cls.env, login='letters.other', groups='jakh_core.group_project_manager')
        cls.project = cls.env['project.project'].create({
            'name': 'Letters project', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        contact = cls.env['res.partner'].create({'name': 'Letters consultant', 'is_company': True})
        cls.party = cls.env['jakh.project.party'].create({'project_id': cls.project.id, 'partner_id': contact.id, 'role': 'engineer'})
        cls.letter = cls.env['jakh.project.correspondence'].with_user(cls.controller).create({
            'subject': 'Slab pour, zone 1', 'project_id': cls.project.id, 'kind': 'letter', 'direction': 'incoming', 'channel': 'hand',
            'party_id': cls.party.id, 'source_reference': 'CON-17', 'sent_received_at': fields.Datetime.subtract(fields.Datetime.now(), days=2),
            'responsible_id': cls.owner.id, 'due_date': fields.Date.context_today(cls.project)})
        cls.evidence(cls.controller, cls.letter)
        cls.letter.action_register()

    @classmethod
    def evidence(cls, user, record):
        cls.env['ir.attachment'].with_user(user).create({
            'name': 'letter.pdf', 'raw': b'%PDF-1.4 synthetic', 'res_model': record._name, 'res_id': record.id})

    def reply(self, user):
        action = self.letter.with_user(user).action_new_reply()
        form = Form(self.env[action['res_model']].with_user(user).with_context(action['context']))
        form.source_reference = 'JAKH-18'
        form.sent_received_at = fields.Datetime.now()
        return form.save()

    def test_the_action_owner_records_and_registers_the_reply(self):
        self.assertFalse(self.letter.with_user(self.owner).can_answer)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.reply(self.owner)
        self.company.jakh_action_owner_replies = True
        self.env.invalidate_all()
        self.assertTrue(self.letter.with_user(self.owner).can_answer)
        reply = self.reply(self.owner)
        self.evidence(self.owner, reply)
        reply.action_register()
        self.assertEqual((reply.state, reply.registered_by_id, self.letter.answered), ('registered', self.owner, True))

    def test_nobody_else_gains_it(self):
        self.company.jakh_action_owner_replies = True
        self.env.invalidate_all()
        self.assertFalse(self.letter.with_user(self.other).can_answer)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.reply(self.other)
        for refused in (lambda: self.letter.with_user(self.owner).write({'subject': 'Changed'}),
                        lambda: self.letter.with_user(self.owner).copy(),
                        lambda: self.letter.with_user(self.owner).unlink()):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                refused()
