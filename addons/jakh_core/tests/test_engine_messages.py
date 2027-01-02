"""R45 (19 November 2026): the engine's access refusals in the reader's language.

Arabic screens showed the engine's refusals in English ("Uh-oh! Looks like you have stumbled upon some top-secret
records", "Sorry, you are not allowed to access this document", the multi-company notes): its catalogue has no Arabic
for them. jakh_core words them from its own catalogue; the checks themselves are the engine's and are unchanged.
In English the joking sentences say plainly what is refused and whom to ask (1 January 2027).
"""
import re

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

ARABIC = re.compile('[؀-ۿ]')
ENGLISH_SENTENCES = ('Uh-oh!', 'top-secret', 'freshly baked cookies', 'You are not allowed to', 'Sorry, you are not allowed',
                     'multi-company issue', 'No group currently allows', 'Contact your administrator', 'Blame the following',
                     'You do not have access', 'ask the administrator')


@tagged('post_install', '-at_install', 'jakh')
class TestEngineMessages(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.home = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'QA other company for refusals'})
        cls.hidden = cls.env['res.partner'].create({'name': 'QA partner of the other company', 'company_id': cls.other.id})
        cls.attachment = cls.env['ir.attachment'].create({'name': 'QA hidden file.txt', 'raw': b'fictional',
                                                         'res_model': 'res.partner', 'res_id': cls.hidden.id})
        cls.users = {}
        for lang in ('ar_001', 'en_US'):
            user = new_test_user(cls.env, login='qa.refusal.' + lang, groups='base.group_user')
            user.write({'lang': lang, 'company_ids': [Command.set(cls.home.ids)], 'company_id': cls.home.id})
            cls.users[lang] = user

    def refusal(self, lang, call):
        with self.assertRaises(AccessError) as caught:
            call(self.users[lang])
        return caught.exception.args[0]

    def assertArabicOnly(self, message):
        self.assertRegex(message, ARABIC)
        for sentence in ENGLISH_SENTENCES:
            self.assertNotIn(sentence, message)
        self.assertNotIn('Odoo', message)

    def test_model_refusal_reads_in_arabic(self):
        call = lambda user: self.env['ir.config_parameter'].with_user(user).with_context(lang=user.lang).search([])
        arabic = self.refusal('ar_001', call)
        self.assertArabicOnly(arabic)
        self.assertIn('ir.config_parameter', arabic, 'the technical model name stays for the administrator')
        english = self.refusal('en_US', call)
        self.assertIn("You are not allowed to access", english, 'English keeps the engine text')

    def test_record_refusal_reads_in_arabic_and_never_names_the_vendor(self):
        call = lambda user: self.hidden.with_user(user).with_context(lang=user.lang).read(['name'])
        arabic = self.refusal('ar_001', call)
        self.assertArabicOnly(arabic)
        english = self.refusal('en_US', call)
        for joke in ('Odoo', 'Uh-oh', 'top-secret', 'cookies', 'real life', 'Blame'):
            self.assertNotIn(joke, english)
        self.assertIn('You do not have access to this.', english)
        self.assertIn(self.users['en_US'].name, english)
        self.assertIn('ask the administrator', english, 'the message says whom to ask')

    def test_attachment_refusal_reads_in_arabic(self):
        call = lambda user: self.attachment.with_user(user).with_context(lang=user.lang).read(['name'])
        arabic = self.refusal('ar_001', call)
        self.assertArabicOnly(arabic)
        self.assertIn('Sorry, you are not allowed to access this document', self.refusal('en_US', call))

    def test_checks_are_unchanged(self):
        """The same people are refused and allowed as before: only the words change."""
        self.assertEqual(self.env['res.partner'].with_user(self.users['ar_001']).search_count([('id', '=', self.hidden.id)]), 0)
        own = self.env['res.partner'].create({'name': 'QA partner of the home company', 'company_id': self.home.id})
        self.assertEqual(own.with_user(self.users['ar_001']).read(['name'])[0]['name'], 'QA partner of the home company')
