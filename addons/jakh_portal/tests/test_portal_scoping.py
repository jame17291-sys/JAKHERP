"""Who sees which portal page: every persona against every route, including Odoo's own; synthetic DB only."""
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.jakh_core.models.workspace import DEFAULT_WORKSPACES

from .common import PortalCase

OWNERS = ('client', 'viewer', 'pmc')
CONSULTANTS = ('engineer', 'mep')
OUTSIDERS = ('other', 'expired', 'revoked', 'sub', 'foreign', 'staff')


@tagged('post_install', '-at_install', 'jakh')
class TestPortalScoping(PortalCase):

    def personas(self):
        return {'client': self.client_user, 'viewer': self.viewer_user, 'pmc': self.pmc_user, 'engineer': self.engineer_user,
                'mep': self.mep_user, 'other': self.other_user, 'expired': self.expired_user, 'revoked': self.revoked_user,
                'sub': self.sub_user, 'foreign': self.foreign_user, 'staff': self.staff}

    def routes(self):
        """URL -> personas answered 200; everybody else gets 404."""
        project = '/my/jakh/projects/%s' % self.project.id
        members = OWNERS + CONSULTANTS
        all_disciplines = OWNERS + ('engineer',)
        # NCRs carry no discipline: sub-consultants do not see them. The Employer side reads only
        # approved submittals, so a submittal still with the Engineer is the consultants' alone.
        ncr_readers = OWNERS + ('engineer',)
        return {
            project: members,
            project + '/photos': members,
            project + '/rfis': members,
            project + '/submittals': members,
            project + '/ncrs': ncr_readers,
            project + '/claims': (),
            '/my/jakh/projects/%s' % self.other_project.id: ('other',),
            '/my/jakh/projects/%s' % self.foreign_project.id: (),
            '/my/jakh/certificates/%s' % self.certificate.id: OWNERS,
            '/my/jakh/certificates/%s' % self.pending.id: (),
            '/my/jakh/variations/%s' % self.variation.id: OWNERS,
            '/my/jakh/variations/%s' % self.unpriced.id: (),
            '/my/jakh/photo/%s' % self.photo.id: members,
            '/my/jakh/photo/%s' % self.svg.id: (),
            '/my/jakh/rfis/%s' % self.rfi.id: members,
            '/my/jakh/rfis/%s' % self.rfi_structure.id: all_disciplines,
            '/my/jakh/rfis/%s' % self.rfi_draft.id: (),
            '/my/jakh/submittals/%s' % self.submittal.id: CONSULTANTS,
            '/my/jakh/ncrs/%s' % self.ncr.id: ncr_readers,
            '/my/jakh/files/%s' % self.revision_pdf.id: CONSULTANTS,
            '/my/jakh/files/%s' % self.photo.id: (),
        }

    def test_every_persona_against_every_route(self):
        routes = self.routes()
        for name, user in self.personas().items():
            self.login(user)
            for url, allowed in routes.items():
                with self.subTest(persona=name, url=url):
                    self.assertEqual(self.url_open(url).status_code, 200 if name in allowed else 404)
            with self.subTest(persona=name, url='lists'):
                listing = self.url_open('/my/jakh/projects')
                self.assertEqual(listing.status_code, 200)
                self.assertEqual('Portal tower' in listing.text, name in OWNERS + CONSULTANTS)
                court = self.url_open('/my/jakh/court')
                self.assertEqual(court.status_code, 200)
                self.assertEqual(self.rfi.name in court.text, name in CONSULTANTS)

    def test_answers_need_the_right_role_and_level(self):
        """POST routes: only the Engineer answers and codes; the Employer side never does."""
        routes = [('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'Use the schedule size.'}),
                  ('/my/jakh/submittals/%s/review' % self.submittal.id, {'code': 'A', 'comment': ''}),
                  ('/my/jakh/ncrs/%s/verify' % self.ncr.id, {'decision': 'verified', 'comment': ''})]
        for name in ('client', 'viewer', 'pmc', 'mep', 'other', 'expired', 'revoked', 'sub', 'foreign', 'staff'):
            self.login(self.personas()[name])
            for url, data in routes:
                with self.subTest(persona=name, url=url):
                    self.assertEqual(self.post(url, data).status_code, 404)
        self.assertFalse(self.rfi.response_ids | self.submittal.response_ids | self.ncr.response_ids)
        for name in ('engineer', 'mep', 'other', 'sub', 'staff'):
            self.login(self.personas()[name])
            with self.subTest(persona=name):
                self.assertEqual(self.post('/my/jakh/certificates/%s/respond' % self.certificate.id,
                                           {'decision': 'acknowledged'}).status_code, 404)
                self.assertEqual(self.post('/my/jakh/variations/%s/respond' % self.variation.id,
                                           {'decision': 'approved'}).status_code, 404)
        # A viewer-level Engineer contact reads but never answers, codes or verifies.
        viewer = self.user('portal.engineer.viewer', 'base.group_portal', self.engineer_firm)
        self.grant(self.engineer, viewer, level='viewer')
        self.login(viewer)
        self.assertNotIn('/answer', self.url_open('/my/jakh/rfis/%s' % self.rfi.id).text)
        for url, data in routes:
            with self.subTest(persona='engineer viewer', url=url):
                self.assertEqual(self.post(url, data).status_code, 404)
        self.assertFalse(self.rfi.response_ids | self.submittal.response_ids | self.ncr.response_ids)
        self.login(self.engineer_user)
        self.assertEqual(self.post('/my/jakh/rfis/%s/answer' % self.rfi.id, {'comment': 'Use the schedule size.'}).status_code, 303)
        self.assertEqual(self.rfi.state, 'answered')

    def test_odoo_own_pages_do_not_open_the_project(self):
        """Construction projects are not shared through Odoo's project sharing; invoices follow the invoice partner."""
        self.assertEqual(self.project.privacy_visibility, 'employees')
        for visibility in ('portal', 'invited_users'):
            with self.subTest(visibility=visibility), self.assertRaises(UserError):
                self.project.with_user(self.manager).write({'privacy_visibility': visibility})
        invoice = self.certificate.invoice_id
        for name, user in self.personas().items():
            if user.share:
                self.login(user)
                with self.subTest(persona=name):
                    projects = self.url_open('/my/projects')
                    self.assertEqual(projects.status_code, 200)
                    self.assertNotIn('Portal tower', projects.text)
                    invoices = self.url_open('/my/invoices').text
                    self.assertEqual(invoice.name in invoices, name in ('client', 'viewer', 'revoked'),
                                     'Odoo lists invoices by company: revoking ends the JAKH pages, not these')
                    for url in ('/my/tasks', '/my/orders'):
                        page = self.url_open(url)
                        self.assertEqual(page.status_code, 200)
                        self.assertNotIn('Portal tower', page.text)

    def test_internal_users_reach_what_they_act_on(self):
        """Site engineers raise submittals; commercial users give the second approval of signatories."""
        for menu in ('jakh_portal.menu_submittals', 'jakh_portal.menu_ball_in_court'):
            self.assertIn(menu, DEFAULT_WORKSPACES['site_engineer'])
        self.assertIn('jakh_portal.menu_project_parties', DEFAULT_WORKSPACES['commercial_manager'])
        self.assertIn(self.env.ref('jakh_core.group_commercial'), self.env.ref('jakh_portal.menu_project_parties').group_ids)
