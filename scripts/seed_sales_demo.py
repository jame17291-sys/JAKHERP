"""Load the JAKH sales demonstration: a fictional UAE contractor with a year of history.

Run inside the ERP as the platform owner, on a database the owner has chosen as
a demonstration system (it also turns on Settings -> Demonstration database):

    import sys; sys.path.insert(0, '<checkout>/scripts')
    from seed_sales_demo import run
    run(env, commit=False)   # rehearse and roll back; commit=True keeps it

Everything is created in a NEW company, "Sandstone Contracting LLC" (Dubai,
AED, UAE chart of accounts and 5% VAT). Existing companies and their records
are not changed; the owner is only given access to the new company. Every
business record goes through the normal actions as named demonstration users
(one per designation, login view-as.<code>, no password), so "View as" shows
their real dashboards. Documents are dated across the last twelve months with
a frozen clock; database creation timestamps stay real. Dates follow the UAE
calendar (uae_calendar.py): business happens Monday to Friday, never on an
official UAE public holiday.

Fictional names only; the database carries its demonstration marker. No email, bank, payroll or
vendor transport is used, and nothing here is a statutory acceptance.
"""
from datetime import datetime, time, timedelta
import json

from contextlib import contextmanager
from unittest import mock

from dateutil.relativedelta import relativedelta

try:
    from freezegun import freeze_time
except ImportError:  # Odoo's requirements normally provide it; fall back to Odoo's own clocks.
    freeze_time = None

from seed_construction_demo import CONTEXT, Demo, RecoveryRejected, offline_only, quiet_chatter
import seed_sales_demo_field as field_demo
from uae_calendar import require_covered, working_day

SCENARIO = 'jakh-sales-demo-v3'
PREFIX = 'JSD'
MANIFEST_KEY = 'jakh.sales_demo.manifest'
# Permanent fictional demo name (owner decision, 15 November 2026; the public demo's company was
# "JAKH Contracting LLC" until R39 renamed it with scripts/demo_company_names.py).
COMPANY_NAME = 'Sandstone Contracting LLC'
REQUIRED_MODULES = {'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance', 'jakh_workflow', 'jakh_branding', 'l10n_ae'}

# Demonstration people: designation preset code -> fictional name.
PEOPLE = {
    'director': 'Khalid Al Mansoori', 'cfo': 'Sara Haddad',
    'project_manager': 'Omar Farouk', 'planner': 'Lina Kassem', 'commercial_manager': 'David Morgan',
    'quantity_surveyor': 'Priya Nair', 'tendering_manager': 'Yousef Hamdan', 'estimator': 'Anil Varghese',
    'procurement': 'Fatima Zahra', 'purchase_manager': 'Mohammed Saleh', 'subcontractor_manager': 'Tariq Aziz',
    'storekeeper': 'Joseph Mathew', 'inventory_manager': 'Hassan Ali', 'site_engineer': 'Ahmed Raza',
    'technical_engineer': 'Nadia Karim', 'quality_hse': 'Grace Thomas', 'document_controller': 'Maryam Siddiqui',
    'accountant': 'Vikram Shah', 'project_accountant': 'Huda Nasser', 'ap_clerk': 'Ravi Kumar',
    'ar_clerk': 'Aisha Rahman', 'auditor': 'Peter Collins',
    # Available when the HR, plant and fleet apps (jakh_resources) are installed.
    'hr_manager': 'Layla Hassan', 'timekeeper': 'Imran Qureshi', 'plant_manager': 'Samir Khoury',
}
# The workflow roles the scenario acts as.
ACTORS = {'director': 'director', 'estimator': 'estimator', 'technical': 'site_engineer',
          'project_manager': 'project_manager', 'procurement': 'procurement', 'finance': 'cfo',
          'quality': 'quality_hse', 'planner': 'planner', 'commercial': 'quantity_surveyor', 'documents': 'document_controller'}

CLIENTS = ['Crescent Bay Developments', 'Sand Dune Properties', 'Marina Gate Holdings',
           'Al Qudra Education Trust', 'Harbour Logistics Parks', 'Oasis Retail Group',
           'Silver Palm Investments', 'Emirates Hills Homes', 'Creekside Healthcare', 'Desert Star Hospitality']
SUPPLIERS = ['Gulf Readymix Concrete', 'Arabian Steel Rebar Trading', 'Jebel Ali Blocks Factory',
             'Emirates Cement Supplies', 'Coastal Timber & Formwork', 'Delta Electrical Wholesale',
             'Falcon Plumbing Supplies', 'Horizon Paints & Coatings', 'Prime Glass & Aluminium',
             'Al Wasl Equipment Rental', 'Safety First PPE Trading', 'Metro Tiles & Ceramics']
SUBCONTRACTORS = ['Skyline MEP Contracting', 'BlueShield Waterproofing', 'Apex Facade Systems',
                  'Greenline Landscaping', 'Precision Joinery', 'Titan Piling & Shoring']
BANKS = ['Gulf Commercial Bank', 'Emirates Trade Bank']

# Awarded jobs. Values are AED; resource costs per BOQ unit (material, labour, equipment, subcontract).
JOBS = [
    {'key': 'villas', 'name': 'Palm Crest Villas — 24 villas', 'client': 0, 'start': 11, 'months': 18, 'risk': False,
     'lines': [('SUB', 'Substructure and foundations', 24, (90000, 42000, 18000, 25000)),
               ('SUP', 'Superstructure concrete and blockwork', 24, (210000, 95000, 30000, 40000)),
               ('FIN', 'Internal finishes and joinery', 24, (120000, 70000, 5000, 90000)),
               ('MEP', 'MEP installations', 24, (60000, 30000, 4000, 160000))]},
    {'key': 'tower', 'name': 'Marina Gate Residences G+4', 'client': 2, 'start': 9, 'months': 15, 'risk': False,
     'lines': [('SUB', 'Piling, raft and basement', 1, (2800000, 900000, 600000, 1500000)),
               ('SUP', 'Frame, slabs and blockwork', 1, (5200000, 2100000, 700000, 600000)),
               ('FIN', 'Finishes, doors and façade', 1, (3100000, 1500000, 100000, 2400000)),
               ('MEP', 'MEP and lifts', 1, (900000, 600000, 50000, 3600000))]},
    {'key': 'warehouse', 'name': 'Harbour Logistics Warehouse', 'client': 4, 'start': 8, 'months': 10, 'risk': True,
     'lines': [('SUB', 'Earthworks and foundations', 1, (1400000, 500000, 450000, 300000)),
               ('SUP', 'Steel structure and cladding', 1, (4200000, 900000, 600000, 1800000)),
               ('FIN', 'Floor slab, finishes and external works', 1, (1600000, 600000, 300000, 900000)),
               ('MEP', 'Fire fighting and electrical', 1, (500000, 300000, 50000, 1700000))]},
    {'key': 'school', 'name': 'Al Qudra School Fit-out', 'client': 3, 'start': 7, 'months': 8, 'risk': False,
     'lines': [('FIN', 'Partitions, ceilings and floors', 1, (1500000, 900000, 50000, 600000)),
               ('JOI', 'Joinery and furniture', 1, (900000, 300000, 10000, 700000)),
               ('MEP', 'MEP modifications', 1, (400000, 250000, 20000, 1300000))]},
    {'key': 'retail', 'name': 'Oasis Mall Retail Fit-out (completed)', 'client': 5, 'start': 12, 'months': 6, 'risk': False, 'closed': True,
     'lines': [('FIN', 'Shopfront and finishes', 1, (1100000, 600000, 30000, 450000)),
               ('MEP', 'MEP fit-out', 1, (300000, 200000, 10000, 900000))]},
]
TENDERS = [  # (title, client, expected revenue, days to closing, stage outcome)
    ('Creekside Clinic Extension', 8, 14500000, 9, 'open'), ('Desert Star Hotel Refurbishment', 9, 22000000, 21, 'open'),
    ('Silver Palm Townhouses — Phase 2', 6, 31000000, 35, 'open'), ('Emirates Hills Villa Upgrade', 7, 6800000, 5, 'open'),
    ('Sand Dune Community Centre', 1, 11500000, -40, 'lost'), ('Crescent Bay Boardwalk', 0, 9200000, -75, 'lost'),
]


def _curve(month, months):
    """Cumulative S-curve fraction after `month` of `months` (0..1)."""
    if month <= 0:
        return 0.0
    if month >= months:
        return 1.0
    x = month / months
    return round(3 * x * x - 2 * x * x * x, 4)


class SalesDemo(Demo):
    """A multi-project, year-long scenario built from normal business actions."""

    def __init__(self, env):
        super().__init__(env, 'sales', env.cr.dbname, scenario=SCENARIO, prefix=PREFIX,
                         allow_fill_stock_defaults=True, label_prefix='', create_account_journals=False)
        self.real_today = self.today
        self.jobs, self.counter = [], 0

    # ------------------------------------------------------------ helpers

    def actor_env(self, role):
        """A demonstration person acting in the demonstration company only."""
        return self.env(user=self.actors[role], context=dict(self.env.context, allowed_company_ids=[self.company.id]))

    def use_wbs(self, job, wbs):
        """Point the job's current work package and its BOQ line at `wbs`."""
        job['wbs'] = wbs
        job['boq'] = job['contract'].line_ids.filtered(lambda line: line.wbs_id == wbs)[:1] or job['contract'].line_ids[0]

    def validate(self, picking):
        """The native Validate button; a partial transfer keeps the rest as a backorder."""
        result = picking.button_validate()
        if isinstance(result, dict) and result.get('res_model') == 'stock.backorder.confirmation':
            wizard = picking.env['stock.backorder.confirmation'].with_context(result.get('context', {})).create(
                {'pick_ids': [(6, 0, picking.ids)]})
            wizard.process()
        if picking.state != 'done':
            raise RecoveryRejected('A demonstration transfer was not validated.')

    def next_ref(self, kind):
        self.counter += 1
        return '%s-%s-%04d' % (PREFIX, kind, self.counter)

    def at(self, day):
        """Freeze the clock at 10:00 on a past business day: the latest UAE working day on or
        before `day` (never after the real today)."""
        day = working_day(min(day, self.real_today))
        self.today = day
        moment = datetime.combine(day, time(10, 0))
        return freeze_time(moment) if freeze_time else self._odoo_clock(moment)

    @staticmethod
    @contextmanager
    def _odoo_clock(moment):
        """Without freezegun: set the dates Odoo's own field helpers return."""
        from odoo import fields
        with mock.patch.object(fields.Date, 'today', staticmethod(lambda *args, **kwargs: moment.date())), \
                mock.patch.object(fields.Date, 'context_today', staticmethod(lambda *args, **kwargs: moment.date())), \
                mock.patch.object(fields.Datetime, 'now', staticmethod(lambda *args, **kwargs: moment)):
            yield

    def month_day(self, months_ago, day=25):
        base = self.real_today.replace(day=1) - relativedelta(months=months_ago)
        return working_day(min(base + relativedelta(day=day), self.real_today))

    def pay(self, move, key, when):
        with self.at(when):
            return self.settle(move, key)

    def _check_actor_credentials(self):
        """Demonstration people can never sign in directly: no password, invitation or API key."""
        users = list(self.people.values())
        self.env.cr.execute('SELECT id FROM res_users WHERE id = ANY(%s) AND password IS NOT NULL', ([user.id for user in users],))
        if self.env.cr.fetchone():
            raise RecoveryRejected('Demonstration people must never have a stored password.')
        if any(user.partner_id.signup_type or not user.login.startswith('view-as.') for user in users):
            raise RecoveryRejected('Demonstration people must use view-as logins without invitations.')
        if 'res.users.apikeys' in self.env and self.env['res.users.apikeys'].sudo().search_count([('user_id', 'in', [user.id for user in users])]):
            raise RecoveryRejected('Demonstration people must have no API keys.')

    # ------------------------------------------------------------ setup

    def setup(self):
        from odoo import Command
        env = self.env
        Company = env['res.company']
        if Company.search_count([('name', '=', COMPANY_NAME)]):
            raise RecoveryRejected('The demonstration company already exists; nothing was changed.')
        aed = env.ref('base.AED')
        if not aed.active:
            aed.sudo().active = True
        company = Company.with_context(install_demo=True).create({'name': COMPANY_NAME, 'currency_id': aed.id, 'country_id': env.ref('base.ae').id,
                                  'city': 'Dubai', 'street': 'Office 1204, Business Bay Tower', 'email': 'info@example.invalid'})
        owner = env.user
        owner.sudo().write({'company_ids': [Command.link(company.id)]})
        self.env = env = env(context=dict(env.context, allowed_company_ids=[company.id] + owner.company_ids.ids))
        self.company = company
        env['account.chart.template'].try_loading('ae', company)
        self.customer_id = 'company%s' % company.id
        # People: one reviewed access per designation, created through Manage Employee Access.
        presets = env['jakh.access.preset'].search([('available', '=', True), ('code', 'in', list(PEOPLE))])
        self.people = {}
        for preset in presets:
            login = 'view-as.' + preset.code
            existing = env['res.users'].with_context(active_test=False).search([('login', '=', login)], limit=1)
            if existing and not existing.jakh_view_as_demo:
                raise RecoveryRejected('The login %s belongs to a real account; nothing was changed.' % login)
            if existing and not existing.active:
                existing.active = True
            # An existing View-as demonstration user is reused and given the demo company.
            setup = env['jakh.access.setup'].create({
                'target_user_id': existing.id or False,
                'name': PEOPLE[preset.code], 'login': login, 'designation': preset.name, 'preset_id': preset.id,
                'project_scope': 'company', 'company_ids': [Command.set((existing.company_ids | company).ids)], 'company_id': company.id,
                'lang': owner.lang or 'en_US', 'reason': 'Sales demonstration user'})
            setup.action_preview()
            setup.action_apply()
            user = setup.target_user_id
            # Everyone works on Dubai time (attendance, time off and dates show in local time).
            user.write({'jakh_view_as_demo': True, 'notification_type': 'inbox', 'tz': 'Asia/Dubai'})
            self.people[preset.code] = user
        missing = set(ACTORS.values()) - set(self.people)
        if missing:
            raise RecoveryRejected('Designations needed by the scenario are unavailable: %s' % ', '.join(sorted(missing)))
        self.actors = {role: self.people[code] for role, code in ACTORS.items()}
        self._check_actor_credentials()
        # Accounts: the UAE chart provides receivables, payables, sales, purchases and VAT.
        def account(code, name, kind, reconcile=False):
            return env['account.account'].with_context(skip_auto_account_journal_creation=True).create({
                'code': code, 'name': name, 'account_type': kind, 'reconcile': reconcile, 'company_ids': [Command.set(company.ids)]})
        self.retention = account('121091', 'Retention receivable from clients', 'asset_current')
        self.advance = account('211091', 'Advances received from clients', 'liability_current')
        self.clearing = account('211092', 'Labour and plant accrual', 'liability_current', True)
        self.ap_retention = account('211093', 'Retention payable to subcontractors', 'liability_current')
        self.ap_advance = account('121092', 'Advances paid to subcontractors', 'asset_current')
        self.inventory = account('121093', 'Construction materials inventory', 'asset_current')
        Journal = env['account.journal']
        self.sales = Journal.search([('company_id', '=', company.id), ('type', '=', 'sale')], limit=1)
        self.purchase = Journal.search([('company_id', '=', company.id), ('type', '=', 'purchase')], limit=1)
        self.bank = Journal.search([('company_id', '=', company.id), ('type', '=', 'bank')], limit=1)
        self.costs = Journal.create({'name': 'Site labour and plant', 'code': 'SITE', 'type': 'general', 'company_id': company.id})
        stock_journal = Journal.create({'name': 'Material valuation', 'code': 'STV', 'type': 'general', 'company_id': company.id})
        self.income = self.sales.default_account_id
        self.expense = self.purchase.default_account_id
        self.bank_account = self.bank.default_account_id
        # Payments post straight to the bank account so cash figures move without statement imports.
        (self.bank.inbound_payment_method_line_ids | self.bank.outbound_payment_method_line_ids).write({'payment_account_id': self.bank_account.id})
        company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': self.inventory.id})
        tax = env['account.tax'].search
        self.vat_sale = tax([('company_id', '=', company.id), ('type_tax_use', '=', 'sale'), ('amount', '=', 5), ('amount_type', '=', 'percent')], limit=1)
        # The fictional standard-rated examples require the configured input
        # tax. Multiple local taxes can share the same percentage.
        self.vat_purchase = company.account_purchase_tax_id
        if (not self.vat_purchase or self.vat_purchase.company_id != company
                or self.vat_purchase.type_tax_use != 'purchase' or not self.vat_purchase.active
                or self.vat_purchase.amount_type != 'percent' or self.vat_purchase.amount != 5
                or self.vat_purchase.price_include):
            raise RecoveryRejected('Review the default exclusive purchase tax for the UAE sample.')
        # Partners, products and stores.
        Partner = env['res.partner']
        self.clients = [Partner.create({'name': name, 'is_company': True, 'company_id': company.id, 'country_id': env.ref('base.ae').id,
                                        'city': 'Dubai', 'customer_rank': 1}) for name in CLIENTS]
        self.suppliers = [Partner.create({'name': name, 'is_company': True, 'company_id': company.id, 'supplier_rank': 1,
                                          'country_id': env.ref('base.ae').id}) for name in SUPPLIERS]
        self.subcontractors = [Partner.create({'name': name, 'is_company': True, 'company_id': company.id, 'supplier_rank': 1,
                                               'country_id': env.ref('base.ae').id}) for name in SUBCONTRACTORS]
        self.banks = [Partner.create({'name': name, 'is_company': True, 'company_id': company.id}) for name in BANKS]
        self.customer, self.vendor = self.clients[0], self.suppliers[0]
        Product = env['product.product']
        supplier_tax = [Command.set(self.vat_purchase.ids)] if self.vat_purchase else [Command.clear()]
        self.scope = Product.create({'name': 'Measured construction work', 'default_code': PREFIX + '-SCOPE', 'type': 'service',
                                     'company_id': company.id, 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        self.sub_products = [Product.create({'name': name, 'default_code': '%s-SUB%d' % (PREFIX, index), 'type': 'service',
                                             'purchase_method': 'receive', 'company_id': company.id,
                                             'property_account_expense_id': self.expense.id,
                                             'taxes_id': [Command.clear()], 'supplier_taxes_id': supplier_tax})
                             for index, name in enumerate(['MEP installation package', 'Waterproofing package', 'Façade and glazing package',
                                                           'Landscaping package', 'Joinery package', 'Piling package'])]
        self.sub_product = self.sub_products[0]
        category = env['product.category'].create({'name': 'Construction materials', 'property_valuation': 'real_time',
                                                   'property_cost_method': 'standard',
                                                   'property_stock_valuation_account_id': self.inventory.id,
                                                   'property_account_expense_categ_id': self.expense.id})
        self.materials = [Product.create({'name': name, 'default_code': '%s-MAT%d' % (PREFIX, index), 'type': 'consu', 'is_storable': True,
                                          'company_id': company.id, 'categ_id': category.id, 'standard_price': price,
                                          'purchase_method': 'receive', 'taxes_id': [Command.clear()], 'supplier_taxes_id': supplier_tax})
                          for index, (name, price) in enumerate([('Ready-mix concrete C40 (m³)', 285), ('Reinforcement steel B500 (t)', 2650),
                                                                 ('Concrete blocks 200 mm (100 pcs)', 410), ('Porcelain tiles 60×60 (m²)', 68)])]
        self.material = self.materials[0]
        warehouse = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
        if not warehouse:
            warehouse = env['stock.warehouse'].create({'name': 'Central store', 'code': PREFIX, 'company_id': company.id})
        warehouse.int_type_id.write({'active': True})
        self.warehouse, self.store_location = warehouse, warehouse.lot_stock_id
        self.receipt_operation, self.issue_operation = warehouse.in_type_id, warehouse.int_type_id
        self.consumption = env['stock.location'].create({'name': 'Project consumption', 'usage': 'inventory',
                                                         'company_id': company.id, 'valuation_account_id': self.expense.id})
        director = self.actor_env('director')
        self.discipline = director['jakh.discipline'].create({'name': 'Building works', 'code': PREFIX + '-BLD', 'company_id': company.id})
        self.codes = {code: director['jakh.cost.code'].create({'name': label, 'code': PREFIX + '-' + code, 'company_id': company.id})
                      for code, label in [('SUB', 'Substructure'), ('SUP', 'Superstructure'), ('FIN', 'Finishes'),
                                          ('JOI', 'Joinery'), ('MEP', 'MEP')]}

    # ------------------------------------------------------------ tenders and awards

    def tenders(self):
        director, estimator = self.actor_env('director'), self.actor_env('estimator')
        stages = self.env['crm.stage'].search([], order='sequence')
        for index, (title, client, value, days, outcome) in enumerate(TENDERS):
            received = self.real_today - timedelta(days=12 + index * 17)  # one tender arrived this month
            with self.at(received):
                lead = director['crm.lead'].create({'name': title, 'type': 'opportunity', 'partner_id': self.clients[client].id,
                                                    'company_id': self.company.id, 'expected_revenue': value,
                                                    'user_id': self.people['tendering_manager'].id,
                                                    'date_deadline': self.real_today + timedelta(days=days),
                                                    'stage_id': stages[min(index % 3, len(stages) - 1)].id if stages else False})
            if outcome == 'lost':
                with self.at(self.real_today + timedelta(days=days)):
                    lead.action_set_lost(lost_reason_id=False)
            elif index < 3:
                estimate = estimator['jakh.estimate'].browse(lead.with_env(estimator).action_jakh_new_estimate()['res_id'])
                estimate.write({'title': title, 'unit_count': 1, 'overhead_percent': 8, 'profit_percent': 10,
                                'line_ids': [self._estimate_line('FIN', 'Main works', 1, (value * 0.45, value * 0.2, value * 0.03, value * 0.12))]})
                if index == 0:
                    estimate.action_save_version()
                    estimate.action_submit()
            self.save('tender_%d' % index, lead)
            if outcome == 'open':
                issued = working_day(min(received + timedelta(days=6), self.real_today))
                with self.at(issued):
                    self._guarantee('bid', self.clients[client], round(value * 0.02, -3), lead=lead,
                                    issue=issued, expiry=self.real_today + timedelta(days=days + 90))

    def _estimate_line(self, code, name, quantity, costs):
        from odoo import Command
        material, labour, equipment, subcontract = costs
        return Command.create({'code': '%s-%s-%d' % (PREFIX, code, self.counter), 'name': name, 'cost_code_id': self.codes[code].id,
                               'product_id': self.scope.id, 'uom_id': self.scope.uom_id.id, 'quantity': quantity,
                               'resource_ids': [Command.create({'name': kind.title(), 'resource_type': kind, 'quantity': 1, 'unit_cost': cost})
                                                for kind, cost in (('material', material), ('labour', labour), ('equipment', equipment),
                                                                   ('subcontract', subcontract)) if cost]})

    def award_job(self, spec):
        from odoo import Command
        director, estimator = self.actor_env('director'), self.actor_env('estimator')
        start = self.month_day(spec['start'], 3)
        client = self.clients[spec['client']]
        with self.at(start - timedelta(days=45)):
            lead = director['crm.lead'].create({'name': spec['name'], 'type': 'opportunity', 'partner_id': client.id,
                                                'company_id': self.company.id, 'user_id': self.people['tendering_manager'].id})
            estimate = estimator['jakh.estimate'].browse(lead.with_env(estimator).action_jakh_new_estimate()['res_id'])
            self.counter += 1
            estimate.write({'title': spec['name'], 'unit_count': 1, 'overhead_percent': 9, 'profit_percent': 11,
                            'project_manager_id': self.actors['project_manager'].id,
                            'line_ids': [self._estimate_line(code, name, quantity, costs) for code, name, quantity, costs in spec['lines']]})
            estimate.action_save_version()
            estimate.action_submit()
        with self.at(start - timedelta(days=20)):
            estimate = estimate.with_env(director)
            estimate.action_approve()
            estimate.action_handover()
            lead.with_env(director).action_set_won()
        with self.at(start):
            project, contract = estimate.project_id, estimate.commercial_contract_id
            project.write({'stage_id': director.ref('project.project_project_stage_1').id,
                           'privacy_visibility': 'employees', 'user_id': self.actors['project_manager'].id,
                           'date_start': start, 'date': start + relativedelta(months=spec['months'])})
            project.message_subscribe(partner_ids=[user.partner_id.id for user in self.people.values()])
            project.jakh_wbs_ids.action_release()
            estimate.sale_order_id.action_confirm()
            contract.write({'journal_id': self.sales.id, 'income_account_id': self.income.id,
                            'retention_percent': 10, 'retention_cap': round(estimate.sell_amount * 0.05, -2),
                            'retention_account_id': self.retention.id, 'recovery_percent': 10,
                            'advance_cap': round(estimate.sell_amount * 0.10, -2), 'advance_account_id': self.advance.id,
                            'recovery_tax_ids': [Command.set(self.vat_sale.ids)],  # VAT is charged after the advance is recovered.
                            'certificate_review_policy': 'technical_commercial_finance',
                            **({'tax_ids': [Command.set(self.vat_sale.ids)]} if self.vat_sale else {})})
            contract.line_ids.write({'discipline_id': self.discipline.id})
            contract.action_activate()
            building = director['jakh.project.location'].create({'name': 'Main site', 'code': spec['key'][:3].upper(),
                                                                 'project_id': project.id, 'kind': 'building'})
            for line in contract.line_ids:
                allocation = director['jakh.boq.location.budget'].create({
                    'contract_line_id': line.id, 'reason': 'Approved estimate allocated to the main site.',
                    'line_ids': [Command.create({'location_id': building.id, 'discipline_id': self.discipline.id,
                                                 'quantity': line.quantity, 'budget_amount': line.original_budget_total})]})
                allocation.action_submit(); allocation.action_approve()
        job = {'spec': spec, 'prefix': spec['key'] + '_', 'project': project, 'contract': contract, 'estimate': estimate,
               'building': building,
               'wbs_list': project.jakh_wbs_ids.filtered(lambda wbs: wbs.budget_amount > 0).sorted('budget_amount', reverse=True),
               'start': start, 'invoices': [], 'bills': [], 'variations': []}
        self.use_wbs(job, job['wbs_list'][0])
        for key, record in [('lead', lead), ('estimate', estimate), ('project', project), ('contract', contract)]:
            self.save(job['prefix'] + key, record)
        return job

    # ------------------------------------------------------------ commercial and cash

    def mobilise(self, job):
        """Owner advance, performance bond and advance guarantee, subcontract agreement."""
        contract, finance = job['contract'], self.actor_env('finance')
        with self.at(job['start'] + timedelta(days=5)):
            advance = finance['jakh.contract.cash.document'].create({
                'name': 'Mobilisation advance', 'contract_id': contract.id, 'kind': 'advance', 'amount': contract.advance_cap,
                'reason': 'Contractual 10% advance against an advance payment guarantee.'})
            advance.action_submit(); advance.action_approve(); advance.action_create_invoice()
            invoice = advance.invoice_id.with_env(finance)
            invoice.action_post()
            self._guarantee('performance', contract.partner_id, round(job['estimate'].sell_amount * 0.10, -3), contract=contract,
                            issue=job['start'], expiry=job['start'] + relativedelta(months=job['spec']['months'] + 12))
            self._guarantee('advance', contract.partner_id, contract.advance_cap, contract=contract,
                            issue=job['start'], expiry=job['start'] + relativedelta(months=job['spec']['months']))
        self.pay(invoice, job['prefix'] + 'advance_payment', job['start'] + timedelta(days=20))
        # Select the trade, product and cost package together. Budget ranking
        # and creation order are not trade identifiers.
        trade, code = {'villas': (0, 'MEP'), 'tower': (5, 'SUB'), 'warehouse': (0, 'MEP'),
                       'school': (4, 'JOI'), 'retail': (2, 'FIN')}[job['spec']['key']]
        technical, procurement = self.actor_env('technical'), self.actor_env('procurement')
        package = job['wbs_list'].filtered(lambda row: row.cost_code_id == self.codes[code])
        package.ensure_one()
        self.use_wbs(job, package)
        subtotal = job['wbs'].budget_amount * 0.30
        signed = working_day(job['start'] + timedelta(days=12))
        with self.at(signed):
            request = self._requisition(job, self.sub_products[trade], 100, round(subtotal / 100, 2),
                                        self.subcontractors[trade], self.sub_products[trade].name)
            order = request.purchase_order_id
            agreement = finance['jakh.subcontract.finance.agreement'].create({
                'name': 'Subcontract terms — ' + job['spec']['name'], 'purchase_order_id': order.id, 'journal_id': self.purchase.id,
                'retention_percent': 10, 'retention_cap': round(subtotal * 0.10, -2), 'advance_percent': 0, 'advance_cap': 0,
                'recovery_percent': 0, 'retention_account_id': self.ap_retention.id, 'advance_account_id': self.ap_advance.id})
            agreement.action_activate()
            self._guarantee('performance', order.partner_id, round(subtotal * 0.10, -3), agreement=agreement, direction='received',
                            issue=signed, expiry=job['start'] + relativedelta(months=job['spec']['months'] + 6))
        job.update(subcontract_order=order, agreement=agreement, subcontract_done=0.0, subcontract_wbs=job['wbs'])
        # Each site has its own plant and crews.
        tag = job['spec']['key'][:3].upper()
        job['plant'] = [self.actor_env('director')['jakh.site.resource'].create({
            'name': '%s %s' % (name, tag), 'kind': kind, 'company_id': self.company.id, 'source_reference': '%s-%s-%s' % (PREFIX, tag, ref),
            'cost_journal_id': self.costs.id, 'expense_account_id': self.expense.id, 'clearing_account_id': self.clearing.id})
            for name, kind, ref in [('Tower crane', 'plant', 'TC'), ('Excavator', 'plant', 'EX'), ('Concrete pump', 'plant', 'CP'),
                                    ('Structural crew', 'labour', 'CRA'), ('Finishing crew', 'labour', 'CRB')]]

    def _sample_tax(self, product, supplier):
        from odoo import Command
        company = self.company
        position = self.env['account.fiscal.position'].with_company(company)._get_fiscal_position(supplier)
        taxes = product.supplier_taxes_id.filtered(lambda tax: tax.company_id == company)
        mapped = position.map_tax(taxes)
        if not mapped or mapped != self.vat_purchase:
            raise RecoveryRejected('Resolve the sample product and supplier tax mapping before approval.')
        return [Command.set(mapped.ids)]

    def _requisition(self, job, product, quantity, price, supplier, name, approve=True):
        from odoo import Command
        technical, procurement = self.actor_env('technical'), self.actor_env('procurement')
        request = technical['jakh.purchase.request'].create({
            'name': name, 'project_id': job['project'].id, 'wbs_id': job['wbs'].id,
            'material_plan_reference': 'Approved BOQ and released WBS plan',
            'line_ids': [Command.create({'name': product.name, 'product_id': product.id, 'uom_id': product.uom_id.id, 'quantity': quantity,
                                         'contract_line_id': job['boq'].id, 'location_id': job['building'].id,
                                         'discipline_id': self.discipline.id})]})
        request = request.with_env(procurement)
        request.write({'supplier_id': supplier.id})
        procurement['jakh.purchase.request.cost'].create({'line_id': request.line_ids.id, 'unit_price': price,
            'tax_ids': self._sample_tax(product, supplier)})
        request.with_env(technical).action_submit()
        if approve:
            request.with_env(self.actor_env('director')).action_approve()
            request.action_release()
            request.purchase_order_id.button_confirm()
        return request

    def _guarantee(self, kind, partner, amount, *, contract=None, agreement=None, lead=None, direction='issued', issue, expiry):
        guarantee = self.actor_env('finance')['jakh.bank.guarantee'].create({
            'name': self.next_ref('BG'), 'kind': kind, 'direction': direction, 'partner_id': partner.id,
            'bank_id': self.banks[self.counter % len(self.banks)].id, 'contract_id': contract.id if contract else False,
            'agreement_id': agreement.id if agreement else False, 'lead_id': lead.id if lead else False,
            'amount': amount, 'issue_date': issue, 'expiry_date': expiry, 'responsible_id': self.people['cfo'].id})
        guarantee.action_activate()
        return guarantee

    def month(self, job, month):
        """One month of work on a job: progress, costs, measurement, billing and controls."""
        spec, months = job['spec'], job['spec']['months']
        day = working_day(min(job['start'] + relativedelta(months=month, day=20), self.real_today - timedelta(days=1)))
        done, previous = _curve(month, months), _curve(month - 1, months)
        if job['spec']['risk']:
            done, previous = done * 0.82, previous * 0.82  # behind schedule
        increment = max(done - previous, 0)
        if increment <= 0:
            return
        director, finance, pm = self.actor_env('director'), self.actor_env('finance'), self.actor_env('project_manager')
        # Materials alternate between the two largest work packages; plant and crews work on every package.
        self.use_wbs(job, job['wbs_list'][month % min(2, len(job['wbs_list']))])
        with self.at(day - timedelta(days=12)):
            self._materials(job, increment * min(2, len(job['wbs_list'])))
        for index, wbs in enumerate(job['wbs_list']):
            self.use_wbs(job, wbs)
            with self.at(working_day(day - timedelta(days=8), back=index)):  # one shift per resource per working day
                self._plant_and_labour(job, increment, month)
        self.use_wbs(job, job['subcontract_wbs'])
        with self.at(day - timedelta(days=8)):
            self._subcontract(job, done)
        with self.at(day - timedelta(days=3)):
            self._progress(job, month, done, increment)
        with self.at(day):
            # This month's villas certificate is still with the reviewers; the rest are approved and invoiced.
            certificate = self._certificate(job, done, pending=(job['spec']['key'] == 'villas' and day >= self.real_today - timedelta(days=25)))
        invoice = certificate.with_env(self.env).invoice_id if certificate else False
        if invoice:
            job['invoices'].append((day, invoice))
        if month in (3, 7) and len(job['variations']) < 2:
            with self.at(day - timedelta(days=15)):
                self._variation(job, approved=True)
        if month % 3 == 0:
            with self.at(day - timedelta(days=2)):
                self._forecast(job, done)
        with self.at(day - timedelta(days=10)):
            self._quality(job, month)

    def _materials(self, job, increment):
        env, director = self.actor_env('procurement'), self.actor_env('director')
        material = self.materials[(len(job['bills']) + job['wbs'].id) % len(self.materials)]
        budget = job['wbs'].budget_amount * 0.45 * increment
        quantity = max(round(budget / material.standard_price), 1)
        demand = director['jakh.material.request'].create({
            'name': 'Material call-off — ' + material.name, 'project_id': job['project'].id, 'wbs_id': job['wbs'].id,
            'contract_line_id': job['boq'].id, 'location_id': job['building'].id, 'discipline_id': self.discipline.id,
            'product_id': material.id, 'quantity': quantity, 'source_location_id': self.store_location.id,
            'picking_type_id': self.issue_operation.id, 'consumption_location_id': self.consumption.id,
            'reason': 'Released work plan for the month.'})
        demand.action_submit(); demand.action_approve(); demand.action_prepare_shortage()
        request = demand.request_id.with_env(env)
        supplier = self.suppliers[(job['wbs'].id + len(job['bills'])) % 4]
        request.write({'name': 'Shortage purchase — ' + material.name, 'supplier_id': supplier.id})
        env['jakh.purchase.request.cost'].create({'line_id': request.line_ids.id, 'unit_price': material.standard_price,
            'tax_ids': self._sample_tax(material, supplier)})
        request.action_submit(); request.with_env(director).action_approve(); request.action_release()
        order = request.purchase_order_id
        order.write({'picking_type_id': self.receipt_operation.id})
        order.button_confirm()
        if self.today >= self.real_today - timedelta(days=60) and not job['spec'].get('closed') and field_demo.Image:
            # Recent deliveries: the site engineer confirms them with a delivery-note photo; stores receive them.
            field_demo.FieldDemo(self).site_receipt(demand.request_id, quantity)
        else:
            incoming = order.picking_ids
            incoming.move_ids.write({'quantity': quantity, 'picked': True}); self.validate(incoming)
        order.action_create_invoice()
        bill = order.invoice_ids.with_env(self.actor_env('finance'))
        bill.write({'invoice_date': self.today, 'invoice_date_due': self.today + timedelta(days=45)})
        bill.action_post()
        job['bills'].append((self.today, bill))
        # Most of the delivery is issued to site; the rest stays in the store until next month.
        issue = env['stock.picking'].browse(demand.with_env(env).action_prepare_issue()['res_id'])
        # Older call-offs are fully issued; the last two months keep a little in the store to issue next.
        recent = self.today >= self.real_today - timedelta(days=60)
        share = 0.92 if recent and not job['spec'].get('closed') else 1.0
        issue.move_ids.write({'quantity': max(round(quantity * share), 1), 'picked': True})
        self.validate(issue)
        # The remainder is planned for the next site call-off, three weeks on.
        rest = issue.backorder_ids.filtered(lambda picking: picking.state not in ('done', 'cancel'))
        if rest:
            rest.write({'scheduled_date': datetime.combine(self.today + timedelta(days=21), time(10, 0))})

    def _plant_and_labour(self, job, increment, month):
        director, finance = self.actor_env('director'), self.actor_env('finance')
        budget = job['wbs'].budget_amount * 0.50 * increment
        for resource, share in ((job['plant'][(month + job['wbs'].id) % 5], 1.0),):
            start = datetime.combine(self.today, time(7, 0))
            assignment = director['jakh.resource.assignment'].create({
                'name': '%s — %s' % (resource.name, self.today.strftime('%b %Y')), 'resource_id': resource.id,
                'project_id': job['project'].id, 'wbs_id': job['wbs'].id, 'site_reference': job['building'].name,
                'contract_line_id': job['boq'].id, 'location_id': job['building'].id, 'discipline_id': self.discipline.id,
                'start_at': start, 'end_at': start + timedelta(hours=10)})
            assignment.action_approve()
            cost = round(budget * share * (1.30 if job['spec']['risk'] else 0.95), 2)
            # The register entries carry no internal rate, so Finance (the Director here) sets the month's
            # cost with its reason (plan E2: only Finance changes a booking's actual cost).
            assignment.write({'actual_hours': 10, 'actual_cost': max(cost, 1), 'actual_cost_reason': 'Monthly verified plant cost',
                              'completion_reference': 'Monthly verified timesheet return'})
            assignment.action_prepare_actual()
            assignment.actual_feed_id.with_env(finance).action_accept()

    def _subcontract(self, job, done):
        order, finance, director = job['subcontract_order'], self.actor_env('finance'), self.actor_env('director')
        quantity = round(100 * done - job['subcontract_done'], 2)
        if quantity <= 0:
            return
        ses = self.actor_env('procurement')['jakh.subcontract.service.entry'].create({
            'name': 'Monthly measured subcontract work', 'purchase_line_id': order.order_line.id, 'quantity': quantity,
            'notes': 'Measured and inspected against the confirmed order.'})
        ses.action_submit()
        if self.today >= self.real_today - timedelta(days=10):
            return  # this month's entry is waiting for approval
        ses.with_env(director).action_approve()
        certificate = finance['jakh.subcontract.payment.certificate'].browse(ses.with_env(finance).action_create_bill()['res_id'])
        certificate.action_submit(); certificate.action_approve(); certificate.action_create_bill()
        bill = ses.invoice_id.with_env(finance)
        bill.write({'invoice_date': self.today, 'invoice_date_due': self.today + timedelta(days=60)})
        bill.action_post()
        job['bills'].append((self.today, bill))
        job['subcontract_done'] += quantity

    def _progress(self, job, month, done, increment):
        pm, director = self.actor_env('project_manager'), self.actor_env('director')
        budget = sum(job['wbs_list'].mapped('budget_amount'))
        planned_done = _curve(month, job['spec']['months'])
        # Progress updates are cumulative status observations (as P6 reports them), not monthly increments.
        for wbs in job['wbs_list']:
            share = wbs.budget_amount / budget if budget else 0
            progress = pm['jakh.project.schedule.progress'].create({
                'name': 'Monthly progress — %s' % self.today.strftime('%b %Y'), 'source_system': 'verified',
                'external_id': '%s-%s-%s-%d' % (SCENARIO, job['spec']['key'], wbs.id, month),
                'source_reference': 'Planner review %s' % self.today, 'project_id': job['project'].id, 'wbs_id': wbs.id,
                'as_of_date': self.today, 'planned_value': round(budget * share * planned_done, 2),
                'earned_value': round(budget * share * done, 2), 'progress_percent': round(done * 100, 2)})
            progress.action_submit()
            progress.with_env(director).action_accept()

    def _certificate(self, job, fraction, pending=False):
        technical = self.actor_env('technical')
        certificate = technical['jakh.payment.certificate'].create({
            'name': 'Interim payment certificate — %s' % self.today.strftime('%B %Y'), 'contract_id': job['contract'].id,
            'date': self.today})
        certificate.action_prepare_lines()
        for line in certificate.line_ids:
            line.write({'cumulative_quantity': round(line.contract_line_id.quantity * fraction, 6)})
        for line in certificate.variation_line_ids:
            line.write({'cumulative_quantity': round(line.variation_id.quantity * min(1.0, fraction * 1.3), 6)})
        certificate.action_submit()
        if pending:
            return certificate
        certificate.action_review_approve()
        certificate.with_env(self.actor_env('project_manager')).action_review_approve()
        certificate = certificate.with_env(self.actor_env('finance'))
        certificate.action_approve()
        if job['spec']['key'] == 'tower' and self.today >= self.real_today - timedelta(days=31):
            return certificate  # approved this month; invoicing is the finance team's next step
        certificate.action_create_invoice()
        invoice = certificate.invoice_id.with_env(self.actor_env('finance'))
        invoice.write({'invoice_date': self.today, 'invoice_date_due': self.today + timedelta(days=60)})
        invoice.action_post()
        return certificate

    def _variation(self, job, approved=True, state=None):
        env = self.actor_env('project_manager')
        boq = job['contract'].line_ids[len(job['variations']) % len(job['contract'].line_ids)]
        price = round(boq.original_budget_total * 0.04 / max(boq.quantity, 1), 2) or 1000
        variation = env['jakh.project.variation'].create({
            'name': ['Additional site drainage', 'Upgraded lobby finishes', 'Extra boundary wall', 'Client-requested MEP changes'][len(job['variations']) % 4],
            'variation_type': 'owner', 'effect': 'addition', 'project_id': job['project'].id, 'wbs_id': boq.wbs_id.id,
            'contract_id': job['contract'].id, 'partner_id': job['contract'].partner_id.id, 'contract_line_id': boq.id,
            'location_id': job['building'].id, 'discipline_id': self.discipline.id, 'quantity': max(boq.quantity, 1),
            'uom_id': self.scope.uom_id.id, 'unit_price': price,
            'description': 'Client instruction recorded on site; priced against contract rates.'})
        variation.action_submit()
        if approved or state in ('priced',):
            variation.with_env(self.actor_env('finance')).action_price()
        if approved:
            variation.with_env(self.actor_env('director')).action_approve()
        job['variations'].append(variation)
        return variation

    def _forecast(self, job, done):
        director = self.actor_env('director')
        Entry = director['jakh.project.control.entry']
        for wbs in job['wbs_list']:
            actual = float(Entry._sum(wbs, ['actual_cost'], self.today))
            committed = max(0, float(Entry._sum(wbs, ['commitment'], self.today)) - max(0, actual))
            final = round(wbs.budget_amount * (1.07 if job['spec']['risk'] else 0.98), 2)
            final = max(final, round(actual + committed, 2))
            forecast = director['jakh.project.forecast'].create({
                'name': 'Quarterly cost forecast — %s' % self.today.strftime('%b %Y'), 'wbs_id': wbs.id,
                'forecast_final_cost': final, 'remaining_committed_cost': committed,
                'remaining_uncommitted_cost': round(final - actual - committed, 2),
                'basis': 'Actual cost, open commitments and remaining work reviewed with the planner.'})
            forecast.action_submit(); forecast.action_approve()

    def _quality(self, job, month):
        technical, quality = self.actor_env('technical'), self.actor_env('quality')
        scope = job['wbs'].name
        location = '%s · %s · month %s' % (job['project'].name, scope, month)
        kinds = ['inspection', 'inspection', 'ncr' if month % 2 else 'risk', 'incident' if month % 4 == 0 else 'inspection']
        for index, kind in enumerate(kinds[:2 + month % 3]):
            open_case = not job['spec'].get('closed') and self.today >= self.real_today - timedelta(days=45) and index == 0
            case = technical['jakh.assurance.case'].create({
                'name': {'inspection': ('Material acceptance', 'Work inspection', 'Final quality check', 'Finish inspection')[index],
                         'ncr': ('Missing material certificate', 'Installation outside approved tolerance',
                                 'Unapproved sample substitution')[(month // 2) % 3],
                         'risk': 'Work area access review', 'incident': 'Near miss — unsecured access'}[kind] + ' · ' + location,
                'kind': kind, 'project_id': job['project'].id, 'wbs_id': job['wbs'].id,
                'severity': (['low', 'medium', 'high', 'critical'][month % 4] if open_case
                             else 'high' if kind in ('ncr', 'incident') else 'medium'), 'responsible_id': self.actors['quality'].id,
                'due_date': (self.real_today + timedelta(days=-3 if month % 3 == 0 else 6)) if open_case else self.today + timedelta(days=5),
                'description': '<p>Recorded during the site walk; see the attached photos.</p>'})
            case.action_submit()
            case = case.with_env(quality)
            case.action_start()
            if open_case:
                continue
            case.write({'resolution': '<p>Corrective work completed and verified on site.</p>'})
            case.action_resolve()
            self.evidence(case, 'inspection-evidence.txt', b'Inspection record and photographs (demonstration).')
            case.action_close()

    def _drawing_file(self, revision, job):
        if field_demo.Image:
            return field_demo.drawing_file(self, revision.document_id, revision, job)
        return self.evidence(revision, '%s-rev-%s.txt' % (revision.document_id.code, revision.name), b'Drawing register entry (demonstration).')

    def documents(self, job):
        from odoo import Command
        technical, documents = self.actor_env('technical'), self.actor_env('documents')
        lines = job['contract'].line_ids
        # Each sheet set is tagged to the BOQ items it covers.
        covers = [lines, lines.filtered(lambda line: line.wbs_id.cost_code_id in (self.codes['SUB'] | self.codes['SUP'])) or lines[:1],
                  lines.filtered(lambda line: line.wbs_id.cost_code_id == self.codes['MEP']) or lines[-1:]]
        for index, title in enumerate(['General arrangement drawings', 'Structural drawings', 'MEP coordination drawings']):
            tags = [Command.set(covers[index].ids)]
            with self.at(job['start'] + timedelta(days=10 + index * 20)):
                document = technical['jakh.document'].create({'name': title, 'code': '%s-%s-DWG-%03d' % (PREFIX, job['spec']['key'][:3].upper(), index + 1),
                                                              'project_id': job['project'].id, 'wbs_id': job['wbs'].id, 'kind': 'drawing',
                                                              'location_id': job['building'].id, 'discipline_id': self.discipline.id})
                revision = technical['jakh.document.revision'].create({
                    'document_id': document.id, 'name': 'A', 'summary': 'Issued for construction', 'reviewer_id': self.people['document_controller'].id,
                    'due_date': self.today + timedelta(days=5), 'issued_for_construction': True, 'contract_line_ids': tags})
                self._drawing_file(revision, job)
                revision.action_submit(); revision.with_env(documents).action_approve()
            if not index and not job['spec'].get('closed'):
                with self.at(self.real_today - timedelta(days=20)):
                    recent = technical['jakh.document.revision'].create({
                        'document_id': document.id, 'name': 'B', 'summary': 'Client comments incorporated',
                        'reviewer_id': self.people['document_controller'].id, 'due_date': self.real_today - timedelta(days=12),
                        'issued_for_construction': True, 'contract_line_ids': tags})
                    self._drawing_file(recent, job)
                    recent.action_submit()
                with self.at(self.real_today - timedelta(days=14)):
                    recent.with_env(documents).action_approve()
            if index and not job['spec'].get('closed'):
                with self.at(self.real_today - timedelta(days=index * 4)):
                    pending = technical['jakh.document.revision'].create({
                        'document_id': document.id, 'name': 'B', 'summary': 'Coordination comments incorporated',
                        'reviewer_id': self.people['document_controller'].id, 'due_date': self.real_today + timedelta(days=6 - index * 4),
                        'issued_for_construction': True, 'contract_line_ids': tags})
                    self._drawing_file(pending, job)
                    pending.action_submit()

    def diaries(self, job):
        from odoo import Command
        engineer, pm = self.actor_env('technical'), self.actor_env('project_manager')
        for weeks_ago in range(12, -1, -1):
            day = working_day(self.real_today - timedelta(days=7 * weeks_ago + 1))
            if day < job['start']:
                continue
            with self.at(day):
                diary = engineer['jakh.site.diary'].create({
                    'project_id': job['project'].id, 'date': day, 'weather': ['hot', 'clear', 'windy', 'sandstorm'][weeks_ago % 4],
                    'temperature': [44, 38, 36, 41][weeks_ago % 4],
                    'work_done': 'Concrete works, blockwork and MEP first fix continued as per the three-week look-ahead.',
                    'delays': 'Concrete delivery delayed by 2 hours (traffic).' if weeks_ago % 3 == 0 else False,
                    'lost_hours': 2 if weeks_ago % 3 == 0 else 0,
                    'manpower_line_ids': [Command.create({'trade': trade, 'count': count, 'party': party})
                                          for trade, count, party in [('Carpenters', 18, False), ('Steel fixers', 22, False), ('Masons', 30, False),
                                                                      ('MEP technicians', 16, SUBCONTRACTORS[0]), ('Foremen', 4, False)]],
                    'equipment_line_ids': [Command.create({'name': name, 'count': count, 'hours': 9})
                                           for name, count in [('Tower crane', 1), ('Concrete pump', 1), ('Telehandler', 2)]]})
                field_demo.diary_photos(self, diary, job, weeks_ago)
                if weeks_ago:
                    diary.action_submit()
                if weeks_ago > 1:
                    diary.with_env(pm).action_approve()

    def close_job(self, job):
        """Completed reference job: full retention release (paid), then the approved final account."""
        finance, director = self.actor_env('finance'), self.actor_env('director')
        end = min(job['start'] + relativedelta(months=job['spec']['months'], day=28), self.real_today - timedelta(days=45))
        with self.at(end):
            certificates = self.env['jakh.payment.certificate'].search([('contract_id', '=', job['contract'].id), ('state', '=', 'invoiced')])
            released = round(sum(certificates.mapped('retention_amount')), 2)
            release = None
            if released > 0:
                release = finance['jakh.contract.cash.document'].create({
                    'name': 'Retention release after the defects liability period', 'contract_id': job['contract'].id, 'kind': 'retention',
                    'amount': released, 'reason': 'Defects liability period ended with all snags closed; full retention released.'})
                release.action_submit(); release.action_approve(); release.action_create_invoice()
                release.invoice_id.with_env(finance).action_post()
        if release:
            self.pay(release.invoice_id, job['prefix'] + 'retention_payment', end + timedelta(days=20))
        # Close out the subcontract: release its retention, pay it and close the agreement.
        agreement = job['agreement'].with_env(finance)
        with self.at(end + timedelta(days=5)):
            held = round(sum(finance['jakh.subcontract.payment.certificate'].search(
                [('agreement_id', '=', agreement.id), ('state', 'in', ['approved', 'billed'])]).mapped('retention_amount')), 2)
            sub_release = None
            if held > 0:
                sub_release = finance['jakh.subcontract.cash.document'].create({
                    'name': 'Subcontract retention release', 'agreement_id': agreement.id, 'document_type': 'release',
                    'amount': held, 'reason': 'Subcontract defects period ended; retention released.'})
                sub_release.action_submit(); sub_release.action_approve(); sub_release.action_create_bill()
                sub_release.invoice_id.with_env(finance).action_post()
        if sub_release:
            self.pay(sub_release.invoice_id, job['prefix'] + 'subcontract_retention_payment', end + timedelta(days=25))
        with self.at(end + timedelta(days=26)):
            agreement.action_close()
        with self.at(end + timedelta(days=30)):
            account = finance['jakh.project.final.account'].create({'name': 'Final account — ' + job['spec']['name'],
                                                                    'contract_id': job['contract'].id,
                                                                    'reason': 'All measured work certified and agreed with the client.'})
            account.action_submit()
            account.with_env(director).action_approve()
        self.save(job['prefix'] + 'final_account', account)

    def settle_history(self):
        """Clients pay about 60 days after invoicing; the supplier run on the 15th pays the bills of the month
        before last, in one payment per partner per month.
        Recent items stay open; the at-risk client is late, so some invoices go overdue."""
        batches = {}
        for job in self.jobs:
            for day, invoice in job['invoices']:
                late = job['spec']['risk'] and day < self.real_today - timedelta(days=60)
                if day <= self.real_today - timedelta(days=60) and not (late and day > self.real_today - timedelta(days=140)):
                    when = (day + timedelta(days=58)).replace(day=28)
                    batches.setdefault((when, invoice.partner_id.id, 'in'), []).append(invoice)
            for day, bill in job['bills']:
                # The supplier payment run on the 15th pays the bills of the month before last.
                when = day.replace(day=1) + relativedelta(months=2, day=15)
                if when <= self.real_today:
                    batches.setdefault((when, bill.partner_id.id, 'out'), []).append(bill)
        env = self.actor_env('finance')
        for (when, _partner, direction), moves in sorted(batches.items(), key=lambda item: item[0][0]):
            moves = env['account.move'].browse([move.id for move in moves])
            methods = self.bank.inbound_payment_method_line_ids if direction == 'in' else self.bank.outbound_payment_method_line_ids
            with self.at(min(when, self.real_today)):
                payments = env['account.payment.register'].with_context(active_model='account.move', active_ids=moves.ids).create({
                    'journal_id': self.bank.id, 'payment_method_line_id': methods.filtered(lambda row: row.code == 'manual')[:1].id,
                    'payment_date': self.today, 'group_payment': True})._create_payments()
            if any(not move.currency_id.is_zero(move.amount_residual) for move in moves):
                raise RecoveryRejected('A batch payment did not settle its documents.')
            self.save(self.next_ref('PAY').lower(), payments[:1])

    # ------------------------------------------------------------ run

    def log(self, message):
        """Progress on stderr; called outside frozen-clock blocks, so the time is real."""
        import sys
        print('SEED_PROGRESS %s %s' % (datetime.now().strftime('%H:%M:%S'), message), file=sys.stderr, flush=True)

    def run(self):
        # Every day the scenario dates must be in the reviewed UAE public holiday list.
        try:
            require_covered(min(self.real_today.replace(month=1, day=1) - relativedelta(years=1),
                                self.real_today - relativedelta(months=15)), self.real_today + timedelta(days=60))
        except ValueError as error:
            raise RecoveryRejected(str(error)) from None
        self.log('setup')
        self.setup()
        self.log('tenders')
        self.tenders()
        for spec in JOBS:
            self.log('job ' + spec['key'])
            job = self.award_job(spec)
            self.jobs.append(job)
            self.mobilise(job)
            elapsed = min(spec['start'], spec['months'])
            for month in range(1, elapsed + 1):
                self.month(job, month)
            self.documents(job)
            if not spec.get('closed'):
                self.diaries(job)
                with self.at(self.real_today - timedelta(days=6)):
                    self._variation(job, approved=False)
                    pending = self._variation(job, approved=False)
                    pending.with_env(self.actor_env('finance')).action_price()
        self.log('field entry, drawings, project set-up and portals')
        field = field_demo.seed_field(self)
        if 'hr.employee' in self.env:
            # People, time, plant and fleet for the HR and plant role centres.
            from seed_sales_demo_resources import seed_resources
            self.log('people, plant and fleet')
            seed_resources(self)
        self.log('payments')
        self.settle_history()
        self.log('closing')
        for job in self.jobs:
            if job['spec'].get('closed'):
                self.close_job(job)
                job['project'].write({'stage_id': self.env.ref('project.project_project_stage_2').id})
        self.today = self.real_today
        # Threshold rules so the at-risk job raises exceptions.
        for job in self.jobs:
            if job['spec']['risk']:
                for metric, threshold in (('spi', 0.9), ('cpi', 0.95)):
                    policy = self.env['jakh.project.threshold.policy'].create({
                        'name': '%s below %.2f' % (metric.upper(), threshold), 'project_id': job['project'].id, 'owner_id': self.actors['project_manager'].id,
                        'metric': metric, 'comparison': 'lt', 'threshold': threshold, 'escalation_days': 3})
                    policy.action_approve(); policy.action_evaluate()
        self.env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database', True)
        manifest = {'scenario': SCENARIO, 'company_id': self.company.id, 'company': COMPANY_NAME, 'currency': 'AED',
                    'people': {code: user.login for code, user in self.people.items()},
                    'jobs': [{'key': job['spec']['key'], 'project_id': job['project'].id, 'contract_id': job['contract'].id} for job in self.jobs],
                    'records': len(self.records), 'seeded_on': str(self.real_today), 'portal': field.get('portal')}
        self.env['ir.config_parameter'].sudo().set_str(MANIFEST_KEY, json.dumps(manifest, sort_keys=True))
        return manifest


def run(env, commit=False):
    """Create the demonstration in one transaction; roll back unless commit=True."""
    existing = env['ir.config_parameter'].sudo().get_str(MANIFEST_KEY)
    if existing:
        return json.loads(existing)
    installed = set(env['ir.module.module'].search([('state', '=', 'installed'), ('name', 'in', list(REQUIRED_MODULES))]).mapped('name'))
    if installed != REQUIRED_MODULES:
        raise RecoveryRejected('Install first: %s' % ', '.join(sorted(REQUIRED_MODULES - installed)))
    owner = env.ref('base.user_admin')
    owner_env = env(user=owner, su=False, context=dict(CONTEXT))
    with offline_only(), quiet_chatter(owner_env):
        try:
            manifest = SalesDemo(owner_env).run()
        except Exception:
            env.cr.rollback()
            raise
        if commit:
            env.cr.commit()
        else:
            env.cr.rollback()
            manifest['rolled_back'] = True
        return manifest
