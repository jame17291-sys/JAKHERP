"""Automation Builder: owner-scoped rules with reviewed triggers, conditions and actions; no user-authored code.

R44 (18 November 2026; owner: "study the studio again, can it be improved? does it work correctly?", benchmark
NetSuite SuiteFlow). A rule belongs to one record type and one company and runs with its owner's own rights.

- Triggers: a record is created; a record is saved (optionally: one of chosen fields changed); its status
  changes (optionally: to a chosen status); it is approved or rejected (its own approval completes); a date on
  it is due (optionally days before or after; checked about every five minutes).
- Conditions: all or any of up to eight comparisons, on its own fields and on linked records (project, client,
  the project's manager...), with typed values.
- Actions (at most five): a to-do for a person named on the record, the people of a designation or the owner;
  an internal note or a message to followers; an email from a reviewed template (never on the demonstration
  database, whose outgoing email is off); setting a custom field or a reviewed field (never a status, approval,
  amount or accounting field); a warning, or refusing the save with a message; a task in the record's project;
  submitting the record into its approval route (people still decide it).
- Lifecycle: Draft, Testing (runs only on the owner's own saves; any rule can be dry-run on one record, which
  changes nothing), Live, Paused. Pausing stops the schedule. A failure pauses the rule with a translated reason.
- History: every delivery is kept (immutable) and shown on the record ("Automation history") and per rule.

Creations are seen by a create wrapper installed (outermost, as the engine's own automated actions do) on the record
types a rule may watch, saves where every save ends (the base write); both act only for record types with a Testing
or Live rule (a cached set, refreshed when a rule changes stage). Approved or rejected comes from the approval
engine's own approve and reject. Nothing runs while modules install or upgrade, and an action never triggers rules
again beyond one level. The engine's own automated actions module is not used: it is not installed (installing it
changes menus) and its actions can run code.
"""
import hashlib
import json
import math
import uuid
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.tools.misc import format_date, format_datetime

from .reporting import NUMERIC_TYPES, link_path

LEGACY_KEYS = {'trigger', 'watch_field', 'action', 'field', 'value', 'summary'}
TRIGGERS = ('create', 'save', 'status', 'approval', 'date')
EVENT_TRIGGERS = ('create', 'save', 'status', 'approval')
ACTIONS = ('todo', 'note', 'email', 'set', 'warning', 'block', 'create', 'submit')
CONDITION_OPERATORS = {'=', '!=', 'ilike', '>', '>=', '<', '<=', 'set', 'not_set', 'within_days', 'days_ago'}
MAX_ACTIVE = 25
MAX_POPULATION = 1000
MAX_CATCH_UP = 50
MAX_DEPTH = 1
DEMO_PARAMETER = 'jakh_branding.demonstration_database'
# Reviewed native fields a rule may set (besides fields made in Form Designer). Never a status, an approval, an
# amount or anything of accounting.
NATIVE_SET = {
    'crm.lead': ('priority', 'user_id', 'date_deadline', 'jakh_estimator_id'),
    'project.project': ('user_id', 'date_start', 'date'),
    'sale.order': ('user_id', 'client_order_ref', 'commitment_date'),
    'purchase.order': ('priority', 'user_id', 'partner_ref'),
    'jakh.estimate': ('estimator_id', 'project_manager_id'),
    'jakh.purchase.request': ('required_date',),
    'jakh.assurance.case': ('responsible_id', 'due_date', 'severity'),
    'jakh.document': ('effective_date',),
}
FORBIDDEN_SET = ('state', 'stage_id', 'company_id', 'currency_id', 'active')
SET_TYPES = {'char', 'text', 'boolean', 'integer', 'float', 'date', 'datetime', 'selection', 'many2one'}
# Reviewed email templates per record type (shipped templates, by XML ID).
TEMPLATES = {
    'sale.order': ('sale.email_template_edi_sale', 'sale.mail_template_sale_confirmation'),
    'purchase.order': ('purchase.email_template_edi_purchase', 'purchase.email_template_edi_purchase_done',
                       'purchase.email_template_edi_purchase_reminder'),
}
# Linked records a rule may create (reviewed list): a task in the record's project.
CREATE_TARGETS = ('task',)
# Record types whose rules only schedule to-dos, post notes or warn: accounting is never changed by a rule.
READ_ONLY_MODELS = {'account.move'}
FAILURES = [
    ('owner_archived', "The rule's owner is archived."),
    ('owner_rights', "The rule's owner no longer has Settings access."),
    ('owner_company', "The rule's owner no longer has the rule's company."),
    ('checks', 'The rule no longer passes its checks; rule paused.'),
    ('population', 'More than 1,000 records match the rule; narrow its conditions.'),
    ('action', 'An action was refused by permissions or workflow controls.'),
]
REASONS = [
    ('access', 'Refused by permissions'),
    ('workflow', 'Refused by the record’s own controls'),
    ('missing', 'The record no longer exists'),
]


def _text(value, low=1, high=500):
    return isinstance(value, str) and low <= len(value.strip()) <= high


def _event_create(origin):
    @api.model_create_multi
    def create(self, vals_list):
        records = origin(self, vals_list)
        Automation = self.env['jakh.designer.automation']
        if Automation._jakh_hooked(records):
            Automation._jakh_event(records, 'create')
        return records
    create._jakh_automation = True
    return create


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
    # R44. No defaults: rules saved before R44 keep their rows exactly; their stage is read from `enabled`.
    stage = fields.Selection([('draft', 'Draft'), ('testing', 'Testing'), ('live', 'Live'), ('paused', 'Paused')], readonly=True)
    failure_code = fields.Selection(FAILURES, string='Paused because', readonly=True)
    failure_at = fields.Datetime(readonly=True)

    def _guard(self): self.env['jakh.designer.design']._guard()

    @api.model_create_multi
    def create(self, values): raise AccessError(self.env._('Use the automation builder.'))

    def write(self, values): raise AccessError(self.env._('Use the automation builder.'))

    def unlink(self): raise AccessError(self.env._('Automation rules and history cannot be deleted here.'))

    def _update(self, values): return super(JakhDesignerAutomation, self.sudo()).write(values)

    # ------------------------------------------------------------------ state

    def _stage(self):
        """The rule's stage; a rule saved before R44 has none stored: enabled is Live, else Paused once it ran or failed."""
        self.ensure_one()
        if self.stage:
            return self.stage
        if self.enabled:
            return 'live'
        return 'paused' if (self.activation or self.last_error) else 'draft'

    def _spec(self):
        self.ensure_one()
        return self._normalized(self.spec)

    @api.model
    def _normalized(self, spec):
        """A rule's definition in the R44 form. Rules saved before R44 are read as they were meant (their stored
        definition is never rewritten): created → on create, changed → on save of that field, date → date due."""
        if isinstance(spec, dict) and spec.get('schema') == 2:
            return spec
        if not isinstance(spec, dict) or set(spec) != LEGACY_KEYS:
            raise ValidationError(self.env._('Unsupported automation definition.'))
        trigger = {'created': {'kind': 'create'}, 'changed': {'kind': 'save', 'fields': [spec['watch_field']]},
                   'date': {'kind': 'date', 'field': spec['watch_field'], 'offset': 0}}.get(spec['trigger'])
        if spec['action'] == 'activity':
            action = {'kind': 'todo', 'to': {'type': 'owner'}, 'summary': spec['summary'], 'note': '', 'days': 0}
        elif spec['action'] == 'custom_field':
            action = {'kind': 'set', 'field': spec['field'], 'value': spec['value']}
        else:
            action = None
        if not trigger or not action:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        return {'schema': 2, 'trigger': trigger, 'match': 'all', 'conditions': [], 'actions': [action], 'catch_up': False}

    # ------------------------------------------------------------------ catalogue

    def _custom_fields(self, model):
        catalog = self.env['jakh.designer.report']._field_catalog(model)
        designs = self.env['jakh.designer.design'].search([('target_model', '=', model)])
        names = set()
        from ..schema import field_name
        for design in designs:
            names.update(field_name(design.id, key) for key in (design.registered_fields or {}))
        return {key: item for key, item in catalog.items() if key in names and item['type'] in {'char', 'text', 'boolean', 'integer', 'float', 'date', 'datetime', 'selection'}}

    def _settable(self, model):
        """Fields a rule may set on ``model``: Form Designer fields and the reviewed native ones, writable by the owner."""
        if model in READ_ONLY_MODELS:
            return {}
        Model = self.env[model]
        if not Model.has_access('write'):
            return {}
        result = {key: dict(item) for key, item in self._custom_fields(model).items()}
        names = [name for name in NATIVE_SET.get(model, ()) if name in Model._fields]
        described = Model.fields_get(names, attributes=['string', 'type', 'selection', 'relation', 'readonly']) if names else {}
        for name, item in described.items():
            if item['type'] not in SET_TYPES or (item['type'] == 'many2one' and item.get('relation') != 'res.users'):
                continue
            result[name] = {'string': item['string'], 'type': item['type'], 'selection': item.get('selection') or [],
                            'relation': item.get('relation')}
        return {key: item for key, item in result.items() if key not in FORBIDDEN_SET and item['type'] != 'monetary'}

    def _status(self, model):
        """(field, [{value, label}]) of the record's status: its state, else its stage."""
        Model = self.env[model]
        described = Model.fields_get(['state', 'stage_id'], attributes=['type', 'selection', 'relation', 'string'])
        if described.get('state', {}).get('type') == 'selection':
            return 'state', [{'value': value, 'label': label} for value, label in described['state']['selection']]
        stage = described.get('stage_id')
        if stage and stage.get('type') == 'many2one' and self.env[stage['relation']].has_access('read'):
            stages = self.env[stage['relation']].search([], limit=50)
            return 'stage_id', [{'value': row.id, 'label': row.display_name} for row in stages]
        return False, []

    def _people_paths(self, catalog):
        """Linked people a to-do can go to: e.g. user_id (Salesperson), project_id.user_id (Project › Project Manager)."""
        return {'.'.join(link_path(key)): item['string'] for key, item in catalog.items()
                if item['type'] == 'link' and item.get('relation') == 'res.users'}

    def _project_path(self, model):
        if model == 'project.project':
            return 'self'
        field = self.env[model]._fields.get('project_id')
        return 'project_id' if field and field.type == 'many2one' and field.comodel_name == 'project.project' else False

    def _templates(self, model):
        found = []
        for xmlid in TEMPLATES.get(model, ()):
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template and template.has_access('read'):
                found.append({'id': template.id, 'name': template.name})
        return found

    def _submittable(self, model):
        Model = self.env[model]
        return bool(getattr(Model, '_jakh_approval', None) and hasattr(Model, 'action_submit')
                    and Model._jakh_approval.get('rules') is not False and model not in READ_ONLY_MODELS)

    def _model_info(self, model):
        catalog = self.env['jakh.designer.report']._field_catalog(model)
        status_field, statuses = self._status(model)
        Model = self.env[model]
        return {
            'conditions': {key: item for key, item in catalog.items()
                           if item['offered'] or key in ('state', 'stage_id') or item['type'] in ('date', 'datetime')},
            'dates': {key: item['string'] for key, item in catalog.items() if item['type'] in ('date', 'datetime')},
            'watchable': {key: item['string'] for key, item in catalog.items() if item['offered'] and item['type'] != 'link'},
            'people': self._people_paths(catalog), 'settable': self._settable(model),
            'status_field': status_field, 'statuses': statuses, 'templates': self._templates(model),
            'activities': 'activity_ids' in Model._fields, 'notes': hasattr(Model, 'message_post'),
            'tasks': bool(self._project_path(model)) and 'project.task' in self.env and self.env['project.task'].has_access('create'),
            'submit': self._submittable(model), 'approval': self._submittable(model) and 'action_approve' in dir(Model),
            'read_only': model in READ_ONLY_MODELS,
        }

    # ------------------------------------------------------------------ validation

    def _condition_domain(self, catalog, conditions, match, today=None):
        """The search domain of the conditions, with relative dates resolved for ``today``."""
        Report = self.env['jakh.designer.report']
        terms = []
        today = today or fields.Date.context_today(self)
        for item in conditions:
            key, operator, value = item['field'], item['operator'], item['value']
            kind = catalog[key]['type']
            if operator in ('within_days', 'days_ago'):
                if kind not in ('date', 'datetime'):
                    raise ValidationError(self.env._('Relative days apply only to date columns.'))
                days = int(value)
                if operator == 'within_days':
                    start, end = today, today + timedelta(days=days)
                    if kind == 'datetime':
                        start, end = fields.Datetime.to_datetime(start), fields.Datetime.to_datetime(end + timedelta(days=1))
                        terms.append(['&', (key, '>=', start), (key, '<', end)])
                    else:
                        terms.append(['&', (key, '>=', start), (key, '<=', end)])
                else:
                    limit = today - timedelta(days=days)
                    if kind == 'datetime':
                        terms.append([(key, '<', fields.Datetime.to_datetime(limit + timedelta(days=1)))])
                    else:
                        terms.append([(key, '<=', limit)])
                continue
            terms.append([Report._filter_term(catalog, key, operator, value)])
        if not terms:
            return []
        joiner = '|' if match == 'any' else '&'
        domain = [joiner] * (len(terms) - 1)
        for term in terms:
            domain += term
        return domain

    def _check_conditions(self, model, catalog, spec):
        if spec.get('match') not in ('all', 'any'):
            raise ValidationError(self.env._('Choose whether all or any conditions must match.'))
        conditions = spec.get('conditions')
        if not isinstance(conditions, list) or len(conditions) > 8:
            raise ValidationError(self.env._('Use at most eight conditions.'))
        for item in conditions:
            if not isinstance(item, dict) or set(item) - {'field', 'operator', 'value', 'label'} or not {'field', 'operator', 'value'} <= set(item):
                raise ValidationError(self.env._('Unsupported condition.'))
            if not isinstance(item['field'], str) or item['field'] not in catalog or item['operator'] not in CONDITION_OPERATORS:
                raise AccessError(self.env._('A condition uses a field that is unavailable to your role.'))
            if item['operator'] in ('within_days', 'days_ago'):
                if type(item['value']) is not int or not 0 <= item['value'] <= 3650:
                    raise ValidationError(self.env._('Enter a number of days from 0 to 3650.'))
        # Builds every term once: an invalid value or operator is refused now, not when the rule runs.
        self._condition_domain(catalog, conditions, spec['match'])

    def _check_trigger(self, model, catalog, trigger):
        if not isinstance(trigger, dict) or trigger.get('kind') not in TRIGGERS:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        kind = trigger['kind']
        allowed = {'create': {'kind'}, 'save': {'kind', 'fields'}, 'status': {'kind', 'to'},
                   'approval': {'kind', 'decision'}, 'date': {'kind', 'field', 'offset'}}[kind]
        if set(trigger) - allowed:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        if kind == 'save':
            watched = trigger.get('fields', [])
            if not isinstance(watched, list) or len(watched) > 8 or any(not isinstance(key, str) or key not in catalog
                                                                        or catalog[key]['type'] == 'link' for key in watched):
                raise AccessError(self.env._('The watched field is unavailable to your role.'))
        elif kind == 'status':
            status_field, statuses = self._status(model)
            if not status_field:
                raise ValidationError(self.env._('This record type has no status to watch.'))
            if trigger.get('to') not in (None, '', False) and trigger['to'] not in [item['value'] for item in statuses]:
                raise ValidationError(self.env._('Choose one of the record’s statuses.'))
        elif kind == 'approval':
            if not self._submittable(model):
                raise ValidationError(self.env._('This record type is not approved through JAKH approval routes.'))
            if trigger.get('decision') not in ('approved', 'rejected'):
                raise ValidationError(self.env._('Choose approved or rejected.'))
        elif kind == 'date':
            if trigger.get('field') not in catalog:
                raise AccessError(self.env._('The watched field is unavailable to your role.'))
            if catalog[trigger['field']]['type'] not in {'date', 'datetime'}:
                raise ValidationError(self.env._('Choose a date or date-time field.'))
            offset = trigger.get('offset', 0)
            if type(offset) is not int or not -365 <= offset <= 365:
                raise ValidationError(self.env._('Enter days before or after the date, at most 365.'))

    def _check_action(self, model, catalog, trigger, action, info):
        if not isinstance(action, dict) or action.get('kind') not in ACTIONS:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        kind = action['kind']
        if model in READ_ONLY_MODELS and kind not in ('todo', 'note', 'warning'):
            raise ValidationError(self.env._('Accounting records are read-only to this automation builder.'))
        if kind in ('todo', 'create'):
            keys = {'kind', 'to', 'summary', 'note', 'days'} if kind == 'todo' else {'kind', 'to', 'name', 'days'}
            if set(action) - keys:
                raise ValidationError(self.env._('Unsupported trigger or action.'))
            if kind == 'todo' and not info['activities']:
                raise ValidationError(self.env._('This model does not support native activities.'))
            if kind == 'create' and not info['tasks']:
                raise ValidationError(self.env._('This record type has no project to add a task to.'))
            text = action.get('summary' if kind == 'todo' else 'name')
            if not _text(text, 1, 100):
                raise ValidationError(self.env._('Enter an activity summary of 1 to 100 characters.'))
            if kind == 'todo' and (not isinstance(action.get('note', ''), str) or len(action.get('note') or '') > 500):
                raise ValidationError(self.env._('Enter a to-do note of at most 500 characters.'))
            days = action.get('days', 0)
            if type(days) is not int or not 0 <= days <= 365:
                raise ValidationError(self.env._('Enter a deadline of 0 to 365 days.'))
            self._check_assignee(action.get('to', {'type': 'owner'}), info, required=kind == 'todo')
        elif kind == 'note':
            if set(action) - {'kind', 'body', 'notify'} or not _text(action.get('body'), 1, 1000) or type(action.get('notify', False)) is not bool:
                raise ValidationError(self.env._('Enter a note of 1 to 1,000 characters.'))
            if not info['notes']:
                raise ValidationError(self.env._('This record type has no history to post on.'))
        elif kind == 'email':
            if set(action) != {'kind', 'template'} or action['template'] not in [item['id'] for item in info['templates']]:
                raise ValidationError(self.env._('Choose one of the reviewed email templates of this record type.'))
        elif kind == 'set':
            self._check_set(model, trigger, action, info)
        elif kind in ('warning', 'block'):
            if set(action) != {'kind', 'message'} or not _text(action['message'], 1, 200):
                raise ValidationError(self.env._('Enter a message of 1 to 200 characters.'))
            if trigger['kind'] not in ('create', 'save', 'status'):
                raise ValidationError(self.env._('Warnings and refusals apply when someone creates or saves a record.'))
        elif kind == 'submit':
            if set(action) != {'kind'} or not info['submit']:
                raise ValidationError(self.env._('This record type is not approved through JAKH approval routes.'))
            if trigger['kind'] == 'approval':
                raise ValidationError(self.env._('A rule on an approval decision cannot submit the record again.'))
        return action

    def _check_assignee(self, target, info, required):
        if not isinstance(target, dict) or target.get('type') not in ('owner', 'field', 'designation'):
            raise ValidationError(self.env._('Choose who receives the to-do.'))
        if target['type'] == 'owner' and set(target) != {'type'}:
            raise ValidationError(self.env._('Choose who receives the to-do.'))
        if target['type'] == 'field' and (set(target) != {'type', 'field'} or target['field'] not in info['people']):
            raise ValidationError(self.env._('Choose a person named on the record.'))
        if target['type'] == 'designation':
            preset = self.env['jakh.access.preset'].sudo().browse(target.get('preset') if type(target.get('preset')) is int else []).exists()
            if set(target) != {'type', 'preset'} or not preset or not preset.available:
                raise ValidationError(self.env._('Choose an available designation.'))

    def _check_set(self, model, trigger, action, info):
        if set(action) != {'kind', 'field', 'value'}:
            raise ValidationError(self.env._('Unsupported trigger or action.'))
        settable = info['settable']
        if action['field'] not in settable:
            raise AccessError(self.env._('Only accessible, designer-created fields can be updated.'))
        if trigger['kind'] == 'save' and action['field'] in (trigger.get('fields') or []):
            raise ValidationError(self.env._('An automation cannot update its watched field.'))
        if trigger['kind'] == 'date' and action['field'] == trigger.get('field'):
            raise ValidationError(self.env._('An automation cannot update its watched field.'))
        value, item = action['value'], settable[action['field']]
        kind = item['type']
        try:
            if kind == 'boolean':
                if type(value) is not bool: raise ValueError()
            elif kind in {'integer', 'float'}:
                if isinstance(value, bool): raise ValueError()
                value = int(value) if kind == 'integer' else float(value)
                if not math.isfinite(value): raise ValueError()
            elif kind == 'many2one':
                if type(value) is not int: raise ValueError()
                user = self.env['res.users'].browse(value).exists()
                if not user or user.share or not user.active: raise ValueError()
            elif not isinstance(value, str) or len(value) > 500: raise ValueError()
            elif kind == 'date': fields.Date.to_date(value)
            elif kind == 'datetime': fields.Datetime.to_datetime(value)
            elif kind == 'selection' and value not in dict(item['selection']): raise ValueError()
        except (TypeError, ValueError, OverflowError) as error:
            raise ValidationError(self.env._('The custom field update has an invalid value.')) from error
        action['value'] = value

    def _validate(self, model, spec):
        """The normalised definition, checked with the current user's (the owner's) rights."""
        spec = json.loads(json.dumps(self._normalized(spec)))
        catalog = self.env['jakh.designer.report']._field_catalog(model)
        # Rules act with the owner's rights. Settings administrators only read a custom screen, so its rules need
        # an owner who holds one of its editing roles.
        if self.env['jakh.designer.design']._screen(model) and not self.env[model].has_access('write'):
            raise AccessError(self.env._('Rules act with your own rights, and you can only read this custom screen. '
                                         'In Screen Builder, let one of your roles add and change its records.'))
        if set(spec) - {'schema', 'trigger', 'match', 'conditions', 'actions', 'catch_up'} or type(spec.get('catch_up', False)) is not bool:
            raise ValidationError(self.env._('Unsupported automation definition.'))
        self._check_trigger(model, catalog, spec['trigger'])
        self._check_conditions(model, catalog, spec)
        actions = spec.get('actions')
        if not isinstance(actions, list) or not 1 <= len(actions) <= 5:
            raise ValidationError(self.env._('Add between one and five actions.'))
        info = self._model_info(model)
        for action in actions:
            self._check_action(model, catalog, spec['trigger'], action, info)
        if sum(1 for action in actions if action['kind'] == 'block') > 1:
            raise ValidationError(self.env._('A rule refuses a save with one message.'))
        spec.setdefault('catch_up', False)
        return spec

    # ------------------------------------------------------------------ builder API

    def _rule(self, rule_id):
        self._guard()
        if type(rule_id) is not int:
            raise ValidationError(self.env._('Invalid automation rule.'))
        companies = self.env.user.company_ids
        row = self.with_context(allowed_company_ids=companies.ids).browse(rule_id).exists()
        if not row or row.owner_id != self.env.user or row.company_id not in companies:
            raise AccessError(self.env._('Choose a rule you own in one of your companies.'))
        return row

    def _payload(self, row):
        spec = row.spec
        try:
            spec = row._spec()
        except ValidationError:
            pass
        labels = dict(self._fields['failure_code']._description_selection(self.env))
        stages = dict(self._fields['stage']._description_selection(self.env))
        failure = labels.get(row.failure_code) or row.last_error or ''
        return {'id': row.id, 'name': row.name, 'model': row.target_model, 'spec': spec,
                'company_id': row.company_id.id, 'stage': row._stage(), 'stage_label': stages[row._stage()],
                'enabled': row._stage() == 'live', 'failure': failure,
                'last_run': row.last_run and format_datetime(self.env, row.last_run, tz=self.env.user.tz or 'UTC') or '',
                'last_error': failure}

    @api.model
    def get_automation_catalog(self):
        self._guard()
        companies = self.env.user.company_ids
        catalog = self.env['jakh.designer.report'].with_context(allowed_company_ids=companies.ids).get_report_catalog()
        for entry in catalog['models']:
            entry['custom_fields'] = self._custom_fields(entry['model'])
            entry['activities'] = 'activity_ids' in self.env[entry['model']]._fields
            # Custom screens: whether this administrator holds one of the screen's editing roles.
            entry['can_act'] = not entry['screen'] or self.env[entry['model']].has_access('write')
            entry['automation'] = self._model_info(entry['model'])
        rows = self.with_context(allowed_company_ids=companies.ids).search([('owner_id', '=', self.env.uid), ('company_id', 'in', companies.ids)])
        return {'models': catalog['models'], 'companies': catalog['companies'], 'presets': catalog['presets'],
                'current_company': self.env.company.id,
                'demo_mail_off': self._mail_off(), 'rules': [self._payload(row) for row in rows]}

    @api.model
    def save_rule(self, name, model, company_id, spec, rule_id=False):
        """Save a new rule as a draft, or change a rule that is not Live."""
        self._guard()
        if not _text(name, 1, 100):
            raise ValidationError(self.env._('Enter an automation name of 1 to 100 characters.'))
        if type(company_id) is not int or company_id not in self.env.user.company_ids.ids:
            raise AccessError(self.env._('Choose one of your companies.'))
        spec = self._validate(model, spec)
        if rule_id:
            row = self._rule(rule_id)
            if row._stage() == 'live':
                raise UserError(self.env._('Pause a Live rule before changing it.'))
            row._update({'name': name.strip(), 'target_model': model, 'company_id': company_id, 'spec': spec})
            self.env.transaction.invalidate_ormcache()
            return {'id': row.id, 'enabled': False, 'stage': row._stage()}
        row = super(JakhDesignerAutomation, self.sudo()).create({'name': name.strip(), 'target_model': model,
            'company_id': company_id, 'owner_id': self.env.uid, 'spec': spec, 'stage': 'draft'})
        return {'id': row.id, 'enabled': False, 'stage': 'draft'}

    def _target_records(self):
        self.ensure_one()
        return self.env[self.target_model].with_company(self.company_id).with_context(allowed_company_ids=[self.company_id.id])

    def _company_domain(self):
        """The rule's company and records shared by every company (no company)."""
        self.ensure_one()
        return self.env['jakh.designer.report']._company_domain(self.target_model, self.company_id)

    def _cron_values(self, active):
        return {'name': 'JAKH rule: ' + self.name, 'model_id': self.env['ir.model']._get_id(self._name), 'state': 'code',
                'code': 'model.run_rule_now(%d)' % self.id, 'user_id': self.owner_id.id,
                'interval_number': 5, 'interval_type': 'minutes', 'active': active}

    def _set_cron(self, active):
        """The rule's schedule, as its owner. Only the fixed call is ever stored (no externally supplied code)."""
        self.ensure_one()
        if self.cron_id:
            self.cron_id.sudo().write(self._cron_values(active))
        elif active:
            cron = self.env['ir.cron'].sudo().create(self._cron_values(True))
            self._update({'cron_id': cron.id})

    @api.model
    def set_stage(self, rule_id, stage):
        """Move a rule to Draft, Testing, Live or Paused."""
        row = self._rule(rule_id)
        if stage not in ('draft', 'testing', 'live', 'paused'):
            raise ValidationError(self.env._('Invalid rule state.'))
        self.env.cr.execute('SELECT id FROM jakh_designer_automation WHERE id = %s FOR UPDATE', [row.id])
        row.invalidate_recordset()
        current = row._stage()
        if stage in ('testing', 'live'):
            spec = row._activate_checks()
            if stage == 'live' and current != 'live':
                count = self.sudo().search_count([('owner_id', '=', self.env.uid), ('id', '!=', row.id), '|',
                                                  ('stage', '=', 'live'), '&', ('stage', '=', False), ('enabled', '=', True)])
                if count >= MAX_ACTIVE:
                    raise UserError(self.env._('This initial version supports 25 enabled rules per administrator.'))
            values = {'stage': stage, 'enabled': stage == 'live', 'failure_code': False, 'failure_at': False, 'last_error': False}
            if current not in ('testing', 'live') or stage == 'live' and current != 'live':
                values.update(activation=row.activation + 1, cursor_at=self.env.cr.now(), cursor_id=0)
            row._update(values)
            if 'activation' in values and spec['trigger']['kind'] == 'date' and not spec.get('catch_up'):
                row.sudo()._baseline_due(spec)
            row._set_cron(stage == 'live')  # Testing runs only when its owner saves or asks
        else:
            row._update({'stage': stage, 'enabled': False})
            if row.cron_id:
                row._set_cron(False)
        self.env['jakh.audit.event']._append(row.company_id, 'automation.' + stage, row, {'from': current, 'source': 'automation builder'})
        self.env.transaction.invalidate_ormcache()
        return {'id': row.id, 'enabled': row._stage() == 'live', 'stage': row._stage()}

    def _activate_checks(self):
        """Checks before a rule runs: its definition with the owner's rights now, and a date rule's records."""
        self.ensure_one()
        spec = self._validate(self.target_model, self.spec)
        if spec['trigger']['kind'] == 'date':
            target = self._target_records()
            catalog = self.env['jakh.designer.report']._field_catalog(self.target_model)
            domain = self._company_domain() + self._condition_domain(catalog, spec['conditions'], spec['match'])
            due = self._due_domain(spec)
            if target.search_count(domain + due, limit=MAX_POPULATION + 1) > MAX_POPULATION:
                raise UserError(self.env._('More than 1,000 records match the rule; narrow its conditions.'))
            if spec.get('catch_up'):
                count = target.search_count(domain + due, limit=MAX_CATCH_UP + 1)
                if count > MAX_CATCH_UP:
                    raise UserError(self.env._('%(count)s records are already due: at most 50 are acted on when a rule goes live. '
                                               'Turn off "Also act on records already due" or narrow the conditions.', count=count))
        return spec

    @api.model
    def set_enabled(self, rule_id, enabled):
        """Before R44: enable means Live, disable means Paused."""
        if type(enabled) is not bool:
            raise ValidationError(self.env._('Invalid rule state.'))
        return self.set_stage(rule_id, 'live' if enabled else 'paused')

    def _owner_problem(self):
        self.ensure_one()
        owner = self.owner_id.sudo().with_context(active_test=False)
        if not owner.active:
            return 'owner_archived'
        if not owner.has_group('base.group_system'):
            return 'owner_rights'
        if self.company_id not in owner.company_ids:
            return 'owner_company'
        return False

    def _pause(self, code):
        """Pause the rule visibly: its stage, the reason (translated where people read it) and its schedule."""
        self.ensure_one()
        label = dict(FAILURES).get(code, '')
        self._update({'stage': 'paused', 'enabled': False, 'failure_code': code, 'failure_at': fields.Datetime.now(),
                      'last_error': label})
        if self.cron_id:
            self.cron_id.sudo().write({'active': False})
        self.env['jakh.audit.event'].sudo()._append(self.company_id, 'automation.paused', self, {'reason': code})
        self.env.transaction.invalidate_ormcache()

    def _runner(self):
        """The rule acting as its owner, in its company only."""
        context = self.env.context
        return self.with_user(self.owner_id).with_company(self.company_id).with_context(
            allowed_company_ids=[self.company_id.id], jakh_automation_depth=context.get('jakh_automation_depth', 0) + 1,
            jakh_automation_rule_ids=list(context.get('jakh_automation_rule_ids') or []) + [self.id],
            tz=self.owner_id.tz or 'UTC', lang=self.owner_id.lang or 'en_US')

    @api.model
    def run_rule_now(self, rule_id):
        """The rule's schedule (as its owner) and the builder's "Run now". A rule whose owner lost the rights it
        needs is paused with the reason instead of failing unseen."""
        if type(rule_id) is not int:
            raise ValidationError(self.env._('Invalid automation rule.'))
        # The rule itself is read elevated: its schedule runs as its owner, who may have lost Settings access.
        row = self.sudo().browse(rule_id).exists()
        if not row or row.owner_id != self.env.user:
            raise AccessError(self.env._('Choose a rule you own in one of your companies.'))
        stage = row._stage()
        if stage not in ('testing', 'live'):
            if row.cron_id.active:
                row.cron_id.sudo().write({'active': False})
            return {'id': row.id, 'last_error': row._payload_failure(), 'stage': stage}
        if stage == 'testing' and self.env.context.get('cron_id'):
            return {'id': row.id, 'last_error': '', 'stage': stage}  # Testing runs only when the owner asks
        problem = row._owner_problem()
        if problem:
            row._pause(problem)
            return {'id': row.id, 'last_error': row._payload_failure(), 'stage': 'paused'}
        row.with_user(row.owner_id)._run_rule()
        return {'id': row.id, 'last_error': row._payload_failure(), 'stage': row._stage()}

    def _payload_failure(self):
        labels = dict(self._fields['failure_code']._description_selection(self.env))
        return labels.get(self.failure_code) or self.last_error or ''

    # ------------------------------------------------------------------ scheduled (date) rules

    def _due_domain(self, spec):
        """Records whose date is due: the date plus the offset (days) is today or earlier."""
        trigger = spec['trigger']
        field, offset = trigger['field'], trigger.get('offset', 0)
        if self.env[self.target_model]._fields[field].type == 'datetime':
            limit = fields.Datetime.now() - timedelta(days=offset)
        else:
            limit = fields.Date.context_today(self) - timedelta(days=offset)
        return [(field, '!=', False), (field, '<=', limit)]

    def _baseline_due(self, spec):
        """When a date rule starts running, the records already due are recorded as seen (not acted on), unless the
        rule also acts on them (at most 50): enabling a date rule never floods people with to-dos."""
        runner = self._runner()
        catalog = runner.env['jakh.designer.report']._field_catalog(self.target_model)
        domain = self._company_domain() + runner._condition_domain(catalog, spec['conditions'], spec['match']) + runner._due_domain(spec)
        records = runner._target_records().search(domain, limit=MAX_POPULATION, order='id')
        field = spec['trigger']['field']
        self.env['jakh.designer.automation.receipt'].flush_model()
        self.env.cr.execute('SELECT resource_id, token FROM jakh_designer_automation_receipt WHERE rule_id = %s AND resource_id = ANY(%s)',
                            [self.id, records.ids])
        seen = set(self.env.cr.fetchall())
        for row in records.read([field]) if records else []:
            token = 'date:' + self._signature(row[field])
            if (row['id'], token) not in seen:
                self._receipt(records.browse(row['id']), token, 'baseline', event='date')
        return len(records)

    def _signature(self, value):
        return hashlib.sha256(json.dumps(value, default=str, ensure_ascii=False).encode()).hexdigest()

    def _run_rule(self):
        """Scheduled work of a Testing or Live rule, as its owner. Event rules have nothing scheduled."""
        self.ensure_one()
        self.env.cr.execute('SELECT id FROM jakh_designer_automation WHERE id = %s FOR UPDATE SKIP LOCKED', [self.id])
        if not self.env.cr.fetchone(): return
        rule = self.sudo()
        rule.invalidate_recordset()
        runner = self._runner()
        try:
            spec = runner._validate(rule.target_model, rule.spec)
        except (AccessError, ValidationError):
            # For example a watched field or an editing role was taken away after going live.
            rule._pause('checks')
            return
        if spec['trigger']['kind'] != 'date':
            rule._update({'last_run': fields.Datetime.now()})
            return
        target = runner._target_records()
        catalog = runner.env['jakh.designer.report']._field_catalog(rule.target_model)
        domain = rule._company_domain() + runner._condition_domain(catalog, spec['conditions'], spec['match'])
        domain += runner._due_domain(spec)
        # The cap counts the rule's own population (its conditions and the due window), not the whole model.
        records = target.search(domain, limit=MAX_POPULATION + 1, order='id')
        if len(records) > MAX_POPULATION:
            rule._pause('population')
            return
        field = spec['trigger']['field']
        # One query for every earlier delivery of these records (not one or more per record).
        self.env['jakh.designer.automation.receipt'].flush_model()
        self.env.cr.execute('SELECT resource_id, token FROM jakh_designer_automation_receipt WHERE rule_id = %s AND resource_id = ANY(%s)',
                            [rule.id, records.ids])
        seen = set(self.env.cr.fetchall())
        values = {row['id']: row[field] for row in records.read([field])} if records else {}
        delivered = 0
        for record in records:
            token = 'date:' + rule._signature(values[record.id])
            if (record.id, token) in seen:
                continue
            outcome = rule._deliver(record, spec, 'date', token)
            delivered += outcome == 'done'
            if rule._stage() == 'paused':
                break
        rule._update({'last_run': fields.Datetime.now()})
        if delivered:
            self.env['jakh.audit.event'].sudo()._append(rule.company_id, 'automation.run', rule, {'delivered': delivered})

    # ------------------------------------------------------------------ actions

    def _mail_off(self):
        """The demonstration database sends no email: rules never queue any there."""
        return self.env['ir.config_parameter'].sudo().get_bool(DEMO_PARAMETER)

    def _people(self, record, target):
        """The people a to-do or task goes to (as the owner reads the record), and whether it fell back to the owner."""
        owner = self.owner_id
        if target['type'] == 'owner':
            return owner, False
        if target['type'] == 'field':
            users = record.mapped(target['field']).filtered(lambda user: user.active and not user.share)
        else:
            users = self.env['res.users'].search([('jakh_access_preset_id', '=', target['preset']), ('share', '=', False),
                                                  ('company_ids', 'in', self.company_id.ids)], order='name', limit=5)
        return (users, False) if users else (owner, True)

    def _deadline(self, days):
        return fields.Date.context_today(self) + timedelta(days=days)

    def _act(self, record, action, mail_off):
        """Carry out one action on ``record`` as the owner. Returns what happened, for the history."""
        kind = action['kind']
        if kind == 'todo':
            users, fallback = self._people(record, action.get('to', {'type': 'owner'}))
            # A to-do appears in the person's activities; no assignment email where outgoing email is off.
            context = {'mail_activity_quick_update': True} if mail_off else {}
            for user in users:
                record.with_context(**context).activity_schedule('mail.mail_activity_data_todo', user_id=user.id,
                    summary=action['summary'], note=action.get('note') or '', date_deadline=self._deadline(action.get('days', 0)))
            return {'kind': 'todo', 'people': users.mapped('name'), 'fallback': fallback, 'summary': action['summary']}
        if kind == 'note':
            notify = action.get('notify') and not mail_off
            if notify:
                record.message_post(body=action['body'], message_type='comment', subtype_xmlid='mail.mt_comment')
            else:
                record.message_post(body=action['body'], message_type='comment', subtype_xmlid='mail.mt_note')
            return {'kind': 'note', 'notified': bool(notify), 'mail_off': bool(action.get('notify') and mail_off)}
        if kind == 'email':
            template = self.env['mail.template'].browse(action['template'])
            if mail_off:
                return {'kind': 'email', 'sent': False, 'template': template.name}
            record.message_post_with_source(template, message_type='comment', subtype_xmlid='mail.mt_comment')
            return {'kind': 'email', 'sent': True, 'template': template.name}
        if kind == 'set':
            record.write({action['field']: action['value']})
            return {'kind': 'set', 'field': record._fields[action['field']]._description_string(self.env)}
        if kind == 'create':
            project = record if record._name == 'project.project' else record.project_id
            if not project:
                return {'kind': 'create', 'created': False}
            users, fallback = self._people(record, action.get('to', {'type': 'owner'}))
            task = self.env['project.task'].create({'name': action['name'], 'project_id': project.id,
                'user_ids': [(6, 0, users.ids)], 'date_deadline': self._deadline(action.get('days', 0))})
            return {'kind': 'create', 'created': True, 'task': task.display_name, 'people': users.mapped('name')}
        if kind == 'submit':
            waiting = record._jakh_approval.get('waiting') or ()
            if record.state in waiting or record._jakh_pending_request():
                return {'kind': 'submit', 'submitted': False}
            record.action_submit()
            return {'kind': 'submit', 'submitted': True}
        return {'kind': kind}

    def _deliver(self, record, spec, event, token, acting=None):
        """Run the rule's actions on one record as its owner, keep the delivery, and pause the rule on a refusal."""
        runner = self._runner()
        target = runner.env[self.target_model].browse(record.id)
        mail_off = self._mail_off()
        details = []
        try:
            with self.env.cr.savepoint():
                for action in spec['actions']:
                    if action['kind'] in ('warning', 'block'):
                        continue
                    details.append(runner._act(target, action, mail_off))
                self._receipt(record, token, 'done', details=details, event=event, actor=acting)
            return 'done'
        except (AccessError, ValidationError, UserError, MissingError) as error:
            reason = 'missing' if isinstance(error, MissingError) else 'access' if isinstance(error, AccessError) else 'workflow'
            # Store a safe category, not a business-value-bearing exception.
            self._receipt(record, token, 'blocked', details=[], event=event, actor=acting, reason=reason)
            self._pause('action')
            return 'blocked'

    def _receipt(self, record, token, status, signature=False, details=None, event=False, actor=None, reason=False):
        return super(JakhDesignerAutomationReceipt, self.env['jakh.designer.automation.receipt'].sudo()).create({
            'rule_id': self.id, 'resource_id': record.id, 'token': token, 'status': status,
            'signature': signature, 'company_id': self.company_id.id, 'details': details or [], 'event': event or False,
            'actor_id': actor.id if actor else False, 'reason': reason})

    # ------------------------------------------------------------------ events

    def _register_hook(self):
        """Wrap create of the record types a rule may watch (the supported forms and the published custom screens),
        outermost, like the engine's own automated actions do: a rule acts on a new record after the whole creation
        (its followers, its tracking, the record type's own checks). Saves are seen where every save ends (the base
        write below), so a status a document's own workflow writes is seen too. Nothing happens unless a Testing or
        Live rule watches the record type."""
        super()._register_hook()
        from .designer import TARGETS
        names = set(TARGETS)
        if 'jakh.designer.screen' in self.env:
            self.env.cr.execute('SELECT m.model FROM jakh_designer_screen s JOIN ir_model m ON m.id = s.model_id')
            names.update(row[0] for row in self.env.cr.fetchall())
        for name in sorted(names):
            ModelClass = self.env.registry.get(name)
            if ModelClass is None or ModelClass.__dict__.get('_jakh_automation_patched'):
                continue
            ModelClass.create = _event_create(ModelClass.create)
            ModelClass._jakh_automation_patched = True

    def _unregister_hook(self):
        for ModelClass in self.env.registry.values():
            if ModelClass.__dict__.get('_jakh_automation_patched'):
                for name in ('create', '_jakh_automation_patched'):
                    if name in ModelClass.__dict__:
                        delattr(ModelClass, name)
        super()._unregister_hook()


    @api.model
    @api.ormcache()
    def _jakh_event_models(self):
        """Record types with a Testing or Live rule (refreshed whenever a rule changes stage)."""
        self.flush_model(['target_model', 'stage', 'enabled'])
        self.env.cr.execute("""SELECT DISTINCT target_model FROM jakh_designer_automation
                               WHERE stage IN ('testing', 'live') OR (stage IS NULL AND enabled)""")
        return frozenset(row[0] for row in self.env.cr.fetchall())

    @api.model
    def _jakh_hooked(self, records):
        env = records.env
        return bool(records) and env.registry.ready and not env.context.get('jakh_automation_off') \
            and env.context.get('jakh_automation_depth', 0) <= MAX_DEPTH and records._name in self._jakh_event_models()

    def _event_rules(self, model, kinds):
        rules = self.sudo().search([('target_model', '=', model), '|', ('stage', 'in', ('testing', 'live')),
                                    '&', ('stage', '=', False), ('enabled', '=', True)])
        result = []
        for rule in rules:
            try:
                spec = rule._spec()
            except ValidationError:
                continue
            if spec['trigger']['kind'] in kinds:
                result.append((rule, spec))
        return result

    @api.model
    def _jakh_before(self, records, vals):
        """Values a save may change that a rule watches (read elevated only to compare them afterwards)."""
        names = set()
        for rule, spec in self._event_rules(records._name, ('save', 'status')):
            trigger = spec['trigger']
            if trigger['kind'] == 'status':
                names.add(rule._status_field())
            else:
                names.update(trigger.get('fields') or [])
        names = {name for name in names if name and name in vals and name in records._fields}
        if not names:
            return {}
        return {record.id: {name: record[name] for name in names} for record in records.sudo()}

    def _status_field(self):
        Model = self.env[self.target_model]
        field = Model._fields.get('state')
        if field and field.type == 'selection':
            return 'state'
        field = Model._fields.get('stage_id')
        return 'stage_id' if field and field.type == 'many2one' else False

    @api.model
    def _jakh_event(self, records, kind, before=None, vals=None, decision=None):
        """A record event: run the matching Testing or Live rules of this record type."""
        kinds = {'create': ('create',), 'write': ('save', 'status'), 'approval': ('approval',)}[kind]
        rules = self._event_rules(records._name, kinds)
        if not rules:
            return
        acting = self.env.user
        # Warnings and refusals are for a person saving, never for elevated system work.
        person = not self.env.su and acting._is_internal()
        running = set(self.env.context.get('jakh_automation_rule_ids') or [])
        for rule, spec in rules:
            if rule.id in running:
                continue  # a rule's own actions never start it again
            if rule._stage() == 'testing' and acting != rule.owner_id:
                continue  # Testing: only the owner's own saves start the rule
            trigger = spec['trigger']
            candidates = records.exists()
            if trigger['kind'] == 'save':
                watched = trigger.get('fields') or []
                if watched:
                    candidates = candidates.filtered(lambda record: any(
                        name in (before or {}).get(record.id, {}) and rule._signature_of(before[record.id][name]) != rule._signature_of(record.sudo()[name])
                        for name in watched))
            elif trigger['kind'] == 'status':
                name = rule._status_field()
                to = trigger.get('to')
                candidates = candidates.filtered(lambda record: name in (before or {}).get(record.id, {})
                    and rule._signature_of(before[record.id][name]) != rule._signature_of(record.sudo()[name])
                    and (to in (None, '', False) or rule._raw(record.sudo()[name]) == to))
            elif trigger['kind'] == 'approval' and trigger.get('decision') != decision:
                continue
            if not candidates:
                continue
            problem = rule._owner_problem()
            if problem:
                rule._pause(problem)
                continue
            rule._handle(candidates, spec, kind if kind != 'write' else trigger['kind'], acting, person)

    @staticmethod
    def _raw(value):
        return value.id if isinstance(value, models.BaseModel) else value

    def _signature_of(self, value):
        return self._signature(value.ids if isinstance(value, models.BaseModel) else value)

    def _handle(self, records, spec, event, acting, person):
        """Conditions (as the owner), then refusals and warnings for the person saving, then the owner's actions."""
        runner = self._runner()
        try:
            catalog = runner.env['jakh.designer.report']._field_catalog(self.target_model)
            domain = self._company_domain() + runner._condition_domain(catalog, spec['conditions'], spec['match'])
            target = runner._target_records()
            # Check interactive safeguards against the translation being saved.
            # Retain the owner's permissions and company scope for the search.
            if person and event in ('create', 'save') and any(
                    action['kind'] in ('warning', 'block') for action in spec['actions']):
                target = target.with_context(lang=records.env.lang or runner.env.lang)
            matched = target.search([('id', 'in', records.ids)] + domain)
        except (AccessError, ValidationError):
            self._pause('checks')
            return
        if not matched:
            return
        for action in spec['actions']:
            if action['kind'] == 'block' and person:
                raise UserError(action['message'])
        for action in spec['actions']:
            if action['kind'] == 'warning' and person:
                acting._bus_send('simple_notification', {'type': 'warning', 'title': self.name, 'message': action['message'], 'sticky': False})
        if not any(action['kind'] not in ('warning', 'block') for action in spec['actions']):
            return
        for record in matched:
            token = 'create:%d' % self.activation if event == 'create' else '%s:%d:%s' % (event, self.activation, uuid.uuid4().hex[:16])
            if event == 'create' and self.env['jakh.designer.automation.receipt'].sudo().search_count(
                    [('rule_id', '=', self.id), ('resource_id', '=', record.id), ('token', 'in', ('baseline:%d' % self.activation, token))]):
                continue
            if self._deliver(record, spec, event, token, acting) == 'blocked':
                break

    # ------------------------------------------------------------------ dry run and history

    @api.model
    def dry_run(self, rule_id, record_id):
        """What the rule would do on one chosen record, now. Nothing is changed and nobody is notified."""
        row = self._rule(rule_id)
        if type(record_id) is not int:
            raise ValidationError(self.env._('Choose a record.'))
        spec = self._validate(row.target_model, row.spec)
        runner = row._runner()
        target = runner._target_records()
        record = target.browse(record_id).exists()
        if not record:
            raise UserError(self.env._('Choose a record the rule can read.'))
        record.check_access('read')
        catalog = runner.env['jakh.designer.report']._field_catalog(row.target_model)
        company = bool(target.search_count([('id', '=', record.id)] + row._company_domain()))
        checks = []
        for item in spec['conditions']:
            passed = bool(target.search_count([('id', '=', record.id)] + runner._condition_domain(catalog, [item], 'all')))
            checks.append({'label': self._condition_label(catalog, item), 'passed': passed})
        matched = company and (not checks or (any if spec['match'] == 'any' else all)(item['passed'] for item in checks))
        due = True
        if spec['trigger']['kind'] == 'date':
            due = bool(target.search_count([('id', '=', record.id)] + runner._due_domain(spec)))
        actions = [runner._describe(record, action) for action in spec['actions']]
        return {'record': record.display_name, 'trigger': self._trigger_label(row.target_model, spec), 'company': company,
                'conditions': checks, 'matched': matched, 'due': due, 'actions': actions,
                'would_run': matched and due, 'stage': row._stage()}

    def _condition_label(self, catalog, item):
        operators = {'=': self.env._('equals'), '!=': self.env._('does not equal'), 'ilike': self.env._('contains'), '>': '>', '>=': '≥',
                     '<': '<', '<=': '≤', 'set': self.env._('has a value'), 'not_set': self.env._('has no value'),
                     'within_days': self.env._('is within the next … days'), 'days_ago': self.env._('is at least … days ago')}
        field = catalog.get(item['field'], {})
        value = item.get('label') or item['value']
        if field.get('type') == 'selection':
            value = dict(field.get('selection') or []).get(item['value'], item['value'])
        elif isinstance(value, bool):
            value = self.env._('Yes') if value else self.env._('No')
        text = '%s %s' % (field.get('string', item['field']), operators[item['operator']])
        return text if item['operator'] in ('set', 'not_set') else '%s %s' % (text, value)

    def _trigger_label(self, model, spec):
        trigger = spec['trigger']
        return {'create': self.env._('When a record is created'), 'save': self.env._('When a record is saved'),
                'status': self.env._('When its status changes'), 'approval': self.env._('When it is approved or rejected'),
                'date': self.env._('When a date is due')}[trigger['kind']]

    def _describe(self, record, action):
        """One action of a dry run: what would happen, and whether the owner's rights allow it now."""
        kind = action['kind']
        allowed, text = True, ''
        if kind == 'todo':
            users, fallback = self._people(record, action.get('to', {'type': 'owner'}))
            text = self.env._('A to-do "%(summary)s" for %(people)s, due %(date)s.', summary=action['summary'],
                              people=', '.join(users.mapped('name')), date=format_date(self.env, self._deadline(action.get('days', 0))))
            if fallback:
                text += ' ' + self.env._('Nobody is named on the record: it goes to the rule owner.')
            allowed = record.has_access('write')
        elif kind == 'note':
            text = self.env._('A message to followers: %s', action['body']) if action.get('notify') else self.env._('An internal note: %s', action['body'])
            if action.get('notify') and self._mail_off():
                text += ' ' + self.env._('Outgoing email is off on the demonstration database: it is posted as a note.')
        elif kind == 'email':
            template = self.env['mail.template'].browse(action['template'])
            text = self.env._('An email from the template "%s".', template.name)
            if self._mail_off():
                text += ' ' + self.env._('Outgoing email is off on the demonstration database: it is not sent.')
        elif kind == 'set':
            field = record._fields[action['field']]
            value = action['value']
            if field.type == 'many2one':
                value = self.env['res.users'].browse(value).name
            elif field.type == 'selection':
                value = dict(field._description_selection(self.env)).get(value, value)
            elif isinstance(value, bool):
                value = self.env._('Yes') if value else self.env._('No')
            text = self.env._('Set %(field)s to %(value)s.', field=field._description_string(self.env), value=value)
            allowed = record.has_access('write')
        elif kind == 'warning':
            text = self.env._('Show the person saving: %s', action['message'])
        elif kind == 'block':
            text = self.env._('Refuse the save with: %s', action['message'])
        elif kind == 'create':
            project = record if record._name == 'project.project' else record.project_id
            text = self.env._('A task "%(name)s" in %(project)s.', name=action['name'], project=project.display_name) if project \
                else self.env._('No task: the record has no project.')
            allowed = self.env['project.task'].has_access('create')
        elif kind == 'submit':
            waiting = record._jakh_approval.get('waiting') or ()
            if record.state in waiting or record._jakh_pending_request():
                text = self.env._('Already waiting for approval: nothing to submit.')
            else:
                text = self.env._('Submit it into its approval route (people still decide it).')
            allowed = record.has_access('write')
        return {'kind': kind, 'text': text, 'allowed': allowed}

    def _detail_text(self, detail):
        kind = detail.get('kind')
        if kind == 'todo':
            text = self.env._('To-do "%(summary)s" for %(people)s', summary=detail.get('summary', ''), people=', '.join(detail.get('people') or []))
            return text + (' ' + self.env._('(nobody named: the owner)') if detail.get('fallback') else '')
        if kind == 'note':
            if detail.get('mail_off'):
                return self.env._('Note posted (outgoing email is off: followers were not emailed)')
            return self.env._('Followers notified') if detail.get('notified') else self.env._('Internal note posted')
        if kind == 'email':
            return self.env._('Email "%s" sent', detail.get('template', '')) if detail.get('sent') else \
                self.env._('Email "%s" not sent: outgoing email is off', detail.get('template', ''))
        if kind == 'set':
            return self.env._('%s updated', detail.get('field', ''))
        if kind == 'create':
            return self.env._('Task "%s" created', detail.get('task', '')) if detail.get('created') else self.env._('No task: no project')
        if kind == 'submit':
            return self.env._('Submitted for approval') if detail.get('submitted') else self.env._('Already waiting for approval')
        return ''

    def _receipt_payload(self, receipt, record_names=None):
        statuses = dict(receipt._fields['status']._description_selection(self.env))
        reasons = dict(receipt._fields['reason']._description_selection(self.env))
        events = {'create': self.env._('Created'), 'save': self.env._('Saved'), 'status': self.env._('Status changed'),
                  'approval': self.env._('Approval decided'), 'date': self.env._('Date due')}
        text = '; '.join(filter(None, (self._detail_text(detail) for detail in receipt.details or [])))
        if receipt.status == 'blocked':
            text = reasons.get(receipt.reason) or self.env._('A record action was blocked by native permissions or workflow controls.')
        return {'record_id': receipt.resource_id, 'record': (record_names or {}).get(receipt.resource_id, ''),
                'status': receipt.status, 'status_label': statuses.get(receipt.status, receipt.status),
                'event': events.get(receipt.event, ''), 'text': text, 'rule': receipt.rule_id.name,
                'by': receipt.actor_id.name or '',
                'at': format_datetime(self.env, receipt.create_date, tz=self.env.user.tz or 'UTC')}

    @api.model
    def get_rule_history(self, rule_id):
        """The rule's run log: its deliveries (newest first) with what each did, and its stage changes."""
        row = self._rule(rule_id)
        receipts = self.env['jakh.designer.automation.receipt'].with_context(allowed_company_ids=self.env.user.company_ids.ids).search(
            [('rule_id', '=', row.id), ('status', '!=', 'baseline')], limit=100)
        Model = row._runner().env[row.target_model]
        readable = Model.browse(sorted(set(receipts.mapped('resource_id')))).exists()._filtered_access('read')
        names = {record.id: record.display_name for record in readable}
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', self._name), ('resource_id', '=', row.id),
                                                             ('operation', '=like', 'automation.%')], limit=50)
        stages = dict(self._fields['stage']._description_selection(self.env))
        labels = dict(self._fields['failure_code']._description_selection(self.env))
        log = []
        for event in events:
            details = json.loads(event.details or '{}')
            code = event.operation.split('.', 1)[1]
            if code == 'run':
                text = self.env._('%s records acted on', details.get('delivered', 0))
            else:
                text = stages.get(code, code) + ((' — ' + labels[details['reason']]) if details.get('reason') in labels else '')
            log.append({'at': format_datetime(self.env, event.create_date, tz=self.env.user.tz or 'UTC'), 'text': text,
                        'by': event.actor_id.name})
        return {'deliveries': [self._receipt_payload(item, names) for item in receipts], 'log': log}

    @api.model
    def get_record_history(self, model, res_id):
        """"Automation history" of one record, for anyone who may read it: what each rule did there."""
        if not isinstance(model, str) or model not in self.env or type(res_id) is not int:
            return []
        record = self.env[model].browse(res_id).exists()
        if not record or not self.env.user._is_internal():
            return []
        record.check_access('read')
        # Delivery records are read elevated for a record this person may read: rule names and what was done there.
        receipts = self.env['jakh.designer.automation.receipt'].sudo().search(
            [('rule_id.target_model', '=', model), ('resource_id', '=', res_id), ('status', 'in', ('done', 'blocked'))], limit=50)
        return [self._receipt_payload(receipt) for receipt in receipts]


class JakhDesignerAutomationReceipt(models.Model):
    _name = 'jakh.designer.automation.receipt'
    _description = 'JAKH Automation Delivery Audit'
    _order = 'id desc'
    rule_id = fields.Many2one('jakh.designer.automation', required=True, readonly=True, ondelete='restrict', index=True)
    resource_id = fields.Integer(required=True, readonly=True, index=True)
    token = fields.Char(required=True, readonly=True)
    signature = fields.Char(readonly=True)
    status = fields.Selection([('baseline', 'Baseline'), ('done', 'Done'), ('blocked', 'Blocked'), ('unchanged', 'Unchanged')], required=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    # R44: what happened (for the record's "Automation history" and the rule's run log).
    details = fields.Json(readonly=True)
    event = fields.Selection([('create', 'Created'), ('save', 'Saved'), ('status', 'Status changed'),
                              ('approval', 'Approval decided'), ('date', 'Date due')], readonly=True)
    actor_id = fields.Many2one('res.users', string='Started by', readonly=True)
    reason = fields.Selection(REASONS, readonly=True)
    _delivery_unique = models.Constraint('UNIQUE(rule_id, resource_id, token)', 'This trigger was already processed.')
    @api.model_create_multi
    def create(self, values): raise AccessError(self.env._('Automation history is controlled.'))
    def write(self, values): raise AccessError(self.env._('Automation history is immutable.'))
    def unlink(self): raise AccessError(self.env._('Automation history is immutable.'))



class Base(models.AbstractModel):
    """Saves for the automation rules, where every save ends (a document's own workflow often writes its status
    through super().write). Only record types with a Testing or Live rule; never while modules install or upgrade;
    actions start rules again at most one level deep."""
    _inherit = 'base'

    def write(self, vals):
        hooked = False
        if self and self._name != 'jakh.designer.automation.receipt' and 'jakh.designer.automation' in self.env.registry:
            Automation = self.env['jakh.designer.automation']
            hooked = Automation._jakh_hooked(self)
        before = Automation._jakh_before(self, vals) if hooked else None
        result = super().write(vals)
        if hooked:
            Automation._jakh_event(self, 'write', before=before, vals=vals)
        return result


class ApprovalEvents(models.AbstractModel):
    """"Approved or rejected" events: when a document's own approval or rejection completes (its status changes)."""
    _inherit = 'jakh.approval.mixin'

    def _jakh_decision_event(self, method, decision):
        states = {record.id: record.state for record in self}
        result = method()
        Automation = self.env['jakh.designer.automation']
        if Automation._jakh_hooked(self):
            changed = self.exists().filtered(lambda record: record.state != states.get(record.id))
            if changed:
                Automation._jakh_event(changed, 'approval', decision=decision)
        return result

    def action_approve(self):
        return self._jakh_decision_event(super().action_approve, 'approved')

    def action_reject(self):
        return self._jakh_decision_event(super().action_reject, 'rejected')
