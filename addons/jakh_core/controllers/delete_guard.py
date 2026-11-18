"""R44: the chatter's attachment "x" deletes only files still pending in a composer, except for the administrator.

The engine route checks the person's ownership token, then deletes the files with sudo(), so the model rule of
jakh_core/models/delete_guard.py never sees it: the route itself refuses files that are already on a record or a
message. Uploading is unchanged.
"""
from odoo.exceptions import AccessError
from odoo.http import request

from odoo.addons.mail.controllers.attachment import AttachmentController
from odoo.addons.mail.tools.discuss import mail_route

from ..models.delete_guard import refusal, trusted

# Where a file waits before it is posted: the composer, and a scheduled message that was not sent yet.
PENDING_MODELS = ('mail.compose.message', 'mail.scheduled.message')


def pending(attachments):
    """The files of ``attachments`` still waiting in a composer: never posted on a message, not on a record."""
    # sudo: which message holds a file and where the file waits are read to tell a pending upload apart, nothing else.
    files = attachments.sudo()
    posted = files.env['mail.message'].search([('attachment_ids', 'in', files.ids)]).attachment_ids
    return attachments.browse((files.filtered(lambda file: file.res_model in PENDING_MODELS) - posted).ids)


class DeleteGuardAttachmentController(AttachmentController):

    @mail_route()
    def mail_attachment_delete(self, access_token_by_attachment_id, keep_on_messages=False):
        if not trusted(request.env):
            attachments = request.env['ir.attachment'].browse(
                [int(attachment_id) for attachment_id in access_token_by_attachment_id]).exists()
            if attachments - pending(attachments):
                raise AccessError(refusal(attachments))
        return super().mail_attachment_delete(access_token_by_attachment_id, keep_on_messages=keep_on_messages)
