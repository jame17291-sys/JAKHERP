"""Bounded, permission-aware polling rules; no user-authored executable code."""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class JakhDesignerAutomation(models.Model):
    _name = 'jakh.designer.automation'
    _description = 'JAKH Controlled Automation Rule'
    _order = 'id'

    name = fields.Char(required=True, readonly=True)
    target_model = fields.Char(required=True, readonly=True)
    spec = fields.Json(required=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='restrict')
    owner_id = fields.Many2one('res.users', required=True, readonly=True, ondelete='restrict')
    enabled = fields.Boolean(default=False, readonly=True)
    activation = fields.Integer(default=0, readonly=True)
    cron_id = fields.Many2one('ir.cron', readonly=True, ondelete='restrict')
    cursor_at = fields.Datetime(readonly=True)
    cursor_id = fields.Integer(default=0, readonly=True)
    last_error = fields.Char(readonly=True)
    last_run = fields.Datetime(readonly=True)

    def _guard(self): self.env['jakh.designer.design']._guard()

    @api.model_create_multi
    def create(self, values): raise AccessError(self.env._('Use the automation builder.'))

    def write(self, values): raise AccessError(self.env._('Use the automation builder.'))

    def unlink(self): raise AccessError(self.env._('Automation rules and history cannot be deleted here.'))

    def _update(self, values): return super(JakhDesignerAutomation, self.sudo()).write(values)

    def _custom_fields(self, model):
        catalog = self.env['jakh.designer.report']._field_catalog(model)
        designs = self.env['jakh.designer.design'].search([('target_model', '=', model)])
        names = set()
        from ..schema import field_name
        for design in designs:
            names.update(field_name(design.id, key) for key in (design.registered_fields or {}))
        return {key: item for key, item in catalog.items() if key in names and item['type'] in {'char', 'text', 'boolean', 'integer', 'float', 'date', 'datetime'}}

    def _validate(self, model, spec):
        catalog = self.env['jakh.designer.report']._field_catalog(model)
        if not isinstance(spec, dict) or set(spec) != {'trigger', 'watch_field', 'action', 'field', 'value', 'summary'}:
            raise ValidationError(self.env._('Unsupported automation definition.'))
        if spec['trigger'] not in {'created', 'changed', 'date'} or spec['action'] not in {'activity', 'custom_field'}:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        # Both actions write to the record (a to-do needs edit rights on it). Settings administrators
        # only read a custom screen, so its rules need an owner who holds one of its editing roles.
        if self.env['jakh.designer.design']._screen(model) and not self.env[model].has_access('write'):
            raise AccessError(self.env._('Rules act with your own rights, and you can only read this custom screen. '
                                         'In Screen Builder, let one of your roles add and change its records.'))
        if spec['trigger'] != 'created' and spec['watch_field'] not in catalog:
            raise AccessError(self.env._('The watched field is unavailable to your role.'))
        if spec['trigger'] == 'date' and catalog[spec['watch_field']]['type'] not in {'date', 'datetime'}:
            raise ValidationError(self.env._('Choose a date or date-time field.'))
        if spec['action'] == 'activity':
            if 'activity_ids' not in self.env[model]._fields:
                raise ValidationError(self.env._('This model does not support native activities.'))
            if not isinstance(spec['summary'], str) or not spec['summary'].strip() or len(spec['summary']) > 100:
                raise ValidationError(self.env._('Enter an activity summary of 1 to 100 characters.'))
        else:
            if model == 'account.move':
                raise ValidationError(self.env._('Accounting records are read-only to this automation builder.'))
            custom = self._custom_fields(model)
            if spec['field'] not in custom:
                raise AccessError(self.env._('Only accessible, designer-created fields can be updated.'))
            if spec['trigger'] != 'created' and spec['field'] == spec['watch_field']:
                raise ValidationError(self.env._('An automation cannot update its watched field.'))
            value = spec['value']
            kind = custom[spec['field']]['type']
            try:
                if kind == 'boolean':
                    if type(value) is not bool: raise ValueError()
                elif kind in {'integer', 'float'}:
                    if isinstance(value, bool): raise ValueError()
                    value = int(value) if kind == 'integer' else float(value)
                    import math
                    if not math.isfinite(value): raise ValueError()
                elif not isinstance(value, str) or len(value) > 500: raise ValueError()
                elif kind == 'date': fields.Date.to_date(value)
                elif kind == 'datetime': fields.Datetime.to_datetime(value)
            except (TypeError, ValueError, OverflowError) as error:
                raise ValidationError(self.env._('The custom field update has an invalid value.')) from error
            spec = {**spec, 'value': value}
        return spec

    def _rule(self, rule_id):
        self._guard()
        if type(rule_id) is not int:
            raise ValidationError(self.env._('Invalid automation rule.'))
        row = self.browse(rule_id).exists()
        if not row or row.owner_id != self.env.user or row.company_id not in self.env.companies:
            raise AccessError(self.env._('Choose a rule you own in a selected company.'))
        return row

    @api.model
    def get_automation_catalog(self):
        self._guard()
        catalog = self.env['jakh.designer.report'].get_report_catalog()
        for entry in catalog['models']:
            entry['custom_fields'] = self._custom_fields(entry['model'])
            entry['activities'] = 'activity_ids' in self.env[entry['model']]._fields
            # Custom screens: whether this administrator holds one of the screen's editing roles.
            entry['can_act'] = not entry['screen'] or self.env[entry['model']].has_access('write')
        rows = self.search([('owner_id', '=', self.env.uid), ('company_id', 'in', self.env.companies.ids)])
        return {'models': catalog['models'], 'companies': catalog['companies'], 'rules': [
            {'id': row.id, 'name': row.name, 'model': row.target_model, 'spec': row.spec,
             'company_id': row.company_id.id, 'enabled': row.enabled,
             'last_run': fields.Datetime.to_string(row.last_run), 'last_error': row.last_error or ''} for row in rows]}

    @api.model
    def save_rule(self, name, model, company_id, spec):
        self._guard()
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise ValidationError(self.env._('Enter an automation name of 1 to 100 characters.'))
        if type(company_id) is not int or company_id not in self.env.companies.ids:
            raise AccessError(self.env._('Choose one of your selected companies.'))
        spec = self._validate(model, spec)
        row = super(JakhDesignerAutomation, self.sudo()).create({'name': name.strip(), 'target_model': model,
            'company_id': company_id, 'owner_id': self.env.uid, 'spec': spec})
        return {'id': row.id, 'enabled': False}

    def _target_records(self):
        self.ensure_one()
        return self.env[self.target_model].with_company(self.company_id).with_context(allowed_company_ids=[self.company_id.id])

    def _company_domain(self):
        self.ensure_one()
        return [(self.env['jakh.designer.design']._company_field(self.target_model), '=', self.company_id.id)]

    @api.model
    def set_enabled(self, rule_id, enabled):
        row = self._rule(rule_id)
        if type(enabled) is not bool:
            raise ValidationError(self.env._('Invalid rule state.'))
        self.env.cr.execute('SELECT id FROM jakh_designer_automation WHERE id = %s FOR UPDATE', [row.id])
        row.invalidate_recordset()
        self._validate(row.target_model, row.spec)
        if enabled and not row.enabled:
            if self.sudo().search_count([('owner_id', '=', self.env.uid), ('enabled', '=', True)]) >= 25:
                raise UserError(self.env._('This initial version supports 25 enabled rules per administrator.'))
            target = row._target_records()
            records = target.search(row._company_domain(), limit=1001)
            if len(records) > 1000:
                raise UserError(self.env._('This initial automation version supports up to 1,000 accessible records per model and company.'))
            if row.spec['trigger'] in {'created', 'changed'}:
                for record in records:
                    signature = self._signature(record[row.spec['watch_field']]) if row.spec['trigger'] == 'changed' else False
                    self._receipt(row, record, 'baseline:' + str(row.activation + 1), 'baseline', signature)
            # Explicit enable schedules work as the same administrator who owns
            # the rule. There is no root/service-user execution path.
            if not row.cron_id:
                cron = self.env['ir.cron'].create({'name': 'JAKH rule: ' + row.name,
                    'model_id': self.env['ir.model']._get_id(self._name), 'state': 'code',
                    'code': 'model.run_rule_now(%d)' % row.id, 'user_id': self.env.uid,
                    'interval_number': 5, 'interval_type': 'minutes', 'active': True})
                row._update({'cron_id': cron.id})
            else:
                # Restore the fixed owner-scoped schedule if a technical admin
                # edited it elsewhere. No externally supplied code is reused.
                row.cron_id.write({'model_id': self.env['ir.model']._get_id(self._name),
                    'state': 'code', 'code': 'model.run_rule_now(%d)' % row.id,
                    'user_id': row.owner_id.id, 'interval_number': 5,
                    'interval_type': 'minutes', 'active': True})
            row._update({'enabled': True, 'activation': row.activation + 1,
                         'cursor_at': self.env.cr.now(), 'cursor_id': 0, 'last_error': False})
        elif not enabled:
            row._update({'enabled': False})
            if row.cron_id:
                row.cron_id.write({'active': False})
        return {'id': row.id, 'enabled': row.enabled}

    def _signature(self, value):
        return hashlib.sha256(json.dumps(value, default=str, ensure_ascii=False).encode()).hexdigest()

    def _receipt(self, rule, record, token, status, signature=False):
        return super(JakhDesignerAutomationReceipt, self.env['jakh.designer.automation.receipt'].sudo()).create({
            'rule_id': rule.id, 'resource_id': record.id, 'token': token, 'status': status,
            'signature': signature, 'company_id': rule.company_id.id})

    def _run_rule(self):
        self.ensure_one()
        self.env.cr.execute('SELECT id FROM jakh_designer_automation WHERE id = %s FOR UPDATE SKIP LOCKED', [self.id])
        if not self.env.cr.fetchone(): return
        self.invalidate_recordset()
        if not self.enabled or not self.owner_id.active: return
        runner = self.with_user(self.owner_id).with_company(self.company_id).with_context(allowed_company_ids=[self.company_id.id])
        runner._guard()
        try:
            runner._validate(self.target_model, self.spec)
        except (AccessError, ValidationError):
            # For example a watched field or an editing role was taken away after enabling.
            self._update({'enabled': False, 'last_error': 'The rule no longer passes its checks; rule paused.'})
            return
        target = runner._target_records()
        spec = self.spec
        domain = self._company_domain()
        # Native write_date precision and multiple edits within one second make
        # timestamp/id cursors unsuitable for changes. Scan the explicitly
        # bounded population and compare receipt signatures instead. Created
        # rules baseline existing IDs on every enable and process only new IDs.
        records = target.search(domain, limit=1001, order='id')
        if len(records) > 1000:
            self._update({'enabled': False, 'last_error': 'Population limit exceeded; rule paused.'})
            return
        for record in records:
            signature = runner._signature(record[spec['watch_field']]) if spec['trigger'] != 'created' else ''
            if spec['trigger'] == 'date':
                value = record[spec['watch_field']]
                if not value: continue
                if record._fields[spec['watch_field']].type == 'datetime':
                    if value > fields.Datetime.now(): continue
                elif fields.Date.to_date(value) > fields.Date.context_today(record):
                    continue
                token = 'date:' + signature
            receipts = runner.env['jakh.designer.automation.receipt'].sudo()
            previous = receipts.search([('rule_id', '=', self.id), ('resource_id', '=', record.id)], order='id desc', limit=1)
            if spec['trigger'] == 'created':
                token = 'created:' + str(self.activation)
                if receipts.search_count([('rule_id', '=', self.id), ('resource_id', '=', record.id),
                    ('token', 'in', ['baseline:' + str(self.activation), token])]):
                    continue
            elif spec['trigger'] == 'changed':
                if previous.signature == signature:
                    continue
                # Include the previous observation identity: A→B→A is a new
                # change, while a retry of the same observation stays unique.
                token = 'changed:%s:%s:%s' % (self.activation, previous.id or 0, signature)
            if receipts.search_count([('rule_id', '=', self.id), ('resource_id', '=', record.id), ('token', '=', token)]): continue
            try:
                with self.env.cr.savepoint():
                    if spec['action'] == 'activity':
                        record.activity_schedule('mail.mail_activity_data_todo', user_id=self.owner_id.id,
                            summary=spec['summary'], date_deadline=fields.Date.context_today(record))
                    else:
                        record.write({spec['field']: spec['value']})
                    runner._receipt(runner, record, token, 'done', signature)
            except (AccessError, ValidationError, UserError):
                # Store a safe category, not a business-value-bearing exception.
                runner._receipt(runner, record, token, 'blocked', signature)
                self._update({'last_error': 'A record action was blocked by native permissions or workflow controls.'})
        self._update({'last_run': fields.Datetime.now()})

    @api.model
    def run_rule_now(self, rule_id):
        row = self._rule(rule_id)
        row._run_rule()
        return {'id': row.id, 'last_error': row.last_error or ''}

    @api.model
    def get_rule_history(self, rule_id):
        row = self._rule(rule_id)
        receipts = self.env['jakh.designer.automation.receipt'].search([('rule_id', '=', row.id)], limit=100)
        return [{'record_id': item.resource_id, 'status': item.status,
                 'at': fields.Datetime.to_string(item.create_date)} for item in receipts]


class JakhDesignerAutomationReceipt(models.Model):
    _name = 'jakh.designer.automation.receipt'
    _description = 'JAKH Automation Delivery Audit'
    _order = 'id desc'
    rule_id = fields.Many2one('jakh.designer.automation', required=True, readonly=True, ondelete='restrict')
    resource_id = fields.Integer(required=True, readonly=True)
    token = fields.Char(required=True, readonly=True)
    signature = fields.Char(readonly=True)
    status = fields.Selection([('baseline', 'Baseline'), ('done', 'Done'), ('blocked', 'Blocked'), ('unchanged', 'Unchanged')], required=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    _delivery_unique = models.Constraint('UNIQUE(rule_id, resource_id, token)', 'This trigger was already processed.')
    @api.model_create_multi
    def create(self, values): raise AccessError(self.env._('Automation history is controlled.'))
    def write(self, values): raise AccessError(self.env._('Automation history is immutable.'))
    def unlink(self): raise AccessError(self.env._('Automation history is immutable.'))
