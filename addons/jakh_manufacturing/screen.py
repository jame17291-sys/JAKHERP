"""The workshop screen: large buttons for the people at the machines (29 December 2026).

It adds no rights and no shortcuts. Every button is the operation's own step, with all its checks, and everything on the screen is
read with the operator's own access.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.addons.jakh_operations.models.procurement import refuse_read_only
from odoo.tools.misc import format_datetime
from .labels import read_code

OPEN = ('ready', 'progress', 'blocked')
ANSWERS = {'yes_no': 'answer', 'record': 'text'}


class WorkshopScreen(models.AbstractModel):
    _name = 'jakh.workshop.screen'
    _description = 'Workshop screen'

    @api.model
    def _centres(self):
        return self.env['mrp.workcenter'].search([('company_id', 'in', (False, self.env.company.id))])

    @api.model
    def _operations(self, centre):
        """What this work centre has open now: running first, then the planned work in its order, then work without a time."""
        found = self.env['mrp.workorder'].search([
            ('workcenter_id', '=', centre.id), ('state', 'in', OPEN), ('production_id.state', 'in', ('confirmed', 'progress', 'to_close')),
            ('company_id', '=', self.env.company.id)], order='date_start, id', limit=60)
        rank = {'progress': 0, 'ready': 1, 'blocked': 2}
        return found.sorted(lambda work: (rank[work.state], not work.leave_id, work.date_start or fields.Datetime.now(), work.id))

    @api.model
    def get_work(self, centre_id=False):
        """Everything the screen shows for one work centre."""
        centres = self._centres()
        centre = centres.filtered(lambda row: row.id == centre_id) or centres[:1]
        stopped = self.env['jakh.fabrication.stoppage'].search([('workcenter_id', '=', centre.id), ('ended_on', '=', False)], limit=1) if centre else None
        works = self._operations(centre) if centre else self.env['mrp.workorder']
        return {
            'centres': [{'id': row.id, 'name': row.display_name} for row in centres],
            'centre': {'id': centre.id, 'name': centre.display_name} if centre else False,
            'stopped': {'reason': stopped.loss_id.name, 'note': stopped.note,
                        'until': self._time(stopped.expected_end)} if stopped else False,
            'reasons': [{'id': row.id, 'name': row.name} for row in self.env['mrp.workcenter.productivity.loss'].search([
                ('manual', '=', True), ('loss_type', 'in', ('availability', 'quality'))])],
            'work': [self._work(row) for row in works],
        }

    @api.model
    def _time(self, value):
        return format_datetime(self.env, value, dt_format='d MMM, HH:mm') if value else ''

    @api.model
    def _work(self, work):
        order = work.production_id
        mine = bool(work.time_ids.filtered(lambda time: not time.date_end and time.user_id == self.env.user))
        product, uom = order.product_id, order.uom_id
        return {
            'id': work.id, 'name': work.name, 'order': order.name, 'product': product.display_name, 'uom': uom.name,
            'quantity': work.qty_producing or work.qty_remaining or order.product_qty, 'state': work.state, 'mine': mine,
            'people': len(work.time_ids.filtered(lambda time: not time.date_end).user_id),
            'minutes': round(work.duration), 'expected': round(work.duration_expected),
            'planned': self._time(work.date_start) if work.leave_id else '', 'lots': ', '.join(order.lot_producing_ids.mapped('name')),
            'project': work.sudo().production_id._quality_project().display_name or '',
        }

    @api.model
    def get_details(self, work_id):
        """One operation: its tool, its instructions, its cutting plan and its quality check."""
        work = self._find(work_id)
        order = work.sudo().production_id
        batch = order._fabrication_releases()[:1]
        tools = self.env['jakh.fabrication.tool'].search([
            ('state', '=', 'ready'), ('company_id', '=', order.company_id.id), '|', ('product_ids', '=', False), ('product_ids', 'in', order.product_id.ids)])
        plans = self.env['jakh.fabrication.cutting'].search([('release_id', '=', batch.id), ('state', '=', 'released')]) if batch else []
        return dict(self._work(work), **{
            'instructions': work.operation_id.jakh_instructions or '',
            'mark': batch.mark or '', 'drawing': batch.drawing or '',
            'needs_tool': work.needs_tool, 'tool': {'id': work.tool_id.id, 'name': work.tool_id.display_name} if work.tool_id else False,
            'tools': [{'id': tool.id, 'name': tool.display_name, 'warning': self._tool_warning(tool)} for tool in tools],
            'plans': [{'id': plan.id, 'name': plan.display_name, 'drawing': str(plan.drawing or '')} for plan in plans],
            'components': [{'name': move.product_id.display_name, 'quantity': move.product_uom_qty, 'uom': move.uom_id.name,
                            'ready': move.state in ('assigned', 'done')} for move in order.move_raw_ids if move.state != 'cancel'],
            'check': self._check(work),
        })

    @api.model
    def _tool_warning(self, tool):
        if tool.occupied:
            return _('Holds a unit that cures')
        return _('Service is due') if tool.due else ''

    @api.model
    def _check(self, work):
        state = work.quality_state
        check = self.env['jakh.quality.check'].search([('workorder_id', '=', work.id)], order='id desc', limit=1)
        if state == 'none' or not check:
            return {'state': state, 'id': False}
        open_check = check.state == 'waiting'
        own = open_check and self._may_check(check)
        return {
            'state': state, 'id': check.id, 'name': check.name, 'open': open_check, 'mine': own, 'again': bool(check.previous_id),
            'earlier': check.previous_id.note or '', 'instructions': check.point_id.instructions or '', 'photo': check.point_id.photo_required,
            'photos': len(check.evidence_ids),
            'causes': [{'key': key, 'name': name} for key, name in check._fields['cause']._description_selection(self.env)] if own else [],
            'lines': [{
                'id': line.id, 'name': line.name, 'kind': line.kind, 'limits': line.limits, 'required': line.required, 'outcome': line.outcome,
                'value': line.value if line.measured else '', 'answer': line.answer or '', 'text': line.text or '', 'needs_gauge': line.gauge_required,
                'gauge': line.gauge_id.id or 0} for line in check.line_ids],
            'gauges': [{'id': gauge.id, 'name': gauge.display_name} for gauge in self.env['jakh.quality.gauge'].search([
                ('company_id', '=', check.company_id.id)])] if own else [],
        }

    @api.model
    def _may_check(self, check):
        try:
            check._require_inspector()
        except UserError:  # AccessError is one of them.
            return False
        return not (check._separate_person() and check.received_by == self.env.user)

    @api.model
    def _find(self, work_id):
        work = self.env['mrp.workorder'].browse(work_id).exists()
        if not work:
            raise UserError(_('This operation no longer exists. Refresh the screen.'))
        work.check_access('read')
        return work

    @api.model
    def run_step(self, work_id, step, tool_id=False):
        """Start, pause or finish one operation."""
        refuse_read_only(self.env)
        work = self._find(work_id)
        if work.state in ('done', 'cancel'):
            raise UserError(_('This operation is closed already. Refresh the screen.'))
        if tool_id and work.tool_id.id != tool_id and step in ('start', 'finish'):
            work.tool_id = tool_id
        if step == 'start':
            work.button_start()
        elif step == 'pause':
            work.button_pending()
        elif step == 'finish':
            work.button_finish()
        else:
            raise UserError(_('Choose start, pause or finish.'))
        return self.get_work(work.workcenter_id.id)

    @api.model
    def save_check(self, check_id, answers, verdict, values=None):
        """Answer the check of an operation and record its result."""
        refuse_read_only(self.env)
        check = self.env['jakh.quality.check'].browse(check_id).exists()
        check.check_access('read')
        if not check.workorder_id or verdict not in ('pass', 'fail'):
            raise UserError(_('This check no longer exists. Refresh the screen.'))
        values = {key: value for key, value in (values or {}).items() if key in ('cause', 'note', 'correction') and value}
        for line in check.line_ids:
            given = answers.get(str(line.id)) or {}
            entry = {}
            if line.kind in ANSWERS:
                if given.get('value'):
                    entry[ANSWERS[line.kind]] = given['value']
            elif given.get('value') not in ('', None, False):
                try:
                    entry.update(value=float(str(given['value']).replace(',', '.')), measured=True)
                except ValueError:
                    raise UserError(_('Enter a number for %s.', line.name)) from None
            if given.get('gauge'):
                entry['gauge_id'] = int(given['gauge'])
            if entry:
                line.write(entry)
        if values:
            check.write(values)
        if verdict == 'fail':
            check.action_reject_all()
        elif check.rejected_quantity:
            check.rejected_quantity = 0
        check.action_complete()
        return self.get_details(check.workorder_id.id)

    @api.model
    def report_stop(self, centre_id, reason_id, note, hours):
        """The machine stopped. Planning and the production manager see it at once."""
        self.env['jakh.fabrication.stoppage'].create({
            'workcenter_id': centre_id, 'loss_id': reason_id, 'note': note,
            'expected_end': fields.Datetime.add(fields.Datetime.now(), hours=max(0.1, float(hours or 1)))})
        return self.get_work(centre_id)

    @api.model
    def confirm_cut(self, plan_id, work_id):
        self.env['jakh.fabrication.cutting'].browse(plan_id).action_cut()
        return self.get_details(work_id)

    @api.model
    def read_label(self, text):
        """What a scanned label means on this screen."""
        record = read_code(self.env, text)
        if not record:
            # A plain number also works: a production order or a lot.
            word = (text or '').strip()
            record = word and (self.env['mrp.production'].search([('name', '=ilike', word)], limit=1)
                               or self.env['mrp.production'].search([('lot_producing_ids.name', '=', word)], limit=1)
                               or self.env['jakh.fabrication.tool'].search([('code', '=ilike', word)], limit=1))
            if not record:
                raise UserError(_('This label is not known here, or you may not open it.'))
        if record._name == 'mrp.workcenter':
            return {'centre': record.id}
        if record._name == 'jakh.fabrication.tool':
            return {'tool': record.id, 'name': record.display_name}
        if record._name == 'mrp.workorder':
            work = record
        else:
            order = record
            if record._name == 'stock.lot':
                order = self.env['mrp.production'].search([('lot_producing_ids', 'in', record.ids)], limit=1)
            elif record._name != 'mrp.production':
                raise UserError(_('Scan an operation, an order, a unit, a mould or a work centre.'))
            work = order.workorder_ids.filtered(lambda row: row.state in OPEN).sorted(lambda row: (row.sequence, row.id))[:1]
        if not work or work.state not in OPEN:
            raise UserError(_('No open operation belongs to this label.'))
        return {'centre': work.workcenter_id.id, 'work': work.id}
