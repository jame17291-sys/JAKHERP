from collections import defaultdict
import re

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

# Designation preset -> role centre family. A family without an installed
# provider falls back to the shared overview.
ROLE_FAMILIES = {
    'production_manager': 'production', 'production_operator': 'production',
    'cfo': 'finance_exec', 'director': 'leadership',
    'project_manager': 'projects', 'planner': 'projects',
    'commercial_manager': 'commercial', 'quantity_surveyor': 'commercial',
    'tendering_manager': 'tendering', 'estimator': 'tendering',
    'procurement': 'procurement', 'purchase_manager': 'procurement', 'subcontractor_manager': 'commercial',
    'storekeeper': 'stores', 'inventory_manager': 'stores',
    'site_engineer': 'site', 'technical_engineer': 'site',
    'quality_hse': 'quality_docs', 'document_controller': 'quality_docs',
    'accountant': 'accounting', 'project_accountant': 'accounting', 'ap_clerk': 'accounting', 'ar_clerk': 'accounting',
    'auditor': 'audit', 'hr_manager': 'hr', 'timekeeper': 'hr', 'plant_manager': 'plant',
    'workshop_supervisor': 'plant', 'maintenance_technician': 'plant', 'fleet_coordinator': 'plant',
}
# 9 December 2026: a system administrator may view any role centre (they can already read all its data). Without a
# designation they see the leadership one until they pick another; the pick travels with each request.


def role_family_labels(env):
    _ = env._
    return {'leadership': _('Directors and leadership'), 'finance_exec': _('Finance executive'),
            'production': _('Fabrication workshop'),
            'projects': _('Project management'), 'commercial': _('Commercial and quantity surveying'),
            'tendering': _('Tendering and estimating'), 'procurement': _('Procurement'), 'stores': _('Stores'),
            'site': _('Site engineering'), 'quality_docs': _('Quality, HSE and documents'),
            'accounting': _('Accounting'), 'audit': _('Audit'), 'hr': _('People and HR'),
            'plant': _('Plant and equipment')}


# Period to date (month, quarter, year), or the last twelve months to today compared with the twelve before
# (18 November 2026: a demonstration database's history is fixed, so its month to date reads 0).
PERIODS = ('month', 'quarter', 'year', 'twelve_months')
# R44: the project manager's and director's dashboards add attention, health, outlook, bids and pipeline.
SECTIONS = ('kpis', 'gauges', 'chart', 'reminders', 'reports', 'attention', 'health', 'outlook', 'bids', 'pipeline')
LAYOUT_LIMIT = 80
# Pages whose boxes each user can drag into their own order (9 December 2026): the home apps, an area overview (by its
# menu's XML ID) and the report hub. The keys are menu XML IDs or ids and report-topic codes, checked by shape only:
# an order is a preference over what the person already sees, so an unknown key changes nothing.
PAGE_ORDER = re.compile(r'^(home|report_hub|area:[A-Za-z0-9_]+\.[A-Za-z0-9_]+)$')
PAGE_KEY = re.compile(r'^[A-Za-z0-9_.:-]{1,80}$')
PAGE_KEYS_LIMIT, PAGE_ORDERS_LIMIT = 200, 40


class Users(models.Model):
    _inherit = 'res.users'

    # Personal role-centre layout per family: {"<family>": {"order": [...], "hidden": [...]}}.
    jakh_role_centre_layout = fields.Json(string='Role centre layout', copy=False)
    # Personal box order per page: {"home": [...], "area:<module>.<menu>": [...], "report_hub": [...]}.
    jakh_page_orders = fields.Json(string='Dashboard box order', copy=False)

    @api.model
    def set_jakh_page_order(self, page, order):
        """Save the caller's own box order for one page; an empty list restores the standard order."""
        if (not isinstance(page, str) or not PAGE_ORDER.match(page) or not isinstance(order, list)
                or len(order) > PAGE_KEYS_LIMIT or len(set(map(str, order))) != len(order)
                or any(not isinstance(key, str) or not PAGE_KEY.match(key) for key in order)):
            raise ValidationError(self.env._('Unknown dashboard layout.'))
        user = self.env.user
        orders = {key: value for key, value in (user.jakh_page_orders or {}).items() if key != page}
        if order:
            if len(orders) >= PAGE_ORDERS_LIMIT:
                raise ValidationError(self.env._('Too many personal dashboard layouts; reset one first.'))
            orders[page] = order
        # Only the caller's own preference field is written.
        user.sudo().write({'jakh_page_orders': orders or False})
        return True


class Http(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        """The person's own dashboard box orders, so the home screen and areas draw in that order at once."""
        result = super().session_info()
        if self.env.user._is_internal():
            result['jakh_page_orders'] = self.env.user.jakh_page_orders or {}
        return result


class Dashboard(models.AbstractModel):
    _name = 'jakh.dashboard'
    _description = 'Permission-aware JAKH Dashboard'

    @api.model
    def get_data(self, project_offsets=None, project_limit=20, period=None, role_family=None):
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(self.env._('An internal account is required.'))
        self = self._jakh_role_view(role_family)
        today = fields.Date.to_string(fields.Date.context_today(self))
        overdue = [
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['not_paid', 'partial']),
            ('invoice_date_due', '<', today),
        ]
        candidates = [
            (self.env._('Active projects'), 'project.project', [('active', '=', True)], 'jakh_core.action_projects'),
            (self.env._('Open opportunities'), 'crm.lead', [('type', '=', 'opportunity'), ('active', '=', True), ('probability', '<', 100)], 'jakh_core.action_crm'),
            (self.env._('Estimates awaiting approval'), 'jakh.estimate', [('state', '=', 'review')], 'jakh_estimate.action_estimate'),
            (self.env._('Requisitions awaiting approval'), 'jakh.purchase.request', [('state', '=', 'submitted')], 'jakh_operations.action_purchase_requests'),
            (self.env._('Certificates awaiting approval'), 'jakh.payment.certificate', [('state', '=', 'submitted')], 'jakh_operations.action_payment_certificates'),
            (self.env._('Priced variations awaiting approval'), 'jakh.project.variation', [('state', '=', 'priced')], 'jakh_operations.action_variations'),
            (self.env._('Budget revisions awaiting approval'), 'jakh.project.budget.revision', [('state', '=', 'submitted')], 'jakh_operations.action_budget_revisions'),
            (self.env._('Forecasts awaiting approval'), 'jakh.project.forecast', [('state', '=', 'submitted')], 'jakh_operations.action_forecasts'),
            (self.env._('Pending receipts'), 'stock.picking', [('picking_type_code', '=', 'incoming'), ('state', 'not in', ['draft', 'done', 'cancel'])], 'stock.action_picking_tree_incoming'),
            (self.env._('Overdue customer invoices'), 'account.move', overdue + [('move_type', '=', 'out_invoice')], 'account.action_move_out_invoice_type'),
            (self.env._('Overdue vendor bills'), 'account.move', overdue + [('move_type', '=', 'in_invoice')], 'account.action_move_in_invoice_type'),
            (self.env._('Open quality / HSE actions'), 'jakh.assurance.case', [('state', 'not in', ['closed', 'cancelled'])], 'jakh_assurance.action_cases'),
            (self.env._('Documents awaiting approval'), 'jakh.document.revision', [('state', '=', 'submitted')], 'jakh_assurance.action_revisions'),
        ]
        cards = []
        targets = self._jakh_refs(action for _label, _model, _domain, action in candidates)
        for label, model, domain, action in candidates:
            if model not in self.env:
                continue
            Model = self.env[model]
            if not Model.has_access('read'):
                continue
            if 'company_id' in Model._fields:
                domain = domain + [('company_id', 'in', self.env.companies.ids)]
            target = targets.get(action)
            if not target:
                continue
            # Native /web/action/load also reads action metadata with sudo.
            # Staff need no administration rights to use an allowed action.
            # Never elevate the business model, count, domain or record access.
            action_groups = target.sudo().group_ids
            if action_groups and not (action_groups & self.env.user.all_group_ids):
                continue
            cards.append({'label': label, 'count': Model.search_count(domain), 'action': action, 'domain': domain})
        portfolio = []
        if ('jakh.construction.control' in self.env and any(self.env.user.has_group('jakh_core.' + role)
                for role in ('group_manager', 'group_project_manager', 'group_finance'))):
            portfolio = self.env['jakh.construction.control'].get_portfolio(
                project_offsets=project_offsets, project_limit=project_limit)
        return {
            'role_centre': self._jakh_role_centre(period),
            'role_choices': self._jakh_role_choices(),
            'companies': self.env.companies.mapped('name'),
            'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
            'cards': cards,
            'portfolio': portfolio,
            # The guided project set-up (jakh_workflow), for people who may start one.
            'project_setup': bool('jakh.project.onboarding' in self.env
                                  and self.env['jakh.project.onboarding'].has_access('create')),
            'notice': self.env._('Record counts for your selected companies and access rights. Overdue invoices and bills include only posted, unpaid or partially paid documents past their due date; payments in progress are excluded. Pending receipts exclude drafts and completed or cancelled transfers. No currency amounts are combined.'),
        }

    @api.model
    def get_role_centre(self, period=None, role_family=None):
        """Only the role centre depends on the period: switching month, quarter, year or
        twelve months reloads it alone, never the record cards or the project portfolio.
        Without a period, the database's default period (_jakh_default_period)."""
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(self.env._('An internal account is required.'))
        return self._jakh_role_view(role_family)._jakh_role_centre(period)

    @api.model
    def _jakh_role_view(self, role_family):
        """The role centre a system administrator asked to see, carried in the context; ignored for everyone else."""
        if role_family and self.env.user.has_group('base.group_system') and role_family in self._jakh_role_providers():
            return self.with_context(jakh_role_view=role_family)
        return self.with_context(jakh_role_view=False)

    @api.model
    def _jakh_role_providers(self):
        return [family for family in role_family_labels(self.env)
                if callable(getattr(self, '_jakh_role_centre_%s' % family, None))]

    @api.model
    def _jakh_role_choices(self):
        """For a system administrator: every role centre installed here, to view as that role."""
        if not self.env.user.has_group('base.group_system'):
            return []
        labels = role_family_labels(self.env)
        return [{'family': family, 'label': labels[family]} for family in self._jakh_role_providers()]

    # ------------------------------------------------------------ role centres

    @api.model
    def _jakh_role_centre(self, period=None):
        """Role-specific KPIs, gauges, chart, reminders and reports for the user's designation."""
        if period not in PERIODS:
            period = self._jakh_default_period()
        preset = self.env.user.jakh_access_preset_id
        family = ROLE_FAMILIES.get(preset.code)
        title = preset.name
        if self.env.user.has_group('base.group_system'):
            # Without a pick an administrator keeps their own designation's centre, or the shared overview.
            chosen = self.env.context.get('jakh_role_view')
            if chosen and chosen != family and chosen in self._jakh_role_providers():
                family, title = chosen, role_family_labels(self.env)[chosen]
        provider = family and getattr(self, '_jakh_role_centre_%s' % family, None)
        if not provider:
            return False
        data = provider(period)
        if not data:
            return False
        company = self.env.company
        layout = (self.env.user.jakh_role_centre_layout or {}).get(family) or {}
        return {'family': family, 'title': title, 'designation': preset.code,
                'company': company.name, 'currency': company.currency_id.name,
                'period': self._jakh_period_info(period), 'kpis': [], 'gauges': [], 'chart': False,
                'reminders': [], 'reports': [], 'layout': layout, **data}

    @api.model
    def _jakh_default_period(self):
        """The period the role centre opens on: month to date. jakh_branding opens a demonstration database
        on the last twelve months, whose fixed sample history would otherwise read 0 for the month."""
        return 'month'

    @api.model
    def set_role_centre_layout(self, family, layout):
        """Save the user's own order and hidden portlets for one role-centre family."""
        if family not in set(ROLE_FAMILIES.values()) or not isinstance(layout, dict):
            raise ValidationError(self.env._('Unknown role centre layout.'))
        clean = {}
        for key in ('order', 'hidden'):
            values = layout.get(key) or []
            if (not isinstance(values, list) or len(values) > LAYOUT_LIMIT
                    or any(not isinstance(value, str) or not value or len(value) > 64 for value in values)):
                raise ValidationError(self.env._('Unknown role centre layout.'))
            clean[key] = list(dict.fromkeys(values))
        if any(value not in SECTIONS for value in clean['order']):
            raise ValidationError(self.env._('Unknown role centre layout.'))
        user = self.env.user
        layouts = dict(user.jakh_role_centre_layout or {})
        layouts[family] = clean
        # Only the caller's own preference field is written.
        user.sudo().write({'jakh_role_centre_layout': layouts})
        return True

    @api.model
    def _jakh_periods(self, period='month'):
        """(today, (start, end), (previous_start, previous_end)) for period-to-date, or for the last twelve
        months to today against the twelve months before them."""
        today = fields.Date.context_today(self)
        if period == 'twelve_months':
            start = today - relativedelta(years=1, days=-1)
            return today, (start, today), (start - relativedelta(years=1), start - relativedelta(days=1))
        if period == 'year':
            start, step = today.replace(month=1, day=1), relativedelta(years=1)
        elif period == 'quarter':
            start, step = today.replace(month=(today.month - 1) // 3 * 3 + 1, day=1), relativedelta(months=3)
        else:
            start, step = today.replace(day=1), relativedelta(months=1)
        previous_start = start - step
        previous_end = min(today - step, start - relativedelta(days=1))
        return today, (start, today), (previous_start, previous_end)

    @api.model
    def _jakh_period_info(self, period):
        day = fields.Date.to_string
        _today, (start, end), (previous_start, previous_end) = self._jakh_periods(period)
        return {'key': period, 'start': day(start), 'end': day(end),
                'previous_start': day(previous_start), 'previous_end': day(previous_end)}

    @api.model
    def _jakh_readable(self, model, *field_names):
        if model not in self.env:
            return False
        Model = self.env[model]
        return (Model.has_access('read')
                and all(name in Model._fields and Model._has_field_access(Model._fields[name], 'read') for name in field_names))

    @api.model
    def _jakh_total(self, model, domain, field=None, sign=1):
        """Sum of a field (or a record count) under the user's own access."""
        if not field:
            return self.env[model].search_count(domain)
        [(total,)] = self.env[model]._read_group(domain, aggregates=['%s:sum' % field])
        return (sign * (total or 0.0)) or 0.0  # never a negative zero

    @api.model
    def _jakh_trend(self, model, domain, date_field, field=None, sign=1, months=6):
        """Monthly totals ending with the current month, oldest first."""
        today = fields.Date.context_today(self)
        first = today.replace(day=1) - relativedelta(months=months - 1)
        aggregate = '%s:sum' % field if field else '__count'
        rows = dict(self.env[model]._read_group(
            domain + [(date_field, '>=', fields.Date.to_string(first)), (date_field, '<=', fields.Date.to_string(today))],
            groupby=['%s:month' % date_field], aggregates=[aggregate]))
        points = []
        for index in range(months):
            month = first + relativedelta(months=index)
            value = rows.get(month) or rows.get(fields.Datetime.to_datetime(month)) or 0
            points.append({'month': month.strftime('%Y-%m'), 'value': (sign * value) or 0})
        return points

    @api.model
    def _jakh_flow(self, key, label, model, domain, date_field, field, action, period='month', sign=1, unit='currency'):
        """Period-to-date total compared with the same span of the previous period, with a trend."""
        day = fields.Date.to_string
        _today, (start, end), (previous_start, previous_end) = self._jakh_periods(period)
        current_domain = domain + [(date_field, '>=', day(start)), (date_field, '<=', day(end))]
        current = self._jakh_total(model, current_domain, field, sign)
        previous = self._jakh_total(model, domain + [(date_field, '>=', day(previous_start)),
                                                     (date_field, '<=', day(previous_end))], field, sign)
        return {'key': key, 'label': label, 'kind': 'flow', 'unit': 'count' if not field else unit,
                'value': current, 'previous': previous,
                'change_percent': round((current - previous) / abs(previous) * 100, 1) if previous else None,
                'trend': self._jakh_trend(model, domain, date_field, field, sign, 6 if period == 'month' else 12),
                'action': action, 'domain': current_domain}

    @api.model
    def _jakh_balance(self, key, label, model, domain, field, action, sign=1, unit='currency', **extra):
        return {'key': key, 'label': label, 'kind': 'balance', 'unit': 'count' if not field else unit,
                'value': self._jakh_total(model, domain, field, sign), 'action': action, 'domain': domain, **extra}

    @api.model
    def _jakh_gauge(self, key, label, value, target, maximum, unit='percent', good='high', action=None, domain=None):
        """A meter; value None means there is not enough data to measure."""
        return {'key': key, 'label': label, 'value': None if value is None else round(value, 4),
                'target': target, 'max': maximum, 'unit': unit, 'good': good, 'action': action, 'domain': domain}

    @api.model
    def _jakh_reminders(self, rows, scope=()):
        """[(label, model, domain, action)] -> counted reminders the user may open."""
        reminders = []
        actions = self._jakh_refs(action for _label, _model, _domain, action in rows)
        for label, model, domain, action in rows:
            if not self._jakh_readable(model) or action not in actions:
                continue
            Model = self.env[model]
            full = list(domain) + (list(scope) if 'company_id' in Model._fields else [])
            reminders.append({'label': label, 'count': Model.search_count(full), 'action': action, 'domain': full})
        return reminders

    @api.model
    def _jakh_reports(self, rows):
        actions = self._jakh_refs(action for _label, action in rows)
        return [{'label': label, 'action': action} for label, action in rows if action in actions]

    @api.model
    def _jakh_refs(self, xml_ids):
        """{xml_id: record} for the XML IDs that name an existing record (15 November 2026).

        The same answer as ``env.ref(xml_id, raise_if_not_found=False)`` for each one, with at
        most one existence query per model instead of one per XML ID (window actions answer from
        a registry cache), and the records of a model sharing one prefetch set, so reading their
        groups afterwards is one query, not one per action."""
        IrModelData = self.env['ir.model.data']
        wanted = defaultdict(dict)
        for xml_id in dict.fromkeys(xml_ids):
            res_model, res_id = IrModelData._xmlid_to_res_model_res_id(xml_id, raise_if_not_found=False)
            if res_model and res_id and res_model in self.env:
                wanted[res_model][xml_id] = res_id
        found = {}
        for model, ids in wanted.items():
            existing = {record.id: record for record in self.env[model].browse(sorted(set(ids.values()))).exists()}
            found.update({xml_id: existing[res_id] for xml_id, res_id in ids.items() if res_id in existing})
        return found


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    # The business date a tender or enquiry arrived, for activity counts (entry time is not it
    # when opportunities are imported or entered later).
    jakh_received_on = fields.Date(string='Received on', default=lambda self: fields.Date.context_today(self), index=True)
