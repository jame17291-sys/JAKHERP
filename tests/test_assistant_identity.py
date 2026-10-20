"""Future assistant presentation must preserve native flow and authorization."""
import ast
import itertools
import os
from pathlib import Path
import random
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as ET

from markupsafe import Markup
import polib


ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_branding'
CATALOG = {entry.msgid: entry.msgstr for entry in polib.pofile(ADDON / 'i18n/ar.po')}


def translate(module, lang, source, arguments):
    value = CATALOG.get(source, source) if module == 'jakh_branding' and lang.startswith('ar') else source
    if arguments:
        return (Markup.escape(value) if any(isinstance(arg, Markup) for arg in arguments.values()) else value) % arguments
    return value


class Environment:
    def __init__(self, lang='en_US'):
        self.lang = lang
        self.user = SimpleNamespace(odoobot_state='idle', odoobot_failed=False)
        self.context = {}
        self.assistant = object()

    def _(self, source, **arguments):
        return translate('jakh_branding', self.lang, source, arguments)

    def ref(self, xmlid):
        assert xmlid == 'base.partner_root'
        return self.assistant


def load_class(path, base):
    """Execute the actual class methods with a lightweight ORM base."""
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
    namespace = {
        'models': SimpleNamespace(AbstractModel=base),
        'Markup': Markup,
        'get_translation': translate,
        'itertools': itertools,
        'random': random,
        '_': lambda source: source,
    }
    exec(compile(tree, str(path), 'exec'), namespace)
    return namespace['MailBot'], namespace.get('NATIVE_REPLY_SOURCES')


class NativeReply:
    @staticmethod
    def _get_style_dict():
        return {
            'new_line': Markup('<br>'), 'bold_start': Markup('<b>'), 'bold_end': Markup('</b>'),
            'command_start': Markup('<span>'), 'command_end': Markup('</span>'),
            'document_link_start': Markup("<a href='https://www.odoo.com/documentation'>"),
            'document_link_end': Markup('</a>'),
            'slides_link_start': Markup("<a href='https://www.odoo.com/slides'>"),
            'slides_link_end': Markup('</a>'),
            'unrelated_style': Markup('<i/>'),
        }

    def _get_answer(self, *args):
        self.native_calls = getattr(self, 'native_calls', 0) + 1
        self.env.user.odoobot_state = 'native_state_after_reply'
        return self.native_answer


BrandedBot, SOURCES = load_class(ADDON / 'models/assistant_identity.py', NativeReply)


class TestAssistantIdentity(unittest.TestCase):
    def bot(self, lang='en_US'):
        bot = BrandedBot()
        bot.env = Environment(lang)
        return bot

    def test_exact_native_replies_keep_markup_and_super_state_in_english_and_arabic(self):
        for language in ('en_US', 'ar_001'):
            for source in SOURCES:
                with self.subTest(language=language, source=source):
                    bot = self.bot(language)
                    bot.native_answer = translate('mail_bot', language, source, bot._get_style_dict())
                    reply = bot._get_answer(None, 'original body', None, 'original command')
                    self.assertIsInstance(reply, Markup)
                    self.assertEqual(bot.native_calls, 1)
                    self.assertEqual(bot.env.user.odoobot_state, 'native_state_after_reply')
                    self.assertNotIn('Odoo', reply)
                    self.assertNotIn('odoo.com', reply)
                    self.assertIn('JAKH', reply)
                    if language.startswith('ar'):
                        self.assertRegex(reply, '[\u0600-\u06ff]')

    def test_unknown_answers_and_customer_text_are_not_rewritten(self):
        for original in ('Customer uses Odoo and OdooBot; retain this quotation.', Markup('<p>Odoo quoted text</p>'), False, None):
            with self.subTest(original=original):
                bot = self.bot()
                bot.native_answer = original
                self.assertIs(bot._get_answer(None, 'Odoo in user text', None), original)

    def test_list_entries_keep_types_and_only_known_entries_change(self):
        bot = self.bot()
        unchanged = Markup('<p>Customer text with Odoo</p>')
        bot.native_answer = [str(translate('mail_bot', 'en_US', SOURCES[0], bot._get_style_dict())), unchanged]
        reply = bot._get_answer(None, '', None)
        self.assertIs(type(reply), list)
        self.assertIs(type(reply[0]), str)
        self.assertIn('@JAKH Assistant', reply[0])
        self.assertIs(reply[1], unchanged)

    def test_style_copy_changes_only_documentation_destinations(self):
        native = NativeReply._get_style_dict()
        styled = self.bot()._get_style_dict()
        for key in native:
            if key in ('document_link_start', 'slides_link_start'):
                self.assertIsInstance(styled[key], Markup)
                self.assertIn("href='/jakh/help'", styled[key])
            else:
                self.assertEqual(styled[key], native[key])
        self.assertIn('odoo.com', native['document_link_start'])

    def test_email_authorization_override_only_replaces_prompt(self):
        template = ET.parse(ADDON / 'views/integration_identity.xml').getroot()[0]
        self.assertEqual(template.get('inherit_id'), 'mail_plugin.app_auth')
        self.assertEqual(len(template), 1)
        operation = template[0]
        self.assertEqual(operation.attrib, {'expr': "//p[t[@t-out='friendlyname']]", 'position': 'replace'})
        self.assertEqual(operation[0].find('t').attrib, {'t-out': 'friendlyname'})
        self.assertIn('JAKH ERP database?', ''.join(operation.itertext()))
        self.assertEqual(len(operation.findall('.//input')), 0)
        self.assertEqual(len(operation.findall('.//button')), 0)


class TestPinnedNativeAssistant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get('JAKH_NATIVE_SOURCE')
        if not source:
            raise unittest.SkipTest('Set JAKH_NATIVE_SOURCE for native assistant-flow checks')
        cls.native_root = Path(source)
        if not (cls.native_root / 'odoo/addons/mail_bot/models/mail_bot.py').exists():
            raise unittest.SkipTest('Native source has no mail_bot model')
        native, _ = load_class(cls.native_root / 'odoo/addons/mail_bot/models/mail_bot.py', object)
        cls.bot_type, _ = load_class(ADDON / 'models/assistant_identity.py', native)

    def test_actual_native_onboarding_state_transitions_and_failure_flags(self):
        for state, body, command, next_state, failed in (
            ('onboarding_emoji', '😊', False, 'onboarding_ping', False),
            ('onboarding_ping', 'hello', False, 'onboarding_ping', True),
            ('onboarding_command', '/help', 'help', 'idle', False),
            ('idle', '/help', False, 'idle', False),
        ):
            with self.subTest(state=state):
                bot = self.bot_type()
                bot.env = Environment()
                bot.env.user.odoobot_state = state
                bot.env.user.odoobot_failed = False
                channel = SimpleNamespace(channel_type='chat', channel_member_ids=SimpleNamespace(partner_id=[bot.env.assistant]))
                message = SimpleNamespace(partner_ids=[], attachment_ids=[])
                reply = bot._get_answer(channel, body, message, command)
                self.assertEqual(bot.env.user.odoobot_state, next_state)
                self.assertEqual(bot.env.user.odoobot_failed, failed)
                self.assertIsInstance(reply, Markup)
                self.assertNotIn('Odoo', reply)
                self.assertNotIn('odoo.com', reply)
                self.assertIn('JAKH', reply)


if __name__ == '__main__':
    unittest.main()
