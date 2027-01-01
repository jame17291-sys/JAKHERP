"""The drawing on the workshop screen: only the released files, only for people who may open the operation."""
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from .common import BatchCase


@tagged('post_install', '-at_install', 'jakh')
class TestDrawing(BatchCase, HttpCase):
    def setUp(self):
        super().setUp()
        self.work = self.order.workorder_ids[0]
        self.screen = self.env['jakh.workshop.screen'].with_user(self.operator)
        self.files = self.release.sudo().revision_id.attachment_ids

    def shown(self):
        return self.screen.get_details(self.work.id)

    def test_the_operator_sees_the_released_files_and_a_warning(self):
        shown = self.shown()
        self.assertEqual([(row['name'], row['kind']) for row in shown['drawing_files']], [('Panel.txt', 'file')])
        self.assertEqual(shown['drawing_notice'], '')
        self.next_drawing()
        shown = self.shown()
        self.assertEqual([row['name'] for row in shown['drawing_files']], ['Panel.txt'])  # Still the one this batch was released with.
        self.assertIn('newer revision', shown['drawing_notice'])
        self.ask_change()
        self.assertIn('is changing', self.shown()['drawing_notice'])

    def test_nobody_else_gets_the_files(self):
        secret = 'synthetic-drawing-1'
        self.operator.password = secret
        new_test_user(self.env, 'drawing.stranger', groups='base.group_user', password=secret)
        self.next_drawing()
        newer = self.release.sudo().revision_id.document_id.current_revision_id.attachment_ids
        address = '/jakh/workshop/drawing/%s/%s'
        self.assertIn('/web/login', self.url_open(address % (self.work.id, self.files.id), allow_redirects=False, timeout=90).headers['Location'])
        self.authenticate(self.operator.login, secret)
        answer = self.url_open(address % (self.work.id, self.files.id))
        self.assertEqual((answer.status_code, answer.content), (200, b'Synthetic panel'))
        self.assertTrue(answer.headers['Content-Disposition'].startswith('attachment'))
        for work, file in ((self.work.id, newer.id), (self.work.id, 999999999), (999999999, self.files.id)):
            self.assertEqual(self.url_open(address % (work, file)).status_code, 404)
        self.authenticate('drawing.stranger', secret)
        self.assertEqual(self.url_open(address % (self.work.id, self.files.id)).status_code, 404)


@tagged('post_install', '-at_install', 'jakh')
class TestStyles(TransactionCase):
    def test_the_styles_of_the_application_compile(self):
        """One wrong line in any add-on takes the styles of the whole application away."""
        bundle = self.env['ir.qweb']._get_asset_bundle('web.assets_web', js=False)
        bundle.preprocess_css()
        self.assertEqual(bundle.css_errors, [])
