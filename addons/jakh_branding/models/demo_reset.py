"""The demo database's nightly reset keeps every account (deploy/release/demo_reset.py).

Every night the demonstration database goes back to its golden copy, but no account may change
because of it: the owner's and support's password changes stick and a lead's password still
works the next day. Before the restore the reset tool calls _export_state() in the running ERP;
after it, _apply_state() with that export. Both run in the ERP shell as superuser and are never
callable over RPC.

Kept for every account (except the hidden system and public users), matched by login: name,
password hash and authenticator secret, active, language, time zone, companies, groups (by XML
ID, or by name when a group has none), the contact's name and email, the demo-account fields,
the last sign-in, API keys, passkeys and AI connections (jakh_mcp). Also kept: the integration
keys and switches below, so a key set after the golden copy survives, and the AI review settings
(jakh_ai); the AI review key comes from the platform key file, and consent and review rows
start again each night. An account the golden copy does not have (a lead,
a new staff member) is created again; its user ID, and so any open session, changes.

After the accounts, the golden copy's open dates are brought up to the day of the reset
(jakh.demo.calendar, 17 November 2026): the result's 'calendar' says what moved.

Access policies set through Users & Access (designation, project and finance scope) are not
written here: jakh_core allows that only through its reviewed setup. They come from the golden
copy, which is therefore taken after every designation's View as user is prepared. Each account
is applied on its own; one that the golden copy's rules refuse is reported, not half-applied.
"""
import json

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL

SCHEMA = 1
SKIPPED = ('base.user_root', 'base.public_user')
SECRET_COLUMNS = ('password', 'totp_secret')
# Per-account rows: table -> the column naming the account.
ACCOUNT_ROWS = {'res_users_apikeys': 'user_id', 'auth_passkey_key': 'create_uid', 'jakh_mcp_grant': 'user_id'}
PARAMETERS = ('jakh.demo_access_key_sha256', 'jakh.usage_key_sha256', 'jakh_branding.demo_accounts',
              'jakh_branding.demonstration_database', 'jakh_mcp.registration_secret', 'jakh_mcp.disabled',
              # AI review settings (jakh_ai.access.PARAMETERS). The key itself is not a parameter: on the
              # demo it comes from the platform key file (JAKH_AI_API_KEY_FILE), which no reset touches.
              'jakh_ai.enabled', 'jakh_ai.provider', 'jakh_ai.model', 'jakh_ai.inference_geo', 'jakh_ai.daily_limit',
              'jakh_ai.monthly_tokens', 'jakh_ai.keep_days', 'jakh_ai.designations')


class DemoReset(models.AbstractModel):
    _name = 'jakh.demo.reset'
    _description = 'Accounts kept across the demonstration database reset'

    @api.model
    def _columns(self, table, wanted):
        self.env.cr.execute(SQL("SELECT column_name FROM information_schema.columns WHERE table_name = %s", table))
        present = {row[0] for row in self.env.cr.fetchall()}
        return [column for column in wanted if column in present]

    @api.model
    def _tables(self):
        return {table: column for table, column in ACCOUNT_ROWS.items() if self._columns(table, [column])}

    @api.model
    def _group_names(self):
        """XML ID of every group that has one."""
        data = self.env['ir.model.data'].sudo().search([('model', '=', 'res.groups')])
        return {item.res_id: '%s.%s' % (item.module, item.name) for item in data}

    @api.model
    def _users(self):
        skipped = [self.env.ref(xmlid, raise_if_not_found=False) for xmlid in SKIPPED]
        return self.env['res.users'].sudo().with_context(active_test=False).search(
            [('id', 'not in', [user.id for user in skipped if user])], order='id')

    @api.model
    def _export_state(self):
        cr = self.env.cr
        users = self._users()
        secret_columns = self._columns('res_users', SECRET_COLUMNS)
        cr.execute(SQL('SELECT id, %s FROM res_users WHERE id = ANY(%s)',
                       SQL(', ').join(SQL.identifier(column) for column in secret_columns), users.ids))
        secrets = {row[0]: dict(zip(secret_columns, row[1:])) for row in cr.fetchall()}
        cr.execute(SQL('SELECT create_uid, max(create_date) FROM res_users_log WHERE create_uid = ANY(%s) GROUP BY create_uid',
                       users.ids))
        last = {uid: date for uid, date in cr.fetchall()}
        rows = {}
        for table, column in self._tables().items():
            cr.execute(SQL('SELECT %s, row_to_json(t) FROM %s t WHERE %s = ANY(%s)', SQL.identifier(column),
                           SQL.identifier(table), SQL.identifier(column), users.ids))
            for uid, row in cr.fetchall():
                rows.setdefault(uid, {}).setdefault(table, []).append(row)
        named = self._group_names()
        accounts = []
        for user in users:
            groups = user.group_ids
            accounts.append({
                'id': user.id, 'login': user.login, 'name': user.name, 'active': user.active,
                'lang': user.lang or False, 'tz': user.tz or False,
                'company_id': user.company_id.id, 'company_ids': user.company_ids.ids,
                'groups': sorted(named[group.id] for group in groups if group.id in named),
                'unnamed_groups': sorted(group.name for group in groups if group.id not in named),
                'partner': {'name': user.partner_id.name, 'email': user.partner_id.email or False},
                'demo': {'lead': user.jakh_demo_lead, 'email_sha256': user.jakh_demo_email_sha256 or False,
                         'expires_at': fields.Datetime.to_string(user.jakh_demo_expires_at) if user.jakh_demo_expires_at else False},
                'view_as': {'demo': user.jakh_view_as_demo, 'preset': user.jakh_access_preset_id.code or False,
                            'version': user.jakh_access_preset_version or 0},
                'secrets': secrets.get(user.id, {}),
                'last_login': fields.Datetime.to_string(last[user.id]) if last.get(user.id) else False,
                'rows': rows.get(user.id, {}),
            })
        parameters = self.env['ir.config_parameter'].sudo()
        return {'schema': SCHEMA, 'database': cr.dbname, 'users': accounts,
                'parameters': {key: parameters.get_str(key) for key in PARAMETERS}}

    @api.model
    def _apply_state(self, state):
        """Put every exported account back after the golden copy was restored. Returns counts and
        what could not be matched (never raises for one account: the tool checks the result)."""
        if not isinstance(state, dict) or state.get('schema') != SCHEMA or state.get('database') != self.env.cr.dbname:
            raise UserError(self.env._('This account export is not for this database.'))
        cr = self.env.cr
        Users = self.env['res.users'].sudo().with_context(active_test=False, no_reset_password=True, mail_create_nolog=True,
                                                          mail_notrack=True, tracking_disable=True)
        by_xmlid = {name: res_id for res_id, name in self._group_names().items()}
        Groups = self.env['res.groups'].sudo()
        companies = set(self.env['res.company'].sudo().search([]).ids)
        installed = dict(self.env['res.lang'].get_installed())
        secret_columns = self._columns('res_users', SECRET_COLUMNS)
        tables = self._tables()
        created, updated, unmatched = [], [], []
        for entry in sorted(state['users'], key=lambda item: item['id']):
            user = Users.browse(entry['id']).exists()
            if not user or user.login != entry['login']:
                user = Users.search([('login', '=', entry['login'])], limit=1)
            groups = [by_xmlid[name] for name in entry['groups'] if name in by_xmlid]
            for name in entry['unnamed_groups']:
                match = Groups.search([('name', '=', name)])
                groups += match.ids if len(match) == 1 else []
            missing = [name for name in entry['groups'] if name not in by_xmlid] + [
                name for name in entry['unnamed_groups'] if Groups.search_count([('name', '=', name)]) != 1]
            company_ids = [company for company in entry['company_ids'] if company in companies]
            values = {
                'name': entry['name'], 'active': entry['active'],
                'company_ids': [Command.set(company_ids)],
                'company_id': entry['company_id'] if entry['company_id'] in company_ids else (company_ids or [False])[0],
                'jakh_demo_lead': entry['demo']['lead'], 'jakh_demo_email_sha256': entry['demo']['email_sha256'],
                'jakh_demo_expires_at': entry['demo']['expires_at'],
                'jakh_view_as_demo': entry['view_as']['demo'],
            }
            # HR mirrors user writes to employees, whose resource must have a time zone.
            # An unset account preference belongs only on the partner.
            if entry['tz']:
                values['tz'] = entry['tz']
            if entry['lang'] in installed:
                values['lang'] = entry['lang']
            if not missing:
                values['group_ids'] = [Command.set(groups)]
            existed = bool(user)
            try:
                with cr.savepoint():
                    if user:
                        user.write(values)
                    else:
                        user = Users.create({**values, 'login': entry['login'], 'group_ids': [Command.set(groups)]})
                    partner_values = {'name': entry['partner']['name'], 'email': entry['partner']['email']}
                    if not entry['tz'] and user.partner_id.tz:
                        partner_values['tz'] = False
                    user.partner_id.write(partner_values)
                    self._apply_secrets(user, entry, secret_columns, tables)
            except Exception as error:  # noqa: BLE001 - reported per account; the tool fails the reset on any
                unmatched.append({'login': entry['login'], 'error': type(error).__name__})
                continue
            (updated if existed else created).append(user.id)
            if missing:
                unmatched.append({'login': entry['login'], 'groups': missing})
        parameters = self.env['ir.config_parameter'].sudo()
        for key, value in state['parameters'].items():
            if key in PARAMETERS and value is not None:
                parameters.set_str(key, value)
        self.env.invalidate_all()
        self.env.transaction.invalidate_ormcache()   # session tokens and access caches see the new values
        # The golden copy's open dates are brought up to today (jakh.demo.calendar); never stops the reset.
        calendar = self.env['jakh.demo.calendar']._after_restore()
        return {'users': len(state['users']), 'created': len(created), 'updated': len(updated), 'unmatched': unmatched,
                'calendar': calendar}

    @api.model
    def _apply_secrets(self, user, entry, secret_columns, tables):
        """Password hash, authenticator secret, last sign-in and the account's own rows, as exported."""
        cr = self.env.cr
        secrets = {column: entry['secrets'][column] for column in secret_columns if column in entry['secrets']}
        if secrets:
            self.env.flush_all()
            cr.execute(SQL('UPDATE res_users SET %s WHERE id = %s', SQL(', ').join(
                SQL('%s = %s', SQL.identifier(column), value) for column, value in secrets.items()), user.id))
        if entry['last_login']:
            cr.execute(SQL('INSERT INTO res_users_log (create_uid, create_date, write_uid, write_date) '
                           'SELECT %(uid)s, %(at)s, %(uid)s, %(at)s WHERE NOT EXISTS (SELECT 1 FROM res_users_log '
                           'WHERE create_uid = %(uid)s AND create_date >= %(at)s)', uid=user.id, at=entry['last_login']))
        for table, column in tables.items():
            cr.execute(SQL('DELETE FROM %s WHERE %s = %s', SQL.identifier(table), SQL.identifier(column), user.id))
            for row in entry['rows'].get(table, []):
                # The account's own rows; whoever created or changed them is this account now.
                row = {**{key: value for key, value in row.items() if key != 'id'},
                       **{key: user.id for key in (column, 'create_uid', 'write_uid') if key in row or key == column}}
                names = SQL(', ').join(SQL.identifier(key) for key in row)
                cr.execute(SQL('INSERT INTO %s (%s) SELECT %s FROM json_populate_record(NULL::%s, %s::json)',
                               SQL.identifier(table), names, names, SQL.identifier(table), json.dumps(row)))
