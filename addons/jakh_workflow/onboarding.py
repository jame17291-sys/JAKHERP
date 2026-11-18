"""Guided project set-up: Project → BOQ → Budget → Team → Review & activate → Mobilise.

A checklist, not a shortcut. Each step's status comes from the real records,
and each button opens the existing action for the person whose job it is
(estimator, director, finance, administrator), who then acts with their own
rights. Nothing here elevates access or bypasses an approval.

Mobilise (1 November 2026, plan M3) comes after activation, since an advance is invoiced only on an active
contract (critique 53). It is done once the mobilisation plan is approved and its pre-mobilisation tasks are
done. Projects that existed before it, or that a Director marked as needing no plan, show it as not
applicable and count only the other five steps, so their set-up progress stays at 100%.

A team member is a person who does the work, never a View-as demonstration account (jakh_branding marks them;
walkthrough finding 6, R43): applying such a team made that account the project manager again (R44).
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, ValidationError

STEPS = ('project', 'boq', 'budget', 'team', 'activate', 'mobilise')
TEAM_ROLES = [('project_manager', 'Project manager'), ('quantity_surveyor', 'Quantity surveyor'),
              ('site_engineer', 'Site engineer'), ('storekeeper', 'Storekeeper'), ('planner', 'Planner'),
              ('quality', 'Quality & HSE')]
STATUS = [('todo', 'To do'), ('done', 'Done'), ('na', 'Not applicable')]


def view_as_accounts(users):
    """The View-as demonstration accounts among these users (none when jakh_branding is not installed).
    sudo: only the View-as flag of the people already named, which the person choosing may not read."""
    if 'jakh_view_as_demo' not in users._fields:
        return users.browse()
    return users.sudo().filtered('jakh_view_as_demo').sudo(False)


def person_domain(model):
    """Internal people, never a View-as demonstration account."""
    domain = [('share', '=', False)]
    if 'jakh_view_as_demo' in model.env['res.users']._fields:
        domain.append(('jakh_view_as_demo', '=', False))
    return domain


class ProjectOnboarding(models.Model):
    _name = 'jakh.project.onboarding'
    _description = 'Project set-up checklist'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'

    name = fields.Char(compute='_compute_name', store=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    path = fields.Selection([('tender', 'From a won tender'), ('direct', 'Existing or direct project')],
                            string='Starting point', required=True, default='tender')
    estimate_id = fields.Many2one('jakh.estimate', string='Tender estimate', check_company=True, ondelete='restrict')
    project_id = fields.Many2one('project.project', string='Project', check_company=True, ondelete='restrict', index=True)
    new_project_name = fields.Char(string='Project name')
    client_id = fields.Many2one('res.partner', string='Client')
    team_line_ids = fields.One2many('jakh.project.onboarding.team', 'onboarding_id', string='Project team')
    team_applied = fields.Boolean(readonly=True, copy=False)
    step_project = fields.Selection(STATUS, compute='_compute_steps', string='1. Project')
    step_boq = fields.Selection(STATUS, compute='_compute_steps', string='2. BOQ')
    step_budget = fields.Selection(STATUS, compute='_compute_steps', string='3. Budget')
    step_team = fields.Selection(STATUS, compute='_compute_steps', string='4. Team')
    step_activate = fields.Selection(STATUS, compute='_compute_steps', string='5. Review & activate')
    step_mobilise = fields.Selection(STATUS, compute='_compute_steps', string='6. Mobilise')
    step_project_note = fields.Char(compute='_compute_steps')
    step_boq_note = fields.Char(compute='_compute_steps')
    step_budget_note = fields.Char(compute='_compute_steps')
    step_team_note = fields.Char(compute='_compute_steps')
    step_activate_note = fields.Char(compute='_compute_steps')
    step_mobilise_note = fields.Char(compute='_compute_steps')
    progress = fields.Integer(compute='_compute_steps')
    # What the checklist's summary says; the statuses above stay its only source.
    progress_summary = fields.Char(compute='_compute_summary', string='Set-up progress')
    start_summary = fields.Char(compute='_compute_summary', string='Started from')

    @api.depends('project_id.name', 'estimate_id.name', 'new_project_name')
    def _compute_name(self):
        for row in self:
            row.name = (row._jakh_project().name or row.estimate_id.name or row.new_project_name
                        or _('New project set-up'))

    @api.constrains('path', 'estimate_id', 'project_id')
    def _check_path(self):
        for row in self:
            if row.estimate_id and row.project_id and row.estimate_id.project_id not in (row.project_id, self.env['project.project']):
                raise ValidationError(_('The project must be the one handed over from the tender estimate.'))

    def _jakh_project(self):
        self.ensure_one()
        return self.project_id or self.estimate_id.project_id

    def _jakh_contracts(self):
        project = self._jakh_project()
        return self.env['jakh.project.contract'].search([('project_id', '=', project.id)]) if project else self.env['jakh.project.contract']

    @api.depends('path', 'estimate_id.state', 'estimate_id.project_id', 'project_id', 'team_applied')
    def _compute_steps(self):
        for row in self:
            project = row._jakh_project()
            contracts = row._jakh_contracts()
            # Statuses only; budget amounts are read server-side and never shown here.
            # Summary lines (the preliminaries section) are never released: their sub-lines are.
            wbs = self.env['jakh.wbs'].sudo().search([('project_id', '=', project.id), ('jakh_is_summary', '=', False)]) if project else self.env['jakh.wbs']
            done = {
                'project': bool(project),
                'boq': bool(contracts.line_ids) or bool(row.path == 'tender' and row.estimate_id.line_ids),
                'budget': bool(wbs) and all(line.state == 'released' for line in wbs) and sum(wbs.mapped('budget_amount')) > 0,
                'team': bool(project and project.user_id and row.team_applied),
                'activate': bool(contracts.filtered(lambda contract: contract.state == 'active')),
            }
            notes = {
                'project': (_('Project %s is ready.', project.name) if project else
                            _('The director approves the estimate and hands it over; this creates the project.')
                            if row.path == 'tender' else _('The director enters the project name and client, then creates the project.')),
                'boq': (_('The BOQ is in place.') if done['boq'] else
                        _('The estimator imports the BOQ workbook into the estimate.') if row.path == 'tender'
                        else _('Import the contract BOQ from Excel or enter it on the contract.')),
                'budget': (_('Budgets are released.') if done['budget'] else
                           _('The director checks each WBS budget and releases it.')),
                'team': (_('The team is assigned.') if done['team'] else
                         _('Choose the project manager and team below, then apply.')),
                'activate': (_('The contract is active.') if done['activate'] else
                             _('Finance completes the contract set-up and activates it.')),
            }
            mobilise, notes['mobilise'] = (project._jakh_mobilisation_status() if project else
                                           ('todo', _('The project manager prepares the mobilisation plan; a Director approves it.')))
            statuses = {step: 'done' if done[step] else 'todo' for step in STEPS if step != 'mobilise'}
            statuses['mobilise'] = mobilise
            for step in STEPS:
                row['step_' + step] = statuses[step]
                row['step_%s_note' % step] = notes[step]
            # A step that does not apply (mobilisation of a project from before it) is not counted.
            counted = [status for status in statuses.values() if status != 'na']
            row.progress = round(100 * counted.count('done') / len(counted))

    @api.depends('step_project', 'step_boq', 'step_budget', 'step_team', 'step_activate', 'step_mobilise',
                 'path', 'estimate_id')
    @api.depends_context('lang')
    def _compute_summary(self):
        for row in self:
            statuses = [row['step_' + step] for step in STEPS]
            counted = [status for status in statuses if status != 'na']
            values = {'done': counted.count('done'), 'total': len(counted), 'skipped': len(statuses) - len(counted)}
            row.progress_summary = (_('%(done)s of %(total)s steps done, %(skipped)s not applicable', **values)
                                    if values['skipped'] else _('%(done)s of %(total)s steps done', **values))
            if row.path != 'tender':
                row.start_summary = _('Started as an existing or direct project')
            elif row.estimate_id:
                # The reference the Tender estimate field shows (a link's name is read like this natively).
                row.start_summary = _('Started from a won tender: %s', row.estimate_id.sudo().name)
            else:
                row.start_summary = _('Started from a won tender')

    # ---------------------------------------------------------------- step buttons

    def action_step_project(self):
        self.ensure_one()
        if self.path == 'tender':
            if not self.estimate_id:
                raise ValidationError(_('Choose the tender estimate first.'))
            return self._jakh_form(self.estimate_id)
        if self.project_id:
            return self._jakh_form(self.project_id)
        if not self.new_project_name:
            raise ValidationError(_('Enter the project name.'))
        # Created with the director's own rights, as a tender handover would: a new project
        # gets its accounting cost centre, which only a director prepares.
        if not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(_('A construction director creates the project and its cost centre.'))
        project = self.env['project.project'].create({
            'name': self.new_project_name, 'partner_id': self.client_id.id, 'company_id': self.company_id.id,
            'user_id': self.env.uid, 'privacy_visibility': 'employees'})
        project._jakh_prepare_cost_centre()
        self.project_id = project
        self.message_post(body=_('Project %s created.', project.name))
        return True

    def action_step_boq(self):
        self.ensure_one()
        if self.path == 'tender':
            if not self.estimate_id:
                raise ValidationError(_('Choose the tender estimate first.'))
            return self.estimate_id.action_boq_intake()
        project = self._jakh_project()
        if not project:
            raise ValidationError(_('Create the project first.'))
        contract = self._jakh_contracts()[:1]
        if contract:
            return self._jakh_form(contract)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.project.contract', 'view_mode': 'form', 'views': [(False, 'form')],
                'context': {'default_project_id': project.id, 'default_partner_id': project.partner_id.id}}

    def action_step_budget(self):
        self.ensure_one()
        project = self._jakh_project()
        if not project:
            raise ValidationError(_('Create the project first.'))
        action = self.env['ir.actions.actions']._for_xml_id('jakh_core.action_wbs')
        action.update(domain=[('project_id', '=', project.id)], context={'default_project_id': project.id})
        return action

    def action_apply_team(self):
        """Project manager, followers and an access request for people limited to selected projects."""
        self.ensure_one()
        user = self.env.user
        if not (user.has_group('jakh_core.group_manager') or user.has_group('jakh_core.group_project_manager')):
            raise AccessError(_('A director or project manager assigns the project team.'))
        project = self._jakh_project()
        if not project:
            raise ValidationError(_('Create the project first.'))
        self.env['jakh.project.onboarding.team']._jakh_refuse_view_as(self.team_line_ids.user_id)
        managers = self.team_line_ids.filtered(lambda line: line.role == 'project_manager').user_id
        if len(managers) != 1:
            raise ValidationError(_('Choose exactly one project manager.'))
        project.write({'user_id': managers.id})
        project.message_subscribe(partner_ids=self.team_line_ids.user_id.partner_id.ids)
        limited = self.team_line_ids.user_id.filtered(
            lambda member: member.jakh_access_managed and member.jakh_project_scope == 'assigned'
            and project not in member.jakh_allowed_project_ids)
        if limited:
            # Only an administrator applies access; ask them through Manage Users.
            administrators = self.env.ref('base.group_system').sudo().all_user_ids.filtered(lambda admin: admin.active and admin._is_internal())
            for administrator in administrators[:1]:
                self.activity_schedule(
                    'mail.mail_activity_data_todo', user_id=administrator.id,
                    summary=_('Add %s to selected projects', project.name),
                    note=_('Give these people access to the project through Users & Access: %s', ', '.join(limited.mapped('name'))))
        self.team_applied = True
        self.message_post(body=_('Team assigned: %s', ', '.join('%s (%s)' % (line.user_id.name, dict(TEAM_ROLES)[line.role])
                                                               for line in self.team_line_ids)))
        return True

    def action_step_activate(self):
        self.ensure_one()
        contract = self._jakh_contracts()[:1]
        if not contract:
            raise ValidationError(_('There is no contract to activate yet.'))
        return self._jakh_form(contract)

    def action_step_mobilise(self):
        """The project's mobilisation plan, or a new one for it."""
        self.ensure_one()
        project = self._jakh_project()
        if not project:
            raise ValidationError(_('Create the project first.'))
        return project.action_jakh_mobilisation()

    def action_mobilisation_not_needed(self):
        """A Director records that the project needs no mobilisation plan."""
        self.ensure_one()
        project = self._jakh_project()
        if not project:
            raise ValidationError(_('Create the project first.'))
        project.action_jakh_mobilisation_not_needed()
        self.message_post(body=_('Mobilisation marked not applicable by %s.', self.env.user.name))
        return True

    def _jakh_form(self, record):
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class ProjectOnboardingTeam(models.Model):
    _name = 'jakh.project.onboarding.team'
    _description = 'Project set-up team member'

    onboarding_id = fields.Many2one('jakh.project.onboarding', required=True, ondelete='cascade', index=True)
    role = fields.Selection(TEAM_ROLES, required=True)
    user_id = fields.Many2one('res.users', string='Person', required=True, domain=lambda self: person_domain(self))

    @api.model
    def _jakh_refuse_view_as(self, users):
        """Business data names the people who do the work, never a View-as demonstration account."""
        personas = view_as_accounts(users)
        if personas:
            raise ValidationError(_('A View-as demonstration account cannot be on a project team: %s. '
                                    'Choose the colleague who does the work.', ', '.join(personas.sudo().mapped('name'))))

    @api.constrains('user_id')
    def _check_not_view_as(self):
        self._jakh_refuse_view_as(self.user_id)

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.onboarding_id.filtered('team_applied').write({'team_applied': False})  # apply the changed team again
        return lines

    def write(self, vals):
        if set(vals) & {'role', 'user_id'}:
            self.onboarding_id.filtered('team_applied').write({'team_applied': False})
        return super().write(vals)


class Project(models.Model):
    _inherit = 'project.project'

    def action_jakh_onboarding(self):
        """Open this project's set-up checklist, creating it the first time."""
        self.ensure_one()
        onboarding = self.env['jakh.project.onboarding'].search([('project_id', '=', self.id)], limit=1)
        if not onboarding:
            onboarding = self.env['jakh.project.onboarding'].create({
                'path': 'tender' if self.jakh_estimate_id else 'direct', 'estimate_id': self.jakh_estimate_id.id,
                'project_id': self.id, 'company_id': self.company_id.id})
        return {'type': 'ir.actions.act_window', 'res_model': onboarding._name, 'res_id': onboarding.id, 'view_mode': 'form', 'views': [(False, 'form')]}
