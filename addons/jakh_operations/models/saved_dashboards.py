"""Saved dashboards (docs/FAULTS.md, 44 and 45).

A person for whom none is published gets no menu that opens an empty page. And the supplied sheets show the company's own
currency and real figures: several have a dollar sign typed into their number formats, and the sales sheet has a fixed
-234 where its revenue belongs. Both are corrected when a sheet is opened, so the stored sheet and its updates stay as supplied."""
import json

from odoo import api, models

TAG = 'action_spreadsheet_dashboard'
SECTION = 'spreadsheet_dashboard.spreadsheet_dashboard_menu_root'
DASHBOARDS = 'spreadsheet_dashboard.spreadsheet_dashboard_menu_dashboard'
OWN_PAGE = 'board.menu_board_my_dash'
DOLLAR = '[$$]'


def in_currency(snapshot, currency):
    """The sheet with amounts in the company's currency and without the typed revenue."""
    for key, value in snapshot.get('formats', {}).items():
        if DOLLAR in value:
            number = value.replace(DOLLAR, '').replace('[$]', '')
            snapshot['formats'][key] = '[$%s]%s' % (currency['code'] + ' ', number) if currency['position'] == 'before' else '%s[$ %s]' % (
                number, currency['code'])
    for sheet in snapshot.get('sheets', ()):
        cells = sheet.get('cells', {})
        if cells.get('D7') == '-234' and cells.get('D8') == '=FORMAT.LARGE.NUMBER(B8)':
            cells['D7'] = '=FORMAT.LARGE.NUMBER(B7)'
            sheet.get('formats', {}).pop('D7', None)
    return snapshot


class SavedDashboard(models.Model):
    _inherit = 'spreadsheet.dashboard'
    # The menus of each person are kept in this cache.
    _clear_cache_name = 'default'
    _clear_cache_on_fields = {'is_published', 'group_ids', 'allowed_user_ids', 'company_ids'}

    @api.model
    def _jakh_has_any(self):
        return bool(self.search_count([('is_published', '=', True)], limit=1))

    def _get_serialized_readonly_dashboard(self):
        data = json.loads(super()._get_serialized_readonly_dashboard())
        if data['default_currency']:
            in_currency(data['snapshot'], data['default_currency'])
        return json.dumps(data)

    def _get_sample_dashboard(self):
        sample = super()._get_sample_dashboard()
        currency = self.env['res.currency'].get_company_currency_for_spreadsheet()
        return in_currency(sample, currency) if sample and currency else sample


class Menu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        hidden = super()._load_menus_blacklist()
        dashboards = self.env.ref(DASHBOARDS, raise_if_not_found=False)
        if dashboards and not self.env['spreadsheet.dashboard']._jakh_has_any():
            return sorted({*hidden, dashboards.id})
        return hidden

    @api.model
    def load_menus(self, debug):
        """Without a dashboard, the section opens the person's own page that stands below it."""
        menus = super().load_menus(debug)
        rows = {row['xmlid']: key for key, row in menus.items() if row.get('xmlid') in (SECTION, DASHBOARDS, OWN_PAGE)}
        if SECTION not in rows or DASHBOARDS in rows or OWN_PAGE not in rows:
            return menus
        own = menus[rows[OWN_PAGE]]
        result = menus.copy()  # a shared cached mapping: never change its rows
        result[rows[SECTION]] = dict(menus[rows[SECTION]], **{name: own[name] for name in ('action_model', 'action_id', 'action_path')})
        return result


class ReportCatalogue(models.Model):
    _inherit = 'jakh.report.catalogue'

    def _jakh_can_open(self, action):
        if action._name == 'ir.actions.client' and action.tag == TAG and not self.env['spreadsheet.dashboard']._jakh_has_any():
            return False
        return super()._jakh_can_open(action)
