from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import SQL


class AnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    jakh_wbs_id = fields.Many2one(
        'jakh.wbs', string='WBS', compute='_compute_jakh_wbs_id', store=True, readonly=False,
        index='btree_not_null', check_company=True, ondelete='restrict', groups='base.group_user',
        domain="[('project_id', '=', project_id), ('state', '=', 'released')]",
        help='Released work package of the timesheet project that this time is charged to.')

    @api.depends('project_id')
    def _compute_jakh_wbs_id(self):
        # A changed project invalidates the work package; never move time silently
        # to another project's WBS.
        for line in self:
            if line.jakh_wbs_id.project_id != line.project_id:
                line.jakh_wbs_id = False

    @api.constrains('jakh_wbs_id', 'project_id')
    def _check_jakh_wbs(self):
        for line in self.filtered('jakh_wbs_id'):
            if line.jakh_wbs_id.project_id != line.project_id:
                raise ValidationError(self.env._('The WBS must belong to the timesheet project.'))
            if line.jakh_wbs_id.state != 'released':
                raise ValidationError(self.env._('Charge time only to a released WBS.'))


class TimesheetAnalysisReport(models.Model):
    _inherit = 'timesheets.analysis.report'

    # The native analysis search is a primary inheritance of the timesheet
    # search. Its WBS filter therefore needs the same dimension on the SQL
    # report, not just on editable analytic lines.
    jakh_wbs_id = fields.Many2one('jakh.wbs', string='WBS', readonly=True,
                                 groups='base.group_user')

    @api.model
    def _select(self):
        return SQL('%s, A.jakh_wbs_id AS jakh_wbs_id', super()._select())
