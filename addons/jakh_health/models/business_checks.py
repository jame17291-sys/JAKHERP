"""HC-05 and HC-06. Only company-owned records participate, never shared master data."""
from odoo import models
from odoo.tools.translate import LazyTranslate

from ..lib import registry as R

_lt = LazyTranslate(__name__)


class HealthBusinessChecks(models.AbstractModel):
    _inherit = 'jakh.health.check'

    def _jakh_health_checks(self):
        return super()._jakh_health_checks() + [
            R.Check('C1', 'accounting', 'high', _lt('No active sales journal'), '_check_sales_journal'),
            R.Check('C2', 'accounting', 'high', _lt('No active purchase journal'), '_check_purchase_journal'),
            R.Check('C3', 'accounting', 'medium', _lt('No active bank or cash journal'), '_check_payment_journal'),
            R.Check('C4', 'accounting', 'high', _lt('Journals with a missing or inactive default account'),
                    '_check_journal_defaults'),
            R.Check('D1', 'master_data', 'medium', _lt('Customers and suppliers without a phone number or email'),
                    '_check_contact_channels'),
            R.Check('D2', 'master_data', 'low', _lt('Customers and suppliers without a country'), '_check_contact_country'),
            R.Check('D3', 'master_data', 'low', _lt('Product variants without an internal reference'), '_check_product_codes'),
            R.Check('E1', 'projects', 'high', _lt('Projects without an active internal manager in the company'),
                    '_check_project_manager'),
            R.Check('E2', 'projects', 'medium', _lt('Started projects without work packages'), '_check_project_packages'),
            R.Check('E3', 'projects', 'medium', _lt('Started projects with only draft work packages'),
                    '_check_project_release'),
        ]

    def _business_findings(self, company, model, domain):
        # Every item in these checks has the same severity. Keep a deterministic sample.
        records = self.env[model]
        domain = [('company_id', '=', company.id), ('active', '=', True), *domain]
        rows = records.search(domain, order='id', limit=R.MAX_ITEMS)
        total = records.search_count(domain) if len(rows) == R.MAX_ITEMS else len(rows)
        return R.found((R.Item(model, row.id) for row in rows), total=total)

    def _journal_gap(self, company, types):
        present = self.env['account.journal'].search_count([
            ('company_id', '=', company.id), ('active', '=', True), ('type', 'in', types)], limit=1)
        return R.found([] if present else [R.Item('res.company', company.id)])

    def _check_sales_journal(self, context):
        return self._journal_gap(context.company, ['sale'])

    def _check_purchase_journal(self, context):
        return self._journal_gap(context.company, ['purchase'])

    def _check_payment_journal(self, context):
        return self._journal_gap(context.company, ['bank', 'cash'])

    def _check_journal_defaults(self, context):
        return self._business_findings(context.company, 'account.journal', [
            ('type', 'in', ['sale', 'purchase', 'bank', 'cash']),
            '|', ('default_account_id', '=', False), ('default_account_id.active', '=', False)])

    def _trading_contacts(self, company, extra):
        return self._business_findings(company, 'res.partner', [
            ('parent_id', '=', False), '|', ('customer_rank', '>', 0), ('supplier_rank', '>', 0), *extra])

    def _check_contact_channels(self, context):
        return self._trading_contacts(context.company, [('phone', '=', False), ('email', '=', False)])

    def _check_contact_country(self, context):
        return self._trading_contacts(context.company, [('country_id', '=', False)])

    def _check_product_codes(self, context):
        return self._business_findings(context.company, 'product.product', [
            ('default_code', '=', False), '|', ('sale_ok', '=', True), ('purchase_ok', '=', True)])

    def _projects(self, context, extra):
        domain = [('is_template', '=', False)]
        # Timesheets create a technical project per company, even without a delivery team.
        if 'internal_project_id' in context.company._fields and context.company.internal_project_id:
            domain.append(('id', '!=', context.company.internal_project_id.id))
        return self._business_findings(context.company, 'project.project', domain + extra)

    def _check_project_manager(self, context):
        return self._projects(context, [('user_id', 'not any', self._company_user_domain(context.company)
                                         + [('share', '=', False)])])

    def _started_projects(self, context, extra):
        return self._projects(context, [('date_start', '<=', context.today), *extra])

    def _check_project_packages(self, context):
        return self._started_projects(context, [('jakh_wbs_ids', 'not any', [('jakh_is_summary', '=', False)])])

    def _check_project_release(self, context):
        return self._started_projects(context, [
            ('jakh_wbs_ids', 'any', [('jakh_is_summary', '=', False)]),
            ('jakh_wbs_ids', 'not any', [('jakh_is_summary', '=', False), ('state', '=', 'released')])])
