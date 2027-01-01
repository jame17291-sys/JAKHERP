"""Records that take their company from a choice, such as a budget revision from its WBS line.

On a new record nothing is chosen, so the company is empty. The framework then offers only choices without a company,
and every WBS line, contract or employee has one: the list was always empty and the record could not be made from its
own screen (30 December 2026, faults list no. 10). Such a field offers the records of the companies the person works in.
Its company check on saving, access rights and record rules are unchanged.
"""
from odoo import api, models
from odoo.tools.misc import unquote


class CompanyChoice(models.AbstractModel):
    _inherit = 'base'

    def _jakh_company_source(self):
        """The name of the checked field the company follows, or None."""
        company = self._fields.get('company_id')
        if not self._name.startswith('jakh.') or company is None or not company.related:
            return None
        name = company.related.split('.')[0]
        field = self._fields.get(name)
        return name if field is not None and field.type == 'many2one' and field.check_company else None

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        result = super().fields_get(allfields, attributes)
        name = self._jakh_company_source()
        if name and 'domain' in result.get(name, {}):
            field = self._fields[name]
            companies = self.env[field.comodel_name]._check_company_domain(companies=unquote('allowed_company_ids'))
            result[name]['domain'] = '%s + (%s)' % (companies, field._internal_description_domain_raw(self.env) or [])
        return result
