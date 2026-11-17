"""English dates read day/month/year (owner decision, 17 November 2026). Synthetic database only."""
from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import format_date

from ..models.language import DAY_MONTH_YEAR, ENGINE_US_ORDER

DAY = date(2026, 11, 17)


@tagged('post_install', '-at_install', 'jakh')
class TestEnglishDateOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.english = cls.env['res.lang'].with_context(active_test=False).search([('code', '=', 'en_US')])

    def test_installed_english_reads_day_month_year_like_arabic(self):
        self.assertEqual(self.english.date_format, DAY_MONTH_YEAR)
        self.assertEqual(format_date(self.env(context={'lang': 'en_US'}), DAY), '17/11/2026')
        self.assertEqual(format_date(self.env(context={'lang': 'ar_001'}), DAY), '17/11/2026')
        # Printed reports and portal pages format dates through the same field converter.
        converter = self.env['ir.qweb.field.date'].with_context(lang='en_US')
        self.assertEqual(converter.value_to_html(DAY, {}), '17/11/2026')
        # The web client takes its date format from the same language data.
        self.assertEqual(self.env['res.lang']._get_data(code='en_US').date_format, DAY_MONTH_YEAR)

    def test_base_data_reload_is_corrected_on_the_next_update(self):
        self.english.date_format = ENGINE_US_ORDER
        self.assertEqual(format_date(self.env(context={'lang': 'en_US'}), DAY), '11/17/2026')
        self.env['res.lang']._jakh_use_day_month_year()
        self.assertEqual(self.english.date_format, DAY_MONTH_YEAR)
        self.assertEqual(format_date(self.env(context={'lang': 'en_US'}), DAY), '17/11/2026')

    def test_a_format_an_administrator_chose_stays(self):
        self.english.date_format = '%d %b %Y'
        self.env['res.lang']._jakh_use_day_month_year()
        self.assertEqual(self.english.date_format, '%d %b %Y')
        self.assertEqual(format_date(self.env(context={'lang': 'en_US'}), DAY), '17 Nov 2026')
