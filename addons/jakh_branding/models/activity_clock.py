"""The activity clock reads every screen (R44, 18 November 2026).

The owner saw late activities on screens such as Time Off that the clock in the top bar never showed: the
clock counted only the activities assigned to the person signed in, only in the companies selected in the
company switcher, and only one activity per record. The clock now has two labelled parts:

- **My activities** (first, as before; the badge still counts my late and today ones): every activity
  assigned to me, per screen, in every company I have, each activity counted (the bus counter and the
  activity list count activities, not records).
- **Others' activities you can see**: per screen, the late, today and future activities assigned to anyone
  else (or to nobody yet) on records I may read under the existing access rules, in every company I have.
  Their late ones put a red marker on the clock without adding to the badge.

Every screen counts: any record type carrying open activities is read, through the activity access rule
itself (the assignee, or read access to the record), never through a list of known screens or menus. Each
part is one grouped count per kind (at most five record types per query, the size the activity access rule
evaluates in SQL), never a query per record.

Deadlines that are not activities (task deadlines, approval steps, RFI and review due dates) stay where they
are owned: approval steps already give each approver an activity (jakh_core approvals), project exceptions
schedule one on the responsible, and RFIs, submittals and document reviews past due are the Engineer's or
the reviewer's register dates shown in My Approvals, the RFI court and the dashboard reminders. Mixing them in
would count the same work twice and the clock would no longer equal the activity list it opens.
"""
from collections import defaultdict

from odoo import api, fields, models
from odoo.tools.misc import frozendict, split_every
from odoo.addons.mail.models.mail_message import MAX_COMODELS_FOR_DOMAIN

from ..app_icons import icon_url

# The activity list the counts open: rows open the document; the assignee is a column.
ACTIVITY_VIEWS = {'list': 'mail.mail_activity_view_tree_open_target', 'kanban': 'mail.mail_activity_view_kanban_open_target',
                  'search': 'mail.mail_activity_view_search'}
# A screen's register opens on a list or cards; analysis menus (graphs, pivots) are not where its records live.
REGISTER_VIEWS = ('list', 'kanban')
TIMINGS = ('overdue', 'today', 'planned')


class ActivityClock(models.Model):
    _inherit = 'res.users'

    # ------------------------------------------------------------------
    # Screen names
    # ------------------------------------------------------------------
    @api.model
    @api.ormcache()
    def _jakh_activity_screen_menus(self):
        """{record type: menu id} for JAKH record types: the menu of the screen that lists them. One menu
        opening the type's list or cards, else the one of those listing all its records (no fixed filter).
        Menus are configuration, read once per registry and cleared with the menu cache; the name is read in
        the reader's language."""
        menus = self.env['ir.ui.menu'].sudo().search([('action', '!=', False)], order='sequence, id')
        candidates = defaultdict(list)
        for menu in menus:
            action = menu.action
            if action._name != 'ir.actions.act_window' or not action.res_model or not action.res_model.startswith('jakh.'):
                continue
            if (action.view_mode or 'list').split(',')[0].strip() not in REGISTER_VIEWS:
                continue
            candidates[action.res_model].append((menu, (action.domain or '').strip() in ('', '[]')))
        chosen = {}
        for model, rows in candidates.items():
            for pool in (rows, [row for row in rows if row[1]]):
                if len({menu.name for menu, _open in pool}) == 1:
                    chosen[model] = pool[0][0].id
                    break
        return frozendict(chosen)

    @api.model
    def _jakh_activity_screen_name(self, model_name):
        """The screen's user-facing name in the reader's language: a JAKH screen's own menu name ("Project
        exceptions", "Supplier responses"), otherwise the record type's name, which the native screens
        already use ("Time Off", "Lead", "Sales Order"). Never the technical model name."""
        menu_id = self._jakh_activity_screen_menus().get(model_name)
        if menu_id:
            name = self.env['ir.ui.menu'].sudo().browse(menu_id).name
            if name:
                return name
        # sudo: the record type's display name (configuration, as the engine's own activity menu reads it).
        return self.env['ir.model'].sudo()._get(model_name).name or model_name

    @api.model
    def _jakh_activity_icon(self, model_name):
        module = model_name in self.env and self.env[model_name]._original_module
        return icon_url(module) if module else icon_url('mail')

    # ------------------------------------------------------------------
    # My activities
    # ------------------------------------------------------------------
    @api.model
    def _get_activity_groups(self):
        groups = super()._get_activity_groups()
        for group in groups:
            if group.get('type') == 'meeting':
                # The engine's label has no Arabic.
                group['name'] = self.env._('Upcoming meetings')
        return groups

    def _divide_activities_in_groups(self, activities):
        """Native grouping (screen, or "Other activities" for records I may not read), but every activity
        counts: the engine keeps one activity per record, so two late activities on one record read as one."""
        groups = super()._divide_activities_in_groups(activities)

        def record(activity):
            return (activity.res_model, activity.res_id) if activity.res_model else activity.id
        siblings = defaultdict(list)
        for activity in activities:
            siblings[record(activity)].append(activity.id)
        result = []
        for group in groups:
            shown = self.env['mail.activity'].browse(group['activity_ids'])
            every = self.env['mail.activity'].browse(list(dict.fromkeys(
                ident for activity in shown for ident in siblings[record(activity)])))
            result.append(self._format_activity_group(group['model'], every or shown))
        return result

    def _format_activity_group(self, model_name, activities):
        group = super()._format_activity_group(model_name, activities)
        if model_name == 'mail.activity':
            # The engine's label has no Arabic.
            group['name'] = self.env._('Other activities')
        else:
            group['name'] = self._jakh_activity_screen_name(model_name)
        return group

    # ------------------------------------------------------------------
    # Others' activities
    # ------------------------------------------------------------------
    @api.model
    def _jakh_activity_today(self):
        """Today as the reader's own activities are dated (the engine uses the assignee's time zone)."""
        return fields.Date.context_today(self.with_context(tz=self.env.user.tz or self.env.context.get('tz')))

    @api.model
    def _jakh_activity_clock_others(self):
        """Late, today and future activities of others on records the current user may read, per screen.

        Read as the user, with the activity access rule (assigned to the user, or read access to the
        record) in every company the user has. Activities assigned to nobody yet (a role) count here too."""
        user = self.env.user
        empty = {'groups': [], 'overdue_count': 0, 'today_count': 0, 'planned_count': 0, 'total_count': 0,
                 'company_ids': [], 'views': {}}
        if not user._is_internal():
            return empty
        Activity = self.env['mail.activity'].with_context(allowed_company_ids=user.company_ids.ids, active_test=True)
        others = ['|', ('user_id', '=', False), ('user_id', '!=', user.id)]
        # sudo: only the names of the record types that carry open activities of others, to split the user's
        # own grouped count below into at most MAX_COMODELS_FOR_DOMAIN types per query (the activity access
        # rule is evaluated in SQL up to that size). No record, count or assignee comes from this read.
        # A record type the user may not read at all has no record they may read (and the activity rule would
        # refuse the whole query for it).
        types = [model for (model,) in Activity.sudo()._read_group(others + [('res_model', '!=', False)], ['res_model'])
                 if model in self.env and self.env[model].has_access('read')]
        today = self._jakh_activity_today()
        counts = defaultdict(lambda: dict.fromkeys(TIMINGS, 0))
        for chunk in split_every(MAX_COMODELS_FOR_DOMAIN, sorted(types), list):
            for model, day, count in Activity._read_group(others + [('res_model', 'in', chunk)],
                                                          ['res_model', 'date_deadline:day'], ['__count']):
                timing = 'overdue' if day < today else 'today' if day == today else 'planned'
                counts[model][timing] += count
        groups = []
        for model, row in counts.items():
            groups.append({'model': model, 'name': self._jakh_activity_screen_name(model), 'icon': self._jakh_activity_icon(model),
                           'overdue_count': row['overdue'], 'today_count': row['today'], 'planned_count': row['planned'],
                           'total_count': row['overdue'] + row['today'] + row['planned']})
        groups.sort(key=lambda group: (-group['overdue_count'], -group['today_count'], group['name'].casefold(), group['model']))
        views = {}
        for key, xmlid in ACTIVITY_VIEWS.items():
            view = self.env.ref(xmlid, raise_if_not_found=False)
            views[key] = view.id if view else False
        return dict(empty, groups=groups, company_ids=user.company_ids.ids, views=views,
                    **{'%s_count' % timing: sum(group['%s_count' % timing] for group in groups) for timing in ('overdue', 'today', 'planned', 'total')})

    @api.model
    def _jakh_activity_clock(self):
        """The whole clock as the current user sees it, in every company the user has: (my activity groups,
        others' activities). The systray reads the same through its store handler."""
        users = self.with_context(allowed_company_ids=self.env.user.company_ids.ids)
        return users._get_activity_groups(), users._jakh_activity_clock_others()

    @api.model
    def _jakh_activity_clock_totals(self):
        """{'mine': {timing: n}, 'others': {timing: n}}: what the clock shows, summed (verification)."""
        mine_groups, others = self._jakh_activity_clock()
        mine = dict.fromkeys(TIMINGS, 0)
        for group in mine_groups:
            if group.get('type') == 'activity':
                mine['overdue'] += group['overdue_count']
                mine['today'] += group['today_count']
                mine['planned'] += group['planned_count']
        return {'mine': mine, 'others': {timing: others['%s_count' % timing] for timing in TIMINGS},
                'badge': mine['overdue'] + mine['today']}
