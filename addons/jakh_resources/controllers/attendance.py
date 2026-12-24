from odoo import http
from odoo.addons.hr_attendance.controllers.main import HrAttendance
from odoo.http import request
from odoo.tools import py_to_js_locale


class Attendance(HrAttendance):
    @http.route()
    def kiosk_menu_item_action(self, company_id):
        # Capture the operator's language before the native security logout.
        lang = request.env.lang
        response = super().kiosk_menu_item_action(company_id)
        if response.status_code in (302, 303) and lang in ('ar_001', 'en_US'):
            location = response.headers['Location']
            separator = '&' if '?' in location else '?'
            response.headers['Location'] = f'{location}{separator}kiosk_lang={lang}'
        return response

    @http.route()
    def open_kiosk_mode(self, token, from_trial_mode=False, kiosk_lang=None):
        if from_trial_mode and request.session.uid:
            kiosk_lang = request.env.user.lang
        if kiosk_lang in ('ar_001', 'en_US'):
            request.update_context(lang=kiosk_lang)
        response = super().open_kiosk_mode(token, from_trial_mode=from_trial_mode)
        if kiosk_lang in ('ar_001', 'en_US') and response.is_qweb:
            response.qcontext['kiosk_backend_info']['lang'] = py_to_js_locale(kiosk_lang)
        return response
