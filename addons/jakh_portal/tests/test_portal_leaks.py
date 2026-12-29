"""No internal value reaches a portal page: sentinels in costs, margins, budgets, review notes,
diary narrative and the chatter; amounts hidden when the member may not see them. Synthetic DB only."""
from odoo.tests import tagged

from .common import PortalCase, SENTINEL_AMOUNT, SENTINEL_TEXT

# The amounts themselves, and the margin they make on VO 3 (600 value - 987,654.32 estimated cost).
MARGIN = 600 - SENTINEL_AMOUNT
SENTINELS = (SENTINEL_TEXT, '%.2f' % SENTINEL_AMOUNT, '{:,.2f}'.format(SENTINEL_AMOUNT), '987654', '987,654',
             '%.2f' % abs(MARGIN), '{:,.2f}'.format(abs(MARGIN)), '987054', '987,054')


@tagged('post_install', '-at_install', 'jakh')
class TestPortalLeaks(PortalCase):

    def pages(self):
        project = '/my/jakh/projects/%s' % self.project.id
        return ['/my', '/my/jakh/projects', project, project + '/photos', project + '/rfis', project + '/submittals',
                project + '/ncrs', '/my/jakh/court', '/my/jakh/certificates/%s' % self.certificate.id,
                '/my/jakh/variations/%s' % self.variation.id, '/my/jakh/rfis/%s' % self.rfi.id,
                '/my/jakh/submittals/%s' % self.submittal.id, '/my/jakh/ncrs/%s' % self.ncr.id,
                '/my/invoices', '/my/projects', '/my/tasks']

    def test_no_sentinel_on_any_page_for_any_persona(self):
        # An answered RFI and a coded submittal add the Engineer's own responses to the pages.
        self.login(self.engineer_user)
        self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'Use the schedule size.'})
        self.login(self.mep_user)
        self.post('/my/jakh/rfis/%s/comment' % self.rfi.id, {'comment': 'Co-review: riser clashes with the cable tray.'})
        for user in (self.client_user, self.viewer_user, self.pmc_user, self.engineer_user, self.mep_user, self.sub_user):
            self.login(user)
            for url in self.pages():
                page = self.url_open(url)
                with self.subTest(user=user.login, url=url):
                    self.assertIn(page.status_code, (200, 404))
                    for sentinel in SENTINELS:
                        self.assertNotIn(sentinel, page.text)
            counters = self.make_jsonrpc_request('/my/counters', {'counters': {'jakh_project_count': 'service_category'}})
            self.assertNotIn(str(SENTINEL_AMOUNT), str(counters))
        # The client's PDF of the certificate (scanned as its HTML: the PDF stream is compressed).
        html, _kind = self.env['ir.actions.report'].with_context(lang='en_US')._render_qweb_html(
            'jakh_portal.report_client_certificate', self.certificate.ids)
        for sentinel in SENTINELS:
            with self.subTest(report=sentinel):
                self.assertNotIn(sentinel, html.decode())

    def test_amounts_follow_the_membership(self):
        variation_value, net = '600.00', '360.00'
        self.login(self.client_user)
        overview = self.url_open('/my/jakh/projects/%s' % self.project.id).text
        self.assertIn(variation_value, overview)
        self.assertIn(('قيمة العقد الأصلية' if self.client_user.lang == 'ar_001' else 'Original contract sum'), overview)
        self.assertNotIn('planned value', overview.lower(), 'progress is shown as percentages only')
        self.assertIn(('المخطط حتى اليوم' if self.client_user.lang == 'ar_001' else 'Planned today'), overview)
        for user in (self.pmc_user, self.engineer_user, self.mep_user):
            self.login(user)
            for url in ('/my/jakh/projects/%s' % self.project.id, '/my/jakh/variations/%s' % self.variation.id,
                        '/my/jakh/certificates/%s' % self.certificate.id):
                page = self.url_open(url)
                with self.subTest(user=user.login, url=url):
                    self.assertNotIn(variation_value, page.text)
                    self.assertNotIn(net, page.text)
                    self.assertNotIn('Original contract sum', page.text)

    def test_comments_reach_consultants_only_and_portal_text_is_escaped(self):
        self.login(self.mep_user)
        self.post('/my/jakh/rfis/%s/comment' % self.rfi.id, {'comment': '<script>alert(1)</script> co-review'})
        self.login(self.engineer_user)
        page = self.url_open('/my/jakh/rfis/%s' % self.rfi.id).text
        self.assertIn('co-review', page)
        self.assertNotIn('<script>alert(1)</script>', page)
        self.login(self.client_user)
        self.assertNotIn('co-review', self.url_open('/my/jakh/rfis/%s' % self.rfi.id).text, 'co-reviews stay with the consultants')
        ncr = self.url_open('/my/jakh/ncrs/%s' % self.ncr.id).text
        self.assertIn('Honeycombing', ncr, 'the NCR description is shown as text')
        self.assertNotIn('<b>found</b>', ncr)
