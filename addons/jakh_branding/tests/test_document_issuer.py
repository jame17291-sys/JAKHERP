"""Every printed document names the company that issued it, whichever company the reader has open."""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh', 'jakh_branding')
class TestDocumentIssuer(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.issuer, cls.other = cls.env['res.company'].create([{'name': 'Issuing Contractor'}, {'name': 'Open Contractor'}])
        cls.env.user.company_ids |= cls.issuer | cls.other
        cls.record = cls.env['product.product'].create({'name': 'Anything with a company', 'company_id': cls.issuer.id})

    def page(self, layout, **values):
        report = self.env['ir.actions.report'].with_context(allowed_company_ids=(self.other | self.issuer).ids)
        return report._render_template(layout, values).decode()

    def test_the_header_names_the_issuer_and_not_the_open_company(self):
        for layout in ('web.external_layout', 'web.internal_layout'):
            with self.subTest(layout=layout):
                page = self.page(layout, o=self.record, doc=self.record)
                self.assertIn('Issuing Contractor', page)
                self.assertNotIn('Open Contractor', page)
                self.assertIn('Open Contractor', self.page(layout, o=self.record, company_id=self.other), 'A report that names a company keeps it')
