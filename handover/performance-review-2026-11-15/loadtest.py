"""Modest local load test of the synthetic JAKH target (never production).

Each virtual user signs in with its own session, then repeats a read-only
scenario: web client bootstrap, menus, dashboard, reports hub, two lists, a
search panel and a form read. Reports latency percentiles per request kind and
throughput for each concurrency level.
"""
import argparse
import json
import re
import statistics
import threading
import time
from collections import defaultdict

import requests

parser = argparse.ArgumentParser()
parser.add_argument('--base', default='http://127.0.0.1:9860')
parser.add_argument('--login-file', required=True)
parser.add_argument('--password-file', required=True)
parser.add_argument('--levels', default='1,2,4,8')
parser.add_argument('--seconds', type=int, default=30)
parser.add_argument('--out', required=True)
args = parser.parse_args()
LOGIN = open(args.login_file).read().strip()
PASSWORD = open(args.password_file).read().strip()


def sign_in():
    session = requests.Session()
    page = session.get(args.base + '/web/login', timeout=60)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
    response = session.post(args.base + '/web/login', data={'csrf_token': token, 'login': LOGIN, 'password': PASSWORD,
                                                            'redirect': '/odoo'}, timeout=120, allow_redirects=False)
    if response.status_code not in (302, 303) or 'session_id' not in session.cookies:
        raise RuntimeError('Sign-in failed: %s' % response.status_code)
    return session


def call(session, model, method, args_=(), **kwargs):
    kwargs.setdefault('context', {'lang': 'en_US'})
    response = session.post('%s/web/dataset/call_kw/%s/%s' % (args.base, model, method), json={
        'jsonrpc': '2.0', 'method': 'call', 'id': 1,
        'params': {'model': model, 'method': method, 'args': list(args_), 'kwargs': kwargs}}, timeout=240)
    body = response.json()
    if response.status_code != 200 or body.get('error'):
        raise RuntimeError('%s.%s failed: %s' % (model, method, (body.get('error') or {}).get('message')))
    return body['result']


def scenario(session):
    project_ids = []

    def projects():
        result = call(session, 'project.project', 'web_search_read', specification={
            'display_name': {}, 'partner_id': {'fields': {'display_name': {}}}, 'user_id': {'fields': {'display_name': {}}},
            'date_start': {}, 'date': {}}, domain=[], limit=80)
        project_ids[:] = [row['id'] for row in result['records']]

    steps = [
        ('home_html', lambda: session.get(args.base + '/odoo', timeout=240).raise_for_status()),
        ('load_menus', lambda: session.get(args.base + '/web/webclient/load_menus', timeout=240).raise_for_status()),
        ('dashboard_get_data', lambda: call(session, 'jakh.dashboard', 'get_data')),
        ('report_catalogue', lambda: call(session, 'jakh.report.catalogue', 'get_catalogue')),
        ('project_list', projects),
        ('purchase_request_list', lambda: call(session, 'jakh.purchase.request', 'web_search_read', specification={
            'display_name': {}, 'project_id': {'fields': {'display_name': {}}}, 'state': {}, 'required_date': {}},
            domain=[], limit=80)),
        ('search_panel', lambda: call(session, 'jakh.purchase.request', 'search_panel_select_range', ['project_id'],
                                      enable_counters=True, search_domain=[])),
        ('project_form_read', lambda: project_ids and call(session, 'project.project', 'web_read', [project_ids[:1]], specification={
            'display_name': {}, 'partner_id': {'fields': {'display_name': {}}}, 'description': {}, 'tag_ids': {'fields': {'display_name': {}}}})),
    ]
    return steps


def run_level(users, seconds):
    sessions = [sign_in() for _ in range(users)]
    for session in sessions:  # warm each session/registry once, unmeasured
        for _name, step in scenario(session):
            step()
    samples = defaultdict(list)
    errors = defaultdict(int)
    lock = threading.Lock()
    deadline = time.monotonic() + seconds

    def worker(session):
        steps = scenario(session)
        while time.monotonic() < deadline:
            for name, step in steps:
                started = time.perf_counter()
                try:
                    step()
                    elapsed = (time.perf_counter() - started) * 1000
                    with lock:
                        samples[name].append(elapsed)
                except Exception as error:  # count and continue; never retry silently
                    with lock:
                        errors[name] += 1
                        errors['_last'] = str(error)[:200]

    threads = [threading.Thread(target=worker, args=(session,)) for session in sessions]
    started = time.monotonic()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    wall = time.monotonic() - started
    total = sum(len(values) for values in samples.values())

    def pct(values, q):
        values = sorted(values)
        return round(values[min(len(values) - 1, int(round(q * (len(values) - 1))))], 1)

    return {
        'users': users, 'seconds': round(wall, 1), 'requests': total, 'requests_per_second': round(total / wall, 2),
        'scenarios_per_minute': round(min(len(v) for v in samples.values()) / wall * 60, 1) if samples else 0,
        'errors': dict(errors),
        'latency_ms': {name: {'n': len(values), 'p50': round(statistics.median(values), 1), 'p95': pct(values, 0.95),
                              'max': round(max(values), 1)} for name, values in samples.items()},
    }


results = []
for level in [int(value) for value in args.levels.split(',')]:
    row = run_level(level, args.seconds)
    results.append(row)
    print(json.dumps({'users': row['users'], 'rps': row['requests_per_second'], 'errors': row['errors'],
                      'p50_dashboard': row['latency_ms'].get('dashboard_get_data', {}).get('p50'),
                      'p95_dashboard': row['latency_ms'].get('dashboard_get_data', {}).get('p95')}), flush=True)
with open(args.out, 'w') as stream:
    json.dump({'base': args.base, 'note': 'local synthetic nm1 target, 2 prefork workers; not production capacity',
               'levels': results}, stream, indent=2)
