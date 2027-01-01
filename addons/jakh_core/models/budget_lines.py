"""WBS budget lines by cost type (30 October 2026).

A WBS line's budget is broken down into lines of one cost type each (material, labour,
equipment, subcontract, preliminaries, other), with quantity and rate where known. Handover
from an approved estimate creates them from the estimate's resource build-up, so the
breakdown the estimator priced is the breakdown the project controls. Lines can be edited
while the WBS line is a draft; once it is released the budget changes only through approved
budget revisions.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

# The preliminaries headings are defined beside the WBS model and offered here with the cost types.
from .foundation import PRELIMS_HEADINGS  # noqa: F401

COST_TYPES = [
    ('material', 'Material'), ('labour', 'Labour'), ('equipment', 'Equipment'), ('subcontract', 'Subcontract'),
    ('preliminaries', 'Preliminaries & site overheads'), ('overhead', 'Head office overhead'), ('other', 'Other'),
]
# Where a cost comes from, beside what it is (31 October 2026): owned plant charged at an internal
# rate, plant hired in, issued from stock, bought, and so on. Project-control facts carry it from
# that date; older facts stay empty and reports derive their source from the source document.
COST_SOURCES = [
    ('internal_hire', 'Internal plant hire'), ('hire_in', 'Hired in'), ('lease', 'Leased'), ('borrowed', 'Borrowed'),
    ('stock_issue', 'Issued from stock'), ('purchase', 'Purchased'), ('transport', 'Transport'), ('labour', 'Labour'),
    ('subcontract', 'Subcontract'), ('loss', 'Loss or damage'), ('overhead', 'Overhead allocation'), ('other', 'Other'),
]


class WbsBudgetLine(models.Model):
    _name = 'jakh.wbs.budget.line'
    _description = 'WBS budget line'
    _order = 'wbs_id, sequence, id'
    _check_company_auto = True

    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True, ondelete='cascade', index=True, check_company=True)
    project_id = fields.Many2one(related='wbs_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='wbs_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='wbs_id.currency_id')
    sequence = fields.Integer(default=10)
    cost_type = fields.Selection(COST_TYPES, required=True, default='material', index=True)
    name = fields.Char(string='Description', required=True)
    cost_code_id = fields.Many2one('jakh.cost.code', check_company=True, ondelete='restrict')
    product_id = fields.Many2one('product.product', check_company=True, ondelete='restrict',
                                 help='For material: the product this quantity budget is for. Stores compare issues with it.')
    uom_id = fields.Many2one('uom.uom', string='Unit')
    quantity = fields.Float(digits=(16, 6), min_display_digits=2)
    unit_rate = fields.Float(digits=(16, 6), min_display_digits=2, groups='jakh_core.group_financial', aggregator=False)
    amount = fields.Monetary(string='Budget', compute='_compute_amount', store=True, readonly=False, precompute=True,
                             groups='jakh_core.group_financial',
                             help='Quantity × rate, or a lump sum when no quantity is given.')
    source = fields.Selection([('estimate', 'Approved estimate'), ('manual', 'Entered here'), ('upgrade', 'WBS budget before budget lines')],
                              default='manual', required=True, readonly=True)
    estimate_line_ref = fields.Char(readonly=True, copy=False)

    _amount_nonnegative = models.Constraint('CHECK(amount >= 0)', 'A budget line cannot be negative.')

    @api.depends('quantity', 'unit_rate')
    def _compute_amount(self):
        for line in self:
            if line.quantity and line.unit_rate:
                line.amount = line.currency_id.round(line.quantity * line.unit_rate) if line.currency_id else line.quantity * line.unit_rate

    @api.constrains('wbs_id')
    def _check_posting_line(self):
        # The budget of a summary line is the budget of the lines under it (critique 52 of the plant plan).
        for line in self.sudo().filtered('wbs_id.jakh_is_summary'):
            raise ValidationError(self.env._('%s is a summary line: budget the lines under it.', line.wbs_id.display_name))

    def _check_editable(self, wbs=None):
        if self.env.context.get('jakh_budget_line_system'):
            return
        for row in wbs if wbs is not None else self.mapped('wbs_id'):
            if row.state == 'released':
                raise AccessError(self.env._('WBS line %s is released: change its budget through an approved budget revision.', row.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_editable(self.env['jakh.wbs'].browse([vals['wbs_id'] for vals in vals_list if vals.get('wbs_id')]))
        return super().create(vals_list)

    def _jakh_mapping_fields(self):
        """Fields that only map a line to the products it is bought and issued as. They change no amount,
        so they stay open after release and to project managers and buyers."""
        return {'product_id', 'sequence'}

    def write(self, vals):
        mapping_only = not set(vals) - self._jakh_mapping_fields()
        if not mapping_only:
            if not (self.env.su or self.env.context.get('jakh_budget_line_system') or self.env.user.has_group('jakh_core.group_manager')):
                raise AccessError(self.env._('Only directors change budget lines; project managers and buyers may link their products.'))
            self._check_editable()
        if 'wbs_id' in vals:
            self._check_editable(self.env['jakh.wbs'].browse(vals['wbs_id']))
        return super().write(vals)

    def unlink(self):
        self._check_editable()
        return super().unlink()


class Wbs(models.Model):
    _inherit = 'jakh.wbs'

    budget_line_ids = fields.One2many('jakh.wbs.budget.line', 'wbs_id', string='Budget breakdown')
    breakdown_amount = fields.Monetary(string='Broken down', compute='_compute_breakdown', groups='jakh_core.group_financial')
    breakdown_difference = fields.Monetary(string='Not broken down', compute='_compute_breakdown', groups='jakh_core.group_financial',
                                           help='Budget not yet assigned to a cost type.')

    @api.depends('budget_line_ids.amount', 'budget_amount')
    def _compute_breakdown(self):
        for row in self:
            row.breakdown_amount = sum(row.budget_line_ids.mapped('amount'))
            row.breakdown_difference = row.budget_amount - row.breakdown_amount

    @api.constrains('jakh_is_summary', 'budget_amount')
    def _check_summary_budget(self):
        for row in self.sudo().filtered('jakh_is_summary'):
            if row.budget_amount or row.budget_line_ids:
                raise ValidationError(self.env._('%s holds a budget: a summary line holds none of its own, '
                                                 'its budget is the total of the lines under it.', row.display_name))

    @api.constrains('budget_line_ids', 'budget_amount')
    def _check_breakdown(self):
        for row in self.sudo():
            if row.budget_line_ids and row.currency_id.compare_amounts(sum(row.budget_line_ids.mapped('amount')), row.budget_amount) > 0:
                raise ValidationError(self.env._('The budget lines of %s add up to more than its budget.', row.display_name))

    @api.model
    def _jakh_cost_type_of(self, cost_code):
        """Budget cost type for a cost code's resource type."""
        mapping = {'material': 'material', 'labour': 'labour', 'equipment': 'equipment', 'subcontract': 'subcontract',
                   'preliminaries': 'preliminaries'}
        return mapping.get(cost_code.resource_type, 'other') if cost_code else 'other'
