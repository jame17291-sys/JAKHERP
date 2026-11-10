"""Source-level checks complement native compiled form and ACL regressions."""
from pathlib import Path
import unittest
from lxml import etree
ROOT=Path(__file__).resolve().parents[1]
def view(path):return etree.parse(str(ROOT/path))

class FormNavigationLayout(unittest.TestCase):
    def test_journey_is_secondary_on_both_native_forms(self):
        for path in ('addons/jakh_estimate/views/tender_views.xml','addons/jakh_workflow/views/journey_views.xml'):
            root=view(path)
            fields=root.xpath("//field[@name='jakh_journey']")
            self.assertEqual(len(fields),1)
            self.assertEqual(fields[0].getparent().tag,'page')
            self.assertEqual(fields[0].getparent().get('name'),'jakh_workflow')

    def test_map_is_moved_and_bounded_without_removing_location(self):
        root=view('addons/jakh_workflow/views/journey_views.xml')
        self.assertTrue(root.xpath("//xpath[@position='inside' and @expr='//notebook']/xpath[@position='move']"))
        self.assertTrue(root.xpath("//div[@class='jakh-project-location']/field[@name='google_map_iframe']"))
        css=(ROOT/'addons/jakh_operations/static/src/project_workspace.scss').read_text()
        self.assertIn('height: 280px !important',css)

    def test_approval_guidance_spans_the_full_group_and_keeps_frozen_controls(self):
        root=view('addons/jakh_operations/views/certificate_completion_views.xml')
        group=root.xpath("//group[@name='certificate_approvals']")[0]
        for field in group.xpath('./field'):
            self.assertEqual(field.get('readonly'),"state != 'draft'")
        help=group.xpath('./div')[0]
        self.assertEqual(help.get('colspan'),'2')
        self.assertNotIn('alert-warning',help.get('class'))
        self.assertEqual(help.get('invisible'),'certificate_independent_review')

    def test_direct_links_keep_native_order_and_add_only_contract_project_shortcuts(self):
        root=view('addons/jakh_estimate/views/crm_views.xml')
        for action in ('action_jakh_linked_contracts','action_jakh_linked_projects'):
            button=root.xpath("//button[@name='%s']" % action)[0]
            self.assertIn('oe_stat_button',button.get('class'))
            self.assertTrue(button.get('invisible').startswith('not jakh_linked_'))
