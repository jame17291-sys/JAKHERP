"""Drawing revisions tagged to the contract BOQ items they detail.

Tags are part of the revision: set while it is a draft and locked with it.
A BOQ item shows its current drawings and warns when it is only covered by
superseded revisions, so site teams do not build from an outdated sheet.
"""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


# Who reads the contract's BOQ items (security/ir.access.csv). For everyone else the box is left out: a quality officer could not
# save an inspection plan, as the box asked for items they may not see (full test of 2 January 2027, no. 106).
BOQ_READERS = ','.join('jakh_core.group_' + name for name in (
    'financial', 'technical', 'manager', 'finance', 'auditor', 'commercial', 'document_controller')) + ',stock.group_stock_user'


class RevisionBoqItems(models.Model):
    _inherit = 'jakh.document.revision'

    contract_line_ids = fields.Many2many('jakh.project.contract.line', 'jakh_revision_contract_line_rel', 'revision_id', 'line_id',
                                         string='BOQ items', check_company=True, groups=BOQ_READERS,
                                         help='Contract BOQ items this revision details, e.g. the beam detail for item 3.2.')

    @api.constrains('contract_line_ids', 'document_id')
    def _check_boq_items(self):
        for row in self.sudo():
            if row.contract_line_ids.filtered(lambda line: line.contract_id.project_id != row.project_id):
                raise ValidationError(_("Tagged BOQ items must belong to the drawing's project."))


class ContractLineDrawings(models.Model):
    _inherit = 'jakh.project.contract.line'

    drawing_revision_ids = fields.Many2many('jakh.document.revision', 'jakh_revision_contract_line_rel', 'line_id', 'revision_id',
                                            string='Drawing revisions', readonly=True)
    current_drawing_count = fields.Integer(string='Current drawings', compute='_compute_drawing_status')
    drawing_status = fields.Selection([('none', 'No drawing'), ('current', 'Current drawing'),
                                       ('superseded', 'Only superseded drawings')],
                                      string='Drawing status', compute='_compute_drawing_status')

    @api.depends('drawing_revision_ids.register_status')
    def _compute_drawing_status(self):
        for line in self:
            statuses = line.drawing_revision_ids.mapped('register_status')
            line.current_drawing_count = statuses.count('current')
            line.drawing_status = ('current' if 'current' in statuses else 'superseded' if 'superseded' in statuses else 'none')

    def action_open_drawings(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('jakh_assurance.action_revisions')
        action.update(name=_('Drawings for %s', self.display_name), domain=[('contract_line_ids', 'in', self.ids)],
                      context={'search_default_current': 1})
        return action
