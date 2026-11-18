"""Saved views (R45, 18 November 2026): the search panel saves the engine's own filters (ir.filters) for one person,
a chosen team or everyone, and one of a person's own views may open their screen by default.

Sharing a view shares a search, never data or rights. These tests prove the native rules the panel relies on: a
team view reaches only its members, nobody can plant a view in someone else's list or change another person's
view, a shared view drops one person's field defaults, and "My team" is read from the public employee directory
with the person's own access.
"""
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestSavedViews(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.owner = new_test_user(cls.env, login='qa.views.owner', groups='base.group_user', context=context)
        cls.mate = new_test_user(cls.env, login='qa.views.mate', groups='base.group_user', context=context)
        cls.other = new_test_user(cls.env, login='qa.views.other', groups='base.group_user', context=context)
        cls.portal = new_test_user(cls.env, login='qa.views.portal', groups='base.group_portal', context=context)

    def save(self, user, name, user_ids, context="{'group_by': ['country_id']}", is_default=False):
        """What the panel's "Save this view" sends (the engine's createNewFavorite)."""
        return self.env['ir.filters'].with_user(user).create_filter({
            'name': name, 'model_id': 'res.partner', 'action_id': False, 'domain': "[('is_company', '=', True)]",
            'context': context, 'sort': '[]', 'user_ids': user_ids, 'is_default': is_default,
        })

    def names(self, user):
        try:
            return {values['name'] for values in self.env['ir.filters'].with_user(user).get_filters('res.partner')}
        except AccessError:
            return set()

    def test_team_view_reaches_only_the_team(self):
        team = self.save(self.owner, 'QA team view', [self.owner.id, self.mate.id])
        self.assertIn('QA team view', self.names(self.owner))
        self.assertIn('QA team view', self.names(self.mate), 'listed under "Shared with me" for the colleague')
        self.assertNotIn('QA team view', self.names(self.other))
        self.assertNotIn('QA team view', self.names(self.portal))
        with self.assertRaises(AccessError):
            team.with_user(self.other).read(['name'])
        with self.assertRaises(AccessError):
            team.with_user(self.other).write({'name': 'Taken over'})
        # The panel tells mine from shared-with-me by who created the view, read with the person's own access.
        mine = self.env['ir.filters'].with_user(self.owner).search_read(
            [('id', 'in', team.ids), ('create_uid', '=', self.owner.id)], ['id'])
        theirs = self.env['ir.filters'].with_user(self.mate).search_read(
            [('id', 'in', team.ids), ('create_uid', '=', self.mate.id)], ['id'])
        self.assertEqual([row['id'] for row in mine], team.ids)
        self.assertEqual(theirs, [])

    def test_everyone_and_private_views(self):
        self.save(self.owner, 'QA everyone view', [])
        self.save(self.owner, 'QA private view', [self.owner.id])
        self.assertIn('QA everyone view', self.names(self.other))
        self.assertNotIn('QA everyone view', self.names(self.portal), 'internal users only')
        self.assertNotIn('QA private view', self.names(self.other))
        self.assertNotIn('QA private view', self.names(self.mate))

    def test_nobody_plants_a_view_in_someone_elses_list(self):
        # The panel always includes the person saving; a list without them is refused by the native rule.
        with self.assertRaises(AccessError):
            self.save(self.owner, 'QA planted view', [self.mate.id])

    def test_open_by_default_changes_only_my_own_view(self):
        mine = self.save(self.owner, 'QA my default', [self.owner.id], is_default=True)
        self.assertTrue(mine.is_default)
        mine.with_user(self.owner).write({'is_default': False})
        self.assertFalse(mine.is_default)
        theirs = self.save(self.mate, 'QA mate private', [self.mate.id])
        with self.assertRaises(AccessError):
            theirs.with_user(self.owner).write({'is_default': True})
        self.assertFalse(theirs.is_default)

    def test_shared_view_drops_personal_field_defaults(self):
        # The engine's browser code already removes search defaults before saving; the server then strips field
        # defaults from any view shared with others, so a team view never pre-fills a colleague's new records.
        shared = self.save(self.owner, 'QA shared defaults', [self.owner.id, self.mate.id],
                           context="{'default_partner_id': 1, 'group_by': ['country_id']}")
        self.assertNotIn('default_partner_id', shared.context)
        self.assertIn('group_by', shared.context)
        private = self.save(self.owner, 'QA private defaults', [self.owner.id],
                            context="{'default_partner_id': 1}")
        self.assertIn('default_partner_id', private.context, 'a view kept for oneself is left as saved')

    def test_my_team_is_read_from_the_public_directory_with_my_own_access(self):
        if 'hr.employee.public' not in self.env:
            self.skipTest('No employee directory installed')
        department = self.env['hr.department'].create({'name': 'QA Estimating'})
        lead = self.env['hr.employee'].create({'name': 'QA Lead', 'user_id': self.other.id})
        self.env['hr.employee'].create([
            {'name': 'QA Owner', 'user_id': self.owner.id, 'department_id': department.id, 'parent_id': lead.id},
            {'name': 'QA Mate', 'user_id': self.mate.id, 'department_id': department.id},
        ])
        directory = self.env['hr.employee.public'].with_user(self.owner)
        mine = directory.search_read([('user_id', '=', self.owner.id)], ['department_id', 'parent_id'])
        self.assertEqual(len(mine), 1)
        departments = [mine[0]['department_id'][0]]
        managers = [mine[0]['parent_id'][0]]
        colleagues = directory.search_read(['&', ('user_id', '!=', False), '|', '|',
                                            ('department_id', 'in', departments), ('parent_id', 'in', [mine[0]['id']]),
                                            ('id', 'in', managers)], ['user_id'])
        found = {row['user_id'][0] for row in colleagues}
        self.assertTrue({self.owner.id, self.mate.id, self.other.id} <= found, 'department, manager and the person')
        # Saving to that team works with the person's own rights and reaches exactly them.
        view = self.save(self.owner, 'QA directory team', sorted(found))
        self.assertEqual(set(view.user_ids.ids), found)
