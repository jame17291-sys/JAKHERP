"""Arabic: labels in the pack, the request line, the panel texts and digit matching."""
from odoo.tests import tagged

from ..lib import checks as C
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

    def test_settings_help_says_what_runs_in_both_languages(self):
        """The switch's help no longer says Claude writes a summary while only the checks run (15 December 2026)."""
        view = self.env.ref('jakh_ai.settings_ai_review')
        english = view.with_context(lang='en_US').arch_db
        self.assertIn('Once the AI part is set up (provider, key and notice), Claude also writes a summary', english)
        self.assertIn('and administrators while only the checks run', english)
        self.assertNotIn('run at once, then Claude writes a summary', english)
        arabic = view.with_context(lang='ar_001').arch_db
        self.assertIn('وبعد إعداد جزء الذكاء الاصطناعي (المزوّد والمفتاح والإشعار)', arabic)
        self.assertIn('وللمسؤولين ما دامت الفحوص وحدها تعمل', arabic)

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

    def test_arabic_measured_labels_codes_and_glance(self):
        """Measured keys and codes read in Arabic ("Index: 0.75 · Red below: 0.9" did not), and "At a glance"
        leaves out technical fields whose labels the engine never translates (15 November 2026)."""
        def arabic(text):
            return any('؀' <= character <= 'ۿ' for character in str(text))
        Review = self.env['jakh.ai.review'].with_user(self.manager).with_context(lang='ar_001')
        for message in list(C.MEASURED_LABELS.values()) + list(C.MEASURED_VALUES.values()):
            self.assertTrue(arabic(Review.env._(message)), message)
        claim = self.claim()
        index = {'e1': {'label': 'Status', 'value': '', 'model': claim._name, 'res_id': claim.id, 'field': 'state'}}
        checks = [
            C.hit('prj.spi', severity='high', measured={'index': 0.75, 'red_below': 0.9, 'amber_below': 0.95}),
            C.hit('gen.stale_state', measured={'state': claim.state, 'days': 40}, evidence=['e1']),
            C.clear('clm.time_bar', measured={'next_step': 'notice_due', 'due': '2026-12-01', 'days_left': 16, 'party': 'contractor'}),
            C.clear('ipc.dry_run', measured={'net_before_tax': '1,000.00 AED (tax_exclusive)', 'retention_amount': '50.00 AED'}),
            C.hit('wbs.cost_position', measured={'variance': -10, 'remaining_to_commit': -5, 'forecast_basis': 'budget_fallback'}),
            C.hit('po.budget', measured={'wbs_lines_over': 1, 'budget_check': 'warn'}),
            C.hit('gen.approval_overdue', measured={'waiting_since': '2026-11-01', 'days_to_decide': 3, 'step': 'Finance'}),
        ]
        rows = Review._jakh_ai_display_checks(checks, index)
        for row in rows:
            for key, value in row['measured'].items():
                self.assertTrue(arabic(key), (row['id'], key))
        state = dict(claim._fields['state']._description_selection(Review.env))[claim.state]
        self.assertEqual(list(rows[1]['measured'].values())[0], state, 'A status code reads as the status')
        texts = [value for row in rows[2:6] for value in row['measured'].values() if isinstance(value, str) and not value[0].isdigit()]
        self.assertTrue(texts)
        for value in texts:
            self.assertTrue(arabic(value), value)
        Collector = self.env['jakh.ai.pack'].with_user(self.manager).with_context(lang='ar_001')
        clean = Collector._jakh_ai_screen(self.form_screen(self.project))
        holder = {}
        try:
            with self.env.cr.savepoint():
                holder.update(Collector.with_context(allowed_company_ids=self.company.ids)._jakh_ai_collect(clean))
                raise Rollback()
        except Rollback:
            pass
        technical = {field['field'] for field in holder['pack']['main']['fields']
                     if not self.project._fields[field['field']].export_string_translation}
        self.assertTrue(technical, 'The project form carries technical fields (Currency, costs)')
        shown = {holder['index'][line['id']].get('field') for line in holder['glance']['lines']}
        self.assertFalse(shown & technical, 'No untranslatable technical field at a glance')
        self.assertTrue(arabic(holder['glance']['lines'][0]['label']))

    def test_arabic_indic_digits(self):
        numbers, dates = known_tokens([{'value': '12,500.00 AED', 'raw': 12500.0}])
        self.assertEqual(unverified('المبلغ ١٢٬٥٠٠ درهم', numbers, dates), [])
        self.assertEqual(unverified('المبلغ ۱۲۵۰۰ درهم', numbers, dates), [])
        self.assertTrue(unverified('المبلغ ١٣٬٥٠٠ درهم', numbers, dates))
