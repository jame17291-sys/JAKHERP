"""In-app scheduled reports, calculated separately under each recipient's own access.

A delivery never sends the owner's broader snapshot to recipients. Designations select
candidates; current company, project, model and field rights decide what each receives.
"""
import json
from datetime import timedelta

from markupsafe import Markup, escape
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from .construction_overview import SOURCES

CUSTOM_TYPES = ('project_pack', 'plant_utilisation', 'prelims_recovery', 'portfolio')


def payload(env, report_type, project, date):
    """Read business data only through the supplied user's environment, never sudo."""
    project.check_access('read')
    base = {'report_type': report_type, 'as_of': str(date), 'project': project.display_name,
            'company': project.company_id.display_name, 'currency': project.company_id.currency_id.name,
            'scope': env._('Your projects only'), 'generated_by': env.uid}
    if report_type == 'project_pack':
        month_end = date.replace(day=1) - timedelta(days=1)
        snapshot = env['jakh.cost.snapshot'].search([
            ('project_id', '=', project.id), ('period', '=', month_end), ('state', '=', 'approved')], limit=1)
        if not snapshot:
            raise UserError(env._('Approve the previous month-end snapshot before scheduling its project pack.'))
        base['pack'] = snapshot._jakh_pack_payload()
        return json.loads(json.dumps(base, default=str))
    model, names = {
        'plant_utilisation': ('jakh.plant.utilisation', ['date', 'equipment_id', 'worked_hours', 'idle_hours', 'recorded_hours']),
        'prelims_recovery': ('jakh.prelims.recovery', ['project_id', 'wbs_id', 'budget', 'commitment', 'actual', 'certified', 'billed', 'balance']),
        'portfolio': ('jakh.project.portfolio.summary', ['project_id', 'as_of', 'refreshed_at', 'revised_budget', 'committed', 'actual', 'forecast', 'margin']),
    }[report_type]
    Model = env[model]
    domain = [('company_id', '=', project.company_id.id)]
    if report_type != 'portfolio':
        domain += [('project_id', '=', project.id)]
    if report_type == 'plant_utilisation':
        domain += [('date', '>=', date.replace(day=1)), ('date', '<=', date)]
    if report_type == 'prelims_recovery':
        domain += [('date', '<=', date)]
    # search_read checks field access as well as model and row access.
    base['model'] = model
    base['rows'] = Model.search_read(domain, names)
    base['totals'] = {name: sum(row[name] for row in base['rows']) for name in names
                      if Model._fields[name].type in ('float', 'monetary', 'integer')}
    return json.loads(json.dumps(base, default=str))


class ReportSchedule(models.Model):
    _inherit = 'jakh.report.schedule'

    report_type = fields.Selection(selection_add=[('project_pack', 'Month-end project pack'),
        ('plant_utilisation', 'Plant utilisation'), ('prelims_recovery', 'Preliminaries recovery'),
        ('portfolio', 'Executive portfolio')], ondelete={key: 'cascade' for key in CUSTOM_TYPES})
    recipient_preset_ids = fields.Many2many('jakh.access.preset', string='Recipient designations',
        help='Each active person with a selected access preset receives their own permission-filtered snapshot in the app.')
    send_email = fields.Boolean(string='Also send it by email', help='The owner gets each run at the email address of their account, and '
        'each recipient gets their own, permission-filtered copy. Off: the report stays in the app.')

    def _send_report(self, delivery, recipient, body='', attachments=False):
        """Queue one report for one person who may read it. An account without an email address keeps it in the app only."""
        if not self.sudo().send_email or not recipient.email:
            return
        schedule = self.sudo().with_context(lang=recipient.lang or 'en_US')
        kind = dict(schedule._fields['report_type']._description_selection(schedule.env)).get(schedule.report_type, '')
        subject = schedule.env._('%(report)s, %(project)s, %(date)s', report=kind, project=schedule.project_id.name, date=delivery.sudo().run_on)
        intro = Markup('<p>%s</p>') % schedule.env._('This is the report you receive on a schedule from %s.', schedule.company_id.name)
        schedule.env['mail.mail'].create({
            'subject': subject, 'body_html': intro + Markup(body or ''), 'email_to': recipient.email_formatted,
            'email_from': schedule.company_id.email_formatted or schedule.env.user.email_formatted, 'auto_delete': True,
            'attachment_ids': [(4, attachment.id) for attachment in (attachments or [])]})

    def _snapshot(self, as_of=False):
        if self.report_type not in CUSTOM_TYPES:
            return super()._snapshot(as_of=as_of)
        self.check_access('read')
        return payload(self.env, self.report_type, self.project_id, fields.Date.to_date(as_of or fields.Date.context_today(self)))

    def _run_once(self, scheduled=False, run_on=False, run_key=False):
        done = self.sudo().delivery_ids.filtered(lambda row: row.state == 'generated')
        delivery = super()._run_once(scheduled=scheduled, run_on=run_on, run_key=run_key)
        if delivery and delivery.state == 'generated' and delivery.sudo() not in done:
            report = delivery.sudo().with_context(lang=self.sudo().owner_id.lang or 'en_US')
            self._send_report(delivery, report.owner_id, report.report_html if self.report_type in CUSTOM_TYPES else '', report.xlsx_attachment_id)
        if not delivery or delivery.state != 'generated' or self.report_type not in CUSTOM_TYPES:
            return delivery
        # Metadata discovery only. Actual report reads below use recipient permissions.
        schedule = self.sudo()
        recipients = self.env['res.users'].sudo().search([
            ('active', '=', True), ('share', '=', False), ('jakh_access_preset_id', 'in', schedule.recipient_preset_ids.ids),
            ('company_ids', 'in', schedule.company_id.ids)])
        Inbox = self.env['jakh.report.inbox'].sudo()
        for recipient in recipients:
            if Inbox.search_count([('delivery_id', '=', delivery.id), ('recipient_id', '=', recipient.id)], limit=1):
                continue
            try:
                with self.env.cr.savepoint():
                    recipient_env = self.with_user(recipient).sudo(False).with_context(
                        allowed_company_ids=schedule.company_id.ids, lang=recipient.lang or 'en_US').env
                    project = recipient_env['project.project'].browse(schedule.project_id.id)
                    result = payload(recipient_env, schedule.report_type, project, delivery.run_on)
                    copy = Inbox._store({'delivery_id': delivery.id, 'recipient_id': recipient.id,
                        'project_id': project.id, 'company_id': schedule.company_id.id,
                        'report_type': schedule.report_type, 'generated_at': fields.Datetime.now(),
                        'snapshot': json.dumps(result, default=str, ensure_ascii=False)})
                    if recipient != schedule.owner_id:
                        self._send_report(delivery, recipient, copy.with_user(recipient).with_context(lang=recipient.lang or 'en_US').report_html)
            except (AccessError, UserError):
                # A designation alone never grants data rights. Another recipient can still receive theirs.
                continue
        return delivery


class ReportDelivery(models.Model):
    _inherit = 'jakh.report.delivery'

    report_html = fields.Html(compute='_compute_report_html', string='Report', sanitize=True)

    @api.depends('snapshot')
    def _compute_report_html(self):
        ReportInbox._compute_report_html(self)

    def _create_exports(self, snapshot):
        if snapshot['report_type'] not in CUSTOM_TYPES:
            return super()._create_exports(snapshot)
        # The new types are in-app snapshots, including the pack's structured sections.
        return None

    def action_open_report(self):
        self.ensure_one()
        self.check_access('read')
        if self.report_type not in CUSTOM_TYPES:
            return super().action_open_report()
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}


class ReportInbox(models.Model):
    _name = 'jakh.report.inbox'
    _description = 'My scheduled reports'
    _order = 'generated_at desc, id desc'
    _check_company_auto = True

    delivery_id = fields.Many2one('jakh.report.delivery', required=True, ondelete='restrict', readonly=True)
    recipient_id = fields.Many2one('res.users', required=True, readonly=True)
    project_id = fields.Many2one('project.project', required=True, readonly=True, check_company=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    report_type = fields.Selection([('project_pack', 'Month-end project pack'), ('plant_utilisation', 'Plant utilisation'), ('prelims_recovery', 'Preliminaries recovery'), ('portfolio', 'Executive portfolio')], readonly=True, required=True)
    generated_at = fields.Datetime(readonly=True, required=True)
    snapshot = fields.Text(readonly=True, required=True)
    report_html = fields.Html(compute='_compute_report_html', string='Report', sanitize=True)

    @api.depends('snapshot')
    def _compute_report_html(self):
        for record in self:
            data = json.loads(record.snapshot or '{}')
            sections = data.get('pack', {}).get('sections', [])
            if not sections:
                rows = data.get('rows', [])
                keys = [key for key in (rows[0] if rows else {}) if key != 'id']
                labels = record.env[data['model']].fields_get(keys) if data.get('model') else {}
                sections = [{'title': dict(record._fields['report_type']._description_selection(record.env)).get(record.report_type, ''), 'columns': [(key, labels.get(key, {}).get('string', key), 'text') for key in keys], 'rows': rows}]
            parts = [Markup('<p>%s · %s · %s</p>') % (escape(data.get('project', '')), escape(data.get('as_of', '')), escape(data.get('scope', '')))]
            for section in sections:
                columns = section.get('columns', [])
                parts.append(Markup('<h3>%s</h3><p>%s</p><table class="table table-sm"><thead><tr>') % (escape(section.get('title', '')), escape(section.get('note', ''))))
                parts.extend(Markup('<th>%s</th>') % escape(col[1]) for col in columns)
                parts.append(Markup('</tr></thead><tbody>'))
                for row in section.get('rows', []):
                    parts.append(Markup('<tr>'))
                    for col in columns:
                        value = row.get(col[0], '')
                        if isinstance(value, (list, tuple)) and len(value) == 2:
                            value = value[1]
                        parts.append(Markup('<td>%s</td>') % escape(str(value if value is not False else '')))
                    parts.append(Markup('</tr>'))
                parts.append(Markup('</tbody></table>'))
            record.report_html = Markup('').join(parts)

    _recipient_once = models.Constraint('UNIQUE(delivery_id, recipient_id)', 'A report is delivered once to each person.')

    @api.model_create_multi
    def create(self, values_list):
        raise AccessError(self.env._('Scheduled report snapshots are created by the scheduler.'))

    @api.model
    def _store(self, values):
        if not self.env.su:
            raise AccessError(self.env._('Scheduled report snapshots are created by the scheduler.'))
        return super().create(values)

    def write(self, values):
        raise AccessError(self.env._('Scheduled report snapshots are immutable.'))

    def unlink(self):
        raise AccessError(self.env._('Scheduled report snapshots cannot be deleted.'))


class ConstructionDashboard(models.Model):
    _inherit = 'spreadsheet.dashboard'

    jakh_construction_code = fields.Char(string='Construction dashboard code', readonly=True, copy=False)

    @api.model
    def get_jakh_dashboard_data(self, dashboard_id):
        """RPC carries the active company context; native dashboard HTTP downloads do not.

        Keep one company/currency per dashboard and retain the reader's normal record rules.
        No business values are embedded in the spreadsheet template.
        """
        dashboard = self.browse(dashboard_id).exists()
        dashboard.check_access('read')
        if not dashboard.jakh_construction_code:
            return False
        result = json.loads(dashboard._get_serialized_readonly_dashboard())
        result['jakh_construction_code'] = dashboard.jakh_construction_code
        snapshot = result['snapshot']
        # The companies the overview reports on (R45): the active ones holding the dashboard's records, one currency.
        source_model = SOURCES.get(dashboard.jakh_construction_code, (None,))[0]
        companies = self._jakh_reporting_companies(source_model) if source_model else self.env.company
        company = companies[:1]
        for source in [*snapshot.get('pivots', {}).values(), *snapshot.get('lists', {}).values()]:
            source['domain'] = source.get('domain', []) + [('company_id', 'in', companies.ids)]
            if 'name' in source:
                source['name'] = dashboard.name
        snapshot.setdefault('formats', {})['10'] = '#,##0.00 "' + company.currency_id.name + '"'
        snapshot['formats']['11'] = 'yyyy-mm-dd hh:mm'
        for sheet in snapshot['sheets']:
            if sheet['id'] != 'data':
                sheet['name'] = dashboard.name
                sheet['cells']['A1'] = dashboard.name
                # The optional spreadsheet detail must also keep monetary
                # columns readable; native defaults are too narrow for AED.
                sheet['cols'] = {'0': {'size': 300}, **{str(i): {'size': 190} for i in range(1, 6)}}
            sheet['cells']['B2'] = ', '.join(companies.mapped('display_name')) + ' (' + company.currency_id.name + ')'
            sheet.setdefault('formats', {})['B3'] = 11
            for cell in ('A5', 'C5', 'E5', 'G5'):
                if cell in sheet['cells']:
                    sheet['formats'][cell] = 10 if dashboard.jakh_construction_code in ('D1', 'D2', 'D5') else 12
            snapshot['formats']['12'] = '#,##0.##'
        result['default_currency'] = self.env['res.currency'].get_company_currency_for_spreadsheet(company.id)
        return result
