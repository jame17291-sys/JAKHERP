"""Approval engine (30 October 2026): rules by document type, amount band and project, with
sequential steps, separation of duties, delegation, notifications and one approval inbox.

Documents opt in through ``jakh.approval.mixin`` and a ``_jakh_approval`` specification. The
engine adds steps in front of a document's own approval; it never replaces it: the final step
runs the document's own ``action_approve``, so its role checks, budget checks and postings
still apply. A document with no matching rule keeps its existing approval unchanged.

Step conditions (1 November 2026, plan E4; critique 7, 8, 9, 13 and 66). A step may name a condition
its document offers (``_jakh_approval_conditions``); it then runs only when the document says it applies
(``_jakh_approval_step_applies``), checked when the route reaches the step, so a step after sourcing sees
what sourcing chose. A skipped step is written to the approval history. Conditions are the only addition:
there are no document roles, and steps without a condition run as before. Three rules keep routes safe:
- A step nobody may decide (everyone it names submitted or raised the document, decided an earlier step, or
  left) is never skipped: it waits for a Construction Director, who decides it instead. Where every Director
  decided an earlier step (a company with one Director), they decide it too; where nobody but the people who
  submitted or raised the document is left, reaching the step is refused with the reason, never left waiting.
- Separation of duties excludes the submitter and the people a document names as raising it
  (``_jakh_approval_originators``, none by default), so a requester never approves what someone else submitted.
- A route never approves at once: the rule's last step runs, whatever its condition, while nobody other
  than the submitter has approved, or when the person who approved last may not approve the document itself.
- The final decision runs the document's own approval, so whoever makes it must hold the document's own
  approval rights (checked then, as conditional steps can end a route early).
"""
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


def _models_with_approval(env, rules_only=False):
    names = (name for name, model in env.registry.items() if getattr(model, '_jakh_approval', None)
             and not (rules_only and model._jakh_approval.get('rules') is False))
    return sorted(names, key=lambda name: env[name]._jakh_approval.get('sequence', 100))


class ApprovalRule(models.Model):
    _name = 'jakh.approval.rule'
    _description = 'Approval rule'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer(default=10, help='Rules are tried in this order; the first rule that matches a document applies.')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    document_model = fields.Selection('_selection_document_model', string='Document', required=True, tracking=True)
    project_ids = fields.Many2many('project.project', string='Only for projects', check_company=True,
                                   help='Empty: every project.')
    amount_min = fields.Monetary(string='From amount', help='Applies to documents of at least this amount (company currency). Zero: no lower limit.')
    amount_max = fields.Monetary(string='Up to amount', help='Applies to documents up to this amount. Zero: no upper limit.')
    separate_submitter = fields.Boolean(string='Submitter cannot approve', default=True, tracking=True,
                                        help='The person who submitted a document cannot approve any of its steps, '
                                             'and nobody approves two steps of the same document.')
    step_ids = fields.One2many('jakh.approval.step', 'rule_id', string='Steps', copy=True)
    note = fields.Text(translate=True)

    @api.model
    def _selection_document_model(self):
        return [(name, self.env[name]._jakh_approval_label()) for name in _models_with_approval(self.env, rules_only=True)]

    @api.constrains('amount_min', 'amount_max')
    def _check_amounts(self):
        for rule in self:
            if rule.amount_min < 0 or rule.amount_max < 0 or (rule.amount_max and rule.amount_max < rule.amount_min):
                raise ValidationError(self.env._('The amount band of an approval rule must run from a lower to a higher amount.'))

    @api.constrains('step_ids', 'document_model', 'active')
    def _check_final_step(self):
        """The last step runs the document's own approval, so its approvers must hold the
        document's own approval rights. Earlier steps may be anyone."""
        for rule in self.filtered('active'):
            if not rule.step_ids:
                raise ValidationError(self.env._('An approval rule needs at least one step.'))
            spec = self.env[rule.document_model]._jakh_approval
            allowed = self.env['res.groups'].union(*(self.env.ref(xmlid) for xmlid in spec['groups']))
            last = rule.step_ids.sorted()[-1]
            if last.approver_kind == 'group':
                if not (last.group_id | last.group_id.all_implied_ids) & allowed:
                    raise ValidationError(self.env._('The last step of “%s” must be approved by a group that may approve this document: %s.',
                                                     rule.name, ', '.join(allowed.mapped('name'))))
            elif last.approver_kind == 'users':
                for user in last.user_ids:
                    if not set(user.all_group_ids.ids) & set(allowed.ids):
                        raise ValidationError(self.env._('%s cannot be in the last step of “%s”: they may not approve this document.',
                                                         user.name, rule.name))
            else:
                raise ValidationError(self.env._('The last step of “%s” must name a group or people, not the project manager.', rule.name))

    def _matches(self, record):
        self.ensure_one()
        amount = record._jakh_approval_amount()
        project = record._jakh_approval_project()
        return ((not self.project_ids or project in self.project_ids)
                and (not self.amount_min or amount >= self.amount_min)
                and (not self.amount_max or amount <= self.amount_max))

    @api.model
    def _jakh_rule_for(self, record):
        rules = self.sudo().search([('document_model', '=', record._name), ('company_id', '=', record._jakh_approval_company().id)])
        return next((rule for rule in rules if rule._matches(record)), self.browse())

    @api.model
    def action_load_recommended(self):
        """Create the recommended rules for the current company (once per document)."""
        if not self.env.user.has_group('jakh_core.group_manager') and not self.env.is_system():
            raise AccessError(self.env._('Only managers can set up approval rules.'))
        created = self.browse()
        for name, rules in self._jakh_recommended_rules().items():
            if name not in self.env or self.with_context(active_test=False).search_count([('document_model', '=', name), ('company_id', '=', self.env.company.id)]):
                continue
            for values in rules:
                created |= self.create({**values, 'document_model': name, 'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'name': self.env._('Approval rules'),
                'domain': [('company_id', '=', self.env.company.id)]}

    @api.model
    def _jakh_recommended_rules(self):
        _ = self.env._
        group = lambda xmlid: self.env.ref(xmlid).id

        def step(name, xmlid, days=2, condition=False):
            return Command.create({'name': name, 'approver_kind': 'group', 'group_id': group(xmlid), 'due_days': days,
                                   'condition_code': condition})
        manager, finance = 'jakh_core.group_manager', 'jakh_core.group_finance'
        project_manager, commercial = 'jakh_core.group_project_manager', 'jakh_core.group_commercial'
        # A requisition raised for an approved equipment or tool request skips the project manager, who approved
        # the need there; Finance approves its price (critique 12). Others route as before. The conditions are
        # offered by jakh_operations, which binds requisitions; without it a rule would name an unknown one.
        direct, from_request = (('requisition_direct', 'requisition_from_request')
                                if dict(self.env['jakh.approval.step']._selection_condition_code()).get('requisition_direct')
                                else (False, False))
        small = [step(_('Project manager'), project_manager, condition=direct)]
        if from_request:
            small.append(step(_('Finance approval'), finance, condition=from_request))
        return {
            'jakh.purchase.request': [
                {'name': _('Requisitions up to 50,000'), 'sequence': 10, 'amount_max': 50000, 'step_ids': small},
                {'name': _('Requisitions over 50,000'), 'sequence': 20, 'amount_min': 50000.01,
                 'step_ids': [step(_('Project manager review'), project_manager, condition=direct), step(_('Finance approval'), finance)]},
            ],
            'jakh.project.variation': [{'name': _('Variations'), 'step_ids': [step(_('Commercial review'), commercial), step(_('Management approval'), manager)]}],
            'jakh.project.budget.revision': [{'name': _('Budget revisions'), 'step_ids': [step(_('Project manager review'), project_manager), step(_('Finance approval'), finance)]}],
            'jakh.project.forecast': [{'name': _('Cost forecasts'), 'step_ids': [step(_('Finance approval'), finance)]}],
            'jakh.subcontract.payment.certificate': [{'name': _('Supplier certificates'), 'step_ids': [step(_('Commercial review'), commercial), step(_('Finance approval'), finance)]}],
            'jakh.contract.cash.document': [{'name': _('Advances and retention releases'), 'step_ids': [step(_('Finance approval'), finance)]}],
            'jakh.project.final.account': [{'name': _('Final accounts'), 'step_ids': [step(_('Commercial review'), commercial), step(_('Management approval'), manager)]}],
        }


class ApprovalStep(models.Model):
    _name = 'jakh.approval.step'
    _description = 'Approval step'
    _order = 'sequence, id'

    rule_id = fields.Many2one('jakh.approval.rule', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, translate=True)
    approver_kind = fields.Selection([('group', 'Anyone in a group'), ('users', 'Named people'), ('project_manager', "The project's manager")],
                                     string='Approved by', required=True, default='group')
    group_id = fields.Many2one('res.groups', string='Group')
    user_ids = fields.Many2many('res.users', string='People', domain=[('share', '=', False)])
    require_all = fields.Boolean(string='Everyone must approve', help='Named people only: every person listed must approve. Otherwise one approval is enough.')
    due_days = fields.Integer(string='Days to decide', default=2, help='Reminders go to the approvers when a step waits longer than this.')
    condition_code = fields.Selection('_selection_condition_code', string='Only when',
                                      help='Empty: the step always runs. Otherwise it runs only when the document meets the condition, '
                                           'checked when the route reaches the step; a skipped step is written to the approval history. '
                                           'The last step still runs while nobody but the submitter has approved.')

    @api.model
    def _selection_condition_code(self):
        conditions = {}
        for name in _models_with_approval(self.env, rules_only=True):
            for code, label in self.env[name]._jakh_approval_conditions():
                conditions.setdefault(code, label)
        return list(conditions.items())

    @api.constrains('approver_kind', 'group_id', 'user_ids')
    def _check_approvers(self):
        for step in self:
            if step.approver_kind == 'group' and not step.group_id:
                raise ValidationError(self.env._('Choose the group that approves step “%s”.', step.name))
            if step.approver_kind == 'users' and not step.user_ids:
                raise ValidationError(self.env._('Choose the people who approve step “%s”.', step.name))

    @api.constrains('condition_code', 'rule_id')
    def _check_condition(self):
        for step in self.filtered('condition_code'):
            offered = dict(self.env[step.rule_id.document_model]._jakh_approval_conditions())
            if step.condition_code not in offered:
                raise ValidationError(self.env._('Step “%s” has a condition its document does not offer.', step.name))

    def _applies(self, record):
        """Whether this step runs for ``record`` now: always without a condition."""
        self.ensure_one()
        return not self.condition_code or bool(record._jakh_approval_step_applies(self.condition_code))

    def _approvers(self, record):
        self.ensure_one()
        if self.approver_kind == 'group':
            users = self.group_id.sudo().all_user_ids
        elif self.approver_kind == 'users':
            users = self.user_ids.sudo()
        else:
            users = record._jakh_approval_project().sudo().user_id
        company = record._jakh_approval_company()
        return users.filtered(lambda user: user.active and not user.share and company in user.company_ids)


class ApprovalDelegation(models.Model):
    _name = 'jakh.approval.delegation'
    _description = 'Approval delegation'
    _order = 'date_from desc, id desc'

    user_id = fields.Many2one('res.users', string='Away', required=True, default=lambda self: self.env.user, domain=[('share', '=', False)])
    delegate_id = fields.Many2one('res.users', string='Approves instead', required=True, domain=[('share', '=', False)])
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True)
    note = fields.Char()
    active = fields.Boolean(default=True)

    @api.constrains('user_id', 'delegate_id', 'date_from', 'date_to')
    def _check_dates(self):
        for row in self:
            if row.user_id == row.delegate_id:
                raise ValidationError(self.env._('Delegate approvals to someone else.'))
            if row.date_to < row.date_from:
                raise ValidationError(self.env._('A delegation must end on or after its first day.'))

    @api.model
    def _delegates(self, users, day=None):
        """{delegate: away user} for delegations active on ``day``. One hop only."""
        day = day or fields.Date.context_today(self)
        rows = self.sudo().search([('user_id', 'in', users.ids), ('date_from', '<=', day), ('date_to', '>=', day)])
        return {row.delegate_id: row.user_id for row in rows if row.delegate_id.active}


class ApprovalRequest(models.Model):
    _name = 'jakh.approval.request'
    _description = 'Approval request'
    _order = 'submitted_at desc, id desc'

    name = fields.Char(required=True)
    res_model = fields.Char(required=True, index=True)
    res_id = fields.Many2oneReference(model_field='res_model', required=True, index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    project_id = fields.Many2one('project.project')
    currency_id = fields.Many2one(related='company_id.currency_id')
    amount = fields.Monetary()
    rule_id = fields.Many2one('jakh.approval.rule', required=True, ondelete='restrict')
    step_id = fields.Many2one('jakh.approval.step', string='Current step', ondelete='restrict')
    step_deadline = fields.Date()
    state = fields.Selection([('pending', 'Waiting'), ('approved', 'Approved'), ('rejected', 'Rejected'),
                              ('returned', 'Returned for revision'), ('cancelled', 'Cancelled')], default='pending', required=True, index=True)
    submitted_by_id = fields.Many2one('res.users', required=True)
    submitted_at = fields.Datetime(required=True, default=fields.Datetime.now)
    decision_ids = fields.One2many('jakh.approval.decision', 'request_id')
    activity_ids = fields.Many2many('mail.activity', string='Approver activities')

    def _record(self):
        self.ensure_one()
        return self.env[self.res_model].browse(self.res_id).exists()

    def _separated(self):
        """Who never decides a step of this document: its submitter and the people it names as raising it."""
        self.ensure_one()
        if not self.rule_id.separate_submitter:
            return self.env['res.users']
        return self.submitted_by_id | self._record()._jakh_approval_originators()

    def _earlier_deciders(self):
        """Who decided another step of this route: nobody decides two steps."""
        self.ensure_one()
        if not self.rule_id.separate_submitter:
            return self.env['res.users']
        return self.decision_ids.filtered(lambda d: d.step_id != self.step_id and d.decision != 'skipped').mapped('user_id')

    def _step_candidates(self):
        """The people the current step names, less those separation of duties excludes."""
        self.ensure_one()
        return self.step_id._approvers(self._record()) - self._separated() - self._earlier_deciders()

    def _escalation_users(self):
        """Construction Directors who decide a step nobody else may decide (critique 7), less those separation
        of duties excludes. A step is never skipped for want of an approver: when every Director left decided an
        earlier step (a company with one Director), they decide this one too, rather than nobody."""
        self.ensure_one()
        company = self._record()._jakh_approval_company()
        users = self.env.ref('jakh_core.group_manager').sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and company in user.company_ids) - self._separated()
        return (users - self._earlier_deciders()) or users

    def _step_escalated(self):
        """Whether the current step waits for a Construction Director because nobody it names may decide it."""
        self.ensure_one()
        return bool(self.state == 'pending' and self.step_id and not self._step_candidates())

    def _current_approvers(self):
        """{user: on behalf of (or empty)} who may decide the current step."""
        self.ensure_one()
        if self.state != 'pending' or not self.step_id:
            return {}
        users = self._step_candidates()
        if not users:
            # Escalated: one Director decides the step, whatever it asked for.
            users = self._escalation_users()
        elif self.step_id.require_all:
            users -= self.decision_ids.filtered(lambda d: d.step_id == self.step_id and d.decision == 'approved').mapped('acting_for_id')
        approvers = {user: self.env['res.users'] for user in users}
        for delegate, away in self.env['jakh.approval.delegation']._delegates(users).items():
            if delegate not in approvers and delegate not in self._separated():
                approvers[delegate] = away
        return approvers

    def _notify(self):
        """An activity for each approver of the current step; earlier ones are closed."""
        for request in self.sudo():
            record = request._record()
            if not record or 'activity_ids' not in record._fields:
                continue
            request.activity_ids.exists().unlink()
            if request.state != 'pending':
                continue
            activity_type = self.env.ref('mail.mail_activity_data_todo')
            activities = self.env['mail.activity']
            for user in request._current_approvers():
                activities |= record.activity_schedule(
                    activity_type_id=activity_type.id, user_id=user.id, date_deadline=request.step_deadline,
                    summary=self.env._('Approve: %s', request.step_id.name),
                    note=self.env._('%(document)s waits for your decision (%(step)s). Open My Approvals to approve, return or reject it.',
                                    document=request.name, step=request.step_id.name))
            request.activity_ids = [Command.set(activities.ids)]

    def _step_waiting(self):
        """Whether the current step still waits after an approval: everyone it names must approve and some
        have not. A step escalated to the Directors needs one decision."""
        self.ensure_one()
        if not self.step_id.require_all:
            return False
        candidates = self._step_candidates()
        approved = self.decision_ids.filtered(lambda d: d.step_id == self.step_id and d.decision == 'approved').mapped('acting_for_id')
        return bool(candidates - approved)

    def _next_step(self, after=None):
        """The next step that runs after ``after`` (from the first when empty), with the steps skipped on
        the way. Conditions are checked now, when the route reaches the step (critique 13). The last step
        is never skipped while nobody but the submitter has approved (critique 8), nor when the person who
        approved last may not approve the document itself (critique 9)."""
        self.ensure_one()
        record = self._record()
        steps = self.rule_id.step_ids.sorted()
        last = steps[-1:]
        if after:
            steps = steps.filtered(lambda s: (s.sequence, s.id) > (after.sequence, after.id))
        approvals = self.decision_ids.filtered(lambda d: d.decision == 'approved' and d.user_id != self.submitted_by_id)
        skipped = self.env['jakh.approval.step']
        for step in steps:
            if step._applies(record):
                return step, skipped
            if step == last and (not approvals or not record._jakh_approval_holds_rights(approvals[-1].user_id)):
                return step, skipped
            skipped |= step
        return self.env['jakh.approval.step'], skipped

    def _log_skipped(self, skipped):
        """Write the steps a condition skipped to the approval history and the document's chatter."""
        self.ensure_one()
        if not skipped:
            return
        record = self._record()
        labels = dict(self.env['jakh.approval.step']._fields['condition_code']._description_selection(self.env))
        for row in skipped:
            self.decision_ids.create({
                'request_id': self.id, 'step_id': row.id, 'step_name': row.name, 'user_id': self.env.user.id,
                'acting_for_id': self.env.user.id, 'decision': 'skipped',
                'comment': self.env._('Not needed: “%s” does not apply.', labels.get(row.condition_code, row.condition_code))})
        if hasattr(record, 'message_post'):
            record.sudo().message_post(body=self.env._('Approval steps not needed: %s.', ', '.join(skipped.mapped('name'))))

    def _go_to(self, step, skipped):
        """Record the skipped steps, then wait at ``step``: refused when nobody may decide it, so a document never
        waits for nobody (a company whose only Director raised a request that needs a Director, for instance)."""
        self.ensure_one()
        self._log_skipped(skipped)
        self.write({'step_id': step.id, 'step_deadline': fields.Date.context_today(self) + timedelta(days=step.due_days or 0)})
        if not self._current_approvers():
            raise UserError(self.env._('Nobody can decide “%(step)s” of %(document)s: the people it names and the Construction Directors '
                                       'who would stand in submitted or raised it, or there are none. Have someone else submit it, or '
                                       'change the approval rule.', step=step.name, document=self._record().display_name))

    def _advance(self):
        """Move to the next step, or finish. Returns True when the request is fully approved."""
        self.ensure_one()
        if self._step_waiting():
            return False
        nxt, skipped = self._next_step(self.step_id)
        if nxt:
            self._go_to(nxt, skipped)
            self._notify()
            return False
        # The final decision runs the document's own approval as its decider (critique 9).
        record = self._record()
        if not record._jakh_approval_holds_rights(self.env.user):
            raise AccessError(self.env._('%(user)s cannot give the final approval of %(document)s: it runs the document\'s own '
                                         'approval, which they may not give.', user=self.env.user.name, document=record.display_name))
        self._log_skipped(skipped)
        self.write({'state': 'approved', 'step_id': False})
        self._notify()
        return True

    @api.model
    def _cron_remind(self):
        today = fields.Date.context_today(self)
        for request in self.sudo().search([('state', '=', 'pending'), ('step_deadline', '<', today)]):
            record = request._record()
            if record and hasattr(record, 'message_post'):
                names = ', '.join(user.name for user in request._current_approvers())
                record.message_post(body=self.env._('Reminder: “%(step)s” has waited since %(date)s for %(people)s.',
                                                    step=request.step_id.name, date=request.step_deadline, people=names or '-'))
            request.step_deadline = today + timedelta(days=1)
            request._notify()


class ApprovalDecision(models.Model):
    _name = 'jakh.approval.decision'
    _description = 'Approval decision'
    _order = 'decided_at, id'

    request_id = fields.Many2one('jakh.approval.request', required=True, ondelete='cascade', index=True)
    step_id = fields.Many2one('jakh.approval.step', ondelete='set null')
    step_name = fields.Char()
    user_id = fields.Many2one('res.users', string='Decided by', required=True)
    acting_for_id = fields.Many2one('res.users', string='Counts as', required=True,
                                    help='The approver the decision counts for; differs from the person when they acted as a delegate.')
    decision = fields.Selection([('approved', 'Approved'), ('rejected', 'Rejected'), ('returned', 'Returned for revision'),
                                 ('skipped', 'Not needed')], required=True)
    comment = fields.Text()
    decided_at = fields.Datetime(required=True, default=fields.Datetime.now)


class ApprovalMixin(models.AbstractModel):
    """Opt-in for documents: bindings set ``_jakh_approval`` = {'groups': approver group XML IDs of
    the document's own approval, 'waiting': states that wait for approval, 'amount': field or None,
    'project': field path or None, 'reject': whether the document has a reject action,
    'return': method that sends it back to draft or None, 'sequence': order in rule choices,
    'rules': False when the document keeps its own route and is only listed in My Approvals}."""
    _name = 'jakh.approval.mixin'
    _description = 'Document approved through JAKH approval rules'
    _jakh_approval = None

    def _jakh_approval_label(self):
        _ = self.env._
        labels = {
            'jakh.purchase.request': _('Requisition'), 'jakh.project.variation': _('Variation'),
            'jakh.project.budget.revision': _('Budget revision'), 'jakh.project.forecast': _('Cost forecast'),
            'jakh.project.cash.forecast': _('Cash forecast'), 'jakh.material.request': _('Material request'),
            'jakh.material.return': _('Material return'), 'jakh.contract.boq.revision': _('BOQ revision'),
            'jakh.boq.location.budget': _('Building budget'), 'jakh.payment.certificate': _('Payment certificate'),
            'jakh.contract.cash.document': _('Advance or retention release'), 'jakh.project.final.account': _('Final account'),
            'jakh.subcontract.service.entry': _('Subcontract work entry'), 'jakh.subcontract.amendment': _('Subcontract amendment'),
            'jakh.subcontract.service.reversal': _('Subcontract correction'), 'jakh.subcontract.payment.certificate': _('Supplier certificate'),
            'jakh.subcontract.cash.document': _('Supplier advance or release'), 'jakh.estimate': _('Tender study'),
        }
        return labels.get(self._name) or self.env['ir.model']._get(self._name).name

    def _jakh_approval_conditions(self):
        """(code, label) of the conditions this document offers approval steps. None by default."""
        return []

    def _jakh_approval_step_applies(self, code):
        """Whether a step with condition ``code`` runs for this document now. Documents that offer
        conditions override this; every step runs by default."""
        return True

    def _jakh_approval_originators(self):
        """The people who raised this document, when someone else may submit it: separation of duties keeps them
        from deciding its steps, as it does the submitter. Nobody by default."""
        return self.env['res.users']

    def _jakh_approval_holds_rights(self, user):
        """Whether ``user`` holds this document's own approval rights."""
        return any(user.has_group(xmlid) for xmlid in self._jakh_approval['groups'])

    def _jakh_approval_amount(self):
        """The amount rules compare with, in company currency. Bindings whose ``amount`` is True
        override this method."""
        self.ensure_one()
        field = self._jakh_approval.get('amount')
        return abs(self.sudo()[field]) if isinstance(field, str) else 0.0

    def _jakh_approval_project(self):
        self.ensure_one()
        path = self._jakh_approval.get('project')
        return self.sudo().mapped(path)[:1] if path else self.env['project.project']

    def _jakh_approval_company(self):
        self.ensure_one()
        return self.sudo().company_id if 'company_id' in self._fields and self.sudo().company_id else self.env.company

    def _jakh_pending_request(self):
        self.ensure_one()
        return self.env['jakh.approval.request'].sudo().search(
            [('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', 'pending')], limit=1)

    def _jakh_start_approval(self):
        Request = self.env['jakh.approval.request'].sudo()
        for record in self:
            Request.search([('res_model', '=', record._name), ('res_id', '=', record.id), ('state', '=', 'pending')]).write({'state': 'cancelled'})
            if record._jakh_approval.get('rules') is False:
                continue
            rule = self.env['jakh.approval.rule']._jakh_rule_for(record)
            if not rule or not rule.step_ids:
                continue
            request = Request.create({
                'name': record.display_name, 'res_model': record._name, 'res_id': record.id,
                'company_id': record._jakh_approval_company().id, 'project_id': record._jakh_approval_project().id,
                'amount': record._jakh_approval_amount(), 'rule_id': rule.id, 'submitted_by_id': self.env.user.id,
            })
            labels = dict(self.env['jakh.approval.step']._fields['condition_code']._description_selection(self.env))
            route = ' → '.join(step.name + (' (%s)' % labels.get(step.condition_code, step.condition_code) if step.condition_code else '')
                               for step in rule.step_ids.sorted())
            if hasattr(record, 'message_post'):
                record.message_post(body=self.env._('Submitted for approval under “%(rule)s”: %(route)s.', rule=rule.name, route=route))
            # Conditions are checked as the route reaches each step; with no approval yet, a step always waits.
            first, skipped = request._next_step()
            request._go_to(first, skipped)
            request._notify()

    def _jakh_decide(self, decision, comment=False):
        """Record the current user's decision on the pending request. Returns the request."""
        self.ensure_one()
        request = self._jakh_pending_request()
        approvers = request._current_approvers()
        user = self.env.user
        if user not in approvers:
            if request.rule_id.separate_submitter and user == request.submitted_by_id:
                raise AccessError(self.env._('You submitted %s, so someone else must decide it.', self.display_name))
            if user in request._separated():
                raise AccessError(self.env._('You raised %s, so someone else must decide it.', self.display_name))
            names = ', '.join(sorted(approver.name for approver in approvers)) or self.env._('nobody yet')
            raise AccessError(self.env._('Step “%(step)s” of %(document)s is decided by %(people)s.',
                                         step=request.step_id.name, document=self.display_name, people=names))
        request.decision_ids.create({
            'request_id': request.id, 'step_id': request.step_id.id, 'step_name': request.step_id.name, 'user_id': user.id,
            'acting_for_id': (approvers[user] or user).id, 'decision': decision, 'comment': comment,
        })
        on_behalf = approvers[user]
        label = dict(self.env['jakh.approval.decision']._fields['decision']._description_selection(self.env))[decision]
        if hasattr(self, 'message_post'):
            body = self.env._('%(decision)s at step “%(step)s” by %(user)s', decision=label, step=request.step_id.name, user=user.name)
            if on_behalf:
                body += ' ' + self.env._('(on behalf of %s)', on_behalf.name)
            # Approvers may only read the document; the note is the engine's, authored by the approver.
            self.sudo().message_post(body=body + (': ' + comment if comment else '.'), author_id=user.partner_id.id)
        return request

    # History (18 November 2026, owner: "I don't see any history on who created it, when ..."). Submitting,
    # approving, rejecting, returning and cancelling always leave a chatter entry with the person and the time,
    # whether or not an approval rule matched: the engine's own note when a rule routes the document, the status
    # tracking when the status changes and is tracked, otherwise a short note. The approval itself is unchanged.
    def _jakh_states(self):
        return {record.id: record.state for record in self}

    def _jakh_history_note(self, before, action, noted=()):
        """After ``action`` (submit, approve, reject, return, cancel): a note naming who did it, for each record whose
        status changed when the engine did not already write about it (``noted``) and the tracking does not log it:
        status not tracked, tracking switched off in the context, or a record created in this same transaction (the
        engine tracks a new record's changes only from its next transaction). An action that changed nothing writes
        nothing."""
        if 'message_ids' not in self._fields:
            return
        tracked = 'state' in self._track_get_fields() and not self._track_disabled()
        now = self.env.cr.now()
        user = self.env.user
        _ = self.env._
        bodies = {'submit': _('Submitted by %s.', user.name), 'approve': _('Approved by %s.', user.name),
                  'reject': _('Rejected by %s.', user.name), 'return': _('Returned for revision by %s.', user.name),
                  'cancel': _('Cancelled by %s.', user.name)}
        for record in self.exists():
            if record.id in noted or record.state == before.get(record.id) or (tracked and record.create_date != now):
                continue
            # The person may only read the document (approvers); the note is the engine's, authored by them.
            record.sudo().message_post(body=bodies[action], author_id=user.partner_id.id)

    # Engine wrappers around the document's own buttons.
    def action_submit(self):
        before = self._jakh_states()
        result = super().action_submit()
        self.filtered(lambda r: r.state in self._jakh_approval['waiting'])._jakh_start_approval()
        routed = {record.id for record in self.exists() if record._jakh_pending_request()}
        self._jakh_history_note(before, 'submit', routed)
        return result

    def action_approve(self):
        before = self._jakh_states()
        final = self.browse()
        decided = set()
        for record in self:
            request = record._jakh_pending_request()
            if not request:
                final |= record
                continue
            record._jakh_decide('approved')
            decided.add(record.id)
            if request._advance():
                final |= record
        result = super(ApprovalMixin, final).action_approve() if final else True
        self._jakh_history_note(before, 'approve', decided)
        return result

    def action_reject(self):
        if not self._jakh_approval.get('reject'):
            raise UserError(self.env._('%s cannot be rejected here; cancel it or return it for revision.', self._jakh_approval_label()))
        before = self._jakh_states()
        decided = set()
        for record in self:
            request = record._jakh_pending_request()
            if request:
                record._jakh_decide('rejected')
                decided.add(record.id)
                request.write({'state': 'rejected', 'step_id': False})
                request._notify()
        result = super().action_reject()
        self._jakh_history_note(before, 'reject', decided)
        return result

    def action_jakh_return(self, comment=False):
        """Send the document back to its author for changes (not a rejection)."""
        method = self._jakh_approval.get('return')
        if not method:
            raise UserError(self.env._('%s cannot be returned for revision; reject it instead.', self._jakh_approval_label()))
        before = self._jakh_states()
        decided = set()
        for record in self:
            request = record._jakh_pending_request()
            if request:
                record._jakh_decide('returned', comment)
                decided.add(record.id)
                request.write({'state': 'returned', 'step_id': False})
                request._notify()
        result = getattr(self, method)()
        self._jakh_history_note(before, 'return', decided)
        return result

    def action_cancel(self):
        """The document's own cancellation, with its history entry. Documents without a cancel action have none."""
        cancel = getattr(super(), 'action_cancel', None)
        if cancel is None:
            raise AttributeError("'%s' has no action_cancel" % self._name)
        before = self._jakh_states()
        result = cancel()
        self._jakh_history_note(before, 'cancel')
        return result


class ApprovalInbox(models.AbstractModel):
    _name = 'jakh.approval.inbox'
    _description = 'My approvals'

    @api.model
    def get_inbox(self, limit=200):
        """Documents waiting for the current user's decision, and the user's own submissions."""
        user = self.env.user
        waiting, mine = [], []
        Request = self.env['jakh.approval.request'].sudo()
        engine = Request.search([('state', '=', 'pending')], limit=1000)
        engine_keys = set()
        for request in engine:
            engine_keys.add((request.res_model, request.res_id))
            approvers = request._current_approvers()
            if user in approvers:
                record = self.env[request.res_model].browse(request.res_id).exists()
                if record and record.has_access('read'):
                    waiting.append(self._row(record, request, on_behalf=approvers[user]))
            elif request.submitted_by_id == user:
                record = self.env[request.res_model].browse(request.res_id).exists()
                if record:
                    names = ', '.join(sorted(a.name for a in approvers))
                    mine.append({**self._row(record, request), 'waiting_for': names})
        # Documents without an approval rule keep their own approval: listed for users who may approve them.
        for name in _models_with_approval(self.env):
            Model = self.env[name]
            spec = Model._jakh_approval
            if not Model.has_access('read') or not any(user.has_group(group) for group in spec['groups']):
                continue
            for record in Model.search([('state', 'in', spec['waiting'])], limit=limit, order='write_date desc'):
                if (name, record.id) not in engine_keys and record.create_uid != user:
                    waiting.append(self._row(record, None))
        waiting.sort(key=lambda row: row['submitted_at'] or '')
        return {'waiting': waiting[:limit], 'mine': mine[:limit]}

    def _row(self, record, request, on_behalf=None):
        spec = record._jakh_approval
        # The amount is read with full rights, so only people allowed to see prices get it
        # (a site engineer saw the priced value of their own requisition until 31 October 2026).
        amount = record._jakh_approval_amount() if spec.get('amount') and self.env.user.has_group('jakh_core.group_financial') else False
        project = record._jakh_approval_project()
        submitted = request.submitted_at if request else record.write_date
        return {
            'model': record._name, 'id': record.id, 'name': record.display_name, 'type': record._jakh_approval_label(),
            'project': project.display_name or '', 'amount': amount,
            'currency': record._jakh_approval_company().currency_id.name,
            'submitted_by': (request.submitted_by_id if request else record.write_uid).name,
            'submitted_at': fields.Datetime.to_string(submitted) if submitted else '',
            'age_days': (fields.Datetime.now() - submitted).days if submitted else 0,
            'step': request.step_id.name if request else self.env._('Approval'),
            'rule': request.rule_id.name if request else '',
            'on_behalf_of': on_behalf.name if on_behalf else '',
            'can_return': bool(spec.get('return')),
            'can_reject': bool(spec.get('reject')),
            'overdue': bool(request and request.step_deadline and request.step_deadline < fields.Date.context_today(self)),
        }
