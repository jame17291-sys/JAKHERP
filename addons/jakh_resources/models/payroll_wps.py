"""Company-scoped offline WPS files and an explicit provider acceptance gate."""
import base64
from datetime import datetime
import hashlib
import json
import uuid
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

from . import wps_export

_lt = LazyTranslate('jakh_resources')
PAY = 'hr.group_hr_manager,jakh_core.group_finance'


def require_payroll(record, finance=False):
    if not (record.env.user.has_group('jakh_core.group_finance') or
            not finance and record.env.user.has_group('hr.group_hr_manager')):
        raise AccessError(record.env._(_lt('Payroll reviewer access is required.')))


class Employee(models.Model):
    _inherit = 'hr.employee'

    # Finance exports use the approved payslip snapshot; employee bank details
    # stay HR-only, so public employee prefetch never includes private fields.
    jakh_wps_routing = fields.Char(string='Employee WPS agent routing code', groups='hr.group_hr_manager', copy=False)
    jakh_wps_account = fields.Char(string='WPS salary account or card identifier', groups='hr.group_hr_manager', copy=False)


class Company(models.Model):
    _inherit = 'res.company'

    jakh_wps_settings_ids = fields.One2many('jakh.wps.company', 'company_id', string='WPS settings', groups=PAY)

    def action_jakh_wps_settings(self):
        self.ensure_one()
        self.check_access('read')
        require_payroll(self)
        if self not in self.env.companies:
            raise AccessError(self.env._(_lt('Select the company before configuring its WPS provider.')))
        settings = self.env['jakh.wps.company'].search([('company_id','=',self.id)])
        if not settings:
            settings = self.env['jakh.wps.company'].create({'company_id':self.id})
        return {'type':'ir.actions.act_window', 'res_model':settings._name, 'res_id':settings.id,
                'view_mode':'form', 'views':[(False,'form')], 'target':'current'}


class CompanyWPS(models.Model):
    _name = 'jakh.wps.company'
    _description = 'Company WPS provider settings'
    _rec_name = 'company_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                ondelete='restrict')
    provider = fields.Selection([('none', 'Not selected'), ('al_ansari', 'Al Ansari Exchange — UAE'),
                                 ('other', 'Other provider — mapping pending')], required=True, default='none')
    other_provider_name = fields.Char()
    employer_id = fields.Char(string='Employer WPS ID')
    employer_routing = fields.Char(string='Employer WPS bank routing code')
    specification = fields.Char(string='Provider specification reference',
        help='Record the provider document/version confirming identifiers, routing and net-pay mapping.')
    # HR-07: the company chooses the profile; a change, like any other, needs a new provider test acceptance.
    profile = fields.Selection([(wps_export.PROFILE, 'Reference draft 1: fixed pay only'),
                                (wps_export.PROFILE_2, 'Reference draft 2: with variable pay and half-pay days')],
                               string='File profile', required=True, default=wps_export.PROFILE,
                               help='Draft 2 puts approved overtime in the variable transfer and allows days paid in '
                                    'part. Each profile needs its own test file accepted by the provider.')
    test_export_id = fields.Many2one('jakh.wps.export', string='Test file sent to provider',
                                   check_company=True, ondelete='restrict')
    acceptance_reference = fields.Char(string='Provider acceptance reference')
    acceptance_evidence = fields.Text(string='Provider acceptance evidence',
        help='Record the provider response and its date. A locally generated file is not provider acceptance.')
    accepted_test_id = fields.Many2one('jakh.wps.export', readonly=True, ondelete='restrict')
    accepted_fingerprint = fields.Char(readonly=True)
    accepted_by_id = fields.Many2one('res.users', readonly=True)
    accepted_at = fields.Datetime(readonly=True)
    status = fields.Selection([('pending', 'Production WPS pending'),
                              ('accepted', 'Provider test acceptance recorded')], compute='_compute_status')
    _company_unique = models.Constraint('UNIQUE(company_id)', 'Choose one WPS provider configuration per company.')
    _editable = {'provider', 'other_provider_name', 'employer_id', 'employer_routing', 'specification',
                 'test_export_id', 'acceptance_reference', 'acceptance_evidence', 'profile'}

    def _fingerprint(self):
        self.ensure_one()
        value = [self.company_id.id, self.company_id.country_id.code, self.company_id.currency_id.name,
                 self.provider, self.other_provider_name, self.employer_id, self.employer_routing,
                 self.specification, self.profile]
        return hashlib.sha256(json.dumps(value, ensure_ascii=True).encode()).hexdigest()

    @api.depends('provider', 'other_provider_name', 'employer_id', 'employer_routing', 'specification', 'profile',
                 'accepted_fingerprint', 'company_id.country_id', 'company_id.currency_id')
    def _compute_status(self):
        for row in self:
            row.status = 'accepted' if row.accepted_fingerprint == row._fingerprint() else 'pending'

    def _lock(self):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_wps_company WHERE id=%s FOR UPDATE', [self.id])
        self.invalidate_recordset()

    @api.model_create_multi
    def create(self, values):
        require_payroll(self)
        if any(set(v)-self._editable-{'company_id'} for v in values):
            raise AccessError(self.env._(_lt('Use the provider acceptance action.')))
        # RPC/import contexts can contain default_* values even when the fields
        # are absent from vals. Never let those defaults forge acceptance.
        return super().create([dict(v, profile=v.get('profile') or wps_export.PROFILE, accepted_fingerprint=False,
            accepted_test_id=False, accepted_by_id=False, accepted_at=False) for v in values])

    def write(self, values):
        require_payroll(self)
        if set(values)-self._editable:
            raise AccessError(self.env._(_lt('Use the provider acceptance action.')))
        for row in self.sorted('id'):
            row._lock()
        # Any edited settings or submitted evidence require a new explicit review.
        return super().write(dict(values, accepted_fingerprint=False, accepted_test_id=False,
                                  accepted_by_id=False, accepted_at=False))

    def unlink(self):
        raise AccessError(self.env._(_lt('WPS settings and exports are retained for audit.')))

    def _validate_profile(self):
        self.ensure_one()
        if (self.provider != 'al_ansari' or self.profile not in wps_export.PROFILES
                or self.company_id.country_id.code != 'AE' or self.company_id.currency_id.name != 'AED'
                or not (self.specification or '').strip()):
            raise UserError(self.env._(_lt('Choose the UAE Al Ansari draft profile and record the provider specification. Other providers require their own reviewed mapping.')))

    def action_accept_test(self):
        require_payroll(self, finance=True)
        self._lock()
        self._validate_profile()
        test = self.test_export_id
        test.check_access('read')
        if (not test or test.purpose != 'test' or test.company_id != self.company_id
                or test.configuration_fingerprint != self._fingerprint()
                or test.payroll_id.state != 'posted' or test.payroll_id.move_id.state != 'posted'
                or not (self.acceptance_reference or '').strip()
                or not (self.acceptance_evidence or '').strip()):
            raise UserError(self.env._(_lt('Select this company’s current test export and record the provider’s acceptance reference and response.')))
        super().write({'accepted_fingerprint':self._fingerprint(), 'accepted_test_id':test.id,
                       'accepted_by_id':self.env.uid, 'accepted_at':fields.Datetime.now()})
        self.env['jakh.audit.event']._append(self.company_id, 'wps.provider_test_accepted', self,
                                           {'test_export_id':test.id, 'sha256':test.sha256})
        return True


class WPSExport(models.Model):
    _name = 'jakh.wps.export'
    _description = 'Immutable WPS export'
    _rec_name = 'filename'
    _order = 'id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, ondelete='restrict')
    payroll_id = fields.Many2one('jakh.payroll', required=True, check_company=True, ondelete='restrict')
    purpose = fields.Selection([('test','Provider test only'), ('production','Production file')], required=True)
    provider = fields.Char(required=True)
    profile = fields.Char(required=True)
    configuration_fingerprint = fields.Char(required=True)
    accepted_test_id = fields.Many2one('jakh.wps.export', ondelete='restrict')
    acceptance_reference = fields.Char()
    acceptance_evidence = fields.Text()
    accepted_by_id = fields.Many2one('res.users')
    accepted_at = fields.Datetime()
    filename = fields.Char(required=True)
    data = fields.Binary(string='Download salary file', attachment=False, required=True)
    sha256 = fields.Char(required=True)
    employee_count = fields.Integer(required=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    total = fields.Monetary(required=True)
    production_key = fields.Many2one('jakh.payroll', ondelete='restrict', copy=False)
    _production_unique = models.Constraint('UNIQUE(production_key)', 'A production WPS file already exists for this payroll.')

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._(_lt('Generate WPS files from posted payroll.')))

    def write(self, values):
        raise AccessError(self.env._(_lt('Generated WPS files are immutable.')))

    def unlink(self):
        raise AccessError(self.env._(_lt('WPS settings and exports are retained for audit.')))


class WPSBinary(models.AbstractModel):
    _inherit = 'ir.binary'

    def _get_stream_from(self, record, field_name='raw', *args, **kwargs):
        stream = super()._get_stream_from(record, field_name, *args, **kwargs)
        if record._name == 'jakh.wps.export' and field_name == 'data':
            record.check_access('read')
            # Native extension normalization turns uppercase .SIF into
            # .SIF.sif. Preserve our immutable, internally generated bank
            # filename without changing native handling of other downloads.
            stream.download_name = record.filename
            stream.mimetype = 'text/plain'
        return stream


class PayrollWPS(models.Model):
    _inherit = 'jakh.payroll'

    def _wps_settings(self):
        self.ensure_one()
        self.check_access('read')
        require_payroll(self)
        settings = self.env['jakh.wps.company'].search([('company_id','=',self.company_id.id)])
        if not settings:
            settings = self.env['jakh.wps.company'].create({'company_id':self.company_id.id})
        return settings

    def action_wps_settings(self):
        settings = self._wps_settings()
        return {'type':'ir.actions.act_window', 'res_model':settings._name, 'res_id':settings.id,
                'view_mode':'form', 'views':[(False,'form')], 'target':'current'}

    def action_wps_test(self):
        return self._wps_generate('test')

    def action_wps_production(self):
        return self._wps_generate('production')

    def action_wps_exports(self):
        self.ensure_one()
        self.check_access('read')
        require_payroll(self)
        return {'type':'ir.actions.act_window', 'res_model':'jakh.wps.export', 'view_mode':'list,form', 'views':[(False,'list'),(False,'form')],
                'domain':[('payroll_id','=',self.id)]}

    def _wps_generate(self, purpose):
        require_payroll(self, finance=purpose == 'production')
        self._lock()
        # HR may export a test file without gaining accounting record access.
        # Read only the linked move's state/company after the original payroll
        # role, record-rule and write checks; never return the elevated record.
        move = self.move_id.sudo()
        if (self.state != 'posted' or move.state != 'posted'
                or move.company_id != self.company_id or not self.line_ids):
            raise UserError(self.env._(_lt('WPS exports require posted, unreversed payroll and accounting.')))
        settings = self._wps_settings()
        settings._lock()
        settings._validate_profile()
        fingerprint = settings._fingerprint()
        if purpose == 'production' and settings.status != 'accepted':
            raise UserError(self.env._(_lt('Production WPS is pending until this company’s provider accepts its test file.')))
        exports = self.env['jakh.wps.export']
        if purpose == 'production':
            existing = exports.search([('production_key','=',self.id)])
            if existing:
                if existing.configuration_fingerprint != fingerprint:
                    raise UserError(self.env._(_lt('A production file already exists with different settings. Review it with the provider before any replacement.')))
                return self._wps_export_action(existing)
        try:
            employees = []
            # HR-02: workers left out of WPS at approval (unpaid leave with documents at MOHRE, a wage complaint
            # referred to the courts, a work abandonment report) are left out of the salary file.
            for slip in self.line_ids.filtered(lambda slip: not slip.wps_exclusion).sorted('id'):
                snapshot = json.loads(slip.wps_snapshot or '{}')
                if snapshot.get('schema') != 1:
                    raise ValueError('Missing immutable WPS inputs')
                employees.append(dict(snapshot, start=fields.Date.to_date(snapshot['start']),
                    end=fields.Date.to_date(snapshot['end']), basic=slip.basic, allowances=slip.allowances,
                    gross=slip.gross, deductions=slip.deductions, net=slip.net, variable=slip.overtime))
            created = datetime.now(ZoneInfo('Asia/Dubai')).replace(tzinfo=None)
            data, filename, total = wps_export.render(settings.employer_id, settings.employer_routing,
                self.month, created, 'JAKH'+str(self.id)+uuid.uuid4().hex[:12], employees, settings.profile)
        except (ValueError, KeyError, TypeError):
            raise UserError(self.env._(_lt('Review the frozen WPS identifiers, account, dates and net-pay mapping. Missing legacy inputs and half-pay mappings require review before export.'))) from None
        record = super(WPSExport, exports).create({'company_id':self.company_id.id, 'payroll_id':self.id,
            'purpose':purpose, 'provider':settings.provider, 'profile':settings.profile,
            'configuration_fingerprint':fingerprint, 'accepted_test_id':settings.accepted_test_id.id if purpose == 'production' else False,
            'acceptance_reference':settings.acceptance_reference if purpose == 'production' else False,
            'acceptance_evidence':settings.acceptance_evidence if purpose == 'production' else False,
            'accepted_by_id':settings.accepted_by_id.id if purpose == 'production' else False,
            'accepted_at':settings.accepted_at if purpose == 'production' else False,
            'filename':('TEST_NOT_FOR_PAYMENT_' if purpose == 'test' else '')+filename,
            'data':base64.b64encode(data).decode('ascii'), 'sha256':hashlib.sha256(data).hexdigest(),
            'employee_count':len(employees), 'total':float(total),
            'production_key':self.id if purpose == 'production' else False})
        self.env['jakh.audit.event']._append(self.company_id, 'wps.export_created', self,
            {'export_id':record.id, 'purpose':purpose, 'sha256':record.sha256,
             'left_out':len(self.line_ids)-len(employees)})
        return self._wps_export_action(record)

    def _wps_export_action(self, record):
        return {'type':'ir.actions.act_window', 'res_model':record._name, 'res_id':record.id,
                'view_mode':'form', 'views':[(False,'form')], 'target':'current'}
