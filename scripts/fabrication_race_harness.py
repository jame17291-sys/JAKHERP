"""Two people take the same decision at the same moment, on a disposable local clone ``mfg_run_race``.

Each race uses two real transactions and the web server's own retry. It commits synthetic records.
"""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, BrokenBarrierError

from odoo import api, tools
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http.retrying import retrying
from odoo.tests import TransactionCase

REFUSED = (UserError, AccessError, ValidationError)


def prepare(env, kind):
    """The tests' own fixture, kept in this disposable database instead of rolled back."""
    socket = Path(os.environ['PGHOST']).resolve()
    if (not __debug__ or not re.fullmatch('mfg_run_(race[0-9]?|load)', env.cr.dbname)
            or socket.parent not in (Path('/private/tmp'), Path('/tmp')) or not socket.name.startswith('jakh-mfg.')
            or not (socket / 'SYNTHETIC_ACCEPTANCE').is_file()):
        raise RuntimeError('Only run on the disposable local clone made for this check.')
    env.cr.execute('SELECT inet_server_addr()')
    if env.cr.fetchone() != (None,) or tools.config['db_host'] != str(socket):
        raise RuntimeError('Unexpected server')
    TransactionCase.setUpClass = classmethod(lambda cls: None)
    TransactionCase.setUp = lambda self: None
    kind.env, kind.cr = env, env.cr
    kind.setUpClass()
    case = kind('setUp')
    case.setUp()
    return case


def race(env, *steps):
    """Run each (user, function) in its own transaction, released together. Returns what each one saw."""
    env.cr.commit()
    gate, tries = Barrier(len(steps), timeout=20), [0] * len(steps)

    def attempt(index, user, action):
        with env.registry.cursor() as cr:
            own = api.Environment(cr, user.id, {'lang': ('en_US', 'ar_001')[index % 2]})

            def step():
                tries[index] += 1
                cr.execute('SELECT 1')  # The snapshot starts here, before either one writes.
                if tries[index] == 1:
                    try:
                        gate.wait()
                    except BrokenBarrierError:
                        raise AssertionError('The race did not start') from None
                return action(own)
            try:
                return 'done', retrying(step, own, close_on_commit=False)
            except REFUSED as problem:
                cr.rollback()
                return 'refused', str(problem)
    began = time.monotonic()
    with ThreadPoolExecutor(max_workers=len(steps)) as pool:
        found = list(pool.map(lambda row: attempt(row[0], *row[1]), enumerate(steps)))
    env.cr.rollback()
    env.invalidate_all()
    return found, tries, round(time.monotonic() - began, 2)


def report(name, result):
    found, tries, seconds = result
    print('RACE', name, [state for state, _value in found], 'tries', tries, seconds, 's')
    return [state for state, _value in found]


def call(model, record, method):
    key = record.id  # Read here: threads must not share this cursor.
    return lambda own: bool(getattr(own[model].browse(key), method)())
