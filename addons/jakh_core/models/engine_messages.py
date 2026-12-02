"""The engine's access refusals in the reader's language (R45, 19 November 2026).

The owner saw English refusals on Arabic screens ("Uh-oh! Looks like you have stumbled upon some top-secret records",
"Sorry, you are not allowed to access this document", the multi-company notes). The engine's own catalogue has no Arabic
for them, and the engine reads only its own catalogue (R44's field-access fix in language.py follows the same rule), so
JAKH words each of the engine's sentences from its own catalogue for other languages. The checks are the engine's,
unchanged: only the message is reworded, and in English the engine's text stays as it is, except the one note that
names the vendor ("in Odoo, not in real life!"), which no user may see.
"""
import re

from odoo import api, models
from odoo.exceptions import AccessError

# The engine's note naming the vendor, and the same note without it (English screens).
VENDOR_NOTE = "Note: this might be a multi-company issue. Switching company may help - in Odoo, not in real life!"
NEUTRAL_NOTE = "Note: this might be a multi-company issue. Switching company may help."


def engine_wording(env):
    """{the engine's sentence, word for word: the same sentence from JAKH's catalogue}. Literal calls, so the native
    extractor and the catalogue checks see every one."""
    _ = env._
    return {
        # ir.access: no permission at all on the model
        "You are not allowed to access '%(document_kind)s' (%(document_model)s) records.":
            _("You are not allowed to access '%(document_kind)s' (%(document_model)s) records."),
        "You are not allowed to modify '%(document_kind)s' (%(document_model)s) records.":
            _("You are not allowed to modify '%(document_kind)s' (%(document_model)s) records."),
        "You are not allowed to create '%(document_kind)s' (%(document_model)s) records.":
            _("You are not allowed to create '%(document_kind)s' (%(document_model)s) records."),
        "You are not allowed to delete '%(document_kind)s' (%(document_model)s) records.":
            _("You are not allowed to delete '%(document_kind)s' (%(document_model)s) records."),
        "This operation is allowed for the following groups:\n%(groups_list)s":
            _("This operation is allowed for the following groups:\n%(groups_list)s"),
        "No group currently allows this operation.": _("No group currently allows this operation."),
        "Contact your administrator to request access if necessary.":
            _("Contact your administrator to request access if necessary."),
        # ir.access: a record rule refuses these records
        "Uh-oh! Looks like you have stumbled upon some top-secret records.\n\nSorry, %(user)s doesn't have '%(operation)s' access to:":
            _("Uh-oh! Looks like you have stumbled upon some top-secret records.\n\nSorry, %(user)s doesn't have '%(operation)s' access to:"),
        "- %(description)s (%(model)s)": _("- %(description)s (%(model)s)"),
        "If you really, really need access, perhaps you can win over your friendly administrator with a batch of freshly baked cookies.":
            _("If you really, really need access, perhaps you can win over your friendly administrator with a batch of freshly baked cookies."),
        VENDOR_NOTE: _("Note: this might be a multi-company issue. Switching company may help."),
        "This seems to be a multi-company issue, you might be able to access the record by switching to the company: %s.":
            _("This seems to be a multi-company issue, you might be able to access the record by switching to the company: %s."),
        "This seems to be a multi-company issue, but you do not have access to the proper company to access the record anyhow.":
            _("This seems to be a multi-company issue, but you do not have access to the proper company to access the record anyhow."),
        "Blame the following accesses:\n%s": _("Blame the following accesses:\n%s"),
        # ir.attachment
        "Sorry, you are not allowed to access this document. Please contact your system administrator.\n\n(Operation: %(operation)s)\n\nRecords: %(records)s, User: %(user)s":
            _("Sorry, you are not allowed to access this document. Please contact your system administrator.\n\n(Operation: %(operation)s)\n\nRecords: %(records)s, User: %(user)s"),
        "Sorry, you are not allowed to access this document.": _("Sorry, you are not allowed to access this document."),
        # the engine's operation names, when its catalogue left them in English
        "read": _("read"), "write": _("write"), "create": _("create"), "delete": _("delete"),
    }


PLACEHOLDER = re.compile(r'%\((\w+)\)s|%s')


def _pattern(english):
    """A regular expression matching the engine's sentence with any values in its placeholders. A placeholder that ends
    the sentence takes the rest of its paragraph (the list of accesses or groups)."""
    parts, last, names = [], 0, []
    for index, match in enumerate(PLACEHOLDER.finditer(english)):
        parts.append(re.escape(english[last:match.start()]))
        name = match.group(1) or 'p%d' % index
        names.append(name)
        tail = match.end() == len(english)
        parts.append('(?P<%s>[\\s\\S]+?)(?=\\n\\n|\\Z)' % name if tail else '(?P<%s>.+?)' % name)
        last = match.end()
    parts.append(re.escape(english[last:]))
    return re.compile(''.join(parts)), names


def reword_engine_message(env, message):
    """The engine's message with each of its sentences in the reader's language; English keeps the engine's text
    without the vendor's name."""
    if not isinstance(message, str):
        return message
    if (env.lang or 'en_US') == 'en_US':
        return message.replace(VENDOR_NOTE, NEUTRAL_NOTE)
    wording = engine_wording(env)
    # Longest sentences first, so a short one never rewrites part of a longer one; operation names only as whole quoted
    # or bracketed words, never inside other text.
    for english in sorted(wording, key=len, reverse=True):
        local = wording[english]
        if english in ('read', 'write', 'create', 'delete'):
            message = message.replace("'%s'" % english, "'%s'" % local).replace('(Operation: %s)' % english, '(Operation: %s)' % local)
            continue
        if local == english:
            continue
        pattern, names = _pattern(english)
        if not names:
            message = message.replace(english, local)
            continue

        def substitute(match, local=local, names=names):
            values = match.groupdict()
            if all(name.startswith('p') and name[1:].isdigit() for name in names):
                return local % tuple(values[name] for name in names)
            return local % values
        message = pattern.sub(substitute, message)
    return message


def _reworded(env, error):
    """The same AccessError (with its context, such as the suggested company) in the reader's language."""
    message = error.args[0] if error.args else ''
    reworded = reword_engine_message(env, message)
    if reworded == message:
        return error
    exception = AccessError(reworded)
    if getattr(error, 'context', None):
        exception.context = error.context
    return exception


class IrAccess(models.Model):
    _inherit = 'ir.access'

    def _make_model_access_error(self, model_name, operation):
        error = super()._make_model_access_error(model_name, operation)
        return _reworded(self.with_context(self.env.user.context_get()).env, error)

    def _make_record_access_error(self, records, operation):
        error = super()._make_record_access_error(records, operation)
        return _reworded(self.with_context(self.env.user.context_get()).env, error)


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _make_access_error_message(self, operation, domain):
        error = super()._make_access_error_message(operation, domain)
        return _reworded(self.with_context(self.env.user.context_get()).env, error) if isinstance(error, AccessError) else error

    @api.model
    def check(self, mode, values=None):
        try:
            return super().check(mode, values)
        except AccessError as error:
            raise _reworded(self.with_context(self.env.user.context_get()).env, error) from error
