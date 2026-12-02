"""Add one connected, retained demonstration to an explicitly selected company.

This is a new container/native ORM entry point, not a relaxation of the v1
staging CLI. Rehearse against an isolated acceptance copy before deployment.
Use a coordinated database+filestore backup and stop HTTP/cron writers while
applying. The caller must supply the exact existing company, database and
database endpoint. Default execution rolls back; only explicit commit=True
performs the single final commit. No company rename, currency change, existing
record adoption, password assignment, external transport or v1 marker update.

The Python network guard is defense in depth, not an OS sandbox: libpq connects
below Python's socket API. Run the worker with database-only network access and
no SMTP/vendor credentials. No data or secret configuration is exported here.
"""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import ipaddress
import hashlib
import json
import math
import re
import smtplib
import socket
from unittest.mock import patch

from seed_construction_demo import CONTEXT, Demo, RecoveryRejected, quiet_chatter


VERSION = 'jakh-connected-demo-v2'
ACTOR_ROLES = {'director', 'estimator', 'technical', 'project_manager',
               'procurement', 'finance', 'quality'}
REQUIRED_MODULES = {'jakh_core', 'jakh_estimate', 'jakh_operations',
                    'jakh_assurance', 'jakh_workflow'}
RECORD_MODELS = {
    'crm.lead', 'jakh.estimate', 'jakh.estimate.building', 'sale.order',
    'project.project', 'jakh.project.contract', 'jakh.wbs', 'jakh.project.location',
    'jakh.boq.location.budget', 'jakh.contract.cash.document', 'account.move',
    'account.payment', 'jakh.purchase.request', 'purchase.order',
    'jakh.material.request', 'stock.picking', 'jakh.material.return',
    'jakh.subcontract.finance.agreement', 'jakh.subcontract.service.entry',
    'jakh.subcontract.payment.certificate', 'jakh.subcontract.cash.document',
    'jakh.integration.binding', 'jakh.project.actual.feed',
    'jakh.resource.assignment', 'jakh.project.schedule.progress',
    'jakh.project.forecast', 'jakh.document', 'jakh.document.revision',
    'jakh.assurance.case', 'jakh.payment.certificate', 'jakh.project.control.report',
    'jakh.construction.report', 'jakh.project.cash.forecast',
    'jakh.project.cashflow.report', 'jakh.report.schedule', 'jakh.report.delivery',
    'jakh.project.threshold.policy', 'jakh.project.threshold.alert',
    'jakh.boq.import.batch', 'jakh.project.final.account', 'jakh.financial.report',
    'jakh.project.variation',
    'stock.location', 'stock.picking.type', 'product.product',
}


@dataclass(frozen=True)
class Target:
    database: str
    company_id: int
    company_name: str
    currency: str
    db_host: str
    db_port: int = 5432
    prefix: str = 'JD2'

    def __post_init__(self):
        if (type(self.company_id) is not int or self.company_id <= 0
                or not isinstance(self.database, str) or not self.database.strip()
                or not isinstance(self.company_name, str) or not self.company_name.strip()
                or not re.fullmatch(r'[A-Z]{3}', self.currency or '')
                or not re.fullmatch(r'[A-Z][A-Z0-9]{2,3}', self.prefix or '')
                or not isinstance(self.db_host, str) or not self.db_host.strip()
                or type(self.db_port) is not int or not 1 <= self.db_port <= 65535):
            raise RecoveryRejected('Explicit database, company identity, currency and endpoint are required.')

    @property
    def scenario(self):
        return '%s.c%s.%s' % (VERSION, self.company_id, self.prefix.lower())

    @property
    def manifest_key(self):
        return 'jakh.connected_demo.%s.%s.manifest' % (self.company_id, self.prefix.lower())


@contextmanager
def database_only(target):
    """Only the verified private database TCP endpoint may be connected to.

    Resolve the operator-supplied database host before installing the guard;
    reject public/mixed addresses, Unix sockets and all other ports/endpoints.
    SMTP is forbidden even if someone configures it at that same address.
    """
    addresses = set()
    for result in socket.getaddrinfo(target.db_host, target.db_port,
                                     type=socket.SOCK_STREAM):
        address = result[4][0]
        ip = ipaddress.ip_address(address)
        if not (ip.is_private or ip.is_loopback) or ip.is_unspecified or ip.is_multicast or ip.is_link_local:
            raise RecoveryRejected('The verified database endpoint must be private or loopback.')
        addresses.add(address)
    if not addresses:
        raise RecoveryRejected('The database endpoint did not resolve.')
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex

    def allowed(address):
        return (isinstance(address, tuple) and len(address) in (2, 4)
                and address[0] in addresses and address[1] == target.db_port)

    def connect_database(stream, address):
        if not allowed(address):
            raise RecoveryRejected('Only the verified database endpoint is permitted during demo seeding.')
        return connect(stream, address)

    def connect_database_ex(stream, address):
        if not allowed(address):
            raise RecoveryRejected('Only the verified database endpoint is permitted during demo seeding.')
        return connect_ex(stream, address)

    def no_smtp(*args, **kwargs):
        raise RecoveryRejected('SMTP delivery is forbidden during demo seeding.')

    with patch.object(socket.socket, 'connect', connect_database), \
            patch.object(socket.socket, 'connect_ex', connect_database_ex), \
            patch.object(smtplib.SMTP, 'connect', no_smtp), \
            patch.object(smtplib.SMTP_SSL, 'connect', no_smtp):
        yield


class ConnectedDemo(Demo):
    """Normal business actions, unique scenario identity and owner variation."""
    def __init__(self, env, target, *, allow_fill_stock_defaults=False):
        self.target, self.variations = target, {}
        super().__init__(env, 'company%s' % target.company_id, target.database,
                         scenario=target.scenario, prefix=target.prefix,
                         allow_fill_stock_defaults=allow_fill_stock_defaults,
                         label_prefix='DEMO ONLY [%s] — ' % target.prefix,
                         create_account_journals=False)

    def setup_store(self):
        # Creating a second warehouse activates native global stock settings.
        # Retain the existing warehouse untouched and add separate demo stores
        # and operations instead. Ambiguous warehouse selection is rejected.
        warehouses = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)])
        if len(warehouses) != 1:
            raise RecoveryRejected('The retained company must have exactly one active warehouse for this bounded scenario.')
        self.warehouse = warehouses
        self.store_location = self.env['stock.location'].create({
            'name': self.label_prefix + 'Site stock', 'usage': 'internal',
            'location_id': self.warehouse.view_location_id.id, 'company_id': self.company.id,
        })
        self.receipt_operation = self.env['stock.picking.type'].create({
            'name': self.label_prefix + 'Material receipts', 'code': 'incoming',
            'sequence_code': self.code_prefix + '/IN/', 'active': True,
            'warehouse_id': self.warehouse.id, 'company_id': self.company.id,
            'default_location_src_id': self.env.ref('stock.stock_location_suppliers').id,
            'default_location_dest_id': self.store_location.id,
        })
        self.issue_operation = self.env['stock.picking.type'].create({
            'name': self.label_prefix + 'Site issues and returns', 'code': 'internal',
            'sequence_code': self.code_prefix + '/ISS/', 'active': True,
            'warehouse_id': self.warehouse.id, 'company_id': self.company.id,
            'default_location_src_id': self.store_location.id,
        })
        self.save('store_location', self.store_location)
        self.save('receipt_operation', self.receipt_operation)
        self.save('issue_operation', self.issue_operation)

    def _prepare_award_sources(self, estimate, closed=False):
        # Native sales margins copy a product's cost when the sale line is
        # created. Each synthetic BOQ gets its own service product while the
        # estimate is still draft, using the complete direct + allocated
        # indirect budget. Never revise a frozen estimate, confirmed sale
        # line, shared scope product, or posted accounting source for display.
        if estimate.state != 'draft':
            raise RecoveryRejected('Prepare synthetic product costs before estimate approval.')
        scenario_key = 'C' if closed else 'A'
        for line in estimate.line_ids:
            if (not math.isfinite(line.total_quantity) or line.total_quantity <= 0
                    or not math.isfinite(line.budget_total) or line.budget_total <= 0):
                raise RecoveryRejected('Each synthetic BOQ product needs a positive computed quantity and budget.')
            code = line.code.removeprefix(self.code_prefix + '-')
            product = self.env['product.product'].create({
                'name': self.label_prefix + ('Reference ' if closed else 'Active ') + line.name.removeprefix(self.label_prefix),
                'default_code': '%s-%s-%s' % (self.code_prefix, scenario_key, code),
                'type': 'service', 'company_id': self.company.id,
                'uom_id': line.uom_id.id,
                'standard_price': line.budget_total / line.total_quantity,
                'taxes_id': [(5, 0, 0)], 'supplier_taxes_id': [(5, 0, 0)],
            })
            line.write({'product_id': product.id})
            self.save(('closed_' if closed else '') + 'source_product_' + code.lower(), product)

    def execution(self, job):
        super().execution(job)
        if job['prefix']:
            return
        # Zero is an explicit reviewed source fact for the two unstarted work
        # packages, not the reporting engine's interpretation of missing data.
        # Structure keeps its existing accepted P6-shaped 40% update intact.
        unstarted = job['project'].jakh_wbs_ids.filtered(
            lambda wbs: wbs != job['wbs'] and wbs.budget_amount > 0)
        if set(unstarted.mapped('code')) != {self.code_prefix + '-FINISHES', self.code_prefix + '-MEP'}:
            raise RecoveryRejected('Review the expected unstarted demo work packages before accepting progress.')
        source_keys = []
        for wbs in unstarted:
            code = wbs.code.removeprefix(self.code_prefix + '-')
            progress = self.actor_env('project_manager')['jakh.project.schedule.progress'].create({
                'name': self.label_prefix + code.title() + ' — reviewed unstarted work',
                'source_system': 'verified',
                'external_id': self.scenario + '-active-unstarted-' + code.lower(),
                'source_reference': self.label_prefix + code + ' verified not started at ' + str(self.today),
                'project_id': job['project'].id, 'wbs_id': wbs.id,
                'as_of_date': self.today, 'planned_value': 0, 'earned_value': 0, 'progress_percent': 0,
            })
            progress.action_submit()
            progress = progress.with_env(self.actor_env('director'))
            progress.action_accept()
            key = 'progress_' + code.lower()
            self.save(key, progress)
            source_keys.append(key)
        stage = next(stage for stage in self.stages if stage['key'] == 'execution')
        stage['record_keys'].extend(source_keys)
        stage['completed_steps'].append('Finishes and MEP explicitly reviewed as unstarted; every budgeted work package has accepted progress')

    def _presentation_checks(self):
        """Validate native costs and progress coverage, without writing outputs."""
        checks = {}
        for prefix, key in (('', 'active'), ('closed_', 'closed')):
            estimate = self.env['jakh.estimate'].browse(self.records[prefix + 'estimate']['id'])
            order = self.env['sale.order'].browse(self.records[prefix + 'sale_order']['id'])
            project = self.env['project.project'].with_context(active_test=False).browse(
                self.records[prefix + 'project']['id'])
            report = self.env['jakh.construction.report'].browse(self.records[prefix + 'construction_report']['id'])
            lines = order.order_line.filtered(lambda line: not line.display_type)
            native_cost = sum(line.product_uom_qty * line.purchase_price for line in lines)
            if (not lines or len(set(lines.product_id.ids)) != len(estimate.line_ids)
                    or not self.company.currency_id.is_zero(native_cost - estimate.budget_amount)
                    or not self.company.currency_id.is_zero(order.margin - (order.amount_untaxed - estimate.budget_amount))):
                raise RecoveryRejected('Native sales margin must retain the draft BOQ full-cost input.')
            summary = self.env['jakh.construction.control']._summary(project, self.today)
            rows = self.env['jakh.project.control.report']._calculation_rows(project, self.today)
            positive_ids = {row['wbs_id'] for row in rows if row['original_budget'] > 0}
            progress = self.env['jakh.project.schedule.progress'].search([
                ('project_id', '=', project.id), ('state', '=', 'accepted'), ('as_of_date', '<=', self.today),
            ], order='as_of_date desc,id desc')
            latest = {}
            for source in progress:
                latest.setdefault(source.wbs_id.id, source)
            if not positive_ids or not positive_ids.issubset(latest):
                raise RecoveryRejected('Every positive-budget work package needs an accepted progress source.')
            expected_physical = sum(row['original_budget'] * latest[row['wbs_id']].progress_percent
                                    for row in rows if row['original_budget'] > 0) / sum(
                                        row['original_budget'] for row in rows if row['original_budget'] > 0)
            if (not summary['physical_complete'] or summary['missing_progress_wbs']
                    or not positive_ids.issubset(latest)
                    or summary['physical_percent'] is None
                    or not math.isclose(summary['physical_percent'], expected_physical, abs_tol=1e-8)
                    or report.physical_progress != '%.2f%%' % summary['physical_percent']
                    or any(not source.accepted_by or not source.accepted_at for source in progress)):
                raise RecoveryRejected('Native physical progress and saved report must cover every budgeted work package.')
            checks[key] = {
                'approved_budget': estimate.budget_amount, 'native_sales_cost': native_cost,
                'native_sales_margin': order.margin, 'native_sales_margin_percent': order.margin_percent * 100,
                'positive_budget_wbs_count': len(positive_ids), 'accepted_progress_wbs_count': len(positive_ids & latest.keys()),
                'verified_unstarted_wbs_count': len(progress.filtered(lambda row: row.source_system == 'verified' and row.progress_percent == 0)),
                'physical_progress_percent': summary['physical_percent'], 'report_physical_progress': report.physical_progress,
            }
        return checks

    def award(self, closed=False):
        job = super().award(closed=closed)
        env = self.actor_env('project_manager')
        variation = env['jakh.project.variation'].create({
            'name': self.label_prefix + 'Approved additional entrance works',
            'variation_type': 'owner', 'effect': 'addition',
            'project_id': job['project'].id, 'wbs_id': job['wbs'].id,
            'contract_id': job['contract'].id, 'partner_id': self.customer.id,
            'contract_line_id': job['boq'].id, 'location_id': job['building'].id,
            'discipline_id': self.discipline.id, 'quantity': 2,
            'uom_id': self.scope.uom_id.id, 'unit_price': 50,
            'description': self.label_prefix + 'Reviewed additional scope; original awarded BOQ remains frozen.',
        })
        variation.action_submit()
        variation.with_env(self.actor_env('finance')).action_price()
        variation.with_env(self.actor_env('director')).action_approve()
        self.variations[job['contract'].id] = variation
        self.save(job['prefix'] + 'owner_variation', variation)
        return job

    def certificate(self, job, fraction, key, pending=False):
        # Same role-controlled review chain as v1, with an explicitly measured
        # approved variation. No sale-line invoice links or computed states are
        # assigned merely to populate smart-button counts.
        technical = self.actor_env('technical')
        certificate = technical['jakh.payment.certificate'].create({
            'name': self.label_prefix + ('Next owner measurement awaiting review' if pending else 'Measured owner certificate'),
            'contract_id': job['contract'].id, 'date': self.today,
        })
        certificate.action_prepare_lines()
        for line in certificate.line_ids:
            line.write({'cumulative_quantity': line.contract_line_id.quantity * fraction})
        variation = self.variations[job['contract'].id]
        measured = certificate.variation_line_ids.filtered(lambda line: line.variation_id.id == variation.id)
        if len(measured) != 1:
            raise RecoveryRejected('Native preparation lost the approved variation identity.')
        measured.write({'cumulative_quantity': variation.quantity * fraction})
        certificate.action_submit()
        if not pending:
            certificate.action_review_approve()
            certificate.with_env(self.actor_env('project_manager')).action_review_approve()
            certificate = certificate.with_env(self.actor_env('finance'))
            certificate.action_approve()
            certificate.action_create_invoice()
            self.post_and_settle(certificate.invoice_id, job['prefix'] + 'owner_invoice')
        return self.save(key, certificate)

    def run(self):
        before_moves = set(self.env['account.move'].search([('company_id', '=', self.company.id)]).ids)
        manifest = super().run()
        generated = self.env['account.move'].search([
            ('company_id', '=', self.company.id), ('id', 'not in', sorted(before_moves)),
        ])
        for move in generated:
            self.posted(move)
        manifest['posted_move_ids'] = sorted(self.moves)
        manifest.update(schema=2, scenario=self.target.scenario,
                        seed_version=VERSION, prefix=self.target.prefix)
        manifest['stages'].insert(2, {
            'key': 'variation', 'label': 'Approved additional work and measured billing',
            'record_keys': ['owner_variation', 'owner_certificate'],
            'completed_steps': ['Additional scope independently priced and approved without changing the frozen award',
                                'Cumulative variation quantities included in client certificate'],
            'pending_steps': ['Review remaining variation quantity with the next owner measurement'],
        })
        manifest['identity'] = {'database': self.target.database,
                                'company_id': self.target.company_id,
                                'company_name': self.target.company_name,
                                'currency': self.target.currency}
        manifest['company_setup_policy'] = 'Preserve every existing valid stock default; fill empty defaults only when explicitly authorized.'
        manifest['presentation_checks'] = self._presentation_checks()
        return manifest


def validate_target(env, target):
    """No elevated business environment and no metadata or company rebinding."""
    if (env.su or env.cr.dbname != target.database or env.company.id != target.company_id
            or env.company.name != target.company_name
            or env.company.currency_id.name != target.currency
            or env.companies.ids != [target.company_id]
            or target.company_id not in env.user.company_ids.ids
            or not env.user.has_group('jakh_core.group_platform_owner')
            or not env.user.has_group('jakh_core.group_manager')):
        raise RecoveryRejected('An authorized non-superuser owner must select the exact existing company and currency.')
    env.company.check_access('write')
    env['ir.config_parameter'].check_access('write')
    # Read only selected DSN fields; never print or serialize connection data.
    dsn = env.cr._cnx.get_dsn_parameters()
    if dsn.get('host') != target.db_host or int(dsn.get('port', 5432)) != target.db_port:
        raise RecoveryRejected('The actual database connection differs from the declared endpoint.')
    env.cr.execute('SELECT current_database(), current_user, r.rolsuper, r.rolcreatedb, '
                   'r.rolcreaterole, r.rolinherit, pg_get_userbyid(d.datdba) '
                   'FROM pg_roles r JOIN pg_database d ON d.datname=current_database() '
                   'WHERE r.rolname=current_user')
    row = env.cr.fetchone()
    if not row or row[0] != target.database or tuple(row[2:6]) != (False, False, False, False) or row[1] != row[6]:
        raise RecoveryRejected('The database must retain its dedicated unprivileged owner role.')
    installed = set(env['ir.module.module'].search([
        ('name', 'in', sorted(REQUIRED_MODULES)), ('state', '=', 'installed'),
    ]).mapped('name'))
    if installed != REQUIRED_MODULES:
        raise RecoveryRejected('All connected construction addons must already be installed.')


def preflight_collisions(env, target):
    """Unknown existing records are never adopted or overwritten."""
    prefix = target.prefix
    checks = [
        ('res.users', [('login', '=like', target.scenario + '.%')]),
        ('account.account', [('code', 'in', [prefix + str(n) for n in range(901, 912)]), ('company_ids', 'in', [target.company_id])]),
        ('account.journal', [('code', 'in', [prefix + n for n in 'SPCBV']), ('company_id', '=', target.company_id)]),
        ('product.product', [('company_id', '=', target.company_id), '|', '|',
                             ('default_code', 'in', [prefix + '-' + n for n in ('SCOPE', 'SUB', 'MAT')]),
                             ('default_code', '=like', prefix + '-A-%'), ('default_code', '=like', prefix + '-C-%')]),
        ('stock.warehouse', [('code', '=', prefix), ('company_id', '=', target.company_id)]),
        ('jakh.discipline', [('code', '=', prefix + '-CIV'), ('company_id', '=', target.company_id)]),
        ('jakh.cost.code', [('code', 'in', [prefix + '-' + n for n in ('STRUCTURE', 'FINISHES', 'MEP')]), ('company_id', '=', target.company_id)]),
        ('project.project', [('name', '=like', 'DEMO ONLY [%s] — %%' % prefix), ('company_id', '=', target.company_id)]),
        ('jakh.integration.binding', [('source_project_ref', '=like', target.scenario + '-%'), ('company_id', '=', target.company_id)]),
        ('stock.location', [('name', '=like', 'DEMO ONLY [%s] — %%' % prefix), ('company_id', '=', target.company_id)]),
        ('stock.picking.type', [('sequence_code', 'in', [prefix + '/IN/', prefix + '/ISS/']), ('company_id', '=', target.company_id)]),
    ]
    for model, domain in checks:
        if env[model].with_context(active_test=False).search_count(domain):
            raise RecoveryRejected('Unmarked connected-demo identities already exist; no records were adopted.')


def require_exclusive_database(env):
    # The operator must stop HTTP/cron first. Reject even idle foreign client
    # sessions, rather than assume a quiet instant means a stopped writer.
    env.cr.execute('SELECT pg_stat_clear_snapshot()')
    env.cr.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
                   "AND pid<>pg_backend_pid() AND backend_type='client backend'")
    if env.cr.fetchone() != (0,):
        raise RecoveryRejected('Stop other database clients, HTTP workers and cron before creating the connected demo.')


def configuration_snapshot(env, record_ids=None):
    """Compare existing setup in memory; never export configuration values.

    New users/groups' membership facts and new private operation records are
    additive. Existing user memberships, implied groups, warehouses, operation
    types, pricelists and configuration parameters must remain unchanged.
    """
    fields_by_model = {
        'res.users': ['active', 'group_ids', 'company_id', 'company_ids'],
        'res.groups': ['implied_ids'],
        'stock.warehouse': ['active', 'name', 'code', 'reception_steps', 'delivery_steps',
                            'int_type_id', 'in_type_id', 'out_type_id'],
        'stock.picking.type': ['active', 'code', 'warehouse_id', 'company_id',
                               'default_location_src_id', 'default_location_dest_id'],
        'product.pricelist': ['active', 'company_id', 'currency_id'],
        'ir.config_parameter': ['key', 'value'],
    }
    snapshot = {}
    for model, names in fields_by_model.items():
        records = env[model].with_context(active_test=False)
        records = records.browse(record_ids[model]) if record_ids is not None else records.search([])
        rows = records.read(names)
        if model == 'ir.config_parameter':
            rows = [{'id': row['id'], 'key': row['key'],
                     'value_hash': hashlib.sha256((row['value'] or '').encode()).hexdigest()} for row in rows]
        snapshot[model] = sorted(rows, key=lambda row: row['id'])
    return snapshot


def validate_saved(env, target, manifest):
    expected_identity = {'database': target.database, 'company_id': target.company_id,
                         'company_name': target.company_name, 'currency': target.currency}
    if (not isinstance(manifest, dict) or type(manifest.get('schema')) is not int
            or manifest.get('schema') != 2 or manifest.get('seed_version') != VERSION
            or manifest.get('scenario') != target.scenario or manifest.get('prefix') != target.prefix
            or manifest.get('synthetic') is not True or manifest.get('status') != 'complete'
            or manifest.get('identity') != expected_identity
            or manifest.get('database') != target.database or manifest.get('company_id') != target.company_id
            or manifest.get('currency') != target.currency
            or not isinstance(manifest.get('records'), dict) or not manifest['records']):
        raise RecoveryRejected('The saved connected-demo identity is incompatible; nothing was replayed.')
    for reference in manifest['records'].values():
        if (not isinstance(reference, dict) or reference.get('model') not in RECORD_MODELS
                or type(reference.get('id')) is not int or reference['id'] <= 0
                or type(reference.get('create_uid')) is not int):
            raise RecoveryRejected('A saved source identity is malformed; nothing was replayed.')
        model = env[reference['model']]
        record = model.with_context(active_test=False).browse(reference['id']).exists()
        if not record and model._transient:
            continue
        if len(record) != 1:
            raise RecoveryRejected('A saved source is missing; nothing was recreated.')
        record.check_access('read')
        if ('company_id' in record._fields and record.company_id and record.company_id.id != target.company_id
                or 'currency_id' in record._fields and record.currency_id and record.currency_id.name != target.currency
                or record.create_uid.id != reference['create_uid']):
            raise RecoveryRejected('A saved source changed company, currency or creator; nothing was replayed.')
    actors = manifest.get('actors')
    if not isinstance(actors, dict) or set(actors) != ACTOR_ROLES:
        raise RecoveryRejected('Saved actor identities are incomplete.')
    checker = ConnectedDemo(env, target)
    for role, reference in actors.items():
        if not isinstance(reference, dict) or type(reference.get('id')) is not int:
            raise RecoveryRejected('Saved actor identity is malformed.')
        user = env['res.users'].browse(reference['id']).exists()
        expected_login = '%s.company%s.%s@invalid.test' % (target.scenario, target.company_id, role)
        if (len(user) != 1 or user.company_id.id != target.company_id
                or user.company_ids.ids != [target.company_id]
                or user.login != expected_login or reference.get('login') != expected_login):
            raise RecoveryRejected('Saved actor identity changed; nothing was replayed.')
        checker.actors[role] = user
    checker._check_actor_credentials()
    moves = manifest.get('posted_move_ids')
    if not isinstance(moves, list) or any(type(value) is not int or value <= 0 for value in moves) or len(set(moves)) != len(moves):
        raise RecoveryRejected('Saved posted-document identities are malformed.')
    for move in env['account.move'].browse(moves).exists():
        if move.company_id.id != target.company_id:
            raise RecoveryRejected('A saved posted document changed company.')
        checker.posted(move)
    if checker.moves != set(moves):
        raise RecoveryRejected('A saved posted document is missing.')
    actual_ids = manifest.get('actual_cost_entry_ids')
    if (not isinstance(actual_ids, list) or not actual_ids
            or any(type(value) is not int or value <= 0 for value in actual_ids)
            or len(set(actual_ids)) != len(actual_ids)):
        raise RecoveryRejected('Saved actual-cost identities are malformed.')
    actuals = env['jakh.project.control.entry'].browse(actual_ids).exists()
    if set(actuals.ids) != set(actual_ids):
        raise RecoveryRejected('A saved actual-cost source is missing.')
    for actual in actuals:
        actual.check_access('read')
        line = actual.account_move_line_id
        projects = {manifest['records'][key]['id'] for key in ('project', 'closed_project')}
        if (actual.company_id.id != target.company_id or actual.entry_type != 'actual_cost'
                or actual.project_id.id not in projects
                or not line or line.move_id.state != 'posted'
                or line.move_id.id not in checker.moves
                or not env.company.currency_id.is_zero(actual.amount - line.balance)):
            raise RecoveryRejected('A saved actual cost differs from its posted source.')
    # Legitimate later states and practice edits are intentionally not reset.


def run_seed(env, target, *, commit=False, allow_fill_stock_defaults=False):
    """Validate/create once; caller chooses the one final commit explicitly."""
    with database_only(target):
        try:
            validate_target(env, target)
            env.cr.execute('SELECT pg_try_advisory_xact_lock(%s, %s)', (104594, target.company_id))
            if env.cr.fetchone() != (True,):
                raise RecoveryRejected('Another connected-demo transaction holds this company lock.')
            parameters = env['ir.config_parameter']
            raw = parameters.get_str(target.manifest_key, '')
            if raw:
                if len(raw) > 524288:
                    raise RecoveryRejected('The saved demo marker is too large.')
                try:
                    manifest = json.loads(raw)
                except (ValueError, TypeError) as error:
                    raise RecoveryRejected('The saved demo marker is malformed.') from error
                validate_saved(env, target, manifest)
                env.cr.rollback()
                return {'result': 'existing', 'committed': False, 'manifest': manifest}
            require_exclusive_database(env)
            preflight_collisions(env, target)
            if not allow_fill_stock_defaults and any(not env.company[name] for name in
                    ('account_stock_journal_id', 'account_stock_valuation_id')):
                raise RecoveryRejected('Filling empty stock defaults requires explicit authorization.')
            before_mail = set(env['mail.mail'].search([]).ids)
            before_configuration = configuration_snapshot(env)

            def no_early_commit(*args, **kwargs):
                raise RecoveryRejected('The connected demo must remain in one transaction.')

            with patch.object(type(env.cr), 'commit', no_early_commit), quiet_chatter(env):
                manifest = ConnectedDemo(env, target, allow_fill_stock_defaults=allow_fill_stock_defaults).run()
                if set(env['mail.mail'].search([]).ids) != before_mail:
                    raise RecoveryRejected('The scenario queued mail; the complete transaction was rejected.')
                retained_ids = {model: [row['id'] for row in rows] for model, rows in before_configuration.items()}
                if configuration_snapshot(env, retained_ids) != before_configuration:
                    raise RecoveryRejected('Existing configuration changed; the complete demo transaction was rejected.')
                manifest['preserved_existing_configuration'] = True
                validate_saved(env, target, manifest)
                parameters.set_str(target.manifest_key, json.dumps(manifest, ensure_ascii=False, sort_keys=True))
            if commit:
                env.cr.commit()
            else:
                env.cr.rollback()
            return {'result': 'created' if commit else 'rehearsed-rolled-back',
                    'committed': bool(commit), 'manifest': manifest}
        except BaseException:
            env.cr.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--database', required=True)
    parser.add_argument('--owner-login', required=True)
    parser.add_argument('--company-id', type=int, required=True)
    parser.add_argument('--company-name', required=True)
    parser.add_argument('--currency', required=True)
    parser.add_argument('--db-host', required=True)
    parser.add_argument('--db-port', type=int, default=5432)
    parser.add_argument('--prefix', default='JD2')
    parser.add_argument('--allow-fill-empty-stock-defaults', action='store_true')
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args()
    target = Target(args.database, args.company_id, args.company_name, args.currency,
                    args.db_host, args.db_port, args.prefix)
    import odoo
    from odoo import api
    from odoo.modules.registry import Registry
    odoo.tools.config.parse_config(['-c', args.config, '-d', args.database,
                                   '--no-http', '--max-cron-threads=0'], setup_logging=True)
    with database_only(target):
        cursor = Registry(args.database).cursor()
        try:
            # Read-only identity resolution; never elevate business operations.
            cursor.execute('SELECT id FROM res_users WHERE login=%s AND active', (args.owner_login,))
            identity = cursor.fetchone()
            if not identity or identity[0] == odoo.SUPERUSER_ID:
                raise RecoveryRejected('An active enrolled non-superuser owner is required.')
            env = api.Environment(cursor, identity[0], {**CONTEXT, 'allowed_company_ids': [target.company_id]})
            result = run_seed(env, target, commit=args.commit,
                              allow_fill_stock_defaults=args.allow_fill_empty_stock_defaults)
            print(json.dumps({'result': result['result'], 'committed': result['committed'],
                              'source_records': len(result['manifest']['records']),
                              'external_delivery': False}))
        finally:
            cursor.close()


if __name__ == '__main__':
    main()
