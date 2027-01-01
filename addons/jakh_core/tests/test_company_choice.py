"""A record that takes its company from a choice must offer something to choose while it is new."""
from odoo.tests import TransactionCase, tagged
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'jakh')
class TestCompanyChoice(TransactionCase):
    def test_new_records_offer_the_records_of_the_person_s_companies(self):
        checked = 0
        for name in self.env.registry:
            model = self.env[name]
            source = None if model._abstract else model._jakh_company_source()
            if not source:
                continue
            domain = model.fields_get([source], ['domain'])[source]['domain']
            value = safe_eval(domain, {'allowed_company_ids': self.env.company.ids})
            company = [leaf for leaf in value if leaf[0] == 'company_id']
            self.assertIn(self.env.company.id, company[0][2], name)
            self.env[model._fields[source].comodel_name].search(value, limit=1)
            checked += 1
        self.assertTrue(checked)

    def test_other_models_keep_their_own_domain(self):
        self.assertFalse(self.env['res.partner']._jakh_company_source())
        wbs = self.env['jakh.wbs'].fields_get(['parent_id'], ['domain'])['parent_id']['domain']
        self.assertIn('company_id and', wbs)
