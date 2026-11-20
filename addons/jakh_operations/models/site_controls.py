"""Bank guarantees and bonds register, and the daily site diary."""
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_assurance.models.documents import claim_photos

from .procurement import require_role

FINANCIAL = 'jakh_core.group_financial'
GUARANTEE_ROLES = ['group_manager', 'group_finance', 'group_commercial']
DIARY_ROLES = ['group_manager', 'group_project_manager', 'group_technical', 'group_planner', 'group_quality']
DIARY_APPROVERS = ['group_manager', 'group_project_manager']
REMINDER_DAYS = 30
# An in-process capability; RPC callers cannot forge workflow transitions with JSON context.
_GUARANTEE_TRANSITION = object()


class BankGuarantee(models.Model):
    _name = 'jakh.bank.guarantee'
    _description = 'Bank guarantee or bond'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'expiry_date, id'

    name = fields.Char(string='Guarantee number', required=True, tracking=True)
    kind = fields.Selection([('bid', 'Bid bond'), ('performance', 'Performance bond'), ('advance', 'Advance payment guarantee'),
                             ('retention', 'Retention bond'), ('other', 'Other guarantee')],
                            required=True, default='performance', tracking=True)
    direction = fields.Selection([('issued', 'Issued for us (we are the applicant)'), ('received', 'Received from a subcontractor or supplier')],
                                 required=True, default='issued', tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', string='Beneficiary / provider', required=True, check_company=True, tracking=True,
                                 help='Issued: the client or employer who can call the guarantee. Received: the subcontractor or supplier who provided it.')
    bank_id = fields.Many2one('res.partner', string='Issuing bank', required=True, check_company=True, tracking=True)
    contract_id = fields.Many2one('jakh.project.contract', string='Client contract', check_company=True, ondelete='restrict', tracking=True)
    agreement_id = fields.Many2one('jakh.subcontract.finance.agreement', string='Subcontract agreement', check_company=True,
                                   ondelete='restrict', tracking=True)
    lead_id = fields.Many2one('crm.lead', string='Tender', check_company=True, ondelete='restrict', tracking=True)
    project_id = fields.Many2one('project.project', compute='_compute_project', store=True, index=True)
    amount = fields.Monetary(required=True, groups=FINANCIAL, tracking=True)
    issue_date = fields.Date(required=True, tracking=True)
    expiry_date = fields.Date(required=True, tracking=True)
    released_date = fields.Date(readonly=True, copy=False)
    responsible_id = fields.Many2one('res.users', string='Responsible', required=True, default=lambda self: self.env.user, tracking=True)
    notes = fields.Text()
    state = fields.Selection([('draft', 'Draft'), ('active', 'Active'), ('released', 'Released'), ('claimed', 'Called by beneficiary'),
                              ('expired', 'Expired'), ('cancelled', 'Cancelled')], required=True, default='draft', readonly=True, tracking=True, string='Status')
    expiry_reminded = fields.Boolean(readonly=True, copy=False)
    days_to_expiry = fields.Integer(compute='_compute_days_to_expiry')
    _server_fields = {'state', 'released_date', 'expiry_reminded'}
    # While live, only the expiry (bank extension), owner and notes may change.
    _live_fields = {'expiry_date', 'responsible_id', 'notes'}

    _name_unique = models.Constraint('UNIQUE(company_id, bank_id, name)', 'This guarantee number is already registered for that bank.')

    @api.depends('contract_id.project_id', 'agreement_id.project_id')
    def _compute_project(self):
        for row in self:
            row.project_id = row.contract_id.project_id or row.agreement_id.project_id

    @api.depends('expiry_date')
    def _compute_days_to_expiry(self):
        today = fields.Date.context_today(self)
        for row in self:
            row.days_to_expiry = (row.expiry_date - today).days if row.expiry_date else 0

    @api.constrains('amount', 'issue_date', 'expiry_date', 'contract_id', 'agreement_id', 'lead_id', 'kind', 'direction')
    def _check_terms(self):
        for row in self:
            if row.amount <= 0:
                raise ValidationError(_('A guarantee needs a positive amount.'))
            if row.expiry_date < row.issue_date:
                raise ValidationError(_('The expiry date cannot be before the issue date.'))
            if row.kind == 'bid' and not row.lead_id:
                raise ValidationError(_('Link a bid bond to its tender.'))
            if row.kind in ('performance', 'advance', 'retention') and not (row.contract_id or row.agreement_id):
                raise ValidationError(_('Link a performance, advance or retention guarantee to its contract or subcontract agreement.'))
            if row.direction == 'received' and row.contract_id and not row.agreement_id:
                raise ValidationError(_('A guarantee received from a subcontractor belongs to its subcontract agreement.'))

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, GUARANTEE_ROLES)
        if any(set(values) & self._server_fields for values in values_list):
            raise AccessError(_('Guarantee status is assigned by its actions.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & self._server_fields and self.env.context.get('_jakh_guarantee_transition') is not _GUARANTEE_TRANSITION:
            raise AccessError(_('Use the guarantee actions to change its status.'))
        if self.env.context.get('_jakh_guarantee_transition') is not _GUARANTEE_TRANSITION:
            require_role(self.env, GUARANTEE_ROLES)
            if self.filtered(lambda row: row.state != 'draft') and set(values) - self._live_fields:
                raise UserError(_('An active or closed guarantee keeps its terms. Change only the expiry (a bank extension), the responsible person or notes.'))
            if 'expiry_date' in values and self.filtered(lambda row: row.state not in ('draft', 'active')):
                raise UserError(_('Only an active guarantee can be extended.'))
        result = super().write(values)
        if 'expiry_date' in values and self.env.context.get('_jakh_guarantee_transition') is not _GUARANTEE_TRANSITION:
            for row in self.filtered(lambda row: row.state == 'active'):
                row._transition(expiry_reminded=False)
                self.env['jakh.audit.event']._append(row.company_id, 'guarantee.extended', row, {'expiry_date': str(row.expiry_date)})
        return result

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Only draft guarantees can be deleted. Cancel or release a live guarantee instead.'))
        return super().unlink()

    def _transition(self, **values):
        self.check_access('write')
        result = self.with_context(_jakh_guarantee_transition=_GUARANTEE_TRANSITION).write(values)
        if 'state' in values:
            for row in self:
                self.env['jakh.audit.event']._append(row.company_id, 'guarantee.' + row.state, row,
                                                    {'kind': row.kind, 'direction': row.direction, 'expiry_date': str(row.expiry_date)})
        return result

    def action_activate(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            if row.state != 'draft':
                raise UserError(_('Activate a draft guarantee.'))
            row._transition(state='active')
        return True

    def action_release(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            if row.state not in ('active', 'expired'):
                raise UserError(_('Release an active or expired guarantee.'))
            row._transition(state='released', released_date=fields.Date.context_today(self))
        return True

    def action_claimed(self):
        require_role(self.env, ['group_manager'])
        for row in self:
            if row.state != 'active':
                raise UserError(_('Only an active guarantee can be called.'))
            row._transition(state='claimed')
        return True

    def action_cancel(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            if row.state != 'draft':
                raise UserError(_('Cancel a draft guarantee. Release a live one instead.'))
            row._transition(state='cancelled')
        return True

    @api.model
    def _cron_expiry(self):
        """Mark lapsed guarantees expired and remind owners once, 30 days before expiry."""
        today = fields.Date.context_today(self)
        lapsed = self.search([('state', '=', 'active'), ('expiry_date', '<', today)])
        for row in lapsed:
            row._transition(state='expired')
        due = self.search([('state', '=', 'active'), ('expiry_reminded', '=', False),
                           ('expiry_date', '<=', today + relativedelta(days=REMINDER_DAYS))])
        for row in due:
            row.activity_schedule('mail.mail_activity_data_todo', date_deadline=row.expiry_date, user_id=row.responsible_id.id,
                                  summary=_('Guarantee %(name)s expires on %(date)s: extend or release it.',
                                            name=row.name, date=row.expiry_date))
            row._transition(expiry_reminded=True)
        return True


class SiteDiary(models.Model):
    _name = 'jakh.site.diary'
    _description = 'Daily site diary'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'date desc, id desc'

    project_id = fields.Many2one('project.project', required=True, ondelete='restrict', index=True, tracking=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    date = fields.Date(required=True, default=fields.Date.context_today, index=True, tracking=True)
    weather = fields.Selection([('clear', 'Clear'), ('hot', 'Very hot (heat-stress controls)'), ('windy', 'Windy'),
                                ('sandstorm', 'Sandstorm / dust'), ('rain', 'Rain'), ('fog', 'Fog')], required=True, default='clear')
    temperature = fields.Float(string='Peak temperature (°C)')
    manpower_line_ids = fields.One2many('jakh.site.diary.manpower', 'diary_id', string='Manpower')
    equipment_line_ids = fields.One2many('jakh.site.diary.equipment', 'diary_id', string='Equipment')
    manpower_total = fields.Integer(compute='_compute_totals', store=True, string='Workers on site')
    equipment_total = fields.Integer(compute='_compute_totals', store=True, string='Equipment units')
    work_done = fields.Text(string='Work carried out', required=True)
    delays = fields.Text(string='Delays and disruptions')
    lost_hours = fields.Float(string='Hours lost')
    instructions = fields.Text(string='Instructions, visitors and inspections')
    hse_notes = fields.Text(string='Safety observations')
    photo_ids = fields.Many2many('ir.attachment', 'jakh_site_diary_photo_rel', 'diary_id', 'attachment_id', string='Photos')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved')],
                             required=True, default='draft', readonly=True, tracking=True, string='Status')
    approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    _server_fields = {'state', 'approved_by', 'approved_at'}

    _project_date_unique = models.Constraint('UNIQUE(project_id, date)', 'This project already has a site diary for that date.')

    @api.depends('project_id', 'date')
    def _compute_display_name(self):
        for row in self:
            row.display_name = '%s · %s' % (row.project_id.display_name or '', row.date or '')

    @api.depends('manpower_line_ids.count', 'equipment_line_ids.count')
    def _compute_totals(self):
        for row in self:
            row.manpower_total = sum(row.manpower_line_ids.mapped('count'))
            row.equipment_total = sum(row.equipment_line_ids.mapped('count'))

    @api.constrains('date', 'lost_hours')
    def _check_values(self):
        today = fields.Date.context_today(self)
        for row in self:
            if row.date > today:
                raise ValidationError(_('A site diary records a day that has happened.'))
            if row.lost_hours < 0:
                raise ValidationError(_('Hours lost cannot be negative.'))

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, DIARY_ROLES)
        if any(set(values) & self._server_fields for values in values_list):
            raise AccessError(_('Site diary status is assigned by its actions.'))
        records = super().create(values_list)
        claim_photos(records, 'photo_ids')
        return records

    def write(self, values):
        if self.env.context.get('_jakh_diary_transition') is not True:
            require_role(self.env, DIARY_ROLES)
            if set(values) & self._server_fields:
                raise AccessError(_('Use the site diary actions to change its status.'))
            if self.filtered(lambda row: row.state != 'draft'):
                raise UserError(_('A submitted site diary is a record of the day. Return it to draft to correct it.'))
        result = super().write(values)
        if 'photo_ids' in values:
            claim_photos(self, 'photo_ids')
        return result

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Only draft site diaries can be deleted.'))
        return super().unlink()

    def _check_editable(self):
        if self.filtered(lambda row: row.state != 'draft') and self.env.context.get('_jakh_diary_transition') is not True:
            raise UserError(_('A submitted site diary is a record of the day. Return it to draft to correct it.'))

    def _transition(self, **values):
        self.check_access('write')
        result = self.with_context(_jakh_diary_transition=True).write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'site_diary.' + row.state, row,
                                                {'project_id': row.project_id.id, 'date': str(row.date)})
        return result

    def action_submit(self):
        require_role(self.env, DIARY_ROLES)
        for row in self:
            if row.state != 'draft':
                raise UserError(_('Submit a draft site diary.'))
            if not row.manpower_line_ids:
                raise UserError(_('Record the manpower on site before submitting the diary.'))
            row._transition(state='submitted')
        return True

    def action_approve(self):
        require_role(self.env, DIARY_APPROVERS)
        for row in self:
            if row.state != 'submitted':
                raise UserError(_('Approve a submitted site diary.'))
            if row.create_uid == self.env.user and not self.env.user.has_group('jakh_core.group_manager'):
                raise UserError(_('Another person must approve the site diary you prepared.'))
            row._transition(state='approved', approved_by=self.env.uid, approved_at=fields.Datetime.now())
        return True

    def action_return(self):
        require_role(self.env, DIARY_APPROVERS)
        for row in self:
            if row.state != 'submitted':
                raise UserError(_('Return a submitted site diary.'))
            row._transition(state='draft')
        return True


class SiteDiaryManpower(models.Model):
    _name = 'jakh.site.diary.manpower'
    _description = 'Site diary manpower'

    diary_id = fields.Many2one('jakh.site.diary', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='diary_id.company_id', store=True)
    trade = fields.Char(required=True, help='For example: masons, steel fixers, electricians, foremen.')
    party = fields.Char(string='Own staff or subcontractor', help='Leave empty for own staff; otherwise the subcontractor name.')
    count = fields.Integer(string='Workers', required=True, default=1)
    hours = fields.Float(string='Hours each', default=8)

    @api.constrains('count', 'hours')
    def _check_numbers(self):
        if any(row.count < 0 or row.hours < 0 for row in self):
            raise ValidationError(_('Workers and hours cannot be negative.'))

    @api.model_create_multi
    def create(self, values_list):
        self.env['jakh.site.diary'].browse([values.get('diary_id') for values in values_list]).exists()._check_editable()
        return super().create(values_list)

    def write(self, values):
        self.diary_id._check_editable()
        return super().write(values)

    def unlink(self):
        self.diary_id._check_editable()
        return super().unlink()


class SiteDiaryEquipment(models.Model):
    _name = 'jakh.site.diary.equipment'
    _description = 'Site diary equipment'

    diary_id = fields.Many2one('jakh.site.diary', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='diary_id.company_id', store=True)
    name = fields.Char(string='Equipment', required=True, help='For example: tower crane, excavator, concrete pump.')
    count = fields.Integer(string='Units', required=True, default=1)
    hours = fields.Float(string='Working hours each', default=8)
    idle_hours = fields.Float(string='Idle hours each')

    @api.constrains('count', 'hours', 'idle_hours')
    def _check_numbers(self):
        if any(row.count < 0 or row.hours < 0 or row.idle_hours < 0 for row in self):
            raise ValidationError(_('Units and hours cannot be negative.'))

    @api.model_create_multi
    def create(self, values_list):
        self.env['jakh.site.diary'].browse([values.get('diary_id') for values in values_list]).exists()._check_editable()
        return super().create(values_list)

    def write(self, values):
        self.diary_id._check_editable()
        return super().write(values)

    def unlink(self):
        self.diary_id._check_editable()
        return super().unlink()
