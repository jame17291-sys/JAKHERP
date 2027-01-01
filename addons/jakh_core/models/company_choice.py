"""Records that take their company from a choice, such as a budget revision from its WBS line.

On a new record nothing is chosen, so the company is empty. The framework then offers only choices without a company,
and every WBS line, contract or employee has one: the list was always empty and the record could not be made from its
own screen (30 December 2026, faults list no. 10). Such a field offers the records of the companies the person works in.

The lines of a document that is not saved yet have the same trouble: the page does not tell a new line the facts of its
document that nobody can change, so the line's company is empty, and a repair found no work centre (2 January 2027,
faults list no. 49). While the company is not known, every checked field offers the records of the companies the person
works in; once it is known, only that company's.

The company check on saving, access rights and record rules are unchanged.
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
        company = self._fields.get('company_id')
        if not self._name.startswith('jakh.') or company is None or not company.related:
            return result
        source = self._jakh_company_source()
        for name, described in result.items():
            field = self._fields[name]
            if 'domain' not in described or not field.relational or not field.check_company or field.company_dependent:
                continue
            within = self.env[field.comodel_name]._check_company_domain
            opened = within(companies=unquote('allowed_company_ids'))
            choices = opened if name == source else '(company_id and %s or %s)' % (within(companies=unquote('[company_id]')), opened)
            described['domain'] = '%s + (%s)' % (choices, field._internal_description_domain_raw(self.env) or [])
        return result
