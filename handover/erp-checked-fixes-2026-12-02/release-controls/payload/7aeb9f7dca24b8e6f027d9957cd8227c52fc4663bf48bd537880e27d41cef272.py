"""Sequential, project-specific approval policies and retained decisions."""

from jakh_erp import api, fields, models
from jakh_erp.exceptions import AccessError, ValidationError


KINDS = [('letter', 'Correspondence'), ('transmittal', 'Transmittal'),
         ('sample', 'Sample request'), ('reply', 'Reply')]


class ApprovalPolicyStep(models.Model):
    _name = 'jakh.correspondence.policy'
    _description = 'Correspondence Approval Policy Step'
    _order = 'sequence, id'
    _rec_name = 'name'

    project_id = fields.Many2one('project.project', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    kind = fields.Selection(KINDS, required=True, default='transmittal', index=True)
    sequence = fields.Integer(required=True, default=10)
    name = fields.Char(required=True)
    user_id = fields.Many2one('res.users', string='Approver', required=True, ondelete='restrict')
    active = fields.Boolean(default=True)

    _one_order = models.UniqueIndex(
        '(project_id, kind, sequence) WHERE active', 'Active steps must have distinct sequence numbers.')
    _one_user = models.UniqueIndex(
        '(project_id, kind, user_id) WHERE active', 'Assign different people to active steps.')
    _positive_order = models.Constraint('CHECK(sequence > 0)', 'Use a positive step number.')

    @api.constrains('project_id', 'user_id', 'active')
    def _check_approver(self):
        for step in self.filtered('active'):
            if (not step.company_id or not step.user_id.active or step.user_id.share
                    or step.company_id not in step.user_id.company_ids):
                raise ValidationError(self.env._('Choose an active internal approver from this company.'))


class ApprovalRunStep(models.Model):
    _name = 'jakh.correspondence.approval'
    _description = 'Correspondence Approval Decision'
    _order = 'round desc, sequence, id'

    record_id = fields.Many2one('jakh.project.correspondence', required=True, ondelete='restrict', index=True)
    round = fields.Integer(required=True)
    sequence = fields.Integer(required=True)
    name = fields.Char(required=True)
    user_id = fields.Many2one('res.users', string='Approver', required=True, ondelete='restrict', index=True)
    requested_by = fields.Many2one('res.users', required=True, ondelete='restrict')
    state = fields.Selection([('waiting', 'Waiting'), ('pending', 'To review'), ('approved', 'Approved'),
                              ('rejected', 'Returned for changes'), ('cancelled', 'Cancelled')],
                             string='Status', required=True, default='waiting', index=True)
    decided_at = fields.Datetime()
    comment = fields.Text()

    _step_once = models.Constraint('UNIQUE(record_id, round, sequence)', 'A review step can only appear once per round.')


class CorrespondenceApproval(models.Model):
    _inherit = 'jakh.project.correspondence'

    approval_state = fields.Selection([('none', 'Not started'), ('pending', 'In approval'),
                                      ('approved', 'Approved'), ('rejected', 'Returned for changes')],
                                     default='none', readonly=True, required=True, copy=False)
    approval_round = fields.Integer(readonly=True, copy=False)
    approval_step_ids = fields.One2many('jakh.correspondence.approval', 'record_id', readonly=True)
    can_review = fields.Boolean(compute='_compute_can_review')

    @api.depends_context('uid')
    @api.depends('approval_step_ids.state', 'approval_step_ids.user_id')
    def _compute_can_review(self):
        for record in self:
            record.can_review = any(step.state == 'pending' and step.user_id.id == self.env.uid
                                    for step in record.approval_step_ids)

    def _approval_policy(self):
        self.ensure_one()
        return self.env['jakh.correspondence.policy'].sudo().search([
            ('project_id', '=', self.project_id.id), ('kind', '=', self.kind),
        ])

    def _check_approval_ready(self):
        self.ensure_one()
        if (self.approval_state in ('pending', 'rejected')
                or (self.approval_state != 'approved' and self._approval_policy())):
            raise ValidationError(self.env._('Complete the required approval steps before registering or publishing.'))

    def action_request_approval(self):
        self.ensure_one()
        self._lock()
        if self.state != 'draft' or self.approval_state not in ('none', 'rejected'):
            raise ValidationError(self.env._('Only an editable draft can enter approval.'))
        policy = self._approval_policy()
        if not policy:
            raise ValidationError(self.env._('Configure approval steps for this project and record type first.'))
        policy._check_approver()
        for approver in policy.user_id:
            if approver.id in (self.env.uid, self.create_uid.id):
                raise ValidationError(self.env._('The person preparing or submitting this record cannot approve it.'))
            if not self.with_user(approver).has_access('read'):
                raise ValidationError(self.env._('Every approver must have access to this correspondence record.'))
        round_number = self.approval_round + 1
        self.env['jakh.correspondence.approval'].sudo().create([
            {'record_id': self.id, 'round': round_number, 'sequence': step.sequence, 'name': step.name,
             'user_id': step.user_id.id, 'requested_by': self.env.uid,
             'state': 'pending' if index == 0 else 'waiting'}
            for index, step in enumerate(policy)
        ])
        self._write_correspondence_system({'approval_round': round_number, 'approval_state': 'pending'})
        self._approval_audit('requested')
        return True

    def _approval_audit(self, name, step=False):
        self.env['jakh.audit.event']._append(self.company_id, 'correspondence.approval.' + name, self, {
            'round': self.approval_round, 'step': step.id if step else None,
        })

    def action_withdraw_approval(self):
        self.ensure_one()
        self._lock()
        if self.state != 'draft' or self.approval_state not in ('pending', 'approved'):
            raise ValidationError(self.env._('Only an active draft approval can be withdrawn.'))
        self.approval_step_ids.filtered(
            lambda step: step.round == self.approval_round and step.state in ('pending', 'waiting')
        ).sudo().write({'state': 'cancelled'})
        self._write_correspondence_system({'approval_state': 'rejected'})
        self._approval_audit('withdrawn')
        return True

    def action_open_approval_decision(self):
        self.ensure_one()
        self.check_access('read')
        if not self.can_review:
            raise AccessError(self.env._('You are not the current approver.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.correspondence.decision',
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_record_id': self.id,
                'default_round': self.approval_round}}

    def _record_approval_decision(self, round_number, decision, comment):
        self.ensure_one()
        self.check_access('read')
        actor = self.env.user
        if actor.share or (actor.jakh_access_managed and actor.jakh_access_readonly):
            raise AccessError(self.env._('This account cannot record approvals.'))
        self = self.sudo()
        self._lock()
        steps = self.approval_step_ids.filtered(lambda step: step.round == self.approval_round)
        current = steps.filtered(lambda step: step.state == 'pending')
        if (self.state != 'draft' or self.approval_state != 'pending' or round_number != self.approval_round
                or len(current) != 1 or current.user_id != actor):
            raise AccessError(self.env._('This review step is no longer assigned to you.'))
        if decision not in ('approved', 'rejected') or (decision == 'rejected' and not comment.strip()):
            raise ValidationError(self.env._('Enter a reason when returning an item for changes.'))
        current.write({'state': decision, 'comment': comment.strip(), 'decided_at': fields.Datetime.now()})
        remaining = steps.filtered(lambda step: step.state == 'waiting')
        if decision == 'rejected':
            remaining.write({'state': 'cancelled'})
            self._write_correspondence_system({'approval_state': 'rejected'})
        elif remaining:
            remaining[:1].write({'state': 'pending'})
        else:
            self._write_correspondence_system({'approval_state': 'approved'})
        self._approval_audit(decision, current)
        return True


class CorrespondenceApprovalDecision(models.TransientModel):
    _name = 'jakh.correspondence.decision'
    _description = 'Record a Correspondence Approval Decision'

    record_id = fields.Many2one('jakh.project.correspondence', required=True, readonly=True)
    round = fields.Integer(required=True, readonly=True)
    decision = fields.Selection([('approved', 'Approve'), ('rejected', 'Return for changes')], required=True)
    comment = fields.Text()

    def action_apply(self):
        self.ensure_one()
        self.record_id._record_approval_decision(self.round, self.decision, self.comment or '')
        return {'type': 'ir.actions.act_window_close'}
