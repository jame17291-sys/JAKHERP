#!/usr/bin/env python3
"""Measure how many ERP workers and how much database memory a server of one size should get.

The numbers in deploy/release/server_size.py come from this tool. It works on one synthetic
system, "sizing", set up on a disposable Linux machine by the same host.py and tenant.py stages a
customer server gets, and refuses any other. .github/workflows/server-size.yml runs all of it on a
GitHub runner (4 vCPU / 16 GB), and holds the containers to 2 vCPU and less memory for the small size.

    python3 scripts/measure_server_size.py record     write deploy/tenants/sizing.json (never committed)
    sudo python3 scripts/measure_server_size.py seed   after tenant.py serve: users, projects, tasks,
                                                       purchase orders and messages, all invented
    sudo python3 scripts/measure_server_size.py run --configurations 3:default 8:4x16 --users 100 --output FILE

A configuration is WORKERS:SETTINGS, the settings being PostgreSQL's defaults ("default") or a row
of server_size.py ("2x8", "4x16"). For each one the database and the ERP start again with it, then:
  pace       that many signed-in users, each opening or saving something every --think seconds on
             average, with their notification connections open and one user printing PDFs
  exports    the same users while --exporting others export 3,000 tasks again and again: each export
             keeps a worker for seconds, so this shows whether anyone still answers the rest
  capacity   32 clients that never pause: the most the server answers
Rounds alternate the order of the configurations, so drift of the machine does not favour one.
--heavy N adds, at the end, N users exporting 20,000 tasks at once: the memory a heavy request takes.
"""
import argparse
import base64
import http.client
import importlib.util
import json
import os
from pathlib import Path
import random
import re
import secrets
import socket
import statistics
import struct
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
NAME, HOSTNAME = 'sizing', 'sizing.example.test'
USERS = 100


def record():
    """The synthetic system's record; its host name differs from every real one."""
    return {
        'schema': 1, 'name': NAME, 'host': 'disposable measuring machine', 'purpose': 'Synthetic: server size measurement.',
        'adopted': False, 'hostname': HOSTNAME, 'aliases': [], 'database': 'jakh_sizing', 'owner_login': 'owner@example.test',
        'db_role': 'jakh_sizing_app', 'company_name': 'Sizing Contracting LLC (test)', 'country': 'AE', 'currency': 'AED',
        'localization': 'l10n_ae', 'support_login': None, 'db_container': 'jakh-sizing-db', 'db_network': 'jakh-sizing-db-net',
        'db_subnet': '10.74.0.64/28', 'db_ip': '10.74.0.66', 'pg_volume': 'jakh-sizing-pg', 'data_volume': 'jakh-sizing-data',
        'app_network': 'jakh-private', 'app_alias': 'app-sizing', 'gateway_container': 'jakh-gateway', 'website_container': None,
        'website_enquiries': False, 'serving_config_folder': 'jakh-sizing-serving', 'pdf_network': 'jakh-sizing-pdf-net',
        'pdf_subnet': '10.77.0.0/24',
        'rehearsal': {'subnet': '10.75.0.0/24', 'db_ip': '10.75.0.66', 'port_subnet': '10.76.0.0/24', 'pdf_subnet': '10.78.0.0/24'}}


def load_tenant():
    spec = importlib.util.spec_from_file_location('jakh_tenant_for_sizing', ROOT / 'deploy/release/tenant.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.select(NAME)
    if {key: module.RECORD[key] for key in record()} != record():
        sys.exit('Refusing: the system named %s is not the synthetic one' % NAME)
    return module


# ---------------------------------------------------------------- synthetic data

SEED = r'''
import json, os, random, time
from datetime import datetime, timedelta
random.seed(20261230)
cr, notes = env.cr, {}
env = env(context=dict(env.context, tracking_disable=True, mail_create_nolog=True, mail_create_nosubscribe=True,
                       mail_notrack=True, no_reset_password=True))
WORDS = ('concrete formwork rebar lift slab column facade duct cable tray inspection delivery drawing revision '
         'snag handover testing pump crane scaffold tile gypsum paint waterproofing survey level grid').split()
def words(count):
    return ' '.join(random.choice(WORDS) for _ in range(count))
def step(name, make):
    began = time.time()
    made = make()
    env.flush_all()
    cr.commit()
    notes[name] = [len(made) if made is not None else 0, round(time.time() - began, 1)]
    return made
company = env.ref('base.main_company')
wanted = ('base.group_user', 'base.group_partner_manager', 'project.group_project_manager', 'purchase.group_purchase_manager',
          'sales_team.group_sale_manager', 'stock.group_stock_manager', 'jakh_core.group_manager')
groups = [group.id for group in (env.ref(name, raise_if_not_found=False) for name in wanted) if group]
users = step('users', lambda: env['res.users'].create([{
    'name': 'Load user %03d' % n, 'login': 'load-%03d@example.test' % n, 'email': 'load-%03d@example.test' % n,
    'password': os.environ['SIZING_PASSWORD'], 'company_id': company.id, 'company_ids': [(6, 0, company.ids)],
    'group_ids': [(6, 0, groups)]} for n in range(int(os.environ['SIZING_USERS']))]))
partners = step('partners', lambda: env['res.partner'].create([{
    'name': '%s Trading %d' % (words(2).title(), n), 'is_company': True, 'email': 'supplier-%d@example.test' % n} for n in range(2000)]))
products = step('products', lambda: env['product.product'].create([{
    'name': '%s %d' % (words(3).title(), n), 'type': 'consu', 'list_price': random.randint(10, 900)} for n in range(300)]))
stages = step('stages', lambda: env['project.task.type'].create([{'name': name, 'sequence': n} for n, name in enumerate(
    ('Planned', 'Started', 'Inspection', 'Snagging', 'Closed'))]))
projects = step('projects', lambda: env['project.project'].create([{
    'name': 'Tower %d %s' % (n, words(1)), 'partner_id': random.choice(partners).id, 'user_id': random.choice(users).id,
    'type_ids': [(6, 0, stages.ids)]} for n in range(40)]))
today = datetime(2026, 12, 30)
tasks = step('tasks', lambda: env['project.task'].create([{
    'name': words(5), 'project_id': random.choice(projects).id, 'stage_id': random.choice(stages).id,
    'user_ids': [(6, 0, random.sample(users.ids, 2))], 'description': '<p>%s</p>' % words(80),
    'date_deadline': today + timedelta(days=random.randint(-200, 200))} for n in range(2000)]))
orders = step('orders', lambda: env['purchase.order'].create([{
    'partner_id': random.choice(partners).id, 'order_line': [(0, 0, {
        'product_id': product.id, 'name': product.name, 'product_qty': random.randint(1, 60), 'price_unit': random.randint(5, 800)})
        for product in random.sample(list(products), 6)]} for n in range(400)]))
comment = env.ref('mail.mt_comment').id
step('messages', lambda: env['mail.message'].create([{
    'model': 'project.task', 'res_id': task.id, 'message_type': 'comment', 'subtype_id': comment, 'body': '<p>%s</p>' % words(30),
    'author_id': random.choice(users).partner_id.id} for task in tasks for _ in range(4)]))

def multiply(table, copies, moved=None):
    """Every row of the table again, `copies` times, as new ids; `moved` columns point at the copied parent rows."""
    began, moved = time.time(), moved or {}
    cr.execute('select max(id) from "%s"' % table)
    stride = cr.fetchone()[0]
    cr.execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = %s "
               "and is_generated = 'NEVER' order by ordinal_position", [table])
    columns = [row[0] for row in cr.fetchall()]
    values = ['t.id + k * %d' % stride if name == 'id' else 't."%s" + k * %d' % (name, moved[name]) if name in moved else 't."%s"' % name
              for name in columns]
    cr.execute('insert into "%s" (%s) select %s from "%s" t, generate_series(1, %d) k' % (
        table, ', '.join('"%s"' % name for name in columns), ', '.join(values), table, copies))
    cr.execute("select setval(pg_get_serial_sequence(%s, 'id'), (select max(id) from \"" + table + '"))', ['"%s"' % table])
    cr.commit()
    notes['multiplied ' + table] = [copies, round(time.time() - began, 1)]
    return stride
stride = multiply('project_task', 99)
cr.execute("delete from mail_message where model = 'project.task' and res_id not in %s", [tuple(tasks.ids)])
multiply('mail_message', 99, {'res_id': stride})
stride = multiply('purchase_order', 99)
multiply('purchase_order_line', 99, {'order_id': stride})
cr.execute('select pg_database_size(current_database())')
notes['database_gb'] = round(cr.fetchone()[0] / 1e9, 2)
notes['groups'] = len(groups)
cr.commit()
print('TENANT_RESULT ' + json.dumps(notes))
'''


def stage_seed(_args):
    tenant = load_tenant()
    password = secrets.token_urlsafe(18)
    path = tenant.ROOT / 'secrets' / 'load-users'
    path.write_text(password)
    os.chmod(path, 0o400)
    image = json.loads((tenant.ROOT / 'launcher-facts.private.json').read_text())['candidate_image_id']
    result = tenant.image_run(image, '-B', '-m', 'jakh_erp', 'shell', '-c', tenant.release.CONTROL + '/clone.conf', '-d',
                              tenant.RECORD['database'], '--no-http', timeout=3000, input=SEED.encode(),
                              mounts=('-e', 'SIZING_PASSWORD=' + password, '-e', 'SIZING_USERS=%d' % USERS))
    text = ((result.stdout or b'') + (result.stderr or b'')).decode(errors='replace').replace(password, '[password]')
    lines = [line for line in text.splitlines() if line.startswith('TENANT_RESULT ')]
    if result.returncode or not lines:
        sys.exit('The synthetic data was not written:\n' + '\n'.join(text.splitlines()[-30:]))
    tenant.db_sql('vacuum analyze')
    print(lines[-1][len('TENANT_RESULT '):])


# ---------------------------------------------------------------- the web client's calls

class Failed(Exception):
    pass


class Client:
    """One signed-in user of the ERP, straight to its HTTP port as the gateway reaches it."""

    def __init__(self, address, login=None, password=None, database=None):
        self.address, self.session = address, ''
        if login:
            answer = self.rpc('/web/session/authenticate', {'db': database, 'login': login, 'password': password})
            if not answer['result'].get('uid'):
                raise Failed('%s could not sign in' % login)
            self.uid = answer['result']['uid']

    def http(self, method, path, body=None):
        connection = http.client.HTTPConnection(self.address, 8069, timeout=300)
        try:
            headers = {'Host': HOSTNAME, 'Cookie': 'session_id=' + self.session}
            if body is not None:
                headers['Content-Type'] = 'application/json'
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            data = response.read()
            for key, value in response.getheaders():
                found = re.match(r'session_id=([^;]+)', value) if key.lower() == 'set-cookie' else None
                if found:
                    self.session = found.group(1)
            if response.status != 200:
                raise Failed('HTTP %d from %s' % (response.status, path.split('?')[0]))
            return data
        finally:
            connection.close()

    def raw(self, path, params):
        data = self.http('POST', path, json.dumps({'jsonrpc': '2.0', 'method': 'call', 'id': 1, 'params': params}))
        if b'"error"' in data[:120]:
            error = json.loads(data)['error'].get('data') or {}
            raise Failed('%s: %s' % (error.get('name'), str(error.get('message'))[:200]))
        return data

    def rpc(self, path, params):
        return json.loads(self.raw(path, params))

    def call(self, model, method, *args, **kwargs):
        return self.raw('/web/dataset/call_kw/%s.%s' % (model, method),
                        {'model': model, 'method': method, 'args': list(args), 'kwargs': kwargs})


NAMED = {'fields': {'display_name': {}}}
TASK_LIST = {'name': {}, 'project_id': NAMED, 'user_ids': NAMED, 'stage_id': NAMED, 'date_deadline': {}, 'priority': {}}
TASK_FORM = {**TASK_LIST, 'description': {}, 'partner_id': NAMED, 'tag_ids': NAMED, 'child_ids': {'fields': TASK_LIST, 'limit': 40}}
ORDER_LIST = {'name': {}, 'partner_id': NAMED, 'date_order': {}, 'amount_total': {}, 'state': {}, 'user_id': NAMED}
ORDER_LINE = {'name': {}, 'product_id': NAMED, 'product_qty': {}, 'price_unit': {}, 'price_subtotal': {}}
ORDER_FORM = {**ORDER_LIST, 'amount_untaxed': {}, 'order_line': {'fields': ORDER_LINE, 'limit': 40}}
MESSAGE = {'body': {}, 'author_id': NAMED, 'date': {}, 'message_type': {}}
WORDS = ('formwork', 'rebar', 'facade', 'crane', 'inspection', 'waterproofing', 'handover')


def home(client, pick, _ids):
    client.call('jakh.dashboard', 'get_data', project_offsets={}, project_limit=20, period=False, role_family=False)


def task_list(client, pick, ids):
    client.call('project.task', 'web_search_read', domain=[['project_id', '=', pick.choice(ids['projects'])]], specification=TASK_LIST,
                limit=80, count_limit=10001)


def task_groups(client, pick, ids):
    client.call('project.task', 'web_read_group', domain=[['project_id', '=', pick.choice(ids['projects'])]],
                groupby=['stage_id'], aggregates=['__count'])


def task_form(client, pick, ids):
    task = pick.choice(ids['tasks'])
    client.call('project.task', 'web_read', [task], specification=TASK_FORM)
    client.call('mail.message', 'web_search_read', domain=[['model', '=', 'project.task'], ['res_id', '=', task]],
                specification=MESSAGE, limit=30)


def task_save(client, pick, ids):
    task = pick.choice(ids['tasks'])
    client.call('project.task', 'web_save', [task], vals={'priority': pick.choice('01')}, specification=TASK_FORM)
    client.call('project.task', 'message_post', [task], body='Checked on site', message_type='comment', subtype_xmlid='mail.mt_comment')


def search(client, pick, _ids):
    client.call('project.task', 'web_search_read', domain=[['name', 'ilike', pick.choice(WORDS)]], specification=TASK_LIST,
                limit=80, count_limit=10001)


def order_list(client, pick, _ids):
    client.call('purchase.order', 'web_search_read', domain=[], specification=ORDER_LIST, limit=80, offset=pick.randrange(0, 4000, 80),
                count_limit=10001)


def order_totals(client, pick, ids):
    client.call('purchase.order', 'web_read_group', domain=[['partner_id', 'in', pick.sample(ids['partners'], 200)]],
                groupby=['partner_id'], aggregates=['amount_total:sum', '__count'], limit=80)


def order_form(client, pick, ids):
    client.call('purchase.order', 'web_read', [pick.choice(ids['orders'])], specification=ORDER_FORM)


def order_new(client, pick, ids):
    lines = [[0, 0, {'product_id': product, 'name': 'Load line', 'product_qty': 3, 'price_unit': 25}]
             for product in pick.sample(ids['products'], 5)]
    client.call('purchase.order', 'web_save', [], vals={'partner_id': pick.choice(ids['partners']), 'order_line': lines},
                specification=ORDER_FORM)


# How often each is chosen: mostly reading, about one in six a save.
ACTIONS = ((home, 1), (task_list, 4), (task_groups, 2), (task_form, 6), (search, 2), (order_list, 3), (order_totals, 1),
           (order_form, 3), (task_save, 3), (order_new, 1))


# ---------------------------------------------------------------- load

PHASES = ('pace', 'exports', 'capacity')


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else None


def drive(clients, ids, threads, seconds, think, seed, warm=5):
    """`threads` users for `seconds`, after `warm` seconds that do not count."""
    begin = time.monotonic() + warm
    end, times, failures, lock = begin + seconds, [], {}, threading.Lock()
    functions, weights = zip(*ACTIONS)

    def user(number):
        pick, client = random.Random(seed * 1000 + number), clients[number % len(clients)]
        if think:
            time.sleep(pick.random() * min(think, warm))
        while time.monotonic() < end:
            action, began = pick.choices(functions, weights)[0], time.monotonic()
            try:
                action(client, pick, ids)
            except (Failed, OSError, http.client.HTTPException) as error:
                with lock:
                    name = '%s: %s' % (action.__name__, str(error)[:160])
                    failures[name] = failures.get(name, 0) + 1
            finished = time.monotonic()
            if began >= begin and finished <= end + 30:
                with lock:
                    times.append((action.__name__, finished - began, finished <= end))
            if think:
                time.sleep(min(pick.expovariate(1 / think), max(0, end - time.monotonic())))
    workers = [threading.Thread(target=user, args=(number,), daemon=True) for number in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    all_times = [value for _name, value, _inside in times]
    return {'actions_per_s': round(sum(inside for _n, _v, inside in times) / seconds, 1), 'p50_ms': round(1000 * percentile(all_times, 0.5)),
            'p95_ms': round(1000 * percentile(all_times, 0.95)), 'actions': len(all_times), 'failures': failures,
            'p95_by_action_ms': {function.__name__: round(1000 * (percentile([v for n, v, _i in times if n == function.__name__], 0.95) or 0))
                                 for function in functions}}


def notifications(address, clients):
    """One open notification connection per user, all opened at once as after a restart."""
    open_ones, lock = [], threading.Lock()

    def connect(client):
        try:
            channel = socket.create_connection((address, 8072), timeout=60)
            channel.sendall(('GET /websocket HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n'
                             'Sec-WebSocket-Version: 13\r\nOrigin: http://%s\r\nCookie: session_id=%s\r\n\r\n' % (
                                 HOSTNAME, base64.b64encode(os.urandom(16)).decode(), HOSTNAME, client.session)).encode())
            if b' 101 ' in channel.recv(4096).split(b'\r\n', 1)[0]:
                message, mask = json.dumps({'event_name': 'subscribe', 'data': {'channels': [], 'last': 0}}).encode(), os.urandom(4)
                channel.sendall(struct.pack('!BB', 0x81, 0x80 | len(message)) + mask
                                + bytes(byte ^ mask[n % 4] for n, byte in enumerate(message)))
                with lock:
                    open_ones.append(channel)
        except OSError:
            pass
    threads = [threading.Thread(target=connect, args=(client,), daemon=True) for client in clients]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return open_ones


def print_report(client, project):
    """The governed construction report as PDF."""
    report = json.loads(client.call('jakh.construction.report', 'create', [{'project_id': project}]))['result']
    data = client.http('GET', '/report/pdf/jakh_operations.report_construction_control/%s' % (
        report[0] if isinstance(report, list) else report))
    if not data.startswith(b'%PDF-'):
        raise Failed('no PDF came back')


EXPORTED = ['id', 'name', 'project_id/name', 'stage_id/name', 'user_ids/name', 'date_deadline', 'description', 'priority']


def export(client, rows):
    client.call('project.task', 'export_data', rows, EXPORTED)


class Again(threading.Thread):
    """One user doing the same slow thing again and again."""

    def __init__(self, pause, action, *given):
        super().__init__(daemon=True)
        self.pause, self.action, self.given, self.stopped, self.times, self.failed = pause, action, given, threading.Event(), [], ''

    def run(self):
        while not self.stopped.is_set():
            began = time.monotonic()
            try:
                self.action(*self.given)
                self.times.append(time.monotonic() - began)
            except (Failed, OSError, http.client.HTTPException) as error:
                self.failed = str(error)[:200]
            self.stopped.wait(self.pause)


def during(users, load):
    """load() while these users go on; what it returned."""
    for user in users:
        user.start()
    result = load()
    for user in users:
        user.stopped.set()
    for user in users:
        user.join()
    return result


# ---------------------------------------------------------------- what the server uses

class Usage(threading.Thread):
    """Once a second: CPU by container, memory, and PostgreSQL's connections (one open psql session)."""

    CONNECTIONS = ("select count(*), count(*) filter (where state = 'active'), coalesce(max(per_process), 0) from (select state, "
                   "count(*) over (partition by application_name) per_process from pg_stat_activity where backend_type = 'client backend' "
                   "and pid <> pg_backend_pid()) s;\n")

    def __init__(self, tenant, containers):
        super().__init__(daemon=True)
        self.stopped, self.folders, self.connections = threading.Event(), {}, [0, 0, 0]
        for label, name in containers.items():
            pid = tenant.release.inspect(name)['State']['Pid']
            self.folders[label] = Path('/sys/fs/cgroup') / Path('/proc/%d/cgroup' % pid).read_text().split('::', 1)[1].strip().lstrip('/')
        self.psql = subprocess.Popen(['docker', 'exec', '-i', containers['db'], 'psql', '-U', tenant.PG_ADMIN, '-d', 'postgres', '-At'],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.available, self.anon, self.process_mb, self.virtual_mb = [], {label: 0 for label in self.folders}, 0, 0
        self.tenant, self.began, self.cpu = tenant, time.monotonic(), self.cpu_seconds()

    def cpu_seconds(self):
        return {label: int(dict(line.split() for line in (folder / 'cpu.stat').read_text().splitlines())['usage_usec']) / 1e6
                for label, folder in self.folders.items()}

    def processes(self):
        """(resident, shared-aware, virtual) MB of every ERP process."""
        found = []
        for pid in (self.folders['app'] / 'cgroup.procs').read_text().split():
            try:
                rollup = dict(line.split(':', 1) for line in Path('/proc/%s/smaps_rollup' % pid).read_text().splitlines()[1:])
                status = dict(line.split(':', 1) for line in Path('/proc/%s/status' % pid).read_text().splitlines() if ':' in line)
                found.append([int(rollup['Rss'].split()[0]) // 1024, int(rollup['Pss'].split()[0]) // 1024, int(status['VmSize'].split()[0]) // 1024])
            except (OSError, KeyError):
                continue   # the process ended meanwhile
        return found

    def run(self):
        while not self.stopped.wait(1):
            self.available.append(self.tenant.memory_kib('MemAvailable') / 1024 ** 2)
            for label, folder in self.folders.items():
                stat = dict(line.split() for line in (folder / 'memory.stat').read_text().splitlines())
                self.anon[label] = max(self.anon[label], int(stat['anon']) + int(stat['shmem']))
            self.psql.stdin.write(self.CONNECTIONS)
            seen = [int(value) for value in self.psql.stdout.readline().split('|')]
            self.connections = [max(pair) for pair in zip(self.connections, seen)]

    def finish(self):
        self.stopped.set()
        self.join()
        self.psql.stdin.close()
        self.psql.wait()
        seconds, now, processes = time.monotonic() - self.began, self.cpu_seconds(), self.processes()
        return {'cpus_used': {label: round((now[label] - self.cpu[label]) / seconds, 2) for label in now},
                'memory_mb': {label: round(value / 1024 ** 2) for label, value in self.anon.items()},
                'server_available_gb_min': round(min(self.available), 1) if self.available else None,
                'connections_max': self.connections[0], 'connections_active_max': self.connections[1],
                'connections_one_process_max': self.connections[2], 'erp_processes': len(processes),
                'erp_process_rss_mb_max': max(row[0] for row in processes), 'erp_process_pss_mb': sorted(row[1] for row in processes),
                'erp_process_virtual_mb_max': max(row[2] for row in processes)}


# ---------------------------------------------------------------- a configuration

def settings_of(tenant, name):
    rows = {'%dx%d' % (row['cpus'], row['memory_gib']): row for row in tenant.server_size.SIZES}
    if name != 'default' and name not in rows:
        sys.exit('Settings are "default" or one of: %s' % ', '.join(rows))
    return rows.get(name)


def free_launcher(tenant):
    """This system's launcher and facts with any worker count allowed: the measurement tries counts the reviewed one refuses."""
    launcher, facts = tenant.ROOT / 'sizing-launcher.py', tenant.ROOT / 'sizing-facts.private.json'
    text, changed = re.subn(r'(?m)^WORKER_CHOICES=.*$', 'WORKER_CHOICES=tuple(range(0,17))', (tenant.ROOT / tenant.LAUNCHER.name).read_text())
    if changed != 1:
        sys.exit('The launcher has no single WORKER_CHOICES line')
    launcher.unlink(missing_ok=True)
    launcher.write_text(text)
    os.chmod(launcher, 0o444)
    values = json.loads((tenant.ROOT / 'launcher-facts.private.json').read_text())
    tenant.release.write_private_facts(facts, dict(values, launcher_sha256=tenant.release.file_sha(launcher)))
    return launcher, facts, values['candidate_image_id']


def start(tenant, workers, size, launcher, facts, image):
    """The database and the ERP again, with this configuration; returns the ERP's address."""
    app, db = tenant.app_name(), tenant.RECORD['db_container']
    tenant.run('docker', 'rm', '-f', app, check=False)
    pg = tenant.release.inspect(db)['Image']
    tenant.run('docker', 'stop', '--time', '120', db)
    tenant.run('docker', 'rm', db)
    tenant.run(*tenant.database_args(pg, size))
    tenant.database_ready()
    release = tenant.release
    release.run_app(app, image, release.DB_NET, release.DATA_VOLUME, facts, launcher, extra_networks=[release.PRIVATE_NET, release.PDF_NET],
                    aliases=[release.APP_ALIAS, None], pdf=True, workers=workers)
    if not tenant.login_answers(app):
        sys.exit('The ERP did not answer; its log ends:\n' + tenant.out('docker', 'logs', '--tail', '30', app))
    address = release.inspect(app)['NetworkSettings']['Networks'][release.PRIVATE_NET]['IPAddress']
    if not release.websocket_accepted(lambda: release.evented_port_status(app)):
        sys.exit('The notifications port did not answer')
    return address


def sample_ids(tenant):
    def ids(query):
        return [int(value) for value in tenant.db_sql(query).split()]
    # A task without a project is somebody's private to-do, which nobody else may open.
    return {'tasks': ids('select id from project_task where project_id is not null order by md5(id::text) limit 3000'),
            'orders': ids('select id from purchase_order order by md5(id::text) limit 3000'),
            'projects': ids('select project_id from project_task where project_id is not null group by 1 order by 1'),
            'partners': ids("select id from res_partner where email like 'supplier-%' order by 1"),
            'products': ids('select p.id from product_product p join product_template t on t.id = p.product_tmpl_id '
                            "where t.type = 'consu' and t.purchase_ok order by 1 desc limit 250")}


def sign_in(tenant, address):
    password = (tenant.ROOT / 'secrets' / 'load-users').read_text()
    clients = [Client(address, 'load-%03d@example.test' % number, password, tenant.RECORD['database']) for number in range(USERS)]
    owner = Client(address, tenant.RECORD['owner_login'], (tenant.ROOT / 'secrets' / 'owner').read_text().strip(), tenant.RECORD['database'])
    return clients, owner


def cache(tenant):
    hit, read, temporary = (int(value) for value in tenant.db_sql(
        'select blks_hit, blks_read, temp_bytes from pg_stat_database where datname = current_database()').split('|'))
    return hit, read, temporary


def measure(tenant, address, clients, owner, ids, args, seed):
    containers = {'app': tenant.app_name(), 'db': tenant.RECORD['db_container'], 'pdf': tenant.pdf_name()}
    for client in (*clients, owner):
        client.address = address
    drive(clients, ids, 16, 8, 0, seed, warm=0)   # fill the caches a running server has
    result, before = {}, cache(tenant)
    channels = []

    def used(load):
        usage = Usage(tenant, containers)
        usage.start()
        channels.extend(notifications(address, clients[:args.users]) if not channels else [])
        return {**load(), **usage.finish()}

    def pace():
        return drive(clients, ids, args.users, args.seconds, args.think, seed)
    printer = Again(3, print_report, owner, ids['projects'][0])
    result['pace'] = used(lambda: during([printer], pace))
    result['pace'].update(notification_connections=len(channels), pdfs=len(printer.times), pdf_failed=printer.failed,
                          pdf_median_s=round(statistics.median(printer.times), 1) if printer.times else None)
    exporters = [Again(0, export, client, ids['tasks']) for client in clients[-args.exporting:]]
    result['exports'] = used(lambda: during(exporters, pace))
    times = [value for exporter in exporters for value in exporter.times]
    result['exports'].update(exports=len(times), export_median_s=round(statistics.median(times), 1) if times else None,
                             export_failed=next((exporter.failed for exporter in exporters if exporter.failed), ''))
    result['capacity'] = used(lambda: drive(clients, ids, 32, args.seconds * 2 // 3, 0, seed + 1, warm=3))
    for channel in channels:
        channel.close()
    after = cache(tenant)
    read = [new - old for new, old in zip(after, before)]
    result['shared_buffers_hit'] = round(read[0] / max(1, read[0] + read[1]), 4)
    result['temporary_files_mb'] = round(read[2] / 1e6)
    return result


def heavy(tenant, address, clients, ids, count):
    """`count` users exporting 20,000 tasks each at the same moment."""
    containers = {'app': tenant.app_name(), 'db': tenant.RECORD['db_container'], 'pdf': tenant.pdf_name()}
    rows = [int(value) for value in tenant.db_sql('select id from project_task where project_id is not null order by id limit 20000').split()]
    failures, times = [], []

    def one(client):
        began = time.monotonic()
        try:
            export(client, rows)
            times.append(round(time.monotonic() - began, 1))
        except (Failed, OSError, http.client.HTTPException) as error:
            failures.append(str(error)[:200])
    usage = Usage(tenant, containers)
    peak, running = [0, 0], True

    def watch():
        while running:
            for row in usage.processes():
                peak[0], peak[1] = max(peak[0], row[0]), max(peak[1], row[2])
            time.sleep(1)
    usage.start()
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    threads = [threading.Thread(target=one, args=(client,), daemon=True) for client in clients[:count]]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    running = False
    watcher.join()
    return {'exports': count, 'seconds': times, 'failures': failures, 'process_rss_mb_peak': peak[0], 'process_virtual_mb_peak': peak[1],
            **usage.finish()}


def connected(address, client):
    channels = notifications(address, [client])
    if not channels:
        raise Failed('the notification connection was refused')
    channels[0].close()


def probe(client, ids):
    """Each kind of action once, alone: which ones work, and how long each takes on a quiet server."""
    pick, alone, broken = random.Random(1), {}, {}
    for action, _weight in ACTIONS:
        taken = []
        try:
            for _ in range(6):
                began = time.monotonic()
                action(client, pick, ids)
                taken.append(time.monotonic() - began)
            alone[action.__name__] = round(1000 * statistics.median(taken))
        except (Failed, OSError, http.client.HTTPException) as error:
            broken[action.__name__] = str(error)[:300]
    return alone, broken


def stage_run(args):
    tenant = load_tenant()
    wanted = []
    for text in args.configurations:
        workers, _, name = text.partition(':')
        wanted.append((text, int(workers), settings_of(tenant, name)))
    launcher, facts, image = free_launcher(tenant)
    address = start(tenant, wanted[0][1], wanted[0][2], launcher, facts, image)
    clients, owner = sign_in(tenant, address)
    ids = sample_ids(tenant)
    alone, broken = probe(clients[0], ids)
    for name, check in (('print', lambda: print_report(owner, ids['projects'][0])), ('notifications', lambda: connected(address, clients[0])),
                        ('export', lambda: export(clients[0], ids['tasks'][:20]))):
        try:
            check()
        except (Failed, OSError, http.client.HTTPException) as error:
            broken[name] = str(error)[:300]
    if broken:
        sys.exit('These actions do not work, so the load would not be the intended one: ' + json.dumps(broken, indent=1))
    result = {'cpus': os.cpu_count(), 'memory_total_gb': round(tenant.memory_kib('MemTotal') / 1024 ** 2, 1), 'users': args.users,
              'think_s': args.think, 'seconds': args.seconds, 'alone_ms': alone, 'rounds': []}
    for number in range(args.rounds):
        for text, workers, size in (wanted if number % 2 == 0 else wanted[::-1]):
            address = start(tenant, workers, size, launcher, facts, image)
            row = {'configuration': text, 'round': number + 1, **measure(tenant, address, clients, owner, ids, args, 100 + number)}
            result['rounds'].append(row)
            print(json.dumps({'configuration': text, 'round': number + 1,
                              **{phase: {key: row[phase][key] for key in ('actions_per_s', 'p50_ms', 'p95_ms', 'failures')}
                                 for phase in PHASES}}), flush=True)
    if args.heavy:
        text, workers, size = wanted[-1]
        address = start(tenant, workers, size, launcher, facts, image)
        for client in clients:
            client.address = address
        result['heavy'] = {'configuration': text, **heavy(tenant, address, clients, ids, args.heavy)}
    Path(args.output).write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps({key: result[key] for key in ('cpus', 'memory_total_gb', 'users', 'think_s', 'seconds', 'alone_ms')}))
    for row in result['rounds']:
        print('%s round %d %s' % (row['configuration'], row['round'], json.dumps(details(row))))
    print(json.dumps(result.get('heavy')))
    print(table(result))


def details(row):
    """What one round used, short enough for a log."""
    keys = {'cpus_used': 'cpu', 'memory_mb': 'mb', 'server_available_gb_min': 'free_gb', 'connections_max': 'connections',
            'connections_one_process_max': 'one_process', 'erp_process_rss_mb_max': 'process_mb'}
    extra = {'pace': ('notification_connections', 'pdfs', 'pdf_median_s', 'pdf_failed'),
             'exports': ('exports', 'export_median_s', 'export_failed'), 'capacity': ()}
    return {**{phase: {**{short: row[phase][key] for key, short in keys.items()}, **{key: row[phase][key] for key in extra[phase]}}
               for phase in PHASES},
            'shared_buffers_hit': row['shared_buffers_hit'], 'temporary_files_mb': row['temporary_files_mb']}


def table(result):
    """The rounds of each configuration as one line of medians."""
    lines = ['| Workers:settings | Actions/s at pace | p50 / p95 ms at pace | p50 / p95 ms with exports | Actions/s at capacity | '
             'p95 ms at capacity | ERP / database MB | Connections | Failures |', '|---|---|---|---|---|---|---|---|---|']
    names = list(dict.fromkeys(row['configuration'] for row in result['rounds']))
    for name in names:
        rows = [row for row in result['rounds'] if row['configuration'] == name]

        def middle(phase, *keys):
            values = []
            for row in rows:
                value = row[phase]
                for key in keys:
                    value = value[key]
                values.append(value)
            return round(statistics.median(values), 1)
        failures = sum(sum(row[phase]['failures'].values()) for row in rows for phase in PHASES)
        lines.append('| %s | %s | %s / %s | %s / %s | %s | %s | %s / %s | %s | %d |' % (
            name, middle('pace', 'actions_per_s'), middle('pace', 'p50_ms'), middle('pace', 'p95_ms'), middle('exports', 'p50_ms'),
            middle('exports', 'p95_ms'), middle('capacity', 'actions_per_s'),
            middle('capacity', 'p95_ms'), middle('capacity', 'memory_mb', 'app'), middle('capacity', 'memory_mb', 'db'),
            max(max(row[phase]['connections_max'] for phase in PHASES) for row in rows), failures))
    return '\n'.join(lines)


def stage_record(_args):
    path = ROOT / 'deploy/tenants' / (NAME + '.json')
    path.write_text(json.dumps(record(), indent=1) + '\n')
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    stages = parser.add_subparsers(dest='stage', required=True)
    stages.add_parser('record').set_defaults(run=stage_record)
    stages.add_parser('seed').set_defaults(run=stage_seed)
    run = stages.add_parser('run')
    run.set_defaults(run=stage_run)
    run.add_argument('--configurations', nargs='+', required=True, metavar='WORKERS:SETTINGS')
    run.add_argument('--users', type=int, default=USERS)
    run.add_argument('--think', type=float, default=10)
    run.add_argument('--seconds', type=int, default=45)
    run.add_argument('--rounds', type=int, default=2)
    run.add_argument('--exporting', type=int, default=3)
    run.add_argument('--heavy', type=int, default=0)
    run.add_argument('--output', required=True)
    args = parser.parse_args()
    args.run(args)


if __name__ == '__main__':
    main()
