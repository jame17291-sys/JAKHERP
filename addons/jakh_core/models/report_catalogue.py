"""Report catalogue (R2, 31 October 2026): every report of the ERP in one list, by subject.

Each module ships the entries for its own reports in data/report_catalogue.xml, including native
Odoo reports and reports still to be built, and an update reloads them: the list is read-only in the
application. The Reports hub (jakh_core.action_area_reports) lists
them through ``get_catalogue``, which shows a person only entries that are available, meant for
one of their groups, whose action they may open and whose menu their designation's workspace
shows (critique 63). Entries not built yet stay in the catalogue for the plan and are never shown
(critique 62). An entry links to the report where it lives; it never copies it.

Soft integrations, such as My Dashboard from the ``board`` module, name their action by XML ID
only: while the module is not installed the action does not resolve and the entry stays hidden.
"""
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

SECTIONS = [
    ('executive', 'Executive and portfolio'), ('project_cost', 'Project cost and forecast'), ('commercial', 'Commercial'),
    ('cash_finance', 'Cash and finance'), ('procurement', 'Procurement'), ('stores', 'Stores'),
    ('plant', 'Plant, equipment and tools'), ('mobilisation', 'Mobilisation and preliminaries'),
    ('subcontracts', 'Subcontracts'), ('site_quality', 'Site, schedule, quality and HSE'), ('people', 'People and labour'),
    ('tender', 'Tender and estimating'), ('system', 'System and governance'),
]
# How a report shows (views) and what it gives to take away (files), as comma-separated codes.
DISPLAYS = ('list', 'pivot', 'graph', 'form', 'calendar', 'kanban', 'dashboard', 'spreadsheet', 'board')
EXPORTS = ('xlsx', 'pdf', 'csv')
# Where each entry stood in the reports plan (design 3.4, statuses corrected by critique 57).
PLAN_STATUSES = [('keep', 'Keep'), ('improve', 'Improve'), ('move', 'Move'), ('merge', 'Merge'), ('link', 'Link'),
                 ('build', 'Build'), ('later', 'Later')]


class ReportCatalogue(models.Model):
    _name = 'jakh.report.catalogue'
    _description = 'Report catalogue entry'
    _order = 'sequence, code, id'
    _rec_names_search = ['code', 'name']

    code = fields.Char(required=True, index=True, help='Catalogue code, such as C01: the letter is the subject.')
    name = fields.Char(required=True, translate=True, help='The report\'s one name: the same in its menu, the hub, role centres and its PDF.')
    section = fields.Selection(SECTIONS, required=True, index=True, string='Subject')
    purpose = fields.Char(translate=True, help='What the report answers, in one line.')
    audience = fields.Char(translate=True, string='Who uses it')
    group_ids = fields.Many2many('res.groups', 'jakh_report_catalogue_group_rel', 'entry_id', 'group_id', string='Shown to',
                                 help='Shown to people with one of these groups (empty: everyone). Their rights, the report\'s '
                                      'own access and their workspace still decide.')
    level = fields.Selection([('project', 'Project'), ('company', 'Company'), ('both', 'Project and company')],
                             default='project', required=True)
    home_menu_id = fields.Many2one('ir.ui.menu', string='Where it lives', ondelete='set null',
                                   help='The menu the report opens from. Empty: the first menu that opens its action.')
    action_ref = fields.Char(string='Action', help='XML ID of the action to open, read when the hub loads. Empty: the menu\'s action.')
    display = fields.Char(string='Shown as', help='Comma-separated: list, pivot, graph, form, calendar, kanban, dashboard, spreadsheet, board.')
    exports = fields.Char(help='Comma-separated files it gives: xlsx, pdf, csv.')
    frequency = fields.Selection([('live', 'Live'), ('hourly', 'Hourly'), ('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly')],
                                 default='live', required=True, help='How current its figures are.')
    owner_group_id = fields.Many2one('res.groups', string='Owned by', ondelete='set null', help='The team that answers for its figures.')
    kpi_notes = fields.Html(string='Measures and conventions', translate=True,
                            help='Formulas, signs and which direction is good, for the figures this report shows.')
    status = fields.Selection([('standard', 'Available'), ('later', 'Not built yet'), ('deprecated', 'Retired')],
                              default='standard', required=True, index=True,
                              help='Only available entries are shown in the Reports hub.')
    plan_status = fields.Selection(PLAN_STATUSES, string='Plan', help='What the reports plan of 31 October 2026 decided for it.')
    native = fields.Boolean(help='A built-in report the hub links to.')
    sequence = fields.Integer(default=10)

    _code_unique = models.Constraint('UNIQUE(code)', 'A catalogue code is used once.')

    @api.constrains('display', 'exports')
    def _check_codes(self):
        for entry in self:
            if set(entry._jakh_codes('display')) - set(DISPLAYS) or set(entry._jakh_codes('exports')) - set(EXPORTS):
                raise ValidationError(self.env._('Use the listed display and export codes for catalogue entry %s.', entry.code))

    def _jakh_codes(self, field_name):
        return [code.strip() for code in (self[field_name] or '').split(',') if code.strip()]

    def _jakh_action(self):
        """The action the entry opens, read as metadata only (native /web/action/load reads actions with
        sudo too). False when its module is not installed."""
        self.ensure_one()
        if self.action_ref:
            action = self.env.ref(self.action_ref, raise_if_not_found=False)
            return action.sudo() if action and action._name.startswith('ir.actions.') else False
        return self.sudo().home_menu_id.action or False

    def _jakh_home_menu(self, action):
        """The menu the report opens from: its own, or the first page that opens its action. A page,
        not a folder that also opens it (Saved Dashboards), so a workspace that shows the folder only
        for a sub-menu it keeps (My Dashboard) does not show the report."""
        self.ensure_one()
        if self.sudo().home_menu_id:
            return self.sudo().home_menu_id
        Menu = self.env['ir.ui.menu'].sudo()
        if not action:
            return Menu
        menus = Menu.search([('action', '=', '%s,%d' % (action._name, action.id))], order='id')
        return (menus.filtered(lambda menu: not menu.child_id) or menus)[:1]

    @staticmethod
    def _jakh_menu_path(menu):
        """Where the report lives, as the menu shows it: 'Reports › Project cost & forecast › CVR'."""
        names = []
        while menu:
            names.insert(0, menu.name)
            menu = menu.parent_id
        return ' › '.join(names)

    def _jakh_can_open(self, action):
        """The user's own rights to the action: its groups, then read access to its model."""
        groups = action.group_ids if 'group_ids' in action._fields else action.browse()
        if groups and not (groups & self.env.user.all_group_ids):
            return False
        model = action.res_model if 'res_model' in action._fields else action.model if 'model' in action._fields else False
        if model:
            return model in self.env and self.env[model].has_access('read')
        return True

    @api.model
    def _jakh_available(self, visible):
        """Available entries meant for one of the user's groups whose action they may open and whose
        menu, with every menu above it, is in ``visible``: (entry, action, menu), lazily."""
        user = self.env.user
        # Entries are reference metadata; each one is checked against the user's own rights below.
        entries = self.sudo().search([('status', '=', 'standard')])
        self._jakh_prefetch_actions(entries)
        for entry in entries:
            if entry.group_ids and not (entry.group_ids & user.all_group_ids):
                continue
            action = entry._jakh_action()
            if not action or not entry.with_user(user)._jakh_can_open(action):
                continue
            menu = entry._jakh_home_menu(action)
            if not menu or not all(ancestor.id in visible for ancestor in self._jakh_menu_chain(menu)):
                continue
            yield entry, action, menu

    @api.model
    def _jakh_prefetch_actions(self, entries):
        """Read the menu actions of ``entries`` with one query per action model (15 November 2026).

        A menu's action is a reference, so every entry's action used to be a record of its own:
        reading its groups and model cost two queries per entry, about 150 per hub load. This only
        fills the record cache; the checks in ``_jakh_available`` still read the same values."""
        actions_by_model = defaultdict(set)
        for menu in entries.filtered(lambda entry: not entry.action_ref).home_menu_id:
            if menu.action:
                actions_by_model[menu.action._name].add(menu.action.id)
        for model, ids in actions_by_model.items():
            actions = self.env[model].sudo().browse(sorted(ids)).exists()
            names = [name for name in ('group_ids', 'res_model', 'model') if name in actions._fields]
            if actions and names:
                actions.fetch(names)

    @staticmethod
    def _jakh_menu_chain(menu):
        chain = menu.browse()
        while menu:
            chain |= menu
            menu = menu.parent_id
        return chain

    @api.model
    def _jakh_has_entries(self, visible):
        """Whether the hub has an entry for the user among the menus in ``visible``; menu loading asks
        it before the menus are loaded, so it cannot read them back."""
        return self.env.user._is_internal() and next(self._jakh_available(visible), None) is not None

    @api.model
    def get_catalogue(self):
        """The Reports hub: available entries by subject that this person may open from their workspace."""
        user = self.env.user
        if not user._is_internal():
            raise AccessError(self.env._('An internal account is required.'))
        # Menus the user's rights and workspace show (cached per user and language).
        visible = {key for key in self.env['ir.ui.menu'].load_menus(False) if isinstance(key, int)}
        sections = dict(self._fields['section']._description_selection(self.env))
        levels = dict(self._fields['level']._description_selection(self.env))
        frequencies = dict(self._fields['frequency']._description_selection(self.env))
        found = {}
        for entry, action, menu in self._jakh_available(visible):
            found.setdefault(entry.section, []).append({
                'code': entry.code, 'name': entry.name, 'purpose': entry.purpose or '', 'audience': entry.audience or '',
                'display': entry._jakh_codes('display'), 'exports': entry._jakh_codes('exports'),
                'level': levels.get(entry.level, ''), 'frequency': frequencies.get(entry.frequency, ''), 'native': entry.native,
                'where': self._jakh_menu_path(menu), 'menu_id': menu.id, 'opens': action.id,
                # Open through the menu when it runs the same action, so the area and breadcrumbs follow.
                'action_id': False if menu.action == action else action.id,
            })
        return [{'key': key, 'label': sections[key], 'entries': found[key]} for key, _label in SECTIONS if key in found]
