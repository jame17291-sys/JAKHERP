"""What needs me now, for every role that touches fabrication.

The ERP's own dashboards already show each designation its figures and reminders. This adds the workshop to them and
gives production its own dashboard. Every number is counted with the reader's own access and opens the same records.
"""
import json
from functools import lru_cache
from pathlib import Path
from dateutil.relativedelta import relativedelta
from odoo import api, fields, models
from odoo.addons.jakh_core.models.documentation import localized
from .access import PRODUCTION

M = 'jakh_manufacturing.'
RELEASE, OPEN = 'jakh.fabrication.release', [('state', 'in', ('work', 'released')), ('accepted_by', '=', False)]
# What each desk decides or does next. Its own dashboard and the first page of Manufacturing both use it.
DESKS = {
    'quality': ('components', 'to_inspect', 'receiving', 'to_rework', 'operation_checks', 'tests', 'curing_failed', 'notices', 'recalled'),
    'stores': ('scrap', 'away', 'waste', 'notices'),
    'finance': ('scrap', 'reversal', 'loss', 'costs'),
    'audit': ('costs', 'notices'),
    'projects': ('review', 'change', 'designs', 'concessions', 'rework', 'sharing', 'site', 'late'),
    'procurement': ('notices', 'away'),
    'engineer': ('designs', 'concessions', 'curing_failed'),
    'planner': ('unreleased', 'late'),
    'operator': ('operation_checks', 'tools'),
}
DESK_OF_GROUP = {
    'jakh_core.group_quality': 'quality', 'jakh_core.group_storekeeper': 'stores', 'jakh_core.group_finance': 'finance', 'jakh_core.group_auditor': 'audit',
    'jakh_core.group_project_manager': 'projects', 'jakh_core.group_procurement': 'procurement', 'jakh_core.group_technical': 'engineer',
    'jakh_core.group_planner': 'planner', 'mrp.group_mrp_user': 'operator',
}


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _fabrication_batches(self, *checks):
        """Open batches that meet one of these checks. The checks read computed quantities, so they return record ids."""
        if not self._jakh_readable(RELEASE):
            return [[] for _check in checks]
        batches = self.env[RELEASE].search(OPEN + self._jakh_scope()).sudo()
        return [batches.filtered(check).ids for check in checks]

    @api.model
    def _released_demands(self):
        """Requests that a fabrication release already covers."""
        releases = self.env[RELEASE].sudo().search(self._jakh_scope())
        return (releases.demand_id | releases.extra_demand_ids).ids

    @api.model
    def _fabrication_rows(self, *keys):
        _, today = self.env._, self._jakh_today()
        found = {}
        ids = {
            'to_inspect': lambda row: not row.recalled and bool(row._ready_lots()),
            'to_replace': lambda row: row.to_replace,
            'to_rework': lambda row: row.to_rework,
        }
        wanted = [key for key in keys if key in ids]
        if wanted:
            found = dict(zip(wanted, self._fabrication_batches(*(ids[key] for key in wanted)), strict=True))
        batch = M + 'releases'
        labels = {
            'unreleased': _('Fabrication requests without a release'),
            'making': _('Batches in production'),
            'review': _('Fabrication batches to approve'),
            'change': _('Engineering changes to approve'),
            'late': _('Fabrication batches past their promised date'),
            'components': _('Batches waiting for a component inspection'),
            'to_inspect': _('Batches with finished lots to inspect'),
            'to_replace': _('Batches that need replacement units'),
            'to_rework': _('Batches with a lot sent to rework'),
            'site': _('Released batches waiting for site acceptance'),
            'recalled': _('Batches on recall hold'),
            'rework': _('Rework orders to approve'),
            'sharing': _('Requests for shared stock to decide'),
            'receiving': _('Shared units to inspect on arrival'),
            'notices': _('Supplier recalls on hold'),
            'away': _('Goods overdue from subcontractors'),
            'scrap': _('Scrap records to decide'),
            'waste': _('Waste transfers without a final record'),
            'reversal': _('Production reversals to decide'),
            'loss': _('Repair and reversal losses to charge'),
            'costs': _('Fabrication costs to correct or charge'),
            'stopped': _('Work centres stopped now'),
            'operations': _('Operations ready to start'),
            'running': _('Operations in progress'),
            'tools': _('Moulds and tools to service'),
            'tests': _('Strength tests due'),
            'curing_failed': _('Units with a failed strength test'),
            'designs': _('Standard designs to approve'),
            'concessions': _('Units to accept as they are'),
            'operation_checks': _('Workshop checks waiting'),
        }
        rows = {
            'unreleased': ('jakh.fabrication.demand', [('id', 'not in', self._released_demands() if 'unreleased' in keys else [])], M + 'action_demands'),
            'making': (RELEASE, [('state', '=', 'work')], batch),
            'review': (RELEASE, [('state', '=', 'review')], batch),
            'change': (RELEASE, [('state', '=', 'change')], batch),
            'late': (RELEASE, [
                ('promised', '<', today), ('accepted_by', '=', False), ('state', '!=', 'draft')], batch),
            'components': (RELEASE, [
                ('state', '=', 'work'), ('checked_by', '=', False), ('production_id', '!=', False)], batch),
            'to_inspect': (RELEASE, [('id', 'in', found.get('to_inspect', []))], batch),
            'to_replace': (RELEASE, [('id', 'in', found.get('to_replace', []))], batch),
            'to_rework': (RELEASE, [('id', 'in', found.get('to_rework', []))], batch),
            'site': (RELEASE, [('state', '=', 'released'), ('accepted_by', '=', False)], batch),
            'recalled': (RELEASE, [('recalled', '=', True)], batch),
            'rework': ('jakh.fabrication.rework', [('state', '=', 'requested')], M + 'action_reworks'),
            'sharing': ('jakh.fabrication.transfer', [('state', '=', 'requested')], M + 'action_transfers'),
            'receiving': ('jakh.fabrication.transfer', [
                ('state', '=', 'approved'), ('kind', '=', 'units'), ('checked_by', '=', False)], M + 'action_transfers'),
            'notices': ('jakh.fabrication.notice', [('state', '=', 'open')], M + 'action_notices'),
            'away': ('jakh.fabrication.custody', [('state', '=', 'out'), ('due_on', '<', today)], M + 'action_custodies'),
            'scrap': ('jakh.fabrication.scrap', [('state', '=', 'requested')], M + 'action_scraps'),
            'waste': ('jakh.fabrication.waste', [('state', '=', 'dispatched')], M + 'action_waste'),
            'reversal': ('jakh.fabrication.reversal', [('state', '=', 'requested')], M + 'action_reversals'),
            'loss': ('jakh.fabrication.loss', [('state', '=', 'open')], M + 'action_losses'),
            'costs': ('jakh.fabrication.cost', [('status', 'not in', ('matched', False))], M + 'action_costs'),
            'stopped': ('jakh.fabrication.stoppage', [('ended_on', '=', False)], M + 'action_stoppages'),
            'operations': ('mrp.workorder', [('state', '=', 'ready')], 'mrp.mrp_workorder_todo'),
            'running': ('mrp.workorder', [('state', '=', 'progress')], 'mrp.mrp_workorder_todo'),
            'tools': ('jakh.fabrication.tool', [('state', '=', 'ready'), ('due', '=', True)], M + 'action_tools'),
            'tests': ('jakh.curing.test', [('state', '=', 'waiting'), ('curing_id.state', 'in', ('curing', 'failed')),
                                           ('due_at', '<=', fields.Datetime.now())], M + 'action_curing_tests'),
            'curing_failed': ('jakh.curing', [('state', '=', 'failed')], M + 'action_curings'),
            'designs': ('mrp.bom', [('jakh_method', 'in', ('order', 'stock')), ('design_state', '=', 'review')], M + 'action_designs'),
            'concessions': ('jakh.fabrication.concession', [('state', '=', 'requested')], M + 'action_concessions'),
            'operation_checks': ('jakh.quality.check', [('state', '=', 'waiting'), ('stage', 'in', ('operation', 'finished'))], M + 'action_workshop_checks'),
        }
        return [(labels[key], *rows[key]) for key in keys]

    def _with_fabrication(self, data, *keys):
        """Add this role's fabrication reminders after its own ones. Rows with nothing to do are left out."""
        if data:
            rows = self._jakh_reminders(self._fabrication_rows(*keys), self._jakh_scope())
            data['reminders'] = [*data.get('reminders', []), *(row for row in rows if row['count'])]
        return data

    @api.model
    def _jakh_role_centre_quality_docs(self, period):
        return self._with_fabrication(super()._jakh_role_centre_quality_docs(period), *DESKS['quality'])

    @api.model
    def _jakh_role_centre_stores(self, period):
        return self._with_fabrication(super()._jakh_role_centre_stores(period), *DESKS['stores'])

    @api.model
    def _jakh_role_centre_accounting(self, period):
        return self._with_fabrication(super()._jakh_role_centre_accounting(period), *DESKS['finance'])

    @api.model
    def _jakh_role_centre_finance_exec(self, period):
        return self._with_fabrication(super()._jakh_role_centre_finance_exec(period), *DESKS['finance'])

    @api.model
    def _jakh_role_centre_audit(self, period):
        return self._with_fabrication(super()._jakh_role_centre_audit(period), *DESKS['audit'])

    @api.model
    def _jakh_role_centre_projects(self, period):
        return self._with_fabrication(super()._jakh_role_centre_projects(period), *DESKS['projects'])

    @api.model
    def _jakh_role_centre_leadership(self, period):
        return self._with_fabrication(super()._jakh_role_centre_leadership(period), 'concessions', 'late', 'notices', 'recalled')

    @api.model
    def _jakh_role_centre_procurement(self, period):
        return self._with_fabrication(super()._jakh_role_centre_procurement(period), *DESKS['procurement'])

    @api.model
    def _jakh_role_centre_site(self, period):
        engineer = DESKS['engineer'] if self.env.user.has_group('jakh_core.group_technical') else ()
        return self._with_fabrication(super()._jakh_role_centre_site(period), *engineer, 'site')

    @api.model
    def _jakh_role_centre_production(self, period):
        """The workshop's own dashboard. An operator sees operations, a production manager sees batches as well."""
        _, scope = self.env._, self._jakh_scope()
        balance = self._jakh_count_balance
        manager = self.env.user.has_group(PRODUCTION) or self.env.user.has_group('base.group_system')
        kpis = [balance(key, *row) for key, row in zip(
            ('batches', 'operations_ready', 'operations_running'), self._fabrication_rows('making', 'operations', 'running'), strict=True)]
        gauges, chart, keys = [], False, ['stopped']
        if not manager or not self._jakh_readable(RELEASE):
            kpis = kpis[1:]  # An operator works on operations, not on batches.
        else:
            lots, passed = 'jakh.fabrication.inspection', [('result', '=', 'pass')]
            kpis[1:1] = [
                self._jakh_flow('passed', _('Units passed by quality'), lots, scope + passed, 'create_date', 'quantity', M + 'releases',
                                period, unit='count'),
                self._jakh_flow('rejected', _('Units rejected by quality'), lots, scope + [('result', '=', 'reject')], 'create_date', 'quantity',
                                M + 'releases', period, unit='count')]
            for kpi in kpis[1:3]:
                kpi['domain'] = [('inspections', 'any', kpi['domain'])]  # The figure opens the batches behind it.
            since = fields.Datetime.to_string(fields.Datetime.now() - relativedelta(days=90))
            recent = scope + [('create_date', '>=', since)]
            first = self.env[lots].search(recent + [('previous_id', '=', False)])
            open_batches = self.env[RELEASE].search(OPEN + scope + [('promised', '!=', False)])
            on_time = open_batches.filtered(lambda row: row.promised >= fields.Date.context_today(self))
            gauges = [
                self._jakh_gauge('first_pass', _('Lots passed the first time (90 days)'), self._jakh_ratio(
                    100 * len(first.filtered(lambda row: row.result == 'pass')), len(first)), 95, 100, action=M + 'releases',
                    domain=[('inspections', 'any', recent)]),
                self._jakh_gauge('on_schedule', _('Open batches within their promised date'), self._jakh_ratio(100 * len(on_time), len(open_batches)),
                                 90, 100, action=M + 'releases', domain=OPEN + scope)]
            chart = {'key': 'quality', 'label': _('Units passed and rejected by month'), 'kind': 'bars', 'unit': 'count', 'series': self._jakh_monthly_series([
                (_('Passed'), lots, scope + passed, 'create_date', 'quantity', 1),
                (_('Rejected'), lots, scope + [('result', '=', 'reject')], 'create_date', 'quantity', 1)], period)}
            keys = ['late', 'components', 'to_inspect', 'to_replace', 'to_rework', 'operation_checks', 'curing_failed', 'tools', 'change', 'stopped', 'away',
                    'notices', 'recalled']
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': gauges, 'chart': chart,
            'reminders': self._jakh_reminders(self._fabrication_rows(*keys), scope),
            'reports': self._jakh_reports([
                (_('Planning board'), M + 'action_board'), (_('Material plan'), M + 'action_material_plan'),
                (_('Fabrication releases'), M + 'releases'), (_('Workshop capacity'), M + 'action_capacity'),
                (_('Sub-assemblies'), M + 'action_parts'), (_('Rework orders'), M + 'action_reworks'),
                (_('Scrap records'), M + 'action_scraps'), (_('Work centre stoppages'), M + 'action_stoppages')] if manager else [
                (_('Operations'), 'mrp.mrp_workorder_todo'), (_('Work centre stoppages'), M + 'action_stoppages')]),
            'notice': _('Active company only. Quantities are in each product’s own unit.'),
        }


class WorkboardRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    def _ready_lots(self):
        """Finished lots that wait for their first decision and can be judged now."""
        self.ensure_one()
        waiting = self._undecided_lots()
        if not waiting:
            return waiting
        ready = self.env['stock.lot']
        for _holder, orders, _quantity in self._unit_buckets():
            if all(order.state == 'done' for order in orders):
                ready = ready | waiting.filtered(lambda lot, made=orders._fabrication_lots(): lot in made)
        return ready


@lru_cache(maxsize=1)
def guide():
    return json.loads((Path(__file__).resolve().parent / 'guide.json').read_text())


class Documentation(models.AbstractModel):
    _inherit = 'jakh.documentation'

    def _articles(self):
        return super()._articles() + [dict(key=row['key'], title=localized(row['title'], self.env.lang), models=row['models'], **{
            part: localized(row[part], self.env.lang) for part in ('purpose', 'steps', 'checks', 'terms')}) for row in guide()]

    def _topic(self, model, menu, menus):
        for row in guide():
            if model in row['models'] or menu.get('xmlid') in row.get('menus', ()):
                return row['key']
        topic = super()._topic(model, menu, menus)
        area = menus.get(menu.get('app_id'), menu).get('xmlid')
        return 'manufacturing' if topic == 'reference' and area == 'mrp.menu_mrp_root' else topic
