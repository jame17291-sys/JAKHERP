"""HR-10 (HR Phase 2, December 2026): renewal of a worker's visa, work permit, Emirates ID, passport and health insurance.

A daily job looks at each active worker's expiry dates. When one comes within the first alert (90 days by default) it
opens a renewal with an owner (the employee's HR responsible, else an HR manager of the company) and a checklist
copied from that document's checklist. At each alert day (90, 60 and 30 by default) and once the document has expired,
the owner gets a to-do on the renewal and one digest of the day's alerts. Alert days and checklists are data HR
edits, not code. The government steps stay manual: JAKH records them and contacts no authority, insurer or provider.

When the owner marks the renewal done, the new expiry date is written to the employee and an audit event recorded.
"""
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

DOCUMENTS = [('visa', 'Visa'), ('work_permit', 'Work permit'), ('emirates_id', 'Emirates ID'),
             ('passport', 'Passport'), ('health_insurance', 'Health insurance')]
# The expiry date of each document on hr.employee (the passport's is the current version's, read through it).
EXPIRY_FIELDS = {'visa': 'visa_expire', 'work_permit': 'work_permit_expiration_date',
                 'emirates_id': 'jakh_emirates_id_expiry', 'passport': 'passport_expiration_date',
                 'health_insurance': 'jakh_health_insurance_expiry'}
HR = 'hr.group_hr_user'


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    jakh_health_insurance_expiry = fields.Date(
        string='Health insurance expiry', groups=HR, tracking=True,
        help='Expiry date of the employer-paid health insurance. Document renewals alert on it like the visa.')


class DocumentAlertDay(models.Model):
    _name = 'jakh.document.alert.day'
    _description = 'Document renewal alert day'
    _order = 'days desc, id'

    days = fields.Integer(string='Days before expiry', required=True,
                          help='The renewal owner gets a to-do this many days before a document expires.')
    active = fields.Boolean(default=True)

    _days_positive = models.Constraint('CHECK(days > 0)', 'An alert comes a number of days before the expiry.')
    _days_unique = models.Constraint('UNIQUE(days)', 'Each alert day is listed once.')


class DocumentChecklistItem(models.Model):
    _name = 'jakh.document.checklist.item'
    _description = 'Document renewal checklist step'
    _order = 'document, sequence, id'

    document = fields.Selection(DOCUMENTS, string='Document', required=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Step', required=True, translate=True)


class DocumentRenewal(models.Model):
    _name = 'jakh.document.renewal'
    _description = 'Document renewal'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'expiry_date, id'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, index=True,
                                  ondelete='restrict')
    company_id = fields.Many2one(related='employee_id.company_id', store=True, string='Company')
    document = fields.Selection(DOCUMENTS, string='Document', required=True, readonly=True)
    expiry_date = fields.Date(string='Expires on', required=True, readonly=True, tracking=True)
    days_left = fields.Integer(string='Days left', compute='_compute_days_left')
    owner_id = fields.Many2one('res.users', string='Owner', tracking=True, domain=[('share', '=', False)],
                               help='Who sees the renewal through. The alerts go to them.')
    state = fields.Selection([('open', 'Open'), ('done', 'Renewed'), ('cancelled', 'Not renewed')], string='Status',
                             default='open', required=True, readonly=True, tracking=True)
    alerted = fields.Boolean(readonly=True, copy=False)
    alert_days = fields.Integer(string='Last alert (days before expiry)', readonly=True, copy=False,
                                help='0 once the document has expired.')
    step_ids = fields.One2many('jakh.document.renewal.step', 'renewal_id', string='Checklist')
    new_expiry_date = fields.Date(string='New expiry date', tracking=True)
    note = fields.Text(string='Notes')
    renewed_by_id = fields.Many2one('res.users', string='Closed by', readonly=True, copy=False)
    renewed_on = fields.Date(string='Closed on', readonly=True, copy=False)

    @api.depends('employee_id', 'document')
    def _compute_display_name(self):
        labels = dict(self._fields['document']._description_selection(self.env))
        for renewal in self:
            renewal.display_name = '%s: %s' % (renewal.employee_id.name or '', labels.get(renewal.document, ''))

    @api.depends('expiry_date')
    def _compute_days_left(self):
        today = fields.Date.context_today(self)
        for renewal in self:
            renewal.days_left = (renewal.expiry_date - today).days if renewal.expiry_date else 0

    @api.constrains('employee_id', 'document', 'state')
    def _check_one_open(self):
        for renewal in self.filtered(lambda record: record.state == 'open'):
            if self.search_count([('employee_id', '=', renewal.employee_id.id), ('document', '=', renewal.document),
                                  ('state', '=', 'open'), ('id', '!=', renewal.id)]):
                raise ValidationError(self.env._(_lt('This document of this employee already has an open renewal.')))

    @api.model_create_multi
    def create(self, vals_list):
        Item = self.env['jakh.document.checklist.item']
        for values in vals_list:
            if 'step_ids' not in values and values.get('document'):
                values['step_ids'] = [fields.Command.create({'sequence': item.sequence, 'name': item.name})
                                      for item in Item.search([('document', '=', values['document'])])]
        return super().create(vals_list)

    def unlink(self):
        raise AccessError(self.env._(_lt('Renewals are kept: mark one as not renewed instead.')))

    def _require_open(self):
        if any(renewal.state != 'open' for renewal in self):
            raise UserError(self.env._(_lt('Only an open renewal can be closed.')))

    def action_done(self):
        """The document is renewed: the new expiry date goes onto the employee."""
        self._require_open()
        for renewal in self:
            missing = renewal.step_ids.filtered(lambda step: not step.done)
            if missing:
                raise UserError(self.env._(_lt('Tick each step of the checklist first: %(steps)s.',
                                                steps=', '.join(missing.mapped('name')))))
            if not renewal.new_expiry_date or renewal.new_expiry_date <= renewal.expiry_date:
                raise UserError(self.env._(_lt('Enter the new expiry date, later than the one being renewed.')))
            field = EXPIRY_FIELDS[renewal.document]
            renewal.employee_id[field] = renewal.new_expiry_date
            renewal.write({'state': 'done', 'renewed_by_id': self.env.uid,
                           'renewed_on': fields.Date.context_today(self)})
            renewal.activity_unlink(['mail.mail_activity_data_todo'])
            self.env['jakh.audit.event']._append(renewal.company_id, 'document.renewed', renewal, {
                'employee_id': renewal.employee_id.id, 'document': renewal.document,
                'expiry_date': fields.Date.to_string(renewal.expiry_date),
                'new_expiry_date': fields.Date.to_string(renewal.new_expiry_date)})
        return True

    def action_cancel(self):
        """Not renewed (the worker leaves, or the document is no longer needed): the notes say why."""
        self._require_open()
        for renewal in self:
            if not (renewal.note or '').strip():
                raise UserError(self.env._(_lt('Say in the notes why the document is not renewed.')))
            renewal.write({'state': 'cancelled', 'renewed_by_id': self.env.uid,
                           'renewed_on': fields.Date.context_today(self)})
            renewal.activity_unlink(['mail.mail_activity_data_todo'])
            self.env['jakh.audit.event']._append(renewal.company_id, 'document.not_renewed', renewal, {
                'employee_id': renewal.employee_id.id, 'document': renewal.document,
                'expiry_date': fields.Date.to_string(renewal.expiry_date)})
        return True

    # ------------------------------------------------------------ daily alerts

    @api.model
    def _jakh_default_owner(self, employee):
        if employee.hr_responsible_id and not employee.hr_responsible_id.share:
            return employee.hr_responsible_id
        managers = self.env.ref('hr.group_hr_manager').sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and employee.company_id in user.company_ids
            and user.id != self.env.ref('base.user_root').id)
        return managers.sorted('id')[:1]

    @api.model
    def _jakh_documents(self, employee):
        """{document: expiry date} of the worker, without the Emirates ID for a Saudi employer (as the overview)."""
        documents = {}
        for document, field in EXPIRY_FIELDS.items():
            if document == 'emirates_id' and employee.company_id.root_id.country_id.code == 'SA':
                continue
            if employee[field]:
                documents[document] = employee[field]
        return documents

    @api.model
    def _cron_document_alerts(self):
        """Open the renewals coming within the first alert day; alert each owner once per alert day and on expiry."""
        Renewal = self.sudo()
        days = sorted(self.env['jakh.document.alert.day'].sudo().search([]).mapped('days'), reverse=True)
        if not days:
            return
        today = fields.Date.context_today(self)
        horizon = today + timedelta(days=days[0])
        domain = ['|'] * (len(EXPIRY_FIELDS) - 1) + [(field, '<=', horizon) for field in EXPIRY_FIELDS.values()]
        employees = self.env['hr.employee'].sudo().search(domain)
        renewals = Renewal.search([('employee_id', 'in', employees.ids)])
        open_renewals = {(renewal.employee_id.id, renewal.document): renewal
                         for renewal in renewals.filtered(lambda renewal: renewal.state == 'open')}
        # A renewal closed as not renewed is not opened again for the same expiry date.
        closed = {(renewal.employee_id.id, renewal.document, renewal.expiry_date)
                  for renewal in renewals.filtered(lambda renewal: renewal.state == 'cancelled')}
        digest = {}
        for employee in employees:
            for document, expiry in self._jakh_documents(employee).items():
                if expiry > horizon:
                    continue
                renewal = open_renewals.get((employee.id, document))
                if not renewal and (employee.id, document, expiry) in closed:
                    continue
                if not renewal:
                    owner = self._jakh_default_owner(employee)
                    renewal = Renewal.create({'employee_id': employee.id, 'document': document, 'expiry_date': expiry,
                                              'owner_id': owner.id})
                elif renewal.expiry_date != expiry:
                    # HR corrected the date: the alerts start again from the new one.
                    renewal.write({'expiry_date': expiry, 'alerted': False, 'alert_days': 0})
                left = (expiry - today).days
                stage = 0 if left < 0 else min(day for day in days if left <= day)
                if renewal.alerted and stage >= renewal.alert_days:
                    continue
                renewal.write({'alerted': True, 'alert_days': stage})
                if renewal.owner_id:
                    renewal._jakh_alert(stage)
                    digest.setdefault(renewal.owner_id, Renewal)
                    digest[renewal.owner_id] |= renewal
        for owner, renewals in digest.items():
            self._jakh_send_digest(owner, renewals)

    def _jakh_summary(self, lang):
        self.ensure_one()
        env = self.with_context(lang=lang).env
        label = dict(self._fields['document']._description_selection(env))[self.document]
        on = format_date(env, self.expiry_date)
        if self.expiry_date < fields.Date.context_today(self):
            return env._(_lt('%(document)s of %(employee)s expired on %(date)s', document=label,
                             employee=self.employee_id.name, date=on))
        return env._(_lt('%(document)s of %(employee)s expires on %(date)s', document=label,
                         employee=self.employee_id.name, date=on))

    def _jakh_alert(self, stage):
        self.ensure_one()
        today = fields.Date.context_today(self)
        self.activity_schedule('mail.mail_activity_data_todo', date_deadline=max(self.expiry_date, today),
                               summary=self._jakh_summary(self.owner_id.lang or self.env.lang), user_id=self.owner_id.id)

    @api.model
    def _jakh_send_digest(self, owner, renewals):
        lang = owner.lang or self.env.lang
        env = self.with_context(lang=lang).env
        items = Markup('').join(Markup('<li>%s</li>') % renewal._jakh_summary(lang)
                                for renewal in renewals.sorted('expiry_date'))
        body = Markup('<p>%s</p><ul>%s</ul>') % (
            env._(_lt('Documents to renew: %(count)s new alerts today.', count=len(renewals))), items)
        self.env['jakh.document.renewal'].sudo().message_notify(
            partner_ids=owner.partner_id.ids, subject=env._(_lt('Document renewals')), body=body)


class DocumentRenewalStep(models.Model):
    _name = 'jakh.document.renewal.step'
    _description = 'Document renewal step'
    _order = 'renewal_id, sequence, id'

    renewal_id = fields.Many2one('jakh.document.renewal', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='renewal_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Step', required=True)
    done = fields.Boolean(string='Done')
    done_by_id = fields.Many2one('res.users', string='Done by', readonly=True)
    done_on = fields.Date(string='Done on', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        steps = super().create(vals_list)
        steps._check_open()
        return steps

    def write(self, vals):
        self._check_open()
        if 'done' in vals:
            vals = dict(vals, done_by_id=self.env.uid if vals['done'] else False,
                        done_on=fields.Date.context_today(self) if vals['done'] else False)
        return super().write(vals)

    def unlink(self):
        self._check_open()
        return super().unlink()

    def _check_open(self):
        if any(step.renewal_id.state != 'open' for step in self):
            raise UserError(self.env._(_lt('The checklist of a closed renewal is kept as it was.')))
