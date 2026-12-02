"""Car makes without car makers' trademarks (owner decision, 19 November 2026: "Yes, everywhere").

The fleet app loads 67 car makes with the car makers' real logos. JAKH shows no third party's trademark: every make
whose picture is still exactly the logo the fleet app loaded for it shows one neutral car badge instead
(static/img/neutral_make.png, drawn by scripts/demo_r45_drawing.make_icon). The make and model names stay as text. A
make that was given its own picture keeps it.

data/fleet_make_data.xml calls _jakh_neutral_makes on install and on every update of this module. This module depends
on fleet, so it runs after the fleet app's data: a new database gets the badge on install, an existing database on
its upgrade, and an update of the fleet app (which updates the modules depending on it) gets it again. The fleet
app's own image files and licence stay in its source; only what users see changes.
"""
from lxml import etree

from odoo import api, models
from odoo.tools import BinaryBytes, file_open

FLEET_MAKES = 'fleet/data/fleet_cars_data.xml'
NEUTRAL_MAKE = 'jakh_resources/static/img/neutral_make.png'


class FleetMake(models.Model):
    _inherit = 'fleet.vehicle.model.brand'

    @api.model
    def _jakh_maker_logos(self):
        """{make id: the logo bytes the fleet app loaded for it}, read from the fleet app's own data file."""
        logos = {}
        with file_open(FLEET_MAKES, 'rb') as source:
            records = list(etree.parse(source).iter('record'))
        for record in records:
            field = record.find("field[@name='image_128']")
            if record.get('model') != self._name or field is None or not field.get('file'):
                continue
            make = self.env.ref('fleet.' + record.get('id'), raise_if_not_found=False)
            if make:
                with file_open(field.get('file'), 'rb') as logo:
                    logos[make.id] = logo.read()
        return logos

    @api.model
    def _jakh_neutral_badge(self):
        with file_open(NEUTRAL_MAKE, 'rb') as source:
            return source.read()

    @api.model
    def _jakh_makes_showing_maker_logos(self):
        """The makes still showing a car maker's logo (none after install or upgrade)."""
        logos = self._jakh_maker_logos()
        makes = self.sudo().with_context(active_test=False).browse(sorted(logos)).exists()
        return makes.filtered(lambda make: make.image_128 and make.image_128.content == logos[make.id])

    @api.model
    def _jakh_neutral_makes(self):
        """Every make still showing the logo the fleet app loaded shows the neutral badge; returns how many changed."""
        makes = self._jakh_makes_showing_maker_logos()
        if makes:
            makes.with_context(tracking_disable=True).write(
                {'image_128': BinaryBytes(self._jakh_neutral_badge(), filename='neutral-make.png')})
        return len(makes)
