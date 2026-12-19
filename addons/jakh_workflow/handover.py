from decimal import InvalidOperation

from odoo import api, fields, models, Command
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.jakh_core.workflow import has_server_defaults
from odoo.tools.float_utils import float_compare

# Contract-line values that must equal the frozen approved study, compared as each field stores them.
APPROVED_VALUES = {'quantity': 'total_quantity', 'unit_price': 'selling_unit_rate', 'original_direct_unit_cost': 'unit_cost',
                   'original_cost_total': 'cost_total', 'original_budget_total': 'budget_total'}


def same_as_approved(line_model, name, value, approved, currency):
    """Whether ``value`` of the contract-line field ``name`` is the approved study's value ``approved`` as that
    field stores it. The study keeps exact decimals (a rate such as 264,750 / 18 months has 64 digits), a contract
    line six decimals, or the currency's for amounts, so they are compared at the field's own precision
    (1 November 2026, review of plan M1)."""
    if isinstance(value, bool) or isinstance(approved, bool):
        raise ValueError(value)
    field = line_model._fields[name]
    if field.type == 'monetary':
        return not currency.compare_amounts(float(value), float(approved))
    return not float_compare(float(value), float(approved), precision_digits=field.get_digits(line_model.env)[1])


class Estimate(models.Model):
    _inherit = 'jakh.estimate'
    commercial_contract_id = fields.Many2one('jakh.project.contract', compute='_compute_commercial_contract', groups='jakh_core.group_financial')

    def _compute_commercial_contract(self):
        for row in self:
            row.commercial_contract_id = self.env['jakh.project.contract'].search([('jakh_estimate_id', '=', row.id)], limit=1)

    def action_handover(self):
        result = super().action_handover()
        self.ensure_one()
        # The parent's row lock and approval check cover this whole transaction.
        existing = self.env['jakh.project.contract'].search([('jakh_estimate_id', '=', self.id)], limit=1)
        if not existing:
            line_map = {line.line_uuid: line for line in self.line_ids}
            wbs_map = {row.jakh_estimate_line_id.id: row for row in self.project_id.jakh_wbs_ids}
            snapshot = self.approved_version_id.snapshot_json
            # Itemised handovers keep the BOQ groups (review of plan M1): each item names its group as its section.
            sections = ({item['id']: item['description'] for item in snapshot['lines'] if item.get('is_group')}
                        if snapshot.get('prelims_mode') == 'itemised' else {})
            # A client's priced preliminaries item that recovers time-related lines runs for their months (plan M2): the QS
            # chooses how it is measured and its start date before Finance approves the contract.
            prelims = {}
            for prelim in snapshot.get('prelims') or []:
                if prelim.get('recovery') == 'boq_item':
                    prelims.setdefault(prelim['boq_line_uuid'], []).append(prelim)
            lines = []
            for item in snapshot['lines']:
                if item.get('is_group'):
                    continue
                line = line_map[item['id']]
                timed = prelims.get(item['id']) or []
                lines.append(Command.create({
                    **({'boq_section': sections[item['parent_uuid']]} if item.get('parent_uuid') in sections else {}),
                    **({'duration_months': max(float(prelim.get('effective_months') or 0) for prelim in timed)}
                       if timed and all(prelim['charge_type'] == 'time_related' for prelim in timed) else {}),
                    'code': item['code'], 'name': item['description'],
                    'quantity': float(item['total_quantity']), 'unit_price': float(item['selling_unit_rate']),
                    'uom_id': line.uom_id.id, 'wbs_id': wbs_map[line.id].id,
                    'source_line_uuid': item['id'], 'original_direct_unit_cost': float(item['unit_cost']),
                    'original_cost_total': float(item['cost_total']), 'original_budget_total': float(item.get('budget_total', item['cost_total'])),
                }))
            contract = self.env['jakh.project.contract']._create_estimate_handover({
                'name': self.title, 'project_id': self.project_id.id,
                'partner_id': self.partner_id.id, 'sale_order_id': self.sale_order_id.id,
                'jakh_estimate_id': self.id, 'line_ids': lines,
            })
            self.env['jakh.audit.event']._append(self.company_id, 'commercial.estimate_handover', contract, {'estimate_id': self.id, 'version_id': self.approved_version_id.id})
        return result

    def action_open_commercial_contract(self):
        self.ensure_one()
        self._check_manager()
        if not self.commercial_contract_id:
            raise ValidationError(self.env._('Hand over the approved estimate first.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.project.contract', 'res_id': self.commercial_contract_id.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}


class Contract(models.Model):
    _inherit = 'jakh.project.contract'
    jakh_estimate_id = fields.Many2one('jakh.estimate', string='Estimate', readonly=True, copy=False, check_company=True)
    _estimate_unique = models.Constraint('UNIQUE(jakh_estimate_id)', 'An approved study creates only one commercial contract.')

    @api.model_create_multi
    def create(self, values):
        if has_server_defaults(self.env, {'jakh_estimate_id'}) or any(row.get('jakh_estimate_id') for row in values):
            raise AccessError(self.env._('Create estimate-linked contracts through approved handover.'))
        return super().create(values)

    def _create_estimate_handover(self, values):
        if not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('A construction manager must hand over the approved study.'))
        return super().create(values)

    def write(self, values):
        if 'jakh_estimate_id' in values or (self.filtered('jakh_estimate_id') and set(values) & {'project_id', 'partner_id', 'sale_order_id'}):
            raise AccessError(self.env._('Approved estimate and commercial identity links are immutable.'))
        return super().write(values)

    def action_activate(self):
        for row in self.filtered('jakh_estimate_id'):
            approved = {line['code']: line for line in row.jakh_estimate_id.approved_version_id.snapshot_json['lines'] if not line.get('is_group')}
            if set(approved) != set(row.line_ids.mapped('code')) or len(approved) != len(row.line_ids):
                raise ValidationError(self.env._('Commercial BOQ must match the approved estimate.'))
            for line in row.line_ids:
                original = approved[line.code]
                matches = {name: same_as_approved(line, name, line[name], original.get(key, original['cost_total']), row.currency_id)
                           for name, key in APPROVED_VALUES.items()}
                if not (matches['quantity'] and matches['unit_price']):
                    raise ValidationError(self.env._('Commercial quantities and rates must match the approved study; changes require a controlled revision.'))
                if line.source_line_uuid != original['id'] or not all(matches.values()):
                    raise ValidationError(self.env._('Award direct cost, cost budget and BOQ identity must match the frozen approved study.'))
        return super().action_activate()


class ContractLine(models.Model):
    _inherit = 'jakh.project.contract.line'

    _frozen_award_fields = {'source_line_uuid', 'original_direct_unit_cost', 'original_cost_total', 'original_budget_total'}

    @api.model_create_multi
    def create(self, values_list):
        for values in values_list:
            contract = self.env['jakh.project.contract'].browse(values.get('contract_id'))
            if not contract.jakh_estimate_id:
                continue
            approved = {item['id']: item for item in contract.jakh_estimate_id.approved_version_id.snapshot_json['lines'] if not item.get('is_group')}
            item = approved.get(values.get('source_line_uuid'))
            if not item or values.get('code') != item['code']:
                raise ValidationError(self.env._('Source-linked contract items must preserve an approved BOQ identity.'))
            for name, key in APPROVED_VALUES.items():
                try:
                    valid = same_as_approved(self, name, values.get(name), item.get(key, item['cost_total']), contract.currency_id)
                except (InvalidOperation, ValueError, TypeError, OverflowError):
                    valid = False
                if not valid:
                    raise ValidationError(self.env._('Source-linked contract prices and award costs must come from the frozen approved study.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & self._frozen_award_fields and self.filtered('contract_id.jakh_estimate_id'):
            raise AccessError(self.env._('Frozen award costs and source identities cannot be edited, including before activation.'))
        return super().write(values)
