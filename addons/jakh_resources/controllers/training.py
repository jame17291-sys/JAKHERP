"""Training assessment links remain bound to the authenticated assigned learner."""
from odoo.http import request
from odoo.addons.survey.controllers.main import Survey


class TrainingSurvey(Survey):
    def _check_validity(self, survey_sudo, answer_sudo, answer_token, ensure_token=True, check_partner=True):
        if survey_sudo and request.env['jakh.training.course'].sudo().search_count([('assessment_id', '=', survey_sudo.id)]):
            user = request.env.user
            if user._is_public():
                return 'survey_auth'
            if survey_sudo.jakh_company_id not in user.company_ids:
                return 'answer_wrong_user'
            # Native Survey treats an answer token as a bearer capability. A
            # JAKH employee assessment additionally requires the learner's login.
            if answer_sudo and answer_sudo.partner_id != user.partner_id:
                return 'answer_wrong_user'
        return super()._check_validity(survey_sudo, answer_sudo, answer_token,
                                      ensure_token=ensure_token, check_partner=check_partner)
