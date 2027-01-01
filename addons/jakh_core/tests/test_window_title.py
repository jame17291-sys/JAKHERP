from odoo.tests import HttpCase, TransactionCase, tagged

from ..controllers.window_title import name_window


@tagged('post_install', '-at_install')
class TestWindowTitle(TransactionCase):
    def test_only_a_window_without_a_name_gets_one(self):
        window = {'type': 'ir.actions.act_window', 'res_model': 'res.partner', 'views': [(False, 'form')], 'target': 'new'}
        self.assertEqual(name_window(self.env, window)['name'], self.env['ir.model']._get('res.partner').name)
        self.env['res.lang']._activate_lang('ar_001')
        arabic = self.env(context={'lang': 'ar_001'})
        self.assertEqual(name_window(arabic, window)['name'], arabic['ir.model']._get('res.partner').name)
        self.assertEqual(name_window(self.env, dict(window, name='Chosen'))['name'], 'Chosen')
        for other in (False, {'type': 'ir.actions.client', 'tag': 'reload'}, {'type': 'ir.actions.act_window_close'}):
            self.assertEqual(name_window(self.env, other), other)


@tagged('post_install', '-at_install')
class TestWindowTitleOnTheScreen(HttpCase):
    def test_a_button_still_answers_with_its_own_window(self):
        self.authenticate('admin', 'admin')
        partner = self.env['res.partner'].create({'name': 'Window title'})
        answer = self.make_jsonrpc_request('/web/dataset/call_button/res.partner/open_commercial_entity',
                                           {'model': 'res.partner', 'method': 'open_commercial_entity', 'args': [[partner.id]], 'kwargs': {}})
        self.assertEqual((answer['res_model'], answer['res_id']), ('res.partner', partner.id))
        self.assertTrue(answer['name'])
