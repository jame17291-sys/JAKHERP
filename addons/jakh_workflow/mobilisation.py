"""Mobilisation templates and plans (1 November 2026, plan M3; design 2.4 to 2.6; critique 53 and 55).

A mobilisation template lists, for a kind of project, what has to happen before and while a site is set up (its
tasks) and what the site needs (its items). Two are seeded, "Villa / low-rise" and "Multi-storey". Their tasks
that name a Dubai permit come from secondary sources and are marked "verify with the authority".

A project has one mobilisation plan at a time (rejected and cancelled plans aside). Its project manager, a
planner or a Director prepares it from a template: the dates and duration, the tasks, and the items, each with
the WBS line it is charged to (the preliminaries line of its heading when the project has a preliminaries
section, design 2.6), the client's BOQ item that recovers it and an estimated internal cost (financial data),
which every item needs before the plan is submitted. Approval runs through the engine (sequence 44): the project
manager reviews a plan someone else prepared, Finance reviews one above the amount band, and a Construction
Director approves, which is the plan's own approval. Where no rule applies, a Director who did not submit the
plan approves it. A company with no rule for plans gets the recommended ones with its first plan (critique 14).

"Create requests" (the project's manager or a Director, on an approved plan):
- machines and items lent to projects become one equipment and tool request, raised from the plan and
  submitted at once, with each machine's operator and fuel. Its project manager's review is skipped by its step
  condition, since the plan's approvers approved the need; sourcing, the Director's capital step and the
  releasing project's consent still run. Sent back to draft, its lines may change, so it loses that exemption;
- what is bought for the site (consumables, services such as fees and utility connections) becomes draft
  requisitions, one per WBS line, which procurement prices and submits under the usual rules. Services never
  go through an equipment request (critique 55), and permits are tasks;
- removal items wait for demobilisation, which raises them (plan M4, demobilisation.py).

Tasks complete themselves from the records that prove them, where such records exist: the site store created,
a performance bond or advance payment guarantee recorded, the advance invoiced, the project team assigned on
the set-up checklist. The others are marked done by the project manager, a planner, a Director or the team the
task names, with evidence where the task asks for it; the project manager or a Director marks a task not
applicable, with the reason. A permit task keeps the permit's reference until the permit and expiry register of
roadmap phase 3 exists; no register is built here.

The set-up checklist's sixth step, "Mobilise", follows contract activation (critique 53: an advance is invoiced
only on an active contract). It is done once the plan is approved and its pre-mobilisation tasks are done.
Projects that existed before this release, and projects a Director marks as needing no plan, show it as not
applicable, so their set-up progress stays where it was.
"""
from collections import defaultdict
from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import clean_context

from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.models.foundation import PRELIMS_HEADINGS
from odoo.addons.jakh_core.workflow import has_server_defaults
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, lock_records, require_role
from odoo.addons.jakh_resources.models.diary_plant import refuse_read_only
from odoo.addons.jakh_resources.models.equipment_requests import FUEL, OPERATOR_MODES, REQUISITION_READERS, SOURCES
from odoo.addons.jakh_resources.models.equipment_requests import EquipmentRequest as BaseEquipmentRequest
from odoo.addons.jakh_resources.models.transfers import ITEM_CLASSES

MANAGER, PROJECT_MANAGER, FINANCE = 'jakh_core.group_manager', 'jakh_core.group_project_manager', 'jakh_core.group_finance'
# Who prepares and submits plans.
EDITORS = ['group_manager', 'group_project_manager', 'group_planner']
# Who decides steps of a plan's approval route: the project manager, Finance and Directors.
DECIDERS = ['group_manager', 'group_project_manager', 'group_finance']
# Who reads equipment and tool requests (jakh_resources' access rows).
REQUEST_READERS = ('jakh_core.group_technical,jakh_core.group_project_manager,jakh_core.group_manager,jakh_core.group_plant,'
                   'jakh_core.group_storekeeper,jakh_core.group_finance,jakh_core.group_planner,jakh_core.group_auditor')
CHARGES = [('fixed', 'Fixed charge'), ('time_related', 'Time-related charge'), ('removal', 'Removal charge')]
STAGES = [('pre_mobilisation', 'Pre-mobilisation'), ('establishment', 'Site establishment'), ('readiness', 'Readiness'),
          ('demobilisation', 'Demobilisation')]
CHECKS = [('none', 'Marked by hand'), ('site_store', 'Site store created'), ('performance_bond', 'Performance bond recorded'),
          ('advance_guarantee', 'Advance payment guarantee recorded'), ('advance_invoiced', 'Advance invoiced'),
          ('team_applied', 'Project team assigned'), ('insurance', 'Insurance in place'),
          ('site_permit', 'Site preparation permit'), ('structure_permit', 'Temporary structures permit'),
          ('utilities', 'Temporary utilities connected'), ('hse_plan', 'HSE plan accepted')]
# Checks a record proves: such a task completes itself.
AUTO_CHECKS = ('site_store', 'performance_bond', 'advance_guarantee', 'advance_invoiced', 'team_applied')
# Tasks that keep a permit or connection reference, for the permit and expiry register of roadmap phase 3.
PERMIT_CHECKS = ('site_permit', 'structure_permit', 'utilities')
KINDS = [('machine', 'Machine'), ('item', 'Tool or item lent'), ('purchase', 'Bought for the site')]
# Demobilising and demobilised since 1 November 2026 (plan M4, demobilisation.py).
PLAN_STATES = [('draft', 'Draft'), ('to_approve', 'Waiting for approval'), ('approved', 'Approved'), ('mobilising', 'Mobilising'),
               ('mobilised', 'Mobilised'), ('demobilising', 'Demobilising'), ('demobilised', 'Demobilised'), ('rejected', 'Rejected'),
               ('cancelled', 'Cancelled')]
APPROVED = ('approved', 'mobilising', 'mobilised', 'demobilising', 'demobilised')
CLOSED = ('rejected', 'cancelled')
TASK_STATES = [('todo', 'To do'), ('done', 'Done'), ('na', 'Not applicable')]
ITEM_STATUS = [('planned', 'To request'), ('requested', 'Requested'), ('fulfilled', 'Fulfilled'), ('cancelled', 'Cancelled'),
               ('later', 'At demobilisation')]


def item_kind(category, product):
    """Machines by category; products lent to projects; everything else is bought for the site."""
    if category:
        return 'machine'
    if product and product.sudo().categ_id._jakh_tracking_class() in ITEM_CLASSES:
        return 'item'
    return 'purchase'


def copy_translations(source, target, names):
    """Give ``target`` the values of ``source``'s translated fields in every installed language."""
    for name in names:
        values = {row['lang']: row['value'] for row in source.sudo().get_field_translations(name)[0] if row.get('value')}
        if values:
            target.sudo().update_field_translations(name, values)


class MobilisationTaskBase(models.AbstractModel):
    _name = 'jakh.mobilisation.task.base'
    _description = 'Mobilisation task fields'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    stage = fields.Selection(STAGES, string='Stage', required=True, default='pre_mobilisation')
    name = fields.Char(string='Task', required=True, translate=True)
    guidance = fields.Text(string='Guidance', translate=True)
    responsible_group_id = fields.Many2one('res.groups', string='Done by', domain="[('privilege_id', '!=', False)]",
                                           help='The team whose job it is. The project manager, a planner or a Director may also mark it.')
    evidence_required = fields.Boolean(string='Evidence needed', help='A file must be attached before the task is marked done.')
    check_code = fields.Selection(CHECKS, string='Completed by', required=True, default='none',
                                  help='Site store, guarantees, the advance invoice and the project team complete their task themselves '
                                       'once the record exists. Other tasks are marked by hand.')
    verify_with_authority = fields.Boolean(string='Verify with the authority',
                                           help='Taken from secondary sources: confirm the current requirement, its issuer and its '
                                                'documents with the authority before relying on it.')


class MobilisationItemBase(models.AbstractModel):
    _name = 'jakh.mobilisation.item.base'
    _description = 'Mobilisation item fields'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    name = fields.Char(string='Description', required=True, translate=True)
    kind = fields.Selection(KINDS, string='Kind', compute='_compute_kind', store=True)
    equipment_category_id = fields.Many2one('maintenance.equipment.category', string='Equipment category or type',
                                            help='A machine: a category, such as Temporary facilities, or a type, such as Site offices and cabins.')
    product_id = fields.Many2one('product.product', string='Product',
                                 help='An item lent to projects (returnable, serial-numbered or a tool), or a product bought for the site. '
                                      'Empty on a template: the plan names it.')
    quantity = fields.Float(string='Quantity', required=True, default=1, digits='Product Unit')
    prelims_heading = fields.Selection(PRELIMS_HEADINGS, string='Preliminaries heading', required=True, default='site_establishment')
    charge_type = fields.Selection(CHARGES, string='Charge', required=True, default='time_related',
                                   help='Fixed: once. Time-related: for its months on site. Removal: at demobilisation.')
    months = fields.Integer(string='Months', help='Months on site. Empty: the whole mobilisation.')
    preferred_source = fields.Selection(SOURCES, string='Preferred source',
                                        help='A hint for the plant team and stores, who choose the source when they source the request.')
    # A machine's operator and fuel are part of its need: the request line takes them, and so does a hire requisition.
    operator_mode = fields.Selection(OPERATOR_MODES, string='Operator', required=True, default='none',
                                     help='Our operator is labour, booked and costed through timesheets; under wet hire, the supplier\'s.')
    fuel_by = fields.Selection(FUEL, string='Fuel by', required=True, default='company')

    @api.depends('equipment_category_id', 'product_id')
    def _compute_kind(self):
        for row in self:
            row.kind = item_kind(row.equipment_category_id, row.product_id)

    @api.constrains('equipment_category_id', 'product_id', 'quantity', 'months')
    def _check_item(self):
        _ = self.env._
        for row in self:
            if row.equipment_category_id and row.product_id:
                raise ValidationError(_('%s names an equipment category or a product, not both.', row.name))
            if row.quantity <= 0 or (row.kind == 'machine' and row.quantity != int(row.quantity)):
                raise ValidationError(_('%s needs a positive quantity, and whole machines.', row.name))
            if row.months < 0:
                raise ValidationError(_('%s cannot be on site for fewer than zero months.', row.name))


class MobilisationTemplate(models.Model):
    _name = 'jakh.mobilisation.template'
    _description = 'Mobilisation template'
    _order = 'sequence, id'
    _check_company_auto = True

    name = fields.Char(string='Template', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Company', index=True, help='Empty: every company uses it.')
    note = fields.Text(string='When to use it', translate=True)
    task_ids = fields.One2many('jakh.mobilisation.template.task', 'template_id', string='Tasks', copy=True)
    item_ids = fields.One2many('jakh.mobilisation.template.item', 'template_id', string='Items', copy=True)


class MobilisationTemplateTask(models.Model):
    _name = 'jakh.mobilisation.template.task'
    _inherit = ['jakh.mobilisation.task.base']
    _description = 'Task of a mobilisation template'
    _order = 'template_id, sequence, id'

    template_id = fields.Many2one('jakh.mobilisation.template', string='Template', required=True, ondelete='cascade', index=True)


class MobilisationTemplateItem(models.Model):
    _name = 'jakh.mobilisation.template.item'
    _inherit = ['jakh.mobilisation.item.base']
    _description = 'Item of a mobilisation template'
    _order = 'template_id, sequence, id'

    template_id = fields.Many2one('jakh.mobilisation.template', string='Template', required=True, ondelete='cascade', index=True)


class MobilisationPlan(models.Model):
    _name = 'jakh.mobilisation.plan'
    _description = 'Mobilisation plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'
    # Finance, commercial and the plant team read plans without changing them, and discuss them.
    _mail_post_access = 'read'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    project_id = fields.Many2one('project.project', string='Project', required=True, index=True, tracking=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True, string='Company')
    currency_id = fields.Many2one(related='company_id.currency_id')
    contract_id = fields.Many2one('jakh.project.contract', string='Client contract', check_company=True, tracking=True,
                                  domain="[('project_id', '=', project_id)]")
    template_id = fields.Many2one('jakh.mobilisation.template', string='Template', check_company=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', check_company=True,
                             domain="[('project_id', '=', project_id), ('state', '=', 'released'), ('jakh_is_summary', '=', False)]",
                             help='Items whose heading has no preliminaries WBS line of its own are charged here.')
    mobilisation_date = fields.Date(string='Mobilise on', required=True, default=fields.Date.context_today, tracking=True)
    duration_months = fields.Integer(string='Months on site', required=True, default=12, tracking=True)
    demobilisation_date = fields.Date(string='Demobilise by', compute='_compute_demobilisation_date', store=True, readonly=False,
                                      tracking=True, help='Mobilisation date plus its months; change it if the site closes on another day.')
    state = fields.Selection(PLAN_STATES, string='Status', required=True, default='draft', readonly=True, tracking=True, index=True, copy=False)
    task_ids = fields.One2many('jakh.mobilisation.task', 'plan_id', string='Tasks', copy=True)
    item_ids = fields.One2many('jakh.mobilisation.item', 'plan_id', string='Items', copy=True)
    progress = fields.Integer(string='Tasks done (%)', compute='_compute_progress',
                              help='Pre-mobilisation, site establishment and readiness tasks done or not applicable.')
    pre_mobilisation_done = fields.Boolean(string='Pre-mobilisation done', compute='_compute_progress')
    estimated_cost = fields.Monetary(string='Estimated internal cost', compute='_compute_amounts', store=True, groups=FINANCIAL)
    client_value = fields.Monetary(string='Client value', compute='_compute_client_value', groups=FINANCIAL,
                                   help="The value of the client's BOQ items the items are recovered through.")
    note = fields.Text(string='Notes')
    submitted_by = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    submitted_at = fields.Datetime(string='Submitted on', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Approved by', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Approved on', readonly=True, copy=False)
    requested_by = fields.Many2one('res.users', string='Requests raised by', readonly=True, copy=False)
    requested_at = fields.Datetime(string='Requests raised on', readonly=True, copy=False)
    equipment_request_ids = fields.One2many('jakh.equipment.request', 'mobilisation_plan_id', string='Equipment and tool requests',
                                            groups=REQUEST_READERS)
    purchase_request_ids = fields.Many2many('jakh.purchase.request', string='Requisitions', compute='_compute_purchase_requests',
                                            groups=REQUISITION_READERS)

    _server_fields = {'name', 'state', 'submitted_by', 'submitted_at', 'approved_by', 'approved_at', 'requested_by', 'requested_at'}
    _one_open_plan = models.UniqueIndex("(project_id) WHERE state NOT IN ('rejected', 'cancelled')",
                                        'A project has one mobilisation plan at a time: cancel the other one first.')

    @api.depends('mobilisation_date', 'duration_months')
    def _compute_demobilisation_date(self):
        for plan in self:
            if plan.mobilisation_date and plan.duration_months > 0:
                plan.demobilisation_date = plan.mobilisation_date + relativedelta(months=plan.duration_months) - timedelta(days=1)
            else:
                plan.demobilisation_date = plan.demobilisation_date or plan.mobilisation_date

    @api.depends('task_ids.state', 'task_ids.stage', 'task_ids.check_code')
    def _compute_progress(self):
        for plan in self:
            tasks = plan.task_ids.filtered(lambda task: task.stage != 'demobilisation')
            states = tasks.mapped('effective_state')
            open_tasks = len([state for state in states if state != 'na'])
            done = len([state for state in states if state == 'done'])
            plan.progress = round(100 * done / open_tasks) if open_tasks else (100 if tasks else 0)
            plan.pre_mobilisation_done = all(task.effective_state in ('done', 'na')
                                             for task in plan.task_ids.filtered(lambda task: task.stage == 'pre_mobilisation'))

    @api.depends('item_ids.estimated_cost')
    def _compute_amounts(self):
        for plan in self:
            plan.estimated_cost = sum(plan.item_ids.mapped('estimated_cost'))

    def _compute_client_value(self):
        for plan in self:
            lines = plan.sudo().item_ids.contract_line_id
            plan.client_value = sum(line.quantity * line.unit_price for line in lines)

    def _compute_purchase_requests(self):
        for plan in self:
            plan.purchase_request_ids = plan.sudo().item_ids.purchase_line_id.request_id

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, EDITORS)
        refuse_read_only(self.env)
        # Defaults from the caller's context count as values: they would be applied after this check.
        if (any(set(values) & (self._server_fields - {'name'}) for values in values_list)
                or has_server_defaults(self.env, self._server_fields - {'name'})):
            raise AccessError(self.env._('The status of a mobilisation plan is set by its actions.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.mobilisation.plan') or self.env._('New')
        plans = super().create(values_list)
        plans.project_id._jakh_assert_open()
        return plans

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The status of a mobilisation plan is set by its actions.'))
            require_role(self.env, EDITORS)
            if self.filtered(lambda plan: plan.state != 'draft') and set(values) - {'message_main_attachment_id', 'note'}:
                raise UserError(self.env._('Only a draft mobilisation plan changes; send it back to draft first.'))
            self.project_id._jakh_assert_open()
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda plan: plan.state != 'draft'):
            raise UserError(self.env._('Only a draft mobilisation plan can be deleted; cancel the others.'))
        return super().unlink()

    @api.constrains('project_id', 'contract_id', 'wbs_id', 'mobilisation_date', 'demobilisation_date', 'duration_months')
    def _check_plan(self):
        _ = self.env._
        for plan in self:
            if plan.contract_id and plan.contract_id.project_id != plan.project_id:
                raise ValidationError(_('Choose a contract of the plan\'s project.'))
            if plan.wbs_id and plan.wbs_id.project_id != plan.project_id:
                raise ValidationError(_('Choose a WBS line of the plan\'s project.'))
            if plan.duration_months <= 0:
                raise ValidationError(_('A mobilisation plan is for at least one month on site.'))
            if plan.demobilisation_date and plan.demobilisation_date < plan.mobilisation_date:
                raise ValidationError(_('Demobilise on or after the mobilisation date.'))

    @api.onchange('project_id')
    def _onchange_project(self):
        if self.contract_id.project_id != self.project_id:
            contracts = self.env['jakh.project.contract'].search([('project_id', '=', self.project_id.id)]) if self.project_id else False
            self.contract_id = (contracts.filtered(lambda contract: contract.state == 'active') or contracts)[:1] if contracts else False
        if self.wbs_id.project_id != self.project_id:
            self.wbs_id = False

    # Who acts.

    def _jakh_is_project_manager(self):
        self.ensure_one()
        user = self.env.user
        return user.has_group(MANAGER) or (user.has_group(PROJECT_MANAGER) and user == self.project_id.sudo().user_id)

    def _jakh_check_project_manager(self):
        for plan in self:
            if not plan._jakh_is_project_manager():
                raise AccessError(self.env._('The project\'s manager or a Director does this on %s.', plan.name))

    def _jakh_transition(self, **values):
        """Write workflow values as superuser after the caller's checks, and audit them for the real user."""
        details = {key: (value.id if isinstance(value, models.BaseModel) else fields.Datetime.to_string(value)
                         if isinstance(value, datetime) else value) for key, value in values.items()}
        for plan in self:
            super(MobilisationPlan, plan.sudo()).write(values)
            self.env['jakh.audit.event']._append(plan.company_id, 'mobilisation_plan.' + plan.state, plan, details)
        return True

    def _jakh_engine_decided(self, state):
        """Whether the approval rules' route of the current submission ended in ``state``."""
        self.ensure_one()
        return bool(self.env['jakh.approval.request'].sudo().search_count([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', state),
            ('submitted_at', '>=', self.submitted_at)]))

    # Template.

    def _jakh_heading_wbs(self, heading):
        """The project's preliminaries WBS line for ``heading``, else the plan's own WBS line."""
        self.ensure_one()
        line = self.env['jakh.wbs'].search([
            ('project_id', '=', self.project_id.id), ('jakh_is_prelims', '=', True), ('prelims_heading', '=', heading),
            ('jakh_is_summary', '=', False), ('state', '=', 'released')], order='code, id', limit=1)
        return line or self.wbs_id

    def action_load_template(self):
        """Replace the tasks and items of a draft plan by its template's, in every installed language."""
        require_role(self.env, EDITORS)
        refuse_read_only(self.env)
        for plan in self:
            if plan.state != 'draft':
                raise UserError(self.env._('Load a template into a draft plan.'))
            template = plan.template_id
            if not template:
                raise UserError(self.env._('Choose the template first.'))
            # Marked tasks are refused here (reopen them first); open tasks take their evidence with them.
            plan.task_ids.unlink()
            plan.item_ids.unlink()
            for row in template.task_ids:
                task = self.env['jakh.mobilisation.task'].create({
                    'plan_id': plan.id, 'sequence': row.sequence, 'stage': row.stage, 'name': row.name, 'guidance': row.guidance,
                    'responsible_group_id': row.responsible_group_id.id, 'evidence_required': row.evidence_required,
                    'check_code': row.check_code, 'verify_with_authority': row.verify_with_authority})
                copy_translations(row, task, ('name', 'guidance'))
            for row in template.item_ids:
                wbs = plan._jakh_heading_wbs(row.prelims_heading)
                contract_line = self.env['jakh.project.contract.line'].search([
                    ('contract_id', '=', plan.contract_id.id), ('wbs_id', '=', wbs.id)], limit=1) if wbs and plan.contract_id else False
                item = self.env['jakh.mobilisation.item'].create({
                    'plan_id': plan.id, 'sequence': row.sequence, 'name': row.name, 'equipment_category_id': row.equipment_category_id.id,
                    'product_id': row.product_id.id, 'quantity': row.quantity, 'prelims_heading': row.prelims_heading,
                    'charge_type': row.charge_type, 'months': row.months, 'preferred_source': row.preferred_source,
                    'operator_mode': row.operator_mode, 'fuel_by': row.fuel_by,
                    'wbs_id': wbs.id, 'contract_line_id': contract_line.id if contract_line else False})
                copy_translations(row, item, ('name',))
            plan.message_post(body=self.env._('Tasks and items loaded from template %s.', template.name))
        return True

    # Approval.

    def _jakh_check_ready(self):
        """What a plan needs before it is submitted or approved."""
        self.ensure_one()
        _ = self.env._
        self.project_id._jakh_assert_open()
        if not self.task_ids and not self.item_ids:
            raise UserError(_('Add the tasks and items of %s, or load them from a template.', self.name))
        for item in self.item_ids:
            if not item.wbs_id or item.wbs_id.state != 'released' or item.wbs_id.project_id != self.project_id:
                raise UserError(_('Charge %s to a released WBS line of the project.', item.name))
            if item.kind == 'purchase' and not item.product_id and item.charge_type != 'removal':
                raise UserError(_('Choose the product to buy for %s, or make it a task.', item.name))
            # The estimated internal cost decides whether Finance reviews the plan, so no item goes uncosted.
            if self.currency_id.compare_amounts(item.sudo().unit_cost, 0) <= 0:
                raise UserError(_('Give the estimated unit cost of %s: the plan\'s approval route depends on its estimated internal cost.',
                                  item.name))

    def action_submit(self):
        require_role(self.env, EDITORS)
        refuse_read_only(self.env)
        for plan in self:
            lock_records(plan)
            if plan.state != 'draft':
                raise UserError(self.env._('Submit a draft mobilisation plan.'))
            plan._jakh_check_ready()
            plan._jakh_transition(state='to_approve', submitted_by=self.env.user, submitted_at=fields.Datetime.now(),
                                  approved_by=False, approved_at=False)
            plan.message_post(body=self.env._('Submitted for approval.'))
        return True

    def action_approve(self):
        """The plan's own approval: by a Construction Director, the last step of its route, or where no rule
        applies a Director who did not submit it."""
        require_role(self.env, ['group_manager'])
        refuse_read_only(self.env)
        user = self.env.user
        for plan in self:
            lock_records(plan, budget=True)
            if plan.state != 'to_approve':
                raise UserError(self.env._('Approve a plan waiting for approval.'))
            if not plan._jakh_engine_decided('approved') and user == plan.submitted_by:
                raise AccessError(self.env._('You submitted %s, so another Construction Director approves it.', plan.name))
            plan._jakh_check_ready()
            plan._jakh_transition(state='approved', approved_by=user, approved_at=fields.Datetime.now())
            plan.message_post(body=self.env._('Approved. The project manager raises its requests.'))
        return True

    def _jakh_check_decider(self):
        """Who rejects or sends back a plan outside an approval route: a Director or the project's manager."""
        for plan in self:
            if plan._jakh_pending_request():
                raise UserError(self.env._('%s waits in its approval route: return or reject it there.', plan.name))
            plan._jakh_check_project_manager()

    def action_reject(self):
        require_role(self.env, DECIDERS)
        refuse_read_only(self.env)
        for plan in self:
            lock_records(plan, budget=True)
            if plan.state != 'to_approve':
                raise UserError(self.env._('Reject a plan waiting for approval.'))
            if not plan._jakh_engine_decided('rejected'):
                plan._jakh_check_decider()
            plan._jakh_transition(state='rejected')
            plan.message_post(body=self.env._('Rejected.'))
        return True

    def action_return_to_draft(self):
        require_role(self.env, DECIDERS)
        refuse_read_only(self.env)
        for plan in self:
            lock_records(plan, budget=True)
            if plan.state != 'to_approve':
                raise UserError(self.env._('Only a plan waiting for approval goes back to draft.'))
            if not plan._jakh_engine_decided('returned'):
                plan._jakh_check_decider()
            plan._jakh_transition(state='draft', submitted_by=False, submitted_at=False)
            plan.message_post(body=self.env._('Sent back to draft for changes.'))
        return True

    def action_cancel(self):
        """Cancel a plan whose requests are not raised yet; raised requests are cancelled on their own documents."""
        refuse_read_only(self.env)
        for plan in self:
            lock_records(plan, budget=True)
            plan._jakh_check_project_manager()
            if plan.state not in ('draft', 'to_approve', 'approved'):
                raise UserError(self.env._('%s has raised its requests: cancel them on their own documents.', plan.name))
            pending = self.env['jakh.approval.request'].sudo().search([('res_model', '=', plan._name), ('res_id', '=', plan.id),
                                                                       ('state', '=', 'pending')])
            pending.write({'state': 'cancelled', 'step_id': False})
            pending._notify()
            plan._jakh_transition(state='cancelled')
            plan.message_post(body=self.env._('Cancelled by %s.', self.env.user.name))
        return True

    # Requests (critique 55: services go straight to requisitions or tasks).

    def action_create_requests(self):
        """Raise what the approved plan needs, as the project's manager or a Director with their own rights: one
        equipment and tool request for machines and items lent to projects, submitted at once, and draft
        requisitions for what is bought for the site. Removal items wait for demobilisation."""
        refuse_read_only(self.env)
        _ = self.env._
        user = self.env.user
        # What it creates takes no defaults from the caller's screen.
        for plan in self.with_context(clean_context(self.env.context)):
            lock_records(plan)
            plan._jakh_check_project_manager()
            if plan.state != 'approved':
                raise UserError(_('Raise the requests of an approved mobilisation plan.'))
            plan.project_id._jakh_assert_open()
            items = plan.item_ids.filtered(lambda item: item.charge_type != 'removal' and not item.request_line_id
                                           and not item.purchase_line_id)
            lent = items.filtered(lambda item: item.kind in ('machine', 'item'))
            documents = []
            if lent:
                documents.append(plan._jakh_raise_request(lent))
            documents += plan._jakh_raise_requisitions(items - lent)
            plan._jakh_transition(state='mobilising', requested_by=user, requested_at=fields.Datetime.now())
            self.env['jakh.audit.event']._append(plan.company_id, 'mobilisation_plan.requests', plan, {
                'documents': ['%s,%s' % (document._name, document.id) for document in documents]})
            names = ', '.join(document.display_name for document in documents) or _('nothing to request')
            plan.message_post(body=_('Requests raised by %(user)s: %(documents)s.', user=user.name, documents=names))
        return True

    def _jakh_raise_request(self, items, dates=None):
        """One equipment and tool request for ``items``, raised from the plan and submitted: its need was approved
        on the plan, so its project manager's review is skipped (its step condition). ``dates`` maps an item to the
        (first, last) day it is asked for, at demobilisation; otherwise its own dates."""
        self.ensure_one()
        _ = self.env._
        dates = dates or {}
        reason = (_('Demobilisation of mobilisation plan %s.', self.name) if dates
                  else _('Site establishment of mobilisation plan %s.', self.name))
        request = self.env['jakh.equipment.request'].create({
            'project_id': self.project_id.id, 'wbs_id': (self.wbs_id or items[:1].wbs_id).id,
            'required_date': min(dates[item][0] if item in dates else item.date_from for item in items),
            'reason': reason})
        # The link is the request's origin, and the approved need skips the need review: only the server sets them. The
        # request goes straight to approval, so its lines stay the plan's until it is sent back to draft.
        request.sudo().write({'mobilisation_plan_id': self.id, 'plan_need_approved': True})
        Line = self.env['jakh.equipment.request.line']
        for item in items:
            line = Line.create(item._jakh_request_line_values(request, dates.get(item)))
            super(MobilisationItem, item.sudo()).write({'request_line_id': line.id})
        request.action_submit()
        request.message_post(body=_('Raised from mobilisation plan %s, whose approvers approved what it needs.', self.name))
        return request

    def _jakh_raise_requisitions(self, items, required=None):
        """Draft requisitions for what is bought for the site, one per WBS line; procurement prices and submits them.
        ``required``: the day they are needed, at demobilisation; otherwise the items' first day."""
        self.ensure_one()
        groups = defaultdict(lambda: self.env['jakh.mobilisation.item'])
        for item in items:
            groups[item.wbs_id] |= item
        Requisition = self.env['jakh.purchase.request']
        Line = self.env['jakh.purchase.request.line']
        made = []
        for wbs, group in groups.items():
            requisition = Requisition.create({
                'name': '%s · %s' % (self.name, wbs.code or wbs.name), 'project_id': self.project_id.id, 'wbs_id': wbs.id,
                'required_date': required or min(group.mapped('date_from')), 'material_plan_reference': self.name})
            for item in group:
                line = Line.create(item._jakh_requisition_line_values(requisition))
                super(MobilisationItem, item.sudo()).write({'purchase_line_id': line.id})
            requisition.message_post(body=self.env._(
                'Raised for mobilisation plan %(plan)s by %(user)s. Procurement prices it and submits it for approval.',
                plan=self.name, user=self.env.user.name))
            made.append(requisition)
        return made

    def action_mark_mobilised(self):
        """The site is established: every mobilisation task done or not applicable, every requested item fulfilled
        or cancelled."""
        refuse_read_only(self.env)
        _ = self.env._
        for plan in self:
            lock_records(plan)
            plan._jakh_check_project_manager()
            if plan.state != 'mobilising':
                raise UserError(_('Mark a mobilising plan mobilised.'))
            tasks = plan.task_ids.filtered(lambda task: task.stage != 'demobilisation' and task.effective_state == 'todo')
            if tasks:
                raise UserError(_('Tasks still to do: %s.', ', '.join(tasks.mapped('name'))))
            items = plan.item_ids.filtered(lambda item: item.status in ('planned', 'requested'))
            if items:
                raise UserError(_('Items not fulfilled yet: %s.', ', '.join(items.mapped('name'))))
            plan._jakh_transition(state='mobilised')
            plan.message_post(body=_('Mobilised.'))
        return True


class MobilisationPlanApproval(models.Model):
    """Mobilisation plans follow JAKH approval rules (sequence 44). The final decision is a Construction
    Director's: it is the plan's own approval."""
    _name = 'jakh.mobilisation.plan'
    _inherit = ['jakh.approval.mixin', 'jakh.mobilisation.plan']
    _jakh_approval = {'groups': (MANAGER,), 'waiting': ('to_approve',), 'amount': True, 'project': 'project_id',
                      'reject': True, 'return': 'action_return_to_draft', 'sequence': 44}

    def _jakh_approval_amount(self):
        """The plan's estimated internal cost."""
        self.ensure_one()
        return self.sudo().estimated_cost

    def _jakh_approval_conditions(self):
        return [('mobilisation_pm_review', self.env._('Prepared by someone other than the project manager'))]

    def _jakh_approval_step_applies(self, code):
        if code == 'mobilisation_pm_review':
            plan = self.sudo()
            return plan.submitted_by != plan.project_id.user_id
        return super()._jakh_approval_step_applies(code)

    def _jakh_start_approval(self):
        # A company with no rule for mobilisation plans gets the recommended ones with its first plan (critique 14).
        # A rule a manager archived or changed is left as it is.
        Rule = self.env['jakh.approval.rule'].sudo().with_context(active_test=False)
        for company in self.mapped('company_id'):
            if not Rule.search_count([('document_model', '=', self._name), ('company_id', '=', company.id)]):
                for values in Rule._jakh_recommended_rules().get(self._name, []):
                    rule = Rule.with_company(company).create({**values, 'document_model': self._name, 'company_id': company.id})
                    rule.message_post(body=self.env._('Loaded with the first mobilisation plan, as %s had no rule for them. '
                                                      'Change or archive it to route plans otherwise.', company.name))
        return super()._jakh_start_approval()


class MobilisationTask(models.Model):
    _name = 'jakh.mobilisation.task'
    _inherit = ['jakh.mobilisation.task.base']
    _description = 'Task of a mobilisation plan'
    _order = 'plan_id, sequence, id'
    _check_company_auto = True

    plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', required=True, ondelete='cascade', index=True)
    project_id = fields.Many2one(related='plan_id.project_id', store=True, string='Project')
    company_id = fields.Many2one(related='plan_id.company_id', store=True, string='Company')
    plan_state = fields.Selection(related='plan_id.state', string='Plan status')
    # "state" is what the attachment lock reads: evidence is locked once the task is done or not applicable.
    state = fields.Selection(TASK_STATES, string='Marked', required=True, default='todo', readonly=True, copy=False)
    effective_state = fields.Selection(TASK_STATES, string='Status', compute='_compute_effective_state',
                                       help='Done when marked done, or when the record that proves it exists.')
    check_detail = fields.Char(string='Found', compute='_compute_effective_state')
    done_by = fields.Many2one('res.users', string='Marked by', readonly=True, copy=False)
    done_on = fields.Date(string='Marked on', readonly=True, copy=False)
    note = fields.Text(string='Note', copy=False, help='What was done, or why the task does not apply.')
    attachment_ids = fields.Many2many('ir.attachment', 'jakh_mobilisation_task_attachment_rel', 'task_id', 'attachment_id',
                                      string='Evidence', copy=False)
    permit_reference = fields.Char(string='Permit or connection reference', copy=False,
                                   help='Its number from the authority. The permit and expiry register (roadmap phase 3) will hold '
                                        'permits; until then the reference stays here.')

    _server_fields = {'state', 'done_by', 'done_on'}
    _evidence_fields = {'note', 'attachment_ids', 'permit_reference'}

    @api.depends('state', 'check_code')
    def _compute_effective_state(self):
        # Records that prove a task (a store, a guarantee) are read when the task is shown, not watched.
        for task in self:
            detail = task._jakh_check_record() if task.check_code in AUTO_CHECKS and task.state == 'todo' else False
            task.check_detail = detail or False
            task.effective_state = 'done' if detail else task.state

    def _jakh_check_record(self):
        """The record that proves this task, in words, or False. Read as superuser: a status, never an amount."""
        self.ensure_one()
        _ = self.env._
        project = self.sudo().plan_id.project_id
        if not project:
            return False
        if self.check_code == 'site_store':
            return project.jakh_warehouse_id and _('Site store %s', project.jakh_warehouse_id.name)
        if self.check_code in ('performance_bond', 'advance_guarantee'):
            guarantee = self.env['jakh.bank.guarantee'].sudo().search([
                ('project_id', '=', project.id), ('kind', '=', 'performance' if self.check_code == 'performance_bond' else 'advance'),
                ('direction', '=', 'issued'), ('state', 'in', ('active', 'released', 'claimed', 'expired'))], limit=1)
            return guarantee and _('Guarantee %s', guarantee.name)
        if self.check_code == 'advance_invoiced':
            advance = self.env['jakh.contract.cash.document'].sudo().search([
                ('project_id', '=', project.id), ('kind', '=', 'advance'), ('state', '=', 'invoiced')], limit=1)
            return advance and _('Advance %s invoiced', advance.name)
        if self.check_code == 'team_applied':
            # A set-up started from a won tender reaches its project through the estimate handed over (_jakh_project).
            setup = self.env['jakh.project.onboarding'].sudo().search([
                ('team_applied', '=', True), '|', ('project_id', '=', project.id),
                '&', ('project_id', '=', False), ('estimate_id.project_id', '=', project.id)], limit=1)
            return setup and _('Team assigned on the set-up checklist')
        return False

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            refuse_read_only(self.env)
            if any(set(values) & self._server_fields for values in values_list) or has_server_defaults(self.env, self._server_fields):
                raise AccessError(self.env._('A task is marked through its buttons.'))
            require_role(self.env, EDITORS)
            plans = self.env['jakh.mobilisation.plan'].browse({values.get('plan_id') for values in values_list if values.get('plan_id')})
            if plans.filtered(lambda plan: plan.state != 'draft'):
                raise UserError(self.env._('Tasks are added to a draft mobilisation plan.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('A task is marked through its buttons.'))
            definition = set(values) - self._evidence_fields - {'message_main_attachment_id'}
            for task in self:
                if definition:
                    require_role(self.env, EDITORS)
                    if task.plan_id.state != 'draft':
                        raise UserError(self.env._('The tasks of a draft mobilisation plan change; mark the others done or not applicable.'))
                if set(values) & self._evidence_fields:
                    task._jakh_check_doer()
                    if task.state != 'todo':
                        raise UserError(self.env._('%s is marked: reopen it to change its evidence.', task.name))
        return super().write(values)

    def unlink(self):
        if not self.env.su:
            require_role(self.env, EDITORS)
            if self.plan_id.filtered(lambda plan: plan.state != 'draft'):
                raise UserError(self.env._('Tasks are removed from a draft mobilisation plan.'))
        marked = self.filtered(lambda task: task.state != 'todo')
        if marked:
            raise UserError(self.env._('“%s” is marked: reopen it before removing it, so its evidence goes with it.', marked[0].name))
        # Its evidence goes first, while the controlled-file check still finds the open task it belongs to.
        self.env['ir.attachment'].sudo().search([('res_model', '=', self._name), ('res_id', 'in', self.ids)]).unlink()
        return super().unlink()

    def action_open(self):
        """The task in its own form, for the team that does it: its note, evidence, reference and buttons."""
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.name}

    def _jakh_may_do(self):
        """Who marks the task: the project's manager, a planner, a Director, or the team the task names."""
        self.ensure_one()
        user = self.env.user
        return bool(self.plan_id._jakh_is_project_manager() or user.has_group('jakh_core.group_planner')
                    or (self.responsible_group_id and self.responsible_group_id in user.all_group_ids))

    def _jakh_check_doer(self):
        for task in self:
            if not task._jakh_may_do():
                raise AccessError(self.env._('The project manager, a planner, a Director or the team it names marks “%s”.', task.name))
            if task.plan_id.state in CLOSED:
                raise UserError(self.env._('%s is closed: its tasks no longer change.', task.plan_id.name))

    def _jakh_mark(self, state, event):
        now = fields.Date.context_today(self)
        for task in self:
            super(MobilisationTask, task.sudo()).write({'state': state, 'done_by': self.env.user.id if state != 'todo' else False,
                                                       'done_on': now if state != 'todo' else False})
            self.env['jakh.audit.event']._append(task.company_id, 'mobilisation_task.' + event, task, {
                'plan': task.plan_id.id, 'check': task.check_code, 'note': task.note or '', 'evidence': task.attachment_ids.ids,
                'reference': task.permit_reference or ''})
            labels = dict(self._fields['state']._description_selection(self.env))
            task.plan_id.sudo().message_post(body=self.env._('“%(task)s”: %(state)s by %(user)s.', task=task.name, state=labels[state],
                                                             user=self.env.user.name), author_id=self.env.user.partner_id.id)

    def action_mark_done(self):
        """Mark a task done by hand, with its evidence where it asks for it. A task a record proves completes itself."""
        refuse_read_only(self.env)
        _ = self.env._
        for task in self:
            lock_records(task.plan_id, budget=True)
            task._jakh_check_doer()
            if task.state != 'todo':
                raise UserError(_('%s is already marked.', task.name))
            if task.check_code in AUTO_CHECKS:
                label = dict(self._fields['check_code']._description_selection(self.env))[task.check_code]
                raise UserError(_('“%(task)s” completes itself once this is true: %(check)s. Mark it not applicable if it is not '
                                  'used on this project.', task=task.name, check=label))
            if task.check_code in PERMIT_CHECKS and not task.permit_reference:
                raise UserError(_('Give the permit or connection reference of “%s”.', task.name))
            if task.evidence_required:
                # Files uploaded before the task was saved become its own, so the lock on its evidence applies to them.
                claim_photos(task, 'attachment_ids')
                if not task.attachment_ids:
                    raise UserError(_('Attach the evidence of “%s”.', task.name))
                if task.sudo().attachment_ids.filtered(lambda file: (file.res_model, file.res_id) != (task._name, task.id)):
                    raise UserError(_('Attach the evidence to the task itself: a file that belongs to another record is not locked '
                                      'with it.'))
            task._jakh_mark('done', 'done')
        return True

    def action_mark_na(self):
        """The project's manager or a Director marks a task not applicable, with the reason in its note."""
        refuse_read_only(self.env)
        for task in self:
            lock_records(task.plan_id, budget=True)
            task.plan_id._jakh_check_project_manager()
            task._jakh_check_doer()
            if task.state != 'todo':
                raise UserError(self.env._('%s is already marked.', task.name))
            if not (task.note or '').strip():
                raise UserError(self.env._('Write in the note why “%s” does not apply.', task.name))
            task._jakh_mark('na', 'not_applicable')
        return True

    def action_reopen(self):
        """The project's manager or a Director reopens a marked task, to correct it."""
        refuse_read_only(self.env)
        for task in self:
            lock_records(task.plan_id, budget=True)
            task.plan_id._jakh_check_project_manager()
            task._jakh_check_doer()
            if task.state == 'todo':
                raise UserError(self.env._('%s is not marked.', task.name))
            task._jakh_mark('todo', 'reopened')
        return True


class MobilisationItem(models.Model):
    _name = 'jakh.mobilisation.item'
    _inherit = ['jakh.mobilisation.item.base']
    _description = 'Item of a mobilisation plan'
    _order = 'plan_id, sequence, id'
    _check_company_auto = True

    plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', required=True, ondelete='cascade', index=True)
    project_id = fields.Many2one(related='plan_id.project_id', store=True, string='Project')
    company_id = fields.Many2one(related='plan_id.company_id', store=True, string='Company')
    currency_id = fields.Many2one(related='company_id.currency_id')
    plan_state = fields.Selection(related='plan_id.state', string='Plan status')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', check_company=True,
                             domain="[('project_id', '=', project_id), ('state', '=', 'released'), ('jakh_is_summary', '=', False)]",
                             help='The preliminaries line of its heading where the project has one; its cost is charged here.')
    contract_line_id = fields.Many2one('jakh.project.contract.line', string='Client BOQ item', check_company=True,
                                       domain="[('contract_id.project_id', '=', project_id)]",
                                       help="The client's priced item that recovers it, if any.")
    date_from = fields.Date(string='From', compute='_compute_dates', store=True, readonly=False)
    date_to = fields.Date(string='Until', compute='_compute_dates', store=True, readonly=False)
    unit_cost = fields.Monetary(string='Estimated unit cost', groups=FINANCIAL,
                                help='Internal cost per unit and month for a time-related item, per unit otherwise.')
    estimated_cost = fields.Monetary(string='Estimated internal cost', compute='_compute_estimated_cost', store=True, groups=FINANCIAL)
    client_value = fields.Monetary(string='Client value', compute='_compute_client_value', groups=FINANCIAL,
                                   help="The value of the client's BOQ item that recovers it.")
    # What the plan raised is cancelled on its own document, never deleted: the item then shows it cancelled. A link
    # that vanished would put the item back to "To request" on a plan that raises nothing again.
    request_line_id = fields.Many2one('jakh.equipment.request.line', string='Request line', readonly=True, copy=False,
                                      index='btree_not_null', ondelete='restrict', groups=REQUEST_READERS)
    purchase_line_id = fields.Many2one('jakh.purchase.request.line', string='Requisition line', readonly=True, copy=False,
                                       index='btree_not_null', ondelete='restrict', groups=REQUISITION_READERS)
    status = fields.Selection(ITEM_STATUS, string='Progress', compute='_compute_status', compute_sudo=True)
    chosen_source = fields.Selection(SOURCES, string='Source', compute='_compute_status', compute_sudo=True,
                                     help='The source the plant team or stores chose on the request.')

    _server_fields = {'request_line_id', 'purchase_line_id'}

    @api.depends('plan_id.mobilisation_date', 'plan_id.demobilisation_date', 'plan_id.duration_months', 'months')
    def _compute_dates(self):
        for item in self:
            plan = item.plan_id
            start, end = plan.mobilisation_date, plan.demobilisation_date
            if start and item.months and item.months < plan.duration_months:
                end = min(end or start, start + relativedelta(months=item.months) - timedelta(days=1))
            item.date_from, item.date_to = start, end

    def _jakh_months(self):
        """Months on site for the cost estimate and a requisition: its own, at most the plan's (its dates stop at the
        plan's end), or the plan's."""
        self.ensure_one()
        months = self.plan_id.duration_months
        return min(self.months, months) if self.months and months else self.months or months

    @api.depends('quantity', 'unit_cost', 'charge_type', 'months', 'plan_id.duration_months')
    def _compute_estimated_cost(self):
        for item in self:
            months = item._jakh_months() if item.charge_type == 'time_related' else 1
            item.estimated_cost = item.currency_id.round(item.quantity * item.unit_cost * months) if item.currency_id else 0.0

    def _compute_client_value(self):
        for item in self:
            line = item.sudo().contract_line_id
            item.client_value = line.quantity * line.unit_price if line else 0.0

    def _compute_status(self):
        for item in self:
            line, purchase = item.request_line_id, item.purchase_line_id
            item.chosen_source = line.source or False
            if line:
                cancelled = line.cancelled or line.request_id.state in ('rejected', 'cancelled')
                item.status = 'cancelled' if cancelled else 'fulfilled' if line.fulfilled else 'requested'
            elif purchase:
                state = purchase.request_id.state
                item.status = 'cancelled' if state == 'cancelled' else 'fulfilled' if state in ('approved', 'released') else 'requested'
            else:
                item.status = 'later' if item.charge_type == 'removal' else 'planned'

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            refuse_read_only(self.env)
            if any(set(values) & self._server_fields for values in values_list) or has_server_defaults(self.env, self._server_fields):
                raise AccessError(self.env._('The requests of an item are raised by its plan.'))
            require_role(self.env, EDITORS)
            plans = self.env['jakh.mobilisation.plan'].browse({values.get('plan_id') for values in values_list if values.get('plan_id')})
            if plans.filtered(lambda plan: plan.state != 'draft'):
                raise UserError(self.env._('Items are added to a draft mobilisation plan.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The requests of an item are raised by its plan.'))
            require_role(self.env, EDITORS)
            if self.plan_id.filtered(lambda plan: plan.state != 'draft'):
                raise UserError(self.env._('The items of a draft mobilisation plan change.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su:
            require_role(self.env, EDITORS)
            if self.plan_id.filtered(lambda plan: plan.state != 'draft'):
                raise UserError(self.env._('Items are removed from a draft mobilisation plan.'))
        return super().unlink()

    @api.constrains('plan_id', 'wbs_id', 'contract_line_id', 'date_from', 'date_to')
    def _check_plan_item(self):
        _ = self.env._
        for item in self.sudo():
            if item.wbs_id and item.wbs_id.project_id != item.plan_id.project_id:
                raise ValidationError(_('Charge %s to a WBS line of the plan\'s project.', item.name))
            if item.contract_line_id and item.contract_line_id.contract_id.project_id != item.plan_id.project_id:
                raise ValidationError(_('Recover %s through a BOQ item of the plan\'s project.', item.name))
            if item.date_from and item.date_to and item.date_to < item.date_from:
                raise ValidationError(_('%s ends on or after its first day.', item.name))

    @api.onchange('prelims_heading')
    def _onchange_heading(self):
        if self.plan_id and self.prelims_heading:
            self.wbs_id = self.plan_id._jakh_heading_wbs(self.prelims_heading)

    def _jakh_specification(self):
        """What the item is for, in words, for the request or requisition line."""
        self.ensure_one()
        _ = self.env._
        labels = lambda field: dict(self._fields[field]._description_selection(self.env))
        parts = [self.name, labels('prelims_heading')[self.prelims_heading], labels('charge_type')[self.charge_type]]
        if self.preferred_source:
            parts.append(_('Preferred source: %s', labels('preferred_source')[self.preferred_source]))
        return ' · '.join(parts)

    def _jakh_request_line_values(self, request, dates=None):
        self.ensure_one()
        first, last = dates or (self.date_from, self.date_to)
        return {'request_id': request.id, 'sequence': self.sequence, 'equipment_category_id': self.equipment_category_id.id,
                'product_id': self.product_id.id if self.kind == 'item' else False, 'quantity': self.quantity,
                'date_from': first, 'date_to': last, 'wbs_id': self.wbs_id.id, 'specification': self._jakh_specification(),
                'operator_mode': self.operator_mode, 'fuel_by': self.fuel_by}

    def _jakh_requisition_line_values(self, requisition):
        """A product bought for the site: its quantity, times its months when it is time-related (a monthly service)."""
        self.ensure_one()
        quantity = self.quantity * (self._jakh_months() if self.charge_type == 'time_related' else 1)
        contract_line = self.contract_line_id if self.contract_line_id.wbs_id == self.wbs_id else self.contract_line_id.browse()
        return {'request_id': requisition.id, 'name': self._jakh_specification(), 'product_id': self.product_id.id,
                'uom_id': self.product_id.uom_id.id, 'quantity': quantity, 'contract_line_id': contract_line.id}


def refuse_raised_unlink(env, field, documents):
    """What a mobilisation plan raised is cancelled, never deleted, so its items show what became of them."""
    item = env['jakh.mobilisation.item'].sudo().search([(field, 'in', documents.ids)], limit=1)
    if item:
        document = getattr(item, field.split('.')[0]).request_id
        raise UserError(env._('%(document)s holds what mobilisation plan %(plan)s raised: cancel it rather than delete it or its lines, so '
                              'the plan shows what became of each item.', document=document.display_name, plan=item.plan_id.name))


class EquipmentRequest(models.Model):
    """Requests raised from a mobilisation plan: their need was approved on the plan by its project manager and a
    Construction Director, so the request's project manager review is skipped by its condition and what Fulfil
    raises for them does not ask the project manager again. That holds only for the need the plan approved: once
    the request goes back to draft its lines may change, so the project manager reviews it when it is submitted
    again, and Fulfil asks them again too."""
    _inherit = 'jakh.equipment.request'

    mobilisation_plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', readonly=True, copy=False,
                                           index='btree_not_null', ondelete='restrict')
    origin = fields.Selection([('direct', 'Raised directly'), ('diary', 'From a site diary'), ('mobilisation', 'From a mobilisation plan')],
                              string='Origin', compute='_compute_origin', store=True)
    plan_need_approved = fields.Boolean(string='Need approved on its plan', readonly=True, copy=False,
                                        help='Raised and submitted by its mobilisation plan, as the plan\'s approvers approved it. Cleared '
                                             'when the request goes back to draft: the project manager then reviews it again.')

    # Only the plan sets its link and its approved need: they skip the project manager's review.
    _server_fields = BaseEquipmentRequest._server_fields | {'mobilisation_plan_id', 'plan_need_approved'}

    @api.depends('mobilisation_plan_id', 'diary_id')
    def _compute_origin(self):
        for request in self:
            request.origin = 'mobilisation' if request.mobilisation_plan_id else 'diary' if request.diary_id else 'direct'

    def _jakh_from_approved_plan(self):
        """Whether the request still asks for exactly what its approved plan raised: it went straight from the plan
        to approval, so nobody could change its lines."""
        self.ensure_one()
        request = self.sudo()
        return request.plan_need_approved and request.mobilisation_plan_id.state in APPROVED

    def action_return_to_draft(self):
        changed = self.filtered(lambda request: request.sudo().plan_need_approved)
        result = super().action_return_to_draft()
        for request in changed:
            request.sudo().write({'plan_need_approved': False})
            self.env['jakh.audit.event']._append(request.company_id, 'equipment_request.plan_need_cleared', request,
                                                 {'plan': request.sudo().mobilisation_plan_id.id})
            request.message_post(body=self.env._('Back in draft, its lines may change: the project manager reviews it when it is submitted '
                                                 'again, although it was raised from mobilisation plan %s.',
                                                 request.sudo().mobilisation_plan_id.name))
        return result

    def unlink(self):
        refuse_raised_unlink(self.env, 'request_line_id.request_id', self)
        return super().unlink()

    def _jakh_approval_conditions(self):
        conditions = super()._jakh_approval_conditions()
        need = self.env._('Not raised from an approved mobilisation plan, nor a low-value request for tools and items only')
        return [(code, need if code == 'equipment_need' else label) for code, label in conditions]

    def _jakh_approval_step_applies(self, code):
        if code == 'equipment_need' and self._jakh_from_approved_plan():
            return False
        return super()._jakh_approval_step_applies(code)

    def _jakh_need_reviewed(self):
        # The plan's project manager and Director approved the need (critique 12).
        return self._jakh_from_approved_plan() or super()._jakh_need_reviewed()


class EquipmentRequestLine(models.Model):
    _inherit = 'jakh.equipment.request.line'

    def unlink(self):
        refuse_raised_unlink(self.env, 'request_line_id', self)
        return super().unlink()


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    def unlink(self):
        refuse_raised_unlink(self.env, 'purchase_line_id.request_id', self)
        return super().unlink()


class PurchaseRequestLine(models.Model):
    _inherit = 'jakh.purchase.request.line'

    def unlink(self):
        refuse_raised_unlink(self.env, 'purchase_line_id', self)
        return super().unlink()


class ApprovalRule(models.Model):
    _inherit = 'jakh.approval.rule'

    @api.model
    def _jakh_recommended_rules(self):
        rules = super()._jakh_recommended_rules()
        _ = self.env._
        group = lambda xmlid: self.env.ref(xmlid).id
        review = lambda: Command.create({'sequence': 1, 'name': _('Project manager review'), 'approver_kind': 'project_manager',
                                         'condition_code': 'mobilisation_pm_review', 'due_days': 2})
        director = lambda: Command.create({'sequence': 3, 'name': _('Construction Director approval'), 'approver_kind': 'group',
                                           'group_id': group(MANAGER), 'due_days': 2})
        # The engine posts the rule's name in the plan's history, which the plant team reads: the names carry no amount
        # (decision 2), the rules' bands do.
        rules['jakh.mobilisation.plan'] = [
            {'name': _('Mobilisation plans'), 'sequence': 10, 'amount_max': 250000, 'step_ids': [review(), director()]},
            {'name': _('Mobilisation plans with Finance review'), 'sequence': 20, 'amount_min': 250000.01, 'step_ids': [
                review(), Command.create({'sequence': 2, 'name': _('Finance review'), 'approver_kind': 'group', 'group_id': group(FINANCE),
                                          'due_days': 2}), director()]},
        ]
        return rules


class Attachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # A task's evidence is locked once it is marked done or not applicable; reopening it unlocks the files.
        return {**super()._jakh_controlled_attachment_states(), 'jakh.mobilisation.task': ('todo',)}


class Project(models.Model):
    _inherit = 'project.project'

    jakh_mobilisation_na = fields.Boolean(
        string='No mobilisation plan', readonly=True, copy=False,
        help='Set for projects that existed before mobilisation plans (1 November 2026), and by a Director for a project that needs '
             'none. The set-up checklist then shows mobilisation as not applicable, unless the project has a plan.')

    # Only the upgrade and a Director's "No plan needed" (audited, as superuser) set the flag that skips the set-up step.
    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and (has_server_defaults(self.env, {'jakh_mobilisation_na'})
                                or any('jakh_mobilisation_na' in values for values in values_list)):
            raise AccessError(self.env._('A Construction Director records that a project needs no mobilisation plan, with its button.'))
        return super().create(values_list)

    def write(self, values):
        if 'jakh_mobilisation_na' in values and not self.env.su:
            raise AccessError(self.env._('A Construction Director records that a project needs no mobilisation plan, with its button.'))
        return super().write(values)

    def _jakh_mobilisation_plan(self):
        """The project's current plan (rejected and cancelled ones aside), read as superuser for statuses."""
        self.ensure_one()
        return self.env['jakh.mobilisation.plan'].sudo().search([('project_id', '=', self.id), ('state', 'not in', CLOSED)],
                                                                order='id desc', limit=1)

    def _jakh_mobilisation_status(self):
        """('done' | 'todo' | 'na', words) of the project's mobilisation: done once its plan is approved and its
        pre-mobilisation tasks are done; not applicable without a plan where the project needs none."""
        self.ensure_one()
        _ = self.env._
        plan = self._jakh_mobilisation_plan()
        if not plan:
            if self.sudo().jakh_mobilisation_na:
                return 'na', _('Not applicable: this project needs no mobilisation plan.')
            return 'todo', _('The project manager prepares the mobilisation plan; a Director approves it.')
        label = dict(plan._fields['state']._description_selection(self.env))[plan.state]
        if plan.state in APPROVED and plan.pre_mobilisation_done:
            return 'done', _('%(plan)s: %(state)s, pre-mobilisation tasks done.', plan=plan.name, state=label)
        if plan.state in APPROVED:
            return 'todo', _('%(plan)s: %(state)s; pre-mobilisation tasks still to do.', plan=plan.name, state=label)
        return 'todo', _('%(plan)s: %(state)s.', plan=plan.name, state=label)

    def action_jakh_mobilisation(self):
        """The project's mobilisation plan, or a new one for it."""
        self.ensure_one()
        self.check_access('read')
        plan = self._jakh_mobilisation_plan()
        action = {'type': 'ir.actions.act_window', 'res_model': 'jakh.mobilisation.plan', 'view_mode': 'form', 'views': [(False, 'form')],
                  'target': 'current', 'name': self.env._('Mobilisation plan')}
        if plan:
            plan.with_env(self.env).check_access('read')
            return {**action, 'res_id': plan.id}
        return {**action, 'context': {'default_project_id': self.id}}

    def action_jakh_mobilisation_not_needed(self):
        """A Director records that the project needs no mobilisation plan (a small or direct project)."""
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager'])
        for project in self:
            project.check_access('read')
            if project._jakh_mobilisation_plan():
                raise UserError(self.env._('%s has a mobilisation plan: cancel it first.', project.name))
            project.sudo().jakh_mobilisation_na = True
            self.env['jakh.audit.event']._append(project.company_id, 'mobilisation.not_needed', project, {})
            project.sudo().message_post(body=self.env._('No mobilisation plan needed, as %s decided.', self.env.user.name),
                                        author_id=self.env.user.partner_id.id)
        return True
