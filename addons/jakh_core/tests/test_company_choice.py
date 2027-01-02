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

    def _companies_named(self, domain):
        named = [leaf[2] for leaf in domain if not isinstance(leaf, str) and leaf[0] in ('company_id', 'company_ids')]
        return {company for value in named for company in (value if isinstance(value, list) else [value])}

    def test_lines_of_an_unsaved_document_offer_the_person_s_companies_until_theirs_is_known(self):
        """The page does not tell a new line which company its document has when nobody can change that there, as for
        the work centre of a repair: the box was empty."""
        mine, other, checked = self.env.company, self.env['res.company'].create({'name': 'QA other company'}), 0
        for name in self.env.registry:
            model = self.env[name]
            company = model._fields.get('company_id')
            if model._abstract or not name.startswith('jakh.') or company is None or not company.related:
                continue
            described = model.fields_get(attributes=['domain'])
            for field in (model._fields[key] for key in described):
                comodel = self.env.get(field.comodel_name) if field.relational else None
                if comodel is None or not field.check_company or field.company_dependent \
                        or field.name == model._jakh_company_source():
                    continue
                domain = described[field.name]['domain']
                self.assertTrue(domain.startswith('(company_id and '), (name, field.name, domain))
                values = {**dict.fromkeys(model._fields, False), 'allowed_company_ids': mine.ids}
                self.assertIn(mine.id, self._companies_named(safe_eval(domain, values)), (name, field.name))
                values['company_id'] = other.id
                self.assertNotIn(mine.id, self._companies_named(safe_eval(domain, values)), (name, field.name))
                checked += 1
        self.assertTrue(checked)

    def test_other_models_keep_their_own_domain(self):
        self.assertFalse(self.env['res.partner']._jakh_company_source())
        wbs = self.env['jakh.wbs'].fields_get(['parent_id'], ['domain'])['parent_id']['domain']
        self.assertIn('company_id and', wbs)
