"""External inspection decisions feed quality evidence, never stock/accounting approval."""
from odoo import _, api, Command, fields, models, tools
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import lock_records, require_role, form_action
from .portal import follow_up
from odoo.addons.jakh_core.workflow import has_server_defaults


class ClientResponse(models.Model):
    _inherit = 'jakh.client.response'
    kind = fields.Selection(selection_add=[('inspection', 'Inspection decision')], ondelete={'inspection': 'cascade'})
    decision = fields.Selection(selection_add=[('conditional', 'Approved with comments')], ondelete={'conditional': 'cascade'})
    _one_inspection = models.UniqueIndex("(case_id) WHERE kind = 'inspection'")


class Inspection(models.Model):
    _inherit = 'jakh.assurance.case'
    portal_inspection_party_id = fields.Many2one('jakh.project.party', string='Inspecting consultant', ondelete='restrict',
        domain="[('project_id', '=', project_id), ('role', '=', 'engineer'), ('state', '=', 'active')]")
    portal_inspection_file_ids = fields.Many2many('ir.attachment', 'jakh_inspection_shared_file_rel', string='Shared inspection evidence')
    portal_inspection_requested_at = fields.Datetime(readonly=True, copy=False)
    portal_inspection_previous_id = fields.Many2one('jakh.assurance.case', string='Previous inspection', readonly=True, copy=False, ondelete='restrict')
    portal_inspection_response_id = fields.Many2one('jakh.client.response', compute='_compute_inspection_response')
    # The buttons show only when they can do something (docs/FAULTS.md, no. 26).
    portal_inspection_final = fields.Boolean(compute='_compute_inspection_response')
    portal_inspection_resubmit = fields.Boolean(compute='_compute_inspection_response')

    def _compute_inspection_response(self):
        for row in self:
            row.portal_inspection_response_id = row.response_ids.filtered(lambda r: r.kind == 'inspection')[:1]
            row.portal_inspection_final = row.portal_inspection_response_id.decision in ('approved', 'rejected')
            row.portal_inspection_resubmit = row._portal_inspection_needs_resubmission() and not row._portal_inspection_resubmitted()

    def _portal_inspection_needs_resubmission(self):
        decision = self.portal_inspection_response_id.decision
        return decision in ('conditional', 'rejected') or bool(self.work_request and decision == 'approved' and self._uncleared_hold_points())

    def _portal_inspection_resubmitted(self):
        return bool(self.search_count([('portal_inspection_previous_id', '=', self._origin.id)], limit=1))

    def write(self, values):
        if set(values) & {'portal_inspection_requested_at', 'portal_inspection_previous_id', 'portal_inspection_response_id'}:
            raise AccessError(_('Use the inspection request or resubmission action.'))
        if set(values) & {'portal_inspection_party_id', 'portal_inspection_file_ids', 'material_receipt_line_id',
                          'material_installation_id', 'project_id', 'wbs_id', 'location_id'} and self.filtered('portal_inspection_requested_at'):
            raise AccessError(_('Sent inspections retain their scope and shared evidence; resubmit a new inspection.'))
        return super().write(values)

    @api.model_create_multi
    def create(self, vals_list):
        if has_server_defaults(self.env, {'portal_inspection_requested_at', 'portal_inspection_previous_id', 'portal_inspection_response_id'}) or any(set(v) & {'portal_inspection_requested_at', 'portal_inspection_previous_id', 'portal_inspection_response_id'} for v in vals_list):
            raise AccessError(_('Use the inspection request or resubmission action.'))
        return super().create(vals_list)

    def _portal_inspection_member(self, user):
        self.ensure_one()
        return self.env['jakh.project.party.member']._jakh_live(user=user, project=self.project_id).filtered(
            lambda m: m.party_id == self.portal_inspection_party_id and m._jakh_can('inspection'))[:1] if self.portal_inspection_requested_at else self.env['jakh.project.party.member']

    def action_request_portal_inspection(self):
        require_role(self.env, ['group_manager', 'group_quality', 'group_project_manager'])
        for row in self:
            row.check_access('write')
            lock_records(row)
            party = row.portal_inspection_party_id
            if (row.kind != 'inspection' or row.state not in ('in_progress', 'resolved') or row.portal_inspection_requested_at
                    or party.role != 'engineer' or party.state != 'active' or party.project_id != row.project_id
                    or sum(map(bool, (row.material_receipt_line_id, row.material_installation_id, row.work_request))) != 1):
                raise UserError(_('Request an inspection for one receipt, installation or general work activity from this project\'s appointed Engineer.'))
            if row.work_request and row.inspection_checkpoint_ids.filtered(lambda check: check.result == 'pending'):
                raise UserError(_('Complete all checklist results before requesting a consultant inspection.'))
            if row.material_installation_id and (row.material_installation_id.project_id != row.project_id
                    or row.material_installation_id.plan_id.wbs_id != row.wbs_id or row.material_installation_id.location_id != row.location_id):
                raise UserError(_('Match the installation project, WBS and location.'))
            if row.material_receipt_line_id:
                receipt = row.material_receipt_line_id.sudo()
                req = receipt.move_id.purchase_line_id.order_id.jakh_request_id
                if receipt.state != 'done' or receipt.company_id != row.company_id or req.project_id != row.project_id or req.wbs_id != row.wbs_id:
                    raise UserError(_('Match a completed receipt of this project and WBS.'))
            if not row.portal_inspection_file_ids or row.portal_inspection_file_ids.filtered(
                    lambda a: a.res_model != row._name or a.res_id != row.id or a.public or a.mimetype not in ('application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/gif')):
                raise UserError(_('Attach PDF or image evidence to this inspection and select it for sharing.'))
            super(Inspection, row).write({'portal_inspection_requested_at': fields.Datetime.now()})
            self.env['jakh.audit.event']._append(row.company_id, 'inspection.sent_to_consultant', row, {'party_id': party.id})
        return True

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        if kind != 'inspection':
            return super()._jakh_check_response(kind, decision, comment, party, member, review_code)
        self.ensure_one()
        lock_records(self.sudo())
        if not member or member != self._portal_inspection_member(self.env.user) or not member._jakh_can('inspection', 'reviewer'):
            raise AccessError(_('Current appointed inspection reviewer access is required.'))
        if (self.state not in ('in_progress', 'resolved') or self.portal_inspection_response_id
                or decision not in ('approved', 'conditional', 'rejected')):
            raise UserError(_('This inspection is not awaiting a decision.'))
        if decision in ('conditional', 'rejected') and not comment:
            raise ValidationError(_('Explain the conditions or rejection and required corrective work.'))

    def _jakh_after_response(self, response):
        if response.kind != 'inspection':
            return super()._jakh_after_response(response)
        self.invalidate_recordset(['portal_inspection_response_id'])
        follow_up(self, self.responsible_id if not self.responsible_id.share else self.project_id.user_id,
                  _('Review consultant inspection decision'), tools.plaintext2html(response.comment or ''))

    def action_apply_portal_inspection(self):
        require_role(self.env, ['group_manager', 'group_quality'])
        self.ensure_one()
        self.check_access('write')
        lock_records(self)
        response = self.portal_inspection_response_id
        if self.state != 'resolved' or not response or response.decision == 'conditional':
            raise UserError(_('Resolve the inspection and obtain final acceptance or rejection. Conditional approval requires corrective work and resubmission.'))
        if self.work_request:
            return self.action_close()
        self.write({'material_result': 'accepted' if response.decision == 'approved' else 'rejected',
                    'consultant_reference': 'Portal response %s' % response.id})
        # Native independent quality closure and evidence gates remain authoritative.
        return self.action_close()

    def action_resubmit_portal_inspection(self):
        require_role(self.env, ['group_manager', 'group_quality', 'group_project_manager'])
        self.ensure_one()
        self.check_access('write')
        lock_records(self)
        if not self._portal_inspection_needs_resubmission():
            raise UserError(_('Resubmit after a conditional approval or rejection.'))
        if self._portal_inspection_resubmitted():
            raise UserError(_('A resubmission already exists.'))
        follow = self.copy({'name': self.name + ' / resubmission', 'material_result': False, 'consultant_reference': False,
                            'portal_inspection_file_ids': [Command.clear()], 'resolution': False,
                            'inspection_checkpoint_ids': [
                                Command.create({'criterion': check.criterion, 'hold_point': check.hold_point})
                                for check in self.inspection_checkpoint_ids]})
        super(Inspection, follow).write({'portal_inspection_previous_id': self.id})
        return form_action(follow)

    def _check_hold_points(self):
        """An inspection that no consultant decides passes only with every hold point passed (full test of 2 January 2027, no. 131).
        A rejected material or installation closes as rejected, whatever its points say."""
        for row in self.filtered(lambda case: case.kind == 'inspection' and case.material_result != 'rejected'):
            waiting = row._uncleared_hold_points()
            if waiting:
                raise UserError(_('Every hold point must have passed first: %(points)s.', points=', '.join(waiting.mapped('criterion'))))

    def action_resolve(self):
        # With a consultant chosen, their decision comes after this step and may be a rejection.
        self.filtered(lambda row: not row.portal_inspection_party_id and not row.portal_inspection_requested_at)._check_hold_points()
        return super().action_resolve()

    def action_close(self):
        self.filtered(lambda row: not row.portal_inspection_requested_at)._check_hold_points()
        for row in self.filtered('portal_inspection_requested_at'):
            response = row.portal_inspection_response_id
            result = {'approved': 'accepted', 'rejected': 'rejected'}.get(response.decision)
            if row.work_request:
                if not result:
                    raise UserError(_('Obtain a final consultant decision before closing the work inspection.'))
                if result == 'accepted' and row._uncleared_hold_points():
                    raise UserError(_('A work inspection with an uncleared hold point must be corrected and resubmitted.'))
                continue
            if not result or row.material_result != result or row.consultant_reference != 'Portal response %s' % response.id:
                raise UserError(_('Apply the final consultant decision before closing this inspection.'))
        return super().action_close()

    def _uncleared_hold_points(self):
        return self.inspection_checkpoint_ids.filtered(lambda check: check.hold_point and check.result != 'pass')


class Submittal(models.Model):
    _inherit = 'jakh.submittal'
    conditions_action = fields.Text(string='Action taken on approval comments')
    conditions_acknowledged_by = fields.Many2one('res.users', readonly=True, copy=False)
    conditions_acknowledged_at = fields.Datetime(readonly=True, copy=False)

    def write(self, values):
        if set(values) & {'conditions_acknowledged_by', 'conditions_acknowledged_at'}:
            raise AccessError(_('Acknowledge conditions with the action.'))
        if 'conditions_action' in values and self.filtered('conditions_acknowledged_at'):
            raise AccessError(_('Keep the acknowledged conditions action as history.'))
        return super().write(values)

    @api.model_create_multi
    def create(self, values):
        if has_server_defaults(self.env, {'conditions_acknowledged_by', 'conditions_acknowledged_at'}) or any(set(v) & {'conditions_acknowledged_by', 'conditions_acknowledged_at'} for v in values):
            raise AccessError(_('Acknowledge conditions with the action.'))
        return super().create(values)

    def action_acknowledge_conditions(self):
        require_role(self.env, ['group_manager', 'group_document_controller', 'group_technical'])
        for row in self:
            row.check_access('write')
            lock_records(row)
            if row.state != 'reviewed' or row.review_code != 'B' or not (row.conditions_action or '').strip() or row.conditions_acknowledged_at:
                raise UserError(_('Record how the Engineer\'s approval comments were addressed.'))
            super(Submittal, row).write({'conditions_acknowledged_by': self.env.uid, 'conditions_acknowledged_at': fields.Datetime.now()})
            self.env['jakh.audit.event']._append(row.company_id, 'submittal.conditions_acknowledged', row, {})
        return True

    def action_apply_code(self):
        if self.review_code == 'B' and not self.conditions_acknowledged_at:
            raise UserError(_('Address and acknowledge the approval comments before applying code B.'))
        return super().action_apply_code()
