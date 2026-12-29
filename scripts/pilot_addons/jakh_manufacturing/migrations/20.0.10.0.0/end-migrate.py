"""Earlier versions kept approved engineering changes only as a log on the batch. Give each one its place in
the revision history, with what was recorded at the time. Who submitted and approved the earlier drawing was
not recorded, so those names stay empty. Such changes were possible only before any unit was built."""
from odoo import SUPERUSER_ID, Command, api, fields


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for batch in env['jakh.fabrication.release'].search([('revisions', '=', False)], order='id'):
        rows = []
        for entry in batch.change_log or []:
            order = env['mrp.production'].browse(entry.get('order') or []).exists()
            if not entry.get('approved') or not order.bom_id:
                continue
            signature = entry.get('revision') or []
            drawing = env['jakh.document.revision'].browse(
                signature[1] if len(signature) > 1 and isinstance(signature[1], int) else []).exists()
            rows.append(dict(
                release_id=batch.id, bom_id=order.bom_id.id, revision_id=drawing.id,
                drawing=signature[0] if signature and isinstance(signature[0], str) else False, signature=signature,
                quantity=0, planned=order.product_qty, reason=entry.get('reason'),
                ended_on=fields.Datetime.to_datetime(entry.get('when')),
                requested_by=env['res.users'].browse(entry.get('requester') or []).exists().id,
                decided_by=env['res.users'].browse(entry.get('decided_by') or []).exists().id,
                order_ids=[Command.set(order.ids)]))
        env['jakh.fabrication.revision'].with_company(batch.company_id)._append(rows)
