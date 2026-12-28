"""Odoo shell probe. Commits synthetic reservations in a disposable local clone only."""
from odoo import api, tools
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from psycopg2.errors import SerializationFailure
import time
import os
from pathlib import Path

socket = Path(os.environ['PGHOST']).resolve()
if (not __debug__ or env.cr.dbname != 'mfg_contention' or socket.parent != Path('/private/tmp')
        or not socket.name.startswith('jakh-mfg.') or not (socket / 'SYNTHETIC_ACCEPTANCE').is_file()):
    raise RuntimeError('Only run on a fresh local synthetic contention clone.')
env.cr.execute("SELECT inet_server_addr()")
if env.cr.fetchone() != (None,) or tools.config['db_host'] != str(socket):
    raise RuntimeError('Unexpected server')
release=env['jakh.fabrication.release'].search([])
release.ensure_one()
assert release.state=='work' and release.mark=='AL-10' and release.project_id.name=='Panel pilot'
mo=release.production_id
raw=mo.move_raw_ids.filtered(lambda m:m.product_uom_qty==20)
raw.ensure_one()
profile=raw.product_id
stock=mo.location_src_id
lot=env['stock.lot'].create(dict(name='CONTEST',product_id=profile.id))
second=env['stock.move'].create(dict(product_id=profile.id,product_uom_qty=20,uom_id=profile.uom_id.id,
    location_id=stock.id,location_dest_id=raw.location_dest_id.id))
second._action_confirm(merge=False)
assert not raw.quantity and not second.quantity
env['stock.quant']._update_available_quantity(profile,stock,16,lot_id=lot)
ids=(raw.id,second.id)
uid=release.approved_by.id
registry=env.registry
env.cr.commit()
gate=Barrier(2,timeout=20)
def assign(i):
    for attempt in range(4):
        try:
            with registry.cursor() as cr:
                e=api.Environment(cr,uid,{'lang':['en_US','ar_001'][i]})
                move=e['stock.move'].browse(ids[i])
                if not attempt:
                    assert not move.quantity
                    gate.wait()
                move._action_assign()
                cr.commit()
                return attempt
        except SerializationFailure:
            continue
    raise AssertionError('No successful retry')
start=time.monotonic()
with ThreadPoolExecutor(max_workers=2) as pool:
    attempts=list(pool.map(assign,[0,1]))
env.cr.rollback()
env.invalidate_all()
def totals():
    moves=env['stock.move'].browse(list(ids))
    balances=env['stock.quant'].search([('lot_id','=',lot.id),('location_id','=',stock.id)])
    return sum(moves.mapped('quantity')),sum(balances.mapped('reserved_quantity')),sum(balances.mapped('quantity'))
print('RESERVATION',attempts,totals(),round(time.monotonic()-start,3))
assert totals()==(16,16,16)
second._do_unreserve()
raw._action_assign()
raw._action_assign()
assert raw.quantity==16 and raw.product_uom_qty-raw.quantity==4 and totals()==(16,16,16)
print('SHORTAGE',raw.product_uom_qty-raw.quantity)
env.cr.commit()
