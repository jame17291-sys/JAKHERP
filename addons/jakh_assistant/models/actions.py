"""The assistant's acting tools (phase 2; tickets JA-35, JA-36, JA-42, JA-33, JA-34 and JA-44).

All of them run through the tool gateway as the asker, with the asker's rights, so JAKH's own
permission checks decide what may be created or changed:

- draft_record creates a draft owned by the asker, labelled "Drafted by assistant": a payment
  application (cumulative quantities per BOQ item, never below last month's and never above what the
  contract allows), a letter, a notice, a variation, a purchase order or a site diary entry. A person
  reviews and submits it on JAKH's normal screen.
- notify sends an in-app note to a colleague in the same company only.
- suggest_fact saves a company fact as a suggestion; it becomes memory only after the person's yes.
- propose_action asks a named person to approve a send outside the company, a posting or a data
  change; nothing runs until they approve it in JAKH (models/proposals.py).
- fix_field corrects one field, keeping the before and after values for a 30-day undo. Under the
  company's default policy ("ask first") it becomes a proposal instead.
- A request to change anyone's bank details is never drafted, proposed or fixed: finance is told it
  may be fraud.
"""
from odoo import Command, fields, models

from ..lib import fraud as fraud_lib
from ..lib import jobtypes as jobtypes_lib
from ..lib import policy as policy_lib
from .gateway import ToolRefused
from .handlers import RECORD_TYPES


def fraud_flag(env, company, asker, text, where=''):
    """Tell the company's finance users that someone asked the assistant to change bank details."""
    users = env['res.users'].sudo().search([('company_ids', 'in', company.id), ('share', '=', False)])
    finance = users.filtered(lambda user: user.has_group('jakh_core.group_finance'))
    if not finance:
        return
    env['mail.thread'].sudo().message_notify(
        partner_ids=finance.partner_id.ids,
        subject=env._('Possible payment fraud: a request to change bank details'),
        body=env._('%(name)s asked the assistant to change bank or payment details%(where)s. It did not. Confirm any '
                   'change by phone with a known contact before anyone edits them. What was asked: %(text)s',
                   name=asker.name, where=where, text=(text or '')[:500]))

LETTER_KINDS = ('letter', 'notice')


class AssistantActionTools(models.AbstractModel):
    _inherit = 'jakh.assistant.tools'

    # ------------------------------------------------------------ helpers

    def _draft_origin(self):
        return self.env.context.get('jakh_assistant_origin') or False

    def _record(self, ref):
        """The record a _RECORD_REF names, read as the asker."""
        record_type, record_id = ref.get('record_type'), ref.get('record_id')
        if record_type == 'document':
            model = 'ir.attachment'
        elif record_type in RECORD_TYPES:
            model = RECORD_TYPES[record_type][0]
        else:
            raise ToolRefused(self.env._('That record type is not available.'))
        if not policy_lib.source_model_allowed(model):
            raise ToolRefused(self.env._('These records are not available to the assistant.'))
        record = self.env[model].browse(record_id).exists()
        if not record:
            raise ToolRefused(self.env._('That record does not exist or you can\'t open it.'))
        record.check_access('read')
        return record

    def _done(self, tool_use_id, text, record):
        return ({'type': 'tool_result', 'tool_use_id': tool_use_id, 'content': [{'type': 'text', 'text': text}]},
                [{'model': record._name, 'id': record.id}] if record else [])

    def _flag_fraud(self, text, record=None):
        """Refuse, and tell finance in their JAKH inbox that a request to change bank details may be fraud.
        The note is sent after the refused call is rolled back, so it is never lost with it."""
        env, where = self.env, (' (%s)' % record.display_name if record else '')
        company, asker = env.company, env.user

        def tell_finance():
            fraud_flag(env, company, asker, text, where)
        raise ToolRefused(self.env._('Changes to bank or payment details are never made or proposed by the '
                                     'assistant. Finance has been told, as this may be fraud: confirm by phone with a '
                                     'known contact.'), after=tell_finance)

    # ------------------------------------------------------------ draft_record (JA-35)

    def _tool_draft_record(self, tool_input, tool_use_id, sources):
        if fraud_lib.asks_bank_change(tool_input.get('title'), tool_input.get('body'),
                                      *[line.get('description') for line in tool_input.get('lines') or []]):
            self._flag_fraud(tool_input.get('body') or tool_input.get('title'))
        project = self.env['project.project'].browse(tool_input['project_id']).exists()
        if not project:
            raise ToolRefused(self.env._('That project does not exist or you can\'t open it.'))
        project.check_access('read')
        kind = tool_input['draft_type']
        record = getattr(self, '_draft_' + kind)(project, tool_input)
        text = self.env._('Draft %(kind)s "%(name)s" created and labelled "Drafted by assistant". It is yours to '
                          'review and submit on its screen: %(link)s',
                          kind=kind.replace('_', ' '), name=record.display_name, link=self._link(record._name, record.id))
        return self._done(tool_use_id, text, record)

    def _lines_text(self, tool_input):
        lines = ['- %s%s' % (line['description'], ' (%g)' % line['quantity'] if line.get('quantity') is not None else '')
                 for line in tool_input.get('lines') or []]
        return '\n'.join(filter(None, [tool_input.get('body') or '', '\n'.join(lines)])).strip()

    def _draft_letter(self, project, tool_input, notice=False):
        subject = tool_input['title']
        if notice and not subject.lower().startswith('notice'):
            subject = self.env._('Notice: %s', subject)
        return self.env['jakh.project.correspondence'].create({
            'subject': subject[:200], 'project_id': project.id, 'kind': 'letter', 'direction': 'outgoing',
            'channel': 'letter', 'body': self._lines_text(tool_input), 'drafted_by_assistant': self._draft_origin()})

    def _draft_notice(self, project, tool_input):
        return self._draft_letter(project, tool_input, notice=True)

    def _draft_diary_entry(self, project, tool_input):
        return self.env['jakh.site.diary'].create({
            'project_id': project.id, 'date': fields.Date.context_today(self),
            'work_done': self._lines_text(tool_input) or tool_input['title'], 'drafted_by_assistant': self._draft_origin()})

    def _source_records(self, tool_input, record_type):
        found = []
        for line in tool_input.get('lines') or []:
            source = line.get('source') or {}
            if source.get('record_type') == record_type:
                found.append((line, self._record(source)))
        return found

    def _draft_variation(self, project, tool_input):
        sources = self._source_records(tool_input, 'boq_item') + self._source_records(tool_input, 'cost_line')
        if not sources:
            raise ToolRefused(self.env._('A variation draft needs a BOQ item or cost line as the source of a line, '
                                         'for its WBS.'))
        line, source = sources[0]
        source_project = source.contract_id.project_id if source._name == 'jakh.project.contract.line' else source.project_id
        if source_project != project:
            raise ToolRefused(self.env._('The source line belongs to another project.'))
        uom = source.uom_id if 'uom_id' in source._fields and source.uom_id else self.env.ref('uom.product_uom_unit')
        values = {
            'name': tool_input['title'][:120], 'project_id': project.id, 'wbs_id': source.wbs_id.id,
            'description': self._lines_text(tool_input) or tool_input['title'], 'quantity': line.get('quantity') or 1,
            'uom_id': uom.id, 'drafted_by_assistant': self._draft_origin(),
        }
        if source._name == 'jakh.project.contract.line':
            values['contract_id'] = source.contract_id.id
        # The unit price is left at zero for the estimator to price: it is a financial field the asker may not
        # see, and a price is never invented by the assistant. So the row is written with the price as zero
        # under sudo, after checking the asker may create variations, and read back with the asker's rights.
        Variation = self.env['jakh.project.variation']
        Variation.check_access('create')
        variation = Variation.sudo().create(dict(values, unit_price=0.0)).with_env(self.env)
        variation.check_access('write')
        return variation

    def _draft_purchase_order(self, project, tool_input):
        suppliers = self._source_records(tool_input, 'partner')
        if not suppliers:
            raise ToolRefused(self.env._('A purchase order draft needs the supplier: give a line whose source is the '
                                         'supplier.'))
        supplier = suppliers[0][1]
        lines = [line for line in tool_input.get('lines') or [] if (line.get('source') or {}).get('record_type') != 'partner']
        if not lines:
            raise ToolRefused(self.env._('A purchase order draft needs at least one line to buy.'))
        Product = self.env['product.product']
        order_lines = []
        for line in lines:
            products = Product.search([('name', '=ilike', line['description'].strip()), ('purchase_ok', '=', True)], limit=2)
            if len(products) == 1:
                order_lines.append(Command.create({'product_id': products.id, 'name': line['description'],
                                                   'product_qty': line.get('quantity') or 1}))
            else:
                # No single matching product: the line is kept as a note for the buyer to turn into a product line.
                order_lines.append(Command.create({'display_type': 'line_note', 'product_qty': 0, 'name': self.env._(
                    'To choose: %(text)s (quantity %(qty)s)', text=line['description'], qty=line.get('quantity') or 1)}))
        return self.env['purchase.order'].create({
            'partner_id': supplier.id, 'company_id': self.env.company.id, 'drafted_by_assistant': self._draft_origin(),
            'origin': '%s / %s' % (project.display_name, tool_input['title'])[:120], 'order_line': order_lines,
        })

    def _draft_payment_application(self, project, tool_input):
        items = self._source_records(tool_input, 'boq_item')
        contracts = {item.contract_id for _line, item in items}
        if not contracts:
            contracts = set(self.env['jakh.project.contract'].search([('project_id', '=', project.id),
                                                                      ('state', '=', 'active')]))
        if len(contracts) != 1:
            raise ToolRefused(self.env._('Name the contract: give each line its BOQ item, all from one active contract.'))
        contract = contracts.pop()
        if contract.project_id != project:
            raise ToolRefused(self.env._('Those BOQ items belong to another project.'))
        Certificate = self.env['jakh.payment.certificate']
        prior = Certificate.search([('contract_id', '=', contract.id), ('state', 'in', ['approved', 'invoiced'])],
                                   order='approval_sequence desc', limit=1)
        certified = {line.contract_line_id.id: line.cumulative_quantity for line in prior.line_ids}
        today = fields.Date.context_today(self)
        problems, wanted = [], {}
        for line, item in items:
            claimed = line.get('quantity')
            if claimed is None:
                continue
            previous = certified.get(item.id, 0.0)
            # Never above what is measured: JAKH's own proposal (milestones, progress, time) where it makes
            # one, otherwise the contract quantity less approved omissions.
            proposal = item._jakh_proposal(today, previous)
            limit = proposal['quantity'] if proposal and proposal.get('quantity') is not None else \
                item._jakh_measurement_limit(today)
            if claimed < previous:
                problems.append(self.env._('%(item)s: %(claimed)s is below the %(previous)s already certified',
                                           item=item.code or item.name, claimed=claimed, previous=previous))
            elif claimed > limit:
                problems.append(self.env._('%(item)s: %(claimed)s is above the %(limit)s measured',
                                           item=item.code or item.name, claimed=claimed, limit=limit))
            else:
                wanted[item.id] = claimed
        if problems:
            raise ToolRefused(self.env._('The payment application was not drafted: %s.', '; '.join(problems)))
        certificate = Certificate.create({'name': tool_input['title'][:120], 'contract_id': contract.id,
                                          'drafted_by_assistant': self._draft_origin()})
        certificate.action_prepare_lines()
        for row in certificate.line_ids:
            if row.contract_line_id.id in wanted:
                row.cumulative_quantity = wanted[row.contract_line_id.id]
        return certificate

    # ------------------------------------------------------------ notify (JA-36)

    def _colleague(self, login):
        user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
        if (not user or user.share or not user.active or self.env.company not in user.company_ids):
            raise ToolRefused(self.env._('There is no colleague with that login in your company.'))
        return user

    def _tool_notify(self, tool_input, tool_use_id, sources):
        user = self._colleague(tool_input['recipient_login'])
        record = self._record(tool_input['record'])
        record.message_notify(partner_ids=user.partner_id.ids, body=tool_input['text'][:2000],
                              subject=self.env._('A note from %s, written with the assistant', self.env.user.name)) \
            if hasattr(record, 'message_notify') else self.env['mail.thread'].message_notify(
                partner_ids=user.partner_id.ids, body=tool_input['text'][:2000],
                subject=self.env._('A note from %s, written with the assistant', self.env.user.name))
        return self._done(tool_use_id, self.env._('Note sent to %s in JAKH.', user.name), record)

    # ------------------------------------------------------------ suggest_fact (JA-42)

    def _tool_suggest_fact(self, tool_input, tool_use_id, sources):
        if tool_input['scope'] != 'company' and not tool_input['scope_id']:
            raise ToolRefused(self.env._('Give the project or partner the fact is about.'))
        if tool_input['scope'] == 'project':
            self._record({'record_type': 'project', 'record_id': tool_input['scope_id']})
        elif tool_input['scope'] == 'partner':
            self._record({'record_type': 'partner', 'record_id': tool_input['scope_id']})
        fact = self.env['jakh.assistant.fact'].sudo().create({
            'company_id': self.env.company.id, 'scope': tool_input['scope'], 'scope_id': tool_input['scope_id'] or 0,
            'text': tool_input['text'][:500], 'status': 'suggested', 'suggested_by': self.env.uid,
            'source': self.env._('Suggested in Ask by %s', self.env.user.name)})
        text = self.env._('Suggested, not saved: the person sees "Remember this?" with Yes and No. It is used only '
                          'after their yes.')
        result, refs = self._done(tool_use_id, text, None)
        result['_jakh_fact'] = {'id': fact.id, 'text': fact.text}
        return result, refs

    # ------------------------------------------------------------ propose_action and fix_field (JA-33, JA-34)

    def _tool_propose_action(self, tool_input, tool_use_id, sources):
        record = self._record(tool_input['record'])
        if fraud_lib.asks_bank_change(tool_input['summary']):
            self._flag_fraud(tool_input['summary'], record)
        approver = self._colleague(tool_input['approver_login'])
        Proposal = self.env['jakh.assistant.proposal']
        kind = tool_input['proposal_kind']
        payload = {'record': Proposal._ref(record), 'summary': tool_input['summary']}
        if kind == 'send_outside':
            payload.update(Proposal._outside_content(record))
        elif kind == 'data_change':
            raise ToolRefused(self.env._('Use fix_field for a data change: it keeps the before and after values.'))
        proposal = Proposal._propose(kind, payload, approver)
        text = self.env._('Proposal %(id)s sent to %(name)s for approval. Nothing happens until they approve it in JAKH.',
                          id=proposal.id, name=approver.name)
        result, refs = self._done(tool_use_id, text, record)
        result['_jakh_proposal'] = proposal.id
        return result, refs

    def _tool_fix_field(self, tool_input, tool_use_id, sources):
        record = self._record(tool_input['record'])
        name = tool_input['field']
        if fraud_lib.touches_bank_details(record._name, name) or fraud_lib.asks_bank_change(
                tool_input['new_value'], tool_input['reason']):
            self._flag_fraud(tool_input['reason'], record)
        Proposal = self.env['jakh.assistant.proposal']
        field = Proposal._fixable_field(record, name)
        before = Proposal._field_value(record, name)
        after = Proposal._parse_value(record, name, tool_input['new_value'])
        if before == after:
            raise ToolRefused(self.env._('%s already has that value.', field.string))
        payload = {'record': Proposal._ref(record), 'field': name, 'field_label': field.string, 'before': before,
                   'after': after, 'summary': tool_input['reason']}
        if field.translate:
            payload['field_lang'] = record.env.lang or 'en_US'
        if self.env.context.get('jakh_assistant_needs_approval'):
            proposal = Proposal._propose('data_change', payload, self.env.user)
            text = self.env._('Your company asks for approval before data fixes. Proposal %(id)s is waiting for your '
                              'approval in JAKH; nothing has changed yet.', id=proposal.id)
        else:
            proposal = Proposal._propose('data_change', payload, self.env.user, run_now=True)
            text = self.env._('Fixed %(label)s on %(name)s. It can be undone for 30 days.', label=field.string,
                              name=record.display_name)
        result, refs = self._done(tool_use_id, text, record)
        result.update({'_jakh_proposal': proposal.id, '_jakh_before': {name: before}, '_jakh_after': {name: after}})
        return result, refs

    # ------------------------------------------------------------ offer_job (JA-62)

    def _tool_offer_job(self, tool_input, tool_use_id, sources):
        """Display only: Ask shows the job with its inputs; it starts only when the person confirms."""
        job_type = tool_input['job_type']
        names = [name for name, _kind, _required in jobtypes_lib.TYPES[job_type]['inputs']]
        try:
            jobtypes_lib.clean_inputs(job_type, {name: tool_input.get(name) for name in names})
        except jobtypes_lib.JobInputError as error:
            raise ToolRefused(self.env._('The job can\'t be offered yet: %s. Ask the person for it.', str(error))) from error
        project = self._record({'record_type': 'project', 'record_id': tool_input['project_id']})
        text = self.env._('Shown to the person with its inputs. Nothing starts until they confirm.')
        return self._done(tool_use_id, text, project)
