"""R45 (19 November 2026): the engine's access refusals reworded from JAKH's catalogue on non-English screens.

Runs jakh_core/models/engine_messages.py with stand-ins for the engine and the real Arabic catalogue: every engine
sentence the module names exists word for word in the pinned engine source, each is reworded in Arabic, the values in
its placeholders are kept, and English keeps the engine's text without the note naming the vendor.
"""
import importlib.util
import os
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import polib

ROOT = Path(__file__).resolve().parents[1]
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None


class AccessError(Exception):
    pass


def load():
    odoo = ModuleType('odoo')
    odoo.api = SimpleNamespace(model=lambda method: method)
    odoo.models = SimpleNamespace(Model=object)
    exceptions = ModuleType('odoo.exceptions')
    exceptions.AccessError = AccessError
    spec = importlib.util.spec_from_file_location('jakh_engine_messages', ROOT / 'addons/jakh_core/models/engine_messages.py')
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'odoo': odoo, 'odoo.exceptions': exceptions}):
        spec.loader.exec_module(module)
    return module


MODULE = load()
CATALOG = {entry.msgid: entry.msgstr for entry in polib.pofile(str(ROOT / 'addons/jakh_core/i18n/ar.po'))}


def env(lang):
    return SimpleNamespace(lang=lang, _=(lambda text: CATALOG.get(text) or text) if lang != 'en_US' else (lambda text: text))


class TestEngineMessages(unittest.TestCase):
    def test_every_sentence_is_translated(self):
        for english, local in MODULE.engine_wording(env('ar_001')).items():
            with self.subTest(english=english[:50]):
                if re.search('[A-Za-z]', re.sub(r'%\(\w+\)s|%s', '', english)):
                    self.assertRegex(local, '[؀-ۿ]')
                self.assertEqual(sorted(re.findall(r'%\(\w+\)s|%s', english)), sorted(re.findall(r'%\(\w+\)s|%s', local)))

    @unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE to compare with the pinned engine text')
    def test_sentences_are_the_engine_text_word_for_word(self):
        source = ''.join((NATIVE / 'odoo/addons/base/models' / name).read_text() for name in ('ir_access.py', 'ir_attachment.py'))
        # The engine writes long sentences as adjacent string literals: join them before comparing.
        joined = re.sub(r'"\s*\n\s*"', '', source)
        for english in MODULE.engine_wording(env('en_US')):
            if english in ('read', 'write', 'create', 'delete'):
                continue
            with self.subTest(english=english[:50]):
                self.assertIn(english.encode('unicode_escape').decode().replace('\\\\', '\\'), joined.replace('\\\\', '\\'))

    def test_record_refusal_in_arabic(self):
        message = ("Uh-oh! Looks like you have stumbled upon some top-secret records.\n\n"
                   "Sorry, Fatima Zahra (id=12) doesn't have 'read' access to:\n- Contact (res.partner)\n\n"
                   "If you really, really need access, perhaps you can win over your friendly administrator with a batch of "
                   "freshly baked cookies.\n\nThis seems to be a multi-company issue, you might be able to access the record "
                   "by switching to the company: Sandstone Contracting LLC.")
        arabic = MODULE.reword_engine_message(env('ar_001'), message)
        for english in ('Uh-oh', 'Sorry,', 'cookies', 'multi-company issue', "'read'"):
            self.assertNotIn(english, arabic)
        for kept in ('Fatima Zahra (id=12)', 'res.partner', 'Sandstone Contracting LLC'):
            self.assertIn(kept, arabic)

    def test_model_refusal_keeps_the_group_list(self):
        message = ("You are not allowed to access 'System Parameter' (ir.config_parameter) records.\n\n"
                   "This operation is allowed for the following groups:\n\t- Role / Administrator\n\t- Technical / Settings\n\n"
                   "Contact your administrator to request access if necessary.")
        arabic = MODULE.reword_engine_message(env('ar_001'), message)
        self.assertNotIn('You are not allowed', arabic)
        self.assertNotIn('Contact your administrator', arabic)
        self.assertIn('\t- Role / Administrator\n\t- Technical / Settings', arabic)

    def test_attachment_refusal_in_arabic(self):
        message = ("Sorry, you are not allowed to access this document. Please contact your system administrator.\n\n"
                   "(Operation: read)\n\nRecords: ir.attachment(7,), User: 12")
        arabic = MODULE.reword_engine_message(env('ar_001'), message)
        self.assertNotIn('Sorry', arabic)
        self.assertIn('ir.attachment(7,)', arabic)

    def test_english_is_plain_and_without_the_vendor(self):
        message = "Blah.\n\nNote: this might be a multi-company issue. Switching company may help - in Odoo, not in real life!"
        english = MODULE.reword_engine_message(env('en_US'), message)
        self.assertEqual(english, "Blah.\n\nIt may belong to another of your companies. Try again after you choose that company at the top of the screen.")
        self.assertEqual(MODULE.reword_engine_message(env('en_US'), 'Something else'), 'Something else')

    @unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE to read the engine purchase dashboard')
    def test_purchase_dashboard_words_have_arabic(self):
        """The Requests for Quotation counters ("Late RFQ", "Days to Order" ...): every word of the engine's dashboard has
        Arabic, from the engine's catalogues or JAKH's."""
        addons = NATIVE / 'odoo/addons'
        template = (addons / 'purchase/static/src/views/purchase_dashboard.xml').read_text()
        words = {' '.join(t.split()) for t in re.findall(r'>([^<>{}]+)<', template)} | set(re.findall(r'title="([^"{]+)"', template))
        words = {w for w in words if re.search('[A-Za-z]', w)}
        known = {}
        for path in (addons / 'purchase/i18n/ar.po', addons / 'web/i18n/ar.po', ROOT / 'addons/jakh_branding/i18n/ar.po'):
            for entry in polib.pofile(str(path)):
                if entry.msgstr:
                    known.setdefault(entry.msgid, entry.msgstr)
        self.assertEqual(sorted(w for w in words if w not in known), [])

    def test_the_module_is_loaded(self):
        self.assertIn('from . import engine_messages', (ROOT / 'addons/jakh_core/models/__init__.py').read_text())


if __name__ == '__main__':
    unittest.main()
