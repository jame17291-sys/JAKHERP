from odoo.http import request, route
from odoo.addons.mail.controllers.attachment import AttachmentController


class JakhAttachmentController(AttachmentController):
    @route()
    def mail_attachement_update_thumbnail(self, attachment_id, thumbnail=None, access_token=None):
        """A preview that arrives after its record was locked is dropped, without a message.

        The chatter draws the first page of a PDF and saves it on the file. When someone attaches a certificate and
        completes the record at once, that save reaches the server after the lock: the work was done, and a window still
        said "Files on locked controlled records are immutable". Nothing is stored on the locked file here either.
        """
        attachment = request.env['ir.attachment'].browse(int(attachment_id)).exists()
        if attachment and attachment.has_access('read') and attachment._jakh_locked_attachment_ids():
            return None
        return super().mail_attachement_update_thumbnail(attachment_id, thumbnail=thumbnail, access_token=access_token)
