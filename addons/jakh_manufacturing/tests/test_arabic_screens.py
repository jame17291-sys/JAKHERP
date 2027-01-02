"""Every form, list and card still opens in Arabic.

Some supplied views find their place by an English word of the screen they extend. Translating that word breaks the
screen for Arabic users only (the rule form of attendance, 2 January 2027)."""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestArabicScreens(TransactionCase):
    def test_every_view_can_be_put_together_in_arabic(self):
        if 'ar_001' not in dict(self.env['res.lang'].get_installed()):
            self.skipTest('Arabic is not installed')
        broken = []
        views = self.env['ir.ui.view'].with_context(lang='ar_001').search([('mode', '=', 'primary'), ('type', '!=', 'qweb')])
        for view in views:
            try:
                view._get_combined_arch()
            except ValueError as error:
                broken.append('%s: %s' % (view.xml_id or view.name, error))
        self.assertFalse(broken)
