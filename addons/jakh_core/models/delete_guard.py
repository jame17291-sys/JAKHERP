"""Only the ERP administrator deletes (R44; the owner's rule of 18 November 2026).

The owner: "users do not have the right to delete an activity, or notes, or attachments, or email history, or
anything else, except admin of the ERP of course".

The ERP administrator is Settings (``base.group_system``); JAKH's Platform Owner implies it. Construction Director
does not. The superuser and ``sudo()`` code are the engine, not a person.

Refused to every other internal or portal user, whatever the screen or interface:

- deleting what they asked to delete: ``unlink()`` called by their own request (Delete in a list, form, kanban card or
  calendar; an RPC, JSON-2 or external API call; a controller; a public method or wizard whose name says delete or
  unlink, such as the meeting and stage delete wizards) or by a one2many/many2many command in their own saved values;
- editing or deleting a posted message, log note or email (the chatter deletes a message by emptying it): a
  correction is a new note;
- deleting attachments (the chatter's and the attachment box's "x"); uploading stays allowed and a file still
  pending in the composer can be removed before it is posted;
- cancelling an activity (its Delete button, deleting it or archiving it directly). Mark done, which archives it
  and posts the done message inside ``_action_done``, rescheduling and editing stay allowed.

Never refused, so the engine keeps working:

- deletes the engine makes as part of another operation: any model method that is not a delete action (Mark done,
  unfollow, unreserve, reset to draft, recomputes, crons, mail and bus clean-ups), ORM-internal clean-ups and
  cascades, server actions, and ``sudo()``/superuser code (the nightly demo reset, release tooling);
- transient wizards and the technical records of ``TECHNICAL``/``TECHNICAL_PREFIXES``;
- lines removed from a document that is still a draft (``Base._jakh_draft_lines``).

Who asked is read from the calling frames (``origin``): the first caller outside the method's own override chain
decides. Only frames are read; nothing in the request or context can switch the rule off.
"""
import re
import sys

from odoo import SUPERUSER_ID, api, models
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.models import BaseModel

# Records that belong to one person or to the engine. Their own access rules already keep each person to theirs.
TECHNICAL = frozenset({
    'auth.passkey.key', 'auth_totp.device', 'bus.bus', 'bus.presence', 'calendar.recurrence',
    'discuss.channel.member', 'discuss.channel.rtc.session', 'mail.canned.response', 'mail.followers', 'mail.guest',
    'mail.message.reaction', 'mail.message.translation', 'mail.presence', 'mail.push', 'mail.push.device',
    'mail.scheduled.message', 'project.task.recurrence', 'res.device', 'res.device.log', 'res.users.apikeys',
    'res.users.log', 'res.users.settings', 'res.users.settings.embedded.action', 'res.users.settings.volumes',
})
# Technical families: saved filters and exports, defaults, views and the other configuration of the engine.
TECHNICAL_PREFIXES = ('ir.', 'base.', 'bus.', 'res.users.settings')
# History is never a removable line, even when it hangs from a draft document; ir.attachment is never technical.
HISTORY = frozenset({'ir.attachment', 'mail.activity', 'mail.mail', 'mail.message', 'mail.notification',
                     'mail.tracking.value'})
MESSAGES = HISTORY - {'ir.attachment', 'mail.activity'}
# A parent document is a draft in these states. A model can declare its own with ``_jakh_draft_states``.
DEFAULT_DRAFT_STATES = ('draft',)
DRAFT_STATES = {
    # Quotations and requests for quotation stay drafts until confirmed, also once sent ("Quotation Sent").
    'sale.order': ('draft', 'sent'),
    'purchase.order': ('draft', 'sent'),
}
# What a posted message is made of: the text, its files, recipients and where and by whom it was posted.
MESSAGE_CONTENT = frozenset({'attachment_ids', 'author_guest_id', 'author_id', 'body', 'date', 'email_from',
                             'is_internal', 'message_type', 'model', 'parent_id', 'partner_ids', 'record_name',
                             'res_id', 'subject', 'subtype_id', 'tracking_value_ids'})

# What to do instead of deleting, derived from the model (Base._jakh_delete_advice): cancel and/or archive when the
# model has that step, the quantity for the lines of a transfer, otherwise ask an administrator.
CANCEL_ACTIONS = ('action_cancel', 'button_cancel', 'action_void', 'action_jakh_cancel')
QUANTITY_LINES = frozenset({'stock.move', 'stock.move.line'})
CANCEL, ARCHIVE, CANCEL_ARCHIVE, QUANTITY, ADMINISTRATOR = 'cancel', 'archive', 'cancel_archive', 'quantity', 'administrator'

USER, ENGINE = 'user', 'engine'
_DELETE_WORDS = re.compile('unlink|delete')
# Methods through which a saved one2many/many2many command reaches the deleted (or edited) lines.
_SAVES = frozenset({'create', 'web_save', 'web_save_multi', 'write'})
# ORM short-hands that only forward to the method (archiving an activity is a write).
_FORWARDERS = {
    'unlink': frozenset(),
    'write': frozenset({'__set__', '__setitem__', 'action_archive', 'action_unarchive', 'toggle_active'}),
}
_WEB_CALLS = ('/web/dataset/call_kw', '/web/dataset/call_button')
_SERVER_ACTIONS = ('ir.actions.server(', 'base.automation(')


def trusted(env):
    """The ERP administrator, the superuser and ``sudo()`` code."""
    return env.su or env.uid == SUPERUSER_ID or env.user._is_system()


def guarded(model):
    """Whether a person other than the administrator is refused deleting records of ``model``."""
    name = model._name
    if model._transient or model._abstract or name in TECHNICAL:
        return False
    return name in HISTORY or not name.startswith(TECHNICAL_PREFIXES)


def is_document(model):
    """A record with its own chatter is a document, never a line of another one."""
    return 'message_ids' in model._fields


def line_parents(model):
    """``(many2one, draft states)`` of each parent document a record of ``model`` is a line of.

    A line is a record of a one2many of another model, the parent, which has a selection field ``state`` with a
    draft value: the many2one of the line that the parent's one2many uses as its inverse. Self-references (a parent
    task, a parent WBS) are not lines, and neither is a record with its own chatter: that is a document of its own
    (a contract under its order, a certificate under its contract). Computed once per model class.
    """
    cls = type(model)
    cached = cls.__dict__.get('_jakh_line_parents_cache')
    if cached is not None:
        return cached
    parents = []
    if model._name not in HISTORY and not model._transient and not is_document(model):
        registry = model.env.registry
        for fname, field in model._fields.items():
            if field.type != 'many2one' or not field.store or field.comodel_name == model._name:
                continue
            parent = registry.get(field.comodel_name)
            state = parent._fields.get('state') if parent is not None and not parent._transient else None
            if state is None or state.type != 'selection':
                continue
            if not any(other.type == 'one2many' and other.comodel_name == model._name and other.inverse_name == fname
                       for other in parent._fields.values()):
                continue
            wanted = getattr(parent, '_jakh_draft_states', None) or DRAFT_STATES.get(parent._name, DEFAULT_DRAFT_STATES)
            values = set(state.get_values(model.env))
            drafts = tuple(value for value in wanted if value in values)
            if drafts:
                parents.append((fname, drafts))
    parents = tuple(parents)
    setattr(cls, '_jakh_line_parents_cache', parents)
    return parents


def line_containers(model):
    """Many2ones of ``model`` to a parent without any ``state`` whose one2many holds these records: nested lines.

    A milestone of a contract item is a line of the item, itself a line of the contract: removable while the
    contract is a draft. Only one level is followed (a line of a line of a draft document).
    """
    cls = type(model)
    cached = cls.__dict__.get('_jakh_line_containers_cache')
    if cached is not None:
        return cached
    containers = []
    if model._name not in HISTORY and not model._transient and not is_document(model):
        registry = model.env.registry
        for fname, field in model._fields.items():
            if field.type != 'many2one' or not field.store or field.comodel_name == model._name:
                continue
            parent = registry.get(field.comodel_name)
            if parent is None or parent._transient or parent._abstract or 'state' in parent._fields:
                continue
            if any(other.type == 'one2many' and other.comodel_name == model._name and other.inverse_name == fname
                   for other in parent._fields.values()):
                containers.append(fname)
    containers = tuple(containers)
    setattr(cls, '_jakh_line_containers_cache', containers)
    return containers


def line_capable(model):
    """Whether records of ``model`` can be lines of a draft document (their Delete stays in the document's form)."""
    if model._name in HISTORY:
        return False
    if line_parents(model) or getattr(model, '_jakh_draft_line_capable', False):
        return True
    return any(line_parents(model.env[model._fields[fname].comodel_name]) for fname in line_containers(model))


def delete_action(name):
    """A public method whose name says it deletes: ``web_unlink`` (the web client's Delete) and delete wizards."""
    return name != 'unlink' and not name.startswith('_') and bool(_DELETE_WORDS.search(name))


def _frame_records(frame):
    try:
        owner = frame.f_locals.get('self')
    except Exception:  # noqa: BLE001 - a frame that cannot show its locals is no model method
        return None
    return owner if isinstance(owner, BaseModel) else None


def _orm_part(frame):
    """The ORM module a frame runs in ('models', 'fields', 'fields_relational' …), or None outside the ORM."""
    root, _sep, rest = (frame.f_globals.get('__name__') or '').partition('.')
    if root in ('odoo', 'jakh_erp') and (rest == 'orm' or rest.startswith('orm.')):
        return rest[4:] or 'orm'
    return None


def _sandbox_wrapper(frame):
    """The sandbox's own call wrappers (server action code calls methods through them)."""
    root, _sep, rest = (frame.f_globals.get('__name__') or '').partition('.')
    return root in ('odoo', 'jakh_erp') and rest.startswith('tools.safe_eval')


def origin(records, method):
    """USER when the person's own request deletes (``unlink``) or edits (``write``) ``records``, else ENGINE.

    Called from the hook itself: the frame two levels up is the hook's caller. The method's own override chain and
    the ORM short-hands that forward to it are skipped; then the first caller decides:

    - a model method that is not a delete action (any operation, compute, cron) or the ORM itself: ENGINE;
    - a controller, the RPC dispatcher, a script or a test: USER, also through delete actions they called
      (``web_unlink``, the web client's Delete; a delete wizard; ``activity_unlink``), which are climbed past;
    - the ORM's one2many/many2many command processing: the person's request when they sent the command themselves
      (``_command_origin``), climbing past the parent's save chain first.
    """
    frame = sys._getframe(2)
    forwarders = _FORWARDERS[method]
    while frame is not None:
        owner = _frame_records(frame)
        code = frame.f_code.co_name
        if (owner is not None and owner._name == records._name and (code == method or code in forwarders)) or (
                code in forwarders and _orm_part(frame)):
            frame = frame.f_back
            continue
        break
    command = False
    while frame is not None:
        part = _orm_part(frame)
        code = frame.f_code
        if part == 'fields_relational':
            command = True
        elif part is not None:
            if not command:
                return ENGINE  # cascades, recomputes, flushes and the ORM's own clean-ups
        elif '<locals>' not in code.co_qualname and not _sandbox_wrapper(frame):
            # (lambdas, generators, decorator and sandbox wrappers are climbed past: their caller decides)
            owner = _frame_records(frame)
            if owner is None:
                if code.co_filename.startswith(_SERVER_ACTIONS):
                    return ENGINE
                break  # the RPC dispatcher, a controller, a script or a test
            # A delete action (web_unlink, the web client's Delete; a delete wizard; activity_unlink) is the person's
            # when they called it themselves: keep climbing, an operation calling it is still the engine's.
            if not (command and code.co_name in _SAVES) and not delete_action(code.co_name):
                return ENGINE  # an operation of the engine (mark done, reset to draft, a compute, a cron …)
        frame = frame.f_back
    return _command_origin(records, method) if command else USER


def _command_origin(records, method):
    """For a one2many/many2many command: USER when the person's own saved values asked for it.

    The web client's saves are read from the request as the person sent them (the engine may add commands of its
    own while saving, such as a meeting's attendees, and may change the values it received). Any other caller sent
    the command itself.
    """
    requested = _requested(records.env, method)
    if requested is None:
        return USER
    ids = requested.get(records._name, set())
    return USER if ids is None or set(records.ids) & ids else ENGINE


def _requested(env, method):
    """``{model: ids or None (= all)}`` the current web-client save asks to delete (``unlink``) or update (``write``)
    through one2many/many2many commands, or None when the request is not a web-client call."""
    try:
        current = request._get_current_object()
        if not current.httprequest.path.startswith(_WEB_CALLS):
            return None
        params = current.get_json_data().get('params') or {}
    except Exception:  # noqa: BLE001 - no request (tests, scripts, crons) or no JSON body
        return None
    model, called = params.get('model'), params.get('method')
    args, kwargs = params.get('args') or [], params.get('kwargs') or {}
    if called in ('write', 'web_save'):
        values = [args[1] if len(args) > 1 else kwargs.get('vals')]
    elif called == 'web_save_multi':
        values = args[1] if len(args) > 1 else kwargs.get('vals_list')
    elif called == 'create':
        values = args[0] if args else kwargs.get('vals_list')
    else:
        return {}
    values = values if isinstance(values, list) else [values]
    found = {}
    for vals in values:
        _collect(env, model, vals, method, found, 0)
    return found


def _collect(env, model_name, vals, method, found, depth):
    model = env.registry.get(model_name) if isinstance(model_name, str) else None
    if model is None or not isinstance(vals, dict) or depth > 8:
        return
    for fname, commands in vals.items():
        field = model._fields.get(fname)
        if field is None or field.type not in ('one2many', 'many2many') or not isinstance(commands, list):
            continue
        for command in commands:
            if not isinstance(command, list) or not command:
                continue
            operation = command[0]
            if (method == 'unlink' and operation in (2, 3)) or (method == 'write' and operation == 1):
                ids = found.setdefault(field.comodel_name, set())
                if ids is not None and len(command) > 1:
                    ids.add(command[1])
            elif method == 'unlink' and operation in (5, 6):
                found[field.comodel_name] = None
            if operation in (0, 1) and len(command) > 2:
                _collect(env, field.comodel_name, command[2], method, found, depth + 1)


def _parents_draft(line):
    """Every parent document of ``line`` that is set is in a draft state."""
    return all(line[fname].state in drafts for fname, drafts in line_parents(line) if line[fname])


def _lines_of_drafts(lines):
    """Ids of ``lines`` with at least one parent document set and every set parent document in draft."""
    parents = line_parents(lines)
    return [line.id for line in lines if any(line[fname] for fname, _drafts in parents) and _parents_draft(line)]


def refusal(records):
    """What to do instead, in the person's language."""
    _ = records.env._
    if records._name == 'mail.activity':
        return _("An activity can't be deleted or cancelled. Mark it done with a note on what happened, or "
                 "reschedule it; only an administrator can delete it.")
    if records._name in MESSAGES:
        return _("Messages, notes and email history are kept and can't be deleted. Post a new note to correct or "
                 "add information, or ask an administrator.")
    if records._name == 'ir.attachment':
        return _("Attachments are kept and can't be deleted. Upload the corrected file as a new attachment, or ask "
                 "an administrator.")
    advice = records._jakh_delete_advice()
    # sudo: the name of the record the person is deleting and the state of its document, for this message only.
    record = records[:1].sudo()
    for fname, drafts in line_parents(records):
        document = record[fname]
        if document and document.state not in drafts:
            if advice == QUANTITY:
                return _("“%(document)s” is no longer a draft, so its lines can't be removed. Set the quantity to 0, "
                         "or ask an administrator.", document=document.display_name)
            return _("“%(document)s” is no longer a draft, so its lines can't be removed. Record a "
                     "correction instead, or ask an administrator.", document=document.display_name)
    if advice == QUANTITY:
        return _("Transfer lines can't be removed. Set the quantity to 0, or ask an administrator.")
    name = record.display_name or records._description
    if advice == CANCEL_ARCHIVE:
        return _("“%(record)s” can't be deleted: records are kept as history. Cancel or archive it, or ask an "
                 "administrator.", record=name)
    if advice == CANCEL:
        return _("“%(record)s” can't be deleted: records are kept as history. Cancel it, or ask an "
                 "administrator.", record=name)
    if advice == ARCHIVE:
        return _("“%(record)s” can't be deleted: records are kept as history. Archive it, or ask an "
                 "administrator.", record=name)
    return _("“%(record)s” can't be deleted: records are kept as history. Ask an administrator to remove "
             "it.", record=name)


def edit_refusal(env):
    return env._("A posted message or note can't be changed. Post a new note with the correction, or ask an "
                 "administrator.")


def refuse_user_delete(records):
    """Refuse the person's own delete of ``records`` unless the rule allows it (see the module docstring)."""
    if records and guarded(records) and not trusted(records.env) and origin(records, 'unlink') == USER:
        records._jakh_refuse_delete()


class Base(models.AbstractModel):
    _inherit = 'base'

    def unlink(self):
        refuse_user_delete(self)
        return super().unlink()

    def _jakh_line_parents(self):
        """``(many2one, draft states)`` of the documents a record of this model is a line of (see line_parents)."""
        return line_parents(self)

    def _jakh_delete_advice(self):
        """What the person does instead of deleting: CANCEL, ARCHIVE, CANCEL_ARCHIVE, QUANTITY or ADMINISTRATOR.

        Derived from the model: a cancel action (CANCEL_ACTIONS) and/or an active field; the lines of a transfer
        are set to 0 instead. A model may refine it for some of its records (jakh_resources: depreciation entries).
        """
        if self._name in QUANTITY_LINES:
            return QUANTITY
        cancel = any(callable(getattr(type(self), action, None)) for action in CANCEL_ACTIONS)
        archive = bool(self._active_name)
        if cancel and archive:
            return CANCEL_ARCHIVE
        return CANCEL if cancel else ARCHIVE if archive else ADMINISTRATOR

    def _jakh_refuse_delete(self):
        refused = self - self._jakh_draft_lines()
        if refused:
            raise AccessError(refusal(refused))

    def _jakh_draft_lines(self):
        """The records of ``self`` that are lines of documents still in draft: their editors may remove them.

        Every parent document of the line that has a draft state must be in it (a draft receipt's move that belongs
        to a confirmed purchase order is not removable). Models without such a parent have no draft lines; a model
        may add its own rule (timesheets do, in jakh_resources).
        """
        parents = line_parents(self)
        containers = [fname for fname in line_containers(self) if line_parents(self.env[self._fields[fname].comodel_name])]
        if not (parents or containers) or not self:
            return self.browse()
        # sudo: only the state of the parent documents is read, to tell a draft from a submitted document.
        lines = self.sudo()
        # A nested line's holder must itself be a line of a draft document (one level only).
        draft_holders = {fname: set(_lines_of_drafts(lines.mapped(fname))) for fname in containers}
        removable = []
        for line in lines:
            documents = [fname for fname, _drafts in parents if line[fname]]
            holders = [fname for fname in containers if line[fname]]
            if (documents or holders) and _parents_draft(line) and all(line[fname].id in draft_holders[fname] for fname in holders):
                removable.append(line.id)
        return self.browse(removable)


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _message_update_content(self, message, /, **kwargs):
        # strict=False is the engine's own update (a rating, a removed attachment marking its message edited).
        if kwargs.get('strict', True) and not trusted(self.env):
            raise AccessError(edit_refusal(self.env))
        return super()._message_update_content(message, **kwargs)


class MailMessage(models.Model):
    _inherit = 'mail.message'

    def unlink(self):
        # Before the engine's own access check, so the person reads what to do instead.
        refuse_user_delete(self)
        return super().unlink()

    def write(self, vals):
        if self and MESSAGE_CONTENT.intersection(vals) and not trusted(self.env) and origin(self, 'write') == USER:
            raise AccessError(edit_refusal(self.env))
        return super().write(vals)


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def unlink(self):
        refuse_user_delete(self)
        return super().unlink()

    def action_archive(self):
        # Before the engine reads which activities are active, so the person reads what to do instead.
        if self and not trusted(self.env) and origin(self, 'write') == USER:
            raise AccessError(refusal(self))
        return super().action_archive()

    def write(self, vals):
        # Archiving an activity yourself is cancelling it; Mark done archives it inside _action_done.
        if self and 'active' in vals and not vals['active'] and not trusted(self.env) and origin(self, 'write') == USER:
            raise AccessError(refusal(self))
        return super().write(vals)


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def unlink(self):
        # Before the engine's own access check; the JAKH document rules (loaded later) still speak first.
        refuse_user_delete(self)
        return super().unlink()


class IrUiView(models.Model):
    _inherit = 'ir.ui.view'

    def _postprocess_access_rights(self, tree):
        """Hide Delete from users who may not delete: views and kanban columns, and delete buttons.

        Embedded lists of lines (an order's lines in its form) keep their delete: the server allows it while the
        document is a draft. Applied per person after the shared view cache, like the engine's access attributes.
        """
        roots = [(node, node.get('model_access_rights')) for node in tree.xpath('//*[@model_access_rights]')
                 if node.tag != 'field']
        tree = super()._postprocess_access_rights(tree)
        if trusted(self.env):
            return tree
        models_of = {}
        for node, model_name in roots:
            if model_name not in self.env:
                continue
            model = self.env[model_name]
            models_of[node] = model
            if not guarded(model):
                continue
            embedded = any(ancestor.tag == 'field' for ancestor in node.iterancestors())
            if embedded and line_capable(model):
                continue
            node.set('delete', 'False')
            if node.tag == 'kanban':
                node.set('group_delete', 'False')
        for button in tree.xpath("//button[@type='object']"):
            name = button.get('name') or ''
            if name != 'unlink' and not delete_action(name):
                continue
            model = next((models_of[ancestor] for ancestor in button.iterancestors() if ancestor in models_of), None)
            if model is not None and (guarded(model) or (model._transient and name != 'unlink')):
                button.set('invisible', 'True')
        return tree

    @api.model
    def _jakh_delete_guard_models(self):
        """Read-only summary for acceptance and documentation: which kinds of records stay deletable."""
        return {'technical': sorted(TECHNICAL), 'technical_prefixes': list(TECHNICAL_PREFIXES),
                'history': sorted(HISTORY), 'draft_states': {**DRAFT_STATES, 'default': DEFAULT_DRAFT_STATES}}
