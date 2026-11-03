"""Equipment categories and types for requesting and costing plant (31 October 2026).

A category (Earthmoving and excavation, Lifting and material handling...) holds types (Excavators,
Mobile cranes...): two levels, no deeper. A type, else its category, says how its machines are
followed on site, which cost type their project charges take, which operator licences they need and
which capabilities describe a unit (lifting capacity in t, reach in m, output in kVA), so that a
request can ask for "a crane of at least 50 t" rather than a named machine.

Default accounts (finance only; critique 26 of the plan): a plant register entry's own cost account
and clearing account win. Where the entry leaves one empty, its machine's type supplies its default
cost account or recovery account, then the type's category. The cost journal always comes from the
plant register entry. The recovery account is an expense account, so recovered plant cost reduces
plant cost instead of counting as revenue. Plan: docs/PLANT.md.
"""
import math

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.jakh_core.models.budget_lines import COST_TYPES

EQUIPMENT_TRACKING_CLASSES = [
    ('heavy_plant', 'Heavy plant'), ('light_plant', 'Light plant'), ('unique_tool', 'Registered tool'),
    ('temporary_facility', 'Temporary facility'), ('vehicle', 'Vehicle'), ('instrument', 'Instrument'),
]
EXPENSE_ACCOUNT_TYPES = ('expense', 'expense_direct_cost', 'expense_depreciation')
FINANCE_FIELDS = {'jakh_expense_account_id', 'jakh_recovery_account_id'}


class EquipmentCategory(models.Model):
    _inherit = 'maintenance.equipment.category'

    jakh_parent_id = fields.Many2one('maintenance.equipment.category', string='Belongs to', index=True, ondelete='restrict',
                                     domain="[('jakh_parent_id', '=', False), ('id', '!=', id)]",
                                     help='Empty for a category, such as Lifting and material handling; the category for a type, such as Mobile cranes.')
    jakh_type_ids = fields.One2many('maintenance.equipment.category', 'jakh_parent_id', string='Types')
    jakh_tracking_class = fields.Selection(EQUIPMENT_TRACKING_CLASSES, string='Site tracking',
                                           help='How these machines are followed on site. Empty on a type: its category\'s.')
    jakh_cost_type = fields.Selection(COST_TYPES, string='Cost type',
                                      help='Where project charges for these machines are reported, such as preliminaries for site cabins. '
                                           'Empty on a type: its category\'s; equipment when neither has one.')
    jakh_skill_ids = fields.Many2many('hr.skill', string='Operator licences',
                                      help='Licences or certificates the operator must hold. A type also needs its category\'s.')
    jakh_capability_ids = fields.One2many('jakh.equipment.capability', 'category_id', string='Capabilities',
                                          help='What describes a unit, such as lifting capacity in t. A type also has its category\'s.')
    jakh_expense_account_id = fields.Many2one(
        'account.account', string='Default cost account', groups='jakh_core.group_finance', ondelete='restrict',
        domain=[('account_type', 'in', EXPENSE_ACCOUNT_TYPES)],
        help='Used for these machines\' project charges when their plant register entry has no cost account. Empty on a type: its category\'s.')
    jakh_recovery_account_id = fields.Many2one(
        'account.account', string='Default recovery account', groups='jakh_core.group_finance', ondelete='restrict',
        domain=[('account_type', 'in', EXPENSE_ACCOUNT_TYPES)],
        help='Credited with the internal hire charged to projects when the plant register entry has no clearing account. '
             'An expense account, so recovered plant cost reduces plant cost instead of counting as revenue.')

    @api.constrains('jakh_parent_id', 'company_id')
    def _check_jakh_levels(self):
        for category in self.sudo():
            parent = category.jakh_parent_id
            if not parent:
                continue
            if parent == category or parent.jakh_parent_id or category.jakh_type_ids:
                raise ValidationError(self.env._('Equipment categories have two levels: a category and its types.'))
            if parent.company_id and parent.company_id != category.company_id:
                raise ValidationError(self.env._('A type must belong to the same company as its category.'))
        # A type moved to another category keeps only values its machines can still have.
        self.env['jakh.equipment.capability.value'].sudo().search([('equipment_id.category_id', 'in', self.ids)])._check_value()

    @api.constrains('jakh_expense_account_id', 'jakh_recovery_account_id')
    def _check_jakh_accounts(self):
        for category in self.sudo():
            accounts = category.jakh_expense_account_id | category.jakh_recovery_account_id
            if any(account.account_type not in EXPENSE_ACCOUNT_TYPES for account in accounts):
                raise ValidationError(self.env._('Default plant accounts must be expense accounts.'))
            if category.jakh_expense_account_id and category.jakh_expense_account_id == category.jakh_recovery_account_id:
                raise ValidationError(self.env._('Choose a recovery account other than the cost account.'))

    def write(self, values):
        # Finance may set the default accounts on categories it cannot otherwise change.
        if (not self.env.su and set(values) - FINANCE_FIELDS
                and not self.env.user.has_group('maintenance.group_equipment_manager')):
            raise AccessError(self.env._('Only equipment managers change equipment categories; finance sets their default accounts.'))
        return super().write(values)

    def _jakh_tracking_class(self):
        """The type's site tracking, or its category's."""
        category = self[:1].sudo()
        return category.jakh_tracking_class or category.jakh_parent_id.jakh_tracking_class or False

    def _jakh_cost_type(self):
        """The type's cost type, or its category's."""
        category = self[:1].sudo()
        return category.jakh_cost_type or category.jakh_parent_id.jakh_cost_type or False

    def _jakh_skills(self):
        """Operator licences the type and its category require."""
        category = self[:1].sudo()
        return category.jakh_skill_ids | category.jakh_parent_id.jakh_skill_ids

    def _jakh_capabilities(self):
        """Capabilities that describe a unit of this type: the type's and its category's."""
        category = self[:1].sudo()
        return category.jakh_capability_ids | category.jakh_parent_id.jakh_capability_ids

    def _jakh_default_account(self, field_name, company):
        """The type's default account, or its category's, when usable in ``company``."""
        category = self[:1].sudo()
        for row in category | category.jakh_parent_id:
            account = row[field_name]
            if account and company in account.company_ids:
                return account
        return self.env['account.account']


class EquipmentCapability(models.Model):
    _name = 'jakh.equipment.capability'
    _description = 'Equipment capability'
    _order = 'category_id, sequence, id'

    category_id = fields.Many2one('maintenance.equipment.category', string='Category or type', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='category_id.company_id', store=True, index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Capability', required=True, translate=True, help='For example: lifting capacity.')
    unit = fields.Char(string='Unit', required=True, translate=True, help='For example: t, m or kVA.')

    def write(self, values):
        # Recorded values keep their meaning: 60 t never becomes 60 kg.
        changed = 'category_id' in values or 'unit' in values and any(row.unit != values['unit'] for row in self)
        if changed and self.env['jakh.equipment.capability.value'].sudo().search_count([('capability_id', 'in', self.ids)]):
            raise ValidationError(self.env._('A capability recorded on machines keeps its category and unit. Add a new one instead.'))
        return super().write(values)


class EquipmentCapabilityValue(models.Model):
    _name = 'jakh.equipment.capability.value'
    _description = 'Capability of a machine'
    _order = 'equipment_id, capability_id'

    equipment_id = fields.Many2one('maintenance.equipment', string='Equipment', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='equipment_id.company_id', store=True, index=True)
    capability_id = fields.Many2one('jakh.equipment.capability', string='Capability', required=True, index=True, ondelete='restrict')
    value = fields.Float(string='Value', digits=(16, 2), required=True)
    unit = fields.Char(related='capability_id.unit')

    _one_value = models.Constraint('UNIQUE(equipment_id, capability_id)', 'A machine has one value per capability.')

    @api.constrains('equipment_id', 'capability_id', 'value')
    def _check_value(self):
        for row in self.sudo():
            if not math.isfinite(row.value) or row.value < 0:
                raise ValidationError(self.env._('A capability value must be zero or more.'))
            if row.capability_id not in row.equipment_id.category_id._jakh_capabilities():
                raise ValidationError(self.env._('%(capability)s is not a capability of the category of %(machine)s.',
                                                 capability=row.capability_id.name, machine=row.equipment_id.display_name))


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_capability_value_ids = fields.One2many('jakh.equipment.capability.value', 'equipment_id', string='Capabilities')
    jakh_capability_option_ids = fields.Many2many('jakh.equipment.capability', string='Capabilities of the category',
                                                  compute='_compute_jakh_category_terms')
    jakh_tracking_class = fields.Selection(EQUIPMENT_TRACKING_CLASSES, string='Site tracking', compute='_compute_jakh_category_terms')

    @api.constrains('category_id')
    def _check_jakh_capability_category(self):
        # A machine moved to another category keeps only values that category describes.
        self.sudo().jakh_capability_value_ids._check_value()

    @api.depends('category_id.jakh_tracking_class', 'category_id.jakh_parent_id.jakh_tracking_class',
                 'category_id.jakh_capability_ids', 'category_id.jakh_parent_id.jakh_capability_ids')
    def _compute_jakh_category_terms(self):
        for equipment in self:
            equipment.jakh_tracking_class = equipment.category_id._jakh_tracking_class()
            equipment.jakh_capability_option_ids = equipment.category_id._jakh_capabilities()


class ProjectControlEquipment(models.Model):
    _inherit = 'jakh.project.control.entry'

    # Plant facts name their machine from 31 October 2026; earlier facts stay empty.
    equipment_id = fields.Many2one('maintenance.equipment', string='Equipment', readonly=True, index=True, ondelete='restrict',
                                   check_company=True, help='The machine this cost is for.')

    @api.model
    def _jakh_dimension_fields(self):
        return super()._jakh_dimension_fields() | {'equipment_id'}

    @api.model
    def _jakh_infer_dimensions(self, entry_type, source_model, source):
        values = super()._jakh_infer_dimensions(entry_type, source_model, source)
        if source_model == 'jakh.project.actual.feed':
            # A correction takes its original fact's machine, which is empty for a cost accepted before
            # 31 October 2026 (the ledger's ``reverses``); its booking is read only without that fact.
            # An internal hire charge's feed names its booking's machine (plan E3).
            booking = source._jakh_booking()
            if booking.resource_id.equipment_id:
                values['equipment_id'] = booking.resource_id.equipment_id
        elif source_model == 'jakh.resource.assignment' and source.sudo().resource_id.equipment_id:
            # A booking's commitment (plan E2) names its machine.
            values['equipment_id'] = source.sudo().resource_id.equipment_id
        return values


class SiteResourceCosting(models.Model):
    _inherit = 'jakh.site.resource'

    def _jakh_cost_accounts(self):
        """The entry's own accounts win; empty ones come from its machine's type, then category. Internal
        hire charges credit a recovery account where there is one (``_jakh_recovery_account``)."""
        journal, expense, clearing = super()._jakh_cost_accounts()
        category = self.sudo().equipment_id.category_id
        if category:
            expense = expense or category._jakh_default_account('jakh_expense_account_id', self.company_id)
            clearing = clearing or category._jakh_default_account('jakh_recovery_account_id', self.company_id)
        return journal, expense, clearing

    def _jakh_recovery_account(self):
        """The account internal hire charged to projects is credited to (critique 27): a recovery (expense)
        account, so it reduces plant cost. The entry's own clearing account when it is an expense account,
        otherwise its machine type's or category's recovery account; empty when there is neither (the
        charge then credits the clearing account, and Data quality lists the entry's bookings)."""
        self.ensure_one()
        entry = self.sudo()
        if entry.clearing_account_id.account_type in EXPENSE_ACCOUNT_TYPES:
            return entry.clearing_account_id
        return entry.equipment_id.category_id._jakh_default_account('jakh_recovery_account_id', entry.company_id)

    def _jakh_cost_type(self):
        return self.sudo().equipment_id.category_id._jakh_cost_type() or super()._jakh_cost_type()
