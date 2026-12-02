"""The activity clock (top bar) over every company of the user, with the others' activities the user may read
(R44, models/activity_clock.py)."""
from odoo.http import request

from odoo.addons.mail.controllers.webclient import WebclientController


class ActivityClockController(WebclientController):
    def store_systray_get_activities(self, store):
        """My activities in every company I have, not only those selected in the company switcher (the
        engine skipped my activities on records of my other companies), then the others' activities."""
        context = request.env.context
        request.update_context(allowed_company_ids=request.env.user.company_ids.ids)
        try:
            super().store_systray_get_activities(store)
            store.add_global_values(jakh_activity_clock=request.env['res.users']._jakh_activity_clock_others())
        finally:
            request.update_env(context=context)
