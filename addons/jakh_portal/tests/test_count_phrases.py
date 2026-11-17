"""Counts read naturally in English and Arabic (R40 browser check, 16 November 2026: "1 submittals",
"1 NCRs", "1 طلبات اعتماد"). Synthetic database only."""
from datetime import timedelta
import re

from odoo import fields
from odoo.tests import tagged

from ..controllers.views import count_text
from .common import PortalCase


def text_of(page):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page))


def near(page, word):
    """The text around ``word``, for a readable failure message."""
    index = page.find(word)
    return page[max(index - 120, 0):index + 160] if index >= 0 else page[-400:]


@tagged('post_install', '-at_install', 'jakh')
class TestCountPhrases(PortalCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        # Engineer's court: two RFIs, one submittal, one NCR to verify; the riser RFI is three days late.
        cls.env.flush_all()
        cls.env.cr.execute('UPDATE jakh_rfi SET due_date = %s WHERE id = %s', [fields.Date.today() - timedelta(days=3), cls.rfi.id])
        cls.env.invalidate_all()

    def page(self, url, lang):
        self.engineer_user.write({'lang': lang})
        self.login(self.engineer_user)
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200, url)
        return text_of(response.text)

    def test_phrases_follow_each_language_number_rules(self):
        english, arabic = self.env(context={'lang': 'en_US'}), self.env(context={'lang': 'ar_001'})
        expected = {
            ('rfi', 0): ('0 RFIs', '0 طلب استيضاح'), ('rfi', 1): ('1 RFI', 'طلب استيضاح واحد'),
            ('rfi', 2): ('2 RFIs', 'طلبا استيضاح'), ('rfi', 3): ('3 RFIs', '3 طلبات استيضاح'),
            ('rfi', 11): ('11 RFIs', '11 طلب استيضاح'), ('rfi', 100): ('100 RFIs', '100 طلب استيضاح'),
            ('submittal', 1): ('1 submittal', 'طلب اعتماد واحد'), ('submittal', 10): ('10 submittals', '10 طلبات اعتماد'),
            ('ncr', 1): ('1 NCR to verify', 'تقرير عدم مطابقة واحد للتحقق'), ('ncr', 2): ('2 NCRs to verify', 'تقريرا عدم مطابقة للتحقق'),
            ('inspection', 2): ('2 inspections', 'فحصان'), ('inspection', 12): ('12 inspections', '12 فحصًا'),
            ('inspection', 103): ('103 inspections', '103 فحوصات'), ('overdue', 1): ('1 overdue', 'بند واحد متأخر'),
            ('days_late', 1): ('1 day late', 'متأخر يومًا واحدًا'), ('days_late', 3): ('3 days late', 'متأخر 3 أيام'),
            ('days_late', 25): ('25 days late', 'متأخر 25 يومًا'),
        }
        for (kind, count), (en, ar) in expected.items():
            with self.subTest(kind=kind, count=count):
                self.assertEqual(count_text(english, kind, count), en)
                self.assertEqual(count_text(arabic, kind, count), ar)

    def test_my_court_summary(self):
        page = self.page('/my/jakh/court', 'en_US')
        self.assertIn('2 RFIs · 1 submittal · 1 NCR to verify · 0 inspections', page, near(page, 'submittal'))
        page = self.page('/my/jakh/court', 'ar_001')
        self.assertIn('طلبا استيضاح · طلب اعتماد واحد · تقرير عدم مطابقة واحد للتحقق · 0 فحص', page, near(page, 'طلب اعتماد'))
        self.assertNotIn('1 طلبات', page)

    def test_project_overview_and_item_heading(self):
        project = '/my/jakh/projects/%s' % self.project.id
        page = self.page(project, 'en_US')
        self.assertIn('2 RFIs · 1 submittal · 1 NCR to verify · 1 overdue', page, near(page, 'submittal'))
        self.assertNotRegex(page, r'\b1 (RFIs|submittals|NCRs|days)\b')
        self.assertIn('3 days late', self.page('/my/jakh/rfis/%s' % self.rfi.id, 'en_US'))
        page = self.page(project, 'ar_001')
        self.assertIn('طلبا استيضاح · طلب اعتماد واحد · تقرير عدم مطابقة واحد للتحقق · بند واحد متأخر', page, near(page, 'طلب اعتماد'))
        self.assertIn('متأخر 3 أيام', self.page('/my/jakh/rfis/%s' % self.rfi.id, 'ar_001'))
