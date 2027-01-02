"""A button that opens a window without a name: the window gets the name of what it shows, in the language of the person."""
from odoo.http import request, route
from odoo.addons.web.controllers.dataset import DataSet


def name_window(env, action):
    model = isinstance(action, dict) and action.get('type') == 'ir.actions.act_window' and not action.get('name') and action.get('res_model')
    return dict(action, name=env['ir.model']._get(model).name) if model else action


class JakhWindowTitle(DataSet):
    @route()
    def call_button(self, model, method, args, kwargs, path=None):
        return name_window(request.env, super().call_button(model, method, args, kwargs, path=path))
