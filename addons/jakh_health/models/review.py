"""Company comparisons and time-limited decisions. Never export internal matching keys."""
from datetime import timedelta
from io import BytesIO

import xlsxwriter

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


def today():
    return fields.Date.to_date(fields.Datetime.now() + timedelta(hours=4))


class Run(models.Model):
    _inherit = 'jakh.health.run'

    @api.model
    def action_request_run(self):
        return dict(type='ir.actions.act_window', res_model=self._name, views=[(False, 'form')],
                    res_id=self.request_run()['run_id'])

    def _previous(self):
        self.ensure_one()
        return self.search([('company_id', '=', self.company_id.id), ('state', '=', 'done'),
                            ('id', '<', self.id)], limit=1)

    def _rows(self):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'done':
            raise UserError(self.env._('Select a finished run.'))
        tr = self.env._
        yield [tr('Check'), tr('What it checks'), tr('Result'), tr('Records flagged'),
               tr('Cleared'), tr('Record'), tr('Severity'), tr('Change'), tr('Risk status')]
        for result in self.result_ids:
            yield [result.check_code, result.check_name, result._selection_label('result'), result.total,
                   result.cleared, '', result._selection_label('severity'), '', '']
            for item in result.item_ids:
                yield [result.check_code, '', '', '', '', item.record_label or tr('Company'),
                       item._selection_label('severity'), item.change, item.risk_status]

    def _xlsx(self):
        buffer = BytesIO()
        with xlsxwriter.Workbook(buffer, {'in_memory': True, 'strings_to_formulas': False,
                                          'strings_to_urls': False}) as book:
            sheet = book.add_worksheet()
            if (self.env.lang or 'en_US').startswith('ar'):
                sheet.right_to_left()
            header = book.add_format({'bold': True, 'bg_color': '#096963', 'font_color': 'white'})
            body = book.add_format({'text_wrap': True, 'valign': 'top'})
            sheet.freeze_panes(2, 1)
            for col, width in enumerate([12, 48, 22, 18, 16, 34, 14, 20, 30]):
                sheet.set_column(col, col, width)
            sheet.merge_range(0, 0, 0, 8, self.company_id.name + ' — ' + self.display_name, header)
            for row, data in enumerate(self._rows(), 1):
                sheet.write_row(row, 0, data, header if row == 1 else body)
        return buffer.getvalue()

    def action_excel(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_url', url='/jakh/health/%d.xlsx' % self.id, target='download')

    def action_pdf(self):
        self.ensure_one()
        self.check_access('read')
        return self.env.ref('jakh_health.print_health').report_action(self, config=False)


class Result(models.Model):
    _inherit = 'jakh.health.result'

    cleared = fields.Char(compute='_comparison')

    def _selection_label(self, name):
        return dict(self._fields[name]._description_selection(self.env)).get(self[name], '')

    def _baseline(self):
        previous = self.run_id._previous().result_ids.filtered(lambda r: r.check_code == self.check_code)
        comparable = ('passed', 'problems')
        if (self.run_id.state == 'done' and self.result in comparable and previous
                and previous.result in comparable):
            return previous
        return self.browse()

    @api.depends_context('uid', 'lang', 'allowed_company_ids')
    def _comparison(self):
        for result in self:
            old = result._baseline()
            if not old or result.total > len(result.item_ids) or old.total > len(old.item_ids):
                result.cleared = '—'
            else:
                before = set(old.item_ids.sudo().mapped('stable_key'))
                result.cleared = str(len(before.difference(result.item_ids.sudo().mapped('stable_key'))))


class Finding(models.Model):
    _inherit = 'jakh.health.item'

    change = fields.Char(compute='_review')
    risk_status = fields.Char(compute='_review')

    def _selection_label(self, name):
        return dict(self._fields[name]._description_selection(self.env)).get(self[name], '')

    def _decisions(self):
        self.ensure_one()
        self.check_access('read')
        decisions = self.env['jakh.health.acceptance'].search([
            ('company_id', '=', self.company_id.id), ('check_code', '=', self.result_id.check_code)],
            order='id desc')
        key = self.sudo().stable_key
        return decisions.filtered(lambda risk: risk.sudo().stable_key == key)[:1]

    @api.depends_context('uid', 'lang', 'allowed_company_ids')
    def _review(self):
        tr = self.env._
        for result, items in self.grouped('result_id').items():
            old = result._baseline()
            prior = {item.stable_key: item for item in old.item_ids.sudo()}
            decisions = self.env['jakh.health.acceptance'].search([
                ('company_id', '=', result.company_id.id), ('check_code', '=', result.check_code)], order='id')
            latest = {decision.stable_key: decision for decision in decisions.sudo()}
            for item in items:
                key = item.sudo().stable_key
                previous = prior.get(key)
                item.change = tr('No baseline')
                if previous:
                    item.change = tr('Unchanged') if previous.facts_key == item.sudo().facts_key else tr('Changed')
                elif old and old.total == len(old.item_ids):
                    item.change = tr('New')
                decision = latest.get(key)
                item.risk_status = tr('Open')
                if decision:
                    if decision.facts_key != item.sudo().facts_key:
                        item.risk_status = tr('Facts changed')
                    elif decision.date_until < today():
                        item.risk_status = tr('Expired')
                    else:
                        item.risk_status = tr('Accepted until %s', str(decision.date_until))

    def action_accept(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=self.env._('Accept risk'),
                    res_model='jakh.health.risk.wizard', views=[(False, 'form')], target='new',
                    context={'default_item_id': self.id})


class RiskWizard(models.TransientModel):
    _name = 'jakh.health.risk.wizard'
    _description = 'Accept risk'

    item_id = fields.Many2one('jakh.health.item', required=True)
    reason = fields.Text(required=True)
    date_until = fields.Date(required=True, string='Accepted until')

    def action_confirm(self):
        self.ensure_one()
        self.check_access('read')
        user = self.env.user
        if user.jakh_access_readonly or not user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('Only a Construction Director can accept a risk.'))
        item = self.item_id
        item.check_access('read')
        result = item.result_id
        company = self.env.company
        latest = self.env['jakh.health.run'].search([('company_id', '=', company.id),
                                                   ('state', '=', 'done')], limit=1)
        if result.run_id != latest or result.result != 'problems':
            raise UserError(self.env._('Select a finding from the latest finished run of the current company.'))
        if self.date_until < today() or not self.reason.strip():
            raise UserError(self.env._('Enter a reason and an end date of today or later.'))
        decision = item._decisions()
        if decision and decision.sudo().facts_key == item.sudo().facts_key and decision.date_until >= today():
            raise UserError(self.env._('This risk is already accepted.'))
        values = dict(company_id=company.id, check_code=result.check_code, area=result.area,
                      stable_key=item.sudo().stable_key, facts_key=item.sudo().facts_key,
                      res_model=item.res_model, res_id=item.res_id, reason=self.reason.strip(),
                      date_until=self.date_until, accepted_by_id=user.id, accepted_at=fields.Datetime.now())
        risk = self.env['jakh.health.acceptance'].sudo().create(values)
        self.env['jakh.audit.event']._append(company, 'health.risk.accepted', risk,
                                             {'check': result.check_code, 'until': str(self.date_until)})
        self.env['jakh.health.item'].invalidate_model(['risk_status'])
        return {'type': 'ir.actions.client', 'tag': 'reload'}


class Report(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_health.health_pdf'}
