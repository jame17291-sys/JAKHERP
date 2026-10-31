from . import controllers
from . import models


def _jakh_meeting_post_init(env):
    """Meeting channels that exist at installation take their scope from their earliest meeting."""
    env['discuss.channel'].sudo().search([('calendar_event_ids', '!=', False)])._jakh_init_meeting_scope()
