"""Brand future native assistant replies without rewriting conversations."""
from markupsafe import Markup

from odoo import models
from odoo.tools.translate import get_translation


# Match complete trusted native replies in the user's language. Substring
# replacement could alter quoted business text or another addon's answer.
NATIVE_REPLY_SOURCES = (
    "Wow, you're a natural!%(new_line)s Use @username to mention someone and grab their "
    "attention.%(new_line)s %(bold_start)sTry mentioning me by typing%(bold_end)s "
    "%(command_start)s@OdooBot%(command_end)s in your message.",
    "Sorry, I'm not listening right now. To get my attention, %(bold_start)smention "
    "me%(bold_end)s by typing %(command_start)s@OdooBot%(command_end)s and selecting"
    " me.",
    "That's the end of this overview. You can %(bold_start)sclose this conversation%(bold_end)s or type "
    "%(command_start)sstart the tour%(command_end)s to see it again. Enjoy exploring Odoo!",
    "Unfortunately, I'm just a bot 😞 I don't understand that.%(new_line)s"
    "If you need help exploring our apps, please check out %(document_link_start)sour "
    "documentation%(document_link_end)s or %(slides_link_start)sour "
    "videos%(slides_link_end)s.",
)


class MailBot(models.AbstractModel):
    _inherit = 'mail.bot'

    def _get_style_dict(self):
        styles = dict(super()._get_style_dict())
        local_help = Markup("<a href='/jakh/help' target='_blank' rel='noopener noreferrer'>")
        styles.update(document_link_start=local_help, slides_link_start=local_help)
        return styles

    def _get_answer(self, channel, body, message, command=False):
        answer = super()._get_answer(channel, body, message, command)
        if not answer:
            return answer
        styles = self._get_style_dict()
        native_replies = [get_translation('mail_bot', self.env.lang or 'en_US', source, styles)
                          for source in NATIVE_REPLY_SOURCES]
        branded_replies = (
            self.env._(
                "Use @username to mention someone and grab their attention.%(new_line)s"
                "Try mentioning me by typing %(command_start)s@JAKH Assistant%(command_end)s and selecting me.",
                **styles,
            ),
            self.env._(
                "To get my attention, mention me by typing %(command_start)s@JAKH Assistant%(command_end)s and selecting me.",
                **styles,
            ),
            self.env._(
                "That's the end of this overview. You can %(bold_start)sclose this conversation%(bold_end)s or type "
                "%(command_start)sstart the tour%(command_end)s to see it again. Enjoy exploring JAKH ERP!",
                **styles,
            ),
            self.env._(
                "I can guide you through the basic messaging features.%(new_line)s"
                "Open %(document_link_start)sJAKH Help%(document_link_end)s for platform guidance, "
                "or contact your platform owner for assistance.",
                **styles,
            ),
        )

        def brand_reply(reply):
            if not isinstance(reply, str):
                return reply
            for native, branded in zip(native_replies, branded_replies):
                if reply == native:
                    return Markup(branded) if isinstance(reply, Markup) else str(branded)
            return reply

        if isinstance(answer, list):
            return type(answer)(brand_reply(reply) for reply in answer)
        return brand_reply(answer)
