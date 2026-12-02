"""Source candidate: R45 pictures (owner, 18 and 19 November 2026). Not a deployment controller.

- Product (every database): no car makers' trademarks. jakh_resources 20.0.1.23.0 adds models/fleet_makes.py and
  data/fleet_make_data.xml: on install and on every update of jakh_resources, each car make still showing the logo
  the fleet app loaded shows one neutral car badge (static/img/neutral_make.png); make and model stay as text; a
  make's own picture is kept. The R45 release's module upgrade of jakh_resources replaces the logos on the live
  data. It writes only fleet_vehicle_model_brand rows (write_date/write_uid) and their image attachments: neither is
  in the release's strict business tables (R19 TABLES and later additions) nor in its audit review, so no
  protected-table exception is needed.
- Demo (demonstration database only): the demo phase scripts/demo_r45_pictures.py (+ scripts/demo_r45_drawing.py),
  KEY jakh.sales_demo.r45_pictures.v1, after the other R45 data phases; acceptance deploy/release/r45_checks/pictures.py.

Ships in the R45 release chained on the live R44, once the owner has pasted back R44's live receipt. That release adds
these versions to its own VERSION_CHANGES (the R45 employee 360 candidate also moves jakh_resources to 20.0.1.23.0:
one version for both) and rewrites the inherited acceptance pins that name jakh_resources 20.0.1.22.0 (R44's "team",
"leave" and "clock" checks).
"""
PARENT_SOURCE = '05cb28f0308b1c6ca18db9d8478280b5a876145a'  # work/r44-view-as-dashboards-2026-11-18 (R44, prepared, not yet live)
VERSION_CHANGES = {'jakh_resources': '20.0.1.23.0'}
FILES = (
    'addons/jakh_resources/__manifest__.py',
    'addons/jakh_resources/data/fleet_make_data.xml',
    'addons/jakh_resources/models/__init__.py',
    'addons/jakh_resources/models/fleet_makes.py',
    'addons/jakh_resources/static/img/neutral_make.png',
)
NEW_FILES = (
    'addons/jakh_resources/data/fleet_make_data.xml',
    'addons/jakh_resources/models/fleet_makes.py',
    'addons/jakh_resources/static/img/neutral_make.png',
)
DEMO_TOOLS = ('scripts/demo_r45_pictures.py', 'scripts/demo_r45_drawing.py')
ACCEPTANCE = 'deploy/release/r45_checks/pictures.py'
