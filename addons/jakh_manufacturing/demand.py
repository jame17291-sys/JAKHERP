"""One immutable request per approved BOQ allocation. No production release."""
from odoo import api, fields, models, _
from odoo.tools.misc import clean_context
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import (
    form_action, lock_records, refuse_read_only, require_role,
)


class FabricationDemand(models.Model):
    _name = 'jakh.fabrication.demand'
    _description = 'Fabrication demand'
    _rec_name = 'allocation_id'
    _check_company_auto = True

    allocation_id = fields.Many2one('jakh.boq.location.budget', required=True,
                                    check_company=True, ondelete='restrict', string='Building allocation')
    company_id = fields.Many2one(related='allocation_id.company_id', store=True)
    project_id = fields.Many2one(related='allocation_id.project_id', store=True, index=True)
    contract_line_id = fields.Many2one(related='allocation_id.contract_line_id', store=True)
    wbs_id = fields.Many2one(related='allocation_id.wbs_id')
    quantity = fields.Float(related='allocation_id.allocated_quantity', string='Requested quantity')
    uom_id = fields.Many2one(related='allocation_id.uom_id')
    _once = models.Constraint('UNIQUE(contract_line_id)', 'Review the existing fabrication demand first.')

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager'])
        for vals in vals_list:
            if set(vals) != {'allocation_id'} or any(k.startswith('default_') for k in self.env.context):
                raise AccessError(_('Use the approved allocation to request fabrication.'))
            plan = self.env['jakh.boq.location.budget'].browse(vals['allocation_id'])
            plan._check_fabrication_source()
        return super().create(vals_list)


class Allocation(models.Model):
    _inherit = 'jakh.boq.location.budget'

    def _check_fabrication_source(self, *, review=False):
        self.ensure_one()
        refuse_read_only(self.env)
        if not review:
            require_role(self.env, ['group_manager'])
            self.check_access('read')
        # In review, the caller has already read the request and holds the role for this step.
        self = self.sudo()  # noqa: PLW0642
        lock_records(self.wbs_id, budget=True)
        self.project_id._jakh_assert_open()
        current = self._latest(self.project_id, fields.Date.context_today(self))
        if (self.company_id != self.env.company or self.state != 'approved'
                or self.contract_id.state != 'active' or self.wbs_id.state != 'released'
                or self.allocated_quantity <= 0 or current.get(self.contract_line_id.id) != self):
            raise UserError(_('Select the current approved allocation in the active company.'))

    def action_fabrication_demand(self):
        self._check_fabrication_source()
        # The contract smart button supplies default_contract_line_id for the allocation.
        # Never forward source-form defaults into a demand.
        demands = self.env['jakh.fabrication.demand'].with_context(clean_context(self.env.context))
        demand = demands.search([('contract_line_id', '=', self.contract_line_id.id)], limit=1)
        if demand and demand.allocation_id != self:
            raise UserError(_('Review the existing fabrication demand first.'))
        return form_action(demand or demands.create({'allocation_id': self.id}))


def scope_stock_permissions(env, *, restore=False):
    """Keep permissions evaluable during the partial registry of a native upgrade."""
    for suffix, model in (('picking', 'stock.picking'), ('move', 'stock.move')):
        access = env.ref(f'jakh_operations.material_pm_{suffix}_read')
        original = "[('jakh_material_request_id', 'access', 'read')]"
        scoped = "[('company_id', 'in', company_ids), ('jakh_material_request_id', 'access', 'read')]"
        if (access.model_id.model != model or access.operation != 'r'
                or access.group_id != env.ref('jakh_core.group_project_manager')
                or access.domain not in (original, scoped)):
            raise UserError(_('Review the project stock permissions before continuing.'))
        target = original if restore else scoped
        if access.domain != target:
            access.write({'domain': target})


class PilotAccess(models.Model):
    _inherit = 'ir.access'

    @api.model
    def _scope_fabrication_stock(self):
        scope_stock_permissions(self.env)
