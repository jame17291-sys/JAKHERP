"""Demo accounts for leads on the demonstration database (JAKH CRM gives them out).

After the qualification meeting JAKH CRM calls /jakh/demo-access (controllers/demo_access.py)
to grant, extend, revoke or list a lead's time-limited account. The rules:

* Only on a database with both "Demonstration database" and "Demo accounts for leads" on.
* The lead signs in with their email address, but the ERP keeps only its SHA-256 (readable
  by administrators only); the login itself is a random "demo.xxxxxxxxxx" name, the
  account's name is the lead's first name and its contact has no email. Other visitors
  never see another visitor's address.
* Every grant sets a new random password, returned once to the CRM and never stored.
* Access ends at its expiry: sign-in is refused, every request of an open session (also
  while using View as) ends it, and the job archives the account and changes its
  password. 30 days later the name and the address hash are removed.
* The role is the Construction Director designation: every business app, no Settings,
  users, apps or database tools. Outgoing email is off on such a database.
"""
from datetime import timedelta
import hashlib
import logging
import re
import secrets

from odoo import api, fields, models
from odoo.exceptions import AccessDenied
from odoo.fields import Command, Domain
from odoo.http import request
from odoo.http.session import SessionExpiredException, logout
from odoo.tools.sql import escape_like_value

from .view_as import DEMONSTRATION_PARAMETER

_logger = logging.getLogger(__name__)

DEMO_ACCOUNTS_PARAMETER = 'jakh_branding.demo_accounts'
KEY_PARAMETER = 'jakh.demo_access_key_sha256'
LOGIN_PREFIX = 'demo.'
ROLE_PRESET = 'jakh_core.access_preset_director'
FORBIDDEN_GROUPS = ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner',
                    'base.group_portal', 'base.group_public')
MAX_DAYS = 14
REMOVE_AFTER = timedelta(days=30)
FORMER_NAME = 'Former demo visitor'
EMAIL = re.compile(r'[^@\s]{1,64}@[a-z0-9.-]{1,190}\.[a-z]{2,63}')
PASSWORD_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
LANGUAGES = {'en': 'en_US', 'ar': 'ar_001'}


class DemoAccessError(Exception):
    """A request the endpoint answers with a status and an error code (never a traceback)."""

    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def email_digest(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def demo_accounts_on(env):
    parameters = env['ir.config_parameter'].sudo()
    return parameters.get_bool(DEMONSTRATION_PARAMETER) and parameters.get_bool(DEMO_ACCOUNTS_PARAMETER)


def new_password():
    return '-'.join(''.join(secrets.choice(PASSWORD_ALPHABET) for _ in range(4)) for _ in range(4))


class Users(models.Model):
    _inherit = 'res.users'

    jakh_demo_lead = fields.Boolean(string='Demo account for a lead', readonly=True, copy=False, index=True)
    jakh_demo_email_sha256 = fields.Char(string='Demo sign-in email (SHA-256)', readonly=True, copy=False, index=True,
                                         groups='base.group_system')
    jakh_demo_expires_at = fields.Datetime(string='Demo access until', readonly=True, copy=False)

    @api.model
    def _get_login_domain(self, login):
        domain = super()._get_login_domain(login)
        if login and '@' in login and len(login) <= 320:
            # A lead types their email; only its hash is stored. Every caller of this domain
            # (_login, auth_signup) searches as superuser, as that field is for administrators.
            domain |= Domain('jakh_demo_email_sha256', '=', email_digest(login)) & Domain('jakh_demo_lead', '=', True)
        return domain

    def _check_credentials(self, credential, env):
        if self.jakh_demo_lead and not self._jakh_demo_valid():
            raise AccessDenied()
        return super()._check_credentials(credential, env)

    def _jakh_demo_valid(self):
        """An active demo account inside its access period, on a database that still gives them."""
        self.ensure_one()
        return bool(self.active and self.jakh_demo_expires_at and self.jakh_demo_expires_at > fields.Datetime.now()
                    and demo_accounts_on(self.env))

    def _jakh_demo_end(self):
        """Archive and change the password: every session of the account ends at once."""
        for user in self.sudo():
            user.with_context(active_test=False).write({
                'active': False, 'password': secrets.token_urlsafe(32),
                'jakh_demo_expires_at': min(user.jakh_demo_expires_at or fields.Datetime.now(), fields.Datetime.now())})

    @api.model
    def _cron_jakh_demo_expire(self):
        now = fields.Datetime.now()
        Users = self.sudo().with_context(active_test=False)
        ended = Users.search([('jakh_demo_lead', '=', True), ('active', '=', True), ('jakh_demo_expires_at', '<=', now)])
        ended._jakh_demo_end()
        removed = Users.search([('jakh_demo_lead', '=', True), ('active', '=', False),
                                ('jakh_demo_expires_at', '<=', now - REMOVE_AFTER), ('jakh_demo_email_sha256', '!=', False)])
        for user in removed:
            user.write({'name': FORMER_NAME, 'jakh_demo_email_sha256': False})
            user.partner_id.write({'name': FORMER_NAME, 'email': False, 'phone': False})
        if ended or removed:
            _logger.info('Demo accounts: %s ended, %s former visitors removed', len(ended), len(removed))



class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_demo_accounts = fields.Boolean(
        string='Demo accounts for leads', config_parameter=DEMO_ACCOUNTS_PARAMETER,
        help='JAKH CRM gives a lead a demo account for a few days after the qualification meeting. '
             'Every page then says the data is a sample, erased every night, and outgoing email is off.')


class Http(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _authenticate(cls, endpoint):
        super()._authenticate(endpoint)
        # A lead's access ends at once, also while they view the ERP as a designation
        # (the session then belongs to the shared demonstration user, not to the lead).
        if request.session.uid and demo_accounts_on(request.env):
            viewing = request.session.get('jakh_view_as') or {}
            origin = request.env['res.users'].sudo().with_context(active_test=False).browse(
                viewing.get('origin_uid') or request.session.uid)
            if origin.exists() and origin.jakh_demo_lead and not origin._jakh_demo_valid():
                logout(request.session, keep_db=True)
                raise SessionExpiredException('Demo access ended')


class DemoMailSession:
    """Stands in for the mail connection while outgoing email is off."""

    def quit(self):
        pass

    close = quit


class IrMailServer(models.Model):
    _inherit = 'ir.mail_server'

    def _connect__(self, host=None, port=None, user=None, password=None, encryption=None,  # noqa: PLW3201
                   smtp_from=None, ssl_certificate=None, ssl_private_key=None, smtp_debug=False,
                   mail_server_id=None, allow_archived=False):
        if demo_accounts_on(self.env):
            return DemoMailSession()
        return super()._connect__(host, port, user, password, encryption, smtp_from=smtp_from,
                                  ssl_certificate=ssl_certificate, ssl_private_key=ssl_private_key,
                                  smtp_debug=smtp_debug, mail_server_id=mail_server_id,
                                  allow_archived=allow_archived)

    def send_email(self, message, *args, **kwargs):
        if demo_accounts_on(self.env):
            # Leads try the ERP with sample data: nothing leaves the demonstration database.
            _logger.info('Demonstration database: email not sent (outgoing email is off)')
            return message['Message-Id']
        return super().send_email(message, *args, **kwargs)


class DemoAccess(models.AbstractModel):
    """Every action is private (never callable over RPC, not even by a lead): only the
    key-protected endpoint in controllers/demo_access.py calls them."""
    _name = 'jakh.demo.access'
    _description = "Leads' demo accounts on the demonstration database"

    @api.model
    def _notice(self):
        """Every page says the data is a sample, erased every night (static/src/demo_banner.js)."""
        return demo_accounts_on(self.env)

    # ---- validation (the endpoint answers 400 with the code)

    @api.model
    def _email(self, value):
        email = value.strip().lower() if isinstance(value, str) else ''
        if len(email) > 254 or not EMAIL.fullmatch(email):
            raise DemoAccessError(400, 'invalid_email')
        return email

    @api.model
    def _days(self, value):
        if type(value) is not int or not 1 <= value <= MAX_DAYS:
            raise DemoAccessError(400, 'invalid_days')
        return value

    @api.model
    def _first_name(self, value):
        words = ''.join(char for char in value if char.isprintable()).split() if isinstance(value, str) else []
        if not words or len(value) > 120:
            raise DemoAccessError(400, 'invalid_name')
        return words[0][:40]

    # ---- accounts

    @api.model
    def _users(self):
        return self.env['res.users'].sudo().with_context(active_test=False)

    @api.model
    def _lead(self, email):
        return self._users().search([('jakh_demo_lead', '=', True), ('jakh_demo_email_sha256', '=', email_digest(email))], limit=1)

    @api.model
    def _role_groups(self):
        preset = self.env.ref(ROLE_PRESET)
        groups = self.env.ref('base.group_user') | preset.sudo().group_ids
        forbidden = self.env['res.groups'].union(*(self.env.ref(xmlid) for xmlid in FORBIDDEN_GROUPS))
        if groups.all_implied_ids & forbidden:
            raise DemoAccessError(409, 'role_not_limited')
        return groups

    @api.model
    def _companies(self):
        companies = self.env['res.company'].sudo().search([])
        main = self.env.ref('base.main_company', raise_if_not_found=False)
        return companies, main if main and main in companies else companies[:1]

    @api.model
    def _expiry(self, days, start=None):
        now = fields.Datetime.now()
        return min(max(start or now, now) + timedelta(days=days), now + timedelta(days=MAX_DAYS))

    @api.model
    def _answer(self, user, **values):
        return {'ok': True, 'expires_at': user.jakh_demo_expires_at.strftime('%Y-%m-%dT%H:%M:%SZ'), **values}

    @api.model
    def _grant(self, email, name, days, lang=None):
        """Create or reactivate the lead's account with a new password (returned once)."""
        email, first, days = self._email(email), self._first_name(name), self._days(days)
        language = LANGUAGES.get(lang, 'en_US') if lang is not None else 'en_US'
        if language not in dict(self.env['res.lang'].get_installed()):
            language = 'en_US'
        user = self._lead(email)
        other = self._users().search([('login', '=ilike', escape_like_value(email)), ('id', '!=', user.id)], limit=1)
        if other:
            raise DemoAccessError(409, 'other_account')
        password, groups = new_password(), self._role_groups()
        companies, main = self._companies()
        values = {'name': first, 'password': password, 'active': True, 'lang': language,
                  'group_ids': [Command.set(groups.ids)], 'company_ids': [Command.set(companies.ids)],
                  'company_id': main.id, 'jakh_demo_expires_at': self._expiry(days)}
        if user:
            user.write(values)
            user.partner_id.write({'name': first, 'email': False})
            operation = 'demo_access.regrant'
        else:
            for _attempt in range(5):
                login = LOGIN_PREFIX + secrets.token_hex(5)
                if not self._users().search_count([('login', '=', login)]):
                    break
            user = self._users().with_context(no_reset_password=True, mail_create_nolog=True, mail_notrack=True).create(
                {**values, 'login': login, 'email': False, 'jakh_demo_lead': True, 'jakh_demo_email_sha256': email_digest(email)})
            operation = 'demo_access.grant'
        self.env['jakh.audit.event']._append(main, operation, user, {'days': days})
        return self._answer(user, login=email, password=password)

    @api.model
    def _extend(self, email, days):
        email, days = self._email(email), self._days(days)
        user = self._lead(email)
        if not user:
            raise DemoAccessError(409, 'not_found')
        if not user._jakh_demo_valid():
            raise DemoAccessError(409, 'not_active')
        user.write({'jakh_demo_expires_at': self._expiry(days, user.jakh_demo_expires_at)})
        self.env['jakh.audit.event']._append(self._companies()[1], 'demo_access.extend', user, {'days': days})
        return self._answer(user)

    @api.model
    def _revoke(self, email):
        user = self._lead(self._email(email))
        if user and user.active:
            user._jakh_demo_end()
            self.env['jakh.audit.event']._append(self._companies()[1], 'demo_access.revoke', user, {})
        return {'ok': True}

    @api.model
    def _status(self, emails):
        if not isinstance(emails, list) or len(emails) > 200:
            raise DemoAccessError(400, 'invalid_emails')
        users = []
        for email in dict.fromkeys(self._email(value) for value in emails):
            user = self._lead(email)
            if user:
                users.append({'email': email, 'active': user._jakh_demo_valid(),
                              'expires_at': user.jakh_demo_expires_at and user.jakh_demo_expires_at.strftime('%Y-%m-%dT%H:%M:%SZ'),
                              'last_login_at': user.login_date and user.login_date.strftime('%Y-%m-%dT%H:%M:%SZ')})
        return {'ok': True, 'users': users}
