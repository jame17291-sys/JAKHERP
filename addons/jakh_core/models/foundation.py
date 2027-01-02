import json

from lxml import etree

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..text_case import sentence_case

# Preliminaries headings (1 November 2026, plan M1), in the order of NRM2 work section 1 (main
# contractor's cost items), with the employer's requirements first and mobilisation and
# demobilisation last. Estimate preliminaries lines use them, and so do the preliminaries WBS
# lines a handover creates, one per heading.
PRELIMS_HEADINGS = [
    ('employer_requirements', "Employer's requirements"), ('management_staff', 'Management and staff'),
    ('site_establishment', 'Site establishment'), ('temporary_services', 'Temporary services'), ('security', 'Security'),
    ('safety_environment', 'Safety and environmental protection'), ('control_protection', 'Control and protection'),
    ('mechanical_plant', 'Mechanical plant'), ('temporary_works', 'Temporary works'), ('site_records', 'Site records'),
    ('completion', 'Completion and post-completion'), ('cleaning', 'Cleaning'), ('fees_charges', 'Fees and charges'),
    ('site_services', 'Site services'), ('insurances_bonds', 'Insurances, bonds and guarantees'),
    ('mobilisation', 'Mobilisation'), ('demobilisation', 'Demobilisation'),
]

# Native apps on the JAKH home screen or inside a JAKH area, with contracting names.
# (menu, name, sequence, area): an area of None makes the app a home-screen app of its own.
NATIVE_APPS = (
    ('crm.crm_menu_root', 'CRM & opportunities', 10, 'jakh_core.menu_area_sales'),
    ('sale.sale_menu_root', 'Sales & quotations', 20, 'jakh_core.menu_area_sales'),
    ('jakh_estimate.menu_estimates', 'Tender & estimating', 30, 'jakh_core.menu_area_sales'),
    ('project.menu_main_pm', 'Project register', 10, 'jakh_core.menu_area_projects'),
    ('purchase.menu_purchase_root', 'Purchasing', 20, 'jakh_core.menu_area_procurement'),
    ('stock.menu_stock_root', 'Inventory', 20, 'jakh_core.menu_area_stores'),
    ('account.menu_finance', 'Finance & accounting', 75, None),
    ('contacts.menu_contacts', 'Contacts', 10, 'jakh_core.menu_area_productivity'),
    ('mail.menu_root_discuss', 'Team discussions', 20, 'jakh_core.menu_area_productivity'),
    ('calendar.mail_menu_calendar', 'Calendar', 30, 'jakh_core.menu_area_productivity'),
    ('project_todo.menu_todo_todos', 'My tasks', 40, 'jakh_core.menu_area_productivity'),
)
# Technical native tools kept inside Settings & Administration. Saved-dashboard set-up left
# Reports on 31 October 2026: the Reports area holds reports, not configuration.
ADMINISTRATION_APPS = (
    ('base.menu_administration', 80), ('base.menu_management', 81), ('utm.menu_link_tracker_root', 82),
    ('base.menu_tests', 83), ('spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration', 84),
)
# Native menus shown under a contracting name of their own (menu, name). This addon's ar.po
# supplies the Arabic name.
RENAMED_NATIVE_MENUS = (
    ('spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration', 'Dashboard configuration'),
)
# Native analytic margins can disagree with the CVR, so only finance designations see them
# (owner decision 15, 31 October 2026): the Project reporting menus, the margin tabs and the
# margin buttons on a project. Engine ids from sale_project and sale_project_margin. workspace.py
# hides the menus and tabs at run time as well, because an update of those upstream modules
# links their own group again; Project._get_view wraps the buttons.
FINANCE_ONLY_MARGIN_MENUS = ('sale_project.analytic_margins_menu_project',
                             'sale_project_margin.analytic_projected_margins_menu_project')
FINANCE_ONLY_MARGIN_ACTIONS = ('sale_project.project_embedded_action_project_actual_margin',
                               'sale_project_margin.project_embedded_action_project_projected_margin')
# The Real Costs and Estimated Costs buttons on the project form (methods of those modules).
FINANCE_ONLY_MARGIN_BUTTONS = ('action_real_margin', 'action_estimated_margin')
# Procurement officers read native purchase analysis (owner decision 16). Purchase users can
# already read the report model; only its menus were limited to purchase managers.
PROCUREMENT_ANALYSIS_MENUS = ('purchase.purchase_report_main', 'purchase.purchase_report')


class CostCode(models.Model):
    _name = 'jakh.cost.code'
    _rec_names_search = ['code', 'name']  # people type codes in pickers and search
    _description = 'Construction Cost Code'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'code, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, index=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company, index=True)
    parent_id = fields.Many2one('jakh.cost.code', check_company=True, ondelete='restrict')
    active = fields.Boolean(default=True)
    resource_type = fields.Selection([
        ('material', 'Material'), ('labour', 'Labour'), ('equipment', 'Equipment'),
        ('subcontract', 'Subcontract'), ('preliminaries', 'Preliminaries & site overheads'), ('other', 'Other')],
        required=True, default='material')

    _code_unique = models.Constraint('UNIQUE(company_id, code)', 'Cost code must be unique within its company.')

    @api.constrains('parent_id')
    def _check_parent(self):
        for row in self:
            seen = {row.id}
            parent = row.parent_id
            while parent:
                if parent.id in seen:
                    raise ValidationError(self.env._('Cost-code hierarchy cannot contain a cycle.'))
                seen.add(parent.id)
                parent = parent.parent_id


class Wbs(models.Model):
    _name = 'jakh.wbs'
    _rec_names_search = ['code', 'name']  # people type codes in pickers and search
    _description = 'Project Work Breakdown Structure'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'project_id, sequence, code, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, index=True)
    sequence = fields.Integer(default=10)
    project_id = fields.Many2one('project.project', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id', readonly=True)
    parent_id = fields.Many2one('jakh.wbs', check_company=True, ondelete='restrict')
    # Summary lines (1 November 2026, critique 52 of the plant plan): a heading such as the preliminaries section
    # handover creates. It holds no budget of its own, it is never released and nothing is charged to it; its
    # figures are the totals of the lines under it. Lines with sub-lines from an Excel or schedule import keep
    # their own budget and cost as before; older projects have no summary lines.
    child_ids = fields.One2many('jakh.wbs', 'parent_id', string='Sub-lines')
    jakh_is_summary = fields.Boolean(string='Summary line', index=True, tracking=True,
                                     help='A heading for the lines under it, such as the preliminaries section. It holds no budget of '
                                          'its own and nothing is charged to it: its figures are the totals of the lines under it.')
    cost_code_id = fields.Many2one('jakh.cost.code', check_company=True, ondelete='restrict')
    budget_amount = fields.Monetary(default=0, groups='jakh_core.group_financial')
    forecast_amount = fields.Monetary(default=0, groups='jakh_core.group_financial')
    state = fields.Selection([('draft', 'Draft'), ('released', 'Released')], default='draft', required=True, readonly=True, copy=False,
                             tracking=True, string='Status')
    # Preliminaries as WBS lines of their own (31 October 2026). A preliminaries line decides the cost
    # type of products charged to it: an item issued to it is preliminaries whatever its product
    # category. Flagging changes only later facts; recorded facts keep their cost type.
    jakh_is_prelims = fields.Boolean(string='Preliminaries', index=True, tracking=True,
                                     help='Site establishment, staff, temporary works and other preliminaries. Costs charged here count as preliminaries.')
    prelims_charge_type = fields.Selection([('fixed', 'Fixed charge'), ('time_related', 'Time-related charge'), ('removal', 'Removal charge')],
                                           string='Preliminaries charge', compute='_compute_prelims_charge_type', store=True, readonly=False,
                                           help='Fixed: once, such as setting up the site. Time-related: for as long as the site runs, such as '
                                                'staff and cabins. Removal: at the end, such as clearing the site.')
    jakh_exclude_from_progress = fields.Boolean(string='Leave out of progress', tracking=True,
                                                help='Not measured for physical progress, such as preliminaries spread over time.')
    prelims_heading = fields.Selection(PRELIMS_HEADINGS, string='Preliminaries heading', compute='_compute_prelims_heading',
                                       store=True, readonly=False,
                                       help='The preliminaries heading this line budgets, such as site establishment or management and staff.')

    _code_unique = models.Constraint('UNIQUE(project_id, code)', 'WBS code must be unique within its project.')
    _budget_nonnegative = models.Constraint('CHECK(budget_amount >= 0 AND forecast_amount >= 0)', 'Budget and forecast cannot be negative.')

    @api.depends('name', 'code', 'project_id')
    @api.depends_context('formatted_display_name', 'lang')
    def _compute_display_name(self):
        """In a list of choices each line also shows its code and its project: two projects can have a line of one name.
        Documents, lists and reports keep the name alone."""
        super()._compute_display_name()
        if self.env.context.get('formatted_display_name'):
            for row in self:
                row.display_name = '%s %s\t--%s--' % (row.code or '', row.name or '', row.project_id.sudo().name or '')

    @api.depends('jakh_is_prelims')
    def _compute_prelims_charge_type(self):
        # Clearing the flag clears its charge.
        for row in self:
            row.prelims_charge_type = row.prelims_charge_type if row.jakh_is_prelims else False

    @api.depends('jakh_is_prelims')
    def _compute_prelims_heading(self):
        for row in self:
            row.prelims_heading = row.prelims_heading if row.jakh_is_prelims else False

    @api.constrains('jakh_is_prelims', 'prelims_charge_type', 'prelims_heading')
    def _check_prelims(self):
        if self.filtered(lambda row: row.prelims_charge_type and not row.jakh_is_prelims):
            raise ValidationError(self.env._('Only a preliminaries WBS line has a preliminaries charge.'))
        if self.filtered(lambda row: row.prelims_heading and not row.jakh_is_prelims):
            raise ValidationError(self.env._('Only a preliminaries WBS line has a preliminaries heading.'))

    @api.constrains('parent_id', 'project_id', 'company_id')
    def _check_structure(self):
        for row in self:
            if not row.company_id:
                raise ValidationError(self.env._('Construction projects must belong to a legal entity.'))
            if row.parent_id and row.parent_id.project_id != row.project_id:
                raise ValidationError(self.env._('Parent WBS must belong to the same project.'))
            seen = {row.id}
            parent = row.parent_id
            while parent:
                if parent.id in seen:
                    raise ValidationError(self.env._('WBS hierarchy cannot contain a cycle.'))
                seen.add(parent.id)
                parent = parent.parent_id

    @api.model_create_multi
    def create(self, vals_list):
        if (self.env.context.get('default_state', 'draft') != 'draft'
                or any(vals.get('state', 'draft') != 'draft' for vals in vals_list)):
            raise AccessError(self.env._('Create a draft WBS and release it through its action.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'state' in vals:
            raise AccessError(self.env._('Use the WBS release action to change its state.'))
        if any(row.state == 'released' for row in self) and set(vals) & {'code', 'project_id', 'parent_id', 'cost_code_id', 'budget_amount', 'jakh_is_summary'}:
            raise ValidationError(self.env._('A released WBS is locked. Budget changes require a later controlled revision.'))
        return super().write(vals)

    def unlink(self):
        if any(row.state != 'draft' for row in self):
            raise ValidationError(self.env._('Released WBS records cannot be deleted.'))
        return super().unlink()

    def action_release(self):
        self.check_access('write')
        if not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('A construction manager must release the WBS.'))
        # A summary line is never released; releasing a project's lines together releases the others.
        summary = self.filtered('jakh_is_summary')
        if summary and summary == self:
            raise UserError(self.env._('%s is a summary line: release the lines under it. It holds no budget and nothing is charged to it.',
                                       ', '.join(summary.mapped('display_name'))))
        for row in self - summary:
            self.env.cr.execute('SELECT id FROM jakh_wbs WHERE id = %s FOR UPDATE', [row.id])
            row.invalidate_recordset(['state'])
            if row.state == 'released':
                continue
            super(Wbs, row).write({'state': 'released'})
            self.env['jakh.audit.event']._append(row.company_id, 'wbs.released', row, {'code': row.code})
        return True


class Project(models.Model):
    _inherit = 'project.project'

    jakh_country = fields.Selection([('sa', 'Saudi Arabia'), ('ae', 'United Arab Emirates')], string='Operating jurisdiction')
    jakh_wbs_ids = fields.One2many('jakh.wbs', 'project_id', string='WBS / Cost Control')
    jakh_source_ref = fields.Char(string='Source reference', copy=False, index=True)

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """The native margin buttons on a project need Finance rights as well (owner decision 15).

        Each button keeps its own groups inside a Finance wrapper, so both apply. Done when the
        view loads, not by an inherited view, because sale_project is not a dependency here.
        """
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            names = ' or '.join("@name='%s'" % name for name in FINANCE_ONLY_MARGIN_BUTTONS)
            for button in arch.xpath('//button[%s]' % names):
                wrapper = etree.Element('t', groups='jakh_core.group_finance')
                button.addprevious(wrapper)
                wrapper.append(button)
        return arch, view


class AuditEvent(models.Model):
    _name = 'jakh.audit.event'
    _description = 'Immutable JAKH Business Event'
    _order = 'create_date desc, id desc'

    company_id = fields.Many2one('res.company', required=True, ondelete='restrict', index=True)
    actor_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    operation = fields.Char(required=True, index=True)
    resource_model = fields.Char(required=True)
    resource_id = fields.Integer(required=True)
    details = fields.Text(required=True)
    # Demo test 18 Dec 2026: show readable words, not the stored codes such as "rfi.closed".
    event_label = fields.Char(string='Event', compute='_compute_labels')
    record_type = fields.Char(string='Record type', compute='_compute_labels')

    # The page of an entry (January 2027): the reason and what changed in words; the stored entry stays on its own tab.
    record_name = fields.Char(string='Record', compute='_compute_story')
    reason = fields.Char(compute='_compute_story')
    story = fields.Text(string='What was recorded', compute='_compute_story')

    # What the numbers of an entry stand for, when the record itself has no such field.
    _LINKED = {'companies': 'res.company', 'groups': 'res.groups', 'individual_additions': 'res.groups', 'projects': 'project.project',
               'project_id': 'project.project', 'user_id': 'res.users', 'owner': 'res.users', 'partner_id': 'res.partner'}
    # Follows from another line of the same entry, and is too long to read.
    _DERIVED = {'effective_groups'}

    _LABEL_WORDS = {'rfi': 'RFI', 'ai': 'AI', 'mcp': 'MCP', 'wps': 'WPS', 'boq': 'BOQ', 'wbs': 'WBS',
                    'wip': 'WIP', 'ses': 'SES', 'hse': 'HSE', 'vat': 'VAT', 'po': 'PO', 'ncr': 'NCR'}

    @api.depends('operation', 'resource_model')
    def _compute_labels(self):
        Model = self.env['ir.model'].sudo()
        names = {}
        for event in self:
            words = (event.operation or '').replace('.', ' ').replace('_', ' ').split()
            words = [self._LABEL_WORDS.get(word, word) for word in words]
            if words and words[0] == words[0].lower():
                words[0] = words[0].capitalize()
            event.event_label = ' '.join(words)
            model = event.resource_model or ''
            if model not in names:
                names[model] = Model._get(model).name or model
            event.record_type = names[model]

    @api.depends('details', 'resource_model', 'resource_id')
    @api.depends_context('lang', 'uid')
    def _compute_story(self):
        for event in self:
            try:
                details = json.loads(event.details or '{}')
            except ValueError:
                details = {}
            details = details if isinstance(details, dict) else {}
            event.record_name = event._jakh_names(event.resource_model, [event.resource_id])[0]
            reason = details.pop('reason', False)
            event.reason = reason if isinstance(reason, str) else False
            before, after = details.pop('before', None), details.pop('after', None)
            lines = []
            if isinstance(before, dict) or isinstance(after, dict):
                before, after = before or {}, after or {}
                lines += [event._jakh_change(key, before.get(key), after.get(key)) for key in sorted({*before, *after})
                          if key not in self._DERIVED and (before.get(key) or False) != (after.get(key) or False)]
            elif before is not None or after is not None:
                lines.append(event._jakh_change(False, before, after))
            for key, value in details.items():
                if key == 'changes' and isinstance(value, dict):
                    lines += [event._jakh_change(name, *(change.get(side) for side in ('before', 'after'))) if isinstance(change, dict)
                              else event._jakh_line(name, change) for name, change in value.items()]
                elif key not in self._DERIVED:
                    lines.append(event._jakh_line(key, value))
            event.story = '\n'.join(lines)

    def _jakh_names(self, model, ids):
        """Names instead of numbers, for the records this person may open; the number stays for any other."""
        if model not in self.env or not all(type(number) is int for number in ids):
            return [str(number) for number in ids]
        records = self.env[model].browse([number for number in ids if number > 0]).exists()
        # Names of rights and companies say what was given; every other record keeps its own access.
        allowed = records.sudo() if model in ('res.groups', 'res.company') else records.filtered(lambda row: row.has_access('read'))
        names = {row.id: row.display_name for row in allowed}
        return [names.get(number) or str(number) for number in ids]

    def _jakh_words(self, key, value):
        self.ensure_one()
        if value is None or value is False or value == [] or value == '':
            return self.env._('No') if value is False else self.env._('nothing')
        if value is True:
            return self.env._('Yes')
        field = self.env[self.resource_model]._fields.get(key) if self.resource_model in self.env else None
        model = self._LINKED.get(key) or (field.comodel_name if field is not None and field.relational else False)
        if model and (type(value) is int or isinstance(value, list)):
            return ', '.join(self._jakh_names(model, value if isinstance(value, list) else [value]))
        if field is not None and field.type == 'selection':
            return dict(field._description_selection(self.env)).get(value, str(value))
        if isinstance(value, dict):
            return '; '.join(self._jakh_line(name, item) for name, item in value.items())
        if isinstance(value, list):
            return ', '.join(self._jakh_words(False, item) for item in value)
        return f'{value:,.2f}'.removesuffix('.00') if isinstance(value, float) else str(value)

    def _jakh_key(self, key):
        field = self.env[self.resource_model]._fields.get(key) if self.resource_model in self.env else None
        if field is not None:
            return field._description_string(self.env)
        words = [self._LABEL_WORDS.get(word, word) for word in str(key).removesuffix('_id').replace('.', ' ').replace('_', ' ').split()]
        return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]]) if words else str(key)

    def _jakh_line(self, key, value):
        return '%s: %s' % (self._jakh_key(key), self._jakh_words(key, value))

    def _jakh_change(self, key, before, after):
        text = '%s → %s' % (self._jakh_words(key, before or None), self._jakh_words(key, after if after is not None else None))
        return '%s: %s' % (self._jakh_key(key), text) if key else text

    @api.model
    def _append(self, company, operation, resource, details=None):
        # Private server method, not RPC-callable. Only this event insertion is elevated;
        # business reads/writes remain under the original user's permissions.
        return super(AuditEvent, self.sudo()).create({
            'company_id': company.id, 'actor_id': self.env.uid,
            'operation': operation, 'resource_model': resource._name,
            'resource_id': resource.id, 'details': json.dumps(details or {}, sort_keys=True),
        })

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(self.env._('Business events are created by controlled server actions.'))

    def write(self, vals):
        raise AccessError(self.env._('Audit events are immutable.'))

    def unlink(self):
        raise AccessError(self.env._('Audit events cannot be deleted.'))


class ModuleMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _jakh_repair_menu_paths(self):
        """Keep the stored subtree index consistent with the actual menu parents.

        Native subtree moves use a text range whose ordering can depend on the
        database collation. A stale descendant path hides existing menu actions
        from designation workspaces. Rebuild only the derived index when needed;
        never change parents, actions, menu groups or user permissions here.
        """
        self.flush_model(['parent_id', 'parent_path'])
        check = """SELECT count(*) FROM ir_ui_menu child
                   LEFT JOIN ir_ui_menu parent ON parent.id = child.parent_id
                   WHERE child.parent_path IS DISTINCT FROM
                         coalesce(parent.parent_path, '') || child.id::text || '/'"""
        self.env.cr.execute(check)
        changed = self.env.cr.fetchone()[0]
        if changed:
            self._parent_store_compute()
            self.env.cr.execute(check)
            if self.env.cr.fetchone()[0]:
                raise ValidationError(self.env._('The menu hierarchy is inconsistent. Review the menu parents before continuing.'))
            self.env.transaction.invalidate_ormcache()
        return changed

    def _parent_store_update(self):
        result = super()._parent_store_update()
        if self:
            self._jakh_repair_menu_paths()
        return result

    @api.model
    def _jakh_named_native_menus(self):
        """The supplied menus whose name JAKH chose itself. An addon adds the ones it names."""
        return {xmlid for xmlid, *_rest in NATIVE_APPS} | {xmlid for xmlid, _name in RENAMED_NATIVE_MENUS} | {
            'spreadsheet_dashboard.spreadsheet_dashboard_menu_root'}

    @api.model
    def _jakh_sentence_case_native_menus(self):
        """The engine's menus and the pages they open in sentence case, like JAKH's own (owner, 18 December 2026).

        Only the English source name changes; Arabic and other translations are kept as they are. Menus JAKH
        names itself keep their chosen names.
        """
        chosen = self._jakh_named_native_menus()
        data = self.env['ir.model.data'].sudo().search([('model', '=', 'ir.ui.menu')])
        native = {row.res_id for row in data
                  if not row.module.startswith(('jakh_', '__')) and row.complete_name not in chosen}
        seen = set()
        menus = self.sudo().with_context(lang='en_US', active_test=False).browse(sorted(native)).exists()
        for menu in menus:
            if menu.name and sentence_case(menu.name) != menu.name:
                menu.write({'name': sentence_case(menu.name)})
            action = menu.action
            if not action or (action._name, action.id) in seen:
                continue
            seen.add((action._name, action.id))
            xmlid = action.get_external_id().get(action.id, '')
            name = action.with_context(lang='en_US').name
            if xmlid and not xmlid.startswith(('jakh_', '__')) and name and sentence_case(name) != name:
                action.with_context(lang='en_US').write({'name': sentence_case(name)})

    @api.model
    def _jakh_configure_module_menus(self):
        if not self.env.is_system():
            raise AccessError(self.env._('Module menu configuration requires system administration.'))
        administration = self.env.ref('jakh_core.menu_administration')
        reports = self.env.ref('jakh_core.menu_reports')
        # Native apps are apps of their own on the JAKH home screen, with contracting names.
        # Configure upstream menus, never patch upstream code. Their groups change only by an
        # owner decision (15: margins for finance only; 16: purchase analysis for procurement).
        for xmlid, name, sequence, area in NATIVE_APPS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu:
                # Always update the source term, not the administrator's chosen
                # language. Native ar.po entries supply translated menu names.
                parent = self.env.ref(area).id if area else False
                menu.with_context(lang='en_US').write({'parent_id': parent, 'name': name, 'sequence': sequence})
        for xmlid in ('jakh_core.menu_crm', 'jakh_core.menu_projects', 'jakh_core.menu_purchase', 'jakh_core.menu_stores'):
            self.env.ref(xmlid).write({'active': False})
        # Saved analytical dashboards are reports.
        saved_reports = self.env.ref('spreadsheet_dashboard.spreadsheet_dashboard_menu_root', raise_if_not_found=False)
        if saved_reports:
            saved_reports.with_context(lang='en_US').write({'parent_id': reports.id, 'name': 'Saved dashboards', 'sequence': 60})
        # My Dashboard is first in Saved Dashboards. jakh_resources explicitly installs
        # board; a core-only deployment still handles its absence safely.
        my_dashboard = self.env.ref('board.menu_board_my_dash', raise_if_not_found=False)
        if my_dashboard and saved_reports:
            my_dashboard.write({'parent_id': saved_reports.id, 'sequence': 5})
        # Technical native tools sit in Settings & Administration.
        for xmlid, sequence in ADMINISTRATION_APPS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu:
                menu.write({'parent_id': administration.id, 'sequence': sequence})
        translated = [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        for xmlid, name in RENAMED_NATIVE_MENUS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu and menu.with_context(lang='en_US').name != name:
                menu.with_context(lang='en_US').write({'name': name})
                if translated:
                    # Upstream translations describe the replaced name; this addon's ar.po
                    # supplies the new one when translations load.
                    menu.update_field_translations('name', dict.fromkeys(translated, False))
        self._jakh_sentence_case_native_menus()
        finance = self.env.ref('jakh_core.group_finance')
        for xmlid in FINANCE_ONLY_MARGIN_MENUS:
            if menu := self.env.ref(xmlid, raise_if_not_found=False):
                menu.write({'group_ids': [Command.set(finance.ids)]})
        for xmlid in FINANCE_ONLY_MARGIN_ACTIONS:
            if action := self.env.ref(xmlid, raise_if_not_found=False):
                action.write({'groups_ids': [Command.set(finance.ids)]})
        procurement = self.env.ref('jakh_core.group_procurement')
        for xmlid in PROCUREMENT_ANALYSIS_MENUS:
            if menu := self.env.ref(xmlid, raise_if_not_found=False):
                menu.write({'group_ids': [Command.link(procurement.id)]})
        # Before 30 October 2026 every other native app root was folded into Administration.
        # Give those back their own place on the home screen: nothing installed is hidden.
        admin_xmlids = {xmlid for xmlid, _sequence in ADMINISTRATION_APPS}
        for menu in administration.child_id:
            xmlid = menu.get_external_id().get(menu.id, '')
            if xmlid and not xmlid.startswith('jakh_') and xmlid not in admin_xmlids:
                menu.write({'parent_id': False})
        self._jakh_repair_menu_paths()
        return True
