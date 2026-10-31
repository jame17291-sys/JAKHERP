"""Arabic: labels in the pack, the request line, the panel texts and digit matching."""
from odoo.tests import tagged

from ..lib import prompts as P
from ..lib.verifier import known_tokens, unverified
from ..models.collect import Rollback
from .common import AiCase


@tagged('post_install', '-at_install', 'jakh')
class TestAiArabic(AiCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.env['ir.module.module']._load_module_terms(['jakh_operations', 'jakh_ai'], ['ar_001'], overwrite=True)
        cls.manager.lang = 'ar_001'

    def test_arabic_labels_request_line_and_texts(self):
        claim = self.claim()
        Collector = self.env['jakh.ai.pack'].with_user(self.manager).with_context(lang='ar_001')
        clean = Collector._jakh_ai_screen(self.form_screen(claim))
        holder = {}
        try:
            with self.env.cr.savepoint():
                holder.update(Collector.with_context(allowed_company_ids=self.company.ids)._jakh_ai_collect(clean))
                raise Rollback()
        except Rollback:
            pass
        labels = [field['label'] for field in holder['pack']['main']['fields']]
        self.assertTrue(any(any('؀' <= character <= 'ۿ' for character in label) for label in labels),
                        'Field labels follow the person\'s language')
        turn = P.user_turn({}, {}, [], [], 'ar_001', '2026-10-31')
        self.assertTrue(turn.endswith('Write every free-text field in Arabic.'))
        self.assertNotIn('Arabic', P.system_blocks('claim')[0]['text'].split('<examples>')[0].split('Writing')[0])
        ui = self.env['jakh.ai.review'].with_user(self.manager).with_context(lang='ar_001').ui_state()
        self.assertTrue(any('؀' <= character <= 'ۿ' for character in ui['disclosure']['text']),
                        'The disclosure is translated')
        self.assertTrue(any('؀' <= character <= 'ۿ' for character in ui['reason_text']))

    def test_arabic_indic_digits(self):
        numbers, dates = known_tokens([{'value': '12,500.00 AED', 'raw': 12500.0}])
        self.assertEqual(unverified('المبلغ ١٢٬٥٠٠ درهم', numbers, dates), [])
        self.assertEqual(unverified('المبلغ ۱۲۵۰۰ درهم', numbers, dates), [])
        self.assertTrue(unverified('المبلغ ١٣٬٥٠٠ درهم', numbers, dates))
