"""HR-14 (HR Phase 2, December 2026): worker self-service on the phone, through the portal.

A site worker gets a portal sign-in (the portal group only: no internal user) linked to their employee record, given
by HR on the employee form. On the phone, /my/hr shows the worker's own posted payslips, document expiry dates and
time off, and takes a time off request, which waits for approval as any other. The pages read only the signed-in
worker's own records, as superuser, and pass plain values to the templates. Giving and ending phone access are audit
events. Staff with an internal account keep using the ERP itself.
"""
import io
import secrets
from datetime import date, timedelta

import qrcode
from werkzeug.urls import url_encode

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools import BinaryBytes
from odoo.tools.float_utils import float_repr
from odoo.tools.misc import format_amount, format_date
from odoo.tools.translate import LazyTranslate

from .mobile_sign_in import candidates, is_mobile_login, mask, normalise


_lt = LazyTranslate('jakh_resources')


def require_hr(env):
    if not env.user.has_group('hr.group_hr_user'):
        raise AccessError(env._(_lt('HR officer access is required.')))


class EmployeeSelfService(models.Model):
    _inherit = 'hr.employee'

    jakh_portal_user_id = fields.Many2one('res.users', string='Phone sign-in', readonly=True, copy=False,
                                          index='btree_not_null', groups='hr.group_hr_user',
                                          help='The portal sign-in this worker uses on the phone for payslips, '
                                               'documents and time off.')

    jakh_portal_user_active = fields.Boolean(related='jakh_portal_user_id.active', string='Phone access on',
                                             groups='hr.group_hr_user')

    _portal_user_once = models.UniqueIndex('(jakh_portal_user_id) WHERE jakh_portal_user_id IS NOT NULL',
                                           'A phone sign-in belongs to one employee.')

    def action_jakh_phone_access(self):
        self.ensure_one()
        require_hr(self.env)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.worker.access', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._(_lt('Phone access')),
                'context': {'default_employee_id': self.id}}

    def action_jakh_end_phone_access(self):
        require_hr(self.env)
        for employee in self.sudo():
            user = employee.jakh_portal_user_id
            if not user.active:
                continue
            user.active = False
            user.partner_id.signup_cancel()
            self.env['jakh.audit.event']._append(employee.company_id, 'worker_access.ended', employee,
                                                 {'user_id': user.id})
        return True

    # ------------------------------------------------------------------ the signed-in worker's own records

    @api.model
    def _jakh_self(self):
        """The active employee whose phone sign-in is the current user, as superuser, or an empty recordset."""
        if not self.env.user.share:
            return self.browse()
        return self.sudo().search([('jakh_portal_user_id', '=', self.env.uid)], limit=1)

    @api.model
    def _jakh_has_self(self):
        """Whether the current user is a worker with phone access, for the portal home page."""
        return bool(self._jakh_self())

    def _jakh_money(self, amount, currency):
        return format_amount(self.env, amount, currency)

    def _jakh_self_payslips(self, limit=None):
        """The worker's payslips of posted payrolls, newest first, as plain values."""
        self.ensure_one()
        slips = self.env['jakh.payroll.slip'].sudo().search(
            [('employee_id', '=', self.id), ('state', '=', 'posted')], order='month desc, id desc', limit=limit)
        return [self._jakh_slip_values(slip) for slip in slips]

    def _jakh_self_payslip(self, slip_id):
        """One posted payslip of the worker, as plain values, or None."""
        self.ensure_one()
        slip = self.env['jakh.payroll.slip'].sudo().search(
            [('id', '=', slip_id), ('employee_id', '=', self.id), ('state', '=', 'posted')], limit=1)
        return self._jakh_slip_values(slip) if slip else None

    def _jakh_slip_values(self, slip):
        money = lambda amount: self._jakh_money(amount, slip.currency_id)
        return {'id': slip.id, 'month': format_date(self.env, slip.month, date_format='MMMM y'),
                'company': slip.company_id.name, 'basic': money(slip.basic), 'allowances': money(slip.allowances),
                'gross': money(slip.gross),
                'deductions': money(slip.deductions), 'has_deductions': bool(slip.deductions), 'net': money(slip.net)}

    def _jakh_self_documents(self):
        """The worker's document expiry dates, soonest first, with the days left and any renewal under way."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        labels = dict(self.env['jakh.document.renewal']._fields['document']._description_selection(self.env))
        renewing = set(self.env['jakh.document.renewal'].sudo().search(
            [('employee_id', '=', self.id), ('state', '=', 'open')]).mapped('document'))
        documents = self.env['jakh.document.renewal']._jakh_documents(self.sudo())
        rows = []
        for document, expiry in sorted(documents.items(), key=lambda item: item[1]):
            left = (expiry - today).days
            rows.append({'name': labels.get(document, document), 'expiry': format_date(self.env, expiry),
                         'left': self.env._(_lt('%s days left', left)), 'expired': left < 0, 'soon': 0 <= left <= 60,
                         'renewing': document in renewing})
        return rows

    def _jakh_self_leave_types(self):
        """The time off types a worker may ask for, as Odoo offers them to an employee: those selectable for time
        off, of the company's country when it has any, else those without a country."""
        self.ensure_one()
        Types = self.env['hr.work.entry.type'].sudo()
        country = self.company_id.country_id
        if country and Types.search_count([('country_id', '=', country.id)], limit=1):
            domain = [('country_id', '=', country.id)]
        else:
            domain = [('country_id', '=', False)]
        return Types.search([('time_off_selectable', '=', True)] + domain, order='name, id')

    def _jakh_self_leaves(self, limit=20):
        self.ensure_one()
        leaves = self.env['hr.leave'].sudo().search([('employee_id', '=', self.id)],
                                                    order='request_date_from desc, id desc', limit=limit)
        states = dict(self.env['hr.leave']._fields['state']._description_selection(self.env))
        return [{'type': leave.work_entry_type_id.with_context(lang=self.env.lang).name,
                 'period': self.env._(_lt('%(first)s to %(last)s, %(days)s days',
                                          first=format_date(self.env, leave.request_date_from),
                                          last=format_date(self.env, leave.request_date_to),
                                          days=float_repr(leave.number_of_days, 1).removesuffix('.0'))),
                 'state': states.get(leave.state, leave.state), 'approved': leave.state == 'validate',
                 'refused': leave.state in ('refuse', 'cancel')} for leave in leaves]

    def _jakh_self_request_leave(self, type_id, date_from, date_to, reason):
        """Ask for time off for the worker, from the phone: it waits for approval like any other request."""
        self.ensure_one()
        kind = self._jakh_self_leave_types().filtered(lambda row: row.id == type_id)
        if not kind:
            raise UserError(self.env._(_lt('Choose a type of time off.')))
        try:
            first, last = date.fromisoformat(date_from), date.fromisoformat(date_to)
        except (TypeError, ValueError):
            raise UserError(self.env._(_lt('Choose the first and last day.')))
        if last < first:
            raise UserError(self.env._(_lt('The last day cannot be before the first.')))
        leave = self.env['hr.leave'].sudo().with_context(tz=self.tz or 'Asia/Dubai').create({
            'employee_id': self.id, 'work_entry_type_id': kind.id, 'request_date_from': first,
            'request_date_to': last, 'name': (reason or '').strip()[:200] or False})
        leave.message_post(body=self.env._(_lt('Requested from the phone by %s.', self.name)),
                           subtype_xmlid='mail.mt_note')
        return leave


class WorkerAccess(models.TransientModel):
    _name = 'jakh.worker.access'
    _description = 'Give a worker phone access'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True)
    sign_in = fields.Selection([('mobile', 'Mobile number'), ('email', 'Email')], string='Signs in with',
                               required=True, default='mobile')
    mobile = fields.Char(string='Mobile number',
                         help='The worker signs in with this number. HR shows them a setup code to scan at the site '
                              'office; no text message is sent.')
    login = fields.Char(string='Sign-in email',
                        help='The worker signs in with this email address; the invitation to choose a password is '
                             'sent to it.')
    lang = fields.Selection(selection='_lang_selection', string='Language', required=True,
                            default=lambda self: self.env.lang if self.env.lang in dict(self._lang_selection()) else 'en_US')
    send_invitation = fields.Boolean(string='Email the invitation', default=True)
    existing_login = fields.Char(string='Signs in as', compute='_compute_existing_login')
    state = fields.Selection([('form', 'Form'), ('code', 'Setup code')], string='Status', default='form', required=True)
    qr_code = fields.Binary(string='Setup code', readonly=True, attachment=False)
    setup_expiry = fields.Datetime(string='Works until', readonly=True)

    @api.model
    def _lang_selection(self):
        return self.env['res.lang'].get_installed()

    @api.depends('employee_id')
    def _compute_existing_login(self):
        for wizard in self:
            wizard.existing_login = wizard.employee_id.sudo().jakh_portal_user_id.login or False

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        employee = self.env['hr.employee'].browse(values.get('employee_id') or self.env.context.get('default_employee_id'))
        if not employee:
            return values
        employee = employee.sudo()
        email = employee.private_email or employee.work_email or False
        if 'login' in fields_list and not values.get('login'):
            values['login'] = email
        if 'mobile' in fields_list and not values.get('mobile'):
            values['mobile'] = employee.mobile_phone or False
        if 'sign_in' in fields_list and not self.env.context.get('default_sign_in'):
            existing = employee.jakh_portal_user_id.login
            if existing:
                values['sign_in'] = 'mobile' if is_mobile_login(existing) else 'email'
            elif email and not employee.mobile_phone:
                values['sign_in'] = 'email'
        return values

    def _jakh_new_login(self, company):
        """The new sign-in, checked: a mobile number in its international form, or an email address."""
        Users = self.env['res.users'].sudo().with_context(active_test=False)
        if self.sign_in == 'mobile':
            login = normalise(self.mobile, company.country_id.phone_code)
            if not login:
                raise UserError(self.env._(_lt("Enter the worker's mobile number, for example 050 123 4567.")))
            taken = Users.search_count([('login', '=', login)])
        else:
            login = (self.login or '').strip().lower()
            if '@' not in login:
                raise UserError(self.env._(_lt('Enter the email address the worker signs in with.')))
            taken = Users.search_count([('login', '=ilike', login)])
        if taken:
            raise UserError(self.env._(_lt('The sign-in %s already belongs to another account; it is never '
                                           'taken over.', login)))
        return login

    def action_apply(self):
        self.ensure_one()
        require_hr(self.env)
        employee = self.employee_id.sudo()
        if employee.user_id:
            raise UserError(self.env._(_lt('%s has an ERP account and uses the ERP itself.', employee.name)))
        Users = self.env['res.users'].sudo().with_context(active_test=False)
        user = employee.jakh_portal_user_id
        company = employee.company_id
        if not user:
            login = self._jakh_new_login(company)
            mobile = is_mobile_login(login)
            partner = self.env['res.partner'].sudo().create({
                'name': employee.name, 'email': False if mobile else login, 'phone': login if mobile else False,
                'lang': self.lang, 'company_id': company.id})
            user = Users.with_context(no_reset_password=True).create({
                'name': employee.name, 'login': login, 'partner_id': partner.id, 'lang': self.lang,
                'group_ids': [Command.set(self.env.ref('base.group_portal').ids)],
                'company_id': company.id, 'company_ids': [Command.set(company.ids)]})
            if not user.share or user._is_internal():
                raise UserError(self.env._(_lt('A phone sign-in must not carry internal access.')))
            employee.jakh_portal_user_id = user
        else:
            user.write({'active': True, 'lang': self.lang})
        self.env['jakh.audit.event']._append(company, 'worker_access.granted', employee, {
            'user_id': user.id, 'login': mask(user.login)})
        if is_mobile_login(user.login):
            return self._jakh_show_code(user)
        message, kind = self.env._(_lt('Phone access given to %(name)s (%(login)s).', name=employee.name,
                                       login=user.login)), 'success'
        if self.send_invitation and user.state == 'new':
            try:
                with self.env.cr.savepoint():
                    user.with_context(create_user=1).action_reset_password()
                message = self.env._(_lt('Phone access given and an invitation emailed to %s.', user.login))
            except UserError as error:
                message = self.env._(_lt('Phone access given, but the invitation email could not be sent: %s',
                                         error.args[0] if error.args else ''))
                kind = 'warning'
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': message, 'type': kind, 'sticky': kind != 'success',
                           'next': {'type': 'ir.actions.act_window_close'}}}

    @api.model
    def _jakh_setup_hours(self):
        """How long a setup code works, in hours: the jakh_resources.phone_setup_hours setting, 24 by default."""
        return self.env['ir.config_parameter'].sudo().get_int('jakh_resources.phone_setup_hours') or 24

    @api.model
    def _jakh_setup_link(self, user, hours):
        """Odoo's own set-password link for the worker. It is signed, works until it expires, and stops working once
        it is used or the worker signs in. Odoo accepts a link only while its setup type is the partner's current one,
        so each code gets a type of its own: a new code cancels the earlier ones, and ending phone access cancels all."""
        partner = user.partner_id.sudo()
        partner.signup_prepare(signup_type='jakh_phone_' + secrets.token_hex(8))
        token = partner._generate_signup_token(expiration=hours)
        return '%s/web/reset_password?%s' % (partner.get_base_url(), url_encode({'db': self.env.cr.dbname,
                                                                                 'token': token}))

    def _jakh_show_code(self, user):
        """Show the set-password link as a QR code for the worker to scan in person; no message is sent."""
        hours = self._jakh_setup_hours()
        link = self._jakh_setup_link(user, hours)
        # Drawn as Odoo's two-factor setup draws its code (jakh_core depends on it), not with the report barcode,
        # whose PNG output needs a ReportLab add-on that a runtime may lack.
        image = io.BytesIO()
        qrcode.make(link.encode(), box_size=6).save(image, optimise=True, format='PNG')
        self.write({'state': 'code', 'qr_code': BinaryBytes(image.getvalue()),
                    'setup_expiry': fields.Datetime.now() + timedelta(hours=hours)})
        employee = self.employee_id.sudo()
        self.env['jakh.audit.event']._append(employee.company_id, 'worker_access.setup_code', employee, {
            'user_id': user.id, 'login': mask(user.login), 'hours': hours})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._(_lt('Phone access'))}


class UsersMobileSignIn(models.Model):
    _inherit = 'res.users'

    def _get_login_domain(self, login):
        """A worker types their mobile number the local way (050 123 4567) or the international way; both find
        their phone sign-in. Only portal sign-ins kept as a mobile number are matched this way."""
        domain = super()._get_login_domain(login)
        codes = self.env['res.company'].sudo().search([]).country_id.mapped('phone_code')
        numbers = [number for number in candidates(login, codes) if number != login]
        if numbers:
            domain |= Domain('login', 'in', numbers) & Domain('share', '=', True)
        return domain
