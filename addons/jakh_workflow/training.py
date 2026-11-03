"""Optional reviewed induction records are evidence on mobilisation tasks."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from .mobilisation import MobilisationTask as BaseTask


class MobilisationTraining(models.Model):
    _inherit = 'jakh.mobilisation.task'

    training_assignment_ids = fields.Many2many('jakh.training.assignment', string='Induction records', copy=False,
        check_company=True, domain="[('project_id', '=', project_id)]")
    _evidence_fields = BaseTask._evidence_fields | {'training_assignment_ids'}

    @api.constrains('training_assignment_ids', 'plan_id')
    def _check_training_links(self):
        for task in self:
            task.training_assignment_ids.check_access('read')
            if task.training_assignment_ids.filtered(lambda row: row.project_id != task.project_id or row.company_id != task.company_id):
                raise ValidationError(self.env._('Induction evidence must belong to the mobilisation project and company.'))

    def action_mark_done(self):
        for task in self:
            if task.training_assignment_ids.filtered(lambda row: row.state != 'completed' or not row.valid_until
                                                    or row.valid_until < fields.Date.context_today(task)):
                raise UserError(self.env._('Review the linked inductions and renew expired training before marking the task done.'))
        return super().action_mark_done()
